"""Hollow a solid by normal offsets. Retain exact support identities for local walls."""

import Part

from core.cad_values import center_of_mass, axis, center
from modeling.sections import TOL
from .solids import solid, volume
from .wall_shell_lips import collapsed, hollow_lip, lips, patch


def _has(items, face):
    return any(f.isSame(face) for f in items)


def _verify_supports(settings, moved):
    """Reject vanishing or inverted planar walls, including narrow local overrides."""
    if len(moved.Faces) != len(settings):
        raise ValueError("The offset would remove a wall or add an unintended boundary")
    for original, shift in settings:
        if isinstance(original.Surface, Part.Plane):
            n = original.normalAt(0, 0)
            position = n.dot(center_of_mass(original)) + shift
            if not any(
                isinstance(f.Surface, Part.Plane)
                and (f.normalAt(0, 0) - n).Length <= TOL
                and abs(n.dot(center_of_mass(f)) - position) < 1e-6
                for f in moved.Faces
            ):
                raise ValueError("The thickness would collapse or invert a planar wall")
        elif isinstance(original.Surface, Part.Cylinder):
            s = original.Surface
            u, ue, v, ve = original.ParameterRange
            uv = (u + ue) / 2, (v + ve) / 2
            inside = original.normalAt(*uv).dot(original.valueAt(*uv) - center(s)) < 0
            radius = s.Radius + (-shift if inside else shift)
            if radius <= TOL or not any(
                isinstance(f.Surface, Part.Cylinder)
                and abs(f.Surface.Radius - radius) < 1e-6
                and axis(s).cross(axis(f.Surface)).Length < TOL
                and axis(s).cross(center(f.Surface) - center(s)).Length < 1e-6
                for f in moved.Faces
            ):
                raise ValueError("The thickness would collapse a cylindrical wall")


def _envelope(body, settings, factor):
    if not factor:
        return body
    shifts = [(f, t * factor) for f, t in settings]
    offsets = {f: shift for f, shift in shifts if shift}
    try:
        moved = solid(body.offsetFaces(offsets))
        _verify_supports(shifts, moved)
        return moved
    except (Part.OCCError, RuntimeError, ValueError) as exc:
        raise ValueError("Wall offset failed. Reduce thickness or check adjacent faces.") from exc


def _hollow(outside, cavity):
    expected = outside.Volume - cavity.Volume
    if cavity.Volume <= TOL or expected <= TOL:
        raise ValueError("The requested shell leaves no cavity")
    result = solid(outside.cut(cavity).removeSplitter())
    return volume(result, expected)


def _uniform(body, openings, join, inside, outside, tolerance):
    if not openings:

        def envelope(delta):
            if not delta:
                return body
            try:
                moved = solid(body.makeOffsetShape(delta, tolerance, join=join))
                if (moved.Volume - body.Volume) * delta <= 0:
                    raise ValueError("Inverted wall")
                if join == 2:
                    _verify_supports([(f, delta) for f in body.Faces], moved)
                return moved
            except (Part.OCCError, RuntimeError, ValueError) as exc:
                raise ValueError(
                    "The thickness would collapse a wall of the closed cavity"
                ) from exc

        return _hollow(envelope(outside), envelope(-inside))
    layers = []
    for delta in (-inside, outside):
        if not delta:
            continue
        piece = solid(body.makeThickness(openings, delta, tolerance, False, False, 0, join))
        if len(piece.Faces) <= len(body.Faces):
            raise ValueError("Opening removes too many walls to form a shell")
        if delta < 0 and piece.Volume >= body.Volume - TOL:
            raise ValueError("The thickness leaves no cavity")
        if delta > 0 and sum(s.Volume for s in piece.common(body).Solids) > 1e-6:
            raise ValueError("Outward walls penetrate the original body")
        layers.append(piece)
    if len(layers) == 1:
        return layers[0]
    merged = solid(layers[0].fuse(layers[1]).removeSplitter())
    return volume(merged, sum(layer.Volume for layer in layers))


def shell(body, openings, v, overrides):
    closed = v.flag("closed")
    if closed and openings:
        raise ValueError("Clear the openings for a closed shell")
    if not closed and not openings:
        raise ValueError("Select one or more opening faces or choose Closed cavity")
    if not closed and len(openings) >= len(body.Faces):
        raise ValueError("Leave at least one wall")
    if any(not isinstance(f.Surface, Part.Plane) for f in openings):
        raise ValueError("Select planar openings")
    if any(_has(openings, f) for f, _ in overrides):
        raise ValueError("An opening cannot also have a wall thickness")
    if any(not isinstance(f.Surface, (Part.Plane, Part.Cylinder)) for f, _ in overrides):
        raise ValueError("Choose planar or cylindrical walls for local thickness")
    join = v.raw["join"]
    if join not in ("Round", "Intersection"):
        raise ValueError("Choose a shell corner treatment")
    if join == "Round" and overrides:
        raise ValueError("Local thicknesses require Intersection corners")
    thickness = v.positive("thickness")
    if v.flag("centered"):
        if v.flag("outward"):
            raise ValueError("Choose either centered or outward walls")
        inner, outer = 0.5, 0.5
    else:
        inner, outer = (0, 1) if v.flag("outward") else (1, 0)
    tolerance = v.number("tolerance") if "tolerance" in v.raw else TOL
    if tolerance < TOL:
        raise ValueError("Enter a distance tolerance of at least 0.0000001 mm")
    if tolerance >= min([thickness] + [data.positive("thickness") for _, data in overrides]):
        raise ValueError("Set distance tolerance below every wall thickness")
    mode = v.raw.get("tangent_edges", "Extend shelf face")
    if mode not in ("Extend shelf face", "Extend tangent face"):
        raise ValueError("Choose a tangent edge treatment")
    repair = v.flag("patches")
    if any(lips(body, cap) for cap in openings):
        if len(openings) != 1 or overrides or join != "Intersection":
            raise ValueError("Use one tangent opening with uniform Intersection walls")
        return hollow_lip(body, openings[0], inner * thickness, outer * thickness,
                          tolerance, mode, repair)
    if repair and inner and (rounds := collapsed(body, inner * thickness, tolerance)):
        if not closed or overrides or join != "Intersection":
            raise ValueError("Use a closed uniform shell to patch collapsing rounds")
        sharp = patch(body, rounds)
        try:
            cavity = solid(sharp.makeOffsetShape(-inner * thickness, tolerance, join=2))
        except (Part.OCCError, RuntimeError, ValueError) as exc:
            raise ValueError("The patched cavity collapses. Reduce the wall thickness") from exc
        _verify_supports([(f, -inner * thickness) for f in sharp.Faces], cavity)
        envelope = solid(body.makeOffsetShape(outer * thickness, tolerance, join=2)) if outer else body
        return _hollow(envelope, cavity)
    if not overrides and (join == "Round" or not (inner and outer)):
        return _uniform(
            body, openings, 0 if join == "Round" else 2, inner * thickness, outer * thickness, tolerance
        )
    custom = [(f, entry.positive("thickness")) for f, entry in overrides]
    settings = []
    for face in body.Faces:
        amount = (
            0
            if _has(openings, face)
            else next((value for f, value in custom if f.isSame(face)), thickness)
        )
        settings.append((face, amount))
    return _hollow(_envelope(body, settings, outer), _envelope(body, settings, -inner))
