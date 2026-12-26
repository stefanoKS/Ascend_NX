"""Oriented stock enclosing all selected bodies with independently editable gaps."""

from FreeCAD import Vector
import Part

from core.rigid import inverse
from modeling.sections import placed
from .panel import nonnegative
from .solids import volume


def tooling_box(targets, frame, v):
    undo = inverse(frame)
    bounds = []
    for item in targets:
        if not item.Solids or sum(len(s.Faces) for s in item.Solids) != len(item.Faces):
            raise ValueError("Select solid bodies for the tooling box")
        # Evaluate the BRep in stock coordinates. A rotated world bounding
        # rectangle or the display triangles would overestimate the stock.
        local = placed(item.copy(), undo)
        bounds.append(local.optimalBoundingBox(False, False))
    start = []
    size = []
    for axis in "xyz":
        low = min(getattr(box, axis.upper() + "Min") for box in bounds)
        high = max(getattr(box, axis.upper() + "Max") for box in bounds)
        start.append(low - nonnegative(v, axis + "_minus"))
        size.append(high + nonnegative(v, axis + "_plus") - start[-1])
    stock = Part.makeBox(*size, Vector(*start))
    return volume(placed(stock, frame), size[0] * size[1] * size[2])
