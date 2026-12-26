"""Primitive construction methods in the shared Modeling task panel."""

import Part
from core.frames import add, sub, mul, dot
from core.geometry_datums import edge_token, edge_by_token
from core.units import UNITS
from modeling.primitives import METHODS, BLOCK, CONE, CYLINDER, SPHERE, resolve
from ui.editor import button, label, row
from ui.viewport.manipulator import Handle

ARCS = {CONE[-1], CYLINDER[-1], SPHERE[-1]}
ARCFIELDS = {"base_arc": ("source", "arc_key"), "top_arc": ("second", "arc2_key")}
NAMES = {
    CONE[1]: "Two Ø and half angle",
    CONE[2]: "Base Ø, height, half angle",
    CONE[3]: "Top Ø, height, half angle",
    CYLINDER[0]: "Axis, Ø and height",
}
LABELS = {
    "position": "Origin",
    "end_ref": "Far corner",
    "direction": "Axis",
    "associative": "Associative inputs",
    "reverse": "Reverse direction",
    "x2": "Far X",
    "y2": "Far Y",
    "z2": "Far Z",
}


def token(p, uid):
    body, _, detail = uid.partition(":")
    if body not in p.eligible or body not in p.d.active.shapes:
        raise ValueError("Pick a circular arc or edge on an earlier feature")
    shape = p.d.active.shapes[body]
    key = edge_token(shape, detail, follow_rim=True) if detail else ""
    if not isinstance(edge_by_token(shape, key).Curve, Part.Circle):
        raise ValueError("Choose a circular edge")
    return body + "|" + key


def split(p):
    op = p.kind
    old = p.args
    p.primitive_pick = ""
    p.primitive_fixed = old.pop("fixed_placement", None)
    p.primitive_arcs = {}
    for field, (name, key) in ARCFIELDS.items():
        source = old.pop(name, "")
        edge = old.pop(key, "")
        p.primitive_arcs[field] = source + "|" + edge if source else ""
    selected = p.window.selected_id()
    if not p.uid:
        try:
            old["plane"] = p.window.preselected_plane() or old["plane"]
        except ValueError:
            pass
        if selected in dict(p.options("position")):
            old["position"] = selected
        if op in ("cone", "cylinder") and selected in dict(p.options("direction")):
            old["direction"] = selected
        if op != "block" and selected in p.eligible:
            try:
                p.primitive_arcs["base_arc"] = token(p, p.window.view.selected)
                old["method"] = METHODS[op][-1]
            except (ValueError, AttributeError, RuntimeError):
                pass
    inputs = dict(method=METHODS[op][0], plane="ABS.XY")
    if op in ("cone", "cylinder"):
        inputs["direction"] = ""
    inputs.update(position="", x=0, y=0, z=0)
    if op == "block":
        inputs.update(end_ref="", x2=120, y2=60, z2=10)
    inputs.update(old)
    if op == "cone":
        inputs.setdefault("half_angle", 15)
    if op != "sphere":
        inputs.setdefault("reverse", False)
    inputs.setdefault("associative", not p.primitive_fixed)
    inputs.setdefault("boolean", "New")
    targets = [key for key, _ in p.options("target") if key]
    inputs.setdefault("target", selected if selected in targets else next(iter(targets), ""))
    p.args = inputs


def _title(p, value):
    uid, _, key = value.partition("|")
    return p.entries.get(uid, {}).get("name", uid) + (" · edge" if key else "")


def mount(p):
    p.primitive_note = label("")
    p.pick_origin = button(
        "Pick corner" if p.kind == "block" else "Pick center", lambda: arm(p, "position")
    )
    p.pick_opposite = button("Pick far corner", lambda: arm(p, "end_ref"))
    p.pick_coordinates = row(p.pick_origin, p.pick_opposite)
    p.form.insertRow(2, p.pick_coordinates)
    if p.kind != "block":
        choices = [("", "Pick a circular edge")]
        for fid in reversed(p.eligible):
            shape = p.d.active.shapes.get(fid)
            if (
                shape is not None
                and not shape.Faces
                and len(shape.Edges) == 1
                and isinstance(shape.Edges[0].Curve, Part.Circle)
            ):
                choices.append((fid + "|", p.entries[fid]["name"]))
        for field, value in p.primitive_arcs.items():
            if field == "top_arc" and p.kind != "cone":
                continue
            if value and value not in dict(choices):
                choices.append((value, _title(p, value)))
            p.field(field, value, choices, text="First arc" if field == "base_arc" else "Last arc")
        p.pick_arc = button("Pick circular edge", lambda: arm(p, "base_arc"))
        p.pick_top = button("Pick last arc", lambda: arm(p, "top_arc"))
        p.arc_buttons = row(p.pick_arc, p.pick_top)
        p.form.addRow(p.arc_buttons)
        if p.primitive_arcs["base_arc"] and p.kind == "cone":
            p.active = "top_arc"
    p.form.addRow(p.primitive_note)


def arm(p, key):
    p.active = key
    if key in ARCFIELDS:
        p.primitive_pick = ""
        p.window.set_filter("edge")
        p.window.prompt.setText(
            "Pick the circular edge for "
            + ("the last section" if key == "top_arc" else "the first section")
        )
    else:
        p.primitive_pick = key
        p.window.prompt.setText(
            "Click on the construction plane at the given Z level. Esc cancels the command."
        )


def take(p, uid):
    method = p.value("method")
    if (
        p.active == "target"
        and p.value("boolean") != "New"
        and p.set_value("target", uid.partition(":")[0])
    ):
        return True
    if method in ARCS:
        key = "top_arc" if p.active == "top_arc" and p.kind == "cone" else "base_arc"
        try:
            value = token(p, uid)
        except (ValueError, RuntimeError, AttributeError) as exc:
            p.window.prompt.setText(str(exc))
            return True
        box = p.fields[key]
        if box.findData(value) < 0:
            box.addItem(_title(p, value), value)
        p.set_value(key, value)
        if key == "base_arc" and p.kind == "cone":
            p.active = "top_arc"
        return True
    if "direction" in p.fields and p.set_value("direction", uid):
        return True
    two = method in BLOCK[1:]
    key = "end_ref" if p.active == "end_ref" and two else "position"
    if p.set_value(key, uid):
        if key == "position" and two:
            p.active = "end_ref"
        return True
    return False


def plane_point(view, pos, plane, z=0):
    x = (pos.x() - view.width() / 2 - view.pan.x()) / view.scale
    y = (view.height() / 2 + view.pan.y() - pos.y()) / view.scale
    origin = add(view.focus, view.camera.vector((x, y, 0)))
    ray = (
        sub(origin, add(view.focus, mul(view.camera.z, view.eye_distance)))
        if view.perspective
        else view.camera.z
    )
    normal = dot(ray, plane.z)
    if abs(normal) < 1e-9:
        raise ValueError("Turn the view to see the placement plane")
    t = (z + dot(sub(plane.o, origin), plane.z)) / normal
    if view.perspective and t <= -1:
        raise ValueError("The point lies behind the camera")
    return plane.local_point(add(origin, mul(ray, t)))


def place(p, pos):
    if not p.primitive_pick:
        return False
    try:
        key = p.primitive_pick
        suffix = "2" if key == "end_ref" else ""
        axis = p.value("direction") if "direction" in p.fields else ""
        f = p.d.active.frames[axis or p.value("plane")]
        z = "z2" if suffix and p.value("method") == BLOCK[2] else "z"
        from ui.parameters.dimension_inputs import quantities
        from core.dimension_inputs import reference

        h = quantities(p).read(reference(p.value(z)), "length")
        x, y, _ = plane_point(p.window.view, pos, f, h)
        p.building = True
        try:
            p.set_value(key, "")
            for name, n in zip(("x", "y"), (x, y)):
                p.set_value(name + suffix, f"{n / UNITS[p.d.units][0]:.12g}")
        finally:
            p.building = False
        p.primitive_pick = ""
        p.input_changed()
        if key == "position" and p.value("method") in BLOCK[1:]:
            arm(p, "end_ref")
        else:
            p.window.prompt.setText("Edit the dimensions in the view or the panel")
    except (ValueError, KeyError) as exc:
        p.window.prompt.setText(str(exc))
    return True


def arguments(p, a):
    op = p.kind
    method = a["method"]
    frozen = p.primitive_fixed if not a["associative"] else None
    arc = method in ARCS
    second = method in BLOCK[1:]
    active = {"method", "associative", "boolean"}
    if a["boolean"] != "New":
        active.add("target")
    if op != "sphere" and method not in (BLOCK[2], CONE[-1]):
        active.add("reverse")
    if not arc:
        if frozen is None:
            active.update(("position", "direction" if a.get("direction") else "plane"))
            if op in ("cone", "cylinder"):
                active.add("direction")
        if not ("position" in frozen if frozen else a["position"]):
            active.update("xyz")
        if second:
            if not frozen:
                active.add("end_ref")
            if not ("end_ref" in frozen if frozen else a["end_ref"]):
                active.update(("x2", "y2"))
                if method == BLOCK[-1]:
                    active.add("z2")
        if method == BLOCK[0]:
            active.update(("length", "width"))
        if op != "block" and method != CONE[3]:
            active.add("diameter")
        if op == "cone" and method != CONE[2]:
            active.add("top_diameter")
        if op == "cone" and method != CONE[0]:
            active.add("half_angle")
    if op != "sphere" and method not in (BLOCK[2], CONE[1], CONE[-1]):
        active.add("height")
    for key in a:
        p.show_field(key, key in active)
    if op != "block":
        p.show_field("base_arc", arc and not frozen)
        p.show_field("top_arc", arc and not frozen and op == "cone")
        p.arc_buttons.setVisible(arc and not frozen)
        p.pick_top.setVisible(op == "cone")
    p.pick_coordinates.setVisible(not arc and not frozen)
    p.pick_opposite.setVisible(second)
    if arc or frozen or (p.primitive_pick == "end_ref" and not second):
        p.primitive_pick = ""
    note = (
        "Turn on associative inputs to select new references. The current placement is fixed."
        if frozen
        else (
            "Pick two coaxial circles on distinct planes."
            if method == CONE[-1]
            else "The angle is measured from the axis. A positive value narrows toward the top."
            if method in CONE[2:4]
            else "Height is derived from the diameters and the positive angle to the axis."
            if method == CONE[1]
            else "The second corner is projected onto the first level."
            if method == BLOCK[1]
            else "Coordinates are local to the axis."
            if a.get("direction") and not arc
            else ""
        )
    )
    p.primitive_note.setText(note)
    p.primitive_note.setVisible(bool(note))
    args = {
        k: v
        for k, v in a.items()
        if k in active and (v != "" or k not in ("direction", "end_ref", "position"))
    }
    if frozen:
        args["fixed_placement"] = frozen
    elif arc:
        for name, (source, key) in ARCFIELDS.items():
            if name not in p.fields:
                continue
            uid, _, edge = p.value(name).partition("|")
            if uid:
                args[source] = uid
            if edge:
                args[key] = edge
    if method == METHODS[op][0]:
        args.pop("method")
    if args.get("boolean") == "New":
        args.pop("boolean")
    if not args.get("reverse"):
        args.pop("reverse", None)
    if a["associative"]:
        args.pop("associative")
    return args


def dimensions(p, a, model, dims, q):
    s = dimension_lines(p.kind, a, model, dims, q)
    if "height" in a:
        axis = s.base
        if p.kind == "block" and a.get("reverse"):
            from core.frames import Frame

            axis = Frame(s.base.point((0, 0, s.height)), axis.x, axis.y, axis.z).reversed()
        p.window.view.handle = Handle("translate", axis, s.height)


def dimension_lines(operation, a, model, dims, q):
    """Return the same exact witness points for feature and multi-feature editing."""
    s = resolve(operation, a, q, model.frames, model.shapes)

    def at(x=0, y=0, z=0):
        return s.base.point((x, y, z))

    if operation == "block":
        if "length" in a:
            dims["length"] = (at(), at(s.length), 0, 44)
            dims["width"] = (at(s.length), at(s.length, s.width), 65, 18)
        if "x2" in a:
            from core.rigid import unpack

            plane = (
                unpack(a["fixed_placement"]["plane"])
                if a.get("fixed_placement")
                else model.frames[a["plane"]]
            )
            corners = [0, 0, 0]
            for i, (name, offset) in enumerate(
                zip(("x2", "y2", "z2"), ((0, 44), (66, 18), (-62, -48)))
            ):
                if name in a:
                    before = plane.point(corners)
                    corners[i] = q.read(a[name], "length")
                    dims[name] = (before, plane.point(corners), *offset)
        if "height" in a:
            dims["height"] = (at(0, s.width), at(0, s.width, s.height), -67, 0)
    else:
        r = s.diameter / 2
        if "diameter" in a:
            dims["diameter"] = (at(-r), at(r), 42, 77) if s.height else (at(-r), at(r), 0, -57)
        if "height" in a:
            dims["height"] = (at(r), at(r, 0, s.height), 80, 0)
        if "top_diameter" in a:
            dims["top_diameter"] = (
                at(-s.top / 2, 0, s.height),
                at(s.top / 2, 0, s.height),
                -78,
                -50,
            )
        if "half_angle" in a:
            dims["half_angle"] = (at(r), at(s.top / 2, 0, s.height), -105, 22)
    return s
