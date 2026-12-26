"""Append-only local snapshots of verified native projects, with no background saves."""

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import stat
from tempfile import TemporaryDirectory
from uuid import uuid4

from core.design import empty
from core.model import Document, read_project

SCHEMA = "GPT_NX/LocalRevision/1"
MAX_FILE = 256 * 1024**2
MAX_METADATA = 32 * 1024
MAX_ENTRIES = 1000
ID = re.compile(r"rev-[a-f0-9]{32}")
DIGEST = re.compile(r"[a-f0-9]{64}")


def project_key(doc):
    name = os.path.normcase(str(doc.path.absolute())) if doc.path else doc.owner
    return sha256(name.encode("utf-8")).hexdigest()


def default_folder(doc):
    if not doc.path:
        return None
    base = Path(os.environ.get("LOCALAPPDATA", Path.home()))
    key = project_key(doc)[:24]
    old = base / "GPT_NX" / "Revisions" / key
    return old if old.is_dir() else base / "Ascend_NX" / "Revisions" / key


@dataclass(frozen=True)
class Revision:
    folder: Path
    id: str
    title: str
    notes: str
    created: str
    parent: str
    project: str
    units: str
    components: int
    definitions: int
    size: int
    digest: str

    @property
    def path(self):
        return self.folder / self.id / "Project.FCStd"


@dataclass(frozen=True)
class Catalog:
    entries: tuple
    issues: tuple


def _path(path, *, directory=False, absent=False):
    path = Path(path)
    if ".." in path.parts:
        raise ValueError("Choose a local revision path without traversal")
    path = path.absolute()
    if str(path).startswith(("\\\\", "//")) or ":" in str(path)[len(path.drive) :]:
        raise ValueError("Choose a local revision path")
    for node in (*reversed(path.parents), path):
        try:
            info = node.lstat()
        except FileNotFoundError:
            if absent:
                return path
            raise ValueError("Missing revision file or folder · " + node.name) from None
        if (
            stat.S_ISLNK(info.st_mode)
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ValueError("Choose a local revision folder without links or junctions")
        expected = stat.S_ISDIR if node != path or directory else stat.S_ISREG
        if not expected(info.st_mode):
            raise ValueError("Choose a regular local revision file or folder")
    return path


def _bytes(path, limit):
    path = _path(path)
    if path.stat().st_size > limit:
        raise ValueError("Revision file exceeds the size limit")
    with path.open("rb") as handle:
        data = handle.read(limit + 1)
    if not data or len(data) > limit:
        raise ValueError("Invalid revision file size")
    return data


def _text(value, limit, notes=False):
    if (
        not isinstance(value, str)
        or len(value) > limit
        or not notes
        and not value.strip()
        or any(not x.isprintable() and not (notes and x in "\n\r\t") for x in value)
    ):
        raise ValueError(
            "Enter a printable title of 1–80 characters and notes up to 4,000 characters"
        )
    return value.strip()


def _encoded(data):
    return json.dumps(
        data, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).encode("utf-8")


def _unique(items):
    record = dict(items)
    if len(items) != len(record):
        raise ValueError("Duplicate revision property")
    return record


def _entry(folder, uid):
    if not isinstance(uid, str) or not ID.fullmatch(uid):
        raise ValueError("Choose a valid revision ID")
    try:
        raw = _bytes(folder / uid / "revision.json", MAX_METADATA)
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
        if (
            not isinstance(data, dict)
            or data.pop("seal", None) != sha256(_encoded(data)).hexdigest()
        ):
            raise ValueError("Changed revision details")
        if data.pop("schema") != SCHEMA:
            raise ValueError("Unsupported revision format")
        entry = Revision(folder, **data)
        moment = datetime.fromisoformat(entry.created)
        if (
            entry.id != uid
            or entry.units not in ("mm", "in")
            or moment.tzinfo is None
            or not DIGEST.fullmatch(entry.digest)
            or not DIGEST.fullmatch(entry.project)
            or entry.parent != ""
            and (not ID.fullmatch(entry.parent) or entry.parent == uid)
            or any(type(n) is not int for n in (entry.size, entry.components, entry.definitions))
            or not 1 <= entry.size <= MAX_FILE
            or not 0 <= entry.components <= 100000
            or not 1 <= entry.definitions <= 20000
        ):
            raise ValueError("Invalid revision identity, parent, units or counts")
        _text(entry.title, 80)
        _text(entry.notes, 4000, True)
        if _path(entry.path).stat().st_size != entry.size:
            raise ValueError("Revision size changed")
        return entry
    except (
        KeyError,
        TypeError,
        UnicodeError,
        AttributeError,
        RecursionError,
        OverflowError,
    ) as exc:
        raise ValueError("Invalid revision metadata") from exc


def catalog(folder):
    """Read only local headers and file sizes. Geometry loads only on an explicit action."""
    folder = _path(folder, directory=True, absent=True)
    if not folder.exists():
        return Catalog((), ())
    items = []
    issues = []
    with os.scandir(folder) as files:
        for n, file in enumerate(files):
            if n >= MAX_ENTRIES * 2:
                raise ValueError("Choose a dedicated folder with fewer revision entries")
            if not file.name.startswith("rev-"):
                continue
            if len(items) + len(issues) >= MAX_ENTRIES:
                raise ValueError("Use up to 1,000 revisions per folder")
            try:
                items.append(_entry(folder, file.name))
            except (OSError, ValueError) as exc:
                issues.append(file.name + " · " + str(exc))
    known = {r.id: r for r in items}
    for item in items:
        if item.parent and item.parent not in known:
            issues.append(item.title + " · Parent revision unavailable")
    items.sort(key=lambda item: (item.created, item.id), reverse=True)
    return Catalog(tuple(items), tuple(issues))


def verify(entry):
    if _entry(entry.folder, entry.id) != entry:
        raise ValueError("The revision changed. Refresh the list before continuing.")
    native = _bytes(entry.path, MAX_FILE)
    if sha256(native).hexdigest() != entry.digest:
        raise ValueError("Revision contents changed. Choose another snapshot.")
    return native


def snapshot(doc, folder, title, notes="", *, parent=None):
    """Save the current inputs, including unsaved edits, without changing the open document."""
    name = _text(title, 80)
    note = _text(notes, 4000, True)
    folder = _path(folder, directory=True, absent=True)
    history = catalog(folder)
    if len(history.entries) + len(history.issues) >= MAX_ENTRIES:
        raise ValueError("Choose another folder for further snapshots")
    if any(r.title.casefold() == name.casefold() for r in history.entries):
        raise ValueError("Choose a different revision title")
    if parent is not None:
        if parent not in history.entries:
            raise ValueError("Select a valid parent from this folder")
        verify(parent)
    folder.mkdir(parents=True, exist_ok=True)
    _path(folder, directory=True)
    uid = "rev-" + uuid4().hex
    with TemporaryDirectory(prefix=".saving-", dir=folder) as temporary:
        work = Path(temporary) / uid
        work.mkdir()
        native = work / "Project.FCStd"
        doc.save(native, recovery=True)
        data = _bytes(native, MAX_FILE)
        values = dict(
            schema=SCHEMA,
            id=uid,
            title=name,
            notes=note,
            created=datetime.now(timezone.utc).isoformat(timespec="microseconds"),
            project=project_key(doc),
            parent=parent.id if parent else "",
            units=doc.units,
            components=len(doc.model.occurrences),
            definitions=len(doc.design),
            digest=sha256(data).hexdigest(),
            size=len(data),
        )
        values["seal"] = sha256(_encoded(values)).hexdigest()
        with (work / "revision.json").open("xb") as stream:
            stream.write(_encoded(values))
            stream.flush()
            os.fsync(stream.fileno())
        _entry(work.parent, uid)
        work.rename(folder / uid)
    return _entry(folder, uid)


def source(entry):
    """The native reader accepts only validated project data. Never open a host object from an archive."""
    meta, nodes = read_project(BytesIO(verify(entry)))
    design = meta.get("design", empty())
    if meta["units"] != entry.units or len(design) != entry.definitions:
        raise ValueError("Revision details do not match its project")
    return dict(
        name=entry.title,
        design=design,
        units=meta["units"],
        nodes=nodes,
        parameters=meta["parameters"],
        report=None,
    )


def document(entry):
    data = source(entry)
    result = Document(data["units"])
    try:
        result.commit(
            result.plan_design(data["design"], nodes=data["nodes"], parameters=data["parameters"])
        )
        if len(result.model.occurrences) != entry.components:
            raise ValueError("Revision component count changed during regeneration")
        return result
    except Exception:
        result.close()
        raise


def restore(doc, entry, *, other_project=False):
    if project_key(doc) != entry.project and not other_project:
        raise ValueError(
            "This revision came from a different project location. Confirm the target first."
        )
    if entry.units != doc.units:
        raise ValueError("Choose a revision with the same project units")
    data = source(entry)
    change = doc.plan_design(data["design"], nodes=data["nodes"], parameters=data["parameters"])
    if len(change.model.occurrences) != entry.components:
        raise ValueError("Revision component count changed during regeneration")
    if change.model.owners.get(doc.work) != doc.target:
        raise ValueError("Make the root the Work Part before restoring a different branch")
    return change


def reuse(doc, entry, *, offset=(0, 0, 0), name=""):
    from assembly.components.parts_placement import place
    from core.frames import Frame

    if len(offset) != 3:
        raise ValueError("Enter three placement distances")
    frame = Frame(tuple(doc.result.quantities.read(n, "length") for n in offset))
    return place(doc, source=source(entry), frame=frame, name=name or entry.title)
