"""Display-only reductions computed from the active exact definition solids."""

from itertools import product
from math import atan2, cos, pi, sin

from core.frames import unit
from core.rigid import inverse


DETAILS = {"hole", "threaded_hole", "pocket", "slot_cut", "fillet", "chamfer", "groove", "thread"}


def _planes(shape, clearance):
    """Use exact support bounds for an outer convex approximation in 50 directions."""
    from FreeCAD import Vector, Rotation, Placement

    directions = {unit(v) for v in product((-1.0, 0.0, 1.0), repeat=3) if any(v)}
    for i in range(16):
        if i % 2:
            directions.add((cos(pi * i / 8), sin(pi * i / 8), 0.0))
            directions.add((cos(pi * i / 8), 0.0, sin(pi * i / 8)))
            directions.add((0.0, cos(pi * i / 8), sin(pi * i / 8)))
    probe = shape.copy()
    for normal in sorted(directions):
        spin = Rotation(Vector(*normal), Vector(0, 0, 1))
        probe.Placement = Placement(Vector(), spin).multiply(shape.Placement)
        yield normal, probe.optimalBoundingBox(False).ZMax + clearance


def wrapped(shape, clearance=0):
    """Build a closed convex polyhedron per source. Never use a tessellated hull."""
    import Part
    import numpy as np
    from FreeCAD import Vector
    from scipy.spatial import HalfspaceIntersection

    if not shape.Solids or not shape.Volume > 1e-12:
        raise ValueError("Select a solid to wrap")
    center = sum(np.array(tuple(s.CenterOfMass)) * s.Volume for s in shape.Solids) / shape.Volume
    planes = list(_planes(shape, clearance))
    normals = np.array([v for v, h in planes])
    distances = np.array([h for v, h in planes]) - normals @ center
    if np.any(distances <= 1e-8):
        raise ValueError("The convex envelope needs finite thickness")
    scale = max(distances)
    points = (
        HalfspaceIntersection(
            np.column_stack((normals, -distances / scale)), np.zeros(3)
        ).intersections
        * scale
    )
    faces = []
    tolerance = max(1e-8, scale * 1e-10)
    for n, h in zip(normals, distances):
        group = points[abs(points @ n - h) < tolerance]
        if len(group) < 3:
            continue
        origin = group.mean(axis=0)
        u = group[0] - origin
        v = np.cross(n, u)
        loop = sorted(group, key=lambda p: atan2((p - origin) @ v, (p - origin) @ u))
        vertices = [Vector(*(p + center)) for p in loop]
        faces.append(Part.Face(Part.makePolygon(vertices + vertices[:1])))
    shell = Part.makeShell(faces)
    if not shell.isClosed():
        raise ValueError("Envelope did not produce one closed shell")
    result = Part.makeSolid(shell)
    if not result.isValid() or result.Volume <= 0:
        raise ValueError("Cannot validate the wrapped envelope")
    remaining = shape.cut(result)
    if not remaining.isNull() and sum(abs(s.Volume) for s in remaining.Solids) > max(
        1e-8, shape.Volume * 1e-9
    ):
        if clearance < 1e-5:
            # Some exact tangencies are unresolved at kernel tolerance. Rebuild with
            # a ten-nanometre outward allowance, then repeat the complete cut check.
            return wrapped(shape, 1e-5)
        raise ValueError("The envelope misses part of the selected solid")
    return result


def _placed(shape, frame):
    from core.model import placement

    result = shape.copy()
    result.Placement = placement(frame).multiply(result.Placement)
    return result


def _exterior(model, sources):
    """Retain only the union's outer skin, split back onto its source occurrences."""
    import Part
    from assembly.motion import display_frame

    solids = []
    by_key = {}
    for key, (_, _, shape) in sources.items():
        path = key.partition("@")[0]
        frame = model.world[path]
        if display_frame(model, "", path) != frame:
            raise ValueError("Restore solved positions before computing an exterior")
        if not shape.Solids:
            raise ValueError("Exterior requires closed solids")
        world = _placed(shape, frame)
        by_key[key] = world
        solids.extend(world.Solids)
    if not solids:
        raise ValueError("Select one or more solid bodies")
    fused = solids[0].fuse(solids[1:]) if len(solids) > 1 else solids[0]
    if not fused.isValid() or not fused.Solids:
        raise ValueError("Could not join the exterior solids")
    # An enclosed but separate solid can remain in a sealed cavity. Fill the cavities
    # and union once more so those secondary bodies do not become exterior islands.
    outer = [Part.makeSolid(s.OuterShell) for s in fused.Solids]
    if len(outer) > 1:
        fused = outer[0].fuse(outer[1:])
    skin = Part.makeCompound([s.OuterShell for s in fused.Solids])
    expected = skin.Area
    remaining = skin
    result = {}
    total = 0.0
    for key, world in by_key.items():
        result[key] = None
        if not remaining.Faces:
            continue
        visible = remaining.common(world)
        if not visible.Faces:
            continue
        if not visible.isValid():
            raise ValueError("The exposed skin is invalid")
        path = key.partition("@")[0]
        result[key] = _placed(visible, inverse(model.world[path]))
        total += visible.Area
        remaining = remaining.cut(world)
    if expected <= 0 or abs(total - expected) > max(1e-7, expected * 1e-7):
        raise ValueError("Exterior face ownership is ambiguous")
    return result


def build(model, record, sources):
    import Part

    kind = record["kind"]
    if kind == "Omit":
        return dict.fromkeys(sources)
    try:
        if kind == "Exterior":
            return _exterior(model, sources)
        result = {}
        shared = {}
        for key, (owner, rec, shape) in sources.items():
            uid = rec["id"]
            if uid not in shared:
                if kind == "Before detail":
                    parent = rec["args"].get("target")
                    if rec["op"] not in DETAILS or parent not in model.parts[owner].shapes:
                        raise ValueError(
                            "Choose a final hole, pocket, slot, fillet, chamfer, groove or thread"
                        )
                    proxy = model.parts[owner].shapes[parent]
                else:
                    proxy = wrapped(shape, record["clearance_mm"])
                    if kind == "Outline":
                        proxy = Part.makeCompound(proxy.Edges)
                shared[uid] = proxy
            result[key] = shared[uid]
        return result
    except (RuntimeError, Part.OCCError, ArithmeticError) as exc:
        raise ValueError(
            "The selected solids cannot form a verified display representation"
        ) from exc
