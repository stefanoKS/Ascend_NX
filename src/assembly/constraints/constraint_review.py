"""Constraint queries and atomic edits in the current assembly's local frame."""

from collections import defaultdict, deque
from dataclasses import dataclass
from math import pi
from core.design import index
from assembly.components import replacement
from assembly import solver
from assembly.motion import driven_rows

OFFSET_KINDS = (
    "Touch",
    "Center",
    "Distance",
    "Align",
    "Planar",
    "Concentric",
    "Coincident",
    "Rigid",
    "Hinge",
    "Ball",
)
TURN_KINDS = ("Angle", "Lock rotation", "Rigid", "Slide")
SCOPES = ("Direct", "Drivers", "Dependents", "Connected")
FILTERS = ("All", "Active", "Suppressed", "Inactive", "Redundant", "Driven", "Changed")


def fields(record):
    kind = record["kind"]
    if kind == "Cylindrical":
        return [key for key in ("distance", "angle") if key in record]
    values = []
    if kind in OFFSET_KINDS:
        values.append("distance")
    if kind in TURN_KINDS or record.get("lock") and kind not in ("Bond", "Fit"):
        values.append("angle")
    return values


def editable(record):
    motion = record.get("motion")
    # A driven hinge still has its axial seat offset. A driven slide can
    # still be clocked about its axis. Only the drive input belongs upstream.
    result = fields(record)
    if motion and motion["kind"] == "Driver":
        result.append("driver")
    return result


def state(record):
    return "Suppressed" if record.get("suppressed") else "Active"


def current(record, key):
    if key == "state":
        return state(record)
    if key == "driver":
        return record["motion"]["value"]
    return record.get(key, 90 if key == "angle" and record["kind"] == "Perpendicular" else 0)


def decisions(changes):
    return {
        mid: {"Delete": "Release", "Suppressed": "Suppress", "Active": "Keep"}[patch["state"]]
        for mid, patch in changes.items()
        if "state" in patch
    }


def impact(part, changes):
    """Compute approvals with the proposed active followers, including resumed joints."""
    mates = [
        {**m, "suppressed": False} if changes.get(m["id"], {}).get("state") == "Active" else m
        for m in part["mates"]
    ]
    return replacement.impact({**part, "mates": mates}, decisions(changes))


def plan(doc, changes, *, update_arrangements=False, disconnect=False):
    """Solve all rows together so a coordinated dimensional change need not pass one row at a time."""
    graph = doc.design
    part = graph[doc.target]
    mates = index(part["mates"])
    if not isinstance(changes, dict) or not changes or changes.keys() - mates.keys():
        raise ValueError("Select existing constraints in the Work Part")
    for mid, edits in changes.items():
        m = mates[mid]
        if (
            not isinstance(edits, dict)
            or not edits
            or edits.keys() - {"state", *editable(m)}
            or edits.get("state", "Active") not in ("Active", "Suppressed", "Delete")
        ):
            raise ValueError(m["name"] + " · Choose a supported constraint edit")
        if edits.get("state") == "Delete":
            continue
        if edits.get("state") == "Active":
            m["suppressed"] = False
        for field, value in edits.items():
            if field == "state":
                continue
            unit = (
                "angle"
                if field == "angle" or field == "driver" and m["kind"] == "Hinge"
                else "length"
            )
            if type(value) not in (int, float, str):
                raise ValueError(m["name"] + " · Enter a dimension")
            try:
                measured = doc.result.quantities.read(value, unit)
            except (ValueError, ArithmeticError) as exc:
                raise ValueError(m["name"] + " · " + str(exc)) from exc
            if field == "driver":
                m["motion"]["value"] = value
            else:
                if (
                    field == "angle"
                    and m["kind"] == "Angle"
                    and not m.get("about")
                    and not 0 <= measured <= pi
                ):
                    raise ValueError(m["name"] + " · Enter an included angle from 0 to 180 degrees")
                m[field] = value
    replacement.apply_choices(
        part,
        index(part["components"]).keys(),
        decisions(changes),
        update_arrangements=update_arrangements,
        disconnect=disconnect,
    )
    return doc.plan_design(graph)


class Network:
    """Trace active geometric and motion dependencies without joining siblings through the Work Part."""

    def __init__(self, part, built):
        self.cs = index(part["components"])
        self.mates = part["mates"]
        self.by_id = index(self.mates)
        self.built = built
        self.drivers = defaultdict(list)
        self.followers = defaultdict(list)
        self.neighbors = defaultdict(list)
        self.sources = {
            cid: tuple(sources)
            for cid, sources in getattr(built, "placement_sources", {}).items()
            if cid in built.poses
        }
        for moving, sources in self.sources.items():
            for ref in sources or ("",):
                self.neighbors[moving].append(ref)
                self.neighbors[ref].append(moving)
                self.drivers[moving].append((ref, None))
                self.followers[ref].append((moving, None))
        for m in self.mates:
            if self.status(m) in ("Suppressed", "Inactive"):
                continue
            moving = m["moving"]
            ref = m["reference"]
            self.neighbors[moving].append(ref)
            self.neighbors[ref].append(moving)
            self.drivers[moving].append((ref, m["id"]))
            self.followers[ref].append((moving, m["id"]))
            source = m.get("motion", {}).get("source")
            if source in self.by_id:
                driven_by = self.by_id[source]["moving"]
                self.drivers[moving].append((driven_by, source))
                self.followers[driven_by].append((moving, m["id"]))
        # A connection to fixed geometry indicates a support path, not how
        # many degrees the constraints have actually removed.
        self.support = {"": None}
        for cid, c in self.cs.items():
            if cid in built.poses and (c.get("fixed") or c.get("placement_rule")):
                self.support[cid] = None
        queue = deque(self.support)
        while queue:
            source = queue.popleft()
            for cid in self.neighbors[source]:
                if cid not in self.support:
                    self.support[cid] = source
                    queue.append(cid)

    def status(self, m):
        if m.get("suppressed"):
            return "Suppressed"
        if m["moving"] not in self.built.poses or (
            m["reference"] and m["reference"] not in self.built.poses
        ):
            return "Inactive"
        if m["id"] in getattr(self.built, "redundant_mates", ()):
            return "Redundant"
        if m.get("motion"):
            return m["motion"]["kind"]
        if m["moving"] in getattr(self.built, "loop_groups", {}):
            return "Loop"
        return "Solved"

    def path(self, cid):
        out = []
        while cid in self.support:
            out.append(cid)
            cid = self.support[cid]
        return out

    def drive_input(self, mid):
        """Find the controlling scalar joint, across any number of couplings."""
        seen = set()
        while mid in self.by_id and mid not in seen:
            seen.add(mid)
            data = self.by_id[mid].get("motion", {})
            if data.get("kind") == "Driver":
                return mid
            mid = data.get("source")
        return None

    def related(self, cid, scope="Direct"):
        if scope not in SCOPES or cid and cid not in self.cs:
            raise ValueError("Choose a component and relation filter")
        if not cid:
            return list(self.mates)
        if scope == "Direct":
            return [m for m in self.mates if cid in (m["moving"], m["reference"])]
        steps = []
        if scope in ("Drivers", "Connected"):
            steps.append(self.drivers)
        if scope in ("Dependents", "Connected"):
            steps.append(self.followers)
        queue = deque([cid])
        seen = {cid}
        keys = set()
        while queue:
            member = queue.popleft()
            for table in steps:
                for other, mid in table[member]:
                    if mid is not None:
                        keys.add(mid)
                    if other and other not in seen:
                        seen.add(other)
                        queue.append(other)
        return [m for m in self.mates if m["id"] in keys]

    def rows(self, cid, scope, which, changes):
        if which not in FILTERS:
            raise ValueError("Choose a constraint status")
        for m in self.related(cid, scope):
            status = self.status(m)
            if (
                which == "All"
                or status == which
                or (which == "Active" and status not in ("Suppressed", "Inactive"))
                or (which == "Driven" and m.get("motion"))
                or (which == "Changed" and m["id"] in changes)
            ):
                yield m


@dataclass(frozen=True)
class Axis:
    kind: str
    origin: tuple
    direction: tuple
    advance: float = 0.0


def _canonical(columns):
    """Use a repeatable parent-axis order within a multidimensional subspace."""
    import numpy as np

    accepted = []
    for v in (columns @ columns.T).T:
        direction = v.copy()
        for prior in accepted:
            direction -= direction.dot(prior) * prior
        length = np.linalg.norm(direction)
        if length > 1e-7:
            direction /= length
            if direction[np.argmax(abs(direction))] < 0:
                direction = -direction
            accepted.append(direction)
    return accepted


def _three(v):
    return tuple(float(item) for item in v)


def axes(part, built, parts, q, cid):
    """Decompose the solver's instantaneous tangent into slides and rotations.

    Rotations use the least origin speed compatible with each angular direction.
    The closest point on its axis is o + w × v for a unit angular velocity w.
    """
    import numpy as np

    freedom = built.freedom.get(cid, 0)
    if not freedom:
        return []
    pose = built.poses[cid]
    if freedom == 6:
        basis = np.eye(6)
    elif cid in getattr(built, "loop_tangents", {}):
        basis = built.loop_tangents[cid]
    else:
        active = [m for m in part["mates"] if m["moving"] == cid and not m.get("suppressed")]
        rows = solver.constraints(part, built, parts, q, cid, index(part["components"]), active)
        rows = driven_rows(active, rows, built.motion_values)
        jac = solver.tangent(pose, rows)
        _, singular, right = np.linalg.svd(jac, full_matrices=jac.shape[0] < jac.shape[1])
        basis = right[np.count_nonzero(singular > 1e-7) :].T
    if basis.shape != (6, freedom):
        raise ValueError("The current solution has no stable local motion directions")
    angular = basis[3:]
    u, singular, v = np.linalg.svd(angular, full_matrices=True)
    rank = int(np.count_nonzero(singular > 1e-8))
    slides = basis[:3] @ v[rank:].T
    out = [Axis("Slide", pose.o, _three(direction)) for direction in _canonical(slides)]
    for direction in _canonical(u[:, :rank]):
        coefficients = v[:rank].T @ ((u[:, :rank].T @ direction) / singular[:rank])
        velocity = basis[:3] @ coefficients
        center = np.asarray(pose.o) + np.cross(direction, velocity)
        advance = float(np.dot(velocity, direction))
        out.append(Axis("Turn", _three(center), _three(direction), advance))
    if len(out) != freedom:
        raise ValueError("The current solution has no stable local motion directions")
    return out
