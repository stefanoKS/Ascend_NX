"""Local XY witnesses for additional planar section cells, shared by both sweeps."""

from collections import defaultdict
from math import fsum, isclose

import Part
from FreeCAD import Vector

from modeling.sections import TOL

MAX_CELLS = 128


def locate(profile, support, row, q):
    if not isinstance(row, (tuple, list)) or len(row) != 2:
        raise ValueError("Enter local X and Y for this region")
    if any(type(n) not in (int, float, str) for n in row):
        raise ValueError("Enter two lengths for this region")
    x, y = [q.read(n, "length") for n in row]
    point = Vector(*support.point((x, y, 0)))
    return profile.pick(profile.project(point))


def selected(profile, support, args, q):
    """Resolve every point anew. No face numbers or partition order are saved."""
    from .region_guard import validate

    rows = args.get("region_points", [])
    if not isinstance(rows, (tuple, list)) or len(rows) >= MAX_CELLS:
        raise ValueError(f"Use at most {MAX_CELLS} region points including the first pick")
    guards = args.get("region_guards", [])
    if not isinstance(guards, list) or (guards and len(guards) != len(rows) + 1):
        raise ValueError("Supply one region reference for each inside point")
    if support is None:
        raise ValueError("Choose a section plane for the region coordinates")
    cells = []
    seen = {}
    for i, row in enumerate([(args["region_x"], args["region_y"]), *rows], 1):
        try:
            cell = locate(profile, support, row, q)
            if guards:
                validate(profile, support, cell, guards[i - 1])
        except (ValueError, TypeError, ArithmeticError) as exc:
            raise ValueError(f"Region {i} · {exc}") from exc
        if id(cell) in seen:
            raise ValueError(f"Region {i} repeats region {seen[id(cell)]}. Move or remove the point")
        seen[id(cell)] = i
        cells.append(cell)
    return cells


def _occurrences(shapes):
    """Count exact OCCT identities, accounting for orientation and hash collisions."""
    by_hash = defaultdict(list)
    for shape in shapes:
        bucket = by_hash[shape.hashCode()]
        for pair in bucket:
            if pair[0].isSame(shape):
                pair[1] += 1
                break
        else:
            bucket.append([shape, 1])
    for bucket in by_hash.values():
        yield from bucket


def boundaries(cells):
    """Cancel only identical OCCT split edges. Validate the resulting material area."""
    outer = []
    for edge, count in _occurrences(edge for cell in cells for edge in cell.Edges):
        if count == 1:
            outer.append(edge)
        elif count != 2:
            raise ValueError("More than two regions meet at one edge")
    if not outer:
        raise ValueError("Select regions with a closed outer boundary")
    # Bullseye can accept diagonally touching loops. A sweep would then have
    # four sides meeting on a single generator. Reject the ambiguous junction.
    ends = (v for edge in outer for v in (edge.firstVertex(False), edge.lastVertex(False)))
    if any(count != 2 for _, count in _occurrences(ends)):
        raise ValueError("Selected regions touch at a point. Choose cells with a common edge or a gap")
    try:
        profile = Part.makeCompound(outer).copy().makeWires("Region")
        wires = profile.Wires
        if (not wires or any(not w.isClosed() for w in wires)
                or len(profile.Edges) != len(outer)):
            raise ValueError("Open or ambiguous perimeter")
        profile.check(True)
        filled = Part.makeFace(wires, "Part::FaceMakerBullseye")
        filled.check(True)
        if not filled.isValid() or not isclose(
                filled.Area, fsum(c.Area for c in cells), rel_tol=1e-9, abs_tol=TOL):
            raise ValueError("The region union would change the selected area")
        return wires
    except (Part.OCCError, RuntimeError, ValueError) as exc:
        raise ValueError("Check the selected cells for point contacts or invalid boundaries") from exc
