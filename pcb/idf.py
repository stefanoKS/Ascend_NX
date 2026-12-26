"""Data-only IDF 3.0 reader and paired mechanical board and library writer."""

from datetime import datetime
from math import isfinite
from pathlib import Path
import os
import re
from shutil import rmtree
from tempfile import mkdtemp

from .fields import LENGTHS, LIMITS, OWNERS, ROWS

SCALE = {"MM": 1.0, "THOU": 0.0254}
MAX_BYTES = 8 * 1024 * 1024
TOKEN = re.compile(r'(?:"([^"]*)"|([^"\s]+))(?=\s|$)')


def _word(value, options):
    text = value.upper()
    if text not in options:
        raise ValueError("Unsupported IDF value " + text[:50])
    return text


def _num(value, scale=1):
    try:
        if not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?", value):
            raise ValueError
        x = float(value) * scale
        if not isfinite(x) or abs(x) > 1e6:
            raise ValueError
        return x
    except ValueError:
        raise ValueError("Invalid or excessive IDF coordinate " + value[:50]) from None


def _fields(line, n):
    if len(line) != n:
        raise ValueError(f"IDF row needs {n} fields")
    return line


def _sections(text):
    if len(text) > MAX_BYTES or "\0" in text:
        raise ValueError("IDF input exceeds limits or contains binary data")
    current = None
    rows = []
    for i, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if len(line) > 4096 or i > 50000:
            raise ValueError("Excessive IDF line or record count")
        fields = []
        end = 0
        for m in TOKEN.finditer(line):
            if line[end : m.start()].strip():
                raise ValueError(f"Invalid quoting on line {i}")
            fields.append(m.group(1) if m.group(1) is not None else m.group(2))
            end = m.end()
        if end != len(line) or not fields:
            raise ValueError(f"Invalid IDF line {i}")
        key = fields[0].upper()
        if current is None:
            if not key.startswith(".") or key.startswith(".END_"):
                raise ValueError(f"Expected a section at IDF line {i}")
            current = key[1:], fields[1:]
        elif key == ".END_" + current[0] and len(fields) == 1:
            yield (*current, rows)
            current = None
            rows = []
        else:
            rows.append(fields)
    if current is not None:
        raise ValueError("Unclosed IDF section " + current[0])


def _header(sections, expected):
    if not sections or sections[0][:2] != ("HEADER", []):
        raise ValueError("Missing IDF header")
    rows = sections.pop(0)[2]
    if len(rows) != (2 if expected == "BOARD_FILE" else 1):
        raise ValueError("Invalid IDF file header")
    filetype, version, _, _, revision = _fields(rows[0], 5)
    if filetype.upper() != expected or version != "3.0" or not revision.isdigit():
        raise ValueError("Expected IDF 3.0 " + expected)
    if expected == "BOARD_FILE":
        name, units = _fields(rows[1], 2)
        return name, SCALE[_word(units, SCALE)]


def _outline(rows, scale, board=False):
    loops = []
    label = None
    for row in rows:
        index, x, y, a = _fields(row, 4)
        if not index.isdigit() or len(index) > 4:
            raise ValueError("Invalid IDF loop label")
        if index != label:
            if (board and int(index) != len(loops)) or (
                not board and (index not in ("0", "1") or loops)
            ):
                raise ValueError("Check IDF outline labels and cutout sequence")
            label = index
            loops.append([])
        loops[-1].append([_num(x, scale), _num(y, scale), _num(a)])
    if not loops:
        raise ValueError("Missing IDF boundary")
    return loops


def _library(text):
    sections = list(_sections(text))
    _header(sections, "LIBRARY_FILE")
    entries = {}
    for key, args, rows in sections:
        if key != "ELECTRICAL" or args or not rows:
            raise ValueError("Unsupported IDF library section " + key)
        package, part, units, height = _fields(rows[0], 4)
        scale = SCALE[_word(units, SCALE)]
        if (package, part) in entries:
            raise ValueError("Duplicate IDF package and part number")
        start = next((i for i, row in enumerate(rows) if row[0].upper() == "PROP"), len(rows))
        props = []
        for row in rows[start:]:
            code, name, value = _fields(row, 3)
            _word(code, ("PROP",))
            props.append([name, value])
        entries[package, part] = dict(
            package=package,
            part=part,
            height=_num(height, scale),
            outline=_outline(rows[1:start], scale),
            properties=props,
        )
    return entries


def loads(board, library=None):
    """Parse the exchange units into a board-local snapshot in mm and degrees."""
    sections = list(_sections(board))
    name, scale = _header(sections, "BOARD_FILE")
    if not sections or sections[0][0] != "BOARD_OUTLINE" or sections[-1][0] != "PLACEMENT":
        raise ValueError("Expected a board outline and final placement section")
    packages = _library(library) if library is not None else {}
    result = dict(components=[], holes=[], keepouts=[])
    seen = set()
    for key, args, rows in sections:
        if key != "PLACE_KEEPOUT" and key in seen:
            raise ValueError("Repeated IDF section " + key)
        seen.add(key)
        if key in ("BOARD_OUTLINE", "PLACE_KEEPOUT"):
            owner = _word(_fields(args, 1)[0], OWNERS)
            if not rows:
                raise ValueError("Empty IDF section " + key)
            if key == "BOARD_OUTLINE":
                result.update(
                    owner=owner,
                    thickness=_num(_fields(rows[0], 1)[0], scale),
                    outline=_outline(rows[1:], scale, True),
                )
            else:
                side, height = _fields(rows[0], 2)
                result["keepouts"].append(
                    dict(
                        owner=owner,
                        side=_word(side, ("TOP", "BOTTOM", "BOTH")),
                        height=_num(height, scale),
                        outline=_outline(rows[1:], scale),
                    )
                )
        elif key == "DRILLED_HOLES" and not args:
            for row in rows:
                d, x, y, plating, ref, use, owner = _fields(row, 7)
                result["holes"].append(
                    dict(
                        x=_num(x, scale),
                        y=_num(y, scale),
                        diameter=_num(d, scale),
                        plating=_word(plating, ("PTH", "NPTH")),
                        owner=_word(owner, OWNERS),
                        ref=ref,
                        use=use,
                    )
                )
        elif key == "PLACEMENT" and not args:
            if len(rows) % 2:
                raise ValueError("IDF placement needs a name and a position per component")
            for title, location in zip(rows[::2], rows[1::2]):
                package, part, ref = _fields(title, 3)
                x, y, offset, angle, side, status = _fields(location, 6)
                data = packages.get((package, part))
                if data is None:
                    raise ValueError("No matching IDF library envelope for " + ref)
                result["components"].append(
                    dict(
                        **data,
                        ref=ref,
                        x=_num(x, scale),
                        y=_num(y, scale),
                        offset=_num(offset, scale),
                        angle=_num(angle),
                        side=_word(side, ("TOP", "BOTTOM")),
                        status=_word(status, ("ECAD", "MCAD", "PLACED")),
                    )
                )
        else:
            raise ValueError("Unsupported IDF section " + key)
    for key, limit in LIMITS.items():
        if len(result[key]) > limit:
            raise ValueError(f"Too many IDF {key}. Limit {limit}.")
    return name, result


def _dim(number, suffix=" mm"):
    return f"{number:.13g}" + suffix


def native(data):
    """Produce explicit-unit native inputs, including on inch-based documents."""
    args = dict(
        mode="Outline",
        owner=data["owner"],
        outline=data["outline"],
        thickness=_dim(data["thickness"]),
    )
    for key in ROWS:
        args[key] = []
        for entry in data[key]:
            converted = dict(entry)
            for field, value in entry.items():
                if field in LENGTHS:
                    converted[field] = _dim(value)
                elif field == "angle":
                    converted[field] = _dim(value, " deg")
            if key == "keepouts":
                # IDF keep-out vertices are absolute. Give the native placement grip
                # a local origin on the region instead of jumping by a board offset.
                path = entry["outline"][0]
                if len(path) < 2:
                    raise ValueError("Missing IDF keep-out boundary")
                vertices = path[:-1]
                u, v = (sum(p[k] for p in vertices) / len(vertices) for k in (0, 1))
                converted.update(
                    x=_dim(u), y=_dim(v), angle=0, outline=[[[x - u, y - v, a] for x, y, a in path]]
                )
            args[key].append(converted)
    return args


def evaluate(snapshot):
    from core.units import Quantities
    from .kernel import build

    _, report, _ = build(
        "pcb_layout", {**native(snapshot), "strict": False}, Quantities("mm", {}), {}, {}
    )
    return report["layout"]


def _quote(value):
    if not value or '"' in value or not value.isprintable():
        raise ValueError("Unsupported IDF name or value")
    return '"' + value + '"'


def dumps(name, data, units="MM"):
    units = _word(units, SCALE)
    scale = SCALE[units]
    date = datetime.now().strftime("%Y/%m/%d.%H:%M:%S")

    def d(x):
        return f"{x / scale:.13g}"

    def loops(outlines):
        for i, loop in enumerate(outlines):
            for x, y, a in loop:
                yield f"{i} {d(x)} {d(y)} {a:.13g}"

    board = [
        ".HEADER",
        f'BOARD_FILE 3.0 "Ascend NX" {date} 1',
        _quote(name) + " " + units,
        ".END_HEADER",
        ".BOARD_OUTLINE " + data["owner"],
        d(data["thickness"]),
        *loops(data["outline"]),
        ".END_BOARD_OUTLINE",
    ]
    lib = [".HEADER", f'LIBRARY_FILE 3.0 "Ascend NX" {date} 1', ".END_HEADER"]
    if data["holes"]:
        board.append(".DRILLED_HOLES")
        for h in data["holes"]:
            board.append(
                " ".join(
                    (
                        d(h["diameter"]),
                        d(h["x"]),
                        d(h["y"]),
                        h["plating"],
                        _quote(h["ref"]),
                        _quote(h["use"]),
                        h["owner"],
                    )
                )
            )
        board.append(".END_DRILLED_HOLES")
    for zone in data["keepouts"]:
        board.extend(
            [
                ".PLACE_KEEPOUT " + zone["owner"],
                zone["side"] + " " + d(zone["height"]),
                *loops(zone["outline"]),
                ".END_PLACE_KEEPOUT",
            ]
        )
    board.append(".PLACEMENT")
    known = set()
    for p in data["components"]:
        pair = p["package"], p["part"]
        title = _quote(pair[0]) + " " + _quote(pair[1])
        if pair not in known:
            known.add(pair)
            lib.extend(
                [".ELECTRICAL", title + " " + units + " " + d(p["height"]), *loops(p["outline"])]
            )
            for key, value in p.get("properties", ()):
                lib.append("PROP " + _quote(key) + " " + _quote(value))
            lib.append(".END_ELECTRICAL")
        board.extend(
            [
                title + " " + _quote(p["ref"]),
                " ".join(
                    (
                        d(p["x"]),
                        d(p["y"]),
                        d(p["offset"]),
                        f"{p['angle']:.13g}",
                        p["side"],
                        p["status"],
                    )
                ),
            ]
        )
    board.append(".END_PLACEMENT")
    return "\n".join(board) + "\n", "\n".join(lib) + "\n"


def _source(path):
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("IDF input exceeds 8 MiB")
    return path.read_text(encoding="utf-8-sig")


def read(board, library=None):
    source = Path(board)
    companion = Path(library) if library is not None else source.with_suffix(".emp")
    text = _source(companion) if library is not None or companion.exists() else None
    name, snapshot = loads(_source(source), text)
    return name, evaluate(snapshot)


def write(board, name, data, units="MM", *, replace=False):
    """Validate both staged files. Restore the existing pair on replacement errors."""
    from .review import changes

    target = Path(board)
    if target.suffix.lower() != ".emn":
        raise ValueError("Choose an .emn board filename")
    files = (target, target.with_suffix(".emp"))
    for path in files:
        if path.is_symlink() or (path.exists() and (not replace or not path.is_file())):
            raise ValueError("Choose a new IDF file pair or confirm replacing both files")
    folder = mkdtemp(prefix=".pcb-", dir=target.parent)
    retain = False
    try:
        staged = tuple(Path(folder, path.name) for path in files)
        for path, text in zip(staged, dumps(name, data, units)):
            path.write_text(text, encoding="utf-8")
        title, check = read(staged[0])
        if title != name or changes(data, check):
            raise ValueError("IDF read-back differs from the active board")
        backups = []
        installed = []
        try:
            for path in files:
                if path.exists():
                    if not replace:
                        raise FileExistsError(path)
                    backup = Path(folder, path.name + ".previous")
                    os.replace(path, backup)
                    backups.append((path, backup))
            for src, dest in zip(staged, files):
                os.replace(src, dest)
                installed.append(dest)
        except OSError:
            try:
                for path in installed:
                    path.unlink(missing_ok=True)
                for path, backup in backups:
                    os.replace(backup, path)
            except OSError as exc:
                retain = True
                raise OSError(f"Could not restore the IDF pair. Recovery folder {folder}") from exc
            raise
    finally:
        if not retain:
            rmtree(folder, ignore_errors=True)
    return files
