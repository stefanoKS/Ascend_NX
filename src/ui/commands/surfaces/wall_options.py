"""Conditional wall controls and conversion to the existing native wall arguments."""

from PySide6.QtCore import QSignalBlocker

from core.dimension_inputs import assign
from core.geometry_datums import edge_by_token, face_by_token
from detailing.wall_shell_lips import lips
from ui.parameters.dimension_inputs import attach, quantities
from ui.editor import button, row
from ui.selection.selections import ObjectList
from .wall_stations import Stations

TYPES = (("Plane", "Face · Stationary"), ("Parting Face", "Face · Parting"),
         ("Stationary and Parting", "Face · Stationary and parting"),
         ("Edge", "Edge"), ("Tangent to Face", "Tangent to face"),
         ("Parting Edge", "Parting edge"))


def edge_options(body, keys):
    if not body:
        return []
    options = []
    for token in keys:
        edge = edge_by_token(body, token)
        n = next(i for i, e in enumerate(body.Edges, 1) if e.isSame(edge))
        options.append((token, f"Edge {n}"))
    return options


def mount_placement(p, args, body, planes):
    extra = args.get("more_edges", [])
    p.field("more_edges", extra, widget=ObjectList(edge_options(body, extra), extra),
            text="Other edges")
    p.fields["more_edges"].list.setFixedHeight(45)
    p.pick_more_edges = button("Add stationary edge", lambda: p.arm("more_edges"))
    p.form.addRow(p.pick_more_edges)
    p.field("end_plane", args.get("end_plane", ""), [("", "Select plane"), *planes],
            text="Parting plane")
    p.pick_parting = button("Pick parting face", lambda: p.arm("end_plane"))
    p.form.addRow(p.pick_parting)
    p.field("parting_offset", args.get("parting_offset", 0), text="Parting offset")
    p.field("origin", args.get("origin", ""), [("", "Use stationary plane"),
            *p.window.frame_options("point", p.uid)], text="Plane through point")
    p.pick_origin = button("Pick point on stationary plane", lambda: p.arm("origin"))
    p.form.addRow(p.pick_origin)
    p.field("reverse_side", args.get("reverse_side", False), text="Reverse side")
    p.field("stations", args.get("stations", []), text="Variable angles",
            widget=Stations(p, args.get("stations", []), lambda: quantities(p)))


def settings(p, args):
    p.field("tolerance", args.get("tolerance", "0.0000001 mm" if p.uid else "0.001 mm"),
            text="Distance tolerance")
    if p.draft:
        p.field("angle_tolerance", args.get("angle_tolerance", "0.00000005729578 deg" if p.uid
                                           else "0.01 deg"), text="Angle tolerance")
        p.field("draft_method", args.get("draft_method", "Isocline"),
                ["Isocline", "True Draft"], text="Draft method")
        attach(p.fields["angle_tolerance"], "angle", lambda: quantities(p))
        attach(p.fields["parting_offset"], "length", lambda: quantities(p))
    else:
        p.field("tangent_edges", args.get("tangent_edges", "Extend shelf face"),
                ["Extend shelf face", "Extend tangent face"], text="Tangent edges")
        p.field("patches", args.get("patches", False), text="Patch collapsed inner rounds")
    p.option_groups = [("target", "Source", True)]
    if p.draft:
        p.option_groups.extend([("reference", "Draft references", True), ("angle", "Angles", True)])
    else:
        p.option_groups.append(("thickness", "Thickness", True))
    advanced = p.uid or (not p.draft and any("Cylinder" in key or "Round" in key
                                             for key in p.local.options))
    p.option_groups.extend([("overrides", "Local angle sets" if p.draft else "Alternate thickness", True),
                            ("tolerance", "Settings", bool(advanced))])


def visible(p):
    if not p.draft:
        from direct.seeds import cylinder_kind
        import Part

        shape = p.d.active.shapes.get(p.owner)
        has_rounds = bool(shape and any(isinstance(f.Surface, Part.Cylinder)
                                        and cylinder_kind(f) == "Round" for f in shape.Faces))
        tangent = bool(has_rounds and not p.value("closed") and any(
            lips(shape, face_by_token(shape, key)) for key in p.value("face")))
        show = {"patches": has_rounds and not p.value("outward"),
                "tangent_edges": tangent}
        p.form.setRowVisible(p.pick_body, p.value("closed"))
        if tangent:
            p.note.setText("Keep the shelf or trim an outward tangent offset at the opening. "
                           "Double-click the grip to reverse direction.")
    else:
        ref = p.value("reference")
        edge = ref == "Edge"
        ledge = ref == "Parting Edge"
        tangent = ref == "Tangent to Face"
        split = ref == "Stationary and Parting"
        many = edge and not p.value("parting") and not p.value("stations")
        stations = edge and not p.value("parting") and not p.value("more_edges")
        through_point = ledge and bool(p.value("origin"))
        p.local.show_planes(ref == "Plane" and not p.value("parting"))
        show = dict(plane=not edge and not through_point, origin=ledge, edge_seed=edge or ledge, end_plane=split,
                    parting_offset=split, more_edges=many and bool(p.value("more_edges")),
                    stations=stations,
                    reverse_side=split or ledge, parting=not tangent, all_walls=not tangent,
                    overrides=not tangent,
                    draft_method=not (ledge or split or (stations and p.value("stations"))))
        p.form.setRowVisible(p.pick_more_edges, many)
        p.form.setRowVisible(p.pick_parting, split)
        p.pick_override.setEnabled(not tangent)
        p.pick_station.setText("Pick edge" if edge or ledge else
                               "Pick parting face" if ref == "Parting Face" else "Pick stationary face")
        p.form.labelForField(p.fields["plane"]).setText(
            "Parting face" if ref == "Parting Face" else "Stationary plane")
        p.form.labelForField(p.fields["edge_seed"]).setText(
            "Parting edge" if ledge else "Stationary edge")
        p.form.setRowVisible(p.pick_fixed, ledge and not through_point)
        p.form.setRowVisible(p.pick_origin, ledge)
        if tangent:
            p.note.setText("Select a straight side next to one round. Its radius is preserved.")
        elif edge:
            p.note.setText("Add a location by percent, arc length or datum point. "
                           "Positions start at the lowest X, then Y, then Z end.")
        elif ledge or split:
            p.note.setText("The parting reference splits the solid. Reverse side swaps the active half.")
    for name, enabled in show.items():
        p.show_field(name, enabled)
    return {name for name, enabled in show.items() if not enabled}


def normalize(p, args, params):
    if p.draft:
        for key, kind in (("parting_offset", "length"), ("angle_tolerance", "angle")):
            if key in args:
                args[key] = assign(params, args[key], kind)
        rows = args.get("stations", [])
        if rows:
            refs = []
            for i, r in enumerate(rows, 1):
                try:
                    r["angle"] = assign(params, r["angle"], "angle")
                    if r["mode"] == "Point":
                        if not r["location"]:
                            raise ValueError("Choose a datum point")
                        refs.append(r["location"])
                    else:
                        kind = "length" if r["mode"] == "Arc length" else "scalar"
                        r["location"] = assign(params, r["location"], kind)
                except ValueError as exc:
                    raise ValueError(f"Draft location {i} · {exc}") from exc
            if refs:
                args["point_refs"] = refs
        else:
            args.pop("stations", None)
        refs = [r["stationary_plane"] for r in args["overrides"] if "stationary_plane" in r]
        if refs:
            args["point_refs"] = list(dict.fromkeys(refs))
        if not args.get("more_edges"):
            args.pop("more_edges", None)
    assigned = {}
    for i, record in enumerate(args["overrides"], 1):
        for key in p.local.columns:
            if key not in record:
                continue
            group = record.get("set_owner", record["face"]), key
            if group not in assigned:
                try:
                    assigned[group] = assign(params, record[key], "angle" if p.draft else "length")
                except ValueError as exc:
                    raise ValueError(f"Local wall {i} · {exc}") from exc
            record[key] = assigned[group]


def reset_target(p):
    if p.draft:
        with QSignalBlocker(p.fields["more_edges"]):
            p.fields["more_edges"].replace_options([])
        with QSignalBlocker(p.fields["stations"]):
            p.fields["stations"].set_value([])
