"""Directed base strings for the existing Law Extension dialog."""

from PySide6.QtCore import QEvent, QLineF, QPointF, QSignalBlocker, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from core.geometry_datums import face_by_token, face_token
from core.units import UNITS
from modeling.curve.path_selection import tangent_limit
from modeling.curves import parameter
from modeling.detail.edge_selections import midpoint
from modeling.kernel import build
from modeling.picks import boundaries, side_token
from modeling.surface.law_base import RULES, collection, name_of, resolve_base
from ui.selection.collectors import EDGES, PICK_ERRORS
from ui.selection.input_geometry import restore_inputs
from ui.selection.pick_controls import current
from .surface_picks import SurfacePicks


class _BaseOverlay(QWidget):
    """Keep the picked rim visible over coincident edges of the fitted sheet."""

    def __init__(self, panel):
        super().__init__(panel.window.view)
        self.panel = panel
        self.setObjectName("lawBaseOverlay")
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.points = ()
        panel.window.view.changed.connect(self.place)
        panel.window.intent.installEventFilter(self)
        panel.destroyed.connect(self.deleteLater)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Hide:
            self.hide()
        return False

    def show_edge(self, edge):
        self.points = tuple(tuple(edge.valueAt(parameter(edge, t * edge.Length)))
                            for t in (.24, .26)) if edge is not None else ()
        self.place()

    def place(self):
        if not current(self.panel) or self.panel.window.intent.isHidden():
            self.hide()
            return
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.update()

    def paintEvent(self, event):
        if not current(self.panel):
            return
        view = self.parentWidget()
        colors = {"seed": "#f75204", "related": "#f09208", "candidate": "#0097d3"}
        marked = {(owner, index): colors[role] for owner, role, _, ids in self.marks
                  for index in ids if role in colors}
        if not marked:
            return
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.Antialiasing)
            # Use the same clipped segments as hit testing. Never use preview
            # edge numbers to identify the original model.
            owners = {owner for owner, _ in marked}
            for item, pixels in view.scene.pick_geometry(view):
                if item.uid not in owners:
                    continue
                lines = {}
                for (a, b), index in zip(item.mesh.segments, item.mesh.edges):
                    color = marked.get((item.uid, index))
                    if color:
                        lines.setdefault(color, []).append(QLineF(*pixels[a, :2], *pixels[b, :2]))
                for color, edges in lines.items():
                    painter.setPen(QPen(QColor(color), 3.3, Qt.SolidLine, Qt.RoundCap))
                    painter.drawLines(edges)
            if not self.points:
                return
            line = QLineF(*(view.project(point) for point in self.points))
            if line.length() < 1e-4:
                return
            painter.translate(line.center())
            painter.rotate(-line.angle())
            painter.setBrush(QColor("#005677"))
            painter.setPen(QPen(QColor("#ffffff"), 1.5))
            painter.drawPolygon(QPolygonF([QPointF(-8, -6), QPointF(9, 0),
                                           QPointF(-8, 6), QPointF(-4, 0)]))


class LawPicks(SurfacePicks):
    """The path, preview and native replay use the same exact edge resolver."""

    def __init__(self, p):
        previous = list(p.law_options.get("base_collections", ()))
        with QSignalBlocker(p.edge_rule):
            p.edge_rule.clear()
            for key, label in EDGES:
                if key in RULES:
                    p.edge_rule.addItem(label, key)
            if previous:
                p.edge_rule.setCurrentIndex(p.edge_rule.findData(previous[-1]["rule"]))
        super().__init__(p)
        self.face = self.first = ""
        self.backwards = self.boundary_only = False
        self.path = None
        self.overlay = _BaseOverlay(p)
        self.overlay.marks = ()
        self.marks = ()
        if previous:
            self.edge_angle = previous[-1].get("angle_deg", self.edge_angle)
            self.boundary_only = previous[-1].get("boundary_only", False)
            self._write(self.initial_target, previous)
        p.edge_rule.currentIndexChanged.connect(self._rule_changed)
        self.w.view.hovered.connect(self._hover)

    @property
    def rule(self):
        return self.panel.edge_rule.currentData()

    @property
    def pending_chain(self):
        return bool(self.first or self.face)

    @property
    def reversed(self):
        return self.backwards if self.first else self.panel.value("reverse_base")

    @property
    def bounded(self):
        return self.field == "target" and bool(self.chosen)

    @property
    def supports_review(self):
        # Only sewing hides the selectable parent. Other previews can remain
        # visible next to the exact source while the user adds more edges.
        p = self.panel
        return bool(self.field and (p.value("join_source") or p.original.get("args", {}).get("join_source")))

    def restore_edit_inputs(self, sources):
        p = self.panel
        sources.pop(p.uid, None)
        restore_inputs(p, sources, {p.original["args"]["target"]})

    def _reset(self):
        self.face = self.first = ""
        self.backwards = False

    def _face_pick(self):
        shape = self.panel.d.active.shapes.get(self.panel.value("target"))
        return self.rule == "Perimeter" or (self.rule in ("Loop", "Chain")
                and not self.face and shape is not None and len(shape.Faces) > 1)

    def accepts(self, uid):
        if self.show_result:
            return False
        if self.field == "target" and self._face_pick():
            owner, _, detail = uid.partition(":")
            return owner in self.panel.eligible and detail.startswith("Face")
        return super().accepts(uid)

    def selection_types(self, key):
        if key == "target":
            return ("curve", "edge", "face")
        return super().selection_types(key)

    def activate(self):
        self.arm("target")
        if selected := getattr(self.panel, "law_preselection", ""):
            self.take(selected)

    def arm_edges(self):
        self.arm("edges")

    def arm(self, field):
        p = self.panel
        if not current(p):
            return
        p.active = field
        self.show_result = False
        self.w.set_filter("face" if field == "supports" or self._face_pick() else "edge")
        self.w.display(p.change)
        self.update()
        self.w.prompt.setText("Pick one or more reference faces" if field == "supports" else self._hint())

    def _hint(self):
        if self.show_result:
            return "Choose Select Input to change the base curve."
        if self._face_pick():
            return ("Pick a face to use its outer boundary." if self.rule == "Perimeter"
                    else "Pick the face supporting the edge string.")
        if self.rule == "Chain":
            return ("Pick the last edge. Reverse changes the route." if self.first
                    else "Pick the first edge of the chain.")
        if self.rule == "Loop":
            return "Pick an edge of the required closed loop."
        if self.boundary_only and self.rule in ("Tangent", "Connected"):
            return "Pick a free sheet boundary. Shift-click removes one edge."
        return "Pick a curve or connected edges. Shift-click removes one edge."

    def _target_changed(self):
        if current(self.panel) and self.field == "target":
            self.arm("target")

    def _rule_changed(self, *_):
        if current(self.panel):
            self._reset()
            self.arm("target")

    def preview(self, enabled):
        self.fresh()
        self.show_result = bool(enabled and self.panel.change and not self.pending_chain)
        self.w.display(self.panel.change)
        self.update()

    def selection_options(self, rule=None):
        if self.field != "target":
            return ()
        rule = rule or self.rule
        options = super().selection_options(rule)
        if rule in ("Connected", "Tangent"):
            options += (("boundary_only", "Sheet Boundary Only", self.boundary_only),)
        return options

    def set_selection_options(self, changes):
        self.fresh()
        if set(changes) - {key for key, *_ in self.selection_options()}:
            raise ValueError("Choose a compatible curve rule")
        angle = changes.get("tangent_angle", self.edge_angle)
        tangent_limit(angle)
        boundary = changes.get("boundary_only", self.boundary_only)
        if type(boundary) is not bool:
            raise ValueError("Use true or false for Sheet Boundary Only")
        self.edge_angle, self.boundary_only = angle, boundary
        self.update()

    def _rows(self, shape, names):
        scale = UNITS[self.panel.d.units][0]
        rows = []
        for name in names:
            side = side_token(shape, name)
            rows.append([side] if side else [f"{x / scale:.15g}" for x in midpoint(shape.getElement(name))])
        return rows

    def _write(self, owner, groups, *, check=False):
        """Do all topology and compatibility checks before mutating either field."""
        p = self.panel
        shape = p.d.active.shapes.get(owner)
        path = resolve_base(shape, groups) if groups else None
        rows = self._rows(shape, path.names) if path else []
        if check and path and p.change:
            trial = dict(p.proposed, target=owner, edges=[], base_collections=groups)
            build("law_extension", trial, p.change.result.quantities, p.d.active.frames, p.d.active.shapes)
        if not path and shape is not None and not shape.Faces:
            owner = ""  # An empty edge list on a curve means the entire curve.
        with QSignalBlocker(p.fields["target"]), QSignalBlocker(p.fields["edges"]):
            if not p.set_value("target", owner):
                raise ValueError("Select an earlier curve or body in this Work Part")
            p.set_value("edges", rows)
        self.initial_target = owner
        self.path, self.edge_groups, self.rendered = path, groups, rows
        self._reset()
        self.show_result = False
        p.input_changed()
        if current(p):
            self.w.prompt.setText(self._hint())

    def base_arguments(self, args):
        p = self.panel
        # Input signals fire before the owner combo's secondary listeners.
        if self.initial_target != args["target"]:
            self._reset()
            self.initial_target = args["target"]
            self.path, self.edge_groups = None, []
            with QSignalBlocker(p.fields["edges"]):
                p.fields["edges"].clear()
            args["edges"] = []
        if self.edge_groups:
            if self.rendered == args["edges"]:
                args.update(base_collections=self.edge_groups, edges=[])
            else:
                # A manual edit explicitly switches back to literal coordinates.
                self.path, self.edge_groups = None, []
                source = p.d.active.shapes.get(args["target"])
                if not args["edges"] and source is not None and not source.Faces:
                    # Clear Edges must not silently select the entire sketch.
                    with QSignalBlocker(p.fields["target"]):
                        p.set_value("target", "")
                    self.initial_target = args["target"] = ""

    def _names(self):
        p = self.panel
        shape = p.d.active.shapes.get(p.value("target"))
        if self.path:
            return self.path.names
        if shape is None:
            return ()
        if p.value("edges"):
            edges = boundaries(shape, p.value("edges"), p.d.result.quantities)
            return tuple(name_of(shape, edge) for edge in edges)
        if not shape.Faces:
            return tuple(f"Edge{i+1}" for i in range(len(shape.Edges)))
        return ()

    def _proposal(self, uid):
        p = self.panel
        owner, _, sub = uid.partition(":")
        if owner not in p.eligible or p.fields["target"].findData(owner) < 0:
            raise ValueError("Pick a curve or an edge in the Work Part")
        shape = p.d.active.shapes[owner]
        if (p.value("edges") and owner != p.value("target")
                or any(k and k.partition(":")[0] != owner for k in (self.face, self.first))):
            raise ValueError("Clear the current base before choosing another source")
        if not sub and not shape.Faces and not self.pending_chain:
            if len(shape.Edges) != 1 and self.rule != "Feature":
                raise ValueError("Pick an individual edge or use Feature Edges")
            sub = "Edge1"
        if self._face_pick() and self.rule != "Perimeter":
            if not sub.startswith("Face"):
                raise ValueError("Choose a supporting face first")
            face_token(shape, sub)
            self.face = uid
            self.arm("target")
            return
        if self.rule == "Chain" and not self.first:
            collection(shape, "Single", sub)
            if self.face:
                face = shape.getElement(self.face.partition(":")[2])
                if not name_of(face, shape.getElement(sub)):
                    raise ValueError("Choose an edge on the selected face")
            self.first = owner + ":" + sub
            self.update()
            self.w.prompt.setText(self._hint())
            return
        seed = self.first.partition(":")[2] or sub
        row = self._collection(shape, sub)
        groups = list(self.edge_groups)
        if self.path and seed in self.path.names:
            # Repicking a member with a different rule redefines just that collection.
            index = next(i for i, group in enumerate(self.path.groups) if seed in group)
            groups[index] = row
        else:
            if p.value("edges") and not groups:
                groups = [collection(shape, "Single", k) for k in self._names()]
            groups.append(row)
        self._write(owner, groups, check=True)
        if self._face_pick():
            self.w.set_filter("face")

    def _collection(self, shape, sub):
        return collection(shape, self.rule, self.first.partition(":")[2] or sub,
                          face=self.face.partition(":")[2], end=sub, reverse=self.backwards,
                          tangent_angle=self.edge_angle, boundary_only=self.boundary_only)

    def _hover(self, uid):
        """Grow a candidate on the committed owner without replacing selected marks."""
        if not current(self.panel) or self.field != "target" or self.show_result:
            return
        marks = self.marks
        if (uid and self.rule != "Single" and (self.rule != "Chain" or self.first)
                and self.accepts(uid) and (not self._face_pick() or self.rule == "Perimeter")):
            owner, _, sub = uid.partition(":")
            try:
                if ((self.chosen and owner != self.panel.value("target"))
                        or any(k and k.partition(":")[0] != owner for k in (self.first, self.face))):
                    raise ValueError("Different base owner")
                shape = self.panel.d.active.shapes[owner]
                candidate = resolve_base(shape, [self._collection(shape, sub)])
                extra = tuple(int(k[4:]) for k in candidate.names if k not in self.chosen)
                if extra:
                    marks += ((owner, "candidate", (), extra),)
            except PICK_ERRORS:
                pass
        self.w.view.selection_marks = self.overlay.marks = marks
        self.overlay.update()
        self.w.view.update()

    def take(self, uid):
        if self.field == "supports" and self.panel.change:
            owner, _, name = uid.partition(":")
            p = self.panel
            try:
                self.fresh()
                if self.show_result or not self.accepts(uid):
                    raise ValueError("Select a supporting face on an earlier feature")
                token = face_token(p.d.active.shapes[owner], name) if name else ""
                if owner + "|" + token not in p.value("supports"):
                    trial = dict(p.proposed, tools=[*p.proposed["tools"], owner],
                                 support_keys=[*p.proposed["support_keys"], token])
                    build("law_extension", trial, p.change.result.quantities, p.d.active.frames, p.d.active.shapes)
            except PICK_ERRORS as exc:
                self.w.prompt.setText(str(exc))
                return True
        if self.field != "target":
            return False
        try:
            self.fresh()
            if self.show_result:
                raise ValueError("Choose Select Input before picking an edge")
            self._proposal(uid)
        except PICK_ERRORS as exc:
            self.w.prompt.setText(str(exc))
        return True

    def flip(self):
        self.fresh()
        if self.first:
            self.backwards = not self.backwards
            self.update()
        else:
            self.panel.fields["reverse_base"].toggle()
        self.w.prompt.setText(self._hint())

    def clear(self, key=None):
        self.fresh()
        if (key or self.field) == "target":
            self._write("", [])
            self.arm("target")
        else:
            super().clear(key)

    def remove_last(self):
        self.fresh()
        if self.field != "target":
            return super().remove_last()
        if self.pending_chain:
            if self.first:
                self.first = ""
                self.backwards = False
            else:
                self.face = ""
            self.arm("target")
        elif self.edge_groups:
            self._write(self.panel.value("target"), self.edge_groups[:-1])
        else:
            super().remove_last()

    def remove(self, uid):
        if self.field != "target":
            return super().remove(uid)
        try:
            self.fresh()
            if uid in (self.first, self.face):
                self._reset()
                self.arm("target")
                return
            owner, _, name = uid.partition(":")
            names = self._names()
            if owner != self.panel.value("target") or name not in names:
                raise ValueError("Select a member of the current base")
            shape = self.panel.d.active.shapes[owner]
            remaining = [key for key in names if key != name]
            if self.path and self.path.edges[0].firstVertex(True).Point.isEqual(
                    self.path.edges[-1].lastVertex(True).Point, 1e-7):
                i = names.index(name)
                remaining = names[i+1:] + names[:i]
            groups = [collection(shape, "Single", key) for key in remaining]
            if self.path:
                for key, row in zip(remaining, groups):
                    old = next(original for original, group in zip(self.edge_groups, self.path.groups)
                               if key in group)
                    if "face" in old:
                        row["face"] = old["face"]
            self._write(owner, groups, check=True)
        except PICK_ERRORS as exc:
            self.w.prompt.setText(str(exc))

    def advance(self):
        if self.pending_chain:
            self.w.prompt.setText("Complete or remove the pending base pick.")
            return True
        return super().advance()

    def update(self, *_):
        p = self.panel
        if not current(p) or p.building:
            return
        if not p.change or not self.supports_review:
            self.show_result = False
        self.chosen = ()
        marks = []
        try:
            if self.field == "target" and not self.show_result:
                owner = p.value("target")
                self.chosen = self._names()
                seeds = self.path.seeds if self.path else self.chosen
                for role, names in (("related", [k for k in self.chosen if k not in seeds]), ("seed", seeds)):
                    if names:
                        marks.append((owner, role, (), tuple(int(k[4:]) for k in names)))
                for uid in (self.face, self.first):
                    if uid:
                        key, _, sub = uid.partition(":")
                        i = int(sub[4:])
                        marks.append((key, "candidate", (i,) if sub.startswith("Face") else (),
                                      (i,) if sub.startswith("Edge") else ()))
            elif self.field == "supports" and not self.show_result:
                for value in p.value("supports"):
                    owner, _, token = value.partition("|")
                    shape = p.d.active.shapes[owner]
                    face = face_by_token(shape, token) if token else None
                    names = tuple(i for i, f in enumerate(shape.Faces, 1) if face is None or f.isSame(face))
                    marks.append((owner, "seed", names, ()))
        except PICK_ERRORS:
            marks = []
        super().update()
        self.w.view.selection_marks = self.marks = self.overlay.marks = tuple(marks)
        self.w.view.update()
        edge = None
        if self.field == "target":
            self.w.intent.rule.setToolTip(self._hint())
            self.w.intent.back.setEnabled(bool(self.chosen or self.pending_chain or self.show_result))
            self.w.intent.result.setEnabled(bool(p.change) and not self.pending_chain)
            p.law_curve_step.clear.setEnabled(bool(p.value("target") or self.pending_chain))
            if self.first:
                owner, _, name = self.first.partition(":")
                edge = p.d.active.shapes[owner].getElement(name)
                if self.backwards:
                    edge = edge.reversed()
            elif self.chosen and self.path:
                edge = self.path.edges[-1].reversed() if self.reversed else self.path.edges[0]
                length = sum(e.Length for e in self.path.edges) / UNITS[p.d.units][0]
                self.w.intent.total.setText(f"{len(self.chosen)} · {length:.6g} {p.d.units}")
                self.w.intent.place()
            elif self.chosen and p.change:
                from modeling.surface.law_extension import base_edges
                edge = base_edges(p.proposed, p.change.result.quantities, p.d.active.shapes)[0]
        self.overlay.show_edge(edge)
        for button in (p.ok, p.apply):
            button.setEnabled(bool(p.change) and not self.pending_chain)
