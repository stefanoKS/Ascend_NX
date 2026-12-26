"""Disposable constrained poses and bounded, sampled clearance checks for Move Component."""

from dataclasses import dataclass
from itertools import islice
from math import acos, ceil, dist, hypot, pi, radians
from time import perf_counter
from typing import Callable

from core.constructions import closest_point, rotate_frame
from core.frames import Frame, add, sub, mul, unit, children, dot, rotate
from core.model import placement
from core.rigid import relative, inverse

from assembly import actions, review
from . import studies
from assembly.constraints.relations import in_parent, match

MAX_SPANS = 180
MAX_PAIRS = 2048
MAX_CHECKS = 1500
MAX_SECONDS = 5
RESOLUTION = 0.0005  # mm, refinement target for the first sampled obstruction


def radial(doc, cid, point, other, axis, amount):
    """Move the measurement point radially, retaining orientation and axial position."""
    if cid == other:
        raise ValueError("Choose an axis on the Work Part or a different component")
    start = doc.active.poses[cid]
    try:
        p = in_parent(doc, cid, point).o
        line = in_parent(doc, other, axis)
    except KeyError as exc:
        raise ValueError("Choose an available measure point and radial axis") from exc
    radius = sub(p, closest_point(p, line))
    if hypot(*radius) <= 1e-8:
        raise ValueError("Choose a measure point away from the radial axis")
    direction = unit(radius, "Radial direction")
    change = doc.result.quantities.read(amount, "length")
    if hypot(*radius) + change < -1e-8:
        raise ValueError("The radial distance crosses the axis. Enter a smaller inward step.")
    return Frame(add(start.o, mul(direction, change)), start.x, start.y, start.z)


def orient(doc, cid, local, other, remote):
    """Align the two CSYS orientations without moving the component origin."""
    target = match(doc, cid, local, other, remote)
    return Frame(doc.active.poses[cid].o, target.x, target.y, target.z)


@dataclass(frozen=True)
class Segment:
    at: Callable[[float], Frame]
    turn: float = 0


def between(first, last):
    """Linearly interpolate the origin and take the shortest rotation in 3D."""
    spin = placement(relative(first, last)).Rotation
    turn = spin.Angle
    if turn > pi:
        turn -= 2 * pi
    axis = first.vector(tuple(spin.Axis))

    def at(t):
        if t >= 1:
            return last
        point = add(first.o, mul(sub(last.o, first.o), t))
        if not turn:
            return Frame(point, first.x, first.y, first.z)
        return Frame(point, *(rotate(v, axis, turn * t) for v in (first.x, first.y, first.z)))

    return Segment(at, abs(turn))


def dynamic(start, delta, angles, space, pivot, groups, q):
    """Replay panel angles with their signed turns, followed by each recorded grip move."""
    segments = []
    if any(delta) or any(angles):

        def at(t):
            return actions.displacement(start, mul(delta, t), mul(angles, t), space, pivot)

        segments.append(Segment(at, sum(map(abs, angles))))
    f = segments[-1].at(1) if segments else start
    for group in groups:
        if not group:
            continue
        if group[0]["type"] == "rotate":
            if len(group) != 1:
                raise ValueError("Rotate one grip at a time")
            step = group[0]
            turn = q.read(step["angle"], "angle") * (-1 if step.get("flip_angle") else 1)
            axis = children(f)[step["axis"][-1]]
            if pivot is not None:
                axis = Frame(pivot, axis.x, axis.y, axis.z)
            step = Segment(lambda t, f=f, a=axis, r=turn: rotate_frame(f, a, r * t), abs(turn))
        else:
            offset = [0.0, 0.0, 0.0]
            for entry in group:
                delta_mm = q.read(entry["distance"], "length") * (
                    -1 if entry.get("flip_distance") else 1
                )
                offset["XYZ".index(entry["axis"][-1])] += delta_mm
            step = between(f, Frame(f.point(offset), f.x, f.y, f.z))
        segments.append(step)
        f = step.at(1)
    return segments or [between(start, start)]


@dataclass
class Result:
    change: object
    row: dict | None = None
    stopped: bool = False
    safe_gap: float | None = None
    segment: int = 0
    fraction: float = 1.0
    poses: int = 0
    tests: int = 0
    pairs: int = 0


def _gap(a, b):
    return hypot(
        max(0, a.XMin - b.XMax, b.XMin - a.XMax),
        max(0, a.YMin - b.YMax, b.YMin - a.YMax),
        max(0, a.ZMin - b.ZMax, b.ZMin - a.ZMax),
    )


def _travel(a, b, radius):
    cosine = (dot(a.x, b.x) + dot(a.y, b.y) + dot(a.z, b.z) - 1) / 2
    return dist(a.o, b.o) + radius * acos(max(-1.0, min(1.0, cosine)))


class _Trial:
    """Reuse local BReps and change only placements of private, temporary copies."""

    def __init__(self, doc, endpoint, solve, minimum, step):
        self.doc = doc
        self.source = doc.model
        self.solve = solve
        self.minimum = doc.result.quantities.read(minimum, "length")
        self.step = doc.result.quantities.read(step, "length")
        if self.minimum < 0 or self.step < 0.001:
            raise ValueError("Use a nonnegative gap and a path step of at least 0.001 mm")
        self.epoch = doc.owner, doc.revision, doc.work
        if self.epoch != (endpoint.owner, endpoint.revision, endpoint.work):
            raise ValueError("Stale move. Reopen Move Component.")
        self.result = Result(endpoint)
        self.shapes = {}
        self.seen = set()
        self.started = perf_counter()

    def limit(self):
        if self.epoch != (self.doc.owner, self.doc.revision, self.doc.work):
            raise ValueError("The assembly changed. Reopen Move Component.")
        if perf_counter() - self.started > MAX_SECONDS:
            raise ValueError("Path check exceeded five seconds. Check a shorter move.")
        if self.result.poses > MAX_SPANS or self.result.tests > MAX_CHECKS:
            raise ValueError(
                "Path check limit reached. Check a shorter move or increase the path step."
            )

    def pose(self, segment, t):
        self.result.poses += 1
        self.limit()
        try:
            return self.solve(segment.at(t))
        except (ValueError, RuntimeError) as exc:
            raise ValueError(
                f"Path segment {self.result.segment} at {100 * t:.3g}% · {exc}"
            ) from exc

    def validate_body(self, model, path):
        src = self.source.at(path)
        current = model.at(path)
        if (
            getattr(current, "installed_key", None) != getattr(src, "installed_key", None)
            or src.outputs.keys() != current.outputs.keys()
            or any(current.versions.get(k) != src.versions.get(k) for k in src.outputs)
        ):
            raise ValueError("Path checking requires unchanged rigid bodies · " + model.label(path))

    def body(self, model, path):
        self.validate_body(model, path)
        if path not in self.shapes:
            body = studies.placed_body(self.source, path)
            f = self.source.world[path]
            local = placement(inverse(f)).multiply(body.Placement)
            b = body.BoundBox
            radius = hypot(
                *(
                    max(abs(low - o), abs(high - o))
                    for o, low, high in zip(f.o, (b.XMin, b.YMin, b.ZMin), (b.XMax, b.YMax, b.ZMax))
                )
            )
            self.shapes[path] = body, local, radius
        body, local, _ = self.shapes[path]
        body.Placement = placement(model.world[path]).multiply(local)
        return body

    def compare(self, model, pairs):
        import Part

        if model.world.keys() != self.source.world.keys():
            raise ValueError(
                "Path checking requires the same active occurrences throughout the move"
            )
        shapes = {}
        rows = {}
        for a, b in pairs:
            try:
                for key in (a, b):
                    if key not in shapes:
                        shapes[key] = self.body(model, key)
                # A box gap is used only to eliminate distant pairs. Every
                # reported gap and overlap comes from the exact solids.
                if self.result.row:
                    cutoff = max(self.minimum + self.step * 1.1, self.result.row["gap_mm"])
                    if _gap(shapes[a].BoundBox, shapes[b].BoundBox) > cutoff:
                        continue
                self.result.tests += 1
                self.limit()
                info = studies._compare(shapes[a], shapes[b], self.minimum)
            except (RuntimeError, Part.OCCError) as exc:
                raise ValueError(
                    f"Cannot measure {model.label(a)} / {model.label(b)} · {exc}"
                ) from exc
            row = dict(
                a=a,
                b=b,
                blocked=info["kind"] == "Penetration"
                or info["gap_mm"] + studies.TOL < self.minimum,
                **info,
            )
            rows[a, b] = row
            if self.result.row is None or row["gap_mm"] < self.result.row["gap_mm"]:
                self.result.row = row
        return rows

    def finish(self):
        result = self.result
        if result.stopped and result.change:
            # A linkage may have moved another member during the final
            # refinement. Verify the resulting pose against the whole assembly.
            final = result.change.model
            changed = list(islice(review._changed_pairs(self.source, final), MAX_PAIRS + 1))
            self.seen.update(changed)
            result.pairs = len(self.seen)
            if result.pairs > MAX_PAIRS:
                raise ValueError("More than 2,048 affected pairs. Check a smaller assembly.")
            obstruction = result.row
            verified = self.compare(final, changed)
            result.row = obstruction
            failed = next((r for r in verified.values() if r["blocked"]), None)
            if failed:
                pair = " / ".join(final.label(failed[k]) for k in ("a", "b"))
                raise ValueError(
                    "The candidate stop violates the gap at " + pair + ". Reduce the path step."
                )
        self.limit()
        return result

    def span(self, segment, first, last, lo, hi, stop):
        previous = first.model if first else self.source
        final = last.model
        if final.world.keys() != self.source.world.keys():
            raise ValueError("Use endpoint checks for copies or changes to component membership")
        pairs = list(islice(review._changed_pairs(previous, final), MAX_PAIRS + 1))
        self.seen.update(pairs)
        self.result.pairs = len(self.seen)
        if len(self.seen) > MAX_PAIRS:
            raise ValueError("More than 2,048 affected pairs. Check a smaller assembly.")
        if not pairs:
            return False
        for path in {k for pair in pairs for k in pair}:
            self.validate_body(final, path)
        rows = self.compare(previous, pairs)
        hit = next((r for r in rows.values() if r["blocked"]), None)
        if hit:
            self.result.row = hit
            self.result.fraction = lo
            if stop:
                self.result.stopped = True
                self.result.change = None
            return True
        speeds = {
            key: _travel(previous.world[key], final.world[key], self.shapes[key][2])
            for pair in pairs
            for key in pair
        }
        travel = {pair: sum(speeds[k] for k in pair) for pair in pairs}
        speed = max(1e-9, max(travel.values()))
        last_rows = {}
        progress = 0.0
        accepted = first
        while progress < 1:
            increment = min(self.step / speed, 1.0 - progress)
            # On approach first try just short of the measured separation. A
            # short probe from there brackets a straight stop in two solves.
            # Tangential contact uses the regular step.
            for pair, row in rows.items():
                old = last_rows.get(pair)
                if old and row["gap_mm"] >= old["gap_mm"] - studies.TOL:
                    continue
                clearance = max(0.0, row["gap_mm"] - self.minimum)
                advance = (
                    clearance - RESOLUTION * 0.5
                    if clearance > RESOLUTION
                    else clearance + RESOLUTION * 0.4
                )
                increment = min(increment, advance / max(1e-9, travel[pair]))
            target = min(1.0, progress + increment)
            if 1 - target < 1e-12:
                target = 1.0
            if target <= progress:
                raise ValueError("Reduce the travel distance to check this path")
            trial = last if target == 1 else self.pose(segment, lo + (hi - lo) * target)
            candidates = self.compare(trial.model, pairs)
            hit = next((r for r in candidates.values() if r["blocked"]), None)
            if hit:
                lower = progress
                for _ in range(24):
                    if (target - lower) * speed <= RESOLUTION:
                        break
                    mid = (target + lower) / 2
                    test = self.pose(segment, lo + (hi - lo) * mid)
                    checked = self.compare(test.model, pairs)
                    failed = next((r for r in checked.values() if r["blocked"]), None)
                    if failed:
                        target, hit = mid, failed
                    else:
                        accepted, lower, rows = test, mid, checked
                self.result.row = hit
                self.result.fraction = lo + (hi - lo) * (lower if stop else target)
                if stop:
                    self.result.stopped = True
                    self.result.change = accepted
                    if accepted:
                        low = rows.get((hit["a"], hit["b"]))
                        self.result.safe_gap = low["gap_mm"] if low else None
                return True
            last_rows, rows = rows, candidates
            progress, accepted = target, trial
        return False


def check(doc, endpoint, segments, solve, *, minimum=0, step="4 mm", stop=False):
    """Return the requested endpoint or the last accepted pose before the first measured violation.

    Each sample is solved in the original assembly. This is a sampled inspection,
    not a continuous swept-volume test or a physics simulation.
    """
    if not segments:
        raise ValueError("Specify a move to inspect")
    trial = _Trial(doc, endpoint, solve, minimum, step)
    previous = None
    for i, segment in enumerate(segments, 1):
        trial.result.segment = i
        count = max(1, ceil(segment.turn / radians(7.5)))
        if count > MAX_SPANS:
            raise ValueError("Reduce the turn to check this path")
        for n in range(count):
            final = i == len(segments) and n == count - 1
            current = endpoint if final else trial.pose(segment, (n + 1) / count)
            if final:
                trial.result.poses += 1
                trial.limit()
            if trial.span(segment, previous, current, n / count, (n + 1) / count, stop):
                return trial.finish()
            previous = current
    return trial.finish()
