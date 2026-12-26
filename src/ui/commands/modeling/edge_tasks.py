"""Panel controls for edge selection, variable blend sections and chamfer definitions."""

from PySide6.QtWidgets import QPlainTextEdit

from core.cad_values import bounds, center
from core.selection_rules import resolve
from core.units import UNITS
from modeling.detail.edge_details import OPERATIONS as OPERATIONS, BLEND, CHAMFER, CHOICES
from modeling.detail.edge_selections import midpoint, seed_rules
from ui.editor import label, button, row
from ui.selection.selection_art import decorate_rule_button
from .edge_art import EdgeMethod


def split(p):
    options = CHAMFER if p.kind == "chamfer" else BLEND
    p.edge_options = {k: p.args.pop(k, value) for k, value in options.items()}
    p.edge_refs = p.args.pop("edge_refs", [])
    p.edge_intents = seed_rules(p.args)
    p.args.pop("edge_intents", None)
    # Existing explicit edge lists omit the Single rule in native history.
    default_rule = "Tangent" if p.kind == "fillet" and not p.uid else "Single"
    p.initial_rule = p.args.pop("edge_rule", p.edge_intents[-1] if p.edge_intents else default_rule)


def _method_row(p, box):
    # The target collector includes its own options and pick buttons. Give
    # each illustrated menu the space beside its actual caption instead of
    # inheriting the target's wide label column.
    position, _ = p.form.getWidgetPosition(box)
    title = p.form.takeRow(box).labelItem.widget()
    line = row(title, box)
    line.layout().setStretch(1, 1)
    p.form.insertRow(position, line)
    return line


def mount(p):
    old = p.edge_options
    if p.kind != "face_blend":
        if isinstance(p.fields["edges"], QPlainTextEdit):
            p.fields["edges"].setTabChangesFocus(True)
        p.edge_rule.setCurrentIndex(p.edge_rule.findData(p.initial_rule))
        _method_row(p, p.edge_rule)
        p.pick_loop = button("Pick outer loop of a face", lambda: p.collector.choose_rule("Perimeter"))
        decorate_rule_button(p.pick_loop, "Perimeter", p.window.tabs.dark, family="edge")
        p.form.addRow(p.pick_loop)
    for k in (
        ("chamfer_type", "distance2", "angle")
        if p.kind == "chamfer"
        else ("blend_type", "end_radius", "interpolation", "radius_points")
    ):
        box = p.field(
            k,
            old[k],
            widget=EdgeMethod(CHOICES[k], old[k], p.window.tabs.dark)
            if k in CHOICES and p.kind != "face_blend" else None,
            options=CHOICES.get(k),
            text={"distance2": "Second distance", "radius_points": "Interior radii"}.get(k),
        )
        if isinstance(box, EdgeMethod):
            p.rows[k] = _method_row(p, box)
        if k == "radius_points":
            if isinstance(box, QPlainTextEdit):
                box.setTabChangesFocus(True)
            box.setPlaceholderText("Percent, radius\n35, 2 mm\n70, 4 mm")
            box.setToolTip(
                "Locations are percentages of the active edge length, measured after stop distances."
            )
    p.field(
        "reverse",
        old["reverse"],
        text="Swap the two sides" if p.kind == "chamfer" else "Reverse start and end",
    )
    p.field(
        "stop_short",
        any(old[k] not in (0, "0") for k in ("start_stop", "end_stop")),
        text="Stop short of the ends",
    )
    p.field("start_stop", old["start_stop"], text="Start setback")
    p.field("end_stop", old["end_stop"], text="End setback")
    p.edge_note = label("")
    p.form.addRow(p.edge_note)


def take(p, uid):
    """Initial preselection precedes mounting the command's edge collector."""
    if p.kind == "face_blend" or getattr(p, "collector", None):
        return False
    # A group is validated together by Window.install once the real collector
    # is ready. Never accept just the last edge of an incompatible group.
    if p.uid or len(p.window.gestures.picks.current()) > 1:
        return True
    body, _, detail = uid.partition(":")
    if not detail.startswith("Edge"):
        return False
    shape = p.d.active.shapes.get(body)
    if shape is None:
        return False
    try:
        resolve(shape, "Single", (detail,))
        if not p.set_value("target", body):
            raise ValueError("Choose an earlier target body")
        point = midpoint(shape.getElement(detail))
        p.set_value("edges", [[f"{n / UNITS[p.d.units][0]:.15g}" for n in point]])
    except (ValueError, RuntimeError, IndexError) as exc:
        p.window.prompt.setText(str(exc))
    return True


def arguments(p, args):
    face = p.kind == "face_blend"
    chamfer = p.kind == "chamfer"
    if not face:
        if (
            args["edges"]
            and p.edge_refs
            and args["target"] == p.original.get("args", {}).get("target")
        ):
            args["edge_refs"] = p.edge_refs
        p.collector.write_arguments(args)
    partial = p.value("stop_short")
    notes = []
    if chamfer:
        method = p.value("chamfer_type")
        custom = method != "Symmetric"
        active = dict(
            chamfer_type=True,
            angle=method == "Distance and angle",
            distance2=method == "Two distances",
            reverse=custom,
        )
        if custom:
            notes.append(
                "On a rounded rim the first distance lies in the flat face. On straight edges it follows the inset nearest X, then Y, then Z. Swap to use the other side."
            )
            if method == "Distance and angle":
                notes.append("Angle is measured from the first side.")
    else:
        variable = p.value("blend_type") == "Variable"
        custom = variable
        active = dict(
            blend_type=True,
            interpolation=variable,
            radius_points=variable,
            end_radius=variable,
            reverse=variable or partial,
        )
        if variable:
            notes.append(
                "Use straight right-angle corners. Each interior row gives percent along the active length and radius. Smooth eases into each radius."
            )
    active.update(start_stop=partial, end_stop=partial)
    if partial or (custom and not chamfer):
        notes.append(
            "Start is the endpoint with lower X, then Y, then Z. Stops leave flat ends on straight convex edges."
        )
    if not face:
        if not args["edges"] and p.uid and not p.collector.requested:
            notes.append("No picks yet. A whole-edge constant detail applies to all edges.")
        elif args["edges"]:
            notes.append(
                "Picks follow unique neighbouring supports. Clear and reselect if an edge splits."
            )
    for k, on in active.items():
        p.show_field(k, on)
        if on:
            args[k] = p.value(k)
    p.edge_note.setText("\n".join(notes))
    if not face and not args["edges"] and (not p.uid or p.collector.requested):
        raise ValueError("Pick an edge. To include the whole body, choose Body Edges and pick a seed.")
    return args


def dimensions(p, args, dims, v, model, uid):
    box = bounds(model.shapes[uid])
    at = tuple(center(box))
    for k, x, y in (
        ("distance2", -98, -52),
        ("end_radius", -98, 54),
        ("start_stop", -96, -65),
        ("end_stop", 96, 64),
    ):
        if k in args:
            dims.setdefault(k, (at, at, x, y))
    if p.kind != "face_blend" and not p.collector.show_result:
        # A body-centered driving label can cover the very rim being picked.
        # Show Result restores its normal location and direct numeric editor.
        dims.pop("distance" if p.kind == "chamfer" else "radius", None)
        if dims:
            corners = ((x, y, z) for x in (box.XMin, box.XMax)
                       for y in (box.YMin, box.YMax) for z in (box.ZMin, box.ZMax))
            side = max(corners, key=lambda point: v.project(point).x())
            for i, key in enumerate(dims):
                dims[key] = (side, side, 110, 36 * i - 48)
