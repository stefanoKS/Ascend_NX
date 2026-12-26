"""Centreline development and analytic re-rolling of rectangular sheets."""

from math import pi, isclose, degrees, acos
import numpy as np
import Part
from core.frames import Frame
from modeling.sections import TOL, placed
from modeling.surfaces import _checked


def _frame(face):
    s = face.Surface
    u0, u1, v0, v1 = face.ParameterRange
    if len(face.Wires) != 1 or not isclose(
        s.toShape(*face.ParameterRange).Area, face.Area, rel_tol=1e-7
    ):
        raise ValueError("Develop one complete rectangular patch without trimmed edges or holes")
    point = s.value(u0, v0)
    du = s.getDN(u0, v0, 1, 0)
    dv = s.getDN(u0, v0, 0, 1)
    if du.cross(dv).Length <= TOL**2:
        raise ValueError("Split the singular corner before developing")
    x = du.normalize()
    normal = x.cross(dv).normalize()
    return point, x, normal.cross(x), normal


def _lengths(face, t):
    a, b, c, d = face.ParameterRange
    s = face.Surface
    return s.vIso(c + t * (d - c)).length(a, b), s.uIso(a + t * (b - a)).length(c, d)


def _roll(point, x, y, normal, length, width, rad, along_v):
    angle = length / rad
    if not 1e-6 < angle < 2 * pi - 1e-5:
        raise ValueError("Use a roll angle above zero and below one full turn")
    axis = (-normal).cross(x)
    end = width * axis.dot(y)
    basis = Frame(tuple(point + normal * rad), tuple(-normal), tuple(x), tuple(axis))
    cylinder = Part.Cylinder()
    cylinder.Radius = rad
    sheet = placed(cylinder.toShape(0, angle, min(0, end), max(0, end)), basis)
    if (end < 0) != along_v:
        sheet.reverse()
    return sheet


def develop(face, v):
    point, x, y, normal = _frame(face)
    u, vlen = _lengths(face, 0.5)
    if min(u, vlen) <= TOL:
        raise ValueError("Both centreline lengths must be positive")
    if v.raw["form_action"] == "Flatten":
        result = Part.makePlane(u, vlen, point, normal, x)
    else:
        if not face.Surface.isPlanar():
            raise ValueError("Start from a flat rectangle before rolling")
        _, b, _, d = face.ParameterRange
        if (
            not isclose(face.Area, u * vlen, rel_tol=1e-7)
            or (face.valueAt(b, d) - point - x * u - y * vlen).Length > 1e-6
        ):
            raise ValueError("Roll a rectangular blank with orthogonal edges")
        along_v = v.choice("isoparameter") == "V"
        if along_v:
            x, y, u, vlen = y, x, vlen, u
        if v.flag("reverse"):
            normal = -normal
        result = _roll(point, x, y, normal, u, vlen, v.positive("radius"), along_v)
        if not isclose(result.Area, face.Area, rel_tol=1e-5):
            raise ValueError("Check roll radius and stock dimensions")
    if face.Orientation == "Reversed":
        result.reverse()
    return _checked(result)


def development_stats(source, result):
    """Directional changes over 17 isocurves and shear at a 17 × 17 grid."""
    ratios = []
    skew = []
    s = source.Surface
    a, b, c, d = source.ParameterRange
    for t in np.linspace(0, 1, 17):
        before = _lengths(source, t)
        after = _lengths(result, t)
        if isinstance(result.Surface, Part.Cylinder) and not isinstance(
            source.Surface, Part.Cylinder
        ):
            du = result.Surface.getDN(result.ParameterRange[0], result.ParameterRange[2], 1, 0)
            if abs(du.normalize().dot(s.getDN(a, c, 1, 0).normalize())) < 0.5:
                after = after[::-1]
        if min(before) <= TOL:
            raise ValueError("A boundary collapses to a point")
        ratios.extend(100 * (out / inc - 1) for inc, out in zip(before, after))
        for z in np.linspace(0, 1, 17):
            p = a + t * (b - a), c + z * (d - c)
            u, v = s.getDN(*p, 1, 0), s.getDN(*p, 0, 1)
            if u.cross(v).Length <= TOL**2:
                raise ValueError("Develop a regular, nonsingular patch")
            skew.append(abs(90 - degrees(acos(min(1, abs(u.normalize().dot(v.normalize())))))))
    return (
        max(0, max(ratios)),
        min(0, min(ratios)),
        100 * (result.Area / source.Area - 1),
        max(skew),
    )


def analysis(source, result, v):
    tension, comp, area, shear = development_stats(source, result)
    return f"Sampled stretch {tension:.4g}% / {comp:.4g}% · skew {shear:.4g}°\nArea change {area:+.4g}%"
