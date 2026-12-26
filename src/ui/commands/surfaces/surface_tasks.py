"""Surface controls shared by the standard part editor and its native history."""

from math import acos, degrees
from FreeCAD import Vector
import Part
from PySide6.QtCore import QPointF

from core.cad_values import bounds, center, point
from core.frames import ABS
from core.units import UNITS
from modeling.fields import DEFAULTS
from modeling.surface.patches import _straight_boundary, _pair
from modeling.picks import boundaries
from modeling.sections import Inputs
from modeling.surfaces import free_edges
from modeling.surface.surface_options import EXTRAS, OPERATIONS as OPERATIONS
from ui.editor import button, row, label
from ui.selection.selections import ObjectList


def split(p):
    standard = DEFAULTS[p.kind]
    p.surface_opt = {}
    for key in list(p.args):
        if key not in standard or (p.kind == "combine_sheets" and key != "tools"):
            p.surface_opt[key] = p.args.pop(key)
    p.picking_regions = False
    if p.kind == "trim_sheet" and not p.uid and p.args["tool"] == p.args["target"]:
        p.args["tool"] = next((k for k, _ in p.options("tool") if k and k != p.args["target"]), "")
    if p.kind == "mid_surface" and p.surface_opt.get("method") in ("Automatic", "From face"):
        p.args["base"] = ""


def _arm_regions(p):
    p.picking_regions = True
    w = p.window
    w.set_filter("face")
    w.display()
    # On a re-edit the original bodies have usually been consumed by this feature.
    # Show only the missing work-part inputs alongside the existing scene.
    entries = [item for key, item in w.scene_ids.items() if key != p.uid]
    for uid in _owners(p):
        if uid and uid in p.d.active.shapes and uid not in w.scene_ids:
            entries.append(
                dict(
                    id=uid,
                    shape=p.d.active.shapes[uid],
                    frame=ABS,
                    color=(0.58, 0.73, 0.82),
                    preview=False,
                    context=False,
                    path=p.d.work,
                    feature=uid,
                )
            )
    w.view.scene.set_items(entries)
    w.view.update()
    w.prompt.setText("Pick inside a sheet region, clear of boundaries")


def _owners(p):
    return p.value("tools") if p.kind == "combine_sheets" else [p.value("target")]


def mount(p):
    op = p.kind

    def add(key, text=None, choices=None):
        default = op == "trim_extend" if key == "combine" else EXTRAS[key]
        return p.field(key, p.surface_opt.get(key, default), choices, text=text)

    if op == "mid_surface":
        add("method", "Wall method", ("Pair", "Automatic", "From face"))
        add("ratio", "From first (%)")
        add("reverse", "Reverse offset")
        p.form.addRow(
            label(
                "Automatic finds one opposing wall. From face uses the thickness you enter, measured inward unless reversed."
            )
        )
        return
    if op == "sew":
        p.fields["output"].addItem("Automatic", "Automatic")
        p.set_value("output", p.args["output"])
        add("repair_gaps", "Repair gaps within tolerance")
        p.form.addRow(
            label(
                "Gap repair can move matching boundaries. Automatic creates a solid only if all seams close."
            )
        )
    if op == "trim_sheet":
        tools = p.surface_opt.get("tools", [])
        collector = ObjectList(p.options("tools"), tools)
        p.field("tools", tools, widget=collector, text="More cutters")
        p.form.addRow(button("Pick more cutters", lambda: p.arm_list("tools")))
        add("projection", "Curve direction", ("Normal", "Along axis", "On sheet"))
        add("axis", "Projection axis", p.options("axis"))
        add("retain_tool", "Keep cutting tools")
        add("separate", "Allow separate regions")
    if op in ("trim_sheet", "combine_sheets"):
        add("action", "Regions", ("Keep", "Discard", "All"))
        add("regions", "Region points")
        p.pick_regions = button("Pick region", lambda: _arm_regions(p))
        p.region_buttons = row(p.pick_regions, button("Clear", lambda: p.set_value("regions", [])))
        p.form.addRow(p.region_buttons)
        add("tolerance", "Tolerance")
        p.form.addRow(
            label(
                "Pick one point per retained or discarded region. Use All to keep every piece. A point on a dividing edge is ambiguous."
            )
        )
    if op == "trim_extend":
        add("mode", "Construction", ("Corner", "Target only", "By distance"))
        add("distance", "Signed travel")
        add("limit_offset", "Plane offset")
        add("combine", "Combine at corner")
        add("retain_tool", "Keep tool")
        p.form.addRow(
            label(
                "Corner adjusts both sheets. Target only uses the extended plane of the tool. For a signed distance, pick one target edge and use a negative value to trim."
            )
        )
    if op in ("extend_sheet", "extend_surface"):
        add("extension_output", "Result", ("Joined", "Strip only"))
        if op == "extend_sheet":
            add("limit_offset", "Plane offset")
    if op == "match_edge":
        add("swap", "Move the tool instead")
        add("limit_movement", "Limit sampled edge gap")
        add("max_extension", "Maximum gap")
        add("combine", "Sew matched faces")
        add("tolerance")
    if op in ("sew", "combine_sheets", "extend_sheet"):
        add("merge_faces", "Merge compatible faces")
    add("keep_inputs", "Keep input bodies")


def take(p, uid):
    if p.kind == "trim_extend" and p.value("mode") == "By distance" and ":Edge" in uid:
        # Only one edge is needed. The generic ordered two-edge collector
        # will route the next pick to the target after clearing the old one.
        p.fields["edges"].clear()
    return False


def arguments(p, args):
    op = p.kind

    def field(key, visible=True):
        p.show_field(key, visible)
        if visible:
            args[key] = p.value(key)
        else:
            args.pop(key, None)

    if op == "mid_surface":
        field("method")
        field("ratio")
        pair = args["method"] == "Pair"
        single = args["method"] == "From face"
        field("base", pair)
        field("face2", pair)
        field("reverse", single)
        field("override_thickness", not single)
        field("thickness", single or args.get("override_thickness", False))
        return args

    field("keep_inputs")
    if op == "sew":
        field("repair_gaps")
    if op == "trim_sheet":
        field("tools")
        field("projection")
        field("axis", args["projection"] == "Along axis")
        field("separate")
        field("retain_tool", not args["keep_inputs"])
    if op in ("trim_sheet", "combine_sheets"):
        field("action")
        pick = args["action"] != "All"
        field("regions", pick)
        p.form.setRowVisible(p.region_buttons, pick)
        if not pick:
            p.picking_regions = False
        field("tolerance")
        if op == "trim_sheet":
            field("keep_point", pick and not args.get("regions"))
    if op == "trim_extend":
        field("mode")
        numeric = args["mode"] == "By distance"
        corner = args["mode"] == "Corner"
        field("tool", not numeric)
        field("max_extension", not numeric)
        field("distance", numeric)
        field("limit_offset", args["mode"] == "Target only")
        field("combine", corner)
        field("retain_tool", corner and not args["keep_inputs"])
    if op in ("extend_sheet", "extend_surface"):
        field("extension_output")
        if op == "extend_sheet":
            field("limit_offset", bool(args["end_plane"]))
            field("distance", not args["end_plane"])
    if op == "match_edge":
        field("swap")
        field("limit_movement")
        field("max_extension", args["limit_movement"])
        field("combine")
        field("tolerance", args["combine"])
    if op in ("sew", "combine_sheets", "extend_sheet"):
        field("merge_faces")
    return args


def place(p, pos):
    if not getattr(p, "picking_regions", False):
        return False
    v = p.window.view
    try:
        hits = []
        direction = Vector(*v.camera.z)
        for uid in _owners(p):
            if uid not in p.d.active.shapes:
                raise ValueError("Choose a sheet before picking a region")
            sheet = p.d.active.shapes[uid]
            bb = bounds(sheet)
            middle = center(bb)
            d = QPointF(pos) - v.project(tuple(middle))
            base = middle + Vector(*v.camera.vector((d.x() / v.scale, -d.y() / v.scale, 0)))
            span = direction * (bb.DiagonalLength + 1)
            section = sheet.section(Part.makeLine(base - span, base + span))
            if not section.Edges:
                hits.extend(point(a) for a in section.Vertexes)
        if not hits:
            raise ValueError("Pick inside one of the selected sheet faces")
        xyz = max(hits, key=direction.dot)
        p.picking_regions = False
        p.set_value("regions", p.value("regions") + [[f"{n:.15g} mm" for n in xyz]])
        p.window.prompt.setText("Pick more regions or review the result")
    except (ValueError, RuntimeError, Part.OCCError) as exc:
        p.window.prompt.setText(str(exc))
    return True


def dimensions(p, args, dims, v, model, uid, q):
    if p.kind not in ("extend_sheet", "trim_extend") or "distance" not in args:
        return
    target = model.shapes[args["target"]]
    selected = boundaries(target, args.get("edges", []), q) or free_edges(target)
    if not selected:
        return
    a, b, d = _straight_boundary(target, selected[0])
    origin = (a + b) * 0.5
    end = origin + d * q.read(args["distance"], "length")
    dims["distance"] = (tuple(origin), tuple(end), 50, -38)


def _residual(model, args, q, result):
    target, tool = (model.shapes[args[k]] for k in ("target", "tool"))
    a, b = _pair(target, tool, Inputs(args, q))
    if args.get("swap"):
        tool, b = target, a
    ref = tool.Faces[0]
    # The centroid of a curved support usually lies off that face. Use a
    # parameter midpoint on the rectangular support to identify the moving side.
    u0, u1, v0, v1 = ref.ParameterRange
    interior = Part.Vertex(ref.valueAt((u0 + u1) / 2, (v0 + v1) / 2))
    face = max(result.Faces, key=lambda f: f.distToShape(interior)[0])
    gap = angle = 0
    for point_on_edge in b.discretize(Number=17):
        gap = max(gap, face.distToShape(Part.Vertex(point_on_edge))[0])
        x = face.normalAt(*face.Surface.parameter(point_on_edge))
        y = ref.normalAt(*ref.Surface.parameter(point_on_edge))
        angle = max(angle, degrees(acos(min(1, abs(x.dot(y))))))
    return f"Sampled gap {gap:.3g} mm · tangent error {angle:.3g}°"


def status(p, c):
    built = c.model.parts[p.d.target]
    result = built.shapes[c.uid]
    u = p.d.units
    scale = UNITS[u][0]
    if p.kind == "match_edge":
        return _residual(built, p.proposed, c.result.quantities, result)
    if result.Solids:
        return f"Closed solid · {result.Volume / scale**3:.7g} {u}³"
    faces, edges = len(result.Faces), len(free_edges(result))
    face_count = "1 face" if faces == 1 else f"{faces} faces"
    edge_count = "1 free edge" if edges == 1 else f"{edges} free edges"
    return f"{face_count} · {edge_count} · {result.Area / scale**2:.7g} {u}²"
