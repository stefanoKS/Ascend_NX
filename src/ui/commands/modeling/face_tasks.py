"""Direct face task controls, dimension leaders, and press-and-hold selection review."""

from math import degrees
from FreeCAD import Vector
import Part
from PySide6.QtWidgets import QPushButton

from core.cad_values import center_of_mass
from core.frames import ABS, along
from core.units import UNITS
from direct.face_rules import EXTRAS, GROUPS, OPERATIONS as OPERATIONS, selected
from direct.fields import DEFAULTS
from direct.seeds import resolve
from direct.face_edit import _delta
from modeling.sections import Inputs
from ui.editor import label
from ui.viewport.manipulator import Handle


def split(p):
    p.face_opts = {k: p.args.pop(k) for k in list(p.args) if k not in DEFAULTS[p.kind]}
    p.provisional_face = (
        not p.uid and p.args.get("face") == "Top" and ":Face" not in p.window.view.selected
    )
    p.face_drag = None


def mount(p):
    op = p.kind

    def add(key, caption=None, options=None):
        default = EXTRAS[key]
        if op == "copy_face" and key == "motion":
            default = "XYZ"
        if op == "paste_face" and key == "angle":
            default = 0
        if options is None and key in ("axis", "end_plane", "frame", "plane", "position"):
            options = p.options(key)
        return p.field(key, p.face_opts.get(key, default), options, text=caption)

    if op in GROUPS:
        rules = (
            ["Selected", "Connected"] if op == "resize_blend" else ["Selected", "Mirror", "Clones"]
        )
        if op in ("move_face", "offset_region", "pull_face"):
            rules.append("Parallel")
        add("face_rule", "Find faces", rules)
        add("end_plane", "Mirror plane")
        p.review_button = QPushButton("Hold to review selected faces")
        p.review_button.pressed.connect(lambda: review(p))
        p.review_button.released.connect(lambda: restore(p))
        p.form.addRow(p.review_button)
        p.form.addRow(
            label(
                "Pick one straight round. Connected follows equal convex quarter-rounds across miters and toroidal corners. Hold to review the chosen round in orange and the chain in teal."
                if op == "resize_blend"
                else "Orange marks your picks and teal marks related faces. Select one side of a mirrored pair. Clones need matching holes or bosses."
            )
        )
    if op in ("move_face", "copy_face"):
        choices = ["Along axis", "XYZ", "Rotate"]
        if op == "move_face":
            choices.insert(0, "Normal")
            for name in "xyz":
                add(name, name.upper())
        else:
            add("distance")
        add("motion", "Motion", choices)
        add("axis", "Motion axis")
        add("frame", "XYZ in")
        from .face_translation import FaceTranslation
        p.translation = FaceTranslation(p)
        add("angle")
        add("through_center", "Axis through first face center")
    if op == "pull_face":
        add("limit", "Limit", ("Value", "Until Selected"))
        add("plane", "Stop plane")
    if op == "replace_face":
        add("replacement", "Support", ("Plane", "Face"))
        p.reference_button = next(
            (b for b in p.findChildren(QPushButton) if b.text() == "Pick reference face"), None
        )
        p.form.addRow(
            label(
                "Use the reference support beyond its trimmed bounds. A full cylinder parallel to a planar wall makes an outside crown."
            )
        )
    if op == "paste_face":
        add("position", "Project point")
        add("angle", "In-plane rotation")
    if "distance" in p.fields:
        add("reverse", "Reverse distance or angle")
    add("keep_original", "Keep input body")


def arguments(p, args):
    op = p.kind

    def field(key, on=True):
        p.show_field(key, on)
        if on:
            args[key] = p.value(key)
        else:
            args.pop(key, None)

    if op in GROUPS:
        field("face_rule")
        field("end_plane", args["face_rule"] == "Mirror")
        if args["face_rule"] != "Selected" and p.face_opts.get("linked_faces"):
            args["linked_faces"] = p.face_opts["linked_faces"]
    if op in ("move_face", "copy_face"):
        field("motion")
        mode = args["motion"]
        field("distance", mode in ("Normal", "Along axis"))
        field("axis", mode in ("Along axis", "Rotate"))
        field("frame", mode == "XYZ")
        for key in "xyz":
            field(key, mode == "XYZ")
        field("angle", mode == "Rotate")
        field("through_center", mode == "Rotate")
    if op == "pull_face":
        field("limit")
        field("plane", args["limit"] == "Until Selected")
    if op == "replace_face":
        field("replacement")
        reference = args["replacement"] == "Face"
        field("base", reference)
        field("face2", reference)
        field("plane", not reference)
        if p.reference_button:
            p.reference_button.setVisible(reference)
    if op == "paste_face":
        field("position")
        field("angle")
    if "reverse" in p.fields:
        field("reverse", args.get("motion") != "XYZ")
    field("keep_original")
    return args


def take(p, uid):
    if p.provisional_face and ":Face" in uid and p.kind in GROUPS:
        if p.value("face") == ["Top"]:
            p.set_value("face", [])
        p.provisional_face = False
    return False


def _selection(p, args, model, q):
    body = model.shapes[args["target"]]
    v = Inputs({**EXTRAS, **args}, q)
    main, linked, _ = selected(p.kind, body, v, model.frames)
    if p.kind == "resize_blend" and linked:
        from direct.blend_chain import connected

        _, corners = connected(body, main[0])
        linked.extend(corners)
    return main, linked


def review(p):
    try:
        args = p.proposed if p.change else p.arguments()
        uid = args["target"]
        model = p.d.active
        main, linked = _selection(p, args, model, p.d.result.quantities)
        rest = [f for f in model.shapes[uid].Faces if not any(f.isSame(k) for k in main + linked)]
        p.window.display()
        entries = [item for key, item in p.window.scene_ids.items() if key not in (p.uid, uid)]
        for suffix, faces, color in (
            ("others", rest, (0.6, 0.69, 0.75)),
            ("selected", main, (1, 0.55, 0.14)),
            ("related", linked, (0.05, 0.8, 0.7)),
        ):
            if faces:
                entries.append(
                    dict(
                        id=f"{uid}:{suffix}",
                        shape=Part.makeCompound(faces),
                        color=color,
                        pickable=False,
                    )
                )
        p.window.view.scene.set_items(entries)
        p.window.view.update()
        p.window.prompt.setText(f"{len(main)} selected · {len(linked)} related faces")
    except (KeyError, ValueError, Part.OCCError, RuntimeError) as exc:
        p.window.prompt.setText(str(exc))


def restore(p):
    if p.change:
        p.preview(p.change)
    else:
        p.window.display()


def _center(face):
    if isinstance(face.Surface, Part.Plane):
        return center_of_mass(face), face.normalAt(0, 0)
    a, b, c, d = face.ParameterRange
    return face.valueAt((a + b) / 2, (c + d) / 2), face.normalAt((a + b) / 2, (c + d) / 2)


def dimensions(p, args, dims, v, model, uid, q):
    p.face_drag = None
    if p.kind == "delete_face":
        return
    marks = args["face"]
    seed = marks[0] if isinstance(marks, (tuple, list)) else marks
    first = resolve(model.shapes[args["target"]], seed)
    origin, direction = _center(first)
    flip = args.get("reverse", False)
    if p.kind == "resize_blend":
        from direct.seeds import cylinder_kind

        body = model.shapes[args["target"]]
        sides = [
            f
            for f in body.Faces
            if isinstance(f.Surface, Part.Plane)
            and any(
                isinstance(e.Curve, Part.Line) and e.isSame(edge)
                for edge in first.Edges
                for e in f.Edges
            )
        ]
        if len(sides) == 2:
            sign = 1 if cylinder_kind(first) == "Round" else -1
            old = first.Surface.Radius
            radius = q.read(args["radius"], "length")
            shift = (sides[0].normalAt(0, 0) + sides[1].normalAt(0, 0)) * ((old - radius) * sign)
            center = origin - direction * (old * sign) + shift
            dims["radius"] = (tuple(center), tuple(center + direction * (radius * sign)), 75, -52)
        return
    if p.kind == "resize_hole":
        center = center_of_mass(first)
        r = q.read(args["diameter"], "length") * 0.5
        dims["diameter"] = (tuple(center - direction * r), tuple(center + direction * r), 56, -55)
        return
    if p.kind == "paste_face":
        return
    mode = args.get("motion", "Along axis" if p.kind == "pull_face" else "Normal")
    if mode == "Rotate":
        frame = model.frames[args["axis"]]
        if args.get("through_center"):
            frame = along(tuple(center_of_mass(first)), frame.z)
        value = q.read(args["angle"], "angle")
        v.handle = Handle("rotate", frame, value, flip)
        dims["angle"] = (frame.o, tuple(origin), 94, -48)
        p.face_drag = "angle"
    elif mode == "XYZ":
        frame = model.frames.get(args["frame"], ABS)
        for k, d, (dx, dy) in zip(
            "xyz", (frame.x, frame.y, frame.z), ((82, 44), (-86, 48), (76, -57))
        ):
            end = origin + Vector(*d) * q.read(args[k], "length")
            dims[k] = (tuple(origin), tuple(end), dx, dy)
            origin = end
    else:
        value = q.read(args["distance"], "length")
        signed = -value if flip else value
        if p.kind == "replace_face":
            if args["replacement"] == "Face":
                support = resolve(model.shapes[args.get("base") or args["target"]], args["face2"])
                origin, direction = _center(support)
            else:
                plane = model.frames[args["plane"]]
                direction = Vector(*plane.z)
                origin += direction * direction.dot(Vector(*plane.o) - origin)
        elif mode == "Along axis":
            direction = Vector(*model.frames[args["axis"]].z)
            if args.get("limit") == "Until Selected":
                origin += (
                    _delta(first, Inputs({**EXTRAS, **args}, q), model.frames, mode)
                    - direction * signed
                )
        frame = along(tuple(origin), tuple(direction))
        v.handle = Handle("translate", frame, value, flip)
        dims["distance"] = (frame.o, tuple(origin + signed * direction), 87, -45)
        p.face_drag = "distance"


def adjust(p, n):
    key = p.face_drag
    if key:
        value = degrees(n) if key == "angle" else n / UNITS[p.d.units][0]
        p.set_value(key, f"{value:.10g}")


def status(p, c):
    model = c.model.parts[p.d.target]
    before = model.shapes[p.proposed["target"]]
    after = model.shapes[c.uid]
    unit = p.d.units
    change = (after.Volume - before.Volume) / UNITS[unit][0] ** 3
    message = f"Volume change {change:+.6g} {unit}³"
    if p.kind in GROUPS:
        main, linked = _selection(p, p.proposed, model, c.result.quantities)
        return f"{len(main)} selected · {len(linked)} related\n" + message
    return message
