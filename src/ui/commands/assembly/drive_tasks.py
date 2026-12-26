"""Driving dimensions on imported or native geometry, measured on the input solid."""

from math import degrees
import Part
from PySide6.QtCore import QSignalBlocker
from core.cad_values import center_of_mass
from core.frames import along
from core.units import UNITS
from direct.driving import ANGLES, OPERATIONS as OPERATIONS, ORIENTATIONS, SIZES
from direct.driving import axis_point, cylinder, signed_angle, span
from direct.seeds import face_options, face_seed, resolve
from direct.planes import datum
from modeling.sections import Inputs
from ui.parameters.dimension_inputs import set_number
from . import drive_pick
from ui.editor import button, label, row
from ui.viewport.manipulator import Handle
from ui.selection.selections import ObjectList


def split(p, preset):
    opts = p.args
    source = dict(target=opts["target"], face=opts["face"])
    if p.kind == "linear_dimension":
        source.update(base=opts["base"], face2=opts["face2"])
    elif p.kind == "angular_dimension":
        source.update(base=opts.get("base", ""), face2=opts.get("face2", "Left"))
    p.args = source
    p.drive_opts = opts
    if not p.uid and preset in SIZES:
        opts["size_type"] = preset
    if not p.uid and preset in ANGLES:
        opts["angle_type"] = preset
    drive_pick.initialize(p, preset)
    p.extra_target = source["target"]
    p.drive_key = None


def extras(p):
    shape = p.d.active.shapes.get(p.extra_target)
    return face_options(
        shape, "resize_hole" if p.kind == "radial_dimension" else "radial_dimension"
    )


def mount(p):
    data = p.drive_opts
    p.setFixedWidth(365)
    p.drive_reference = getattr(p, "drive_reference", None)
    if p.kind != "radial_dimension":
        p.form.labelForField(p.fields["face"]).setText("Moving face")
    p.drive_help = label("")
    if p.kind == "linear_dimension":
        p.field("orientation", data.get("orientation", "Automatic"), ORIENTATIONS, text="Measure")
        p.field("axis", data.get("axis", "ABS.X"), p.options("axis"), text="Direction")
        p.field("distance", data["distance"], text="Distance")
    elif p.kind == "radial_dimension":
        p.field("size_type", data.get("size_type", "Radius"), SIZES, text="Drive by")
        p.field("radius", data["radius"])
        p.field("diameter", data.get("diameter", 12))
    else:
        p.field("angle_type", data.get("angle_type", "Rotation"), ANGLES, text="Angle type")
        p.field("axis", data["axis"], p.options("axis"), text="Rotation axis")
        p.field("angle", data["angle"])
    p.measured = label("")
    p.form.addRow(p.measured)
    p.use_input = button("Use measured value", lambda: use_input(p))
    p.swap = button("Swap faces", lambda: swap(p))
    p.form.addRow(row(p.use_input, p.swap))
    p.form.addRow(p.drive_help)
    if p.kind != "angular_dimension":
        items = data.get("companions", [])
        options = extras(p)
        if any(item not in dict(options) for item in items):
            raise ValueError("Reselect missing companion details before editing this dimension")
        title = "Resize with face" if p.kind == "radial_dimension" else "Move with face"
        p.pick_extra = button("Pick additional details", lambda: pick_extra(p))
        p.form.addRow(p.pick_extra)
        p.field("companions", items, widget=ObjectList(options, items), text=title)
        p.show_extra = bool(items)
    p.field("keep_original", data.get("keep_original", False), text="Keep input body")


def pick_extra(p):
    p.show_extra = not p.show_extra or bool(p.value("companions"))
    if p.show_extra:
        p.arm_face()
        p.active = "companions"
        p.window.prompt.setText("Select other bores or bosses on this body")
    else:
        p.active = "face"
    p.show_field("companions", p.show_extra)


def take(p, uid):
    if p.active != "companions" or "companions" not in p.fields:
        return False
    body, _, detail = uid.partition(":")
    try:
        if body != p.value("target"):
            raise ValueError("Choose a companion on the moving body")
        key = face_seed(p.d.active.shapes[body], detail)
        if key == p.value("face") or not p.fields["companions"].add(key):
            raise ValueError("Pick a different compatible cylindrical wall")
    except ValueError as exc:
        p.window.prompt.setText(str(exc))
    return True


def measure(p, model, q, args):
    a = resolve(model.shapes[args["target"]], args["face"])
    values = Inputs(args, q)
    if p.kind == "radial_dimension":
        direction = cylinder(a)
        if direction is None:
            raise ValueError("Select a cylindrical face")
        amount = a.Surface.Radius
        return amount * (2 if args["size_type"] == "Diameter" else 1), a
    if p.kind == "angular_dimension" and args["angle_type"] == "Rotation":
        return 0, a
    b = resolve(model.shapes[args.get("base") or args["target"]], args["face2"])
    if p.kind == "linear_dimension":
        s = span(a, b, values, model.frames)
        return s.distance, s
    return signed_angle(a, b, datum(model.frames, values, "axis")), a


def formatted(p, value):
    unit = "deg" if p.kind == "angular_dimension" else p.d.units
    return f"{value / UNITS[unit][0]:.12g} {unit}"


def swap(p):
    a, b = p.value("face"), p.value("face2")
    if not a or not b or p.value("base") not in ("", p.value("target")):
        return
    with QSignalBlocker(p.fields["face"]), QSignalBlocker(p.fields["face2"]):
        if not (p.set_value("face", b) and p.set_value("face2", a)):
            p.set_value("face", a)
            p.set_value("face2", b)
    p.input_changed()


def use_input(p):
    p.set_value(p.drive_key, formatted(p, p.drive_original))
    drive_pick.focus(p)


def change_size_mode(p, mode):
    """Changing a representation keeps the current physical size and existing expressions."""
    from core.units import LITERAL

    old = p.drive_key
    if not old or old == mode:
        return
    raw = p.fields[old].text().strip()
    previous = getattr(p, "converted_size", None)
    if previous and previous[:2] == (old, raw):
        value = previous[2]
    elif match := LITERAL.fullmatch(raw):
        amount = float(match[1]) * (2 if mode == "diameter" else 0.5)
        value = f"{amount:.14g}" + (" " + match[2] if match[2] else "")
    elif raw and "=" not in raw:
        value = f"({raw})" + (" * 2" if mode == "diameter" else " / 2")
    else:
        # An uncommitted declaration belongs to the field where it was typed.
        # Do not redefine the new parameter as a different physical dimension.
        p.converted_size = None
        return
    building=p.building
    p.building=True
    try:
        p.set_value(mode,value)
    finally:
        p.building=building
    p.converted_size = (mode, value, raw)


def arguments(p, args):
    args["keep_original"] = p.value("keep_original")
    hasref = p.kind == "linear_dimension"
    if p.kind == "linear_dimension":
        args["orientation"] = p.value("orientation")
        along_axis = args["orientation"] == "Along axis"
        p.show_field("axis", along_axis)
        if along_axis:
            args["axis"] = p.value("axis")
        p.drive_key = "distance"
        help_text = "Drive two walls, a hole from a wall, or two parallel axes. Along axis changes one component of the center spacing."
    elif p.kind == "radial_dimension":
        args["size_type"] = p.value("size_type")
        change_size_mode(p, args["size_type"].lower())
        p.drive_key = args["size_type"].lower()
        for key in ("radius", "diameter"):
            p.show_field(key, key == p.drive_key)
        help_text = "Select a full cylindrical wall. Additional bores take the same size."
    else:
        p.drive_key = "angle"
        args.update(angle_type=p.value("angle_type"), axis=p.value("axis"))
        hasref = args["angle_type"] == "From reference"
        for key in ("base", "face2"):
            p.show_field(key, hasref)
            if not hasref:
                args.pop(key, None)
        help_text = (
            "Set the signed angle from the reference normal to the moving normal, about the chosen axis."
            if hasref
            else "Turn the moving wall around a fixed axis. Use From reference to specify a final angle."
        )
    if p.drive_reference is not None:
        p.drive_reference.setVisible(hasref)
    p.drive_help.setText(help_text)
    p.swap.setVisible(hasref)
    p.swap.setEnabled(
        hasref and bool(args.get("face") and args.get("face2")) and not args.get("base")
    )
    args[p.drive_key] = p.value(p.drive_key)
    if "companions" in p.fields:
        if p.extra_target != args["target"]:
            p.extra_target = args["target"]
            p.fields["companions"].replace_options(extras(p))
        companion = p.value("companions")
        eligible = bool(companion or str(args.get("face", "")).startswith(("Bore ", "Outer ")))
        p.pick_extra.setVisible(eligible)
        p.show_field("companions", eligible and (p.show_extra or bool(companion)))
        if companion:
            args["companions"] = companion
    try:
        p.drive_original, _ = measure(p, p.d.active, p.d.result.quantities, args)
        can_read = p.kind != "angular_dimension" or hasref
        p.measured.setText(
            "Original   " + formatted(p, p.drive_original)
            if can_read
            else "Original orientation   0°"
        )
        p.use_input.setEnabled(can_read)
    except (KeyError, ValueError, RuntimeError, Part.OCCError):
        p.measured.setText("Choose compatible measurement faces")
        p.use_input.setEnabled(False)
    return args


def dimensions(p, args, model, dims, v, q):
    original, data = measure(p, model, q, args)
    key = p.drive_key
    value = q.read(args[key], "angle" if key == "angle" else "length")
    if key == "distance":
        a = tuple(data.fixed)
        b = tuple(data.end(value))
        dims[key] = (a, b, 42, -78)
        v.handle = Handle("translate", along(a, tuple(data.direction)), value)
    elif key == "angle":
        frame = model.frames[args["axis"]]
        center = tuple(center_of_mass(data))
        dims[key] = (frame.o, center, 105, -76)
        v.handle = Handle("rotate", frame, value)
    else:
        z = cylinder(data)
        pole = axis_point(data, z)
        # Put the arrow in the most visible of two principal radial directions.
        f = along(tuple(pole), tuple(z))
        direction = max((f.x, f.y), key=lambda d: abs(sum(a * b for a, b in zip(d, v.camera.x))))
        diameter = key == "diameter"
        radius = value / 2 if diameter else value
        a = tuple(x - radius * r for x, r in zip(pole, direction)) if diameter else tuple(pole)
        b = tuple(x + radius * r for x, r in zip(pole, direction))
        dims[key] = (a, b, 55, -69)
        v.handle = Handle("translate", along(tuple(pole), direction), radius)
    p.drive_text = formatted(p, original) + "  →  " + formatted(p, value)
    if args.get("companions"):
        p.drive_text += f"   ·   {1 + len(args['companions'])} details"


def adjust(p, n):
    size = n * 2 if p.drive_key == "diameter" else n
    value = degrees(n) if p.drive_key == "angle" else size / UNITS[p.d.units][0]
    set_number(p, p.drive_key, value)
