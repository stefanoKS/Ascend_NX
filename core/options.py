"""Construction inputs shared by the domain and task panel.

Choice values and reference tokens are stable file keys. Only the titles are UI text.
"""

from .frames import ZERO, X, Y, Z

CHOICES = {
    "which": {s: s for s in ("XY", "YZ", "ZX")},
    "principal": {s: s for s in "XYZ"},
    "pair": {s: s[0] + " then " + s[1] for s in ("XY", "XZ", "YX", "YZ", "ZX", "ZY")},
    "lateral": {s: s for s in ("X", "Y")},
    "order": {"translate": "Translate, then rotate", "rotate": "Rotate, then translate"},
    "sequence": {
        s: " → ".join(s)
        for s in (
            "XYZ",
            "XZY",
            "YXZ",
            "YZX",
            "ZXY",
            "ZYX",
            "XYX",
            "XZX",
            "YXY",
            "YZY",
            "ZXZ",
            "ZYZ",
        )
    },
    "angle_type": {
        "value": "Enter angle",
        "parallel": "Parallel through axis",
        "perpendicular": "Perpendicular through axis",
    },
    "reference": {"ABS": "Absolute", "WCS": "Captured WCS"},
    "side": {"x": "XC direction", "y": "YC direction", "z": "ZC direction"},
}

FIELDS = {
    "parent": ("csys", "ABS", "Relative to"),
    "offset": ("xyz", ZERO, "Offset"),
    "angles": ("angles", ZERO, "Angles in sequence"),
    "origin": ("point", "ABS.O", "Origin"),
    "x": ("point", "ABS.O", "Point on X"),
    "xy": ("point", "ABS.O", "Point in XY"),
    "base": ("xyz", ZERO, "Origin"),
    "vx": ("vector", X, "Primary direction"),
    "vxy": ("vector", Y, "Secondary direction"),
    "xyz": ("xyz", ZERO, "Position"),
    "source": ("point", "ABS.O", "Point"),
    "plane": ("plane", "ABS.XY", "Plane"),
    "first": ("point", "ABS.O", "First point"),
    "second": ("point", "ABS.O", "Second point"),
    "third": ("point", "ABS.O", "Third point"),
    "direction": ("vector", Z, "Direction"),
    "which": ("choice", "XY", "Orientation"),
    "distance": ("length", 10, "Distance"),
    "axis": ("axis", "ABS.X", "Axis"),
    "angle": ("angle", 45, "Angle"),
    "other": ("plane", "ABS.YZ", "Second plane"),
    "reverse": ("bool", False, "Reverse normal"),
    "width": ("length", "80 mm", "Patch width"),
    "height": ("length", "60 mm", "Patch height"),
    "grid": ("length", 0, "Grid spacing"),
    "pivot": ("axis", "ABS.Z", "Rotation axis"),
    "line": ("axis", "ABS.Y", "Second axis"),
    "last": ("plane", "ABS.ZX", "Third plane"),
    "relative": ("csys", "ABS", "Offset frame"),
    "flip_angle": ("bool", False, "Reverse rotation"),
    "flip_distance": ("bool", False, "Reverse offset side"),
    "lift": ("length", 0, "Additional offset"),
    "flip_lift": ("bool", False, "Reverse additional offset"),
    "alternate": ("bool", False, "Alternate solution"),
    "angle_type": ("choice", "value", "Relation"),
    "factor": ("scalar", 2, "Spacing multiplier"),
    "fraction": ("scalar", 50, "Percent from first point"),
    "extent": ("length", "34 mm", "End length"),
    "start": ("length", "34 mm", "Start length"),
    "scale": ("scalar", 1.25, "Display scale"),
    "principal": ("choice", "X", "Axis direction"),
    "reference": ("choice", "ABS", "Equation frame"),
    "sequence": ("choice", "XYZ", "Rotation sequence"),
    "order": ("choice", "translate", "Operation order"),
    "pair": ("choice", "XY", "Axis order"),
    "lateral": ("choice", "X", "In-plane axis"),
    "side": ("choice", "x", "Axis to change"),
    "flip_primary": ("bool", False, "Reverse primary direction"),
    "flip_secondary": ("bool", False, "Reverse secondary direction"),
    "flip_z": ("bool", False, "Reverse plane normal"),
    "normal": ("vector", Z, "Plane normal"),
    "coeff": ("coeff", Z, "Coefficients A, B, C"),
    "constant": ("length", 0, "D in Ax + By + Cz = D"),
    "radius": ("length", 10, "Radius"),
    "longitude": ("angle", 0, "Longitude from +X"),
    "polar": ("angle", 90, "Colatitude from +Z"),
    "rise": ("length", 0, "Z offset"),
    "center_x": ("length", 0, "Patch center X"),
    "center_y": ("length", 0, "Patch center Y"),
    "associative": ("bool", True, "Associative"),
    "count": ("integer", 1, "Number of planes"),
}

# The first methods keep their original ordering for existing users.
MODES = {
    "csys": {
        "offset": ("Offset and angles", "parent order offset sequence angles"),
        "three": ("Three points", "origin x xy"),
        "directions": ("Two directions", "base pair vx vxy flip_primary flip_secondary"),
        "snapshot": ("Capture current WCS", ""),
        "rotate": ("Rotate about axis", "parent axis angle flip_angle"),
        "origin_dirs": (
            "Origin and two directions",
            "origin pair vx vxy flip_primary flip_secondary",
        ),
        "plane_dir": ("Plane, direction and point", "plane lateral vx origin flip_primary flip_z"),
        "planes": ("Three planes", "plane other last flip_primary flip_secondary"),
        "copy": ("Existing coordinate system", "parent"),
        "view": ("Current view at WCS origin", ""),
        "at_point": ("Move origin to point", "parent origin"),
        "vector": ("Offset along direction", "parent direction distance flip_distance"),
    },
    "point": {
        "xyz": ("Coordinates", "parent xyz"),
        "wcs": ("Coordinates in frozen WCS", "xyz"),
        "mirror": ("Mirror about plane", "source plane"),
        "existing": ("Existing point", "source"),
        "between": ("Between two points", "first second fraction"),
        "offset": ("Rectangular offset", "source relative offset"),
        "vector": ("Along direction", "source direction distance flip_distance"),
        "cylindrical": ("Cylindrical offset", "source relative radius longitude rise"),
        "spherical": ("Spherical offset", "source relative radius longitude polar"),
        "rotate": ("Rotate about axis", "source axis angle flip_angle"),
        "axis_plane": ("Axis and plane intersection", "axis plane"),
        "axes": ("Two axes intersection", "axis line"),
        "planes": ("Three planes intersection", "plane other last"),
        "project": ("Project onto plane", "source plane"),
        "closest": ("Project onto axis", "source axis"),
        "on_axis": ("Distance along axis", "axis distance flip_distance"),
    },
    "axis": {
        "two": ("Two points", "first second"),
        "direction": ("Point and direction", "first direction"),
        "principal": ("Principal axis", "parent principal"),
        "work": ("Fixed WCS axis", "principal"),
        "intersection": ("Intersection of two planes", "plane other"),
        "normal": ("Normal to plane through point", "first plane"),
        "parallel": ("Parallel through point", "first axis"),
        "perpendicular": ("Perpendicular to two directions", "first vx vxy"),
        "foot": ("Perpendicular from point to axis", "first axis"),
        "rotate": ("Rotate about axis", "axis pivot angle flip_angle"),
        "offset": ("Offset an axis", "axis relative offset"),
        "existing": ("Existing axis", "axis"),
    },
    "plane": {
        "principal": ("Principal plane", "parent which"),
        "offset": ("Offset from plane", "plane distance flip_distance"),
        "mid": ("Midplane", "plane other"),
        "angle": ("Rotate about axis", "plane axis angle_type angle flip_angle"),
        "three": ("Three points", "first second third"),
        "bisector": ("Bisector of two planes", "plane other alternate"),
        "parallel": ("Parallel through point", "plane first"),
        "normal": ("Point and normal", "first normal"),
        "two": ("Two points, normal to segment", "first second"),
        "axis_point": ("Axis and point", "axis first"),
        "axes": ("Through two axes", "axis line"),
        "through": ("Perpendicular to plane at axis", "plane axis"),
        "perpendicular": ("Normal to axis through point", "axis first"),
        "coincident": ("Coincident plane", "plane"),
        "coefficients": ("Equation by coefficients", "reference coeff constant"),
        "work": ("Fixed WCS plane", "which"),
        "view": ("View plane at WCS origin", ""),
        "series": ("Offset instance", "plane other factor"),
    },
}
for definitions in MODES.values():
    definitions["frozen"] = ("Fixed placement", "")

WCS_MODES = {
    "move": ("Move and rotate", "offset angles"),
    "align": ("Align to CSYS", "parent"),
    "plane": ("Align to plane", "plane"),
    "reset": ("Reset to absolute", ""),
    "rotate": ("Rotate about axis", "axis angle flip_angle"),
    "origin": ("Set origin from point", "origin"),
    "direction": ("Change one direction", "side direction"),
    "three": ("Three points", "origin x xy"),
    "orient": ("Origin and two directions", "origin pair vx vxy"),
    "view": ("Align to view", ""),
    "local": ("Rotate about local axis", "principal angle flip_angle"),
    "vector": ("Offset along direction", "direction distance flip_distance"),
}

TITLES = {
    "csys": "Datum CSYS",
    "point": "Datum Point",
    "axis": "Datum Axis",
    "plane": "Datum Plane",
}
DIRECTION_KEYS = {"base": "origin", "vx": "x", "vxy": "xy"}
DISPLAY = {
    "plane": ["width", "height", "center_x", "center_y", "grid"],
    "axis": ["start", "extent"],
    "csys": ["scale", "grid"],
    "point": [],
}


def fields(kind, mode):
    if kind not in MODES or mode not in MODES[kind]:
        raise ValueError(f"Unsupported construction {kind} / {mode}")
    fs = MODES[kind][mode][1].split()
    if kind == "plane" and mode not in ("offset", "frozen", "series"):
        fs.extend(["lift", "flip_lift"])
    if kind in ("axis", "plane"):
        fs.append("reverse")
    return fs + DISPLAY[kind]


def key(field):
    return DIRECTION_KEYS.get(field, field)


def captures(kind, mode):
    return mode in ("snapshot", "work", "wcs", "view", "coefficients", "frozen")
