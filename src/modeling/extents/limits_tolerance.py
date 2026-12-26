"""Opt-in working distance for profile closure and OCCT Boolean operations."""

from math import isclose

import Part

from core.cad_values import point
from modeling.kernel import _solid
from modeling.sections import TOL


def prepare(section, v):
    """Bridge only the two free ends of a nearly closed, unambiguous wire.

    Use a real straight return, without moving the source or increasing the
    topology tolerances on neighboring edges. Never bridge an intended wall.
    """
    tolerance = v.positive("tolerance")
    if tolerance > 1:
        raise ValueError("Use a distance tolerance up to 1 mm")
    if (v.raw["output"] != "Solid" or v.raw["offset_mode"] != "Single"
            or v.raw["closure"] != "As drawn" or v.raw["region"] != "All"):
        return section
    wires = section.copy().makeWires("Gap").Wires
    if len(wires) != 1 or wires[0].isClosed():
        return section
    wire = wires[0]
    vertices = wire.OrderedVertexes
    a, b = point(vertices[0]), point(vertices[-1])
    gap = (b - a).Length
    if gap > tolerance or gap <= TOL:
        return section
    if gap * 2 >= wire.Length:
        raise ValueError("The open profile is too short to close with this tolerance")
    closed = Part.makeCompound([wire, Part.makeLine(b, a)]).makeWires("Return")
    if len(closed.Wires) != 1 or not closed.Wires[0].isClosed():
        raise ValueError("The distance tolerance does not close this section")
    closed.check(True)
    return closed


def combine(target, tool, mode, tolerance):
    """Use OCCT fuzzy Booleans only for an explicitly dimensioned tolerance."""
    target, tool = _solid(target, "Target"), _solid(tool, "Tool")
    if mode == "Unite":
        result = target.fuse(tool, tolerance)
        if len(result.Solids) >= len(target.Solids) + len(tool.Solids):
            raise ValueError("The bodies do not join at the selected tolerance")
    elif mode == "Subtract":
        result = target.cut(tool, tolerance)
        if result.Volume >= target.Volume or isclose(result.Volume, target.Volume, rel_tol=1e-13):
            raise ValueError("The tool does not remove material from the target")
    elif mode == "Intersect":
        result = target.common(tool, tolerance)
    else:
        raise ValueError("Choose Unite, Subtract or Intersect")
    result = _solid(result.removeSplitter(), mode)
    result.check(True)
    return result
