"""Review physically engaged shaft/bore pairs before adding ordinary assembly mates."""

from dataclasses import dataclass
from math import atan2, hypot, pi
import Part
from core.cad_values import center_of_mass
from core.design import index
from core.frames import ABS, cross, dot, sub
from core.rigid import compose
from core.topology import all_planes, axis_reference
from direct.seeds import cylinder_kind
from .fit import state_for, tolerance
from .fit_search import _placed
from assembly.solver import mate


@dataclass(frozen=True)
class Proposal:
    moving: str
    reference: str
    local: str
    remote: str
    seat: str
    support: str
    shaft_mm: float
    bore_mm: float
    offset_mm: float
    slope_rad: float
    engagement_mm: float
    seat_gap_mm: float | None
    reverse: bool

    @property
    def seated(self):
        return bool(self.seat)


@dataclass(frozen=True)
class Review:
    epoch: tuple
    reference: str
    rows: tuple
    notes: tuple
    settings: tuple


@dataclass
class Wall:
    code: str
    frame: object
    radius: float
    ends: tuple
    adjacent: tuple


def _walls(state, pose, side):
    """Keep coaxial steps separate and report their actual axial extent and end faces."""
    for fid, record in state.outputs.items():
        body = state.shapes[fid]
        if record.get("construction") or not body.Solids or fid in state.facets:
            continue
        planes = None
        for face in body.Faces:
            if not isinstance(face.Surface, Part.Cylinder) or cylinder_kind(face) != side:
                continue
            u, v, s, e = face.ParameterRange
            if abs(v - u - 2 * pi) > 1e-7:
                continue
            try:
                code = axis_reference(state, fid, face)
            except ValueError:
                continue
            axis = compose(pose, state.frames[code])
            ends = tuple(pose.point(tuple(face.valueAt(u, z))) for z in (s, e))
            if planes is None:
                planes = list(all_planes(body))
            adjacent = []
            arcs = [edge for edge in face.Edges if isinstance(edge.Curve, Part.Circle)]
            for tag, frame, plane in planes:
                key = fid + "." + tag
                if key not in state.frames or not any(
                    a.isSame(b) for a in arcs for b in plane.Edges
                ):
                    continue
                normal = compose(pose, frame)
                if abs(dot(normal.z, axis.z)) > 1 - 1e-8:
                    adjacent.append((key, normal, pose.point(tuple(center_of_mass(plane)))))
            yield Wall(code, axis, face.Surface.Radius, ends, tuple(adjacent))


def _proposals(moving, reference, shaft, bore, limits, seats):
    error, inclination, clearance = limits
    a, b = shaft.frame, bore.frame
    gap = 2 * (bore.radius - shaft.radius)
    if gap < -1e-7 or gap > clearance + 1e-7:
        return
    slope = atan2(hypot(*cross(a.z, b.z)), abs(dot(a.z, b.z)))
    if slope > inclination + 1e-10:
        return

    def extent(wall):
        return sorted(dot(sub(v, b.o), b.z) for v in wall.ends)

    alo, ahi = extent(shaft)
    blo, bhi = extent(bore)
    overlap = min(ahi, bhi) - max(alo, blo)
    if overlap <= 1e-6:
        return

    # Measure the shaft axis at both ends of the engagement, including an oblique tilt.
    def gap_at(t):
        start = sub(a.o, b.o)
        step = (t - dot(start, b.z)) / dot(a.z, b.z)
        point = tuple(x + step * d for x, d in zip(start, a.z, strict=True))
        return hypot(*cross(point, b.z))

    radial = max(gap_at(max(alo, blo)), gap_at(min(ahi, bhi)))
    if radial > error + 1e-7:
        return

    def proposal(key="", fixed="", delta=None):
        return Proposal(
            moving,
            reference,
            shaft.code,
            bore.code,
            key,
            fixed,
            2 * shaft.radius,
            2 * bore.radius,
            radial,
            slope,
            overlap,
            delta,
            dot(a.z, b.z) < 0,
        )

    if not seats:
        yield proposal()
        return
    hits = []
    for name, plane, _ in shaft.adjacent:
        for key, base, _ in bore.adjacent:
            if dot(plane.z, base.z) >= 0:
                continue

            # Compare plane offsets at the bore axis, independent of frame origin.
            def height(f):
                return dot(sub(f.o, b.o), f.z) / dot(f.z, b.z)

            adjustment = height(base) - height(plane)
            # End-to-end contact between the pin tip and plate top is not a seat.
            engaged = min(ahi + adjustment, bhi) - max(alo + adjustment, blo)
            if abs(adjustment) <= error + 1e-7 and engaged > 1e-6:
                hits.append(proposal(name, key, abs(adjustment)))
    if hits:
        yield from hits
    else:
        yield proposal()


def scan(doc, reference, *, linear="0.1 mm", angular="1 deg", clearance="0.2 mm", seats=True):
    """Scan a single Work Part. Do not infer any relationship between unrelated levels."""
    distance, angle = tolerance(doc.result.quantities, linear, angular)
    gap = doc.result.quantities.read(clearance, "length")
    if gap < 0 or type(seats) is not bool:
        raise ValueError("Use a nonnegative diametral clearance")
    if reference and reference not in doc.active.poses:
        raise ValueError("Choose an active reference component")
    state = state_for(doc, reference)
    remote = list(_walls(state, doc.active.poses.get(reference, ABS), "Bore"))
    if not remote:
        raise ValueError("Choose a part with at least one complete bore as the reference")
    parent = doc.design[doc.target]
    attached = {m["moving"] for m in parent["mates"] if not m.get("suppressed")}
    rows = []
    notes = []
    for r in parent["components"]:
        cid = r["id"]
        if cid == reference:
            continue
        if cid not in doc.active.poses:
            notes.append((cid, "Inactive component"))
            continue
        if (
            cid in attached
            or r.get("fixed")
            or r.get("hand_driver")
            or doc.active.freedom.get(cid, 0) != 6
            or cid in getattr(doc.active, "placement_sources", {})
        ):
            notes.append((cid, "Fixed, constrained or driven"))
            continue
        candidates = []
        for shaft in _walls(state_for(doc, cid), doc.active.poses[cid], "Outer"):
            for bore in remote:
                candidates.extend(
                    _proposals(cid, reference, shaft, bore, (distance, angle, gap), seats)
                )
        if not candidates:
            notes.append((cid, "No engaged shaft within limits"))
            continue
        if len(candidates) > 1:
            notes.append((cid, "Several possible matches. Review one or constrain manually."))
        rows.extend(candidates)
    return Review(
        (doc.owner, doc.revision, doc.work),
        reference,
        tuple(rows),
        tuple(notes),
        (linear, angular, clearance, seats),
    )


def _face(state, key):
    fid, _, name = key.partition(".")
    return next(face for tag, _, face in all_planes(state.shapes[fid]) if tag == name)


def confirm_contact(entry, local, base, remote, other):
    """Return the finite common seating area, or refuse a false plane coincidence."""
    try:
        a = _placed(_face(local, entry.seat), base)
        b = _placed(_face(remote, entry.support), other)
        area = a.common(b).Area
    except (StopIteration, KeyError, RuntimeError, Part.OCCError) as exc:
        raise ValueError("Reselect an unambiguous shoulder and seating face") from exc
    if area < 1e-6:
        raise ValueError("The aligned shoulder has no seating area on the selected support")
    return area


def verify_result(doc, change, selection):
    from assembly.components.deform import component_state

    children = index(doc.design[doc.target]["components"])
    state = change.model.parts[doc.target]
    measurements = []
    placed_shafts = []
    for r in selection:
        moving = component_state(state, change.model.parts, children[r.moving])
        fixed = (
            component_state(state, change.model.parts, children[r.reference])
            if r.reference
            else state
        )
        a, b = state.poses[r.moving], state.poses.get(r.reference, ABS)
        area = confirm_contact(r, moving, a, fixed, b) if r.seated else 0
        first = r.local.partition(".")[0]
        other = r.remote.partition(".")[0]
        shaft = _placed(moving.shapes[first], a)
        support = _placed(fixed.shapes[other], b)
        try:
            overlap = abs(shaft.common(support).Volume)
            for other_shaft in placed_shafts:
                if shaft.BoundBox.intersect(other_shaft.BoundBox):
                    overlap += abs(shaft.common(other_shaft).Volume)
        except (RuntimeError, Part.OCCError) as exc:
            raise ValueError("Could not confirm clearance on both selected bodies") from exc
        if overlap > 1e-5:
            raise ValueError(f"Interference at the proposed seat · {overlap:.5g} mm³")
        placed_shafts.append(shaft)
        measurements.append((area, state.freedom[r.moving]))
    return measurements


def plan(doc, review, selection, *, fix_reference=False, lock=False, follow=True):
    if review.epoch != (doc.owner, doc.revision, doc.work):
        raise ValueError("The assembly changed. Search again.")
    if not selection or any(s not in review.rows for s in selection):
        raise ValueError("Select at least one suggested shaft")
    if any(type(v) is not bool for v in (fix_reference, lock, follow)):
        raise ValueError("Choose fixed, lock and follow options")
    if len({s.moving for s in selection}) != len(selection):
        raise ValueError("Select at most one match per moving component")
    linear, angular, gap, seats = review.settings
    checked = scan(
        doc, review.reference, linear=linear, angular=angular, clearance=gap, seats=seats
    )
    if any(s not in checked.rows for s in selection):
        raise ValueError("The suggested geometry changed. Search again.")
    graph = doc.design
    parent = graph[doc.target]
    children = index(parent["components"])
    if fix_reference:
        if not review.reference:
            raise ValueError("The Work Part already defines the coordinate frame")
        ref = children[review.reference]
        if ref.get("hand_driver") or any(
            m["moving"] == review.reference and not m.get("suppressed") for m in parent["mates"]
        ):
            raise ValueError("Choose a free base to fix or leave its existing placement unchanged")
        ref["fixed"] = True
    for s in selection:
        name = children[s.moving]["name"][:70]
        axis = mate(
            "Coaxial",
            s.moving,
            s.reference,
            s.local,
            s.remote,
            reverse=s.reverse,
            name=name + " · shaft",
            lock=lock,
            follow_edits=follow,
        )
        parent["mates"].append(axis)
        if s.seated:
            parent["mates"].append(
                mate(
                    "Touch",
                    s.moving,
                    s.reference,
                    s.seat,
                    s.support,
                    reverse=True,
                    name=name + " · shoulder",
                    follow_edits=follow,
                )
            )
    change = doc.plan_design(graph, selection[0].moving)
    return change, verify_result(doc, change, selection)
