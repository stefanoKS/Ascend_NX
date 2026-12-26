"""Resolve actual planar and round supports and explicit STEP edge directions."""

from math import dist

from core.cad_values import axis
from core.frames import along, mul, unit, sub
from core.topology import axis_reference, encode, same_line, sphere_reference


def edge_kind(key):
    tag = key.partition(".")[2]
    if tag.startswith("Line direction "):
        return "Line direction"
    if tag.startswith("Rim axis "):
        return "Rim axis"
    return ""


def _edge(edge):
    import Part

    curve = edge.Curve
    if isinstance(curve, Part.Circle):
        normal = unit(tuple(axis(curve)))
        if next(x for x in normal if abs(x) > 1e-8) < 0:
            normal = mul(normal, -1)
        origin = tuple(curve.Location)
        return "Rim axis", origin + normal + (curve.Radius,), along(origin, normal)
    if isinstance(curve, Part.Line) and edge.Length > 1e-7:
        a, b = sorted(tuple(edge.valueAt(t)) for t in (edge.FirstParameter, edge.LastParameter))
        return "Line direction", a + b, along(a, sub(b, a))
    return None


def resolve(state, key):
    """A missing or duplicated exact edge is reported. Never guess a nearby replacement."""
    kind = edge_kind(key)
    if not kind:
        return state.frames[key]
    feature, _, suffix = key.partition(".")
    fields = suffix[len(kind) + 1 :].split(",")
    if len(fields) != (7 if kind == "Rim axis" else 6):
        raise ValueError("Choose a valid rim or straight edge")
    values = tuple(float(s) for s in fields)
    hits = []
    for edge in state.shapes[feature].Edges:
        candidate = _edge(edge)
        if candidate and candidate[0] == kind and dist(candidate[1], values) < 1e-7:
            hits.append(candidate[2])
    if len(hits) != 1:
        raise ValueError("The edge is missing or ambiguous. Select it again.")
    return hits[0]


def picked(state, fid, subname, kind, *, about=False):
    """Return a persistent local role for a selected face or edge."""
    import Part
    from core.history import face_reference

    shape = state.shapes.get(fid)
    if shape is None:
        raise ValueError("Pick geometry on an immediate component or the work part")
    axis_only = about or kind in ("Coaxial", "Concentric", "Slide", "Hinge", "Cylindrical")
    plane_only = not about and kind in ("Touch", "Align", "Center", "Distance", "Planar")
    if (
        subname.startswith("Face")
        and subname[4:].isdecimal()
        and 1 <= int(subname[4:]) <= len(shape.Faces)
    ):
        face = shape.Faces[int(subname[4:]) - 1]
        if isinstance(face.Surface,Part.Sphere) and not about and kind in ("Auto Align","Coincident","Ball"):
            return sphere_reference(state,fid,face)
        if isinstance(face.Surface, (Part.Cylinder, Part.Cone)) and not plane_only:
            return axis_reference(state, fid, face)
        if axis_only:
            raise ValueError(
                "Select a cylindrical or conical face, a circular rim or a straight edge"
            )
        return face_reference(fid, shape, subname)
    if (
        not plane_only
        and subname.startswith("Edge")
        and subname[4:].isdecimal()
        and 1 <= int(subname[4:]) <= len(shape.Edges)
    ):
        edge = shape.Edges[int(subname[4:]) - 1]
        data = _edge(edge)
        if data:
            tag, values, frame = data
            if tag == "Rim axis" and kind in ("Coaxial", "Slide", "Auto Align"):
                matches = {
                    axis_reference(state, fid, face)
                    for face in shape.Faces
                    if isinstance(face.Surface, (Part.Cylinder, Part.Cone))
                    and any(item.isSame(edge) for item in face.Edges)
                }
                matches = {key for key in matches if same_line(frame, state.frames[key])}
                if len(matches) == 1:
                    return next(iter(matches))
            key = fid + "." + tag + " " + encode(values)
            resolve(state, key)
            return key
    if plane_only:
        raise ValueError("Pick an unambiguous planar face")
    raise ValueError("Pick a planar or round face, straight edge or circular rim")
