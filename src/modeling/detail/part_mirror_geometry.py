"""Local work-part collections and exact placements for Mirror Geometry."""

from math import dist

import Part
from FreeCAD import Vector

from core.cad_values import point
from core.frames import Frame, along, basis, cross, dot, mul, sub
from core.geometry_datums import edge_by_token, edge_token, face_by_token, face_token

PLANES = ("Existing", "Point and normal", "Three points", "Midplane")
CSYS = ("XY", "YZ", "ZX")
DATUMS = ("point", "axis", "plane", "csys")


def placement(v, frames, *, offset=True):
    args = v.raw

    def get(key, label, default=""):
        ref = args.get(key, default)
        if not ref or ref not in frames:
            raise ValueError(f"Select an existing {label}")
        return frames[ref]

    mode = args.get("plane_method", "Existing")
    if mode in ("Existing", "Midplane"):
        key = args.get("plane", "ABS.YZ")
        child = key.partition(".")[2]
        if (key == "ABS" or child in ("X", "Y", "Z", "O", "CSYS")
                or child.startswith(("Axis", "Point")) or key not in frames):
            raise ValueError("Reselect an existing mirror plane")
        f = frames[key]
        if mode == "Midplane":
            second = get("end_plane", "second parallel plane")
            if abs(dot(f.z, second.z)) < 1 - 1e-10:
                raise ValueError("Choose two parallel planes for the midplane")
            gap = dot(sub(second.o, f.o), f.z)
            if abs(gap) < 1e-8:
                raise ValueError("Midplane supports coincide")
            f = f.offset((0, 0, gap / 2), (0, 0, 0))
    elif mode == "Point and normal":
        origin = (get("origin", "point").o if args.get("origin")
                  else tuple(v.number(k) for k in ("x", "y", "z")))
        normal = (get("direction", "normal axis").z if args.get("direction")
                  else tuple(v.number(k, None) for k in ("nx", "ny", "nz")))
        f = along(origin, normal)
    elif mode == "Three points":
        a, b, c = [get(k, "point").o for k in ("origin", "start_ref", "end_ref")]
        f = basis(a, sub(b, a), sub(c, a))
    else:
        raise ValueError("Choose a mirror plane method")
    if v.flag("reverse"):
        f = f.reversed()
    if offset and "offset" in args:
        f = f.offset((0, 0, v.number("offset")), (0, 0, 0))
    return f


def datum_frame(source, plane, method):
    def reflected(vec):
        return sub(vec, mul(plane.z, 2 * dot(plane.z, vec)))

    x, y, z = map(reflected, (source.x, source.y, source.z))
    if method == "XY":
        z = cross(x, y)
    elif method == "YZ":
        x = cross(y, z)
    elif method == "ZX":
        y = cross(z, x)
    else:
        raise ValueError("Select the two coordinate axes to mirror")
    return Frame(plane.reflect(source.o), x, y, z)


def pick(shapes, uid):
    owner, _, subname = uid.partition(":")
    if owner not in shapes:
        raise ValueError("Choose an earlier object in the work part")
    shape = shapes[owner]
    if not subname:
        return [owner, "whole", ""]
    if subname.startswith("Face"):
        return [owner, "face", face_token(shape, subname)]
    if subname.startswith("Edge"):
        return [owner, "edge", edge_token(shape, subname)]
    if subname.startswith("Vertex"):
        # Require a unique coordinate on rebuild. Never bind a different vertex by index.
        return [owner, "vertex", list(point(shape.getElement(subname)))]
    raise ValueError("Pick a body, face, edge or vertex")


def collection(items):
    owners, refs = [], []
    for uid, kind, token in items:
        keys = refs if kind in DATUMS else owners
        if uid not in keys:
            keys.append(uid)
    return dict(target=owners[0] if owners else "", targets=owners[1:],
                point_refs=refs, geometry=items)


def objects(args, keys):
    items = args.get("geometry", [[k, "whole", ""] for k in keys])
    if not isinstance(items, (list, tuple)) or not 1 <= len(items) <= 100:
        raise ValueError("Choose between 1 and 100 objects to mirror")
    seen = []
    for item in items:
        if not isinstance(item, (list, tuple)) or len(item) != 3:
            raise ValueError("Reselect the geometry")
        uid, kind, token = item
        if uid not in keys or kind not in (*DATUMS, "whole", "face", "edge", "vertex"):
            raise ValueError("Reselect the missing mirror object")
        if (kind in DATUMS) != (uid in args.get("point_refs", [])):
            raise ValueError("Select a matching datum or geometry reference")
        if item in seen or any(uid == k and (kind in (*DATUMS, "whole") or t == "whole")
                               for k, t, _ in seen):
            raise ValueError("Select each object once. Remove the whole object to pick details")
        seen.append(item)
    if set(keys) != {k for k, _, _ in items}:
        raise ValueError("Reselect the geometry owners")
    if sum(kind == "csys" for _, kind, _ in items) > 1:
        raise ValueError("Mirror one coordinate system per result")
    return items


def _detail(shape, kind, token):
    if kind == "face":
        return face_by_token(shape, token)
    if kind == "edge":
        return edge_by_token(shape, token)
    if kind == "vertex":
        matches = [v for v in shape.Vertexes if dist(tuple(point(v)), token) < 1e-7]
        if len(matches) != 1:
            raise ValueError("Vertex moved or became ambiguous. Reselect it or use a datum point")
        return matches[0]
    return shape


def geometry(shapes, keys, v, plane, frames):
    args = v.raw
    if args.get("source") or args.get("join", "None") != "None":
        raise ValueError("Use Bodies to join mirrored solids or sheets")
    result = []
    for key, kind, token in objects(args, keys):
        if kind in DATUMS:
            f = datum_frame(frames[key], plane, args.get("csys_method", "YZ") if kind == "csys" else "YZ")
            # Reference graphics belong to the decoration layer. Only the origin is a BREP point.
            item = Part.Vertex(Vector(*f.o))
        else:
            original = _detail(shapes[key], kind, token)
            if kind == "whole" and key in args.get("_helices", {}):
                from modeling.kernel import build
                raw = args["_helices"][key]
                original = build("helix", dict(raw, left=not raw.get("left", False)),
                                 v.q, frames, shapes)
            item = original.mirror(Vector(*plane.o), Vector(*plane.z))
            item.check(True)
        result.append(item)
    return result[0] if len(result) == 1 else Part.makeCompound(result)


def datum_supports(built, fid, args, plane, slots, wires):
    whole = []
    for key, kind, token in objects(args, slots):
        if kind == "whole":
            whole.append(key)
            continue
        if kind not in DATUMS and kind != "vertex":
            continue
        if kind == "vertex":
            pos = point(_detail(built.shapes[key], kind, token))
            # A vertex can share its owner with other vertices. No index-dependent name.
            if sum(k == key and t == kind for k, t, _ in args["geometry"]) > 1:
                continue
            f = Frame(plane.reflect(tuple(pos)))
            kind = "point"
        else:
            f = datum_frame(built.frames[key], plane,
                            args.get("csys_method", "YZ") if kind == "csys" else "YZ")
        suffix = str(slots[key] + 1)
        if kind == "csys":
            name = "CSYS"
            for direction, size in zip((f.x, f.y, f.z), (12, 10, 8)):
                wires.append(Part.makeLine(Vector(*f.o), Vector(*f.o) + Vector(*direction) * size))
        elif kind == "axis":
            name = "Axis98" + suffix
            wires.append(Part.makeLine(*[Vector(*f.point((0, 0, z))) for z in (-10, 10)]))
        elif kind == "plane":
            name = "Datum" + suffix
            wires.append(Part.makePolygon([Vector(*f.point((x, y, 0))) for x, y in
                                           ((-8,-8), (8,-8), (8,8), (-8,8), (-8,-8))]))
        else:
            name = "Point" + suffix
        built.anchors[fid + "." + name] = f
    return whole
