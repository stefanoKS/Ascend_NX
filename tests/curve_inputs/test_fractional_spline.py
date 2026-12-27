"""A stationary fractional pointer must commit the Studio Spline point it previews."""

from math import dist, hypot

from PySide6.QtCore import QEvent, QObject, QPointF, Qt
from PySide6.QtGui import QMouseEvent

from core.design import index
from core.frames import ABS
from tests.command_windows.test_host import WindowCase
from verification.actions import roundtrip


MOVE = QEvent.Type.MouseMove
DOWN = QEvent.Type.MouseButtonPress
UP = QEvent.Type.MouseButtonRelease


class ViewEvents(QObject):
    def __init__(self, view):
        super().__init__(view)
        self.seen = []
        view.installEventFilter(self)

    def eventFilter(self, target, event):
        if event.type() in (MOVE, DOWN, UP):
            self.seen.append((event.type(), event.position(), event.globalPosition()))
        return False


class FractionalSpline(WindowCase):
    def setUp(self):
        super().setUp()
        w = self.w
        screen = w.screen().availableGeometry()
        w.move(screen.topLeft())
        w.resize(min(1400, screen.width() - 12), min(900, screen.height() - 60))
        w.activateWindow()
        self.circle = self.d.create("curve_circle", "Rim", x=0, y=0, z=5, radius=10)
        w.sync()
        w.select("")
        self.pump()
        self.before = self.d.state(), self.d.depth

    def rim_pick(self, panel, target):
        view = self.w.view
        # Use a fixed physical pixel at scaled DPIs. At 100% inject a
        # fractional logical position to exercise the same path on small screens.
        ratio = view.devicePixelRatioF()
        at = view.mapToGlobal(view.project(target))
        if ratio > 1:
            pixel = (at * ratio).toPoint()
            if abs(pixel.x() / ratio - round(pixel.x() / ratio)) < .1:
                pixel.setX(pixel.x() + 1)
            at = QPointF(pixel) / ratio
        else:
            at = QPointF(at.toPoint()) + QPointF(.375, 0)
        self.assertTrue(view.screen().availableGeometry().contains(at.toPoint()))
        local = self.w.mapFromGlobal(at)
        count_before = panel.fields["points"].rowCount()
        watch = ViewEvents(view)
        try:
            for kind in (MOVE, DOWN, UP):
                self.assertIs(self.app.widgetAt(at.toPoint()), view)
                event = QMouseEvent(kind, local, local, at,
                                    Qt.NoButton if kind == MOVE else Qt.LeftButton,
                                    Qt.LeftButton if kind == DOWN else Qt.NoButton, Qt.NoModifier)
                count = len(watch.seen)
                self.app.sendEvent(self.w.windowHandle(), event)
                self.pump()
                self.assertGreater(len(watch.seen), count)
                received, pos, screen_pos = watch.seen[-1]
                self.assertEqual(received, kind)
                self.assertEqual(screen_pos, at)
                if kind == MOVE:
                    hover = pos
                    self.assertGreater((hover - QPointF(hover.toPoint())).manhattanLength(), .05)
                    hit = panel.grips.snap
                    self.assertIsNotNone(hit, self.w.prompt.text())
                    self.assertEqual(hit.kind, "curve")
                    self.assertEqual(hit.uid, self.circle + ":Edge1")
                    self.assertEqual(view.hover, hit.uid)
                    preview = tuple(hit.xyz)
                    # In this normal view the exact closest rim point is radial.
                    delta = hover - view.project((0, 0, 5))
                    factor = 10 / hypot(delta.x(), delta.y())
                    radial = (delta.x() * factor, -delta.y() * factor, 5)
                    self.assertLess(dist(preview, radial), 1e-6)
                else:
                    self.assertEqual(pos, hover)
        finally:
            view.removeEventFilter(watch)
        self.assertEqual(panel.fields["points"].rowCount(), count_before + 1)
        self.assertLess(dist(panel.grips.xyz[-1], preview), 1e-7)
        self.assertEqual((self.d.state(), self.d.depth), self.before)
        return preview

    def start(self):
        p = self.open("studio_spline")
        view = self.w.view
        view.set_perspective(False)
        view.camera, view.focus, view.scale = ABS, (0, 0, 5), 8
        view.pan = QPointF(60, 0)
        view.update()
        self.pump()
        return p, self.rim_pick(p, (6, -8, 5))

    def test_inferred_rim_preview_is_accepted_and_reopened_at_same_xyz(self):
        panel, _ = self.start()
        self.click(panel.cancel)
        self.assertIsNone(self.w.editor)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

        p, first = self.start()
        last = self.rim_pick(p, (8, 6, 5))
        self.assertTrue(p.change, p.feedback.text())
        uid = p.change.uid
        self.click(p.ok)
        self.assertIsNone(self.w.editor)
        self.assertEqual(self.d.depth, self.before[1] + 1)

        def check(doc):
            edge = doc.active.shapes[uid]
            links = index(doc.design[doc.target]["features"])[uid]["args"]["curve_snaps"]
            for i, expected in enumerate((first, last)):
                self.assertEqual((links[i]["owner"], links[i]["kind"]), (self.circle, "curve"))
                vertex = edge.lastVertex(True) if i else edge.firstVertex(True)
                self.assertLess(dist(vertex.Point, expected), 1e-7)

        check(self.d)
        roundtrip(self.d, check)
