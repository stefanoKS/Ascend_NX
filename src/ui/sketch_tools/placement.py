"""Adjust the selected support without creating a separate datum feature."""

from PySide6.QtCore import QSignalBlocker
from core.feature_inputs import SKETCH_OFFSETS, SKETCH_ROTATIONS
from ui.parameters.dimension_inputs import attach
from ui.editor import button, label
from sketching.declarations import dimension

SIZES = (*SKETCH_OFFSETS, *SKETCH_ROTATIONS)
EXTRAS = ("vertical_reference", "reverse_reference", *SIZES)
FIELDS = ("plane", "origin", "horizontal", "flip_normal", *EXTRAS)


def install(t, args):
    t.pose_button = button("Orient and offset plane", lambda: show(t))
    t.pose_button.setCheckable(True)
    t.pose_button.setChecked(any(args.get(k) for k in EXTRAS))
    t.form.addRow(t.pose_button)
    t.field(
        "vertical_reference", args.get("vertical_reference", False), text="Use axis as vertical"
    )
    t.field(
        "reverse_reference", args.get("reverse_reference", False), text="Reverse axis direction"
    )
    t.pose_note = label(
        "Shift along the sketch axes, then rotate about the original X, Y and Z directions in order."
    )
    t.form.addRow(t.pose_note)
    for k in SIZES:
        caption = ("Shift " if k in SKETCH_OFFSETS else "Rotate ° ") + k[-1].upper()
        edit = t.field(k, args.get(k, 0), text=caption)
        attach(edit, dimension(k), t.quantities)
    show(t)
    axis(t)


def show(t):
    visible = t.pose_button.isChecked()
    t.form.setRowVisible(t.pose_note, visible)
    for k in EXTRAS:
        t.show_field(k, visible)


def axis(t):
    vertical = t.value("vertical_reference")
    field = t.fields["horizontal"]
    with QSignalBlocker(field):
        field.setItemText(0, "Plane Y" if vertical else "Plane X")
    t.form.labelForField(field).setText("Vertical" if vertical else "Horizontal")


def values(t):
    args = {k: t.value(k) for k in FIELDS}
    for k in EXTRAS:
        if args[k] in (0, "0", False):
            del args[k]
    return args


def committed(t, args):
    for k in SIZES:
        with QSignalBlocker(t.fields[k]):
            t.set_value(k, args.get(k, 0))


def orient_to_support(t):
    """Face the chosen support. A distant component should not set the drawing scale."""
    from itertools import product
    from core.frames import Frame, ZERO
    from core.topology import all_planes

    view = t.window.view
    frame = t.frame()
    ref = t.value("plane")
    owner, _, tag = ref.partition(".")
    positions = view.patch(ref, frame)
    if owner in t.d.active.shapes:
        for key, _, face in all_planes(t.d.active.shapes[owner]):
            if key == tag:
                box = face.optimalBoundingBox(False)
                positions = list(product((box.XMin, box.XMax), (box.YMin, box.YMax),
                                         (box.ZMin, box.ZMax)))
                break
    # Retain an existing, usable normal view, including its calibrated zoom.
    if view.camera.x == frame.x and view.camera.y == frame.y:
        pixels = [view.project(p) for p in positions]
        if any(view.rect().contains(p.toPoint()) for p in pixels) and any(
            (p - pixels[0]).manhattanLength() >= 48 for p in pixels
        ):
            return
    view.camera = Frame(ZERO, frame.x, frame.y, frame.z)
    view.fit(positions=positions)


def reveal_if_outside(window, uid):
    """A remote support chosen by name can be entirely outside the previous 3D view."""
    view = window.view
    if view.clip:
        return
    item = next((entry for entry in view.scene.items if entry.uid == uid), None)
    if item is None:
        return  # Keep layer and isolation settings intact.
    pixels = [view.project(p) for p in item.mesh.bounds.tolist()]
    xs, ys = [p.x() for p in pixels], [p.y() for p in pixels]
    if max(xs) < 0 or max(ys) < 0 or min(xs) >= view.width() or min(ys) >= view.height():
        window.navigation.remember()
        view.fit()
