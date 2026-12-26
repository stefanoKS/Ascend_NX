"""A build is an independent placement of solved geometry, never an assembly pose edit."""

from dataclasses import dataclass, field
from itertools import combinations
from math import ceil
import Part

from assembly.components.deform import component_state
from core.frames import ABS, Frame, ZERO
from core.rigid import compose, inverse
from direct.seeds import face_seed
from modeling.sections import Inputs, placed
from .frames import EPS, boundary, downward, threshold
from .supports import overlap, supports


DEFAULTS = dict(
    frame="ABS",
    frame_path="",
    scope="Group",
    path="",
    source="",
    width="250 mm",
    length="250 mm",
    height="250 mm",
    thickness="0.2 mm",
    x=0,
    y=0,
    z=0,
    rotation=0,
    angle=45,
    offset="2 mm",
    style="Round",
    diameter="2 mm",
    pitch="10 mm",
    clearance=0,
)
STYLES = ("Round", "Square", "Block")
SCOPES = ("Group", "Body")


@dataclass
class Build:
    # The tray frame maps build coordinates back to the Work Part. All shapes
    # below are in build coordinates, with the bed centered at Z=0.
    frame: Frame = ABS
    bodies: dict = field(default_factory=dict)
    faces: dict = field(default_factory=dict)
    candidates: dict = field(default_factory=dict)
    supports: dict = field(default_factory=dict)
    height: float = 0
    lift: float = 0
    center: tuple = (0, 0)
    layers: int = 0
    size: tuple = ()
    curved: int = 0
    unavailable: int = 0
    area: float = 0
    error: str = ""

    @property
    def volume(self):
        return sum(s.Volume for s in self.supports.values())


def members(design, model, pid):
    """Use the installed state of children relative to this nominal work definition."""

    def visit(part, built, path, pose, title):
        yield path, built, pose, title
        for c in design[part]["components"]:
            cid = c["id"]
            if cid in built.poses:
                yield from visit(
                    c["definition"],
                    component_state(built, model.parts, c),
                    (path + "/" if path else "") + cid,
                    compose(pose, built.poses[cid]),
                    title + c["name"] + " / ",
                )

    yield from visit(pid, model.parts[pid], "", ABS, "")


def sources(design, model, pid):
    for path, built, pose, title in members(design, model, pid):
        for fid, r in built.outputs.items():
            shape = built.shapes[fid]
            if not r.get("construction") and shape.Solids:
                yield (path, fid), shape, pose, title + r["name"]


def validate(raw):
    if not isinstance(raw, dict) or set(raw) - set(DEFAULTS) - {"faces"}:
        raise ValueError("Invalid build setup")
    for key, value in raw.items():
        if key == "faces":
            continue
        if key in ("frame", "frame_path", "scope", "path", "source", "style"):
            valid = type(value) is str
        else:
            valid = type(value) in (int, float, str)
        if not valid:
            raise ValueError("Invalid build field " + key)
    if raw.get("scope", "Group") not in SCOPES or raw.get("style", "Round") not in STYLES:
        raise ValueError("Unknown build scope or support style")
    faces = raw.get("faces", [])
    if (
        not isinstance(faces, list)
        or len(faces) > 64
        or any(
            not isinstance(item, list)
            or len(item) != 3
            or not all(isinstance(v, str) for v in item)
            or not item[1]
            or not item[2]
            for item in faces
        )
    ):
        raise ValueError("Store up to 64 selected build faces")
    if len({tuple(t) for t in faces}) != len(faces):
        raise ValueError("Select each support face once")


def _arrange(design, model, pid, data, v):
    axes = None
    for path, built, pose, _ in members(design, model, pid):
        if path == data["frame_path"]:
            f = built.frames.get(data["frame"])
            if f:
                axes = compose(pose, f)
                break
    if not axes:
        raise ValueError("Missing build coordinate system. Reselect the orientation")
    # The entered angle turns the part counterclockwise on the stationary bed.
    direction = axes.offset(ZERO, (0, 0, -v.number("rotation", "angle")))
    selected = []
    for key, shape, pose, title in sources(design, model, pid):
        if data["scope"] == "Group" or key == (data["path"], data["source"]):
            selected.append((key, shape, pose, title))
            if len(selected) > 128:
                raise ValueError("Limit a tray to 128 outputs or select one body")
    if not selected:
        raise ValueError("Select a work part with an active solid or reselect the build body")
    boxes = [
        boundary(placed(shape.copy(), compose(inverse(direction), pose)))
        for _, shape, pose, _ in selected
    ]
    x = (min(b.XMin for b in boxes) + max(b.XMax for b in boxes)) * 0.5
    y = (min(b.YMin for b in boxes) + max(b.YMax for b in boxes)) * 0.5
    lift = v.number("z")
    if lift < 0:
        raise ValueError("Lift must be zero or positive")
    origin = (x - v.number("x"), y - v.number("y"), min(b.ZMin for b in boxes) - lift)
    return direction.offset(origin, ZERO), selected


def build(design, model, pid, q, raw):
    validate(raw)
    data = {**DEFAULTS, **raw}
    v = Inputs(data, q)
    width, length, height = (v.positive(k) for k in ("width", "length", "height"))
    margin = v.number("offset")
    layer = v.positive("thickness")
    if max(width, length, height) > 1e6 or min(width, length) <= 2 * margin or margin < 0:
        raise ValueError("Check tray size and edge margin")
    if layer > height:
        raise ValueError("Layer thickness exceeds the build volume height")
    cosine = threshold(v)
    frame, items = _arrange(design, model, pid, data, v)
    tray = Build(
        frame=frame,
        size=(width, length, height),
        lift=v.number("z"),
        center=(v.number("x"), v.number("y")),
    )
    for (path, fid), source, pose, title in items:
        local = compose(inverse(frame), pose)
        shape = placed(source.copy(), local)
        b = boundary(shape)
        if (
            max(abs(b.XMin), abs(b.XMax)) > width / 2 - margin + EPS
            or max(abs(b.YMin), abs(b.YMax)) > length / 2 - margin + EPS
            or b.ZMax > height + EPS
        ):
            raise ValueError(title + " exceeds the build volume or edge margin")
        tray.height = max(tray.height, b.ZMax)
        tray.bodies[path, fid] = shape
        for i, face in enumerate(source.Faces, 1):
            if not isinstance(face.Surface, Part.Plane):
                tray.curved += 1
                continue
            candidate = placed(face.copy(), local)
            if not downward(candidate, cosine) or boundary(candidate).ZMax <= EPS:
                continue
            tray.area += candidate.Area * -candidate.normalAt(0, 0).z
            try:
                seed = face_seed(source, f"Face{i}")
            except ValueError:
                tray.unavailable += 1
                continue
            key = path, fid, seed
            tray.faces[key] = candidate
            tray.candidates[key] = f"{title} · {seed if ' ' not in seed else 'Face ' + str(i)}"
    tray.layers = ceil(tray.height / layer - 1e-9)
    solids = [s for b in tray.bodies.values() for s in b.Solids]
    if len(solids) > 256:
        raise ValueError("Limit a build group to 256 solids")
    for first, second in combinations(solids, 2):
        if overlap(first, second):
            raise ValueError("Build solids overlap. Check component placement or choose one body")
    keys = [tuple(row) for row in data.get("faces", [])]
    if any(k not in tray.faces for k in keys):
        raise ValueError(
            "A support face is missing or no longer faces the bed. Clear or reselect supports"
        )
    made = supports(tray.bodies.values(), [tray.faces[k] for k in keys], v)
    tray.supports = dict(zip(keys, made))
    return tray


def evaluate(design, model, q):
    """Retain stale recipes for explicit repair without applying any stale geometry."""
    model.trays = {}
    for pid, p in design.items():
        if "build_tray" not in p:
            continue
        raw = p["build_tray"]
        validate(raw)
        try:
            model.trays[pid] = build(design, model, pid, q, raw)
        except (ValueError, RuntimeError, ArithmeticError, Part.OCCError) as exc:
            model.trays[pid] = Build(error=str(exc))


def plan(doc, settings, *, parameters=None):
    """Replace the Work Part recipe or remove it with None. Validate before commit."""
    design = doc.design
    part = design[doc.target]
    if settings is None:
        if "build_tray" not in part:
            raise ValueError("No build tray to remove")
        part.pop("build_tray")
    else:
        validate(settings)
        part["build_tray"] = settings
    change = doc.plan_design(design, parameters=parameters)
    if settings is not None and (error := change.model.trays[doc.target].error):
        raise ValueError(error)
    return change
