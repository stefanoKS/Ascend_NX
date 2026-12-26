"""Direct picks of sketch references and constrained control-point dragging."""

from PySide6.QtCore import QEvent, QObject, QPointF, Qt
from sketching.geometry import point, refs, segment
from sketching.solve import solve
from sketching.declarations import keep_bindings
from .geometry import intersect


def candidates(t, pos, allowed):
    from ui.view import distance

    frame = t.frame()
    view = t.window.view

    def world(p):
        return view.project(frame.point((*p, 0)))

    pos = QPointF(pos)
    local = t.rules.local()
    hits = []
    for k, roles in refs(local).items():
        if not allowed(k, roles):
            continue
        if "point" in roles:
            d = pos - world(point(local, k))
            gap = (d.x() ** 2 + d.y() ** 2) ** 0.5
        elif "segment" in roles:
            a, b = segment(local, k)
            gap = distance(pos, world(a), world(b))
        else:
            index = int(k) - 1
            path = next((stroke for i, _, stroke, _ in t.overlay.paths if i == index), [])
            gap = min(
                (distance(pos, world(a), world(b)) for a, b in zip(path, path[1:])), default=1e6
            )
        if gap <= 7:
            hits.append((gap, 0 if "point" in roles else 1, k))
    return hits


def pick(t, pos, drag=False):
    def allowed(k, roles):
        if drag:
            return (
                k != "origin"
                and "point" in roles
                and t.current is not None
                and k.partition(".")[0] == str(t.current + 1)
                and "link" not in t.solved[t.current]
            )
        return t.rules.inputs[t.rules.target].findData(k) >= 0

    hits = candidates(t, pos, allowed)
    hits.sort()
    if not hits:
        return None
    if len(hits) > 1 and abs(hits[0][0] - hits[1][0]) < 0.5 and hits[0][1] == hits[1][1]:
        raise ValueError("Overlapping references. Select the named reference in the panel.")
    return hits[0][2]


class Grips(QObject):
    def __init__(self, task):
        super().__init__(task)
        self.task = task
        self.active = None
        self.view = task.window.view
        self.view.installEventFilter(self)

    def close(self):
        self.view.removeEventFilter(self)

    def eventFilter(self, obj, event):
        t = self.task
        if (
            event.type() == QEvent.Type.MouseButtonRelease
            and event.button() == Qt.MouseButton.MiddleButton
            and event.modifiers() == Qt.KeyboardModifier.NoModifier
            and not self.view.rotated and not t.live.locked()
            and t.drawing and t.element_type == "line" and not t.chain.profile
            and not t.pick_role and t.rules.target is None and not t.rapid.active
        ):
            self.view.drag = None
            t.chain.enabled.click()
            t.window.prompt.setText(
                "Chain curves on · pick consecutive endpoints."
                if t.chain.enabled.isChecked() else "Chain curves off."
            )
            return True
        if (
            event.type() == QEvent.Type.MouseButtonPress
            and event.button() == Qt.MouseButton.RightButton
            and event.modifiers() == Qt.KeyboardModifier.NoModifier
            and t.chain.profile and t.chain.first is not None
            and not t.pick_role and t.rules.target is None and not t.rapid.active
        ):
            t.chain.switch_segment()
            t.overlay.move(t.window.view, event.position())
            return True
        if event.type() in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress):
            action = None
            if event.key() == Qt.Key.Key_Escape and t.quick.mode:
                action = t.quick.advance
            elif event.key() == Qt.Key.Key_Escape and t.rules.target is not None:
                def action():
                    t.rules.collecting = False
                    t.rules.arm(None)
                    t.prompt()
            if t.chain.profile and not t.live.locked():
                if (event.key() == Qt.Key.Key_A and t.chain.first is not None
                        and event.modifiers() == Qt.KeyboardModifier.NoModifier):
                    action = t.chain.switch_segment
                elif event.key() == Qt.Key.Key_Escape:
                    action = t.chain.stop
            if action:
                if event.type() == QEvent.Type.ShortcutOverride:
                    event.accept()
                else:
                    action()
                return True
        if t.quick.mode:
            return False
        if (
            event.type() == QEvent.Type.MouseButtonDblClick
            and event.button() == Qt.MouseButton.LeftButton
            and t.drawing and t.element_type in ("spline", "pole_spline", "polyline")
            and t.clicks and not t.pick_role and t.rules.target is None and not t.rapid.active
        ):
            # A normal desktop double-click delivers the first press separately.
            # Accept the last point exactly once, including on touchpad emulation.
            last = self.view.project(t.frame().point((*t.clicks[-1], 0)))
            if (last - event.position()).manhattanLength() > 6:
                t.place_from_view(event.position())
            if t.drawing and len(t.clicks) >= 2:
                t.end_path(False)
            return True
        if (
            event.type() == QEvent.Type.MouseButtonDblClick
            and event.button() == Qt.MouseButton.LeftButton
            and not t.drawing
            and not t.pick_role
            and t.rules.target is None
            and not t.rapid.active
            and t.change
        ):
            self.active = None
            return t.rapid.direct(event.position())
        press = event.type() == QEvent.Type.MouseButtonPress
        release = event.type() == QEvent.Type.MouseButtonRelease
        if not (press or release or event.type() == QEvent.Type.MouseMove):
            return False
        if (press or release) and event.button() != Qt.MouseButton.LeftButton:
            return False
        if press:
            self.active = None
            if (
                t.drawing
                or t.pick_role
                or t.rules.target is not None
                or not t.solved
                or getattr(getattr(t, "rapid", None), "active", False)
            ):
                return False
            try:
                ref = pick(t, event.position(), drag=True)
            except ValueError:
                return False
            if not ref:
                return False
            from sketching.references import resolve

            try:
                raw = t.inputs()
                clean, _ = t.candidate(raw)
                inputs = resolve(clean, t.d.active.shapes, t.frame(), t.preview_q)
            except ValueError as exc:
                t.feedback.setText(str(exc))
                return True
            self.active = ref, event.position(), inputs, raw["elements"], t.preview_q
            return True
        if self.active is None:
            return False
        ref, start, args, raw, q = self.active
        if release:
            self.active = None
        if (event.position() - start).manhattanLength() < 2:
            return True
        try:
            target = intersect(self.view, t.frame(), event.position())
            solved, _ = solve(args, q, drag=(ref, target))
            solved = keep_bindings(solved, raw, args["elements"])
            if solved != t.elements:
                t.elements = solved
                t.applied = False
                t._load(t.current)
        except ValueError as exc:
            t.feedback.setText(str(exc))
        return True
