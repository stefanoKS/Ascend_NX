"""Read-only inspections of definition-local BReps in displayed-part coordinates."""

import FreeCAD  # noqa: F401  Registers the Part module with the embedded interpreter.

from core.rigid import compose
from core.frames import mul
from .properties import compare, mass_properties, measure, minimum_distance, section
from .sampling import continuity, curve_comb, deviation, examine, face_map
from .selection import occurrence, resolve
from .quality import reflection_lines, wall_thickness

PAIRS = {"minimum_distance", "compare_bodies", "face_continuity", "deviation_analysis"}
SAMPLED = {
    "reflection_lines",
    "wall_thickness",
    "curve_comb",
    "surface_curvature",
    "face_continuity",
    "draft_analysis",
    "deviation_analysis",
}


def evaluate(
    doc,
    kind,
    first="",
    second="",
    *,
    axis="ABS.Z",
    plane="ABS.XY",
    offset=0,
    reverse=False,
    density=None,
    samples=15,
    threshold="2 mm",
    bands=8,
    rotation="20 deg",
):
    q = doc.result.quantities
    if kind == "mass_properties":
        selected = occurrence(doc, first, True) if first in doc.model.world else resolve(doc, first)
        return mass_properties(selected, q.read(density, None) if density is not None else None)
    a = resolve(doc, first)
    if kind in PAIRS:
        if not second:
            raise ValueError("Pick the second object.")
        if first == second:
            raise ValueError("Select two different objects.")
        b = resolve(doc, second)
    if kind in SAMPLED:
        n = q.read(samples, None)
        if not n.is_integer() or not 3 <= n <= 60:
            raise ValueError("Choose 3 to 60 samples.")
        n = int(n)
    if kind == "measure_geometry":
        return measure(a)
    if kind == "wall_thickness":
        owner, sep, sub = first.partition(":Face")
        body = resolve(doc, owner) if sep else a
        return wall_thickness(body, n, q.read(threshold, "length"), int(sub) if sep else None)
    if kind == "reflection_lines":
        count = q.read(bands, None)
        if not count.is_integer() or not 2 <= count <= 32:
            raise ValueError("Choose 2 to 32 reflection bands.")
        return reflection_lines(a, n, int(count), q.read(rotation, "angle"))
    if kind == "minimum_distance":
        return minimum_distance(a, b)
    if kind == "compare_bodies":
        return compare(a, b)
    if kind == "examine_geometry":
        return examine(a)
    if kind == "section_analysis":
        if plane not in doc.active.frames:
            raise ValueError("Select a valid cutting plane.")
        frame = compose(doc.model.world[doc.work], doc.active.frames[plane])
        return section(a, frame, q.read(offset, "length"))
    if kind == "curve_comb":
        return curve_comb(a, n)
    if kind == "surface_curvature":
        return face_map(a, n)
    if kind == "draft_analysis":
        if axis not in doc.active.frames:
            raise ValueError("Select a valid pull axis.")
        direction = doc.model.world[doc.work].vector(doc.active.frames[axis].z)
        return face_map(a, n, mul(direction, -1) if reverse else direction)
    if kind == "face_continuity":
        return continuity(a, b, n)
    if kind == "deviation_analysis":
        return deviation(a, b, n)
    raise ValueError("Unknown analysis command.")
