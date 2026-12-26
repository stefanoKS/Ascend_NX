"""Hole paths in the work part. Each selected member remains a separate solid."""

from dataclasses import dataclass
from math import dist
import Part
from FreeCAD import Vector

from core.frames import ABS, children
from core.cad_values import point as vertex_point
from detailing.solids import solid, volume
from modeling.kernel import _entry
from modeling.sections import Inputs, TOL
from .hole_options import profile
from .hole_profile import Station, station
from .holes import locations
from .hole_direction import axis, entry_at, trim_crossings

_ABSOLUTE = {"ABS." + k: f for k, f in children(ABS).items()}


@dataclass
class Member:
    body: object
    stations: list[Station]


def _exits(body, entry, direction, reach):
    hits = body.section(Part.makeLine(entry - direction, entry + direction * reach))
    levels = sorted(
        t for vertex in hits.Vertexes if (t := direction.dot(vertex_point(vertex) - entry)) > TOL
    )
    if len(levels) % 2 != 1 or any(b - a < TOL for a, b in zip(levels, levels[1:])):
        raise ValueError("The hole needs unambiguous entry and exit faces")
    return levels


def _segment(s):
    return Part.makeLine(s.entry, s.entry + s.direction * (s.shoulder + s.tip))


def _members(raw, shapes, threaded, review):
    targets = raw["targets"]
    if not isinstance(targets, (list, tuple)) or not all(isinstance(k, str) for k in targets):
        raise ValueError("Choose an ordered list of target bodies")
    keys = [raw["target"], *targets]
    if any(k not in shapes for k in keys) or len(keys) != len(set(keys)):
        raise ValueError("Choose distinct solids for the body stack")
    if len(keys) > 16:
        raise ValueError("Choose up to 16 members per stack")
    if not targets:
        if raw["series"] != "Single":
            raise ValueError("Select at least one additional solid for the stack")
        yield solid(shapes[keys[0]] if review else shapes[keys[0]].copy()), raw, threaded
        return
    if raw["series"] == "Single":
        raise ValueError("Use a stack option when selecting multiple bodies")
    if raw["style"] == "Tapered" or raw["termination"] == "Symmetric":
        raise ValueError("Use cylindrical pilots and a one-direction end limit across a stack")
    if threaded and raw["series"] != "Series":
        raise ValueError("Select Series to thread the last member")
    bodies = []
    for i, key in enumerate(keys):
        body = solid(shapes[key] if review else shapes[key].copy())
        for previous in () if review else bodies:
            if body.BoundBox.intersect(previous.BoundBox) and body.common(previous).Solids:
                raise ValueError("Stack members must not overlap")
        bodies.append(body)
        settings = dict(raw, target=key)
        last = i == len(keys) - 1
        if i:
            settings.update(style="Simple", start_chamfer=0, neck_chamfer=0,
                            relief=threaded and last and raw["relief"] and raw["style"] == "Simple")
        if not last:
            settings.update(
                relief=not i and raw["relief"] and raw["style"] == "Countersink",
                start_mode="Entry face",
                start_offset=0,
                termination="Through or depth",
                through=True,
                bottom="Flat",
                end_chamfer=0,
            )
            if raw["series"] == "Series":
                settings["diameter"] = raw["entry_diameter" if i == 0 else "middle_diameter"]
        yield body, settings, threaded and last


def plan(op, args, q, frames, shapes, *, review=False, first_only=False):
    """Review recomputes axes and dimensions on already validated inputs."""
    raw = profile(op, args)
    frames = {**_ABSOLUTE, **frames}
    positive = raw["hole_boolean"] == "None"
    directed = raw["hole_direction"] != "Placement normal"
    if raw["plane"] not in frames or not positive and raw["target"] not in shapes:
        raise ValueError("Choose a target solid and placement plane")
    if positive:
        if raw["target"] or raw["targets"] or raw["series"] != "Single" or op != "hole":
            raise ValueError("Positive holes are standalone tools. Clear the target and use Hole")
        if (raw["through"] or raw["termination"] != "Through or depth"
                or raw["start_mode"] != "Entry face" or raw["hole_direction"] == "Normal to face"):
            raise ValueError("Use a value depth and a placement plane or axis for a positive hole")
    if directed and (raw["series"] != "Single" or raw["start_mode"] != "Entry face"
                     or raw["termination"] == "Symmetric"):
        raise ValueError("For a face normal or vector, use one solid and start at the entry")
    plane = frames[raw["plane"]]
    positions = locations(raw, q, frames, shapes, spatial=directed or positive)
    if first_only:
        positions = positions[:1]
    threaded = op == "threaded_hole"
    if threaded and raw["representation"] == "Modeled":
        helices = (
            len(positions) * Inputs(raw, q).number("starts", None) * (2 if raw["both_ends"] else 1)
        )
        if helices > 32:
            raise ValueError("Choose symbolic threads for more than 32 modeled helices")
    if raw["targets"] and (1 + len(raw["targets"])) * len(positions) > 500:
        raise ValueError("Use up to 500 body and location combinations")
    members = []
    inputs = [(None, raw, False)] if positive else _members(raw, shapes, threaded, review)
    for body, settings, use_thread in inputs:
        stations = []
        for i, point in enumerate(positions, 1):
            try:
                local = dict(settings, x=f"{point[0]:.16g} mm", y=f"{point[1]:.16g} mm")
                v = Inputs(local, q)
                if positive:
                    entry = Vector(*plane.point(point))
                    direction = axis(v, plane, frames)
                    levels = [float("inf")]
                else:
                    if directed:
                        entry, direction, reach, face, normal = entry_at(
                            body, v, plane, frames, Vector(*plane.point(point))
                        )
                    else:
                        entry, direction, reach = _entry(body, v, plane)
                    levels = _exits(body, entry, direction, reach)
                if members:
                    prior = members[-1].stations[i - 1]
                    if direction.dot(entry - prior.entry) < prior.exit - TOL:
                        raise ValueError("Order the solids from the entry to the last body")
                support = (body, face, normal) if directed and use_thread else None
                s = station(v, plane, entry, direction, levels, frames, use_thread, support)
                if directed and not positive:
                    trim_crossings(body, v, s, levels, face, normal, use_thread)
                for p, other in zip(positions, stations):
                    if directed or positive:
                        gap = _segment(s).distToShape(_segment(other))[0]
                    else:
                        gap = dist(point, p)
                    if gap <= s.outside + other.outside + TOL:
                        raise ValueError("Neighbouring seats, threads or bores touch")
                stations.append(s)
            except ValueError as exc:
                where = f"Body {len(members) + 1} · " if raw["targets"] else ""
                raise ValueError(f"{where}Position {i} · {exc}") from exc
        members.append(Member(body, stations))
    return members


def drill(op, args, q, frames, shapes, *, symbols=False):
    members = plan(op, args, q, frames, shapes)
    if symbols:
        curves = [t.curve() for s in members[-1].stations for t in s.threads]
        return curves[0] if len(curves) == 1 else Part.makeCompound(curves)
    results = []
    for member in members:
        body = member.body
        cutters = [s.drill() for s in member.stations]
        if any(not cutter.isValid() or len(cutter.Solids) != 1 for cutter in cutters):
            raise ValueError("Check the hole section and the drill point angle")
        if body is None:
            for cutter, s in zip(cutters, member.stations):
                results.append(solid(volume(cutter, s.volume())))
            continue
        expected = body.Volume
        clipped_volume = 0
        for cutter, s in zip(cutters, member.stations):
            if s.clipped:
                cut = solid(body.common(cutter))
                if cut.Volume <= TOL or cut.Volume >= body.Volume - TOL:
                    raise ValueError("Choose a smaller bore fully crossing the target wall")
                expected -= cut.Volume
                clipped_volume += cut.Volume
            else:
                expected -= s.volume()
        result = solid(body.cut(cutters))
        # OCCT integrates trimmed cylindrical intersections approximately.
        # Bound the discrepancy by removed material, never by stock volume.
        if not clipped_volume or abs(result.Volume - expected) > 0.001 * clipped_volume:
            volume(result, expected)
        for i, s in enumerate(member.stations, 1):
            try:
                for thread in s.threads:
                    result = thread.machine(
                        result, args.get("representation") == "Symbolic", radial=s.clipped
                    )
            except ValueError as exc:
                raise ValueError(f"Thread {i} · {exc}") from exc
        result.check(True)
        results.append(result)
    return results[0] if len(results) == 1 else Part.makeCompound(results)
