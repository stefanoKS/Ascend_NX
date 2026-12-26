"""Surface form commands use existing sheet, ordered section and edge collectors."""

_PAIR = dict(
    target="",
    tool="",
    edges=[],
    continuity="G2",
    influence=1,
    reverse_second=False,
)
SIDES = ("U min", "U max", "V min", "V max")
CHOICES = {
    "corner_side": ("U min V min", "U min V max", "U max V min", "U max V max"),
    "fixed_side": SIDES,
    "boundary_side": SIDES,
    "form_action": ("Flatten", "Roll"),
    "snip_keep": ("Outside", "Inside"),
}

DEFAULTS = {
    "studio_surface": dict(sections=[], **_PAIR),
    "advanced_face_blend": dict(**_PAIR, end_influence=1, height=2, end_height=2),
    "styled_blend": dict(**_PAIR, height=2, shoulder=0.5),
    "styled_corner": dict(
        target="", corner_side="U max V max", height=2, continuity="G1", fix_perimeter=False
    ),
    "snip_surface": dict(target="", guide="", snip_keep="Outside"),
    "quilt": dict(tools=[], tolerance="0.001 mm", allow_gaps=False),
    "interactive_form": dict(
        target="", u_center=0.5, v_center=0.5, u_radius=0.3, v_radius=0.3, height=2, direction=""
    ),
    "edge_symmetry": dict(target="", plane="ABS.YZ", align=True, tolerance="0.001 mm"),
    "overcrown": dict(target="", height=2, continuity="G1", direction=""),
    "global_deform": dict(target="", fixed_side="U min", height=5, direction="", ease_out=False),
    "flatten_form": dict(
        target="",
        form_action="Flatten",
        isoparameter="U",
        radius=30,
        reverse=False,
        keep_original=False,
    ),
    "edit_boundary": dict(target="", edges=[], boundary_side="U max", fraction=0.1),
    "change_edge": dict(target="", edges=[], boundary_side="U max", guide="", continuity="G1"),
}
NOTES = {
    "studio_surface": "Select ordered single-edge sections. For end continuity choose two support sheets and their boundaries. Clear both sheets for a free loft.",
    "advanced_face_blend": "Choose two support edges. Set tangent influence on each sheet and the normal rise at each end of the blend.",
    "styled_blend": "Use Shoulder from 0 to 1 to move the highlight toward either support. Height is the added rise at midspan.",
    "styled_corner": "Shape one corner along its normal. Fix the perimeter to keep all four seams. Otherwise the two opposite sides remain fixed.",
    "snip_surface": "Select a closed guide on the sheet, entirely inside the outer boundary and clear of other trims.",
    "quilt": "Select sheets in order. Allow gaps to keep disconnected islands and inspect the remaining open edges.",
    "interactive_form": "Enter centre and radii as fractions of the patch. The affected rectangle must fit inside the sheet. The default direction is the local normal.",
    "edge_symmetry": "Choose a plane containing one complete boundary. Align makes the cross-boundary tangent perpendicular to the mirror plane.",
    "overcrown": "Height is the exact middle rise along the selected direction or local normal. The outer edges remain fixed.",
    "global_deform": "Bend along the selected direction or normal. The fixed side retains its tangent. Ease out for a parallel free end.",
    "flatten_form": "Use a rectangular sheet. Flatten uses centreline arc lengths. Roll wraps a flat rectangle about its opposite parameter direction. Inspect stretch before using the result.",
    "edit_boundary": "Trim inward by a fraction of the full parameter span. A picked boundary takes precedence over the named side.",
    "change_edge": "Select a single replacement curve joining the same endpoints. The picked side or named side follows the curve.",
}
