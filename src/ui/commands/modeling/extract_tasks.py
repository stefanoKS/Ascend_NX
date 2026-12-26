"""Selections for associative and independent body, face and edge extraction."""

from PySide6.QtCore import QSignalBlocker,QTimer
from core.geometry_datums import choices, face_token
from core.units import UNITS
from detailing.extraction import GROW, OPTIONS, SURFACES, TYPES, mode
from ui.editor import button, combo, label, row
from ui.selection.selections import ObjectList
from ui.selection.intent_bar import SelectRow
from ui.selection.selection_art import decorate_rules


class _FacePicks(ObjectList):
    def __init__(self, panel, key, opts, values):
        self.panel, self.key = panel, key
        self.staged = None
        super().__init__(opts, values)

    def validate_order(self, order, rule, angle):
        self.panel.collector.validate_order(self.key, order, rule)
        if self.key == "face" and rule and rule != self.panel.value("extract"):
            # The dialog applies the rule before writing its checked names.
            # Validate that pair once, without retesting the old seed.
            self.staged = rule, tuple(order)

    def add(self, uid):
        # The expanded row and the scene use the same source and stop rules.
        if self.key == "boundary_faces" and not self.signalsBlocked():
            try:
                self.validate_order([*self.value(), uid], None, None)
            except (ValueError, RuntimeError, KeyError) as exc:
                self.panel.window.prompt.setText(str(exc))
                return False
        return super().add(uid)


def defaults(p, preset):
    method = mode(p.args)
    if not p.uid:
        if preset in TYPES:
            method = preset
        elif ":Edge" in p.window.view.selected:
            method = "Edges"
    p.extraction = OPTIONS | p.args | dict(extract=method)
    p.args = {"target": p.args["target"]}
    p.last_extract = None


def options(p):
    body = p.d.active.shapes.get(p.value("target"))
    if body is None:
        return []
    from direct.seeds import face_options

    out = choices(body)
    # Support legacy analytic seeds when a single cylinder has a unique surface token.
    for key in ("face", "boundary_faces"):
        for item in p.extraction.get(key, []):
            if item not in dict(out):
                old = dict(face_options(body, "extract_geometry"))
                if item in old:
                    out.append((item, old[item]))
    return out


def arm(p, key):
    p.arm_face()
    p.active = key
    if getattr(p, "collector", None):
        p.collector.preview(False)
    p.window.prompt.setText(
        "Pick stopping faces on the source"
        if key == "boundary_faces"
        else "Pick source faces in order"
    )


def _mirror(p):
    if p.window.editor is not p or p.uid:
        return
    source = p.value("target")
    w = p.window
    w.cancel()
    if source in w.doc.active.shapes:
        w.select(source)
    w.command("mirror/Bodies")


def mount(p):
    from ui.selection import face_region_pick
    from ui.selection.collectors import EDGES
    data = p.extraction
    p.setFixedWidth(363)
    captions = {"Faces": "Face", "Region": "Region of Faces", "Edges": "Composite Curve",
                "Adjacent faces": "Face and Adjacent Faces", "Adjacent only": "Adjacent Faces",
                "All faces": "Body Faces"}
    entries = [(key, captions.get(key, key.title())) for key in TYPES]
    selector = combo(entries,data["extract"])
    if not p.uid:
        selector.addItem("Mirror Body","mirror/Bodies")
        def choose(_):
            if selector.currentData()=="mirror/Bodies":
                # Leave the original type valid while the new command is queued.
                with QSignalBlocker(selector):
                    selector.setCurrentIndex(selector.findData(p.last_extract or data["extract"]))
                QTimer.singleShot(0,p,lambda:_mirror(p))
        selector.currentIndexChanged.connect(choose)
    decorate_rules(selector,p.window.tabs.dark,family="extract")
    p.field("extract",data["extract"],widget=selector,text="Type")
    p.extract_hint = label("")
    p.form.addRow(p.extract_hint)
    opts = options(p)
    for key, text in (("face", "Select Face"), ("boundary_faces", "Boundary Faces")):
        step = SelectRow(p, key, text, lambda checked=False, k=key: arm(p,k))
        if key == "face":
            p.source_step, p.seed_button = step, step.select
        else:
            p.boundary_step, p.stop_button = step, step.select
        p.form.addRow(step)
        picks = _FacePicks(p, key, opts, data[key])
        step.ordered_box = picks
        picks.list.setFixedHeight(51)
        p.field(key, data[key], widget=picks, text=text)
    face_region_pick.mount(p)
    p.field("cross_inner", data["cross_inner"], text="Traverse interior edges")
    p.field("angle_tolerance", data["angle_tolerance"], text="Angle tolerance")
    p.field("surface_type", data["surface_type"], SURFACES, text="Surface")
    p.field("fill_holes", data["fill_holes"], text="Delete holes in planar faces")
    p.field("reverse_faces", data["reverse_faces"], text="Reverse face normals")
    p.field("join_faces", data["join_faces"], text="Join adjacent faces")
    p.edge_step = SelectRow(p, "edges", "Select Curve", p.arm_edges)
    p.form.addRow(p.edge_step)
    p.field("edges", data["edges"])
    p.edge_rule = combo(EDGES)
    p.extract_edges = row(label("Curve Rule"), p.edge_rule)
    p.form.addRow(p.extract_edges)
    p.field("associative", True, text="Associative").setEnabled(not p.uid)
    p.field("hide_original", data["hide_original"], text="Hide original body")


def take(p, uid):
    from ui.selection import face_region_pick
    if face_region_pick.take(p,uid):
        return True
    owner, _, detail = uid.partition(":")
    if detail.startswith("Edge"):
        p.set_value("extract", "Edges")
        return False
    if not detail.startswith("Face"):
        return False
    try:
        if owner not in p.d.active.shapes or not p.set_value("target", owner):
            raise ValueError("Choose a face on a valid source")
        method = p.value("extract")
        if method in ("Body", "All faces"):
            return True
        if method == "Edges":
            p.set_value("extract", "Faces")
        key = (
            "boundary_faces"
            if method in ("Region", "Tangent faces") and p.active == "boundary_faces"
            else "face"
        )
        mark = face_token(p.d.active.shapes[owner], detail)
        if key == "face" and method == "Region":
            p.set_value("face", [mark])
            arm(p, "boundary_faces")
        elif method=="Region boundary faces":
            p.set_value("face",[mark])
            face_region_pick.arm(p,"tools")
        elif not p.fields[key].add(mark):
            raise ValueError("Choose another face from this source")
    except (ValueError, RuntimeError, IndexError) as exc:
        p.window.prompt.setText(str(exc))
    return True


def arguments(p):
    from ui.selection import face_region_pick
    target = p.value("target")
    if target != p.face_owner:
        p.face_owner = target
        opts = options(p)
        for key in ("face", "boundary_faces"):
            with QSignalBlocker(p.fields[key]):
                p.fields[key].replace_options(opts)
        with QSignalBlocker(p.fields["edges"]):
            p.fields["edges"].clear()
    method = p.value("extract")
    faces = method not in ("Body", "Edges")
    seeds = faces and method != "All faces"
    edges = method == "Edges"
    visible = {
        "face": seeds,
        "boundary_faces": method in ("Region", "Tangent faces"),
        "cross_inner": method in GROW,
        "angle_tolerance": method == "Tangent faces",
        "surface_type": faces,
        "fill_holes": faces and method!="Region boundary faces",
        "join_faces": faces and method!="Region boundary faces",
        "reverse_faces": faces,
        "edges": edges,
    }
    for key, show in visible.items():
        p.show_field(key, show)
    p.source_step.setVisible(seeds)
    p.boundary_step.setVisible(visible["boundary_faces"])
    p.edge_step.setVisible(edges)
    p.extract_edges.setVisible(edges)
    p.show_dims.hide()
    if p.last_extract != method:
        if p.last_extract == "Edges":
            p.collector.reset_chain()
        p.active = "face" if seeds else "edges" if edges else "target"
        if method == "Region" and len(p.value("face")) == 1 and not p.value("boundary_faces"):
            p.active = "boundary_faces"
        face_pick = seeds or edges and p.collector.needs_face()
        p.window.set_filter("face" if face_pick else "edge" if edges else "all")
        p.last_extract = method
    hint = {
        "Body": "Copy the whole source as one result.",
        "Faces": "Choose one or more individual faces.",
        "Adjacent faces": "Include the faces one shared edge away from your selection.",
        "Adjacent only": "Include immediate neighbors and leave out the picked faces.",
        "Connected faces": "Follow shared edges throughout the connected component.",
        "Coaxial faces": "Collect faces on the same axis, including cones and toroids.",
        "Coplanar faces": "Find faces on the same plane, including separate patches.",
        "Parallel faces": "Include parallel planes in both normal directions.",
        "Equal radius": "Select cylinders or spheres with the same radius.",
        "Same surface type": "Match the exact geometric surface type of each pick.",
        "Tangent faces": "Follow smooth transitions within the angle tolerance.",
        "Face chain": "Pick adjoining faces in order. Use the arrows to reorder.",
        "Region": "Pick one seed, then the stopping faces. Boundaries stay out of the result.",
        "Region boundary faces": "Select a face, add boundary curves, then pick inside the required area.",
        "All faces": "Extract every face as a sheet, including interior walls.",
        "Edges": "Choose a curve rule and select edges on the source.",
    }[method]
    if not p.value("associative"):
        hint += " The result will be an independent snapshot."
    p.extract_hint.setText(hint)
    return dict(
        target=target,
        extract=method,
        associative=p.value("associative"),
        hide_original=p.value("hide_original"),
        **face_region_pick.arguments(p,method=="Region boundary faces"),
        **{key: p.value(key) for key, show in visible.items() if show},
    )


def status(p, change):
    shape = change.model.parts[p.d.target].shapes[change.uid]
    units = p.d.units
    scale = UNITS[units][0]
    if shape.Solids:
        measure = f"{len(shape.Solids)} solid{'s' if len(shape.Solids)!=1 else ''} · {shape.Volume / scale**3:.7g} {units}³"
    elif shape.Faces:
        measure = f"{len(shape.Faces)} face{'s' if len(shape.Faces)!=1 else ''} · {shape.Area / scale**2:.7g} {units}²"
    else:
        measure = f"{len(shape.Edges)} edge{'s' if len(shape.Edges)!=1 else ''} · {shape.Length / scale:.7g} {units}"
    return measure + (" · Associative" if p.value("associative") else " · Independent")
