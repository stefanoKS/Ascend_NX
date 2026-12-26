"""Plane grid display settings. Only the raw options belong in feature inputs."""

import re

from .units import UNITS

PLANES = ("XY", "YZ", "ZX")
STYLES = ("solid", "dashed", "dotted", "dash_dot")
DEFAULTS = {
    "planes": list(PLANES),
    "origin_x": "0",
    "origin_y": "0",
    "rotation": "0",
    "major_every": 1,
    "subdivisions": 1,
    "show_origin": False,
    "show_labels": False,
    "show_major": True,
    "on_top": False,
    "major_color": "auto",
    "minor_color": "auto",
    "major_style": "solid",
    "minor_style": "dashed",
    "major_width": 0.75,
    "minor_width": 0.5,
}


def validate(options, quantities):
    """Check the native options and resolve local offsets and rotation to mm and radians."""
    if options is None:
        options = {}
    if not isinstance(options, dict) or options.keys() - DEFAULTS.keys():
        raise ValueError("Unrecognized grid settings")
    out = DEFAULTS | options
    planes = out["planes"]
    if (
        not isinstance(planes, list)
        or len(planes) > len(PLANES)
        or any(p not in PLANES for p in planes)
        or len(set(planes)) != len(planes)
    ):
        raise ValueError("Choose each grid plane only once from XY, YZ and ZX")
    out["planes"] = planes.copy()
    for key in ("show_origin", "show_labels", "show_major", "on_top"):
        if type(out[key]) is not bool:
            raise ValueError(f"Grid {key.replace('_', ' ')} must be on or off")
    for key in ("major_every", "subdivisions"):
        if type(out[key]) is not int or not 1 <= out[key] <= 100:
            raise ValueError(f"Grid {key.replace('_', ' ')} must be an integer from 1 to 100")
    for group in ("major", "minor"):
        color = out[group + "_color"]
        if not isinstance(color, str) or not re.fullmatch(r"auto|#[0-9a-fA-F]{6}", color):
            raise ValueError(f"Grid {group} color must be auto or a hex value like #157899")
        if out[group + "_style"] not in STYLES:
            raise ValueError(f"Choose a valid grid {group} line style")
        width = out[group + "_width"]
        if type(width) not in (int, float) or not 0.25 <= width <= 6:
            raise ValueError(f"Grid {group} line width must be between 0.25 and 6 pixels")
    for key in ("origin_x", "origin_y", "rotation"):
        try:
            out[key] = quantities.read(out[key], "angle" if key == "rotation" else "length")
        except ValueError as exc:
            raise ValueError(f"Grid {key.replace('_', ' ')} · {exc}") from exc
    out["unit_scale"] = UNITS[quantities.units][0]
    return out
