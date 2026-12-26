"""Layout controls shared by Component Pattern and Edit Pattern."""

from collections import Counter

from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import QSpinBox

from assembly.components import arrays
from assembly import configuration
from core.design import index
from core.topology import named_axis, named_axes
from modeling.detail.patterns_layout import SPACING, ORIENT
from ui.editor import button, label, row


def _frame_title(frames, key):
    parent, _, child = key.partition(".")
    if parent not in frames:
        return key
    return frames[parent].get("name", parent) + (" · " + child if child else "")


def _sources(p):
    model = p.d.model
    design = p.d.design
    rows = []
    for path in model.paths(p.d.work):
        state = model.at(path)
        candidates = {}
        for key in state.anchors:
            fid, _, anchor = key.partition(".")
            if named_axis(anchor):
                candidates[fid] = candidates.get(fid, 0) + 1
        local = path[len(p.d.work) :].lstrip("/")
        for f in design[model.owners[path]]["features"]:
            total = candidates.get(f["id"], 0)
            if 2 <= total <= 1000:
                title = model.label(path) if local else "Work part"
                rows.append((local + "@" + f["id"], f"{title} / {f['name']} · {total}"))
    counts = Counter(title for _, title in rows)
    seen = Counter()
    resolved = []
    for key, title in rows:
        seen[title] += 1
        suffix = f" · occurrence {seen[title]}" if counts[title] > 1 else ""
        resolved.append((key, title + suffix))
    return resolved


def _rebuild(p, key, values, current):
    box = p.fields[key]
    with QSignalBlocker(box):
        box.clear()
        for value, text in values:
            box.addItem(text, value)
        p.set_value(key, current)


def _paths(p, seed, source, origin="", local="ABS.Z"):
    if p.seed_key != seed:
        p.seed_key = seed
        frames = [("ABS.Z", "ABS.Z")]
        if seed in p.components:
            part = p.d.design[p.components[seed]["definition"]]
            names = index(part["features"])
            names.update(p.d.reference_nodes)
            state = p.d.model.parts[p.components[seed]["definition"]]
            frames += [(k, _frame_title(names, k)) for k in state.frames if k != "ABS.Z"]
        _rebuild(p, "local", frames, local)
    if p.source_key != source:
        p.source_key = source
        rows = []
        if source:
            carrier, _, feature = source.partition("@")
            path = "/".join(filter(None, [p.d.work, carrier]))
            for axis, frame in named_axes(p.d.model.at(path), feature):
                key = axis.partition(".")[2]
                pos = ", ".join(f"{x:.4g}" for x in frame.o)
                rows.append((key, f"{key} · ({pos}) mm"))
            rows.sort(key=lambda item: int(item[0][4:] or 1))
        _rebuild(p, "origin", rows or [("", "Select a reference")], origin)


def _skip(p):
    try:
        chosen = set(configuration._exclusions(p.value("exclude")))
    except ValueError as exc:
        p.invalid(exc)
        return
    chosen ^= {p.station.value()}
    p.set_value("exclude", ", ".join(map(str, sorted(chosen))))


def _edit(p):
    rows = list(p.value("overrides"))
    i = str(p.station.value())
    active = next((r for r in rows if str(r[0]) == i), None)
    if active:
        rows.remove(active)
    else:
        rows.append([i, "0", "0", "0", "0"])
    p.set_value("overrides", rows)
    p.fields["overrides"].setFocus()


def _station(p):
    i = p.station.value()
    try:
        skipped = i in configuration._exclusions(p.value("exclude"))
    except ValueError:
        skipped = False
    adjusted = any(str(r[0]) == str(i) for r in p.value("overrides"))
    p.omit.setText("Restore" if skipped else "Exclude")
    p.adjust.setText("Reset" if adjusted else "Adjust")
    p.adjust.setEnabled(not skipped)
    key = p.station_keys[i - 1] if i <= len(p.station_keys) else ""
    suffix = f" · {key}" if isinstance(key, str) and key else ""
    p.station_hint.setText(
        f"Instance {i} of {len(p.station_keys)}{suffix}" if p.station_keys else ""
    )


def mount(p):
    axes = p.window.frame_options("axis")
    paths = [("", "Select curve")] + [
        (f["id"], f["name"])
        for f in p.part["features"]
        if (shape := p.d.active.shapes.get(f["id"])) is not None and shape.Edges and not shape.Faces
    ]
    p.seed_key = p.source_key = None
    p.station_keys = []
    p.field(
        "layout",
        "Linear",
        [
            ("Linear", "Linear / grid"),
            ("Circular", "Circular"),
            ("Reference", "Reference · hole axes"),
            ("Mirror", "Mirror · reuse"),
            *((k, k) for k in arrays.LAYOUTS[2:-2]),
        ],
    )
    p.sources = _sources(p)
    source = p.sources[0][0] if len(p.sources) == 1 else ""
    p.field("reference", source, [("", "Select hole feature or pattern"), *p.sources])
    p.field("origin", "", [("", "Select reference")], text="Seed station")
    p.field("mount", True, text="Seat seed on reference axis")
    p.field("local", "ABS.Z", ["ABS.Z"], text="Seat frame")
    p.field("reverse_axis", False, text="Reverse seat axis")
    p.field("height", 0, text="Seat offset")
    p.field("twist", 0, text="Seat angle")
    p.field("plane", "ABS.YZ", p.window.frame_options("plane"), text="Mirror plane")
    p.field("path", "", paths, text="Guide")
    p.field("axis", "ABS.X", axes)
    p.field("count", "2", text="Total instances")
    p.field("distribution", "Pitch", SPACING, text="Spacing")
    p.field("spacing", "10", text="Pitch")
    p.field("span", 100)
    p.field("sweep_angle", 180, text="Total angle")
    p.field("count2", 1, text="Rows")
    p.field("axis2", "ABS.Y", axes, text="Row axis")
    p.field("pitch2", 20, text="Row pitch")
    p.field("taper", 0, text="Taper angle")
    p.field("symmetric", False, text="Symmetric about seed")
    p.field("symmetric2", False, text="Symmetric rows")
    p.field("stagger", False, text="Stagger alternate rows by half a pitch")
    p.field("per_side", 1, text="Per side")
    p.field("rise", 10, text="Rise / turn")
    p.field("radial_pitch", 10, text="Growth / turn")
    p.field("orientation", "Follow", ORIENT)
    p.field("reverse", False, text="Reverse direction")
    p.field("exclude", "").setPlaceholderText("2, 4")
    p.station = QSpinBox()
    p.station.setRange(2, 1000)
    p.omit = button("Exclude", lambda: _skip(p))
    p.adjust = button("Adjust", lambda: _edit(p))
    p.instance_row = row(p.station, p.omit, p.adjust)
    p.form.addRow(p.instance_row)
    p.station_hint = label("")
    p.form.addRow(p.station_hint)
    p.field("overrides", [], text="Adjustments").setPlaceholderText(
        "Instance, X, Y, Z, angle\n3, 0, 0, 2, 30"
    )
    p.station.valueChanged.connect(lambda: _station(p))
    p.layout_help = label("")
    p.form.addRow(p.layout_help)


def read(p, r):
    if p.loaded == r["id"]:
        return
    opts = arrays.DEFAULTS | r.get("options", {})
    source = "/".join(opts["carrier"]) + "@" + opts["feature"] if opts["feature"] else ""
    values = {k: v for k, v in opts.items() if k in p.fields and k != "spacing"}
    p.seed_key = p.source_key = None
    _paths(p, r["seed"], source, opts["origin"], opts["local"])
    p.load(
        r["id"],
        dict(
            values,
            moving=r["seed"],
            name=r["name"],
            count=r["count"],
            spacing=r["spacing"],
            axis=r["axis"],
            reference=source,
            distribution=opts["spacing"],
            layout=r.get("layout") or ("Circular" if r["circular"] else "Linear"),
            exclude=", ".join(map(str, r["exclude"])),
        ),
    )


def prepare(p, r=None):
    v = p.value
    layout = v("layout")
    seed = v("moving")
    reference = layout == "Reference"
    linear = layout == "Linear"
    mirror = layout == "Mirror"
    along = layout == "Along Curve"
    axial = layout == "Axial"
    around = layout in ("Circular", "Helix", "Spiral", "Axial")
    repeated = not (reference or mirror)
    step = layout in ("Linear", "Along Curve") or around
    count2 = v("count2") if linear or axial else "1"
    grid = str(count2).strip() not in ("1", "1.0")
    dist = v("distribution")
    seat = reference and v("mount")
    fields = dict(
        reference=reference,
        origin=reference,
        mount=reference,
        local=seat,
        height=seat,
        twist=seat,
        reverse_axis=seat,
        plane=mirror,
        path=along,
        axis=repeated,
        count=repeated,
        distribution=step,
        spacing=step and dist == "Pitch",
        span=(linear or along) and dist == "Span",
        sweep_angle=around and dist == "Span",
        count2=linear or axial,
        axis2=grid and linear,
        pitch2=grid,
        taper=grid and axial,
        stagger=grid,
        symmetric=linear,
        symmetric2=grid,
        per_side=layout == "Polygon",
        rise=layout == "Helix",
        radial_pitch=layout == "Spiral",
        orientation=repeated and not linear,
        reverse=repeated and not linear,
        exclude=not mirror,
        overrides=not mirror,
    )
    for key, visible in fields.items():
        p.show_field(key, visible)
    for widget in (p.instance_row, p.station_hint):
        p.form.setRowVisible(widget, not mirror)
    p.form.labelForField(p.fields["count"]).setText(
        "Per ring"
        if axial
        else "Columns"
        if grid
        else "Sides"
        if layout == "Polygon"
        else "Total instances"
    )
    p.form.labelForField(p.fields["count2"]).setText("Rings" if axial else "Rows")
    p.form.labelForField(p.fields["pitch2"]).setText("Axial pitch" if axial else "Row pitch")
    p.form.labelForField(p.fields["spacing"]).setText("Angle step" if around else "Pitch")
    p.layout_help.setText(
        "Reflect the seed placement across a plane using the same part definition."
        if mirror
        else "Pick a hole group or pattern. Clear Seat seed to keep existing mates. Adjustments use each station's local X, Y, Z and angle about Z."
        if reference
        else "Ring 1 starts at the seed. Axial pitch measures along the axis. Positive taper increases the radius at positive heights."
        if axial
        else "Instance 1 is the seed. Adjustments shift a copy in work coordinates and rotate it about the pattern direction."
    )
    if reference:
        _paths(p, seed, v("reference"))
    _station(p)
    values = dict(
        axis=v("axis"),
        count=v("count"),
        spacing=v("spacing"),
        circular=around,
        exclude=v("exclude") if not mirror else "",
    )
    if v("name"):
        values["name"] = v("name")
    if reference and not v("reference"):
        raise ValueError("Select a feature with two or more named axes")
    opts = {k: v(k) for k in arrays.DEFAULTS if k in p.fields and fields.get(k) and k != "spacing"}
    opts.update(spacing=dist if step else "Pitch", count2=count2)
    if reference:
        carrier, _, feature = v("reference").partition("@")
        opts.update(carrier=carrier, feature=feature)
    if (
        r
        and r.get("layout")
        or layout not in ("Linear", "Circular")
        or grid
        or any(str(value) != str(arrays.DEFAULTS[k]) for k, value in opts.items())
    ):
        values.update(layout=layout, options=arrays.DEFAULTS | opts)
    if r:
        return configuration.edit_pattern(p.d, r["id"], **values)
    return configuration.pattern(p.d, seed, **values)


def summary(p, change):
    import json

    part = json.loads(change.design)[p.d.target]
    pattern = configuration.find_pattern(part, change.uid)
    poses = change.model.parts[p.d.target].poses
    keys = pattern.get("order")
    if not keys:
        count = int(change.result.quantities.read(pattern["count"], None))
        keys = list(range(1, count + 1))
    p.station_keys = keys
    p.station.setMaximum(len(keys))
    _station(p)
    count = sum(k in poses for k in (pattern["seed"], *pattern["members"]))
    return f"{count} active of {len(keys)} stations · one shared definition"


def take(p, uid):
    path, sep, feature = uid.partition("@")
    if sep:
        feature = feature.partition(":")[0]
        if p.d.work:
            path = path.removeprefix(p.d.work + "/")
    else:
        feature = uid.partition(":")[0]
        path = ""
    if p.value("layout") == "Along Curve" and p.set_value("path", feature):
        return True
    if p.value("layout") == "Reference" and p.active != "moving":
        if p.set_value("reference", path + "@" + feature):
            return True
        if sep:
            choices = [key for key, _ in p.sources if key.partition("@")[0] == path]
            if choices:
                p.invalid(ValueError("Choose the reference feature in the list"))
                return True
    return False
