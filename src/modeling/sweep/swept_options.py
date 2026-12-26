"""Specialized options shared by Swept and Sweep Along Guide.

The history dispatcher adds sheet thickness and applies the Boolean after
this builder returns. Ordinary pipes remain on their native OCCT path.
"""

from modeling.sections import Inputs


ORIENTATION = ("Automatic", "Fixed", "By vector direction", "By forced direction",
               "By face normals", "By a point", "By another curve", "By angular law")
SCALING = ("Automatic", "Constant", "By a point", "By another curve",
           "By area law", "By perimeter law", "By blending function")
ALIGNMENT = ("Automatic", "Parameter", "Arc length", "Segments", "Points")
INTERPOLATION = ("Automatic", "Linear", "Cubic", "Blend")
LOCATION = ("Automatic", "Ends of guides", "Anywhere along guides")
RAIL = ("Automatic", "Uniform", "Lateral", "Another curve", "Independent")
REBUILD = ("None", "Degree and tolerance", "Auto fit", "Keep parameterization", "Manual", "Advanced")
DEFAULTS = dict(
    location_method="Automatic", interpolation_method="Automatic",
    rail_scale="Automatic", orientation_method="Automatic", scaling_method="Automatic",
    section_alignment="Automatic", guide_spine=False, reverse_third=False, keep_inputs=False,
    preserve_shape=True, split_output=False, vector_xyz=[], section_origins={}, guide_origins={},
    start_ref="", end_ref="", direction="", plane="", second="", profile="", source="",
    point_refs=[], profile_key="", second_key="", source_key="",
    base="", normal_face="",
    blend_law="Linear", angle_law="Linear", align_points=[], align_bands=4,
    section_rebuild="None", guide_rebuild="None",
    section_degree=3, guide_degree=3, section_segments=8, guide_segments=8,
    distance_tolerance="0.01 mm", angle_tolerance="0.5 deg",
    first_offset=0, second_offset=0, chaining_tolerance="0 mm",
)
CHOICES = {
    "location_method": LOCATION, "interpolation_method": INTERPOLATION,
    "rail_scale": RAIL, "orientation_method": ORIENTATION, "scaling_method": SCALING,
    "section_alignment": ALIGNMENT, "section_rebuild": REBUILD, "guide_rebuild": REBUILD,
    "blend_law": ("Linear", "Cubic"), "angle_law": ("Linear", "Cubic", "Constant"),
}


def build(op, v, frames, shapes):
    """Return None for existing pipes and in-place networks with no added options."""
    raw = v.raw
    keyed = op == "swept" and (raw["section_keys"] or raw["guide_keys"])
    if keyed:
        from .sweep_network import resolve_edges

        raw, shapes = resolve_edges(raw, shapes)
        # In-place networks apply guide_flips when orienting the full rails.
        # A segmented sweep reads the wire directly, before applying percentages.
        if (raw.get("station_sources") and raw["guide_flips"]
                and (len(raw["guides"]) == 1 or raw["placement"] == "On guide")):
            from modeling.curve.path_token import JOINED_PREFIX

            for ref, key in zip(raw["guides"], raw["guide_keys"]):
                if ref in raw["guide_flips"] and key.startswith(JOINED_PREFIX):
                    shapes[ref] = shapes[ref].reversed()
    along = False
    if op == "sweep":
        along = any(raw.get(k) for k in ("section_keys", "guide_keys", "sections", "guides")) or any(
            k in raw for k in ("chaining_tolerance", "first_offset", "second_offset", "distance_tolerance"))
        section = shapes.get(raw["section"])
        if (not along and section and not section.Faces and len(section.Edges) > 1
                and section.ShapeType != "Wire"):
            import Part

            along = len(Part.sortEdges(section.copy().Edges)) > 1
    rails = op == "swept" and (raw["placement"] == "On guide" and len(raw["guides"]) == 3
                              or len(raw["sections"]) == 1 and len(raw["guides"]) in (2, 3)
                              and raw["placement"] == "In place")
    custom = (keyed or raw.get("section_origins") or raw.get("guide_origins")
              or op == "swept" and raw["placement"] == "On guide" and len(raw["sections"]) > 48
              or "split_output" in raw or raw.get("guide_spine"))
    if not along and not rails and not custom and not any(
            raw.get(k, DEFAULTS[k]) != DEFAULTS[k] for k in CHOICES):
        return None
    from .swept_geometry import construct

    values = Inputs({**DEFAULTS, **raw}, v.q)
    for key, choices in CHOICES.items():
        if values.raw[key] not in choices:
            raise ValueError("Choose a supported " + key.replace("_", " "))
    if along:
        from .swept_guide import build as along_guide

        return along_guide(values, frames, shapes)
    return construct(op, values, frames, shapes)
