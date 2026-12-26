"""Point Set tools with view selection and grouped point sources for hole placement."""

from core.geometry_datums import edge_token, face_token, choices
from core.units import UNITS
from modeling.curve.point_sets import MODES, CURVE, SPLINE, FACE, INTERSECT
from ui.editor import button, label, row
from ui.selection.selections import ObjectList


LABELS = {
    "distribution": "Method",
    "guide": "Curve",
    "source": "Object",
    "second": "Intersect with",
    "begin_pct": "Start %",
    "finish_pct": "End %",
    "include_end": "Include remaining endpoint",
    "u_min": "From U %",
    "u_max": "To U %",
    "v_min": "From V %",
    "v_max": "To V %",
    "count_u": "U count",
    "count_v": "V count",
    "uv_percentages": "U, V %",
    "position": "Corner 1",
    "end_ref": "Corner 2",
    "points": "XYZ rows",
    "diagonal": "Use diagonal point references",
    "skip_outside": "Omit points outside trimmed faces",
    "associative": "Associative points",
    "percentages": "Stations %",
    "stations": "Lengths",
    "reverse": "Reverse path",
    "spacing": "Step",
}
METHOD_LABEL = {
    FACE[0]: "Face grid",
    FACE[1]: "Face U, V percentages",
    SPLINE[0]: "Spline defining points",
    SPLINE[1]: "Spline knots",
    SPLINE[2]: "Spline poles",
    CURVE[7]: "Given lengths",
}


def options(p, key):
    if key == "distribution":
        return [(k, METHOD_LABEL.get(k, k)) for k in MODES]
    if key in ("source", "second", "guide"):
        out = [("", "Select a source")]
        for uid in reversed(p.eligible):
            s = p.d.active.shapes.get(uid)
            if s is not None and s.Edges:
                out.append((uid, p.entries[uid]["name"]))
        return out
    return None


def split(p):
    old = p.args
    p.fixed_points = old.pop("fixed_points", None)
    p.pick_token = old.pop("guide_key", "")
    p.prior_guide = old.get("guide", "")
    p.extra_guides = old.pop("guides", [])
    p.input_points = old.pop("point_refs", [])
    token = old.pop("face", "")
    p.point_faces = old.pop("faces", []) or ([token] if token else [])
    if not p.uid:
        uid, _, detail = p.window.view.selected.partition(":")
        eligible = [k for k, _ in options(p, "guide") if k]
        if uid not in eligible:
            uid = ""
        shapes = p.d.active.shapes
        curves = [k for k in eligible if not shapes[k].Faces]
        solids = [k for k in eligible if shapes[k].Faces]
        old["guide"] = uid if uid in curves else next(iter(curves), "")
        old["source"] = uid or next(iter(solids + curves), "")
        old["second"] = next((k for k in eligible if k != old["source"]), "")
        if uid and detail.startswith("Edge"):
            p.prior_guide = old["guide"] = uid
            p.pick_token = edge_token(shapes[uid], detail, follow_rim=True)
        elif uid and detail.startswith("Face"):
            old["distribution"] = FACE[0]
            p.point_faces = [face_token(shapes[uid], detail)]
        elif uid in curves:
            p.extra_guides = [k for k in p.window.selected_ids() if k in curves and k != uid]
    p.point_owner = old.get("source", "")
    data = dict(
        distribution=CURVE[0],
        guide="",
        source="",
        second="",
        plane="ABS.XY",
        count=5,
        ratio=1.5,
        spacing=5,
        include_end=False,
        tolerance=0.1,
        begin_pct=0,
        finish_pct=100,
        reverse=False,
        percentages=[[0], [25], [50], [75], [100]],
        stations=[[0], [5], [10]],
        points=[],
        count_u=5,
        count_v=4,
        diagonal=False,
        u_min=0,
        u_max=100,
        v_min=0,
        v_max=100,
        position="",
        end_ref="",
        uv_percentages=[[25, 25], [75, 75]],
        skip_outside=True,
        associative=p.fixed_points is None,
    )
    data.update(old)
    for key in ("percentages", "stations"):
        data[key] = [r if isinstance(r, (list, tuple)) else [r] for r in data[key]]
    p.args = data


def _faces(p, uid):
    s = p.d.active.shapes.get(uid)
    return [] if s is None else choices(s)


def mount(p):
    curves = [
        (k, title) for k, title in options(p, "guide") if k and not p.d.active.shapes[k].Faces
    ]
    p.field("guides", p.extra_guides, widget=ObjectList(curves, p.extra_guides), text="More curves")
    p.field(
        "faces",
        p.point_faces,
        widget=ObjectList(_faces(p, p.point_owner), p.point_faces),
        text="Faces",
    )
    pts = p.window.frame_options("point", p.uid)
    p.field("point_refs", p.input_points, widget=ObjectList(pts, p.input_points), text="Project")
    p.add_guides = button("More curves", lambda: arm(p, "guides"))
    p.picks = row(button("Pick edge", lambda: arm(p, "edge")), p.add_guides)
    p.add_face = button("Pick faces", lambda: arm(p, "faces"))
    p.add_points = button("Pick points to project", lambda: arm(p, "point_refs"))
    p.form.insertRow(3, p.picks)
    p.form.insertRow(4, p.add_face)
    p.form.addRow(p.add_points)
    p.point_note = label("")
    p.form.addRow(p.point_note)
    p.fields["points"].setPlaceholderText("Enter X, Y, Z or pick point references")
    p.fields["uv_percentages"].setPlaceholderText("Enter U, V per line as percentages")
    p.fields["percentages"].setPlaceholderText("Enter a percentage per line")
    p.fields["stations"].setPlaceholderText("Enter one distance per line")


def arm(p, key):
    p.active = key
    p.window.set_filter({"edge": "edge", "faces": "face"}.get(key, "all"))
    p.window.prompt.setText(
        {
            "edge": "Choose one edge on the source",
            "faces": "Pick faces on a single input",
            "point_refs": "Choose the points to project",
            "guides": "Select additional curves",
        }[key]
    )


def take(p, uid):
    mode = p.value("distribution")
    body, _, sub = uid.partition(":")
    try:
        if mode in FACE:
            key = p.active if p.active == "end_ref" else "position"
            if p.value("diagonal") and p.set_value(key, uid):
                if key == "position":
                    p.active = "end_ref"
                return True
            if not p.set_value("source", body):
                raise ValueError("Choose a source face")
            if sub.startswith("Face"):
                p.fields["faces"].add(face_token(p.d.active.shapes[body], sub))
        elif mode in INTERSECT:
            if mode == INTERSECT[1] and p.set_value("plane", uid):
                return True
            key = "second" if p.active == "second" and mode == INTERSECT[0] else "source"
            if p.set_value(key, body):
                p.active = "second"
        elif mode in CURVE + SPLINE:
            if mode == CURVE[6] and uid in p.fields["point_refs"].options:
                p.fields["point_refs"].add(uid)
                return True
            if p.active == "guides":
                p.fields["guides"].add(body)
                return True
            if body not in p.eligible or body not in p.d.active.shapes:
                raise ValueError("Choose a curve in the work part")
            token = (
                edge_token(p.d.active.shapes[body], sub, follow_rim=True)
                if sub.startswith("Edge")
                else ""
            )
            p.prior_guide = body
            p.pick_token = token
            p.set_value("guide", body)
            p.input_changed()
    except (ValueError, RuntimeError) as exc:
        p.window.prompt.setText(str(exc))
    return True


def arguments(p, a):
    mode = a["distribution"]
    active = {"associative", "distribution"}
    fixed = p.fixed_points is not None and not a["associative"]
    note = ""
    if fixed:
        active = {"associative"}
        note = "Fixed XYZ positions. Turn on associativity to select new inputs."
    elif mode in CURVE + SPLINE:
        active.add("guide")
        if p.value("guides") or any(k != a["guide"] for k in p.fields["guides"].options):
            active.add("guides")
        if a["guide"] != p.prior_guide:
            p.prior_guide = a["guide"]
            p.pick_token = ""
        if mode in CURVE[:5]:
            active.update(("begin_pct", "finish_pct"))
        if mode != CURVE[6]:
            active.add("reverse")
        if mode in CURVE[:3]:
            active.add("count")
        if mode == CURVE[2]:
            active.add("ratio")
            note = "Ratio multiplies each successive gap."
        if mode == CURVE[3]:
            active.update(("spacing", "include_end"))
            note = "The final gap may be shorter if the remaining endpoint is included."
        if mode == CURVE[4]:
            active.add("tolerance")
            note = "Refinement limits chord deviation within each edge."
        if mode == CURVE[5]:
            active.add("percentages")
        if mode == CURVE[7]:
            active.add("stations")
        if mode == CURVE[6]:
            active.update(("points", "point_refs"))
            note = "Nearest point on the curve. Typed positions use absolute part coordinates."
        if p.pick_token:
            note = "Using one selected edge. " + note
    elif mode in FACE:
        active.update(("source", "faces"))
        if a["source"] != p.point_owner:
            p.point_owner = a["source"]
            p.fields["faces"].replace_options(_faces(p, p.point_owner))
        if mode == FACE[0]:
            active.update(("count_u", "count_v", "diagonal", "skip_outside"))
            active.update(
                ("position", "end_ref") if a["diagonal"] else ("u_min", "u_max", "v_min", "v_max")
            )
            note = "Even spacing in UV. Closed seams and shared points are counted once."
        if mode == FACE[1]:
            active.add("uv_percentages")
    elif mode in INTERSECT:
        active.update(("source", "second" if mode == INTERSECT[0] else "plane"))
        note = "Only isolated intersections on the selected geometry are supported."
    for key in (*a, "guides", "faces", "point_refs"):
        p.show_field(key, key in active)
    p.picks.setVisible("guide" in active)
    p.add_guides.setVisible("guides" in active)
    p.add_face.setVisible("faces" in active)
    p.add_points.setVisible("point_refs" in active)
    p.point_note.setText(note)
    p.point_note.setVisible(bool(note))
    if fixed:
        return dict(fixed_points=p.fixed_points)
    args = {k: v for k, v in a.items() if k in active}
    if a["associative"]:
        args.pop("associative")
    for key in ("faces", "guides", "point_refs"):
        if key in active and p.value(key):
            args[key] = p.value(key)
    if "guide" in active and p.pick_token:
        args["guide_key"] = p.pick_token
    return args


def dimensions(p, a, dims, model, uid):
    vertices = model.shapes[uid].Vertexes
    if not vertices:
        return
    start = tuple(vertices[0].Point)
    next_point = tuple(vertices[min(1, len(vertices) - 1)].Point)
    end = tuple(vertices[-1].Point)
    for k, off in (
        ("spacing", (0, -55)),
        ("count_u", (-95, -15)),
        ("count_v", (80, 53)),
        ("tolerance", (80, 15)),
    ):
        if k in a:
            dims[k] = (start, next_point if k == "spacing" else end, *off)


def status(p, c):
    data = c.model.parts[p.d.target]
    shape = data.shapes[c.uid]
    count = len(shape.Vertexes)
    a = p.proposed
    if a.get("distribution") == CURVE[3] and not a.get("guides") and not a.get("guide_key"):
        q = c.result.quantities
        length = (
            data.shapes[a["guide"]].Length
            * (q.read(a["finish_pct"], None) - q.read(a["begin_pct"], None))
            / 100
        )
        step = q.read(a["spacing"], "length")
        rest = length % step
        if abs(rest - step) < 1e-7:
            rest = 0
        return f"{count} points   ·   remainder {rest / UNITS[p.d.units][0]:.6g} {p.d.units}"
    return f"{count} points   ·   " + (
        "Fixed" if "fixed_points" in a or a.get("associative") is False else "Associative"
    )
