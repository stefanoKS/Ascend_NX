"""Part mirror controls. Group picks expand to the current feature identities."""

from core.design import index
from core.feature_groups import expand
from core.units import UNITS
from modeling.detail.part_mirror import JOINS, METHODS, parent
from ui.editor import button, label, row
from ui.selection.selections import ObjectList
from .part_mirror_inputs import (
    arm as _arm, collect, geometry_arguments, geometry_rows, plane_arguments, plane_rows,
)
from modeling.detail.part_mirror_geometry import placement
from modeling.detail.part_mirror_plan import plan_mirror
from modeling.sections import Inputs


def _selection(p, keys, bodies=False):
    chosen = set(expand(p.mirror_groups, keys))
    ids = [key for key in p.mirror_options if key in chosen]
    if bodies and any(k in p.mirror_groups for k in keys):
        ids = [key for key in ids if key not in p.d.active.consumed]
    return ids


def split(p, preset):
    p.infer_mirror = not p.uid and preset not in METHODS
    p.mirror_groups = index(p.d.design[p.d.target]["groups"])
    shapes = p.d.active.shapes
    p.mirror_options = {
        u: p.entries[u]["name"] for u in p.eligible if u in shapes and shapes[u].Faces
    }
    d, p.args = p.args, {}
    if not p.uid:
        keys = p.window.selected_ids()
        ids = _selection(p, keys, preset == "Bodies")
        if ids:
            d["target"], d["targets"] = ids[-1], ids[:-1]
        elif not d.get("target"):
            d["target"] = next(reversed(p.mirror_options), "")
        data = [p.entries[k] for k in [*d.get("targets", []), d.get("target")] if k in p.entries]
        features = data and all(parent(item) for item in data)
        d["method"] = preset if preset in METHODS else ("Features" if features else "Bodies")
        if d["method"] == "Bodies" and any(k in p.mirror_groups for k in keys):
            ids = _selection(p, keys, True)
            d["targets"], d["target"] = ids[:-1], ids[-1] if ids else ""
        d["base"] = ""
    elif "method" not in d:
        d["method"] = "Features" if d.get("base") else "Bodies"
        if d.get("base") and d["base"] != parent(p.entries[d["target"]]):
            d["before_after"] = True
    if not p.uid and preset not in ("Bodies", "Features"):
        selected = p.window.view.selected
        source = selected.partition(":")[0]
        if source in shapes and not shapes[source].Faces:
            d["method"] = "Geometry"
            p.infer_mirror = False
    p.mirror_options_data = d
    p.mirror_auto_name = p.name.text() if not p.uid else None


def plan(p, parameters):
    return plan_mirror(p.d, p.name.text().strip(), p.proposed, p.uid, parameters)


def advance_selection(p):
    if p.active in ("plane", "end_plane", "origin", "start_ref", "end_ref", "direction"):
        return False
    if p.value("method") == "Geometry":
        if not p.value("geometry"):
            return False
    elif not p.value("target"):
        return False
    if p.value("plane_method") in ("Existing", "Midplane"):
        _arm(p, "plane", "Select the mirror plane or a planar face")
    else:
        _arm(p, "origin", "Select a point for the mirror plane", "point")
    return True


def _suggest(p):
    """Keep unselected downstream edits when the receiver is unambiguous."""
    target = p.value("target")
    if p.infer_mirror and target and not p.value("targets"):
        inferred = "Features" if parent(p.entries.get(target, {})) else "Bodies"
        if inferred != p.value("method"):
            p.fields["method"].blockSignals(True)
            p.set_value("method", inferred)
            p.fields["method"].blockSignals(False)
    # An explicit receiving body must survive reselection of the source.
    if p.value("source") != p.suggested_receiver:
        if not p.value("before_after"):
            p.set_value("base", "")
        p.input_changed()
        return
    receiver = ""
    if p.value("method") == "Features" and target and target in p.d.active.consumed:
        lineage = {target}
        for uid in p.mirror_options:
            if parent(p.entries[uid]) in lineage:
                lineage.add(uid)
        tips = lineage - p.d.active.consumed
        if len(tips) == 1:
            receiver = tips.pop()
    p.suggested_receiver = receiver
    p.set_value("source", receiver)
    if not p.value("before_after"):
        p.set_value("base", "")
    p.input_changed()


def _choose_method(p):
    p.infer_mirror = False
    p.active = "geometry" if p.value("method") == "Geometry" else "target"
    _suggest(p)


def mount(p):
    d = p.mirror_options_data
    opts = list(reversed(p.mirror_options.items()))
    p.suggested_receiver = "" if p.uid else d.get("source", "")
    p.field("method", d["method"], METHODS, text="Method")
    p.field("target", d.get("target", ""), [("", "Select a seed"), *opts], text="Seed")
    p.pick_seed = button("Pick seed", lambda: _arm(p, "target", "Select a feature, group or body"))
    p.pick_extra = button(
        "Pick more", lambda: _arm(p, "targets", "Select more features, groups or bodies")
    )
    p.seed_buttons = row(p.pick_seed, p.pick_extra)
    p.form.addRow(p.seed_buttons)
    extra = d.get("targets", [])
    p.field("targets", extra, widget=ObjectList(opts, extra), text="More seeds")
    p.fields["targets"].list.setFixedHeight(55)
    p.field("before_after", d.get("before_after", False), text="Compare before and after solids")
    p.field("base", d.get("base", ""), [("", "Feature input"), *opts], text="Before feature")
    p.pick_base = button("Pick before solid", lambda: _arm(p, "base", "Pick the input solid"))
    p.form.addRow(p.pick_base)
    geometry_rows(p, d)
    plane_rows(p, d)
    p.field("join", d.get("join", "None"), JOINS, text="Join")
    p.field("tolerance", d.get("tolerance", "0.001 mm"), text="Sew tolerance")
    p.field("source", d.get("source", ""), [("", "Use seed"), *opts], text="Receiving body")
    p.pick_receiver = button(
        "Pick receiver", lambda: _arm(p, "source", "Select the current receiving body")
    )
    p.form.addRow(p.pick_receiver)
    p.field("allow_partial", d.get("allow_partial", False), text="Allow partial material changes")
    p.field("copy_threads", d.get("copy_threads", True), text="Copy symbolic thread curves")
    p.field("maintain_thread", d.get("maintain_thread", False), text="Maintain thread handedness")
    p.field("associative", True, text="Associative")
    p.field("separate", False, text="Separate results by source body")
    p.field("group_result", False, text="Group results")
    p.field("inherit_color", False, text="Inherit source color")
    p.field("inherit_material", False, text="Inherit material and density")
    p.option_groups = [("method", "Source", True), ("plane_method", "Mirror plane", True),
                       ("join", "Target and settings", True)]
    p.mirror_hint = label("")
    p.form.addRow(p.mirror_hint)
    p.fields["target"].currentIndexChanged.connect(lambda: _suggest(p))
    p.fields["method"].currentIndexChanged.connect(lambda: _choose_method(p))
    p.fields["plane_method"].currentIndexChanged.connect(
        lambda: p.arm("plane" if p.value("plane_method") in ("Existing", "Midplane") else "origin")
    )
    p.active = "geometry" if d["method"] == "Geometry" else "target"
    if not p.uid:
        _suggest(p)


def take(p, uid):
    key, _, sub = uid.partition(":")
    if p.active in ("position", "origin", "start_ref", "end_ref", "direction"):
        if not p.set_value(p.active, uid):
            p.window.prompt.setText("Select an earlier point or axis of the requested type")
        return True
    if p.active in ("plane", "end_plane"):
        try:
            if p.set_value(p.active, uid):
                return True
            if sub.startswith("Face") and p.set_value(p.active, p.window.face_support(uid)):
                return True
            raise ValueError("Select an earlier datum plane or planar face")
        except ValueError as exc:
            p.window.prompt.setText(str(exc))
            return True
    if p.value("method") == "Geometry":
        return collect(p, uid)
    if p.active not in ("source", "base", "targets") and p.set_value("plane", uid):
        return True
    ids = _selection(p, [key], p.value("method") == "Bodies")
    if not ids:
        p.window.prompt.setText("Choose a feature or body in the work part")
        return True
    if p.active == "targets":
        ids = list(dict.fromkeys(p.value("targets") + ids))
        p.set_value("targets", [k for k in ids if k != p.value("target")])
    elif p.active in ("source", "base"):
        if len(ids) == 1:
            p.set_value(p.active, ids[0])
        else:
            p.window.prompt.setText("Choose one receiving body or input")
    else:
        p.set_value("target", ids[-1])
        if key in p.mirror_groups:
            p.set_value("targets", ids[:-1])
    return True


def arguments(p):
    method = p.value("method")
    features, bodies, geometry = method == "Features", method == "Bodies", method == "Geometry"
    title = {"Features": "Mirror Feature", "Bodies": "Mirror Body", "Geometry": "Mirror Geometry"}
    p.heading.setText(("Edit " if p.uid else "") + title[method])
    if p.name.text() == p.mirror_auto_name:
        names = {rec["name"] for rec in p.entries.values()}
        n = 1
        while f"{title[method]} {n}" in names:
            n += 1
        p.mirror_auto_name = f"{title[method]} {n}"
        prior = p.name.blockSignals(True)
        p.name.setText(p.mirror_auto_name)
        p.name.blockSignals(prior)
    args = dict(method=method)
    args.update(geometry_arguments(p, geometry))
    if not geometry:
        args.update(target=p.value("target"), targets=p.value("targets"))
    keys = [args["target"], *args["targets"]]
    seed = p.entries.get(keys[0], {})
    reuse = features and len(keys) == 1 and seed.get("args", {}).get("plane")
    thread = features and not p.value("before_after") and any(
        p.entries.get(k, {}).get("op") in ("threaded_hole", "thread")
        and (p.value("copy_threads") or k not in p.d.active.decorations) for k in keys
    )
    join = p.value("join") if bodies else "None"
    receive = features or join != "None"
    p.show_field("target", not geometry)
    p.show_field("targets", not geometry)
    p.form.setRowVisible(p.seed_buttons, not geometry)
    p.show_field("before_after", features)
    p.show_field("base", features and p.value("before_after"))
    p.form.setRowVisible(p.pick_base, features and p.value("before_after"))
    p.show_field("allow_partial", features)
    p.show_field("position", features)
    p.form.setRowVisible(p.pick_reference, features)
    p.show_field("reuse_plane", bool(reuse))
    if reuse:
        p.fields["reuse_plane"].setToolTip("Reuse " + p.window.title_for(reuse))
    p.show_field("join", bodies)
    p.show_field("tolerance", join == "Sew")
    p.show_field("source", receive)
    p.form.setRowVisible(p.pick_receiver, receive)
    p.show_field("maintain_thread", thread)
    if receive:
        args["source"] = p.value("source")
    if features:
        args["allow_partial"] = p.value("allow_partial")
        args["before_after"] = p.value("before_after")
        args["base"] = (p.value("base") if args["before_after"] else parent(seed))
        args["reference_point"] = True
        if p.value("position"):
            args["position"] = p.value("position")
        if reuse and p.value("reuse_plane"):
            args["start_plane"] = reuse
        if thread:
            args["maintain_thread"] = p.value("maintain_thread")
        hint = ("Replay material changes in history order. The reflected reference point "
                "is available as Point1. Holes require full material.")
        if args["before_after"]:
            hint = "Select one seed and its input solid. All intervening changes will be mirrored."
    elif bodies:
        args["join"] = join
        if join == "Sew":
            args["tolerance"] = p.value("tolerance")
        hint = ("Originals remain active. Middle-click to select the plane." if not receive else
                "Choose a receiving body to keep the originals, or join to all originals.")
    else:
        hint = ("Pick objects, faces, edges or datums. Independent copies have no source link."
                if args["geometry"] else p.mirror_error or "Pick geometry or add an object with +.")
    new_copy = not p.uid and not receive
    can_detach = new_copy and not args.get("point_refs")
    follow = not can_detach or p.value("associative")
    separate = new_copy and bodies and len(keys) > 1
    individual = separate and p.value("separate")
    group = individual or (geometry and not follow and len(args["geometry"]) > 1)
    inherit = new_copy and bodies and (len(keys) == 1 or individual)
    selected = [p.entries.get(k, {}) for k in keys]
    visible = dict(associative=can_detach, separate=separate, group_result=group,
                   inherit_color=inherit and any("color" in rec for rec in selected),
                   inherit_material=inherit and any("density" in rec for rec in selected))
    for key, show in visible.items():
        p.show_field(key, show)
        if show and p.value(key) != (key == "associative"):
            args[key] = p.value(key)
    symbolic = follow and any(k in p.d.active.decorations for k in keys)
    if geometry:
        symbolic = follow and any(k in p.d.active.decorations and kind == "whole"
                                  for k, kind, _ in args["geometry"])
    p.show_field("copy_threads", symbolic)
    args["copy_threads"] = follow and p.value("copy_threads")
    p.fields["source"].setItemText(0, "Use seed" if features else "All originals")
    p.mirror_hint.setText(hint)
    args.update(plane_arguments(p))
    return args


def dimensions(p, args, dims, model, q):
    plane = placement(Inputs(args, q), model.frames, offset=False)
    distance = q.read(args["offset"], "length")
    dims["offset"] = (plane.o, plane.point((0, 0, distance)), 96, -50)
    if args.get("plane_method") == "Point and normal" and not args.get("origin"):
        for i, key in enumerate("xyz"):
            start = list(plane.o)
            start[i] = 0
            dims[key] = (tuple(start), plane.o, -92, -50 + i * 38)


def status(p, c):
    m = c.model.parts[p.d.target]
    s = m.shapes[c.uid]
    args = p.proposed
    n = len(args.get("geometry", [])) or 1 + len(args["targets"])
    unit = p.d.units
    scale = UNITS[unit][0]
    if args["method"] == "Features":
        source = args["source"] or args["target"]
        delta = (s.Volume - m.shapes[source].Volume) / scale**3
        return f"Seeds {n} · Receiving body {p.mirror_options[source]} · Net change {delta:+.6g} {unit}³"
    if args.get("separate") or args.get("associative") is False:
        count = len(m.shapes.keys() - p.d.active.shapes.keys())
        return f"Objects {n} · Results {count} · " + ("Independent" if not args.get("associative", True)
                                                      else "Associative")
    if s.Solids:
        volume = sum(solid.Volume for solid in s.Solids) / scale**3
        return f"Objects {n} · Solids {len(s.Solids)} · Volume {volume:.6g} {unit}³"
    if s.Faces:
        return f"Objects {n} · Faces {len(s.Faces)} · Area {s.Area / scale**2:.6g} {unit}²"
    if s.Edges:
        return f"Objects {n} · Edges {len(s.Edges)} · Length {s.Length / scale:.6g} {unit}"
    return f"Objects {n} · Point and datum origins {len(s.Vertexes)}"
