"""Mixed edge and curve collector retaining row identity through reordering."""

from PySide6.QtWidgets import QCheckBox
from PySide6.QtCore import Qt

from core.cad_values import point
from modeling.curve.composite_path import JOIN
from modeling.curve.path_token import indices
from .curve_inputs import _pick_key
from ui.editor import label
from ui.selection.intent_bar import SelectRow

dimensions = (("tolerance", 0, -80, -50),)


def _option(p, owner, key):
    if not key:
        return owner
    existing = next((k for k, pair in p.edge_options.items() if pair == (owner, key)), None)
    if existing:
        return existing
    # The order of first use in this dialog is independent of the source edge.
    index, = indices(p.d.active.shapes[owner], key)
    title = p.window.title_for(f"{owner}:Edge{index}")
    n = len(p.edge_options) + 1
    token = f"selection{n}"
    p.edge_options[token] = owner, key
    box = p.fields["sections"]
    box.options[token] = title
    box.menu.addItem(title, token)
    return token


def split(p):
    p.edge_options = {}
    p.path_sources = p.args["sections"]
    if not p.uid and ":Edge" in p.window.view.selected:
        owner = p.window.view.selected.partition(":")[0]
        p.path_sources = [uid for uid in p.path_sources if uid != owner]
    if p.path_extra.get("section_keys"):
        p.args["sections"] = []


def _select(p):
    item = p.fields["sections"].list.currentItem()
    selected = item.data(Qt.ItemDataRole.UserRole) if item else ""
    p.reverse_row.blockSignals(True)
    p.reverse_row.setEnabled(bool(selected))
    p.reverse_row.setChecked(selected in p.reversed_keys)
    p.reverse_row.blockSignals(False)


def _reverse(p, on):
    item = p.fields["sections"].list.currentItem()
    if item:
        selected = item.data(Qt.ItemDataRole.UserRole)
        if on:
            p.reversed_keys.add(selected)
        else:
            p.reversed_keys.discard(selected)
        p.input_changed()


def mount(p):
    d = p.path_extra
    box = p.fields["sections"]
    keys = d.get("section_keys", [""] * len(p.path_sources))
    ordered = [_option(p, uid, token) for uid, token in zip(p.path_sources, keys)]
    box.set_value(ordered)
    p.reversed_keys = {ordered[i - 1] for i in d.get("reversed_rows", [])}
    p.reverse_row = QCheckBox("Reverse row")
    p.reverse_row.toggled.connect(lambda on: _reverse(p, on))
    box.list.currentRowChanged.connect(lambda *_: _select(p))
    box.changed.connect(lambda: _select(p))
    _select(p)
    p.path_step = SelectRow(p, "sections", "Pick sections", lambda: p.collector.activate())
    p.pick_edge = p.path_step.select
    p.form.insertRow(p.form.getWidgetPosition(box)[0], p.path_step)
    p.path_step.details.setChecked(True)
    p.form.addRow(p.reverse_row)
    p.field("auto_orient", d.get("auto_orient", False), text="Orient in order")
    p.field("reverse", d.get("reverse", False), text="Reverse result")
    p.field("close_path", d.get("close_path", False), text="Require closure")
    p.field("bridge_gaps", d.get("bridge_gaps", False), text="Bridge gaps")
    p.field("tolerance", d.get("tolerance", "0.01 mm"), text="Max gap")
    p.field("join_option", d.get("join_option", JOIN[0]), JOIN, text="Join")
    p.field("keep_inputs", d.get("keep_inputs", False), text="Keep originals")
    p.form.addRow(
        label(
            "Reorder segments with the arrows. Bridge gaps inserts straight segments up to the gap limit. Join preserves corners."
        )
    )
    if not p.uid and ":Edge" in p.window.view.selected:
        take(p, p.window.view.selected)


def take(p, uid):
    if ":Edge" not in uid:
        return False
    try:
        owner, witness = _pick_key(p, uid)
        shape = p.d.active.shapes[owner]
        token = _option(p, owner, witness if shape.Faces or len(shape.Edges) > 1 else "")
        if not p.fields["sections"].add(token):
            p.window.prompt.setText("This edge is already in the path")
    except (KeyError, ValueError, RuntimeError, AttributeError) as exc:
        p.window.prompt.setText(str(exc))
    return True


def arguments(p, args):
    for k in ("auto_orient", "reverse", "close_path", "bridge_gaps", "join_option"):
        args[k] = p.value(k)
    selected = args["sections"]
    pairs = [p.edge_options.get(row, (row, "")) for row in selected]
    args["sections"] = [owner for owner, key in pairs]
    keys = [key for owner, key in pairs]
    if any(keys):
        args["section_keys"] = keys
    args["keep_inputs"] = bool(any(keys)) or p.value("keep_inputs")
    p.show_field("keep_inputs", not any(keys))
    p.show_field("tolerance", args["bridge_gaps"])
    if args["bridge_gaps"]:
        args["tolerance"] = p.value("tolerance")
    p.form.setRowVisible(p.reverse_row, not args["auto_orient"])
    if not args["auto_orient"]:
        flips = [i for i, k in enumerate(selected, 1) if k in p.reversed_keys]
        if flips:
            args["reversed_rows"] = flips
    return args


def markers(shape):
    if len(shape.Edges) > 128:
        return []
    if shape.ShapeType == "Edge":
        return [tuple(point(shape.firstVertex(True))), tuple(point(shape.lastVertex(True)))]
    return [tuple(point(v)) for v in shape.OrderedVertexes]


def summary(p, c, shape):
    return f"Inputs {len(p.proposed['sections'])} · Edges {len(shape.Edges)} · " + (
        "Closed" if shape.isClosed() else "Open"
    )
