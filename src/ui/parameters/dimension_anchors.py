"""Witness lines for editing several features while keeping the final bodies visible."""

from core.cad_values import bounds, center
from core.feature_inputs import section_center, section_plane, section_source, sketch_plane
from core.frames import ABS, Frame
from modeling.fields import DEFAULTS
from ui.commands.modeling.primitive_tasks import METHODS, dimension_lines


def _sketch(args, path, model, q):
    if path[0] != "elements":
        return
    plane = sketch_plane(args, model.frames, q)
    element = args["elements"][path[1]]
    if path[2] == "points":
        pt = element["points"][path[3]]
        x, y = (q.read(v, "length") for v in pt)
    else:
        x, y = (q.read(element.get(k, 0), "length") for k in ("x", "y"))

    def at(u, v):
        return plane.point((u, v, 0))

    pt = at(x, y)
    if path[2] in ("width", "height") and element["type"] == "rectangle":
        w, h = (q.read(element[k], "length") for k in ("width", "height"))
        return (pt, at(x + w, y), 0, 56) if path[2] == "width" else (pt, at(x, y + h), -70, 0)
    if path[2] == "diameter" and element["type"] == "circle":
        r = q.read(element["diameter"], "length") / 2
        return at(x - r, y), at(x + r, y), 0, -55
    if path[2] in ("x2", "y2"):
        pt = at(*(q.read(element[k], "length") for k in ("x2", "y2")))
    return pt, pt, 0, 0


def _axial(model, uid, args, op, records, q):
    lines = {}
    if op == "extrude":
        origin = section_center(section_source(args["section"], model.shapes))
        base = (
            model.frames[args["direction"]]
            if args.get("direction")
            else section_plane(args, records, model.frames, q)
        )
        axis = Frame(origin, base.x, base.y, base.z)
        end = (
            q.read(args.get("end", 10), "length")
            if args.get("limit", "Value") in ("Value", "From Start", "Symmetric")
            else None
        )
        if args.get("limit") == "Symmetric":
            lines["end"] = (axis.point((0, 0, -end / 2)), axis.point((0, 0, end / 2)), 90, 0)
        else:
            if args.get("start_limit", "Value") == "Value":
                start = axis.point((0, 0, q.read(args.get("start", 0), "length")))
                lines["start"] = (origin, start, -90, 0)
            if end is not None and args.get("limit", "Value") == "Value":
                lines["end"] = (origin, axis.point((0, 0, end)), 90, 0)
    if op in ("hole", "threaded_hole"):
        axis = model.anchors.get(uid + ".Axis")
        if axis:
            r = q.read(args.get("diameter", 10), "length") / 2
            if op == "hole" and args.get("fastener", "Custom") == "Custom":
                lines["diameter"] = (axis.point((-r, 0, 0)), axis.point((r, 0, 0)), 0, -68)
            plane = model.frames.get(args.get("plane", "ABS.XY"), ABS)
            x, y, z = plane.local_point(axis.o)
            lines["x"] = (plane.point((0, 0, z)), plane.point((x, 0, z)), 0, 58)
            lines["y"] = (plane.point((x, 0, z)), axis.o, -90, 0)
            lines["point"] = axis.o
    return lines


def witnesses(entries, records, model, q):
    """A parameter without a physical span uses a leader to its feature."""
    cache = {}
    positions = ((88, -62), (-94, 56), (96, 60), (-102, -65), (0, 96), (0, -102))
    result = {}
    for i, (key, item) in enumerate(entries.items()):
        uid = item.owner
        feature = records.get(uid, {})
        op, args = feature.get("op"), feature.get("args", {})
        if uid not in cache:
            shape = model.shapes.get(uid)
            frame = model.frames.get(uid)
            anchor = (
                frame.o
                if frame
                else tuple(center(bounds(shape)))
                if shape and not shape.isNull()
                else None
            )
            lines = {}
            try:
                if op in METHODS:
                    raw = DEFAULTS[op] | args
                    if op == "block" and args.get("method") not in (None, METHODS[op][0]):
                        raw.pop("length", None)
                    base = dimension_lines(op, raw, model, lines, q)
                    anchor = base.base.o
                elif op in ("extrude", "hole", "threaded_hole"):
                    lines = _axial(model, uid, args, op, records, q)
                    anchor = lines.pop("point", anchor)
            except (ValueError, RuntimeError, KeyError, ArithmeticError):
                # A valid shape may lack a drawing frame, e.g. a section on an imported face.
                lines = {}
            cache[uid] = (anchor, lines)
        anchor, lines = cache[uid]
        witness = lines.get(item.path[0])
        if op == "sketch":
            witness = _sketch(args, item.path, model, q)
        if witness and (witness[2] or witness[3]):
            result[key] = witness
        else:
            point = witness[0] if witness else anchor
            if point is not None:
                result[key] = (point, point, *positions[i % len(positions)])
    return result
