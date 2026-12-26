"""Replace Blend uses the common preview, dimensions and feature transaction."""
from PySide6.QtCore import QSignalBlocker

from core.units import UNITS
from direct.kernel import radius_source
from direct.seeds import face_options, face_seed, saved_choice
from ui.editor import label
from ui.parameters.reference_steps import ReferenceStep


def split(p):
    # Older projects deliberately recorded a bevel. Reopening one must never
    # convert its setbacks to a guessed fillet radius.
    p.legacy_bevel = bool(p.uid and "replacement" not in p.original["args"])
    if not p.legacy_bevel:
        p.blend_inputs = p.args
        p.args = {k:p.args[k] for k in ("target", "face")}


def _choices(p, body):
    return [("", "Select a blend"), *face_options(p.d.active.shapes.get(body), p.kind)]


def _arm(p, key):
    p.arm_face()
    p.active = key
    w = p.window
    # An edited blend consumes its input body. Present the original topology
    # while picking, never apply a preview's face number to that input.
    target = p.value("target")
    if p.uid in w.scene_ids and target not in w.scene_ids and target in p.d.active.shapes:
        item = w.scene_ids.pop(p.uid)
        w.scene_ids[target] = {**item, "id":target, "feature":target,
                               "shape":p.d.active.shapes[target], "preview":False, "pickable":True}
        w.view.scene.set_items(list(w.scene_ids.values()))
        w.view.update()
    for field, step in p.steps.items():
        step.active(field == key)
    w.prompt.setText("Select the blend supplying the radius" if key=="face2"
                     else "Select the blend to replace")


def _clear(p, key):
    p.set_value(key, "")
    _arm(p, key)


def _step(p, key, title):
    box = p.fields[key]
    step = ReferenceStep(key, title, box, lambda k:_arm(p,k), lambda k:_clear(p,k), panel=p)
    p.form.insertRow(p.form.getWidgetPosition(box)[0], step)
    p.steps[key] = step


def mount(p):
    if p.legacy_bevel:
        p.heading.setText("Edit Replace Blend · Legacy Bevel")
        p.form.addRow(label("This saved feature makes a bevel. Edit both setbacks to retain its original construction."))
        return
    raw = p.blend_inputs
    p.steps = {}
    _step(p, "face", "Blend to Replace")
    inherit = p.field("inherit_radius", "face2" in raw, text="Inherit Radius from Face")
    p.field("radius", raw.get("radius","")).setPlaceholderText("Radius or expression")
    bodies = [("", "Same body"), *[(k,t) for k,t in p.options("base") if k]]
    p.field("base", raw.get("base",""), bodies, text="Radius body")
    owner = p.value("base") or p.value("target")
    p.radius_owner = owner
    choices = _choices(p, owner)
    seed = raw.get("face2","")
    if seed:
        # An upstream size edit changes the cylinder key, even if both planes
        # still identify the same, unique round.
        shape = p.d.active.shapes.get(owner)
        _, seed, _ = radius_source(shape, seed, raw.get("radius_supports"))
        seed = saved_choice(shape, seed, choices)
    p.field("face2", seed, choices, text="Radius face")
    _step(p, "face2", "Radius from Face")
    p.inherited_size = label("")
    p.form.addRow(p.inherited_size)
    p.option_groups = [("target", "Blend Face", True), ("inherit_radius", "Radius", True)]
    p.active = "face" if not p.value("face") else ""
    inherit.toggled.connect(lambda on: _switch(p,on))


def _switch(p, on):
    if not p.building and on and p.value("face") and not p.value("face2"):
        _arm(p, "face2")
    elif not on and p.active in ("base", "face2"):
        p.active = ""
        p.steps["face2"].active(False)


def take(p, uid):
    if p.legacy_bevel:
        return False
    body, _, sub = uid.partition(":")
    if not sub.startswith("Face"):
        return False
    donor = p.value("inherit_radius") and p.active in ("base","face2")
    key = "face2" if donor else "face"
    try:
        if body not in p.d.active.shapes or body not in p.eligible:
            raise ValueError("Pick a blend on an earlier body in the Work Part")
        seed = face_seed(p.d.active.shapes[body], sub)
        if seed not in dict(_choices(p, body)):
            raise ValueError("Select a straight quarter-round")
        # A detached sheet can have the same cylinder as an eligible solid.
        # Never apply its seed to whichever body was previously selected.
        owner = "" if donor and body == p.value("target") else body
        if not p.set_value("base" if donor else "target", owner):
            raise ValueError("Choose a blend on a solid body in the Work Part")
        if not p.set_value(key, seed):
            raise ValueError("Select a blend on the chosen body")
        if not donor and p.value("inherit_radius") and not p.value("face2"):
            _arm(p, "face2")
    except ValueError as exc:
        _clear(p, key)
        p.window.prompt.setText(str(exc))
    return True


def arguments(p, args):
    if p.legacy_bevel:
        return args
    inherited = p.value("inherit_radius")
    p.show_field("radius", not inherited)
    for field in ("base","face2"):
        p.show_field(field, inherited)
    p.form.setRowVisible(p.steps["face2"], inherited)
    p.form.setRowVisible(p.inherited_size, inherited)
    p.inherited_size.clear()
    owner = p.value("base") or args["target"]
    if owner != p.radius_owner:
        p.radius_owner = owner
        box = p.fields["face2"]
        with QSignalBlocker(box):
            box.clear()
            for k,t in _choices(p, owner):
                box.addItem(t, k)
    for key,step in p.steps.items():
        step.sync()
        step.active(p.active==key and (key=="face" or inherited))
    # A pre-Round build requires two positive setbacks. Explicit zeros prevent
    # it from falling back to its bevel defaults and producing a different part.
    args.update(replacement="Round", setback=0, setback2=0)
    if not args["face"]:
        raise ValueError("Select the blend to replace")
    if not inherited:
        args["radius"] = p.value("radius")
        if not str(args["radius"]).strip():
            raise ValueError("Enter a radius or inherit it from another blend")
    else:
        donor, seed, planes = radius_source(p.d.active.shapes.get(owner), p.value("face2"))
        args.update(base=p.value("base"), face2=seed, radius_supports=planes)
        size = donor.Surface.Radius / UNITS[p.d.units][0]
        p.inherited_size.setText(f"Inherited radius   {size:.8g} {p.d.units}")
    return args
