"""Part-local modeling commands and their initial inputs."""

CHOICES = {"layout": ("Linear", "Circular"), "side": ("Center", "Left", "Right")}
_LOCATION = dict(position="", center_on_body=False, x_plane="", y_plane="")
_LOC = dict(_LOCATION, direction="", rotation=0)
CUT_OPTIONS = {
    "slot_cut": dict(
        _LOC,
        slot_type="Round ends",
        slot_limit="Length",
        anchor="Center",
        end_plane="",
        floor_radius=0,
        head_width=16,
        thickness=1.5,
        angle=15,
    ),
    "pocket": dict(
        _LOC, pocket_type="Rectangular", diameter=12, taper=0, corner_radius=0, floor_radius=0
    ),
    "boss": dict(_LOCATION, taper=0, root_radius=0, radius=0),
    "groove": dict(
        groove_type="Rectangular",
        wall="External",
        anchor="Start",
        end_plane="",
        reverse=False,
        depth_mode="Depth",
        diameter=12,
        floor_radius=0,
    ),
}
CUT_CHOICES = {
    "slot_type": ("Round ends", "Rectangular", "Ball end", "U", "T", "Dovetail"),
    "slot_limit": ("Length", "Through", "To plane"),
    "anchor": ("Start", "Center", "End"),
    "pocket_type": ("Rectangular", "Circular", "Profile"),
    "groove_type": ("Rectangular", "Ball end", "U"),
    "wall": ("External", "Internal"),
    "depth_mode": ("Depth", "Root diameter"),
}
_PATTERN = dict(layout="Linear", axis="ABS.X", count=3, pitch=30, angle=90, skip="")
_THIN = dict(section="", plane="ABS.XY", thickness=2, side="Center", height=10)
_POSITION = dict(target="", plane="ABS.XY", x=0, y=0)
_DETAIL = dict(target="", face="Top", x=0, y=0, rotation=0, clearance=1, length=24)
PANEL = {
    "aerospace_flange": dict(**_DETAIL, thickness=2, height=8, end_height=12, relief=1),
    "aerospace_rib": dict(**_DETAIL, thickness=2, height=10, count=2, diameter=5, minimum_wall=1),
    "aerospace_shelf": dict(**_DETAIL, width=10, thickness=2, height=8, web=2),
    "aerospace_step": dict(**_DETAIL, width=14, ledge=2, depth=2, floor_depth=4, minimum_wall=1),
    "blended_pocket": dict(
        **_DETAIL, width=14, depth=4, corner_radius=3, floor_radius=1, minimum_wall=1, profile=""
    ),
}
_SUPPORT = (
    "X and Y start at the planar face centroid. X follows projected part X, or part Y on an X-normal face. "
    "Rotation is about the outward normal. Clearance is measured to face boundaries. "
)
NOTES = {
    "offset_emboss": "Project a closed section along plane Z onto the near side of a planar face, full cylinder or sphere. Signed distance follows the surface normals.",
    "emboss_body": "Position one solid tool through a single planar entry face. Clearance expands the tool. Minimum wall applies to every other target face.",
    "tooling_box": "Select one or more solids. Six independent clearances use the chosen coordinate system. The stock and selected bodies remain separate.",
    "boss": "Bore is the optional inner diameter. Zero bore depth stops at the base. A larger depth continues into the host.",
    "pocket": "Positive taper narrows the floor. A profile keeps its position unless shifted or located by a point.",
    "aerospace_flange": _SUPPORT
    + "Height varies from left to right. Relief cuts a quarter circle at each foot end. Use zero for square ends.",
    "aerospace_rib": _SUPPORT
    + "Circular openings are evenly spaced along the rib. Use zero count for a solid rib.",
    "aerospace_shelf": _SUPPORT
    + "Width is the projection from the face. Height measures the two triangular webs below the shelf.",
    "aerospace_step": _SUPPORT
    + "Ledge is the inset on all sides. Both cut depths are measured from the original face.",
    "blended_pocket": _SUPPORT
    + "Choose a rounded rectangle or a closed parallel profile. X and Y shift an existing profile. The floor radius blends all walls into the floor.",
}
DEFAULTS = {
    **PANEL,
    "offset_emboss": dict(target="", section="", plane="ABS.XY", distance=2),
    "emboss_body": dict(target="", tool="", clearance=0, minimum_wall=1, retain_tool=True),
    "tooling_box": dict(
        targets=[], frame="ABS", x_minus=2, x_plus=2, y_minus=2, y_plus=2, z_minus=2, z_plus=2
    ),
    "split": dict(target="", plane="ABS.XY", tool="", retain_tool=False),
    "divide_face": dict(target="", face="Top", section=""),
    "offset_body": dict(target="", distance=1),
    "scale_body": dict(target="", frame="ABS", factor=2),
    "shell": dict(target="", face="Top", thickness=2, outward=False),
    "draft": dict(target="", face="Right", plane="ABS.XY", angle=3),
    "rib": dict(target="", **_THIN),
    "thin_extrude": dict(**_THIN),
    "groove": dict(target="", axis="ABS.Z", start=3, width=3, depth=1),
    "emboss": dict(target="", section="", plane="ABS.XY", distance=2),
    "pocket": dict(**_POSITION, length=24, width=10, depth=3, profile=""),
    "slot_cut": dict(**_POSITION, length=24, width=10, depth=3),
    "boss": dict(**_POSITION, diameter=10, height=5, bore=0, bore_depth=0),
    "move_body": dict(
        target="", frame="ABS", destination="ABS", x=0, y=0, z=0, rx=0, ry=0, rz=0, copy=False
    ),
    "body_pattern": dict(target="", **_PATTERN),
    "geometry_pattern": dict(targets=[], **_PATTERN),
    "extract_geometry": dict(target="", face="", edges=[]),
}
