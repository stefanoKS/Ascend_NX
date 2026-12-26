"""Fit two uniquely identified cylindrical or conical walls.

The default checks radial or angular mismatch on every solve. An optional
diameter driver regenerates just the installed cylindrical pin or bore.
"""

from dataclasses import dataclass
from math import degrees, pi

from core.design import index
from core.frames import along, mul
from core.topology import axis_reference
from assembly.components.deform import component_state
from assembly.solver import mate


@dataclass(frozen=True)
class Wall:
    feature: str
    axis: str
    form: str
    side: str
    size: float
    frame: object
    face: object
    label: str


def walls(state):
    """A fit tracks a driven named axis. Reject multi-step or split candidates."""
    import Part
    from direct.seeds import cylinder_kind

    choices = {}
    for fid, record in state.outputs.items():
        shape = state.shapes[fid]
        if record.get("construction") or not shape.Solids:
            continue
        for face in shape.Faces:
            surface = face.Surface
            if not isinstance(surface, (Part.Cylinder, Part.Cone)):
                continue
            u0, u1, _, _ = face.ParameterRange
            if abs(u1 - u0 - 2 * pi) > 1e-6:
                continue
            try:
                axis = axis_reference(state, fid, face)
            except ValueError:
                continue
            side = cylinder_kind(face)
            if isinstance(surface, Part.Cone):
                form = "Cone"
                size = abs(surface.SemiAngle)
                direction = mul(tuple(surface.Axis), 1 if surface.SemiAngle > 0 else -1)
                frame = along(tuple(surface.Apex), direction)
                description = f"{degrees(size):.5g}°"
            else:
                form = "Cylinder"
                size = surface.Radius
                frame = state.frames[axis]
                description = f"Ø{2 * size:.6g} mm"
            position = tuple(face.CenterOfMass)
            point = ", ".join(f"{x:.5g}" if abs(x) > 1e-7 else "0" for x in position)
            label = f"{record['name']} · {side} {description} · ({point})"
            choices.setdefault(axis, []).append(
                Wall(fid, axis, form, side, size, frame, face, label)
            )
    return {k: items[0] for k, items in choices.items() if len(items) == 1}


def wall(state, key):
    chosen = walls(state).get(key)
    if not chosen:
        raise ValueError("Select one unambiguous full cylindrical or conical wall on this part")
    return chosen


def picked_axis(state, fid, subname):
    shape = state.shapes.get(fid)
    if shape is not None and subname.startswith("Edge") and subname[4:].isdigit():
        number=int(subname[4:])
        if 1<=number<=len(shape.Edges):
            import Part
            edge=shape.Edges[number-1]
            if isinstance(edge.Curve,Part.Circle):
                hits=[key for key,w in walls(state).items() if w.feature==fid
                      and any(edge.isSame(e) for e in w.face.Edges)]
                if len(hits)==1:
                    return hits[0]
    if shape is not None and subname.startswith("Face") and subname[4:].isdigit():
        number = int(subname[4:])
        if 1 <= number <= len(shape.Faces):
            face = shape.Faces[number - 1]
            for key, w in walls(state).items():
                if w.feature == fid and w.face.isSame(face):
                    return key
    raise ValueError("Pick a unique complete cylinder or cone wall, or its circular rim")


def tolerance(q, linear, angular):
    distance = q.read(linear, "length")
    angle = q.read(angular, "angle")
    if distance < 0 or not 0 <= angle < pi / 2:
        raise ValueError("Use a nonnegative tolerance and an angle below 90°")
    return distance, angle


def resolve(local_state, remote_state, m, q):
    a = wall(local_state, m["local"])
    b = wall(remote_state, m["remote"])
    if a.form != b.form or a.form != m["fit_form"] or [a.side, b.side] != m["fit_sides"]:
        raise ValueError("The selected wall changed type or side. Reselect the fit.")
    linear, angular = tolerance(q, m["radial_tolerance"], m["angle_tolerance"])
    difference = abs(a.size - b.size)
    if a.form == "Cylinder":
        if difference > linear + 1e-8:
            raise ValueError(f"Fit radius mismatch {difference:.6g} mm exceeds {linear:.6g} mm")
        return "Coaxial", a.frame, b.frame
    if m.get("reverse"):
        raise ValueError("Conical fit must align the taper directions")
    if difference > angular + 1e-10:
        raise ValueError(
            f"Fit half-angle mismatch {degrees(difference):.6g}° exceeds {degrees(angular):.6g}°"
        )
    return "Concentric", a.frame, b.frame


def state_for(doc, cid):
    if not cid:
        return doc.active
    if cid not in doc.active.poses:
        raise ValueError("Choose an active component of the Work Part")
    child = index(doc.design[doc.target]["components"])[cid]
    return component_state(doc.active, doc.model.parts, child)


def fit_record(
    doc,
    moving,
    reference,
    local,
    remote,
    *,
    linear="0.1 mm",
    angular="1 deg",
    match=False,
    reverse=False,
    lock=False,
    name="Fit",
):
    if not moving or moving == reference:
        raise ValueError("Select two different components or use the Work Part as reference")
    a = wall(state_for(doc, moving), local)
    b = wall(state_for(doc, reference), remote)
    if a.form != b.form:
        raise ValueError("Choose two cylinders or two cones")
    if match and a.form != "Cylinder":
        raise ValueError("Only a cylindrical fit can drive an installed diameter")
    tolerance(doc.result.quantities, linear, angular)
    return mate(
        "Fit",
        moving,
        reference,
        local,
        remote,
        name=name,
        reverse=reverse,
        lock=lock,
        fit_form=a.form,
        fit_sides=[a.side, b.side],
        radial_tolerance=linear,
        angle_tolerance=angular,
        match_diameter=match,
    )


def constrain(doc, moving, reference, local, remote, *, uid="", **settings):
    record = fit_record(doc, moving, reference, local, remote, **settings)
    graph = doc.design
    mates = graph[doc.target]["mates"]
    if uid:
        old = index(mates).get(uid)
        if not old or old["kind"] != "Fit":
            raise ValueError("Choose an existing Fit constraint")
        record["id"] = uid
        old.update(record)
    else:
        mates.append(record)
    return doc.plan_design(graph, record["id"])


def drive_diameters(parent, result, parts, design, apply):
    """Resolve upstream driven sizes before solving the independent pose graph."""
    children = index(parent["components"])
    active = {}
    for m in parent["mates"]:
        if m["kind"] != "Fit" or not m.get("match_diameter") or m.get("suppressed"):
            continue
        cid = m["moving"]
        if cid not in children or children[cid].get("suppressed"):
            continue
        if cid in active or children[cid].get("deformation"):
            raise ValueError("Only one installed size may drive a component")
        active[cid] = m
    pending = set()
    done = set()

    def drive(cid):
        if cid in done or cid not in active:
            return
        if cid in pending:
            raise ValueError("Circular Fit size drivers")
        pending.add(cid)
        m = active[cid]
        ref = m["reference"]
        drive(ref)
        if ref and ref not in children:
            raise ValueError("Restore the Fit reference component")
        target = component_state(result, parts, children[ref]) if ref else result
        remote = wall(target, m["remote"])
        local = wall(parts[children[cid]["definition"]], m["local"])
        if remote.form != "Cylinder" or local.form != "Cylinder":
            raise ValueError("Choose cylinders to match an installed diameter")
        fid = local.axis.partition(".")[0]
        part = design[children[cid]["definition"]]
        rec = index(part["features"]).get(fid, {})
        if rec.get("op") not in ("cylinder", "hole"):
            raise ValueError("Choose an editable cylinder or simple hole as the moving side")
        apply(
            children[cid], dict(feature=fid, field="diameter", value=f"{2 * remote.size:.16g} mm")
        )
        pending.remove(cid)
        done.add(cid)

    for cid in active:
        drive(cid)
