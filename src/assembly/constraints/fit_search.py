"""Propose exact wall and planar pairs within explicit angular and linear limits."""

from dataclasses import dataclass
from math import atan2, degrees, hypot, pi

from core.frames import cross, dot, sub
from core.model import placement
from core.rigid import compose
from core.topology import all_planes
from .fit import fit_record, state_for, tolerance, walls
from assembly.solver import mate


TYPES = ("Fit", "Coaxial", "Touch", "Align", "Parallel", "Perpendicular", "Distance")
DEFAULT = dict(kinds=list(TYPES[:4]), linear="0.1 mm", angular="1 deg")


@dataclass(frozen=True)
class Suggestion:
    kind: str
    local: str
    remote: str
    reverse: bool
    gap: float
    angle: float
    description: str
    offset: float = 0


def _angle(a, b):
    return atan2(hypot(*cross(a.z, b.z)), abs(dot(a.z, b.z)))


def _planar(state, pose):
    for fid, rec in state.outputs.items():
        if rec.get("construction"):
            continue
        for tag, frame, face in all_planes(state.shapes[fid]):
            key = fid + "." + tag
            if key in state.frames:
                yield key, rec["name"] + " · " + tag, compose(pose, frame), face


def _placed(face, frame):
    out = face.copy()
    out.Placement = placement(frame).multiply(out.Placement)
    return out


def _limits(doc, settings):
    kinds = settings["kinds"]
    if not kinds or not set(kinds) <= set(TYPES):
        raise ValueError("Enable at least one relation type")
    return tolerance(doc.result.quantities, settings["linear"], settings["angular"])


def _nearby(state, base):
    for key, name, frame, face in _planar(state, base):
        yield key, name, frame, _placed(face, base), True
    for key, wall in walls(state).items():
        yield key, wall.label, compose(base, state.frames[key]), _placed(wall.face, base), False


def _extra(local, base, remote, other, kinds, linear, angular):
    """Filter actual finite faces before suggesting support-normal relations."""
    from core.cad_values import bounds

    second = list(_nearby(remote, other))
    boxes = [bounds(row[3]) for row in second]
    for ka, na, a, fa, flat in _nearby(local, base):
        box = bounds(fa)
        for (kb, nb, b, fb, flat2), other_box in zip(second, boxes):
            if any(
                getattr(box, k + "Min") > getattr(other_box, k + "Max") + linear + 1e-7
                or getattr(other_box, k + "Min") > getattr(box, k + "Max") + linear + 1e-7
                for k in ("X", "Y", "Z")
            ):
                continue
            slope = _angle(a, b)
            near = []
            if slope <= angular + 1e-10:
                if "Parallel" in kinds:
                    near.append(("Parallel", slope))
                if "Distance" in kinds and flat and flat2:
                    near.append(("Distance", slope))
            if "Perpendicular" in kinds and pi / 2 - slope <= angular + 1e-10:
                near.append(("Perpendicular", pi / 2 - slope))
            if not near:
                continue
            gap = fa.distToShape(fb)[0]
            if gap > linear + 1e-8:
                continue
            for kind, error in near:
                reverse = kind != "Perpendicular" and dot(a.z, b.z) < 0
                offset = (
                    dot(sub(a.o, b.o), b.z) * (-1 if reverse else 1) if kind == "Distance" else 0
                )
                text = f"{kind} · gap {gap:.5g} mm · error {degrees(error):.5g}°"
                if kind == "Distance":
                    text += f" · offset {offset:.5g} mm"
                yield Suggestion(
                    kind, ka, kb, reverse, gap, error, text + "\n" + na + " → " + nb, offset
                )


def search(doc, moving, reference, settings):
    linear, angular = _limits(doc, settings)
    if not moving or moving == reference:
        raise ValueError("Choose a component and a different reference")
    local, remote = state_for(doc, moving), state_for(doc, reference)
    base, other = (
        doc.active.poses[moving],
        doc.active.poses[reference] if reference else doc.active.frames["ABS"],
    )
    kinds = set(settings["kinds"])
    hits = []

    def add(kind, key1, key2, rev, gap, angle, names):
        text = f"{kind} · {gap:.5g} mm · {degrees(angle):.5g}°\n{names}"
        hits.append(Suggestion(kind, key1, key2, rev, gap, angle, text))

    if kinds.intersection(("Fit", "Coaxial")):
        remote_walls = walls(remote)
        for u in walls(local).values():
            for v in remote_walls.values():
                a, b = compose(base, u.frame), compose(other, v.frame)
                angle = _angle(a, b)
                gap = hypot(*cross(sub(a.o, b.o), b.z))
                if gap > linear + 1e-8 or angle > angular + 1e-10:
                    continue
                names = u.label + " → " + v.label
                reverse = dot(a.z, b.z) < 0
                if "Fit" in kinds and u.form == v.form:
                    mismatch = abs(u.size - v.size)
                    if u.form == "Cylinder" and mismatch <= linear + 1e-8:
                        add("Fit", u.axis, v.axis, reverse, gap, angle, names)
                    elif (
                        u.form == "Cone"
                        and not reverse
                        and mismatch <= angular + 1e-10
                        and hypot(*sub(a.o, b.o)) <= linear + 1e-8
                    ):
                        add("Fit", u.axis, v.axis, False, hypot(*sub(a.o, b.o)), angle, names)
                if "Coaxial" in kinds:
                    a1, b1 = (
                        compose(base, local.frames[u.axis]),
                        compose(other, remote.frames[v.axis]),
                    )
                    add("Coaxial", u.axis, v.axis, dot(a1.z, b1.z) < 0, gap, angle, names)
    if kinds.intersection(("Touch", "Align")):
        candidates = list(_planar(remote, other))
        for ka, na, a, fa in _planar(local, base):
            for kb, nb, b, fb in candidates:
                angle = _angle(a, b)
                gap = abs(dot(sub(a.o, b.o), b.z))
                reverse = dot(a.z, b.z) < 0
                kind = "Touch" if reverse else "Align"
                if kind not in kinds or gap > linear + 1e-8 or angle > angular + 1e-10:
                    continue
                if reverse:
                    gap = _placed(fa, base).distToShape(_placed(fb, other))[0]
                    if gap > linear + 1e-8:
                        continue
                add(kind, ka, kb, reverse, gap, angle, na + " → " + nb)
    if kinds.intersection(("Parallel", "Perpendicular", "Distance")):
        hits.extend(_extra(local, base, remote, other, kinds, linear, angular))
    return sorted(hits, key=lambda h: (TYPES.index(h.kind), h.gap, h.angle, h.local, h.remote))


def plan(doc, settings, *, moving="", reference="", selected=None):
    _limits(doc, settings)
    graph = doc.design
    parent = graph[doc.target]
    parent["relation_search"] = settings
    if selected is None:
        return doc.plan_design(graph)
    if selected not in search(doc, moving, reference, settings):
        raise ValueError("Refresh the selected relation pair")
    if selected.kind == "Fit":
        entry = fit_record(
            doc,
            moving,
            reference,
            selected.local,
            selected.remote,
            linear=settings["linear"],
            angular=settings["angular"],
            reverse=selected.reverse,
        )
    else:
        entry = mate(
            selected.kind,
            moving,
            reference,
            selected.local,
            selected.remote,
            reverse=selected.reverse,
        )
        if selected.kind == "Distance":
            entry["distance"] = f"{selected.offset:.15g} mm"
    keys = ("kind", "moving", "reference", "local", "remote")
    for old in parent["mates"]:
        if not old.get("suppressed") and all(entry[key] == old[key] for key in keys):
            raise ValueError("This relation already exists")
    parent["mates"].append(entry)
    return doc.plan_design(graph, entry["id"])
