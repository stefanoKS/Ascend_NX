"""Resolve explicit and rule-based selections against the exact current source."""

import Part
from core.geometry_datums import face_by_token
from core.selection_rules import face_indices, neighbors, tangent as tangent, MATCH_FACE_RULES
from modeling.sections import TOL


TYPES = (
    "Body",
    "Faces",
    "Adjacent faces",
    "Tangent faces",
    "Face chain",
    "Region",
    "All faces",
    "Edges",
    "Connected faces",
    "Adjacent only",
    "Region boundary faces",
    *MATCH_FACE_RULES,
)
GROW = ("Adjacent faces", "Tangent faces", "Region", "Face chain", "Connected faces", "Adjacent only")
SURFACES = ("Original", "B-spline", "Polynomial cubic")
OPTIONS = dict(
    extract="Faces",
    boundary_faces=[],
    angle_tolerance="0.5 deg",
    cross_inner=True,
    fill_holes=False,
    reverse_faces=False,
    join_faces=True,
    surface_type="Original",
    hide_original=False,
)


def mode(raw):
    return raw.get(
        "extract",
        "Faces" if raw.get("face") else "Edges" if raw.get("edges") else "Body",
    )


def markers(target, subnames, faces):
    if isinstance(subnames, str):
        subnames = [subnames] if subnames else []
    if not isinstance(subnames, (list, tuple)) or len(subnames) > len(faces):
        raise ValueError("Choose each source face only once")
    out = []
    for name in subnames:
        if not isinstance(name, str) or not name:
            raise ValueError("Choose a face on this source")
        face = face_by_token(target, name)
        hits = [n for n, item in enumerate(faces) if item.isSame(face)]
        if len(hits) != 1:
            raise ValueError("Reselect a unique source face")
        if hits[0] in out:
            raise ValueError("Choose each face only once")
        out.append(hits[0])
    return out


def expand(target, faces, v, method):
    """Resolve persistent tokens here. The preview and rebuild then walk the same graph."""
    seeds = markers(target, v.raw["face"], faces)
    stops = markers(target, v.raw["boundary_faces"], faces)
    limit = v.number("angle_tolerance", "angle") if method == "Tangent faces" else None
    return face_indices(faces, method, seeds, stops, v.flag("cross_inner"), limit)


def shell_groups(faces):
    groups = neighbors(faces, True)
    unused = set(range(len(faces)))
    for n in range(len(faces)):
        if n not in unused:
            continue
        unused.remove(n)
        connected = [n]
        for i in connected:
            for j in groups[i]:
                if j in unused:
                    unused.remove(j)
                    connected.append(j)
        if len(connected) == 1:
            yield faces[n]
            continue
        result = Part.makeShell([faces[i] for i in connected])
        if (
            result.isNull()
            or not result.isValid()
            or len(result.Faces) != len(connected)
            or not all(any(f.isSame(faces[j]) for f in result.Faces) for j in connected)
        ):
            raise ValueError(
                "These faces cannot form one valid sheet. Clear Join adjacent faces."
            )
        yield result


def fill(face, others):
    if len(face.Wires) == 1:
        return face
    if not isinstance(face.Surface, Part.Plane):
        raise ValueError(
            "Delete holes requires planar faces with complete interior loops"
        )
    outer = face.OuterWire
    for w in face.Wires:
        if not w.isSame(outer) and any(
            e.isSame(f) for e in w.Edges for other in others for f in other.Edges
        ):
            raise ValueError("Remove the adjoining inside faces before deleting a hole")
    cap = Part.Face(face.Surface, outer)
    if cap.normalAt(0, 0).dot(face.normalAt(0, 0)) < 0:
        cap.reverse()
    if len(cap.Wires) != 1 or cap.Area < face.Area - TOL or not cap.isValid():
        raise ValueError("Cannot restore this outer boundary")
    return cap


def convert(shape, option):
    # For a trimmed plane use its original loops as the cutting tool. Turning
    # circular rims into C0 splines can leave an invalid parametric seam.
    if len(shape.Faces) == 1 and isinstance(shape.Faces[0].Surface, Part.Plane):
        source = shape.Faces[0]
        surface = source.toNurbs().Faces[0].Surface
        if option == "Polynomial cubic":
            surface.increaseDegree(3, 3)
        patches = surface.toShape().common(source).Faces
        if len(patches) != 1 or len(patches[0].Wires) != len(source.Wires):
            raise ValueError(
                "Conversion changed the face boundaries. Use the original surface."
            )
        out = patches[0]
        if out.normalAt(0, 0).dot(source.normalAt(0, 0)) < 0:
            out.reverse()
    elif option == "Polynomial cubic":
        raise ValueError(
            "Choose one planar face to create an exact polynomial cubic surface"
        )
    else:
        out = shape.toNurbs()
    if (
        len(out.Faces) != len(shape.Faces)
        or not out.isValid()
        or len(out.Wires) != len(shape.Wires)
        or abs(out.Area - shape.Area) > max(1e-6, 1e-7 * shape.Area)
        or not all(isinstance(f.Surface, Part.BSplineSurface) for f in out.Faces)
    ):
        raise ValueError(
            "Conversion changed the extracted sheet. Use the original surface."
        )
    if option == "Polynomial cubic":
        surf = out.Faces[0].Surface
        if (
            surf.isURational()
            or surf.isVRational()
            or surf.UDegree != 3
            or surf.VDegree != 3
        ):
            raise ValueError("An exact cubic surface is unavailable for this selection")
    return out


def extract(target, v, shapes=None):
    r = v.raw
    method = r["extract"]
    if method not in TYPES or r["surface_type"] not in SURFACES:
        raise ValueError("Choose a supported extraction method and surface type")
    for key in (
        "cross_inner",
        "fill_holes",
        "reverse_faces",
        "join_faces",
        "hide_original",
    ):
        v.flag(key)
    if method in ("Body", "Edges"):
        if (
            r["face"]
            or r["boundary_faces"]
            or r["fill_holes"]
            or r["reverse_faces"]
            or r["surface_type"] != "Original"
        ):
            raise ValueError("Face options require a face extraction")
        if method == "Body":
            if r["edges"]:
                raise ValueError("Clear edge picks to extract the body")
            return target
        if not r["edges"]:
            raise ValueError("Pick at least one edge")
        from .kernel import _extract

        return _extract(target, v)
    if r["edges"]:
        raise ValueError("Clear edge picks to extract faces")
    faces = target.Faces
    if method=="Region boundary faces":
        from .face_regions import select_region
        out = [select_region(target,r,v.q,shapes or {})[0]]
    else:
        indices = expand(target, faces, v, method)
        out = [faces[i] for i in indices]
    if r["fill_holes"]:
        out = [fill(f, out[:i] + out[i + 1 :]) for i, f in enumerate(out)]
    if r["reverse_faces"]:
        out = [f.reversed() for f in out]
    pieces = list(shell_groups(out)) if r["join_faces"] else out
    shape = pieces[0] if len(pieces) == 1 else Part.makeCompound(pieces)
    return (
        shape if r["surface_type"] == "Original" else convert(shape, r["surface_type"])
    )


def snapshot(doc, args, parameters):
    """An independent extraction uses the existing exact imported-body record."""
    from core.design import packed_shape
    from core.model import evaluate
    from .kernel import build

    target = args.get("target")
    if target in doc.active.facets:
        raise ValueError("Use Convert Mesh before extracting a triangulated reference")
    q = (
        doc.result.quantities
        if parameters is None
        else evaluate(doc.nodes, doc.units, parameters).quantities
    )
    shape = build("extract_geometry", args, q, doc.active.frames, doc.active.shapes)
    result = dict(brep=packed_shape(shape))
    if args.get("hide_original"):
        result["consumed_inputs"] = [target]
    return result
