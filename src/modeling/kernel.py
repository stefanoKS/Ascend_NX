"""Exact, non-mutating Part geometry for a single modeling feature.

Inputs are unresolved expressions and references. All resulting shapes are
in the owning part's coordinates, independent of the current view and WCS.
"""

from itertools import product
from math import isclose, pi, tan

from FreeCAD import Vector
import Part

from core.cad_values import bounds,center_of_mass
from core.frames import ABS, children
from .fields import ADVANCED, CURVES, DEFAULTS, DERIVED, PATCHES, REFINEMENTS, SURFACES, TRANSITIONS
from .picks import picked_edges
from .sections import Inputs, TOL, sketch, sweep

_ABSOLUTE = {"ABS": ABS, **{"ABS." + name: frame for name, frame in children(ABS).items()}}


def _solid(shape, label):
    if shape.isNull() or not shape.Solids or shape.Volume <= TOL**3 or not shape.isValid():
        raise ValueError(f"{label} requires a valid solid with positive volume")
    if len(shape.Solids) == 1:
        return shape.Solids[0]
    return shape


def _boolean(target, tool, mode):
    target, tool = _solid(target, "Target"), _solid(tool, "Tool")
    if mode == "Unite":
        result = target.fuse(tool)
        if len(result.Solids) >= len(target.Solids) + len(tool.Solids):
            raise ValueError("Choose bodies that join across a face or overlapping volume")
    elif mode == "Subtract":
        result = target.cut(tool)
        if result.Volume >= target.Volume or isclose(result.Volume, target.Volume, rel_tol=1e-13):
            raise ValueError("The tool does not remove material from the target")
    elif mode == "Intersect":
        result = target.common(tool)
    else:
        raise ValueError("Choose Unite, Subtract or Intersect for two solid bodies")
    return _solid(result.removeSplitter(), mode)


def _trim(target, tool, keep):
    """Split with the actual sheet. Short or missed cutters cannot trim the target."""
    if tool.Solids or not tool.Faces:
        raise ValueError("Trim requires a sheet as its tool")
    if len(target.Solids) != 1:
        raise ValueError("Choose one solid body to trim")
    split, _ = target.generalFuse([tool])
    parts = split.Solids
    if len(parts) != 2:
        raise ValueError("The sheet must split the target into exactly two solids")
    if len(tool.Faces) == 1 and isinstance(tool.Faces[0].Surface, Part.Plane):
        face = tool.Faces[0]
        normal, anchor = face.normalAt(0, 0), center_of_mass(face)
        if keep in ("Origin", "Opposite"):
            side = -normal.dot(anchor)
            if abs(side) <= TOL:
                raise ValueError("The origin lies on the sheet. Choose Positive or Negative")
            positive = (side > 0) == (keep == "Origin")
        else:
            positive = keep == "Positive"
        retained = [s for s in parts if (normal.dot(center_of_mass(s) - anchor) > 0) == positive]
        if len(retained) != 1:
            raise ValueError("Cannot distinguish the retained side of the trim")
        return retained[0]
    if keep not in ("Origin", "Opposite"):
        raise ValueError("For curved sheets choose Origin or Opposite")
    at_origin = [s for s in parts if s.isInside(Vector(), TOL, False)]
    if len(at_origin) != 1:
        raise ValueError("For a curved trim one resulting region must contain the part origin")
    return next(s for s in parts if s.isSame(at_origin[0]) == (keep == "Origin"))


def _entry(target, values, plane):
    """Find the first real face along the drill line, even on a stepped blank."""
    point = Vector(*plane.point((values.number("x"), values.number("y"), 0)))
    normal = Vector(*plane.z)
    if values.flag("reverse"):
        normal = -normal
    box = bounds(target)
    corners = product((box.XMin, box.XMax), (box.YMin, box.YMax), (box.ZMin, box.ZMax))
    distances = [normal.dot(Vector(*xyz) - point) for xyz in corners]
    start = point + normal * (max(distances) + 1)
    end = point + normal * (min(distances) - 1)
    hits = target.section(Part.makeLine(start, end)).Vertexes
    if len(hits) < 2:
        raise ValueError("The hole center must lie over the target body")
    entry = max((v.Point for v in hits), key=normal.dot)
    # A support published by this target must stay on the selected face.
    on_target = values.raw["plane"].startswith(values.raw["target"] + ".")
    if "z" in values.raw or (on_target and not values.flag("reverse")):
        z = values.number("z") if "z" in values.raw else 0
        level = Vector(*plane.point((0, 0, z)))
        if abs(normal.dot(entry - level)) > TOL:
            raise ValueError("The selected hole entry face is missing at this level")
    faces = [face for face in target.Faces if face.isInside(entry, TOL, True)]
    if len(faces) != 1 or not isinstance(faces[0].Surface, Part.Plane):
        raise ValueError("Place the hole inside a single planar support face")
    if normal.dot(faces[0].normalAt(0, 0)) < 1 - 1e-9:
        raise ValueError("The hole direction must be perpendicular to the entry face")
    return entry, -normal, (entry - end).Length


def _hole(target, values, plane):
    entry, direction, extent = _entry(target, values, plane)
    radius = values.positive("diameter") / 2
    depth = extent if values.flag("through") else values.positive("depth")
    cutter = Part.makeCylinder(radius, depth, entry, direction)
    style = values.choice("style")
    if style != "Simple":
        head = values.positive("head_diameter") / 2
        if head <= radius + TOL:
            raise ValueError("Head diameter must exceed the hole diameter")
        if style == "Counterbore":
            reach = values.positive("head_depth")
        else:
            angle = values.number("angle", "angle")
            if not 0 < angle < pi:
                raise ValueError("Countersink angle must be between 0 and 180 degrees")
            reach = (head - radius) / tan(angle / 2)
        if not TOL < reach < depth:
            raise ValueError("The head must be shallower than the hole")
        if style == "Counterbore":
            cap = Part.makeCylinder(head, reach, entry, direction)
        else:
            cap = Part.makeCone(head, radius, reach, entry, direction)
        cutter = cutter.fuse(cap)
    return _boolean(target, cutter, "Subtract")


def _removed(base, target):
    removed = _solid(base.cut(target), "Cut feature")
    if not isclose(base.Volume - target.Volume, removed.Volume, rel_tol=1e-8, abs_tol=1e-7):
        raise ValueError("The selected base must be the solid before the cut")
    return removed


def _pattern(base, target, values, axis):
    count = values.number("count", None)
    if not count.is_integer() or not 2 <= count <= 1000:
        raise ValueError("Pattern count must be an integer between 2 and 1000")
    pitch = values.number("pitch")
    if abs(pitch) <= TOL:
        raise ValueError("Pattern pitch must be nonzero")
    removed = _removed(base, target)
    for i in range(1, int(count)):
        cutter = removed.translated(Vector(*axis.z) * (pitch * i))
        target = _boolean(target, cutter, "Subtract")
    return target


def _detail(op, target, values):
    edges = picked_edges(target, values.points("edges", 3)) or target.Edges
    if op == "fillet":
        return target.makeFillet(values.positive("radius"), edges)
    return target.makeChamfer(values.positive("distance"), edges)


def _build(op, args, q, frames, shapes):
    if op=="thicken":
        from .surface.thicken import build as thicken
        return thicken(args,q,_ABSOLUTE | frames,shapes)
    if op=="law_extension" and args.keys() - DEFAULTS[op].keys():
        from .surface.law_extension import build as extend
        return extend(args,q,_ABSOLUTE | frames,shapes)
    if op=="boolean" and args.keys() - DEFAULTS[op].keys() - {"retain_tool","retain_target"}:
        from .boolean_regions import build as boolean_regions
        return boolean_regions(args,q,shapes)
    if op in ("sweep", "swept", "through_curves", "curve_mesh") and args.keys() - DEFAULTS[op].keys():
        from .sweep.sweep_options import build as guided
        return guided(op, args, q, _ABSOLUTE | frames, shapes)
    if op=="point_set":
        from .curve.point_sets import build as point_set
        return point_set(DEFAULTS[op] | args,q,_ABSOLUTE | frames,shapes)
    if op == "combine_sheets":
        from .surface.surface_options import build as build_combined

        return build_combined(op, args, q, frames, shapes)
    raw = DEFAULTS[op] | args
    values = Inputs(raw, q)

    def frame(key):
        ref = raw[key]
        if not isinstance(ref, str) or ref not in frames and ref not in _ABSOLUTE:
            raise ValueError(f"Missing {key} reference {ref}")
        return frames[ref] if ref in frames else _ABSOLUTE[ref]

    def reference(ref, key):
        if not isinstance(ref, str) or ref not in shapes or shapes[ref].isNull():
            raise ValueError(f"Missing {key} reference {ref}")
        return shapes[ref]

    def shape(key):
        return reference(raw[key], key)

    def many(key):
        refs = raw[key]
        if not isinstance(refs, (list, tuple)) or not refs:
            raise ValueError(f"Select an ordered list of {key}")
        return [reference(ref, f"{key} item {i}") for i, ref in enumerate(refs, 1)]

    if op in ADVANCED:
        from .advanced import advanced

        return advanced(op, values, shape, frame)
    if op in REFINEMENTS:
        from .refine import refine

        return refine(op, shape("source"), values)
    if op in TRANSITIONS:
        from .surface.transitions import transition

        return transition(op, values, shape, frame)
    if op in DERIVED:
        from .derived import build_derived

        return build_derived(op, values, frame, shape)
    if op in PATCHES:
        from .surface.patches import build_patch

        return build_patch(op, values, frame, shape)
    if op == "helix" and args.keys() - DEFAULTS[op].keys():
        from .curve.helix_options import build as helix_with_options

        return helix_with_options(values, _ABSOLUTE | frames, shapes)
    if op == "composite" and args.keys() - DEFAULTS[op].keys():
        from .curve.composite_path import build as composite_path

        return composite_path(values, shapes)
    if op == "divide_curve" and args.keys() - DEFAULTS[op].keys():
        from .curve.curve_division import build as divide_path

        return divide_path(values, _ABSOLUTE | frames, shapes)
    if op == "bridge":
        from .surface import bridge

        if bridge.extended(raw):
            return bridge.build(values, _ABSOLUTE | frames, shapes)
    if op == "studio_spline":
        from .curve.studio_spline import build as studio_spline

        return studio_spline(values, _ABSOLUTE | frames, shapes)
    if op in CURVES:
        from .curves import build_curve

        return build_curve(op, values, frame, shape, many)
    if op in SURFACES:
        from .surfaces import build_surface

        result = build_surface(op, values, frame, shape, many)
        if "boolean" in raw and values.choice("boolean") != "New":
            return _boolean(shape("target"), result, values.choice("boolean"))
        return result
    if op == "sketch":
        return sketch(raw["elements"], frame("plane"), q)
    if op in ("extrude", "revolve"):
        direction = frame("plane" if op == "extrude" else "axis")
        result = sweep(op, values, shape("section"), direction)
        mode = values.choice("boolean")
        if mode == "New":
            return result
        if values.choice("output") != "Solid":
            raise ValueError("Use New for sheet output")
        return _boolean(shape("target"), result, mode)
    if op in ("block", "sphere", "cone", "cylinder"):
        from .primitives import build as primitive
        return primitive(op,args,q,frames,shapes)
    if op == "mirror":
        if "method" in args:
            from .detail.part_mirror import build as mirror_part

            return mirror_part(op, args, q, _ABSOLUTE | frames, shapes)
        target = shape("target")
        source = _removed(shape("base"), target) if raw["base"] else target
        plane = frame("plane")
        reflected = source.mirror(Vector(*plane.o), Vector(*plane.z))
        return _boolean(target, reflected, "Subtract") if raw["base"] else reflected
    target = _solid(shape("target"), "Target")
    if op == "trim":
        return _trim(target, shape("tool"), values.choice("keep"))
    if op == "hole":
        return _hole(target, values, frame("plane"))
    if op == "pattern":
        return _pattern(_solid(shape("base"), "Base"), target, values, frame("axis"))
    if op == "boolean":
        return _boolean(target, shape("tool"), values.choice("boolean"))
    if op in ("chamfer", "fillet"):
        return _detail(op, target, values)
    raise ValueError(f"Unknown modeling operation {op}")


def build(op: str, args: dict, q, frames: dict, shapes: dict) -> Part.Shape:
    """Regenerate one feature from prior frames and exact shapes, without committing."""
    if op not in DEFAULTS or not isinstance(args, dict):
        raise ValueError(f"Unsupported modeling command or inputs for {op}")
    try:
        result = _build(op, args, q, frames, shapes)
        if result.isNull() or not result.isValid():
            raise ValueError("The inputs did not produce valid geometry")
        return result
    except (Part.OCCError, RuntimeError, TypeError, IndexError, ArithmeticError) as exc:
        raise ValueError(f"{op} failed · {exc}") from exc
