"""Recover missing parametric trims on a standalone planar spline sheet.

STEP can give the exact boundary in space without its parameter-space image.
A projection made by the reader may then disagree with the authoritative
3-D edge. Only rectangular, affine, non-rational B-spline patches qualify.
"""

import Part


def affine_plane(surface):
    if not isinstance(surface, Part.BSplineSurface):
        return False
    if (
        surface.isURational()
        or surface.isVRational()
        or surface.isUPeriodic()
        or surface.isVPeriodic()
    ):
        return False
    if surface.NbUKnots != 2 or surface.NbVKnots != 2:
        return False
    net = surface.getPoles()
    origin = net[0][0]
    x, y = net[-1][0] - origin, net[0][-1] - origin
    if min(x.Length, y.Length) < 1e-6 or abs(x.dot(y)) > 1e-10 * x.Length * y.Length:
        return False
    return all(
        (point - (origin + x * (i / (len(net) - 1)) + y * (j / (len(row) - 1)))).Length
        < 1e-8
        for i, row in enumerate(net)
        for j, point in enumerate(row)
    )


def mismatch(face):
    surface = face.Surface
    for edge in face.Edges:
        uv, a, b = face.curveOnSurface(edge)
        for k in range(17):
            q = uv.value(a + (b - a) * k / 16)
            if edge.distToShape(Part.Vertex(surface.value(q.x, q.y)))[0] > 1e-6:
                return True
    return False


def repair(shape):
    if shape.ShapeType not in ("Shell", "Face") or len(shape.Faces) != 1:
        return None
    face = shape.Faces[0]
    if len(face.Wires) < 2 or not affine_plane(face.Surface):
        return None
    if not all(
        isinstance(e.Curve, (Part.Line, Part.Circle))
        for w in face.Wires
        if not w.isSame(face.OuterWire)
        for e in w.Edges
    ):
        return None
    if not mismatch(face):
        return None
    plane = face.findPlane()
    if plane is None:
        raise ValueError("Could not confirm a planar surface for missing STEP trims")
    ref = Part.Face(plane, face.Wires)
    pieces = face.Surface.toShape().common(ref).Faces
    if (
        not ref.isValid()
        or len(pieces) != 1
        or not pieces[0].isValid()
        or len(ref.Wires) != len(face.Wires)
        or len(pieces[0].Wires) != len(face.Wires)
    ):
        raise ValueError("Could not reconstruct the planar STEP trim loops")
    new = pieces[0]
    if (
        not affine_plane(new.Surface)
        or mismatch(new)
        or abs(new.Area - ref.Area) > max(1e-6, 1e-7 * ref.Area)
        or (new.CenterOfMass - ref.CenterOfMass).Length > 1e-6
        or abs(new.Length - ref.Length) > max(1e-6, 1e-7 * ref.Length)
    ):
        raise ValueError("Reconstructed STEP trims disagree with the original 3D edges")
    # A cap with the wrong hole placement could have identical total length and area.
    remaining = list(new.Wires)
    for wire in face.Wires:
        hits = [
            w
            for w in remaining
            if abs(w.Length - wire.Length) < 1e-6
            and (w.CenterOfMass - wire.CenterOfMass).Length < 1e-6
            and all(
                w.distToShape(Part.Vertex(p))[0] < 1e-6
                for edge in wire.Edges
                for p in edge.discretize(17)
            )
        ]
        if len(hits) != 1:
            raise ValueError(
                "Ambiguous or changed STEP boundary. Reselect the sheet source."
            )
        remaining.remove(hits[0])
    if (
        new.normalAt(*new.ParameterRange[::2]).dot(
            face.normalAt(*face.ParameterRange[::2])
        )
        < 0
    ):
        new.reverse()
    result = Part.makeShell([new]) if shape.ShapeType == "Shell" else new
    result.check(True)
    return result


def restore(products, warnings):
    fixed = 0
    for node in products.values():
        for body in node["bodies"]:
            replacement = repair(body["shape"])
            if replacement is not None:
                body["shape"] = replacement
                fixed += 1
    if fixed:
        warnings.append(
            f"Rebuilt missing parameter curves on {fixed} planar spline sheet(s) from the checked 3D trim edges."
        )
    return fixed
