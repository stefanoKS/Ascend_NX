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
