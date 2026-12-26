"""Boolean fragments and boundary picks on exact sheet faces."""

from FreeCAD import Vector
import Part

from modeling.curves import wire
from .patches import _sheet
from modeling.sections import TOL
from modeling.surfaces import _checked, _sew, free_edges


def _parts(source, additional, tolerance):
    shapes = [*source, *additional]
    if len(shapes) < 2:
        raise ValueError("Select at least two sheets or a cutting boundary")
    _, mapping = shapes[0].generalFuse(shapes[1:], tolerance)
    pieces = []
    owners = []
    for i, face in enumerate(source):
        # General Fuse maps an unchanged disjoint input to an empty list.
        fragments = mapping[i] or [face]
        for part in fragments:
            if part.ShapeType != "Face":
                raise ValueError("The split did not yield separate face regions")
            for j, known in enumerate(pieces):
                if known.isSame(part):
                    owners[j].add(i)
                    break
            else:
                pieces.append(part)
                owners.append({i})
    return pieces, owners


def _selected(faces, points, action, tolerance):
    if action == "All":
        return list(range(len(faces)))
    if action not in ("Keep", "Discard"):
        raise ValueError("Choose Keep, Discard or All for the region selection")
    if not points:
        raise ValueError("Pick a point inside each region to keep or discard")
    chosen = set()
    for i, p in enumerate(points, 1):
        probe = Part.Vertex(p)
        found = [k for k, face in enumerate(faces) if face.distToShape(probe)[0] <= tolerance]
        if len(found) != 1:
            raise ValueError(f"Region point {i} must land inside exactly one region")
        index = found[0]
        if any(
            e.distToShape(probe)[0] <= tolerance
            for e in faces[index].Edges
            if not e.isSeam(faces[index])
        ):
            raise ValueError(f"Move region point {i} away from the boundary")
        if index in chosen:
            raise ValueError("A region was selected more than once")
        chosen.add(index)
    result = [i for i in range(len(faces)) if (i in chosen) == (action == "Keep")]
    if not result:
        raise ValueError("Keep at least one sheet region")
    return result


def _merge(sheet):
    merged = sheet.removeSplitter()
    if abs(sheet.Area - merged.Area) > max(TOL, 1e-8 * sheet.Area):
        raise ValueError("Merging faces changed the area. Retain the original seams.")
    return _checked(merged, bool(sheet.Solids))


def _manifold(faces):
    joined = Part.makeCompound(faces)
    if any(len(joined.ancestorsOfType(e, Part.Face)) > 2 for e in joined.Edges):
        raise ValueError("More than two regions meet at an edge. Pick which regions to keep.")


def sew(faces, v):
    if len(faces) < 2:
        raise ValueError("Choose at least two distinct sheet faces")
    tolerance = v.positive("tolerance")
    mode = v.raw["output"]
    if mode not in ("Sheet", "Solid", "Automatic"):
        raise ValueError("Choose Sheet, Solid or Automatic")
    if v.flag("repair_gaps"):
        from .transitions import _repair

        # Repair is opt-in because this can move the boundary control row.
        try:
            sheet = _sew(faces, False, tolerance)
        except ValueError:
            try:
                sheet = _repair(Part.makeCompound([f.copy() for f in faces]), v)
            except ValueError as exc:
                raise ValueError(
                    f"Could not close the gap within {tolerance:.6g} mm · {exc}"
                ) from exc
    else:
        sheet = _sew(faces, False, tolerance)
    if mode == "Solid" or (mode == "Automatic" and not free_edges(sheet)):
        sheet = _sew(sheet.Faces, True, tolerance)
    return _merge(sheet) if v.flag("merge_faces") else sheet


def combine(sheets, v):
    if len(sheets) < 2:
        raise ValueError("Select at least two sheet bodies")
    tol = v.positive("tolerance")
    source = []
    bodies = []
    for i, s in enumerate(sheets):
        for face in _sheet(s).Faces:
            source.append(face)
            bodies.append(i)
    pieces, owners = _parts(source, [], tol)
    indices = _selected(pieces, list(v.points("regions", 3)), v.raw["action"], tol)
    used = {bodies[i] for j in indices for i in owners[j]}
    if len(used) < len(sheets):
        raise ValueError("Retain at least one region of each selected sheet")
    retained = [pieces[i] for i in indices]
    _manifold(retained)
    result = _sew(retained, False, tol)
    return _merge(result) if v.flag("merge_faces") else result


def _project(face, curve, mode, direction):
    if mode == "On sheet":
        return curve
    if isinstance(face.Surface, Part.Plane):
        normal = face.normalAt(0, 0)
        vector = normal if mode == "Normal" else direction
        cosine = normal.dot(vector)
        if abs(cosine) < 1e-9:
            raise ValueError("The projection direction is parallel to the sheet")
        # A parallel planar boundary can be translated without fitting new splines.
        origin = face.valueAt(0, 0)
        offsets = [normal.dot(origin - p) for p in curve.discretize(Number=17)]
        if max(offsets) - min(offsets) <= TOL:
            return curve.translated(vector * (offsets[0] / cosine))
    if mode == "Normal":
        return face.project([curve])
    return face.makeParallelProjection(curve, direction)


def trim(sheet, tools, frames, v):
    raw = v.raw
    tolerance = v.positive("tolerance")
    target = _sheet(sheet).Faces
    projection = raw["projection"]
    if projection not in ("On sheet", "Normal", "Along axis"):
        raise ValueError("Choose how the cutting curve reaches the sheet")
    axis = None
    if projection == "Along axis":
        if raw["axis"] not in frames:
            raise ValueError("Select a projection axis")
        axis = Vector(*frames[raw["axis"]].z)
    cutters = []
    for i, tool in enumerate(tools, 1):
        if tool.Solids:
            raise ValueError("Select a cutting sheet or a boundary curve")
        if tool.Faces:
            selected = tool.Faces
        else:
            curve = wire(tool, "Boundary")
            if len(target) > 1 and projection != "On sheet":
                raise ValueError(
                    "Use On sheet with a multi-face target or project the boundary first"
                )
            selected = _project(target[0], curve, projection, axis).Edges
        if not selected or all(
            face.distToShape(e)[0] > tolerance for face in target for e in selected
        ):
            raise ValueError(f"Cutting boundary {i} misses the sheet")
        cutters.extend(selected)
    pieces, _ = _parts(target, cutters, tolerance)
    if len(pieces) <= len(target):
        raise ValueError("The trim boundaries must divide the sheet")
    points = list(v.points("regions", 3))
    if not points and raw["action"] != "All":
        coords = raw["keep_point"]
        if not isinstance(coords, (list, tuple)) or len(coords) != 3:
            raise ValueError("Give X, Y and Z for one region or supply the region list")
        points = [Vector(*(v.q.read(n, "length") for n in coords))]
    selected = _selected(pieces, points, raw["action"], tolerance)
    kept = [pieces[i] for i in selected]
    if v.flag("separate"):
        return _checked(kept[0] if len(kept) == 1 else Part.makeCompound(kept))
    return _sew(kept, False, tolerance)
