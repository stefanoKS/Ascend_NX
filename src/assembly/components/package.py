"""Opt-in portable project packages. Ordinary native files remain self-contained.

The user chooses a manifest. Only bounded, data-only records at the specified
local package layout are read. A selected replacement must match both the
record identity and its exact revision. Digests detect changes, not authorship.
The adjacent native copy is independent and never opened by this reader.
"""

from dataclasses import dataclass, field
from hashlib import sha256
import json
from math import isfinite
import os
from pathlib import Path
import re
import stat
from tempfile import TemporaryDirectory

from core.design import ROOT, valid_name
from core.model import Document


SCHEMA = "GPT_NX/Package/1"
MAX_DEFINITIONS = 4096
MAX_MANIFEST = 8 * 1024**2
MAX_MEMBER = 64 * 1024**2
MAX_TOTAL = 256 * 1024**2
_ID = re.compile(r"root|P[0-9a-f]{32}")
_DATUM = re.compile(r"D[0-9a-f]{32}")


def _bytes(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode(
        "utf-8"
    )


def _revision(header):
    data = {k: v for k, v in header.items() if k != "revision"}
    return sha256(_bytes(data)).hexdigest()


def _unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("Duplicate package property")
        result[key] = value
    return result


def _decode(raw):
    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise ValueError("Invalid package JSON · " + str(exc)) from exc
    if not isinstance(obj, dict):
        raise ValueError("Expected a package record")
    stack = [(obj, 0)]
    total = 0
    while stack:
        item, depth = stack.pop()
        total += 1
        if depth > 100 or total > 2_000_000:
            raise ValueError("Package data exceeds nesting or item limits")
        if isinstance(item, dict):
            stack.extend((v, depth + 1) for v in item.values())
        elif isinstance(item, list):
            stack.extend((v, depth + 1) for v in item)
        elif isinstance(item, float) and not isfinite(item):
            raise ValueError("Invalid package number")
    return obj


def _local(path, directory=False):
    """Refuse redirecting filesystem entries, network paths and nonregular files."""
    path = Path(path).absolute()
    if (
        str(path).startswith(("\\\\", "//"))
        or ".." in path.parts
        or ":" in str(path)[len(path.drive) :]
    ):
        raise ValueError("Choose a local package path without traversal")
    for part in (*reversed(path.parents), path):
        info = part.lstat()
        if (
            stat.S_ISLNK(info.st_mode)
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ValueError("Package paths cannot use links, junctions or reparse points")
    if not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)):
        raise ValueError("Select a regular local package file or folder")
    return path


def _read(path, limit, *, exact=False):
    path = _local(path)
    if exact and path.stat().st_size != limit:
        raise ValueError("Definition identity or revision mismatch")
    if path.suffix.lower() != ".json" or path.stat().st_size > limit:
        raise ValueError("Choose a JSON record within the package size limit")
    with path.open("rb") as handle:
        raw = handle.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Package record exceeds the size limit")
    return raw


def _validate(header):
    required = {"schema", "units", "parameters", "datums", "definitions", "revision"}
    if set(header) != required or header["schema"] != SCHEMA or header["units"] not in ("mm", "in"):
        raise ValueError("Unsupported package manifest or units")
    params = header["parameters"]
    if not isinstance(params, dict) or any(
        not isinstance(v, list) or len(v) != 2 for v in params.values()
    ):
        raise ValueError("Invalid package parameter table")
    datums = header["datums"]
    if (
        not isinstance(datums, list)
        or any(not isinstance(k, str) or not _DATUM.fullmatch(k) for k in datums)
        or len(set(datums)) != len(datums)
    ):
        raise ValueError("Invalid or duplicate package datum identity")
    records = header["definitions"]
    if not isinstance(records, list) or not 1 <= len(records) <= MAX_DEFINITIONS:
        raise ValueError(f"Package must contain 1–{MAX_DEFINITIONS} definitions")
    expected = {}
    total = 0
    for r in records:
        if not isinstance(r, dict) or set(r) != {"id", "name", "path", "size", "sha256"}:
            raise ValueError("Invalid package directory entry")
        uid = r["id"]
        valid_name(r["name"])
        if not isinstance(uid, str) or not _ID.fullmatch(uid) or uid in expected:
            raise ValueError("Invalid or duplicate definition identity")
        if r["path"] != f"definitions/{uid}.json":
            raise ValueError("Expected a portable relative definition path")
        if not isinstance(r["sha256"], str) or not re.fullmatch("[0-9a-f]{64}", r["sha256"]):
            raise ValueError("Invalid definition digest")
        if type(r["size"]) is not int or not 1 <= r["size"] <= MAX_MEMBER:
            raise ValueError("Definition exceeds the package member size limit")
        total += r["size"]
        if total > MAX_TOTAL:
            raise ValueError("Package exceeds the total size limit")
        expected[uid] = r
    if ROOT not in expected:
        raise ValueError("Missing package assembly root")
    if header["revision"] != _revision(header):
        raise ValueError("Package manifest revision mismatch")
    return expected


def _member(entry, path):
    raw = _read(path, entry["size"], exact=True)
    if len(raw) != entry["size"] or sha256(raw).hexdigest() != entry["sha256"]:
        raise ValueError("Definition identity or revision mismatch")
    obj = _decode(raw)
    if set(obj) != {"id", "part", "nodes"} or obj["id"] != entry["id"]:
        raise ValueError("Wrong definition identity")
    part, nodes = obj["part"], obj["nodes"]
    if (
        not isinstance(part, dict)
        or part.get("name") != entry["name"]
        or not isinstance(nodes, dict)
    ):
        raise ValueError("Invalid part or datum data")
    for key in ("features", "components", "mates", "groups"):
        if not isinstance(part.get(key), list) or not all(isinstance(r, dict) for r in part[key]):
            raise ValueError("Invalid definition history")
    if not isinstance(part.get("datums"), list) or any(
        not _DATUM.fullmatch(k) or not isinstance(v, dict) for k, v in nodes.items()
    ):
        raise ValueError("Invalid definition datum")
    if (entry["id"] == ROOT and part["datums"]) or (
        entry["id"] != ROOT and part["datums"] != list(nodes)
    ):
        raise ValueError("Incorrect local datum ownership")
    return obj


@dataclass
class Package:
    path: Path
    header: dict
    entries: dict
    records: dict = field(default_factory=dict)
    issues: dict = field(default_factory=dict)
    relocated: set = field(default_factory=set)

    def locate(self, uid, path, *, confirm=False):
        """Check the selected file again on confirmation. Never write to the source."""
        if uid not in self.issues:
            raise ValueError("Choose an unresolved definition")
        member = _member(self.entries[uid], path)
        if confirm is True:
            self.records[uid] = member
            self.relocated.add(uid)
            del self.issues[uid]
        return self.entries[uid]["name"]

    def stage(self):
        """Regenerate every definition before exposing a self-contained insertion source."""
        if self.issues or self.entries.keys() != self.records.keys():
            raise ValueError("Resolve all missing or mismatched definitions before importing")
        nodes = {}
        design = {}
        for uid in self.entries:
            item = self.records[uid]
            if nodes.keys() & item["nodes"].keys():
                raise ValueError("Duplicate datum across part definitions")
            nodes.update(item["nodes"])
            design[uid] = item["part"]
        if set(nodes) != set(self.header["datums"]):
            raise ValueError("Missing or unexpected package datum")
        nodes = {key: nodes[key] for key in self.header["datums"]}
        d = Document(self.header["units"])
        try:
            d.commit(d.plan_design(design, nodes=nodes, parameters=self.header["parameters"]))
            return dict(
                name=design[ROOT]["name"],
                design=d.design,
                nodes=d.nodes,
                units=d.units,
                parameters=d.meta["parameters"],
                report=None,
            )
        except (
            KeyError,
            AttributeError,
            TypeError,
            IndexError,
            RecursionError,
            ArithmeticError,
        ) as exc:
            raise ValueError("Invalid native dependency data") from exc
        finally:
            d.close()


def load(manifest, progress=None):
    """Read data under one explicitly selected local manifest, with no external search."""
    path = Path(manifest).absolute()
    header = _decode(_read(path, MAX_MANIFEST))
    entries = _validate(header)
    package = Package(path, header, entries)
    for i, (uid, entry) in enumerate(entries.items()):
        if progress and progress(i, len(entries)) is False:
            raise ValueError("Package inspection canceled")
        try:
            package.records[uid] = _member(entry, path.parent / entry["path"])
        except FileNotFoundError:
            package.issues[uid] = "Missing definition"
        except (OSError, ValueError) as exc:
            package.issues[uid] = str(exc)
    return package


def export(doc, destination, progress=None):
    """Write into a new folder only after a complete, verified staging pass."""
    target = Path(destination).absolute()
    parent = _local(target.parent, directory=True)
    if target.name in ("", ".", "..") or ":" in target.name or os.path.lexists(target):
        raise ValueError("Choose a new package folder. Existing files are kept unchanged")
    epoch = doc.owner, doc.revision, doc.work
    graph, nodes = doc.design, doc.nodes
    if len(graph) > MAX_DEFINITIONS:
        raise ValueError("Too many package definitions")
    owned = {k for p in graph.values() for k in p["datums"]}
    entries = []
    header = dict(
        schema=SCHEMA,
        units=doc.units,
        parameters=doc.meta["parameters"],
        datums=list(nodes),
        definitions=entries,
    )

    def check(i):
        if progress and progress(i, len(graph) + 2) is False:
            raise ValueError("Package export canceled")
        if epoch != (doc.owner, doc.revision, doc.work):
            raise ValueError("Project changed. Export the package again")

    with TemporaryDirectory(dir=parent, prefix=".package-") as temp:
        stage = Path(temp) / "ready"
        (stage / "definitions").mkdir(parents=True)
        total = 0
        for i, (uid, part) in enumerate(graph.items()):
            check(i)
            if not _ID.fullmatch(uid):
                raise ValueError("Invalid project identity")
            keys = [key for key in nodes if key not in owned] if uid == ROOT else part["datums"]
            raw = _bytes(dict(id=uid, part=part, nodes={key: nodes[key] for key in keys}))
            path = f"definitions/{uid}.json"
            total += len(raw)
            if len(raw) > MAX_MEMBER or total > MAX_TOTAL:
                raise ValueError("Project exceeds package size limits")
            entries.append(
                dict(
                    id=uid,
                    name=part["name"],
                    path=path,
                    size=len(raw),
                    sha256=sha256(raw).hexdigest(),
                )
            )
            (stage / path).write_bytes(raw)
        check(len(graph))
        header["revision"] = _revision(header)
        _validate(header)
        data = _bytes(header)
        if len(data) > MAX_MANIFEST:
            raise ValueError("Package manifest exceeds the size limit")
        manifest = stage / "manifest.json"
        manifest.write_bytes(data)
        verified = load(manifest).stage()
        if (
            verified["design"] != graph
            or verified["nodes"] != nodes
            or verified["parameters"] != header["parameters"]
        ):
            raise ValueError("Package verification changed the project")
        doc.save(stage / "Project.FCStd", recovery=True)
        check(len(graph) + 1)
        if os.path.lexists(target):
            raise ValueError("The package destination is already in use")
        stage.rename(target)
    return target / "manifest.json"
