"""Panel controls for edge selection, variable blend sections and chamfer definitions."""

from core.cad_values import bounds, center
from core.units import UNITS
from modeling.detail.edge_details import OPERATIONS as OPERATIONS, BLEND, CHAMFER, CHOICES
from modeling.detail.edge_selections import midpoint
import Part
from ui.editor import label, button


def split(p):
    options = CHAMFER if p.kind == "chamfer" else BLEND
    p.edge_options = {k: p.args.pop(k, value) for k, value in options.items()}
    p.edge_refs = p.args.pop("edge_refs", [])
    # Existing explicit edge lists omit the Single rule in native history.
    default_rule = "Tangent" if p.kind == "fillet" and not p.uid else "Single"
    p.initial_rule = p.args.pop("edge_rule", default_rule)


def mount(p):
    old = p.edge_options
    if p.kind != "face_blend":
        p.edge_rule.setCurrentIndex(p.edge_rule.findData(p.initial_rule))
        p.edge_rule.currentIndexChanged.connect(p.input_changed)
        p.pick_loop = button("Pick outer loop of a face", lambda: arm(p))
        p.form.addRow(p.pick_loop)
    for k in (
        ("chamfer_type", "distance2", "angle")
        if p.kind == "chamfer"
        else ("blend_type", "end_radius", "interpolation", "radius_points")
    ):
        box = p.field(
            k,
            old[k],
            CHOICES.get(k),
            text={"distance2": "Second distance", "radius_points": "Interior radii"}.get(k),
        )
        if k == "radius_points":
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


def arm(p):
    p.arm_face()
    p.active = "edge_loop"
    p.window.prompt.setText("Pick a face on the original body to use its perimeter")


def take(p, uid):
    if p.kind == "face_blend":
        return False
    body, _, detail = uid.partition(":")
    loop = p.active == "edge_loop" and detail.startswith("Face")
    if not loop and not detail.startswith("Edge"):
        return False
    shape = p.d.active.shapes.get(body)
    if shape is None:
        return False
    try:
        hit = shape.getElement(detail)
        edges = hit.OuterWire.Edges if loop else [hit]
        building = p.building
        p.building = True
        try:
            previous = p.value("target")
            if not p.set_value("target", body):
                raise ValueError("Choose an earlier target body")
            if loop:
                p.edge_rule.setCurrentIndex(p.edge_rule.findData("Single"))
            existing = list(p.value("edges")) if previous == body else []
            if previous != body:
                p.edge_refs = []
            for edge in edges:
                if edge.Degenerated or any(
                    edge.isSeam(f) for f in shape.ancestorsOfType(edge, Part.Face)
                ):
                    continue
                point = [f"{n / UNITS[p.d.units][0]:.15g}" for n in midpoint(edge)]
                if point not in existing:
                    existing.append(point)
            if not existing:
                raise ValueError("No usable outer edges on this face")
            p.set_value("edges", existing)
        finally:
            p.building = building
        p.input_changed()
    except (ValueError, RuntimeError, IndexError) as exc:
        p.window.prompt.setText(str(exc))
    return True


def arguments(p, args):
    face = p.kind == "face_blend"
    chamfer = p.kind == "chamfer"
    if not face:
        if not args["edges"] and (not p.uid or p.original.get("args",{}).get("edges")):
            raise ValueError("Pick an edge. To include the whole body, choose Body Edges and pick a seed.")
        if (
            args["edges"]
            and p.edge_refs
            and args["target"] == p.original.get("args", {}).get("target")
        ):
            args["edge_refs"] = p.edge_refs
        collector = getattr(p, "collector", None)
        custom = collector.custom_edge_rows(args) if collector else None
        if custom is not None:
            args["edges"] = custom
        elif p.edge_rule.currentData() != "Single":
            args["edge_rule"] = p.edge_rule.currentData()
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
        if not args["edges"]:
            notes.append("No picks yet. A whole-edge constant detail applies to all edges.")
        else:
            notes.append(
                "Picks follow unique neighbouring supports. Clear and reselect if an edge splits."
            )
    for k, on in active.items():
        p.show_field(k, on)
        if on:
            args[k] = p.value(k)
    p.edge_note.setText("\n".join(notes))
    return args


def dimensions(p, args, dims, v, model, uid):
    at = tuple(center(bounds(model.shapes[uid])))
    for k, x, y in (
        ("distance2", -98, -52),
        ("end_radius", -98, 54),
        ("start_stop", -96, -65),
        ("end_stop", 96, 64),
    ):
        if k in args:
            dims.setdefault(k, (at, at, x, y))
