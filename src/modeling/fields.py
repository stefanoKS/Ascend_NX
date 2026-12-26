"""Initial inputs for part commands. Copy before editing a list of sketch elements."""

CHOICES = {
    "output": ("Solid", "Sheet"),
    "boolean": ("New", "Unite", "Subtract", "Intersect"),
    "style": ("Simple", "Counterbore", "Countersink"),
    "keep": ("Origin", "Opposite", "Positive", "Negative"),
    "continuity": ("G0", "G1", "G2"),
    "orientation": ("Transport", "Frenet"),
    "isoparameter": ("U", "V"),
    "uv_action": ("Swap", "Reverse U", "Reverse V"),
    "extension_mode": ("Natural", "Tangent"),
    "continuation": ("Tangent", "Curvature"),
}

ELEMENTS = {
    "rectangle": dict(x=-60, y=-30, width=120, height=64),
    "line": dict(x=-62, y=30, x2=62, y2=30),
    "circle": dict(x=0, y=0, diameter=10),
    "arc": dict(x=0, y=0, radius=10, start=0, end=90),
    "slot": dict(x=-10, y=0, x2=10, y2=0, width=6),
    "polyline": dict(points=[[0, 0], [20, 0], [20, 10]], closed=True),
    "spline": dict(points=[[0, 0], [10, 15], [20, 0]], closed=False),
    "sketch_point": dict(x=0, y=0),
    "sketch_ellipse": dict(x=0, y=0, major=15, minor=8, rotation=0),
    "polygon": dict(x=0, y=0, radius=10, sides=6, rotation=0),
}

_SWEEP = dict(section="", start=0, output="Solid", boolean="New", target="")
_POSITION = dict(plane="ABS.XY", x=0, y=0, z=0)
_PATH = dict(guide="", boolean="New", target="")
_EXTENTS = dict(target="", u_before=0, u_after=5, v_before=0, v_after=5)
_FITTING = dict(u_poles=3, v_poles=3, tolerance="0.1 mm")
_LAW = dict(isoparameter="U", distance=1, mid_distance=2, end_distance=3)
ADVANCED = {
    "styled_sweep": dict(
        target="", edges=[], guide="", influence=1, continuity="G1", reverse_second=False
    ),
    "variational_sweep": dict(
        guide="",
        diameter=8,
        mid_diameter=12,
        end_diameter=6,
        orientation="Transport",
        output="Solid",
        tolerance="0.01 mm",
    ),
    "section_surface": dict(section="", second="", axis="ABS.Z", height=5, reverse_second=False),
    "swept_volume": dict(target="", guide=""),
    "mid_surface": dict(
        target="", face="Top", base="", face2="Bottom", override_thickness=False, thickness=2
    ),
    "bisector_surface": dict(target="", face="Top", base="", face2="Right", reverse=False),
    "variable_offset_surface": dict(target="", **_LAW, tolerance="0.01 mm"),
    "variable_offset_face": dict(target="", face="Top", **_LAW),
    "enlarge_surface": dict(**_EXTENTS),
    "untrim_extend": dict(**_EXTENTS),
    "fit_surface": dict(
        frame="ABS",
        points=[[i * 5, j * 5, i * j] for i in range(4) for j in range(4)],
        columns=4,
        **_FITTING,
    ),
    "refit_face": dict(target="", **_FITTING),
    "regularize_poles": dict(target="", strength=0.5, tolerance="0.1 mm"),
    "change_stiffness": dict(target="", row=2, column=2, stiffness=2),
}
REFINEMENTS = {
    "smooth_chain": dict(source="", tolerance="0.5 mm"),
    "smooth_spline": dict(source="", tolerance="0.5 mm", strength=0.25, preserve_tangents=True),
    "rebuild_spline": dict(
        source="", degree=3, pole_count=8, tolerance="0.1 mm", preserve_tangents=True
    ),
}
TRANSITIONS = {
    "extend_surface": dict(target="", edges=[], distance=5, extension_mode="Natural"),
    "trim_extend": dict(target="", tool="", edges=[], max_extension=50),
    "match_edge": dict(
        target="", tool="", edges=[], influence=1, continuity="G1", reverse_second=False
    ),
    "heal_surface": dict(target="", tolerance="0.01 mm"),
    "blend_corner": dict(target="", edges=[], radius=2),
    "split_patches": dict(target="", isoparameter="U", parameter=0.5),
    "change_degree": dict(target="", u_degree=3, v_degree=3, tolerance="0.01 mm"),
    "surface_flange": dict(target="", edges=[], angle=45, distance=5),
    "law_extension": dict(target="", edges=[], distance=3, end_distance=8),
    "ribbon_surface": dict(guide="", axis="ABS.Z", width=5),
}
DERIVED = {
    "extract_edge": dict(target="", edges=[], face=[]),
    "iso_curve": dict(target="", face="", isoparameter="U", parameter=0.5),
    "section_curve": dict(target="", plane="ABS.XY", start=0, pitch=5, count=1),
    "mirror_curve": dict(source="", plane="ABS.YZ"),
    "scale_curve": dict(source="", frame="ABS", factor=2),
    "offset_3d": dict(source="", frame="ABS", x=0, y=0, z=10, along_path=False, distance=2),
    "parabola": dict(_POSITION, focal=10, start=-20, end=20),
    "hyperbola": dict(_POSITION, major=10, minor=6, start=-1, end=1, reverse=False),
    "conic": dict(frame="ABS", points=[[0, 0, 0], [10, 10, 0], [20, 0, 0]], weight=0.5),
    "blend_curve": dict(source="", second="", radius=2, reverse=False, reverse_second=False),
    "arc_length": dict(source="", length=15, reverse=False),
    "curve_point": dict(source="", parameter=0.5, reverse=False),
}
PATCHES = {
    "sheet_faces": dict(target="", face=[]),
    "patch_openings": dict(target="", edges=[], output="Sheet"),
    "extend_sheet": dict(target="", edges=[], distance=5, end_plane=""),
    "untrim": dict(target=""),
    "delete_edge": dict(target=""),
    "bridge_surface": dict(
        target="", tool="", edges=[], influence=1, continuity="G1", reverse_second=False
    ),
    "surface_pole": dict(target="", row=1, column=1, x=0, y=0, z=1),
    "change_uv": dict(target="", uv_action="Swap"),
}
CURVES = {
    **DERIVED,
    **REFINEMENTS,
    "curve_line": dict(frame="ABS", x=0, y=0, z=0, x2=0, y2=0, z2=80, start_ref="", end_ref=""),
    "curve_arc": dict(_POSITION, radius=30, start=0, end=90),
    "curve_circle": dict(_POSITION, radius=10),
    "ellipse": dict(_POSITION, major=16, minor=8),
    "studio_spline": dict(
        frame="ABS", points=[[0, 0, 0], [12, 6, 4], [26, 10, 18]], closed=False, axis="", axis2=""
    ),
    "helix": dict(axis="ABS.Z", pitch=10, turns=3, radius=20, taper=0, left=False),
    "point_set": dict(guide="", count=5),
    "bridge": dict(source="", second="", continuity="G1", reverse=False, reverse_second=False),
    "project_curve": dict(source="", plane="ABS.XY", direction="", tool=""),
    "intersection_curve": dict(source="", plane="ABS.XY", second=""),
    "composite": dict(sections=[]),
    "offset_curve": dict(source="", distance=2, plane="ABS.XY"),
    "trim_curve": dict(source="", start=0, end=10, tool="", keep_point=[0, 0, 0]),
    "fit_curve": dict(
        frame="ABS", points=[[0, 0, 0], [12, 6, 4], [26, 10, 18]], tolerance="0.01 mm"
    ),
    "simplify_curve": dict(source="", tolerance="0.01 mm"),
    "divide_curve": dict(source="", count=2),
    "reverse_curve": dict(source=""),
    "extend_curve": dict(source="", distance=5, continuation="Tangent", reverse=False),
}
SURFACES = {
    "combine_sheets": dict(tools=[], regions=[], action="Keep", tolerance="0.000001 mm", keep_inputs=False, merge_faces=False),
    **ADVANCED,
    **PATCHES,
    **TRANSITIONS,
    "sweep": dict(_PATH, section="", reverse=False, orientation="Transport", output="Solid"),
    "tube": dict(_PATH, diameter=12, bore=8),
    "swept": dict(sections=[], guides=[], output="Sheet"),
    "through_curves": dict(sections=[], ruled=False, output="Sheet"),
    "ruled": dict(section="", second="", reverse_second=False),
    "bounded_plane": dict(sections=[]),
    "fill": dict(sections=[]),
    "curve_mesh": dict(sections=[], guides=[]),
    "through_points": dict(
        frame="ABS", points=[[0, 0, 0], [20, 0, 0], [0, 20, 0], [20, 20, 5]], columns=2, poles=False
    ),
    "offset_surface": dict(target="", distance=2),
    "thicken": dict(target="", distance=2, symmetric=False),
    "sew": dict(tools=[], output="Sheet", tolerance="0.000001 mm"),
    "unsew": dict(target=""),
    "reverse_surface": dict(target=""),
    "trim_sheet": dict(target="", tool="", keep_point=[0, 0, 0]),
}
DEFAULTS = {
    **CURVES,
    **SURFACES,
    "sketch": dict(plane="ABS.XY", elements=[]),
    "extrude": dict(_SWEEP, plane="ABS.XY", end=10),
    "revolve": dict(_SWEEP, axis="ABS.Z", end=360),
    "trim": dict(target="", tool="", keep="Origin"),
    "hole": dict(
        target="",
        plane="ABS.XY",
        x=-35,
        y=0,
        diameter=10,
        through=True,
        depth=8,
        style="Simple",
        head_diameter=16,
        head_depth=3,
        angle=90,
        reverse=False,
    ),
    "mirror": dict(target="", plane="ABS.YZ", base=""),
    "pattern": dict(target="", base="", axis="ABS.X", count=2, pitch=30),
    "block": dict(_POSITION, length=120, width=60, height=10),
    "cylinder": dict(_POSITION, diameter=20, height=10),
    "cone": dict(_POSITION, diameter=20, top_diameter=0, height=10),
    "sphere": dict(_POSITION, diameter=20),
    "boolean": dict(target="", tool="", boolean="Unite"),
    "fillet": dict(target="", radius=2, edges=[]),
    "chamfer": dict(target="", distance=1, edges=[]),
}
