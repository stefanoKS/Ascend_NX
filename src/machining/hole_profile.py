"""Analytic meridian and axial thread intervals for one hole in one body."""

from dataclasses import dataclass
from math import pi, tan

import Part
from FreeCAD import Vector
from core.frames import along
from modeling.sections import Inputs, TOL, placed
from .threads import Thread, specification
from .hole_direction import exit_inset, thread_inset


@dataclass
class Station:
    entry: Vector
    direction: Vector
    radius: float
    seat: float
    shoulder: float
    tip: float
    wall_end: float
    exit: float
    gap: float
    rows: list
    threads: list[Thread]
    approach: float = 0
    overrun: float = 0
    clipped: bool = False

    @property
    def outside(self):
        return max([r for r, h in self.rows] + [spec.radius + spec.depth for spec in self.threads])

    def volume(self):
        # Integrate all cylinders, tapers and chamfers independently of the
        # B-rep. Air between two disjoint spans has constant pilot radius.
        material = sum(
            (z2 - z1) * (r1 * r1 + r1 * r2 + r2 * r2) / 3
            for (r1, z1), (r2, z2) in zip(self.rows, self.rows[1:])
        )
        return pi * (material - self.gap * self.radius**2)

    def drill(self):
        rows = self.rows.copy()
        if self.approach:
            rows[0] = (rows[0][0], -self.approach)
        if self.overrun:
            rows[-2:] = [(rows[-2][0], self.shoulder + self.overrun),
                         (0, self.shoulder + self.overrun)]
        origin = (0, -self.approach)
        outline = [origin, *rows, origin]
        # For a radial tap put the pilot seam a quarter turn away from
        # the usual meridian. This separates it from the sweep's end-cap
        # seam without rotating the helix or changing the cut profile.
        radial = self.clipped and bool(self.threads)
        boundary = Part.makePolygon(
            [Vector(0, -r, z) if radial else Vector(r, 0, z) for r, z in outline]
        )
        cutter = Part.Face(boundary).revolve(Vector(), Vector(0, 0, 1), 360)
        return placed(cutter, along(tuple(self.entry), tuple(self.direction)))


def _plane_station(v, key, frames, entry, direction):
    plane = frames.get(v.raw[key])
    if not plane or Vector(*plane.z).cross(direction).Length > 1e-7:
        raise ValueError("Choose a parallel " + key.replace("_", " "))
    return direction.dot(Vector(*plane.o) - entry)


def _slope(v, key):
    a = v.number(key, "angle")
    if not 1e-5 < a < pi / 2 - 1e-5:
        raise ValueError("Use an angle from the axis between 0 and 90 degrees")
    return 1 / tan(a)


def _seat(v, radius, entry, direction, frames, threaded):
    raw = v.raw
    style = raw["style"]
    sink = style == "Countersink"
    stepped = style == "Stepped"
    counterbore = style in ("Stepped", "Counterbore")
    head = v.positive("head_diameter") / 2 if counterbore or sink else radius
    if (counterbore or sink) and head - radius <= TOL:
        raise ValueError("Seat diameter must exceed the pilot diameter")
    start, neck, end = (v.number(k) for k in ("start_chamfer", "neck_chamfer", "end_chamfer"))
    if min(start, neck, end) < 0 or any(0 < n <= TOL for n in (start, neck, end)):
        raise ValueError("Use zero or a positive radial chamfer offset")
    if (start or neck or end) and style == "Tapered":
        raise ValueError("Chamfers require a cylindrical hole")
    if start and sink:
        raise ValueError("The countersink already defines the entrance")
    if neck and not counterbore:
        raise ValueError("Neck chamfer requires a counterbore or step")
    def axial(offset, key):
        field = key if v.flag("independent_angles") else "chamfer_angle"
        return offset * _slope(v, field) if offset else 0

    seat = axial(start, "start_angle")
    rows = [(head + start, 0)]
    if start:
        rows.append((head, seat))
    if v.flag("relief"):
        depth = v.positive("relief_depth")
        if sink and not threaded:
            # Straight recess above the existing sink, preserving its included angle.
            seat = depth
            rows.append((head, seat))
        elif threaded and style == "Simple" and not start:
            r = v.positive("relief_width") / 2
            if r <= radius + v.positive("thread_depth") + TOL:
                raise ValueError("Relief diameter must exceed the thread major diameter")
            if v.flag("relief_chamfer"):
                offset = v.positive("first_offset")
                if offset * _slope(v, "angle2") >= depth - TOL:
                    raise ValueError("Keep the relief chamfer shallower than the relief")
                rows = [(r + offset, 0), (r, offset * _slope(v, "angle2"))]
            else:
                rows = [(r, 0)]
            seat = depth + (r - radius) * _slope(v, "half_angle")
            rows.extend([(r, depth), (radius, seat)])
        else:
            raise ValueError("Use a countersink or a plain threaded entrance without start chamfer")
    if sink:
        a = v.number("angle", "angle")
        if not 0 < a < pi:
            raise ValueError("Use a countersink angle between 0 and 180 degrees")
        cone = (head - radius) / tan(a / 2)
        if cone <= TOL:
            raise ValueError("Provide enough countersink depth")
        seat += cone
        rows.append((radius, seat))
    if counterbore:
        if raw["head_limit"] == "Value":
            first = v.positive("head_depth")
        else:
            first = _plane_station(v, "head_plane", frames, entry, direction)
            if raw["head_limit"] == "Offset from plane":
                first += v.number("head_offset")
        if first <= seat + TOL:
            raise ValueError("Counterbore must extend beyond the entrance")
        rows.append((head, first))
        seat = first
        if stepped:
            step = v.positive("step_diameter") / 2
            if not radius + TOL < step < head - TOL:
                raise ValueError("Keep the step diameter between pilot and head diameters")
            seat += v.positive("step_depth")
            rows.extend([(step, first), (step, seat)])
            head = step
        if radius + neck >= head - TOL:
            raise ValueError("Reduce the neck chamfer to retain a shoulder")
        rows.append((radius + neck, seat))
        if neck:
            seat += axial(neck, "back_angle")
            rows.append((radius, seat))
    return rows, seat, end, axial(end, "end_angle")


def _thread_values(v, radius):
    raw = v.raw.copy()
    if raw["fastener"] != "Custom":
        depth = int(raw["fastener"][1:]) / 2 - radius
        if depth <= TOL:
            raise ValueError("The pilot plus clearance must be smaller than the nominal thread")
        raw["thread_depth"] = f"{depth:.16g} mm"
    v = Inputs(raw, v.q)
    span = raw["thread_span"]
    if span == "Turns":
        length = v.positive("pitch") * v.number("starts", None) * v.number("turns", None)
        raw["length"] = f"{length:.16g} mm"
    elif span not in ("Length", "Full wall"):
        factor = float(span.split()[0])
        length = factor * 2 * (radius + v.positive("thread_depth"))
        raw["length"] = f"{length:.16g} mm"
    return Inputs(raw, v.q)


def _limits(v, plane, entry, direction, levels, frames, radius, seat, threaded):
    raw = v.raw
    limit = raw["termination"]
    first = levels[0]
    station = direction.dot(Vector(*plane.o) - entry)
    offset = v.number("start_offset")
    linked = threaded and v.flag("depth_from_thread")
    if linked:
        if limit != "Through or depth" or v.flag("through") or raw["thread_span"] == "Full wall":
            raise ValueError("Use an explicit thread length in a blind pilot to drive depth")
        if offset or raw["start_mode"] != "Entry face" or raw["depth_to"] != "Shoulder":
            raise ValueError("Thread-driven depth is measured from the entry face to the shoulder")
        extra = v.number("pitch_multiplier", None)
        if extra < 0:
            raise ValueError("Use a nonnegative additional pitch count")
        stop = seat + v.number("start") + v.positive("length") + v.positive("pitch") * extra
        demand_blind = True
    elif limit == "Symmetric":
        half = v.positive("depth") / 2
        center = station - offset
        if center - half > TOL or center + half <= TOL:
            raise ValueError("The symmetric range must cross the entry face")
        stop = min(center + half, levels[-1])
        demand_blind = False
    else:
        if raw["start_mode"] == "Selected plane":
            station = _plane_station(v, "start_plane", frames, entry, direction)
        air = offset - (0 if raw["start_mode"] == "Entry face" else station)
        if air < -TOL:
            raise ValueError("Start above the stock. Use Entry face or increase the start offset")
        demand_blind = False
        if limit == "Through or depth":
            demand_blind = not v.flag("through")
            stop = v.positive("depth") - air if demand_blind else levels[-1]
        elif limit == "Until selected":
            stop = _plane_station(v, "end_plane", frames, entry, direction) + v.number("end_offset")
        elif limit == "To next":
            stop = first
        else:
            leave = v.number("end_offset")
            if leave < 0:
                raise ValueError("Leave a nonnegative amount before the exit face")
            stop = first - leave
    if stop <= TOL or stop > levels[-1] + TOL:
        raise ValueError("The termination must reach the stock without passing the last exit")
    slope = 0
    if raw["style"] == "Tapered":
        taper = v.number("taper", "angle")
        if not 1e-6 < abs(taper) < pi / 2 - 1e-5:
            raise ValueError("Choose a nonzero wall taper between -90 and 90 degrees")
        slope = tan(taper)
    ratio = 0
    if raw["bottom"] == "Conical":
        if limit in ("To next", "Symmetric") or (limit == "Through or depth" and v.flag("through")):
            raise ValueError("A conical drill point requires a blind end condition")
        angle = v.number("tip_angle", "angle")
        if not 0 < angle < pi:
            raise ValueError("Use Flat for a zero tip or a conical angle between 0 and 180 degrees")
        ratio = 1 / tan(angle / 2)
    shoulder = stop
    if ratio:
        if 1 - slope * ratio <= TOL:
            raise ValueError("Make the tip steeper than the tapered wall")
        if raw["depth_to"] == "Tip":
            shoulder = (stop - radius * ratio) / (1 - slope * ratio)
    bottom = radius - shoulder * slope
    tip = bottom * ratio
    if shoulder <= TOL or bottom <= TOL:
        raise ValueError("Provide enough pilot depth and retain a positive floor diameter")
    if (demand_blind or tip) and shoulder + tip >= first - TOL:
        raise ValueError("A blind shoulder and drill tip must stay inside the stock")
    if shoulder > first + TOL and (threaded or slope or abs(shoulder - levels[-1]) > TOL):
        raise ValueError("This end condition requires one continuous wall")
    gap = sum(b - a for a, b in zip(levels[::2], levels[1::2])) if shoulder > first + TOL else 0
    return shoulder, bottom, tip, gap


def station(v, plane, entry, direction, levels, frames, threaded, support=None):
    raw = v.raw
    clearance = v.number("clearance") if threaded else 0
    if clearance < 0:
        raise ValueError("Use nonnegative radial clearance")
    radius = v.positive("diameter") / 2 + clearance
    if threaded:
        v = _thread_values(v, radius)
    rows, seat, end, end_depth = _seat(v, radius, entry, direction, frames, threaded)
    thread_begin = seat
    if support:
        body, face, normal = support
        major = radius + v.positive("thread_depth")
        thread_begin = max(seat, thread_inset(face, normal, direction, major))
    shoulder, bottom, tip, gap = _limits(
        v, plane, entry, direction, levels, frames, radius, thread_begin, threaded
    )
    wall_end = shoulder - end_depth
    if seat + TOL >= min(wall_end, levels[0]):
        raise ValueError("The seat must end before the pilot shoulder or first exit")
    if end and (abs(shoulder - levels[-1]) > TOL or tip or wall_end <= TOL or gap):
        raise ValueError("The end chamfer requires a continuous through hole")
    rows.append((bottom, wall_end))
    if end:
        rows.append((bottom + end, shoulder))
    rows.append((0, shoulder + tip))
    specs = []
    if threaded:
        if (
            raw["style"] != "Simple"
            and v.positive("step_diameter" if raw["style"] == "Stepped" else "head_diameter") / 2
            <= radius + v.positive("thread_depth") + TOL
        ):
            raise ValueError("Use a seat wider than the thread outside diameter")
        thread_end = wall_end
        if support and abs(shoulder - levels[-1]) <= TOL:
            inset = exit_inset(body, entry + direction * shoulder, direction, major)
            thread_end = min(wall_end, shoulder - inset)
        reach = thread_end - thread_begin
        start = v.number("start")
        if reach - start <= TOL:
            raise ValueError("No complete thread wall remains. Increase depth or reduce the start")
        both = v.flag("both_ends")
        if both and (raw["thread_span"] == "Full wall" or abs(shoulder - levels[-1]) > TOL or tip):
            raise ValueError("Two threaded ends require a through pilot and a finite thread length")
        if raw["thread_span"] == "Full wall":
            length = reach - start
            v = Inputs({**v.raw, "length": f"{length:.16g} mm"}, v.q)
        if thread_begin > seat or thread_end < wall_end:
            if start < 0 or start + v.positive("length") > reach + TOL:
                raise ValueError(
                    f"Fit the thread start and length within {reach:.6g} mm of complete wall"
                )
        first = specification(v, entry + direction * thread_begin, direction, radius, True, reach)
        specs.append(first)
        if both:
            if 2 * (start + first.length) >= reach - TOL:
                raise ValueError("Leave an unthreaded span between the two thread ends")
            specs.append(
                specification(v, entry + direction * thread_end, -direction, radius, True, reach)
            )
    return Station(
        entry, direction, radius, seat, shoulder, tip, wall_end, levels[-1], gap, rows, specs
    )
