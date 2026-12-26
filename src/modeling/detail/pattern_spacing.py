"""Resolve editable station coordinates without rewriting the driving expressions."""

from math import asinh, floor, hypot, tau
from modeling.sections import TOL

SPACING = ("Pitch", "Span", "Pitch and Span", "Fill", "List", "Points")
LABELS = {"Pitch": "Count and Pitch", "Span": "Count and Span",
          "Pitch and Span": "Pitch and Span", "List": "List", "Fill": "Fill",
          "Points": "Points"}
HELIX = ("Angular", "Count, angle, distance", "Count, pitch, turns", "Count, pitch, span",
         "Angle, pitch, turns", "Angle, pitch, span")
MAX = 1000


def series(v, *, angle=False, second=False, closed=0, positive=False, length=0, points=None):
    """Distances from station 1. Pitch and span keeps whole steps within the span."""
    suffix = "2" if second else ""
    mode = v.raw.get("spacing" + suffix, "Pitch")
    pitch = "angle" if angle else "pitch" + suffix
    span = "sweep_angle" if angle else "span" + suffix
    dim = "angle" if angle else "length"
    tol = 1e-9 if angle else TOL
    def measure(key):
        if length and v.raw.get("location") == "Percent":
            return v.number(key, None) * length / 100
        return v.number(key, dim)

    if mode == "Points":
        if not points or len(points) >= MAX:
            raise ValueError("Select 1 to 999 instance points")
        return [0., *points]
    if mode == "List":
        if second and v.count("count2", minimum=1, maximum=MAX) == 1:
            return [0.]
        text = v.raw.get("pitches" + suffix, "")
        parts = text.replace(";", ",").split(",") if isinstance(text, str) else text
        if not isinstance(parts, (list, tuple)) or not 1 <= len(parts) < MAX:
            raise ValueError("Enter 1 to 999 pitch increments")
        steps = []
        for field in parts:
            d = v.q.read(field, dim)
            if abs(d) <= tol or positive and d < 0:
                raise ValueError("Enter nonzero pitch increments in the direction of travel")
            steps.append(d)
        values = [0.]
        count = v.count("count" + suffix, maximum=MAX)
        for i in range(count-1):
            values.append(values[-1] + steps[i % len(steps)])
        return values
    if mode == "Pitch and Span":
        step, extent = measure(pitch), measure(span)
        if abs(step) <= tol or step * extent <= 0:
            raise ValueError("Pitch and span must be nonzero and in the same direction")
        steps = extent / step
        if steps > MAX + 1:
            raise ValueError("Use at most 1000 stations")
        count = 1 + floor(steps + 1e-10)
        if closed and abs(abs(step * (count-1)) - closed) <= tol:
            count -= 1
        if count < 2 or count > MAX:
            raise ValueError("Pitch and span must give 2 to 1000 distinct stations")
    else:
        count = v.count("count" + suffix, minimum=1 if second else 2, maximum=MAX)
        if count == 1:
            return [0.]
        if mode == "Pitch":
            step = measure(pitch)
        elif mode == "Span":
            extent = measure(span)
            step = extent / (count if closed and abs(abs(extent) - closed) <= tol else count-1)
        elif mode == "Fill" and (length or angle):
            step = (tau if angle else length) / (count if closed or angle else count - 1)
        else:
            raise ValueError("Choose a spacing method supported by this direction")
    if abs(step) <= tol or positive and step < 0:
        raise ValueError("Use a nonzero pitch in the direction of travel")
    return [step * i for i in range(count)]


def helix(v):
    method = v.raw.get("helix_method", "Angular")
    if method not in HELIX:
        raise ValueError("Choose a helix sizing method")
    if method == "Angular":
        return series(v, angle=True), v.number("rise")
    if method == HELIX[1]:
        n = v.count("count", maximum=MAX)
        angle = v.number("angle", "angle")
        if abs(angle) <= 1e-9:
            raise ValueError("Enter a nonzero helix angle")
        return [i * angle for i in range(n)], v.number("step_height") * tau / abs(angle)
    rise = v.number("rise")
    if abs(rise) <= TOL:
        raise ValueError("Enter a nonzero helix pitch")
    turns = v.number("turns", None) if method.endswith("turns") else v.positive("helix_span")/abs(rise)
    if turns <= 0:
        raise ValueError("Use a positive turn count")
    if method.startswith("Count"):
        n = v.count("count", maximum=MAX)
        step = turns*tau/(n-1)
    else:
        step = v.number("angle", "angle")
        if abs(step) <= 1e-9:
            raise ValueError("Enter a nonzero helix angle")
        n = 1 + floor(turns*tau/abs(step)+1e-10)
        if not 2 <= n <= MAX:
            raise ValueError("Use 2 to 1000 helix stations")
    return [i * step for i in range(n)], rise


def spiral(v, radius):
    """Invert the analytic arc length of an Archimedean spiral."""
    method = v.raw.get("spiral_method", "Angular")
    if method == "Angular":
        return series(v, angle=True)
    if method not in ("Turns", "Total angle"):
        raise ValueError("Choose turns or total angle for the spiral")
    end = v.number("turns", None)*tau if method == "Turns" else v.number("sweep_angle", "angle")
    rate = v.number("radial_pitch") / tau
    step = v.positive("path_pitch")
    if radius <= TOL or end <= 0 or radius+rate*end <= TOL or abs(rate) <= TOL/tau:
        raise ValueError("Use a positive spiral extent and keep the radius clear of the axis")

    def primitive(r):
        return (r*hypot(r, rate) + rate**2*asinh(r/abs(rate))) / (2*rate)

    start = primitive(radius)
    count = 1 + floor((primitive(radius+rate*end) - start + TOL)/step)
    if not 2 <= count <= MAX:
        raise ValueError("Use 2 to 1000 spiral stations")
    angles = [0.]
    for i in range(1, count):
        left, right = angles[-1], end
        for _ in range(48):
            mid = (left+right)/2
            if primitive(radius+rate*mid) - start < step*i:
                left = mid
            else:
                right = mid
        angles.append((left+right)/2)
    return angles


def position(values, i, symmetric):
    """The original alternating grid identities remain stable on count changes."""
    if not symmetric:
        return values[i]
    if len(values) % 2 == 0:
        raise ValueError("Symmetry needs an odd count including the seed")
    return values[(i+1)//2] * (1 if i % 2 else -1)
