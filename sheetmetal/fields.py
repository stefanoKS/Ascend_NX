"""User-facing dimensional defaults. Linear entries respect the part's units."""

SETTINGS = dict(thickness="1.5 mm", radius="2 mm", factor=0.5, table=[])
EDGES = ("Right", "Left", "Back", "Front")
ENDS = ("Both", "Start", "Finish")
PERIMETER = ("Right", "Back", "Left", "Front")
CORNERS = {a + " / " + b: (a, b) for a, b in zip(PERIMETER, PERIMETER[1:] + PERIMETER[:1])}
TREATMENTS = ("Miter", "Overlap first", "Overlap second", "Open")
NOTCHES = ("None", "Square", "Circular", "V")
LENGTHS = ("Straight", "Outside", "Inside", "Mid-plane")
_JOINT = dict(treatment="Miter", seam="0.5 mm", notch="None", size="2 mm")
_FLANGE = dict(length=25, angle=90, reverse=False, gap=0, bend_radius=0, length_basis="Straight")
_PATTERN = dict(rotation=0, rows=1, columns=1, pitch_x=16, pitch_y=16, clearance=0)
DEFAULTS = {
    "sheet_tab": dict(section="", plane="ABS.XY", length=80, width=40),
    "contour_flange": dict(
        section="", plane="ABS.XY", points=[[0, 0], [60, 0], [60, 25]], width=30
    ),
    "sheet_convert": dict(target="", plane="ABS.XY"),
    "sheet_flange": dict(target="", edge="Right", **_FLANGE, start_angle=0, finish_angle=0),
    "sheet_multi_flange": dict(target="", sides=["Right", "Back"], **_FLANGE, **_JOINT),
    "sheet_corner": dict(target="", corner="Right / Back", **_JOINT),
    "variable_flange": dict(target="", edge="Right", **_FLANGE, length2=15),
    "sheet_bend": dict(target="", edge="Right", station=40, angle=90, reverse=False),
    "sheet_jog": dict(target="", edge="Right", offset=12, angle=60, length=20, reverse=False),
    "sheet_hem": dict(target="", edge="Right", length=12, gap=2, reverse=False),
    "sheet_relief": dict(
        target="", edge="Right", end="Both", width=2, depth=3, profile_shape="Square"
    ),
    "sheet_rip": dict(target="", edge="Right", end="Both", gap=1, rip_mode="Setback"),
    "sheet_cutout": dict(
        target="",
        panel="Base",
        x=10,
        y=10,
        kind="Circle",
        diameter=6,
        width=8,
        height=6,
        **_PATTERN,
    ),
    "sheet_form": dict(
        target="",
        panel="Base",
        x=20,
        y=20,
        style="Dimple",
        width=12,
        length=24,
        depth=3,
        reverse=False,
        **_PATTERN,
    ),
    "sheet_unbend": dict(target=""),
    "sheet_rebend": dict(target=""),
    "flat_pattern": dict(target="", spacing=10, keep_original=True),
}
