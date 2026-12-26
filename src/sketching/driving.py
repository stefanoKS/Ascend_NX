"""Convert live point input into local placement and ordinary sketch dimensions."""

from math import atan2, copysign, degrees, dist, sqrt, tau
from core.dimension_inputs import reference

from .geometry import difference, dot, normal, radial, unit


LABELS = {
    "x": "X",
    "y": "Y",
    "end_x": "End X",
    "end_y": "End Y",
    "delta_x": "ΔX",
    "delta_y": "ΔY",
    "width": "Width",
    "height": "Height",
    "radius": "Radius",
    "diameter": "Diameter",
    "length": "Length",
    "angle": "Angle °",
    "major": "Major",
    "minor": "Minor",
    "rotation": "Rotation °",
    "start": "Start °",
    "end": "End °",
    "sweep": "Sweep °",
}
ANGLES = {"angle", "rotation", "start", "end", "sweep"}
LINE_INPUTS = (("polar", "Length ∠"), ("endpoint", "End XY"), ("delta", "ΔX ΔY"))
ROUND_INPUTS = (("diameter", "Diameter"), ("radius", "Radius"))
COORDINATES = ("x", "y", "delta_x", "delta_y", "end_x", "end_y")


def input_modes(kind, method, picks):
    if not picks:
        return ()
    if kind in ("line", "polyline") or (kind == "slot" and len(picks) == 1):
        return LINE_INPUTS
    if kind == "circle" and method != "circle_three":
        return ROUND_INPUTS
    if kind == "arc" and method in ("clockwise", "center") and len(picks) == 1:
        return (*reversed(ROUND_INPUTS), ("coordinates", "Start XY"))
    if kind == "arc" and method in ("clockwise", "center") and len(picks) == 2:
        return (("end", "End angle"), ("sweep", "Sweep angle"), ("endpoints", "End XY"))
    if kind == "arc" and method == "ends" and len(picks) == 2:
        return (("through", "Radius"), ("coordinates", "Point XY"))
    if kind == "arc" and method == "radius" and len(picks) == 2:
        return (("minor", "Minor arc"), ("major", "Major arc"))
    return ()


def controls(kind, method, picks, mode=None):
    if not picks:
        return ("x", "y")
    if kind == "rectangle" and method != "oriented":
        return ("width", "height")
    if kind == "rectangle" and len(picks) == 2:
        return ("height",)
    if kind == "circle":
        if method == "circle_three":
            return ("x", "y")
        return ("radius" if mode == "radius" else "diameter",)
    if kind == "polygon":
        return ("radius", "rotation")
    if kind == "sketch_ellipse":
        return ("major", "rotation") if len(picks) == 1 else ("minor",)
    if kind == "arc" and method in ("clockwise", "center"):
        if len(picks) == 1:
            if mode == "coordinates":
                return ("x", "y")
            return ("diameter" if mode == "diameter" else "radius", "start")
        if mode == "endpoints":
            return ("end_x", "end_y")
        if mode == "sweep":
            return ("sweep",)
        return ("end",)
    if kind == "arc" and method == "ends" and len(picks) == 2 and mode != "coordinates":
        return ("radius",)
    if kind == "arc" and method == "radius" and len(picks) == 2:
        return ("radius",)
    if kind == "slot" and len(picks) == 2:
        return ("width",)
    if kind in ("line", "polyline", "slot", "rectangle"):
        if kind != "rectangle":
            if mode == "endpoint":
                return ("end_x", "end_y")
            if mode == "delta":
                return ("delta_x", "delta_y")
        return ("length", "angle")
    return ("x", "y")


def values(kind, method, picks, point, mode=None):
    """Measure the cursor in millimetres and radians in the sketch basis."""
    fields = controls(kind, method, picks, mode)
    if fields[0] in ("x", "end_x"):
        return dict(zip(fields, point))
    a = picks[-1] if kind == "polyline" else picks[0]
    delta = difference(point, a)
    if kind == "arc" and method in ("radius", "ends") and len(picks) == 2:
        b = picks[1]
        # Circumradius from chord ends and cursor. A collinear cursor still
        # permits direct input of a radius, with a semicircle as the hint.
        height = abs(dot(delta, normal(unit(difference(b, a)))))
        radius = dist(a, point) * dist(b, point) / (2 * height) if height > 1e-7 else dist(a, b) / 2
        return {"radius": radius}
    if fields[0] == "delta_x":
        return dict(zip(fields, delta))
    if fields == ("width", "height"):
        factor = 2 if method == "center" else 1
        return dict(width=abs(delta[0]) * factor, height=abs(delta[1]) * factor)
    if fields[0] in ("width", "height", "minor"):
        n = normal(unit(difference(picks[1], a)))
        return {fields[0]: abs(dot(delta, n)) * (2 if kind == "slot" else 1)}
    angle = atan2(delta[1], delta[0])
    if fields == ("end",):
        return {"end": angle}
    if fields == ("sweep",):
        start = atan2(picks[1][1] - a[1], picks[1][0] - a[0])
        return {"sweep": ((start - angle) if method == "clockwise" else (angle - start)) % tau}
    return dict(zip(fields, (dist(point, a) * (2 if fields[0] == "diameter" else 1), angle)))


def constrain(kind, method, picks, point, locks, q, mode=None):
    radius_arc = kind == "arc" and len(picks) == 2 and (
        method == "radius" or method == "ends" and "radius" in locks
    )
    if not locks and not radius_arc:
        return point
    current = values(kind, method, picks, point, mode)
    for key, text in locks.items():
        if key not in current:
            raise ValueError("The locked field does not belong to this input mode")
        value = q.read(text, "angle" if key in ANGLES else "length")
        if key in ANGLES:
            if abs(value) > tau:
                raise ValueError("Choose a direction within a single turn")
        elif key not in COORDINATES and value <= 1e-7:
            raise ValueError(f"Enter a positive {key}")
        current[key] = value
    if "x" in current:
        return current["x"], current["y"]
    a = picks[-1] if kind == "polyline" else picks[0]
    if radius_arc:
        b = picks[1]
        half = dist(a, b) / 2
        r = current["radius"]
        if r < half - 1e-9:
            raise ValueError("The radius must be at least half the distance between endpoints.")
        axis = normal(unit(difference(b, a)))
        side = dot(difference(point, a), axis)
        large = r + sqrt(max(0, (r - half) * (r + half)))
        # Avoid catastrophic subtraction on shallow minor arcs.
        major = mode == "major" or (
            method == "ends" and dot(difference(point, a), difference(point, b)) > 1e-9
        )
        height = copysign(large if major else half * half / large, side or 1.0)
        return tuple((a[i] + b[i]) / 2 + height * axis[i] for i in (0, 1))
    if "end_x" in current:
        if kind == "arc":
            r = dist(a, picks[1])
            xy = [current["end_x"], current["end_y"]]
            if len(locks) == 1:
                i = int("end_y" in locks)
                other = 1 - i
                remainder = r * r - (xy[i] - a[i]) ** 2
                if remainder >= -1e-9:
                    xy[other] = a[other] + copysign(sqrt(max(0, remainder)), xy[other] - a[other])
            if abs(dist(a, xy) - r) > 1e-7:
                raise ValueError("The arc endpoint must lie on the chosen radius.")
            return tuple(xy)
        return current["end_x"], current["end_y"]
    if "delta_x" in current:
        return a[0] + current["delta_x"], a[1] + current["delta_y"]
    delta = difference(point, a)
    if "width" in current and "height" in current:
        factor = 0.5 if method == "center" else 1
        return tuple(
            a[i] + copysign(size * factor, delta[i]) for i, size in enumerate(current.values())
        )
    if len(current) == 1 and next(iter(current)) in ("width", "height", "minor"):
        axis = normal(unit(difference(picks[1], a)))
        h = next(iter(current.values())) * (0.5 if kind == "slot" else 1)
        shift = copysign(h, dot(delta, axis)) - dot(delta, axis)
        return tuple(point[i] + shift * axis[i] for i in (0, 1))
    if "diameter" in current:
        return radial(a, current["diameter"] / 2, current.get("start", atan2(delta[1], delta[0])))
    if kind == "circle" and "radius" in current:
        return radial(a, current["radius"], atan2(delta[1], delta[0]))
    if "end" in current:
        return radial(a, dist(a, picks[1]), current["end"])
    if "sweep" in current:
        if not 1e-9 < current["sweep"] < tau - 1e-9:
            raise ValueError("Use a sweep greater than 0° and less than 360°.")
        start = atan2(picks[1][1] - a[1], picks[1][0] - a[0])
        sign = -1 if method == "clockwise" else 1
        return radial(a, dist(a, picks[1]), start + sign * current["sweep"])
    return radial(a, *current.values())


def dimensions(entry, index, method, points, locks, q):
    """Save typed sizes as expressions. A snapped but untyped value stays free."""
    key = str(index + 1)
    kind = entry["type"]
    result = []
    for stage, parameters in enumerate(locks):
        for name, text in parameters.items():
            ref = key
            spec = name
            if name in ("end_x", "end_y", "delta_x", "delta_y"):
                if kind == "polyline":
                    start, end = f"{key}.p{stage}", f"{key}.p{stage + 1}"
                else:
                    start, end = key + ".start", key + ".end"
                result.append(
                    dict(
                        type="distance_" + name[-1],
                        refs=[start if name.startswith("delta_") else "origin", end],
                        value=text,
                    )
                )
                continue
            if name in ("x", "y"):
                if kind == "circle" and method == "circle_three":
                    # A native circle has no permanent through-point coordinates.
                    if isinstance(text, str) and "=" in text and text.partition("=")[0].strip():
                        raise ValueError("Name the center or diameter instead of a guide point.")
                    continue
                if kind == "rectangle" and method != "center":
                    dx, dy = difference(points[1], points[0])
                    corner = (1 if dx >= 0 else 2) if dy >= 0 else (4 if dx >= 0 else 3)
                    role = f"p{corner}"
                elif kind in ("polyline", "spline", "pole_spline", "sketch_conic"):
                    role = f"p{stage + 1}"
                elif kind == "arc" and method in ("tangent", "three", "ends", "radius"):
                    if (method, stage) in (("three", 1), ("ends", 2)):
                        if isinstance(text, str) and "=" in text and text.partition("=")[0].strip():
                            raise ValueError(
                                "A through point only guides placement. Name an arc endpoint or radius instead."
                            )
                        continue
                    role = "end" if method == "tangent" or stage else "start"
                elif kind == "arc" and stage == 1:
                    role = "start"
                elif kind in ("line", "slot"):
                    role = "start"
                else:
                    role = "center"
                result.append(
                    dict(type="distance_" + name, refs=["origin", key + "." + role], value=text)
                )
                continue
            if kind == "polyline":
                if name == "height":
                    ref += ".s2"
                    spec = "length"
                else:
                    ref += f".s{stage}"
            if name in ("major", "minor", "rotation", "start", "end"):
                # Preserve the turn chosen by the pick when the arc crosses zero.
                if name in ("start", "end"):
                    value = reference(text)
                    turns = round((entry[name] - degrees(q.read(value, "angle"))) / 360)
                    if turns:
                        if isinstance(text, str) and "=" in text and text.partition("=")[0].strip():
                            entry.setdefault("_turns", {})[name] = [text, turns * 360]
                        else:
                            try:
                                q.read(value, None)
                                suffix = ""
                            except ValueError:
                                suffix = " deg"
                            text = f"({value}) {turns * 360:+d}{suffix}"
                entry[name] = text
                continue
            result.append(dict(type=spec, refs=[ref], value=text))
    return result


def compatible_inferences(proposals, drivers, joins):
    """Keep independent snaps. Never turn a typed zero component into a redundant alignment."""
    explicit = {pair[0] for pair in joins}
    axes = {}
    for record in drivers:
        kind = record["type"]
        target = record["refs"][-1]
        if kind == "angle":
            explicit.add(target)
            continue
        if kind not in ("distance_x", "distance_y"):
            continue
        # A relative dimension constrains its endpoint. Its start can still
        # be coincident with an existing endpoint or the sketch origin.
        explicit.add(target)
        owner, _, role = target.partition(".")
        if role == "end":
            segment = owner
        elif role.startswith("p") and role[1:].isdigit() and int(role[1:]) > 1:
            segment = owner + ".s" + str(int(role[1:]) - 1)
        else:
            continue
        axes.setdefault(segment, set()).add(kind[-1])
    result = []
    for proposal in proposals:
        key = proposal["refs"][0]
        if key in explicit:
            continue
        blocked = axes.get(key, ())
        if len(blocked) == 2:
            continue
        if proposal["type"] == "horizontal" and "y" in blocked:
            continue
        if proposal["type"] == "vertical" and "x" in blocked:
            continue
        result.append(proposal)
    return result
