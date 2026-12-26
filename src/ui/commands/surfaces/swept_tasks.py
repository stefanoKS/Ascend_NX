"""Extra section, orientation, scaling and rebuild controls for both sweep commands."""

from core.geometry_datums import edge_by_token, edge_token, face_token, face_by_token
from modeling.sweep.swept_options import DEFAULTS, CHOICES
from . import swept_rows
from ui.selection.selections import ObjectList


def split(p):
    swept_rows.split(p)
    p.swept_inputs = {key: p.args.pop(key, value) for key, value in DEFAULTS.items()}
    if p.swept_inputs["rail_scale"] == "Independent":
        # The three-rail mapping is inferred from the list cardinality.
        p.swept_inputs["rail_scale"] = "Automatic"


def _normal_item(p, owner, key):
    shape = p.d.active.shapes.get(owner)
    if owner not in p.eligible or shape is None:
        raise ValueError("Select an earlier face in the Work Part")
    face = face_by_token(shape, key)
    sub = next(i for i, f in enumerate(shape.Faces, 1) if f.isSame(face))
    box = p.fields["plane"]
    token = (owner, key)
    if token not in p.swept_normals:
        p.swept_normals[token] = f"{owner}:Face{sub}"
        box.addItem(f"{p.entries[owner]['name']} · Face{sub}", p.swept_normals[token])
    return p.swept_normals[token]


def _auxiliary_edge(p, key, owner, token):
    if owner not in p.eligible:
        raise ValueError("Select an earlier curve or edge")
    shape = p.d.active.shapes[owner]
    edge = edge_by_token(shape, token)
    sub = next(i for i, e in enumerate(shape.Edges, 1) if e.isSame(edge))
    value = f"{owner}:Edge{sub}"
    box = p.fields[key]
    if box.findData(value) < 0:
        box.addItem(f"{p.entries[owner]['name']} · Edge{sub}", value)
    p.swept_auxiliary[value] = (owner, token)
    return value


def advance(p):
    """Confirm a picked row, then advance from sections to guides on the next click."""
    if getattr(getattr(p, "collector", None), "first", None):
        p.window.prompt.setText("Pick the last edge of the chain or remove the first pick")
        return True
    key = p.active
    if key not in ("section", "guide", "sections", "guides") or not p.value(key):
        return False
    if key in ("sections", "guides"):
        stamp = (key, tuple(p.value(key)))
        if getattr(p, "swept_stamp", None) != stamp:
            p.swept_stamp = stamp
            if key != "guides" or len(p.value(key)) < 3:
                p.window.prompt.setText("Set recorded. Select another curve or middle-click to advance.")
                return True
    if key.startswith("section"):
        swept_rows._arm(p, "guides" if key == "sections" else "guide")
        return True
    return False


def dimension_guide(model, args, q):
    """Resolve the primary path for callouts from the original feature arguments."""
    from modeling.sections import Inputs
    from modeling.sweep.sweep_options import EXTRAS, path_input
    from modeling.sweep.swept_guide import guide_path
    from .sweep_tasks import _guide

    ref = args.get("guide") or args["guides"][0]
    v = Inputs({**EXTRAS, **DEFAULTS, **args}, q)
    if ("section" in args and not args.get("guide_edges")
            and any(args.get(k) for k in ("guide_keys", "guides", "chaining_tolerance"))):
        path = guide_path(args, model.shapes, v.number("chaining_tolerance"),
                          v.positive("distance_tolerance"))
        return path_input(path, v)
    if args.get("guide_keys") and args["guide_keys"][0]:
        from modeling.curve.path_token import JOINED_PREFIX
        from modeling.curve.station_path import station

        key = args["guide_keys"][0]
        path = station(model.shapes, ref, key, station_sources=args.get("station_sources", ()))
        if key.startswith(JOINED_PREFIX) and 1 in args.get("guide_reverse_rows", ()):
            # Match the row's traversal *before* applying the global reversal
            # and percentage interval. The displayed origin must follow both.
            path = path.reversed()
        return path_input(path, v)
    return _guide(model, dict(args, guide=ref), q)


def mount(p):
    def field(key, title, choices=None):
        return p.field(key, p.swept_inputs[key], CHOICES.get(key, choices), text=title)

    field("keep_inputs", "Keep sections and guides visible")
    if p.kind == "swept":
        field("location_method", "Section location")
        field("split_output", "Split output along guide")
        field("preserve_shape", "Preserve shape")
    else:
        field("first_offset", "First offset").setToolTip("Signed outer limit from the original section")
        field("second_offset", "Second offset").setToolTip("Signed base limit from the original section")
        field("chaining_tolerance", "Chaining tolerance")
    field("interpolation_method", "Interpolation")
    match = field("section_alignment", "Alignment")
    match.setItemText(match.findData("Points"), "By points")
    field("align_bands", "Arc length bands")
    selected = p.swept_inputs["point_refs"]
    points = ObjectList(p.window.frame_options("point", p.uid), selected)
    points.list.setFixedHeight(50)
    p.field("point_refs", selected, widget=points, text="Point list")
    field("align_points", "Match points (%)").setPlaceholderText(
        "One percentage per section, e.g.\n20, 30\n60, 75")
    p.field("rail_scale", p.swept_inputs["rail_scale"], CHOICES["rail_scale"][:-1],
            text="Guide scaling")
    field("reverse_third", "Reverse third guide")
    field("guide_spine", "Orient sections normal to a spine")
    field("source", "Spine curve", p.options("path"))
    field("orientation_method", "Orientation method")
    field("angle_law", "Angle law")
    field("start_ref", "Aim at point", p.options("start_ref"))
    direction = field("direction", "Reference vector", p.options("direction"))
    if p.swept_inputs["vector_xyz"]:
        xyz = ", ".join(f"{c:.4g}" for c in p.swept_inputs["vector_xyz"])
        direction.addItem("Fixed " + xyz, "@vector")
        p.set_value("direction", "@vector")
    normal = field("plane", "Face normal", [("", "Select plane or face"), *p.window.frame_options("plane", p.uid)])
    normal.setToolTip("Select a plane or focus this field and pick a supporting face in the view.")
    p.swept_normals = {}
    if p.swept_inputs["base"]:
        p.set_value("plane", _normal_item(p, p.swept_inputs["base"], p.swept_inputs["normal_face"]))
    field("second", "Orientation curve", p.options("path"))
    field("scaling_method", "Section scaling")
    field("blend_law", "Blend function")
    field("end_ref", "Distance to point", p.options("end_ref"))
    field("profile", "Scaling curve", p.options("path"))
    p.swept_auxiliary = {}
    for key in ("second", "profile", "source"):
        token = p.swept_inputs[key + "_key"]
        if token:
            p.set_value(key, _auxiliary_edge(p, key, p.swept_inputs[key], token))
    for key, title in (("section", "Section"), ("guide", "Guide")):
        field(key + "_rebuild", title + " rebuild")
        field(key + "_degree", title + " degree")
        field(key + "_segments", title + " spans")
    field("distance_tolerance", "Position (G0)" if p.kind == "swept" else "Distance tolerance")
    field("angle_tolerance", "Tangent (G1)")
    p.form.labelForField(p.fields["output"]).setText("Body type")
    swept_rows.mount(p)


def take(p, uid):
    try:
        if swept_rows.take(p, uid):
            return True
    except (ValueError, RuntimeError, KeyError, IndexError) as exc:
        p.window.prompt.setText(str(exc))
        return True
    key = p.active
    if key not in ("start_ref", "end_ref", "direction", "plane", "second", "profile", "source",
                   "point_refs"):
        return False
    if not p.swept_enabled.get(key):
        return False
    try:
        ref = uid
        if key == "point_refs":
            if not p.fields[key].add(uid):
                raise ValueError("Pick a distinct point on the corresponding section")
            return True
        if key == "plane" and ":Face" in uid:
            owner, _, sub = uid.partition(":")
            if owner not in p.eligible or owner not in p.d.active.shapes:
                raise ValueError("Pick a face in the Work Part")
            ref = _normal_item(p, owner, face_token(p.d.active.shapes[owner], sub))
        if key in ("profile", "second", "source") and ":Edge" in uid:
            owner, _, sub = uid.partition(":")
            if owner not in p.eligible:
                raise ValueError("Pick an earlier curve or edge")
            shape = p.d.active.shapes[owner]
            ref = (_auxiliary_edge(p, key, owner, edge_token(shape, sub))
                   if shape.Faces else owner)
        if not p.set_value(key, ref):
            raise ValueError("Select a matching reference in the Work Part")
    except (ValueError, RuntimeError) as exc:
        p.window.prompt.setText(str(exc))
    return True


def arguments(p, args):
    def option(key, on):
        if key in p.swept_rows:
            p.swept_enabled[key] = on
        p.show_field(key, on)
        val = p.value(key) if on else DEFAULTS[key]
        if val != DEFAULTS[key]:
            args[key] = val
        return val

    on = args["placement"] == "On guide"
    option("keep_inputs", True)
    guides = len(args["guides"]) if p.kind == "swept" else 1
    multiple = guides > 1
    swept = p.kind == "swept"
    profiles = len(args["sections"]) if swept else 1
    location = option("location_method", swept and (on or not multiple) and
                      (profiles == 1 or p.swept_inputs["location_method"] != "Automatic"))
    if swept:
        enabled = profiles == guides == 1
        split = option("split_output", enabled)
        if enabled and (not p.uid or "split_output" in p.original.get("args", {})):
            args["split_output"] = split
    else:
        for key in ("first_offset", "second_offset", "chaining_tolerance"):
            option(key, True)
    if location == "Anywhere along guides" and not args.get("stations"):
        p.fields["stations"].setPlaceholderText("Blank projects centers, or enter 10, 45, 80")
    elif "stations" in p.fields:
        p.fields["stations"].setPlaceholderText("Equal or 0, 35, 100")
    interpolation = option("interpolation_method", (on or not multiple) and (
        profiles > 1 or not swept or p.swept_inputs["interpolation_method"] != "Automatic"))
    match = option("section_alignment", on or not multiple and profiles > 1)
    preserve = option("preserve_shape", swept and match in ("Parameter", "Points"))
    if p.kind == "swept" and match in ("Arc length", "Segments"):
        p.section_order.emit(args, True, True)
    option("align_bands", match == "Arc length")
    refs = option("point_refs", match == "Points")
    option("align_points", match == "Points" and not refs)
    for key, value, enabled in (("section_alignment", "Points", profiles > 1),
                                ("orientation_method", "By angular law", profiles <= 1)):
        box = p.fields[key]
        box.model().item(box.findData(value)).setEnabled(
            not swept or enabled or p.swept_inputs[key] == value)
        if swept and not enabled and p.value(key) == value and p.swept_inputs[key] != value:
            raise ValueError("Use multiple sections for points and one section for angular law")
    if interpolation != "Automatic":
        p.show_field("transition", False)
        args.pop("transition", None)
    rail = option("rail_scale", on and guides == 2)
    if on and guides == 3:
        args["rail_scale"] = "Independent"
    if rail != "Automatic" or guides == 3:
        p.show_field("scale_by_guide", False)
        args.pop("scale_by_guide", None)
    option("reverse_third", on and guides == 3)
    spine = option("guide_spine", on)
    option("source", spine)
    orient = option("orientation_method", on and not multiple)
    angle_law = option("angle_law", orient == "By angular law")
    if angle_law == "Constant":
        p.show_field("twist", False)
        args.pop("twist", None)
    if orient != "Automatic" or spine:
        for key in ("orientation", "alignment", "axis", "path", "scale_by_guide", "reverse_spine"):
            if not multiple:
                if key in p.fields:
                    p.show_field(key, False)
                args.pop(key, None)
    option("start_ref", orient == "By a point")
    direction = option("direction", orient in ("By vector direction", "By forced direction"))
    if direction == "@vector":
        if orient != "By vector direction":
            raise ValueError("Select an axis for the forced direction")
        args.pop("direction", None)
        args["vector_xyz"] = p.swept_inputs["vector_xyz"]
    elif (swept and orient == "By vector direction" and direction and
          (not p.uid or not p.swept_inputs["direction"] or direction != p.swept_inputs["direction"])):
        args["vector_xyz"] = list(p.d.active.frames[direction].z)
        args.pop("direction", None)
    normal = option("plane", orient == "By face normals")
    for (owner, support), ref in p.swept_normals.items():
        if normal == ref:
            args.pop("plane", None)
            args.update(base=owner, normal_face=support)
            break
    option("second", orient == "By another curve")
    scale = option("scaling_method", on and (not multiple or
                   p.swept_inputs["scaling_method"] != "Automatic"))
    option("blend_law", scale == "By blending function")
    option("end_ref", scale == "By a point")
    option("profile", scale == "By another curve" or rail == "Another curve")
    for key in ("second", "source", "profile"):
        if args.get(key) in p.swept_auxiliary:
            args[key], args[key + "_key"] = p.swept_auxiliary[args[key]]
            args["keep_inputs"] = True
    if scale in ("Constant", "By blending function") or angle_law != "Linear":
        p.show_field("law_points", False)
        args.pop("law_points", None)
    if scale == "Constant":
        p.show_field("end_scale", False)
        args["end_scale"] = args["start_scale"]
    if on:
        label = {"By area law": "area ratios", "By perimeter law": "perimeter ratios",
                 "By blending function": "blend factors"}.get(scale, "scale factors")
        p.law_hint.setText("Use positive " + label + ". Local X and Y shift the profile after scaling."
                           + (" Interior rows give %, value and absolute angle." if "law_points" in args else ""))
    fit = not preserve or match != "Automatic" or interpolation != "Automatic"
    for family in ("section", "guide"):
        available = (family == "guide" or not swept or p.swept_inputs["section_rebuild"] != "None"
                     or match not in ("Parameter", "Points", "Arc length") or not preserve)
        mode = option(family + "_rebuild", available)
        option(family + "_degree", mode != "None")
        option(family + "_segments", mode in ("Manual", "Advanced", "Auto fit"))
        for suffix in ("degree", "segments"):
            title = ("Maximum " if mode == "Auto fit" else family.capitalize() + " ") + suffix
            p.form.labelForField(p.fields[family + "_" + suffix]).setText(title)
        fit |= mode in ("Manual", "Advanced", "Degree and tolerance", "Auto fit")
    option("distance_tolerance", fit or not swept)
    option("angle_tolerance", fit)
    swept_rows.arguments(p, args)
    swept_rows.sync(p)
    return args
