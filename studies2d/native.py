"""Named, editable setup recipes. Solves are explicit and never run on open."""

from dataclasses import dataclass
import FreeCAD  # noqa: F401  Register the bundled Part module for direct script use.
import Part
from core.cad_values import point
from core.design import valid_name, feature, packed_shape
from core.frames import Frame, ZERO, cross, dot, mul, sub, unit
from core.geometry_datums import face_by_token
from core.rigid import inverse
from modeling.sections import Inputs, placed
from .mechanics import Case

MODES = ("plane_stress", "material_layout")
DEFAULTS = dict(
    source="",
    face="Top",
    axis="",
    thickness="1 mm",
    young=70000,
    poisson=0.3,
    columns=24,
    rows=8,
    fixed="Left",
    fixture="Clamp",
    loaded="Right",
    load_start=0,
    load_end=1,
    fx=0,
    fy=-100,
)
EPS = 1e-6


@dataclass
class Prepared:
    frame: Frame
    case: Case
    layout: object = None

    def position(self, x, y):
        return self.frame.point((float(x), float(y), 0))


def _rectangle(face, direction):
    if (
        not isinstance(face.Surface, Part.Plane)
        or len(face.Wires) != 1
        or len(face.Edges) != 4
        or any(not isinstance(edge.Curve, Part.Line) for edge in face.Edges)
    ):
        raise ValueError("Choose a rectangular planar face without holes")
    normal = tuple(face.normalAt(0, 0))
    choices = []
    for edge in face.Edges:
        a, b = (tuple(point(v)) for v in edge.Vertexes)
        vector = unit(sub(b, a))
        if next(k for k in vector if abs(k) > EPS) < 0:
            vector = mul(vector, -1)
        choices.append(vector)
    if direction:
        x = unit(
            sub(direction, mul(normal, dot(direction, normal))), "Study X projected into the face"
        )
    else:
        x = max(
            choices,
            key=lambda v: tuple(round(abs(k), 9) for k in v) + tuple(round(k, 9) for k in v),
        )
    frame = Frame(ZERO, x, cross(normal, x), normal)
    box = placed(face.copy(), inverse(frame)).optimalBoundingBox(False)
    w, h = box.XLength, box.YLength
    if (
        min(w, h) <= EPS
        or abs(face.Area - w * h) > EPS * w * h
        or any(min(abs(dot(v, x)), abs(dot(v, frame.y))) > EPS for v in choices)
    ):
        raise ValueError("Align local X with an edge of a rectangle")
    return frame.offset((box.XMin, box.YMin, box.ZMin), ZERO), w, h


def prepare(built, q, mode, args):
    if mode not in MODES:
        raise ValueError("Choose a 2D study")
    raw = {**DEFAULTS, **args}
    v = Inputs(raw, q)
    key = raw["source"]
    if key not in built.shapes or key in built.facets:
        raise ValueError("Missing study geometry. Reselect a work part rectangle")
    shape = built.shapes[key]
    face = face_by_token(shape, raw["face"])
    axis = raw["axis"]
    if axis and axis not in built.frames:
        raise ValueError("Missing local X reference")
    frame, w, h = _rectangle(face, built.frames[axis].z if axis else None)
    if shape.Solids:
        box = placed(shape.copy(), inverse(frame)).optimalBoundingBox(False)
        t = box.ZLength
        if (
            len(shape.Solids) != 1
            or len(shape.Faces) != 6
            or abs(box.ZMax) > EPS
            or abs(box.XLength - w) > EPS
            or abs(box.YLength - h) > EPS
            or abs(shape.Volume - w * h * t) > EPS * w * h * t
            or any(not isinstance(f.Surface, Part.Plane) for f in shape.Faces)
        ):
            raise ValueError("Use one unperforated rectangular prism or a planar rectangle")
    elif len(shape.Faces) == 1:
        t = v.positive("thickness")
    else:
        raise ValueError("Use a single rectangular sheet")
    case = Case(
        w,
        h,
        t,
        nx=v.count("columns", 2, 256),
        ny=v.count("rows", 2, 256),
        fixture=raw["fixture"],
        fixed=raw["fixed"],
        loaded=raw["loaded"],
        young=v.number("young", None),
        poisson=v.number("poisson", None),
        fx=v.number("fx", None),
        fy=v.number("fy", None),
        start=v.number("load_start", None),
        end=v.number("load_end", None),
    )
    case.check()
    prep = Prepared(frame, case)
    if mode == "material_layout":
        from .layout import settings

        prep.layout = settings(case, args, q)
    return prep


def validate(mode, args):
    if mode not in MODES or not isinstance(args, dict):
        raise ValueError("Invalid 2D study")
    fields = set(DEFAULTS)
    if mode == "material_layout":
        from .layout import DEFAULTS as extra

        fields.update(extra)
        fields.add("protected_grid")
    if set(args) - fields:
        raise ValueError("Unexpected 2D study settings")
    for key, value in args.items():
        if key == "protected":
            if (
                not isinstance(value, list)
                or len(value) > 2400
                or any(
                    not isinstance(cell, list)
                    or len(cell) != 2
                    or any(type(v) is not int for v in cell)
                    for cell in value
                )
            ):
                raise ValueError("Invalid protected cells")
        elif key in ("source", "axis", "face", "fixture", "fixed", "loaded"):
            if not isinstance(value, str):
                raise ValueError("Invalid 2D study reference")
        elif type(value) not in (int, float, str):
            raise ValueError("Invalid 2D study value")


def evaluate(design, model, q):
    model.study_issues = []
    for pid, part in design.items():
        records = part.get("studies2d", [])
        if not isinstance(records, list) or len(records) > 32:
            raise ValueError("Use at most 32 studies in a work part")
        names = set()
        for entry in records:
            if not isinstance(entry, dict) or set(entry) != {"mode", "name", "args"}:
                raise ValueError("Invalid 2D study record")
            name = valid_name(entry["name"])
            if name.casefold() in names:
                raise ValueError("Choose unique study names")
            names.add(name.casefold())
            validate(entry["mode"], entry["args"])
            try:
                prepare(model.parts[pid], q, entry["mode"], entry["args"])
            except (ValueError, RuntimeError, ArithmeticError) as exc:
                model.study_issues.append((pid, name + " · " + str(exc)))


def plan(doc, mode, name, args, *, original=None, reference=None):
    design = doc.design
    part = design[doc.target]
    records = part.setdefault("studies2d", [])
    i = next((i for i, r in enumerate(records) if r["name"] == original), None)
    if original is not None and (i is None or records[i]["mode"] != mode):
        raise ValueError("Reselect the study to edit")
    if args is None:
        if reference is not None:
            raise ValueError("Remove the study without creating a reference")
        if i is None:
            raise ValueError("Select a saved study to remove")
        records.pop(i)
        if not records:
            part.pop("studies2d")
    else:
        validate(mode, args)
        if mode == "material_layout" and args.get("protected") and not args.get("protected_grid"):
            mesh = prepare(doc.active, doc.result.quantities, mode, args).case
            args = dict(args, protected_grid=f"{mesh.nx}x{mesh.ny}")
        record = dict(name=valid_name(name.strip()), mode=mode, args=args)
        if i is None:
            records.append(record)
        else:
            records[i] = record
        if reference is not None:
            if mode != "material_layout" or len(reference.Solids) != 1 or not reference.isValid():
                raise ValueError("Choose a checked material layout solid")
            title = name.strip()[:78] + " · Reference " + str(len(part["features"]) + 1)
            part["features"].append(
                feature("imported", title, dict(brep=packed_shape(reference)), construction=True)
            )
    change = doc.plan_design(design)
    if args is not None:
        prepare(change.model.parts[doc.target], change.result.quantities, mode, args)
    return change
