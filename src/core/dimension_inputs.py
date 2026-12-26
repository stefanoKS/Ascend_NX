"""Typed dimension declarations shared by the history builder and its controls."""

LENGTH = frozenset(
    "x y z x2 y2 z2 diameter mid_diameter end_diameter top_diameter bore head_diameter "
    "first_offset second_offset region_x region_y "
    "entry_diameter middle_diameter step_depth step_diameter head_offset start_chamfer end_chamfer neck_chamfer runout "
    "head_width floor_radius root_radius head_depth bore_depth thread_depth end_offset depth diameter2 radius radius2 end_radius start_stop end_stop corner_radius length height width "
    "thickness distance distance2 mid_distance end_distance tolerance fit_tolerance intersection_tolerance major minor focal "
    "limit_offset start_offset section_offset clearance pitch pitch2 span rise radial_pitch "
    "max_extension wall offset relief_width relief_depth spacing".split()
)
ANGLE = frozenset(
    "angle angle2 back_angle start_angle end_angle opposite_angle draft_angle sweep_angle "
    "rotation taper rotation_angle twist chamfer_angle tip_angle half_angle".split()
)
NUMBER = frozenset(
    "starts pitch_multiplier ratio path_start path_end start_scale end_scale count count2 sides per_side turns factor parameter weight influence end_influence "
    "degree columns count_u count_v u_min u_max v_min v_max begin_pct finish_pct u_poles v_poles u_degree v_degree pole_count strength stiffness".split()
)


def dimension_kind(operation, field):
    """Leave picking controls, text and unfamiliar fields alone."""
    if operation == "law_extension":
        if field in ("opposite","opposite_end","length_node","opposite_node"):
            return "length"
        if field in ("correction","angle_tolerance","angle_node"):
            return "angle"
        if field in ("max_segments","segments","min_degree","max_degree"):
            return "scalar"
    if operation == "extract_geometry" and field == "angle_tolerance":
        return "angle"
    if operation == "move_body" and field in ("rx", "ry", "rz"):
        return "angle"
    if operation.startswith("geometry_"):
        if field in ("fraction", "u", "v", "parameter", "percent"):
            return "scalar"
        if field in ("station", "point_offset"):
            return "length"
    if operation == "revolve" and field in ("start_offset", "limit_offset"):
        return "angle"
    if operation == "groove" and field == "wall":
        return None
    if operation == "groove" and field == "start":
        return "length"
    if field in ("start", "end"):
        if operation in ("revolve", "curve_arc", "curve_circle", "ellipse", "arc"):
            return "angle"
        if operation in (
            "extrude",
            "parabola",
            "section_curve",
            "trim_curve",
            "thread",
            "threaded_hole",
        ):
            return "length"
        if operation == "hyperbola":
            return "scalar"
    if field in ANGLE:
        return "angle"
    if field in LENGTH:
        return "length"
    if field in NUMBER:
        return "scalar"


def declare(initial, operation, inputs):
    """Split Name = formula declarations into parameters and their consuming expressions.

    Values still go through the usual numeric check in their owning feature.
    The caller commits the new table and the feature together, or neither.
    """
    params = None
    assigned = {}
    result = dict(inputs)
    for field, text in inputs.items():
        if operation == "law_extension" and field in ("angle_stations","length_stations","opposite_stations"):
            # Station declarations belong to the same undo transaction as the sheet.
            if not isinstance(text,(tuple,list)) or any(
                    not isinstance(r,(list,tuple)) or len(r) not in (2,3) for r in text):
                raise ValueError("Provide a percentage and a value for each station")
            if any(isinstance(value,str) and "=" in value for row in text for value in row[:2]):
                if params is None:
                    params = initial.copy()
                rows = [list(r) for r in text]
                for row in rows:
                    row[0] = assign(params,row[0],"scalar")
                    row[1] = assign(params,row[1],"angle" if field=="angle_stations" else "length")
                assigned[field] = result[field] = rows
            continue
        if operation == "move_body" and field == "motions" and text:
            if params is None:
                params = initial.copy()
            result[field] = motions(params, text)
            continue
        if not isinstance(text, str) or "=" not in text:
            continue
        kind = dimension_kind(operation, field)
        if not kind:
            continue
        if params is None:
            params = initial.copy()
        value = assign(params, text, kind)
        result[field] = value
        assigned[field] = value
    return result, params, assigned


def assign(params, text, kind):
    """Collect one declaration into a private table. Resolve forward references later."""
    if not isinstance(text, str) or "=" not in text:
        return text
    key, _, formula = text.partition("=")
    key, formula = key.strip(), formula.strip()
    if not formula or "=" in formula:
        raise ValueError("Enter a single formula after =")
    if not key:
        return formula
    if key in params:
        raise ValueError(
            f"{key} already exists. Type its name to link it, or change it in Expressions."
        )
    if not key.isidentifier() or key.startswith("_") or key == "pi":
        raise ValueError("Use a new parameter name beginning with a letter")
    if kind not in ("scalar", "length", "angle"):
        raise ValueError("Choose a dimension for the named value")
    params[key] = [kind, formula]
    return key


def reference(text):
    """Expression consumed by a field after a successful preview."""
    if isinstance(text, str) and "=" in text:
        key, _, formula = text.partition("=")
        return key.strip() or formula.strip()
    return text


def datum_kind(field):
    from .options import FIELDS

    dtype = FIELDS.get(field, (None,))[0]
    if dtype in ("length", "angle", "scalar"):
        return dtype
    return {"xyz": "length", "angles": "angle", "vector": "scalar", "coeff": "scalar"}.get(dtype)


def motions(params, steps):
    result = []
    for original in steps:
        step = dict(original)
        field, kind = ("angle", "angle") if step["type"] == "rotate" else ("distance", "length")
        if field in step:
            step[field] = assign(params, step[field], kind)
        result.append(step)
    return result


def datum(inputs, initial):
    """Use field types in the datum schema. Only numeric fields can create a name."""
    params = initial.copy()
    values = {}
    for field, text in inputs.items():
        kind = datum_kind(field)
        if field == "motions":
            values[field] = motions(params, text)
        elif kind and isinstance(text, (tuple, list)):
            values[field] = [assign(params, v, kind) for v in text]
        elif kind:
            values[field] = assign(params, text, kind)
        else:
            values[field] = text
    return values, params if len(params) != len(initial) else None
