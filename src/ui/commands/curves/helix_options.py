"""Helix axis, pitch laws and spine support in the shared Part task."""

from core.cad_values import point
from core.units import UNITS
from modeling.fields import DEFAULTS
from modeling.curve.helix_options import (
    PATHS,
    SIZES,
    PITCH_LAWS,
    SIZE_LAWS,
    LENGTHS,
    ORIENTATIONS,
    resolve,
)
from modeling.sections import Inputs
from .curve_inputs import _pick_key, _support
from ui.editor import button, label

dimensions = (
    ("radius", 0, 112, 35),
    ("diameter", 0, 112, 35),
    ("pitch", 0, -120, -40),
    ("turns", -1, -110, -65),
    ("height", -1, -110, -65),
    ("pitch2", -1, -110, 45),
    ("end_radius", -1, 110, 38),
    ("end_diameter", -1, 110, 38),
    ("start_angle", 0, 100, -62),
)


def split(p):
    p.path_extra.update(p.args)
    p.args = {}
    p.curve_supports = {}


def _arm(p):
    p.active = "guide"
    p.window.set_filter("edge")
    p.window.display()
    p.window.prompt.setText("Select an open curve or an edge for the spine")


def mount(p):
    d = p.path_extra

    def add(key, text, default, choices=None):
        return p.field(key, d.get(key, default), choices, text=text)

    add("method", "Path", "Axis", PATHS)
    add("axis", "Axis", "ABS.Z", p.options("axis"))
    add("origin", "Start point", "", [("", "Axis origin")] + p.window.frame_options("point", p.uid))
    add("guide", "Spine", "", p.options("guide"))
    if d.get("guide_key"):
        _support(p, "guide", d["guide"], d["guide_key"])
    p.pick_spine = button("Pick spine edge", lambda: _arm(p))
    p.form.addRow(p.pick_spine)
    add("reverse", "Reverse travel", False)
    add("start_offset", "Start offset", 0)
    add("path_start", "From %", 0)
    add("path_end", "To %", 100)
    add("orientation", "Frame", "Transport", ORIENTATIONS)
    add("direction", "Radial axis", "", p.options("direction"))
    add("start_angle", "Start angle", 0)
    add("left", "Left hand", False)
    spine = p.value("method") == "Spine"
    p.helix_spine = spine
    add(
        "length_by",
        "Length by",
        "Pitch" if spine else "Turns",
        ("Pitch", "Turns") if spine else LENGTHS,
    )
    add("height", "Height", 30)
    add("turns", "Turns", 3)
    add("pitch_law", "Pitch law", "Constant", PITCH_LAWS)
    add("pitch", "Pitch", 10)
    add("pitch2", "End pitch", 15)
    add("size_by", "Size by", "Radius", SIZES)
    add("radius", "Radius", 20)
    add("diameter", "Diameter", 40)
    add("size_law", "Size law", "Taper", SIZE_LAWS)
    add("taper", "Taper", 0)
    add("end_radius", "End R", 10)
    add("end_diameter", "End Ø", 20)
    add("tolerance", "Fit limit", "0.01 mm")
    p.fit_hint = label(
        "Spine and variable pitch use a fitted spline. The fit limit checks intermediate samples. Pitch changes linearly per turn."
    )
    p.form.addRow(p.fit_hint)


def take(p, uid):
    spine = p.value("method") == "Spine"
    fields = ("direction",) if spine else ("axis", "origin", "direction")
    if p.active in fields and p.set_value(p.active, uid):
        return True
    for key in fields:
        if p.set_value(key, uid):
            return True
    if spine:
        try:
            if uid in p.eligible and uid in p.d.active.shapes and not p.d.active.shapes[uid].Faces:
                _support(p, "guide", uid, "")
            else:
                _support(p, "guide", *_pick_key(p, uid))
        except (ValueError, KeyError, RuntimeError, AttributeError) as exc:
            p.window.prompt.setText(str(exc))
    return True


def arguments(p, args):
    def field(key, visible=True):
        p.show_field(key, visible)
        if visible:
            args[key] = p.value(key)

    field("method")
    spine = args["method"] == "Spine"
    if spine != p.helix_spine:
        choices = p.fields["length_by"]
        choices.blockSignals(True)
        previous = choices.currentData()
        options = ("Pitch", "Turns") if spine else LENGTHS
        choices.clear()
        for option in options:
            choices.addItem(option, option)
        choices.setCurrentIndex(options.index(previous) if previous in options else 0)
        choices.blockSignals(False)
        p.helix_spine = spine
    for k in ("axis", "origin", "start_offset"):
        field(k, not spine)
    for k in ("guide", "orientation", "path_start", "path_end"):
        field(k, spine)
    p.form.setRowVisible(p.pick_spine, spine)
    if spine:
        owner, key = p.curve_supports.get("guide", ("", ""))
        if key and args["guide"] == owner:
            args["guide_key"] = key
            args["keep_inputs"] = True
    for k in ("reverse", "direction", "start_angle", "left", "length_by", "size_by", "size_law"):
        field(k)
    turns = args["length_by"] == "Turns"
    field("turns", turns)
    field("height", args["length_by"] == "Height")
    field("pitch_law", not spine or not turns)
    field("pitch", not spine or not turns)
    linear = args.get("pitch_law") == "Linear"
    field("pitch2", linear)
    diameter = args["size_by"] == "Diameter"
    field("diameter", diameter)
    field("radius", not diameter)
    taper = args["size_law"] == "Taper"
    field("taper", taper)
    field("end_radius", not diameter and not taper)
    field("end_diameter", diameter and not taper)
    field("tolerance", spine or linear)
    p.form.setRowVisible(p.fit_hint, spine or linear)
    return args


def markers(shape):
    vertices = shape.OrderedVertexes if shape.ShapeType == "Wire" else shape.Vertexes
    return [tuple(point(v)) for v in (vertices[0], vertices[-1])]


def summary(p, c, shape):
    built = c.model.parts[p.d.target]
    cfg = resolve(
        Inputs(DEFAULTS["helix"] | p.proposed, c.result.quantities), built.frames, built.shapes
    )
    units = p.d.units
    style = "Fitted spline" if cfg["guide"] or cfg["pitch"] != cfg["pitch2"] else "Axis helix"
    return (
        f"{style} · {cfg['turns']:.6g} turns · travel {cfg['height'] / UNITS[units][0]:.6g} {units}"
    )
