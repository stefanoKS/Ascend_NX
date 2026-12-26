"""Additional controls in the existing hole and threaded-hole editors."""

from core.units import UNITS
from machining.hole_options import EXTRA, THREADED, advanced, profile


def split(panel):
    panel.source_points = panel.args.pop("source_points", [])
    keys = {**EXTRA, **(THREADED if panel.kind == "threaded_hole" else {})}
    panel.hole_options = {k: panel.args.pop(k, value) for k, value in keys.items()}


def mount(panel):
    from .hole_widgets import controls
    from .hole_dimensions import HoleGrip

    controls(panel)
    panel.surface_grip = HoleGrip(panel)
    panel.apply.clicked.connect(lambda: _continue_cut(panel))


def _continue_cut(panel):
    """Apply keeps the dialog alive. Continue on the committed solid, not its input."""
    if not panel.applied or panel.uid or panel.proposed.get("hole_boolean") == "None":
        return
    uid = panel.hole_preview_uid
    if uid not in panel.d.active.outputs:
        return
    panel.surface_grip.reset()
    if panel.dimensions:
        panel.dimensions.locate({})
    panel.building = True
    try:
        panel.adding_centers = panel.picking_center = False
        panel.multi_button.setText("Pick multiple centres")
        if panel.proposed.get("targets"):
            # A series is a compound. A later stack needs distinct, new members.
            panel.set_value("targets", [])
            panel.set_value("target", "")
            panel.feedback.setText("Applied. Select a new stack of separate solids.")
            return
        box = panel.fields["target"]
        if box.findData(uid) < 0:
            box.insertItem(1, panel.entries[uid]["name"], uid)
        panel.set_value("target", uid)
        for key, title in panel.window.frame_options("plane"):
            if key.partition(".")[0] == uid:
                for field in ("plane", "x_plane", "y_plane", "start_plane", "end_plane", "head_plane"):
                    combo = panel.fields[field]
                    if combo.findData(key) < 0:
                        combo.addItem(title, key)
        panel.feedback.setText("Applied. Pick a new center on the drilled solid or edit the position.")
    finally:
        panel.building = False


def arguments(panel, args):
    from .hole_widgets import read

    return read(panel, args)


def take(panel, uid):
    from .hole_widgets import take_reference

    return take_reference(panel, uid)


def place(panel, pos):
    from .hole_widgets import pick_center

    return pick_center(panel, pos)


def display_inputs(panel, args, model, q, uid):
    anchor = model.anchors.get(uid + ".Axis")
    plane = model.frames[args["plane"]]
    effective = profile(panel.kind, args)
    panel.hole_diameter = q.read(effective["diameter"], "length")
    if panel.kind == "threaded_hole":
        panel.hole_diameter += 2 * q.read(effective["clearance"], "length")
    panel.hole_pitch = (
        q.read(effective["pitch"], "length") if panel.kind == "threaded_hole" else None
    )
    args["diameter"] = f"{panel.hole_diameter:.16g} mm"
    panel.hole_axis = anchor
    panel.hole_review = (model, q)
    if anchor:
        x, y, _ = plane.local_point(anchor.o)
        args.update(x=f"{x:.16g} mm", y=f"{y:.16g} mm")


def dimensions(panel, dims):
    from .hole_dimensions import locate

    panel.surface_grip.reset()
    if advanced(panel.kind, panel.proposed):
        locate(panel, *panel.hole_review, dims)
        panel.surface_grip.sync(dims)
        return
    if panel.hole_axis and not panel.proposed.get("through", True):
        # Keep the original kernel's tolerance for partial bores and breakouts.
        from core.frames import add, mul

        _, q = panel.hole_review
        axis = panel.hole_axis
        travel = mul(axis.z, 1 if panel.proposed.get("reverse") else -1)
        entry = axis.o
        if panel.proposed.get("style") in ("Counterbore", "Countersink"):
            from math import tan

            raw = panel.proposed
            if raw["style"] == "Counterbore":
                seat = q.read(raw["head_depth"], "length")
            else:
                delta = q.read(raw["head_diameter"], "length") - panel.hole_diameter
                seat = delta / (2 * tan(q.read(raw["angle"], "angle") / 2))
            entry = add(entry, mul(travel, -seat))
            if raw["style"] == "Counterbore":
                dims["head_depth"] = (entry, axis.o, 114, -20)
        depth = q.read(panel.proposed["depth"], "length")
        dims["depth"] = (entry, add(entry, mul(travel, depth)), 100, 59)
        panel.surface_grip.sync(dims)
    if panel.hole_axis and panel.kind == "threaded_hole":
        radius = panel.hole_diameter / 2
        a = panel.hole_axis
        dims["diameter"] = (a.point((-radius, 0, 0)), a.point((radius, 0, 0)), 0, -55)
    for key in list(dims):
        if key in panel.rows and not panel.form.isRowVisible(panel.rows[key]):
            dims.pop(key, None)


def status(panel, change):
    panel.hole_preview_uid = change.uid
    result = change.model.parts[panel.d.target]
    body = result.shapes[change.uid]
    scale = UNITS[panel.d.units][0]
    count = sum(
        1 for key in result.anchors if key.startswith(change.uid + ".Axis") and " " not in key
    )
    pitch = f" · pitch {panel.hole_pitch / scale:.6g} {panel.d.units}" if panel.hole_pitch else ""
    n = len(body.Solids)
    size = "last Ø" if n > 1 else "Ø"
    return f"{count} {'bore' if count == 1 else 'bores'}  ·  {size}{panel.hole_diameter / scale:.6g} {panel.d.units}{pitch}\n{n} {'solid' if n == 1 else 'solids'}   ·   {body.Volume / scale**3:,.5f} {panel.d.units}³"
