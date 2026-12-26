"""Collect only free sheet boundaries. An untouched empty list means every rim."""

from PySide6.QtCore import QEvent, QLineF, QPointF, QSignalBlocker, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from core.selection_rules import FACE_EDGE_RULES, SelectionResult
from modeling.curve.path_selection import DEFAULT_TANGENT_ANGLE, ordered_picks
from modeling.surface.patches import _straight_boundary
from modeling.surface.surface_options import build
from modeling.surfaces import free_edges
from ui.selection.collectors import PICK_ERRORS
from ui.selection.explicit_edges import ExplicitEdges
from ui.selection.input_geometry import restore_inputs
from ui.selection.pick_controls import current


class _Directions(QWidget):
    """Screen-sized outward arrows on the selected, visible source segments."""

    def __init__(self, p):
        super().__init__(p.window.view)
        self.panel = p
        self.arrows = {}
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        p.window.view.changed.connect(self.place)
        p.window.intent.installEventFilter(self)
        p.destroyed.connect(self.deleteLater)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Hide:
            self.hide()
        return False

    def place(self):
        if not self.arrows or not current(self.panel) or self.panel.window.intent.isHidden():
            self.hide()
            return
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.update()

    def paintEvent(self, event):
        if not current(self.panel):
            return
        view = self.parentWidget()
        owner = self.panel.value("target")
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(QPen(QColor("#ffffff"), 1.4))
            painter.setBrush(QColor("#005677"))
            for item, pixels in view.scene.pick_geometry(view):
                if item.uid != owner:
                    continue
                # The clipping plane can shorten a side or remove it altogether.
                seen = set()
                for (a, b), index in zip(item.mesh.segments, item.mesh.edges):
                    if index in seen or index not in self.arrows:
                        continue
                    seen.add(index)
                    start, end = self.arrows[index]
                    axis = QLineF(view.project(start), view.project(end))
                    if axis.length() < 1e-4:
                        continue
                    side = QLineF(*pixels[a, :2], *pixels[b, :2])
                    painter.save()
                    painter.translate(side.center())
                    painter.rotate(-axis.angle())
                    painter.drawPolygon(QPolygonF([QPointF(3, -3), QPointF(10, -3),
                                                   QPointF(10, -6), QPointF(18, 0),
                                                   QPointF(10, 6), QPointF(10, 3), QPointF(3, 3)]))
                    painter.restore()


class ExtendSheetPicks(ExplicitEdges):
    def __init__(self, p):
        super().__init__(p, False)
        self.directions = _Directions(p)
        self.show_result = False
        self.rims = {}
        p.accepts_pick = lambda uid: p.active != "edges" or not self.show_result
        # The part editor forwards a preselected edge before mounting us.
        # An invalid preselection must not turn into an all-boundaries OK.
        if not p.uid and self.requested:
            try:
                for name in self._names(p.value("target"), p.value("edges")):
                    _straight_boundary(self.shape, self.shape.getElement(name))
            except PICK_ERRORS:
                with QSignalBlocker(p.fields["edges"]):
                    p.set_value("edges", [])

    def restore_edit_inputs(self, sources):
        p = self.panel
        sources.pop(p.uid, None)
        restore_inputs(p, sources, {p.original["args"]["target"]})

    def activate(self):
        self.panel.active = "edges"
        self.w.set_filter("edge")
        self.update()

    @property
    def pick_generation(self):
        """An open options menu belongs to one specific pick and review state."""
        return (self.support_ids, self.requested, self.show_result, self.first, self.support,
                self.reversed, tuple(self.rim_faces), tuple(sorted(self.modifiers.items())),
                tuple(map(tuple, self.panel.value("edges"))))

    def _rim(self):
        owner = self.panel.value("target")
        if owner not in self.rims:
            shape = self.shape
            if shape is None:
                return ()
            boundary = {}
            for edge in free_edges(shape):
                boundary.setdefault(edge.hashCode(), []).append(edge)
            self.rims[owner] = tuple(f"Edge{i}" for i, edge in enumerate(shape.Edges, 1)
                                     if any(edge.isSame(e) for e in boundary.get(edge.hashCode(), ())))
        return self.rims[owner]

    def _row(self, shape, name):
        # Validate the actual seed before the generic collector can switch
        # supports or stage the first half of a chain.
        _straight_boundary(shape, shape.getElement(name))
        return super()._row(shape, name)

    def edge_expansion(self, rule, seed, modifiers=None):
        if rule in ("Connected", "Tangent"):
            opts = self.modifiers if modifiers is None else modifiers
            angle = opts.get("tangent_angle", DEFAULT_TANGENT_ANGLE)
            owner = self.panel.value("target")
            path = ordered_picks({owner: self.shape}, f"{owner}:{seed}", rule, boundary_only=True,
                                 tangent_angle=angle if rule == "Tangent" else DEFAULT_TANGENT_ANGLE)
            names = tuple(uid.partition(":")[2] for uid, _ in path)
        else:
            names = super().edge_expansion(rule, seed, modifiers).edges
            if rule in ("Body edges", "Feature", "Loop"):
                rim = set(self._rim())
                if rule == "Loop" and not rim.issuperset(names):
                    raise ValueError("This face loop crosses a seam. Use Connected Curves for the sheet rim.")
                names = tuple(name for name in names if name in rim)
        # Keep the floating rule preview in sync with what can be committed.
        for name in names:
            _straight_boundary(self.shape, self.shape.getElement(name))
        return SelectionResult(edges=names)

    def take(self, uid):
        if self.panel.active == "edges" and self.show_result:
            self.w.prompt.setText("Choose Select Input to change the boundary.")
            return True
        return super().take(uid)

    def take_edge(self, name):
        previous = self.first, self.last_segment, self.rim_faces
        try:
            super().take_edge(name)
        except PICK_ERRORS:
            self.first, self.last_segment, self.rim_faces = previous
            raise

    def write_edges(self, names, replace=False):
        if self.special in FACE_EDGE_RULES:
            rim = set(self._rim())
            names = tuple(name for name in names if name in rim)
            if not names:
                raise ValueError("Select a face with a free boundary edge")
        super().write_edges(names, replace)

    def _write(self, old, rows):
        p = self.panel
        if p.change and old != rows:
            # A free side can still run parallel to or away from an end plane.
            # Test the exact extension before replacing a valid selection.
            build(p.kind, dict(p.proposed, edges=rows), p.change.result.quantities,
                  p.d.active.frames, p.d.active.shapes)
        super()._write(old, rows)

    def remove(self, uid):
        if self.show_result or self.panel.active != "edges":
            return
        if not self.requested and uid in self.members:
            try:
                self.fresh()
                self.write_edges([name for name in self.chosen if name != uid.partition(":")[2]], True)
            except PICK_ERRORS as exc:
                self.w.prompt.setText(str(exc))
            return
        super().remove(uid)

    def clear(self, key=None):
        self.requested = True
        super().clear(key)
        if self.panel.change:
            self.panel.refresh()

    def choose_rule(self, rule):
        if rule in dict(self.choices) and current(self.panel):
            self.requested = True
            super().choose_rule(rule)

    def update(self):
        p = self.panel
        if p.building or self.frozen or self.w.editor is not p:
            return
        if not p.change:
            self.show_result = False
            if p.dimensions and self.pending_chain:
                p.dimensions.locate({})
        if p.value("edges"):
            self.requested = True
        super().update()
        self.directions.arrows = {}
        if not current(p):
            self.directions.hide()
            return
        default = () if self.requested else self._rim()
        step = p.edge_step
        step.select.setText("All free edges" if default else step.title)
        step.select.setAccessibleName(step.select.text())
        if default:
            step.update_step(p.active == "edges" and not self.show_result, len(default))
            step.setAccessibleName(f"All {len(default)} free edges selected")
        if p.active != "edges":
            self.directions.hide()
            return
        owner = p.value("target")
        if default:
            self.chosen = default
            self.members = tuple(f"{owner}:{name}" for name in default)
            ids = tuple(int(name[4:]) for name in default)
            self.w.view.selection_marks = () if self.show_result else ((owner, "seed", (), ids),)
            self.w.intent.total.setText(f"All {len(default)} free edges")
            self.w.intent.place()
        if self.show_result:
            self.w.prompt.setText("Choose Select Input to change the boundary.")
        else:
            if default:
                self.w.prompt.setText("All free edges selected. Pick a side to extend only that side.")
            elif not self.needs_face() and not self.first:
                self.w.prompt.setText("Pick straight free edges on a planar sheet. Shift-click to remove.")
            for name in self.chosen:
                try:
                    a, b, outward = _straight_boundary(self.shape, self.shape.getElement(name))
                    mid = (a + b) * .5
                    self.directions.arrows[int(name[4:])] = tuple(mid), tuple(mid + outward)
                except PICK_ERRORS:
                    continue
        self.directions.place()
