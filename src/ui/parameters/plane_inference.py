"""Resolve Datum Plane's transient Inferred input to explicit native references."""
from PySide6.QtWidgets import QVBoxLayout, QWidget

from core.features import reference_type
from core.frames import dot
from . import datum_methods
from .reference_steps import ReferenceStep
from ..selection.inference import front_details, prefer_model_csys, suggestions


# Rank only complete methods. An axis or a point by itself still needs a pick.
# Explicit methods remain available in Plane Type, even with the same inputs.
_PREFERRED = ("offset", "angle", "bisector", "three", "two", "axes",
              "parallel", "axis_point", "principal")


class PlaneHeight:
    """Temporary growth for added inputs, independent of the user's saved size."""

    def __init__(self, panel):
        self.panel = panel
        self.original = None

    def expand(self, minimum=0):
        p = self.panel
        host = p.window.command_host
        if host.panel is not p or not host.isFloating() or host.is_collapsed():
            return
        bounds = host.screen().availableGeometry()
        extra = p.scroll.widget().sizeHint().height() - p.scroll.viewport().height()
        if minimum:
            # The one-line waiting prompt becomes a two-line origin and normal.
            extra += p.feedback.fontMetrics().height()
        target = min(640, bounds.height() - 10, max(minimum, host.height() + extra + 6))
        if self.original or target <= host.height():
            return
        self.original = host.size(), host.pos()
        host.resize(host.width(), target)
        if host.frameGeometry().bottom() > bounds.bottom():
            host.move(host.x(), max(bounds.top(), bounds.bottom() - host.frameGeometry().height()))
        self.expanded = host.size(), host.pos()

    def restore(self):
        if not self.original:
            return
        host = self.panel.window.command_host
        size, pos = self.original
        self.original = None
        if (host.panel is self.panel and host.isFloating() and not host.is_collapsed()
                and host.size() == self.expanded[0]):
            host.resize(size)
            if host.pos() == self.expanded[1]:
                host.move(pos)


class _Objects(ReferenceStep):
    """One expandable row. The clear button removes the last accepted object."""

    def sync(self):
        super().sync()
        count = len(self.panel.plane_inputs.refs)
        self.pick.setText(f"{self.text()} ({count})")
        self.clear.setVisible(count > 0)


class PlaneInputs:
    """Command state only. Never write an inferred recipe to a saved part."""

    def __init__(self, panel):
        self.panel = panel
        self.folds = {}
        self.height = PlaneHeight(panel)
        self._index()
        uid = panel.window.view.selected
        if uid in self.kinds:
            self._set((uid,))

    def _index(self):
        d = self.panel.d
        self.epoch = d.owner, d.revision, d.work
        self.nodes = d.local_nodes
        self.frames = d.result.frames
        self.kinds = {uid: kind for uid in self.frames if (kind := reference_type(self.nodes, uid))}
        self.shapes = d.active.shapes
        self.draft = {}
        self.position = ([], {})
        generated = d.active.geometry_datums
        self.supports = tuple(uid for uid in d.active.frames
                              if uid.partition(".")[0] in generated and reference_type(generated, uid) == "plane")
        self._set(())

    def _set(self, refs):
        self.refs = refs
        complete = {mode: binding for missing, mode, _, binding in
                    suggestions("plane", self.nodes, refs) if not missing}
        self.method = next((k for k in _PREFERRED if k in complete), None)
        self.binding = complete.get(self.method, {})
        # Test one example per type, not the entire history on every mouse move.
        self.types = set()
        if len(refs) < 3:
            examples = {kind: uid for uid, kind in self.kinds.items() if uid not in refs}
            self.types = {kind for kind, uid in examples.items()
                          if suggestions("plane", self.nodes, (*refs, uid))}

    @property
    def active(self):
        return self.panel.mode.currentData() == "inferred"

    def configure(self):
        p = self.panel
        defining = self.active and p.active == "objects"
        p.accepts_pick = self.accepts if defining else None
        p.graphics_candidates = self.graphics if defining else None
        p.selection_types = self.selection_types if self.active else None
        p.allow_quick_delay = defining
        p.window.view.group_picks = self.refs if self.active else ()

    def selection_types(self, key):
        if key != "objects":
            return (self.panel.picks[key][0],)
        return (*self.types, *(("face", "edge", "curve") if not self.refs else ()))

    def accepts(self, uid):
        if uid in self.kinds:
            if (len(self.refs) == 1 and {self.kinds[self.refs[0]], self.kinds[uid]} == {"axis", "plane"}
                    and abs(dot(self.frames[self.refs[0]].z, self.frames[uid].z)) > 1-1e-12):
                # Rotation about the normal cannot define an inclined plane.
                return False
            return uid not in self.refs and self.kinds[uid] in self.types
        if self.refs:
            return False
        if uid in self.supports:
            return True
        obj, _, sub = uid.partition(":")
        shape = self.shapes.get(obj)
        return shape is not None and (sub.startswith(("Edge", "Face"))
                                      or not sub and not shape.Faces and bool(shape.Edges))

    def graphics(self, candidates, pos):
        """Never offer the preview. Prefer the model datum over duplicate ABS ink."""
        v = self.panel.window.view
        ids = list(candidates)
        if not self.refs and v.pick_filter == "all" and any(uid in self.shapes for uid in ids):
            edges, faces = front_details(v, pos, self.shapes)
            prefer_face = self.panel.window.selection.priority.currentData() == "face"
            # A direct hit on a visible rim can also touch its own adjacent faces.
            # Keep distinct coincident owners available for disambiguation.
            first, rest = (faces, edges) if prefer_face else (edges, faces)
            hit = {uid.partition(":")[0] for uid in first}
            details = first + [uid for uid in rest if uid.partition(":")[0] not in hit]
            owners = {hit.partition(":")[0] for hit in details}
            ids = list(dict.fromkeys([*details, *(uid for uid in ids if uid not in owners)]))
        return prefer_model_csys(self.panel.window, ids, self.refs)

    def section(self, title, expanded=True):
        from ..task import _Section
        group = QWidget()
        layout = QVBoxLayout(group)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        header = _Section(title, group, self.folds.get(title, expanded))
        def remember(checked):
            self.folds[title] = checked
        header.toggled.connect(remember)
        self.outer.addWidget(header)
        self.outer.addWidget(group)
        return layout

    def mount(self):
        from ..editor import combo, label
        p = self.panel
        w = p.window
        self.outer = p.form
        selected = self.refs[-1] if self.refs else None
        options = [(uid, w.title_for(uid)) for uid in (*self.kinds, *self.supports)
                   if uid == selected or self.accepts(uid)]
        box = combo(options, selected)
        if not selected:
            box.setCurrentIndex(-1)
        box.setMinimumWidth(66)
        step = _Objects("objects", "Select Object", box, p.arm, self.remove,
                        panel=p, compact=True, reset_tip="Remove last object")
        step.target.setAccessibleName("Select Object")
        p.steps[step.key] = step
        p.picks[step.key] = ("object", box)
        p.buttons[step.key] = step.pick
        objects = self.section("Objects to Define Plane")
        objects.addWidget(step)
        objects.addWidget(box)
        box.setVisible(bool(self.refs))
        box.activated.connect(lambda *_: self.choose(box.currentData()))
        if len(self.refs) > 1:
            names = [f"{i}. {w.title_for(uid)}" for i, uid in enumerate(self.refs, start=1)]
            objects.addWidget(label("\n".join(names)))
        if self.method:
            p.form = self.section(dict(datum_methods.frame_modes("plane"))[self.method])

    def reveal(self):
        # 320 is the normal floating host's minimum opening height.
        if self.panel.fields and self.panel.window.command_host.height() == 320:
            self.height.expand(590)

    def choose(self, uid):
        if uid:
            self.panel.window.select(uid)
        else:
            self.remove("objects")

    def restore_highlight(self):
        """Keep a rejected navigator click from identifying the wrong parent."""
        w = self.panel.window
        if self.refs:
            uid = self.refs[-1]
            if uid in w.items:
                w.tree.setCurrentItem(w.items[uid])
            w.view.selected = uid
            w.view.group_picks = self.refs
            w.view.update()
        else:
            w.select("")

    def remove(self, key):
        if not self.refs:
            return
        self._set(self.refs[:-1])
        self.restore_highlight()
        self.panel.rebuild()

    def take(self, uid):
        p = self.panel
        if (p.d.owner, p.d.revision, p.d.work) != self.epoch:
            p.window.prompt.setText("Stale command. Cancel and reopen it.")
            return
        if not self.accepts(uid):
            self.restore_highlight()
            p.window.prompt.setText("Choose a compatible reference.")
            return
        if uid in self.kinds:
            self._set((*self.refs, uid))
            p.rebuild()
            return
        if uid in self.supports:
            datum_methods.change(p, datum_methods.LINK + "Offset from datum", uid)
            return
        obj, _, sub = uid.partition(":")
        if sub.startswith(("Edge", "Face")):
            import Part
            try:
                support = p.d.active.shapes[obj].getElement(sub)
                if sub.startswith("Edge"):
                    method = "Two Lines" if isinstance(support.Curve, Part.Line) else "Normal to curve"
                else:
                    method = "Planar face" if isinstance(support.Surface, Part.Plane) else "Tangent to face"
            except (AttributeError, ValueError, RuntimeError):
                p.window.prompt.setText("Choose a compatible reference.")
                return
            datum_methods.change(p, datum_methods.LINK + method, uid)
        else:
            datum_methods.on_curve(p, uid)

    def pending(self):
        p = self.panel
        self.height.restore()
        p.apply.setEnabled(False)
        p.ok.setEnabled(False)
        message = "Select a second object." if self.refs else "Select a reference in the view or navigator."
        p.feedback.setStyleSheet("")
        p.feedback.setText(message)
        p.window.prompt.setText(message)

    def applied(self):
        self._index()
