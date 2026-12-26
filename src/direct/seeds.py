"""Resolve picks by support geometry in definition coordinates, never by face order."""

from math import isfinite, pi
import re

import Part

from core.cad_values import axis as read_axis, center as read_center, center_of_mass
from core.history import support_planes
from modeling.sections import TOL


def cylinder_kind(face):
    surface = face.Surface
    u, end, v, top = face.ParameterRange
    mid = ((u + end) / 2, (v + top) / 2)
    concave = face.normalAt(*mid).dot(face.valueAt(*mid) - read_center(surface)) < 0
    span = end - u
    if concave and abs(span - 2 * pi) < TOL:
        return "Bore"
    if concave and abs(span - pi) < TOL:
        return "Slot"
    if abs(span - pi / 2) < TOL:
        return "InsideRound" if concave else "Round"
    return "Inner" if concave else "Outer"


def key(face):
    s = face.Surface
    if isinstance(s, Part.Plane):
        n = face.normalAt(0, 0)
        return "Plane", (*n, n.dot(center_of_mass(face)))
    if isinstance(s, Part.Cylinder):
        # A line has no preferred origin or direction. Ignore the end
        # stations so an upstream thickness edit keeps a through-hole.
        axis = read_axis(s)
        if next(x for x in axis if abs(x) > TOL) < 0:
            axis = -axis
        center = read_center(s)
        center = center - axis * axis.dot(center)
        return cylinder_kind(face), (s.Radius, *center, *axis)
    return "", ()


def _same(a, b):
    return (
        a[0] == b[0]
        and len(a[1]) == len(b[1])
        and all(isfinite(x) and abs(x - y) <= TOL for x, y in zip(a[1], b[1]))
    )


def _encode(seed):
    kind, numbers = seed
    return " ".join([kind, *(format(x, ".16g") for x in numbers)])


def resolve(shape, seed):
    if not isinstance(seed, str) or not seed.strip():
        raise ValueError("Pick a face on the target solid")
    for name, _, face in support_planes(shape):
        if name == seed:
            return face
    kind, *numbers = seed.split()
    description = kind, tuple(float(x) for x in numbers)
    matches = [f for f in shape.Faces if _same(description, key(f))]
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous face support. Reselect the face on this target")
    return matches[0]


def face_seed(shape, subname):
    """Translate a single current viewport pick into an unambiguous persisted key."""
    if not isinstance(subname, str) or not re.fullmatch(r"Face[1-9]\d*", subname):
        raise ValueError("Pick a face on the target solid")
    index = int(subname[4:])
    if index > len(shape.Faces):
        raise ValueError("Face missing on this target. Pick again")
    picked = shape.Faces[index - 1]
    for name, _, face in support_planes(shape):
        if face.isSame(picked):
            return name
    description = key(picked)
    if not description[0]:
        raise ValueError("Pick a plane or cylindrical wall")
    seed = _encode(description)
    resolve(shape, seed)
    return seed


def saved_choice(shape,seed,options):
    """Find the same, uniquely resolved face after native B-rep rounding."""
    if not shape or not options:
        return seed
    if isinstance(seed,list):
        return [saved_choice(shape,s,options) for s in seed]
    if not isinstance(seed,str) or not seed or seed in dict(options):
        return seed
    try:
        saved = resolve(shape,seed)
    except (ValueError,Part.OCCError,RuntimeError):
        return seed
    matches = []
    for candidate,_ in options:
        if not candidate:
            continue
        try:
            if resolve(shape,candidate).isSame(saved):
                matches.append(candidate)
        except (ValueError,Part.OCCError,RuntimeError):
            continue
    return matches[0] if len(matches)==1 else seed


def face_options(shape, op, reference=False):
    """Return (persisted key, readable label) pairs for a task panel."""
    if shape is None or shape.isNull():
        return []
    allowed = {
        "radiate_face": ("Bore", "Outer"),
        "replace_blend": ("Round", "InsideRound"),
        "reorder_blends": ("Round",),
        "resize_pattern": ("Bore",),
        "cut_face": ("Bore", "Slot", "Outer"),
        "recognize_notch_blends": ("InsideRound",),
        "resize_hole": ("Bore",),
        "resize_slot": ("Slot",),
        "resize_blend": ("Round", "InsideRound"),
        "delete_face": ("Bore", "Slot", "Outer", "Round", "InsideRound"),
        "move_face": ("Plane", "Bore", "Slot", "Outer"),
        "pull_face": ("Plane", "Bore", "Slot", "Outer"),
        "offset_region": ("Plane", "Bore", "Outer"),
        "replace_face": ("Plane", "Bore", "Outer"),
        "linear_dimension": ("Plane", "Bore", "Outer"),
        "radial_dimension": ("Bore", "Outer"),
        "make_coaxial": ("Bore", "Outer"),
        "copy_face": ("Bore", "Slot", "Outer"),
        "mirror_face": ("Bore", "Slot", "Outer"),
        "pattern_face": ("Bore", "Slot", "Outer"),
        "group_faces": ("Plane", "Bore", "Slot", "Outer"),
    }.get(op, ("Plane",))
    if reference and op in ("make_coaxial", "make_tangent"):
        allowed = ("Bore", "Outer")
    if reference and op == "paste_face":
        allowed = ("Bore", "Slot", "Outer")
    if op in (
        "extract_edge",
        "sheet_faces",
        "extract_geometry",
        "iso_curve",
        "project_curve",
        "mid_surface",
        "bisector_surface",
    ):
        allowed = ("Plane", "Bore", "Slot", "Round", "InsideRound", "Inner", "Outer")
    entries = []
    if op in ("resize_chamfer", "recognize_chamfers", "recognize_notch_blends"):
        from .transitions import candidates

        return candidates(shape, op)
    supports = list(support_planes(shape))
    faces = [(key(face), face) for face in shape.Faces]
    for description, face in faces:
        kind, values = description
        if kind not in allowed or sum(_same(description, k) for k, _ in faces) != 1:
            continue
        named = next((name for name, _, item in supports if face.isSame(item)), None)
        if named:
            entries.append((named, named))
            continue
        center = ", ".join(f"{x:.5g}" if abs(x) > TOL else "0" for x in center_of_mass(face))
        size = "" if kind == "Plane" else f" R{values[0]:.5g}"
        entries.append((_encode(description), f"{kind}{size} at ({center}) mm"))
    if op == "delete_face":
        from .transitions import candidates

        entries.extend(candidates(shape, "recognize_chamfers"))
    return entries
