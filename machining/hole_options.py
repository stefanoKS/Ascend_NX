"""Metric choices in millimetres, independent of document units.

Selected nominal dimensions and pitch only. These presets are not fit certificates.
Clearances: https://www.noramark.com/resources/charts/clearance-hole-chart/
Tap drill sizes: https://b2b.arnell.de/en/lp/tap-drill-size-chart-metric
"""

# Nominal pitch, conventional tap drill, fine / medium / coarse clearance diameters.
METRIC = {
    "M3": (0.5, 2.5, 3.2, 3.4, 3.6),
    "M4": (0.7, 3.3, 4.3, 4.5, 4.8),
    "M5": (0.8, 4.2, 5.3, 5.5, 5.8),
    "M6": (1.0, 5.0, 6.4, 6.6, 7.0),
    "M8": (1.25, 6.8, 8.4, 9.0, 10.0),
    "M10": (1.5, 8.5, 10.5, 11.0, 12.0),
    "M12": (1.75, 10.2, 13.0, 13.5, 14.5),
    "M16": (2.0, 14.0, 17.0, 17.5, 18.5),
}

# Nominal diameters. No tolerance or fit is implied by these quick entries.
DRILLS = {
    f"{n:g} mm": f"{n:g} mm"
    for n in (
        1,
        1.5,
        2,
        2.5,
        3,
        3.3,
        3.5,
        4,
        4.2,
        4.5,
        5,
        5.5,
        6,
        6.5,
        6.8,
        7,
        7.5,
        8,
        8.5,
        9,
        9.5,
        10,
        10.2,
        11,
        12,
        13,
        14,
        15,
        16,
        18,
        20,
    )
}
DRILLS.update(
    {
        f"{a}/{b} in": f"{a / b:.12g} in"
        for a, b in (
            (1, 16),
            (3, 32),
            (1, 8),
            (5, 32),
            (3, 16),
            (7, 32),
            (1, 4),
            (5, 16),
            (3, 8),
            (7, 16),
            (1, 2),
            (5, 8),
            (3, 4),
        )
    }
)

EXTRA = dict(
    centers=[],
    point_refs=[],
    source="",
    fastener="Custom",
    fit="Medium",
    start_mode="Entry face",
    start_offset=0,
    termination="Through or depth",
    end_plane="",
    end_offset=0,
    bottom="Flat",
    tip_angle=118,
    depth_to="Shoulder",
    x_plane="",
    y_plane="",
    start_plane="",
    head_plane="",
    head_limit="Value",
    head_offset=0,
    drill_size="Custom",
    taper=3,
    step_diameter=12,
    step_depth=2,
    series="Single",
    targets=[],
    entry_diameter=12,
    middle_diameter=11,
    start_chamfer=0,
    end_chamfer=0,
    neck_chamfer=0,
    chamfer_angle=45,
    independent_angles=False,
    start_angle=45,
    back_angle=45,
    end_angle=45,
    relief=False,
    relief_depth=1,
    hole_boolean="Subtract",
    hole_direction="Placement normal",
    hole_face="",
    u=50,
    v=50,
    direction="",
    project_point=True,
    tolerance="0.01 mm",
    extend_start=True,
    match_clearance=False,
    series_fit="Medium",
)
SEAT = dict(style="Simple", head_diameter=16, angle=90, head_depth=3)
THREADED = dict(
    **SEAT,
    thread_span="Length",
    starts=1,
    turns=4,
    pitch_multiplier=2,
    depth_from_thread=False,
    both_ends=False,
    radial_engage="Standard",
    relief_width=10,
    half_angle=45,
    relief_chamfer=False,
    first_offset=0.5,
    angle2=45,
)
CHOICES = {
    "fastener": ("Custom", *METRIC),
    "fit": ("Fine", "Medium", "Coarse"),
    "series_fit": ("Fine", "Medium", "Coarse"),
    "radial_engage": ("Standard", "50%", "60%", "65%", "70%", "75%", "80%", "Custom"),
    "hole_boolean": ("Subtract", "None"),
    "hole_direction": ("Placement normal", "Normal to face", "Along vector"),
    "start_mode": ("Entry face", "Placement plane", "Selected plane"),
    "termination": (
        "Through or depth",
        "Until selected",
        "To next",
        "Offset from exit",
        "Symmetric",
    ),
    "bottom": ("Flat", "Conical"),
    "depth_to": ("Shoulder", "Tip"),
    "thread_span": (
        "Length",
        "Full wall",
        "Turns",
        "1 × diameter",
        "1.5 × diameter",
        "2 × diameter",
        "2.5 × diameter",
        "3 × diameter",
    ),
    "style": ("Simple", "Counterbore", "Countersink", "Stepped", "Tapered"),
    "series": ("Single", "Uniform", "Series"),
    "head_limit": ("Value", "Until selected", "Offset from plane"),
    "drill_size": ("Custom", *DRILLS),
}


def profile(op, args):
    from modeling.fields import DEFAULTS as regular
    from .fields import DEFAULTS as cuts

    template = regular[op] if op == "hole" else {**cuts[op], **THREADED}
    raw = {**template, **EXTRA, **args}
    for key, opts in CHOICES.items():
        if key in raw and raw[key] not in opts:
            raise ValueError("Select a valid " + key.replace("_", " "))
    if raw["drill_size"] != "Custom":
        if op != "hole" or raw["fastener"] != "Custom":
            raise ValueError("Choose either a drill diameter or a clearance size")
        raw["diameter"] = DRILLS[raw["drill_size"]]
    if op == "threaded_hole" and raw["style"] == "Tapered":
        raise ValueError("Threads require a cylindrical pilot")
    if raw.get("radial_engage", "Standard") != "Standard" and (
        op != "threaded_hole" or raw["fastener"] == "Custom"
    ):
        raise ValueError("Choose a metric thread size for radial engagement")
    if raw["match_clearance"] and (raw["series"] != "Series" or raw["fastener"] == "Custom"):
        raise ValueError("Use a metric size and Series to match clearance holes")
    if raw["fastener"] != "Custom":
        pitch, tap, *diameters = METRIC[raw["fastener"]]
        if raw["match_clearance"]:
            size = str(diameters[CHOICES["series_fit"].index(raw["series_fit"])]) + " mm"
            raw.update(entry_diameter=size, middle_diameter=size)
        if op == "hole":
            raw["diameter"] = str(diameters[CHOICES["fit"].index(raw["fit"])]) + " mm"
        else:
            engage = raw["radial_engage"]
            raw["pitch"] = f"{pitch:g} mm"
            if engage != "Custom":
                if engage != "Standard":
                    # Approximate 60-degree V thread. The effective major radius
                    # is held fixed after applying any radial clearance.
                    tap = int(raw["fastener"][1:]) - 3**1.5 / 4 * pitch * int(engage[:-1]) / 100
                raw["diameter"] = f"{tap:.15g} mm"
            elif "diameter" not in args:
                raise ValueError("Specify a custom tap drill diameter")
    return raw


def advanced(op, args):
    return any(
        (
            args.get("centers"),
            args.get("point_refs"),
            args.get("source"),
            args.get("hole_boolean", "Subtract") != "Subtract",
            args.get("hole_direction", "Placement normal") != "Placement normal",
            args.get("hole_face"),
            args.get("relief"),
            args.get("independent_angles"),
            args.get("match_clearance"),
            args.get("radial_engage", "Standard") != "Standard",
            args.get("style") in ("Tapered", "Stepped"),
            args.get("targets"),
            args.get("series", "Single") != "Single",
            args.get("drill_size", "Custom") != "Custom",
            args.get("x_plane") or args.get("y_plane"),
            args.get("head_limit", "Value") != "Value",
            any(
                args.get(k, 0) not in (0, "0")
                for k in ("start_chamfer", "end_chamfer", "neck_chamfer")
            ),
            args.get("fastener", "Custom") != "Custom",
            args.get("termination", "Through or depth") != "Through or depth",
            args.get("bottom", "Flat") != "Flat",
            args.get("start_mode", "Entry face") != "Entry face",
            args.get("start_offset", 0) not in (0, "0"),
            op == "threaded_hole"
            and (
                args.get("style", "Simple") != "Simple"
                or args.get("position")
                or args.get("thread_span", "Length") != "Length"
                or args.get("starts", 1) not in (1, "1")
                or args.get("depth_from_thread")
                or args.get("both_ends")
            ),
        )
    )
