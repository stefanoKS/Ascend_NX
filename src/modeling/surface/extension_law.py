"""Unit-aware station laws for the length and angle of a Law Extension."""

from math import isfinite
import re

import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator

from core.units import Quantities
from modeling.curves import endpoint, parameter, wire
from modeling.sections import TOL


TYPES = ("Constant", "Linear", "Cubic", "By Equation", "By Law Curve", "Multi-transition")
TRANSITIONS = ("Free", "Constant", "Linear", "Blend", "Minimum/Maximum")


def _graph(ref, base, shapes, dimension, q):
    """Interpret a planar graph above a straight baseline, in the part's units."""
    from core.units import UNITS
    from math import radians
    import Part

    if ref not in shapes or base not in shapes or ref == base:
        raise ValueError("Select a law curve and a separate straight baseline")
    baseline = wire(shapes[base], "Baseline")
    if len(baseline.Edges) != 1 or not isinstance(baseline.Edges[0].Curve, Part.Line):
        raise ValueError("The law baseline must be a straight line")
    anchor, axis = endpoint(baseline.OrderedEdges[0])
    path = wire(shapes[ref], "Law curve")
    if len(path.Edges) > 256:
        raise ValueError("Use a simpler law curve")
    samples = []
    for edge in path.OrderedEdges:
        for t in np.linspace(0, 1, max(9, 513 // len(path.Edges))):
            delta = edge.valueAt(parameter(edge, edge.Length * float(t))) - anchor
            if not samples or (delta-samples[-1]).Length > TOL:
                samples.append(delta)
    along = np.array([axis.dot(v) for v in samples])
    if along[0] > along[-1]:
        along = along[::-1]
        samples.reverse()
    if len(along) < 2 or np.any(np.diff(along) <= 1e-10):
        raise ValueError("Each station of a law curve must have a single height")
    across = [p-axis*float(x) for p, x in zip(samples, along)]
    up = next((v/v.Length for v in across if v.Length > 1e-6), None)
    if up is None or any(up.cross(v).Length > 1e-5 for v in across):
        raise ValueError("Use a planar law curve with a nonzero height above its baseline")
    height = np.asarray([up.dot(v) for v in across])
    fit = PchipInterpolator((along-along[0])/(along[-1]-along[0]), height)
    scale = radians(1) / UNITS[q.units][0] if dimension == "angle" else 1
    return lambda t: float(fit(t)) * scale


def _table(rows, dimension, q):
    if not isinstance(rows, (list, tuple)) or not 2 <= len(rows) <= 256:
        raise ValueError("Enter 2 to 256 stations including 0 and 100 percent")
    x, y, modes = [], [], []
    for i, row in enumerate(rows):
        if not isinstance(row, (list, tuple)) or len(row) not in (2, 3):
            raise ValueError("Each row needs percent, value and optional outgoing transition")
        t = q.read(row[0], None) / 100
        mode = row[2] if len(row) == 3 else "Linear"
        if mode not in TRANSITIONS:
            raise ValueError("Choose a transition from " + ", ".join(TRANSITIONS))
        if not 0 <= t <= 1 or (x and t-x[-1] < 1e-8):
            raise ValueError("Station percentages must increase between 0 and 100")
        h = q.read(row[1], dimension)
        if i and modes[-1] == "Constant" and abs(h-y[-1]) > TOL:
            raise ValueError("Match the end values of a constant interval")
        x.append(t)
        y.append(h)
        modes.append(mode)
    if x[0] != 0 or x[-1] != 1:
        raise ValueError("Include stations at 0 and 100 percent")
    free = CubicSpline(x, y, bc_type="natural")
    blend = PchipInterpolator(x, y)

    def value(t):
        i = max(0, min(len(x)-2, int(np.searchsorted(x, t, side="right"))-1))
        u = (t-x[i]) / (x[i+1]-x[i])
        if modes[i] == "Free":
            return float(free(t))
        if modes[i] == "Blend":
            return float(blend(t))
        if modes[i] == "Minimum/Maximum":
            u = u*u*(3-2*u)
        return y[i] + (y[i+1]-y[i])*u

    value.breaks = tuple(x[1:-1])
    return value


def law(args, q, shapes, prefix):
    """Read only the selected law. Inactive fields cannot affect a feature."""
    keys = {"length": ("distance", "end_distance", "length", 3, 8),
            "angle": ("angle", "end_angle", "angle", 0, 0),
            "opposite": ("opposite", "opposite_end", "length", 3, 3)}
    start, end, dimension, a, b = keys[prefix]
    mode = args.get(prefix+"_law", "Linear" if prefix == "length" else "Constant")
    if mode not in TYPES:
        raise ValueError(f"Choose a supported {prefix} law")
    if mode == "By Equation":
        variable = args.get(prefix+"_variable", "t")
        if (not isinstance(variable, str) or not re.fullmatch("[A-Za-z][A-Za-z0-9_]*", variable)
                or variable in q.parameters or variable in ("pi", "mm", "deg", "rad", "in", "m", "cm")):
            raise ValueError("Choose an unused scalar parameter name for the station")
        local = Quantities(q.units, q.parameters)
        expr = args.get(prefix+"_equation")
        if not isinstance(expr, str) or not expr.strip():
            raise ValueError("Enter a station equation")

        def evaluate(t):
            local.values[variable] = (t, None)
            return local.read(expr, dimension)
    elif mode == "By Law Curve":
        graph = _graph(args.get(prefix+"_curve"), args.get(prefix+"_baseline"), shapes, dimension, q)
        reverse = args.get(prefix+"_reverse", False)
        if type(reverse) is not bool:
            raise ValueError("Check graph direction")
        def evaluate(t):
            return graph(1-t if reverse else t)
    elif mode == "Multi-transition":
        evaluate = _table(args.get(prefix+"_stations"), dimension, q)
    else:
        lo = q.read(args.get(start, a), dimension)
        hi = lo if mode == "Constant" or args.get("lock_ends") else q.read(args.get(end, b), dimension)
        def evaluate(t):
            u = t*t*(3-2*t) if mode == "Cubic" else t
            return lo+(hi-lo)*u

    def checked(t):
        value = evaluate(float(min(1, max(0, t))))
        if not isfinite(value) or (dimension == "length" and value <= TOL):
            raise ValueError(f"Check the {prefix} law at {t*100:.4g}%")
        return value

    if args.get("lock_ends") and abs(checked(0)-checked(1)) > 1e-7:
        raise ValueError("Lock End Handles requires an equal start and end for this law")
    checked.breaks = getattr(evaluate, "breaks", ())
    return checked
