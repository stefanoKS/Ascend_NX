"""Common right-click choices for panel and in-view driving dimensions."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLineEdit

from core.dimension_inputs import dimension_kind
from core.units import value_text


def attach(field, kind, q, links=None):
    if not isinstance(field, QLineEdit) or not kind:
        return
    example = {"length": "Width = 25 mm", "angle": "Tilt = 30 deg", "scalar": "Copies = 4"}[kind]
    field.setProperty("dimensionKind", kind)
    field.setToolTip(
        "Enter a value or formula. Type " + example + " to create a named expression. "
        "Right-click to insert a name."
    )
    if not field.property("hasDimensionMenu"):
        field.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        field.customContextMenuRequested.connect(
            lambda pos: show(field, pos, field.property("dimensionKind"), q, links)
        )
        field.setProperty("hasDimensionMenu", True)


def setup(panel):
    for key, field in panel.fields.items():
        if isinstance(field, QLineEdit) and not isinstance(panel.initial.get(key), list):
            attach(
                field,
                dimension_kind(panel.kind, key),
                lambda: quantities(panel),
                getattr(panel, "linked_values", None),
            )


def quantities(panel):
    return (panel.change.result if panel.change else panel.d.result).quantities


def show(box, pos, kind, source, links=None):
    menu = box.createStandardContextMenu()
    menu.addSeparator()
    direct = box.text().strip()
    if links and links.can_edit(direct, kind):
        shared = menu.addAction("Edit " + direct + " for all uses…")
        shared.triggered.connect(lambda: links.open(direct))
    options = menu.addMenu("Insert expression")
    q = source()
    for name, result in sorted(q.values.items()):
        if result[1] not in (None, kind):
            continue
        action = options.addAction(name + "   ·   " + value_text(result, q.units))
        action.triggered.connect(lambda checked=False, name=name: box.insert(name))
    options.setEnabled(not options.isEmpty())
    if "=" not in box.text():
        prefix = menu.addAction("Name this dimension…")

        def name_it():
            box.setText("Size = " + box.text())
            box.setFocus()
            box.setSelection(0, 4)

        prefix.triggered.connect(name_it)
    menu.exec(box.mapToGlobal(pos))
    menu.deleteLater()


def set_number(panel, key, value):
    """Drag a literal while preserving a new name and rejecting accidental unlinking."""
    from .callout_controls import NUMBER
    from core.units import UNITS

    field = panel.fields[key]
    text = field.text().strip()
    name, sep, formula = text.rpartition("=")
    match = NUMBER.fullmatch(formula)
    if not match:
        panel.window.prompt.setText("Edit the formula or click its value to preserve the link.")
        return
    kind = field.property("dimensionKind")
    suffix = match[2]
    if suffix:
        base = panel.d.units if kind == "length" else "deg"
        to = "deg" if suffix == "°" else suffix
        value = value * UNITS[base][0] / UNITS[to][0]
    prefix = name.strip() + " = " if sep and name.strip() else ""
    panel.set_value(key, prefix + f"{value:.12g}" + (" " + suffix if suffix else ""))
