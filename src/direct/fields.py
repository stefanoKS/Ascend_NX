"""Part-local inputs for direct edits. Face references are geometric seeds."""

CHOICES = {"layout": ("Linear", "Circular")}
MULTI_FACE = {"copy_face", "group_faces", "pattern_face", "mirror_face"}
MULTI_FACE.update(
    {
        "pull_face",
        "move_face",
        "offset_region",
        "resize_hole",
        "delete_face",
        "edit_cross_section",
        "cut_face",
        "resize_pattern",
        "adaptive_shell",
        "shell_faces",
        "reorder_blends",
    }
)
DUAL_FACE = {
    "paste_face",
    "replace_face",
    "linear_dimension",
    "angular_dimension",
    "make_coplanar",
    "make_coaxial",
    "make_tangent",
    "make_symmetric",
    "make_parallel",
    "make_perpendicular",
    "relate_offset",
}
_PLANES = dict(target="", face="Top", base="", face2="Bottom")
_TRANSLATE = dict(target="", face="", x=20, y=0, z=0)
DEFAULTS = {
    "pull_face": dict(target="", face="Top", axis="ABS.Z", distance=2),
    "radiate_face": dict(target="", face="", axis="ABS.Z", distance=1),
    "edit_cross_section": dict(target="", face="", distance=1),
    "resize_chamfer": dict(target="", face="", setback=2, setback2=2),
    "replace_blend": dict(target="", face="", setback=2, setback2=2),
    "reorder_blends": dict(target="", face="", pair_first=True),
    "resize_pattern": dict(target="", face="", axis="ABS.X", pitch=20, count=3),
    "cut_face": dict(target="", face=""),
    "paste_face": dict(target="", face="Top", base="", face2="", x=0, y=0),
    "optimize_face": dict(target="", tolerance="0.001 mm"),
    "move_edge": dict(target="", edges=[], x=0, y=0, z=2),
    "offset_edge": dict(target="", edges=[], distance=1),
    "adaptive_shell": dict(target="", face="Top", thickness=2, minimum=0.5),
    "shell_faces": dict(target="", face="Top", thickness=2, outward=False),
    "move_face": dict(target="", face="Top", distance=2),
    "offset_region": dict(target="", face="Top", distance=2),
    "replace_face": dict(target="", face="Top", plane="ABS.XY", distance=0, base="", face2=""),
    "resize_hole": dict(target="", face="", diameter=12),
    "delete_face": dict(target="", face=""),
    "resize_slot": dict(target="", face="", width=12),
    "resize_blend": dict(target="", face="", radius=2),
    "linear_dimension": dict(_PLANES, distance=12),
    "angular_dimension": dict(target="", face="Front", axis="ABS.Z", angle=5),
    "radial_dimension": dict(target="", face="", radius=6),
    "copy_face": dict(_TRANSLATE),
    "group_faces": dict(_TRANSLATE),
    "mirror_face": dict(target="", face="", plane="ABS.YZ"),
    "pattern_face": dict(
        target="", face="", layout="Linear", axis="ABS.X", pitch=20, count=3, angle=90
    ),
    "make_coplanar": dict(_PLANES, face2=""),
    "make_coaxial": dict(target="", face="", base="", face2=""),
    "make_tangent": dict(_PLANES, face2=""),
    "make_symmetric": dict(_PLANES, face="Right", face2="Left", plane="ABS.YZ"),
    "make_parallel": dict(_PLANES, face2=""),
    "make_perpendicular": dict(_PLANES, face2=""),
    "relate_offset": dict(_PLANES, distance=-12),
}
