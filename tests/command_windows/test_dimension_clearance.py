"""Floating command windows must not intercept editable dimension clicks."""

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtTest import QTest

from tests.command_windows.test_host import WindowCase
from tests.sketch_workflow import test_sketch_session


class DimensionClearance(WindowCase):
    press = test_sketch_session.SketchSession.press
    ribbon = test_sketch_session.SketchSession.ribbon

    def setUp(self):
        super().setUp()
        self.v = self.w.view
        screen = self.w.screen().availableGeometry()
        self.w.move(screen.topLeft())
        self.w.resize(min(1560, screen.width()-12), min(920, screen.height()-60))
        self.w.activateWindow()
        self.pump()

    def accessible(self, p, keys):
        self.pump()
        occupied = []
        if self.host.isFloating() and self.host.isVisible():
            occupied.append(self.host.frameGeometry())
        for key in keys:
            box, edit, _ = p.dimensions.boxes[key]
            self.assertTrue(box.isVisible(), key)
            self.assertTrue(self.v.rect().contains(box.geometry()))
            region = QRect(box.mapToGlobal(QPoint()), box.size())
            for other in occupied:
                self.assertFalse(region.intersects(other), (key, region, other))
            occupied.append(region)
            self.assertIs(self.app.widgetAt(edit.mapToGlobal(edit.rect().center())), edit, key)

    def type_dimension(self, p, key, value):
        edit = p.dimensions.boxes[key][1]
        self.press(edit)
        edit.selectAll()
        QTest.keyClicks(edit, value)
        QTest.keyClick(edit, Qt.Key_Return)
        self.pump()
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())

    def test_open_stroke_keeps_the_start_and_end_editable(self):
        d, w, v = self.d, self.w, self.v
        csys = d.add("csys", "Datum CSYS")
        ref = d.add("plane", "Raised", mode="offset", plane=csys+".XY", distance=5)
        sketch = d.create("sketch", "Profiles", plane=ref, elements=[
            dict(type="circle", x=0, y=0, diameter=20),
            dict(type="line", x=-10, y=-20, x2=10, y2=-20),
            dict(type="rectangle", x=23, y=8, width=8, height=11)])
        w.sync()
        w.select("")
        v.fit()
        before = d.state(), d.depth
        p = self.ribbon("extrude")
        location = self.host.pos()
        at = v.project((-5, -20, 5)).toPoint()
        self.press(v, at)
        self.assertEqual(tuple(p.edge_hover.member_ids), (sketch+":Edge2",))
        self.accessible(p, ("start", "end"))
        self.assertIs(self.app.widgetAt(v.mapToGlobal(at)), v)
        self.type_dimension(p, "start", "2")
        self.type_dimension(p, "end", "7")
        self.accessible(p, ("start", "end"))
        self.assertEqual(self.host.pos(), location)
        shape = p.change.model.parts[d.target].shapes[p.change.uid]
        self.assertAlmostEqual(shape.Area, 100)
        self.assertAlmostEqual(shape.BoundBox.ZMin, 7)
        self.assertAlmostEqual(shape.BoundBox.ZMax, 12)
        self.press(p.cancel)
        self.assertEqual((d.state(), d.depth), before)

    def test_solid_tracks_host_move_resize_dock_and_hide(self):
        v = self.v
        p = self.open("block")
        keys = ("length", "width", "height")
        v.fit()
        self.pump()
        original = self.host.pos()
        self.host.resize(330, 420)
        self.host.move(v.mapToGlobal(QPoint(v.width()//3-self.host.width(), 12)))
        self.accessible(p, keys)
        self.host.resize(380, 510)
        self.accessible(p, keys)
        self.host.hide()
        self.accessible(p, keys)
        self.host.show()
        self.host.move(original)
        self.host.set_docked(True)
        self.accessible(p, keys)
        self.host.set_docked(False)
        self.w.resize(min(self.w.width(), 1100), min(self.w.height(), 710))
        self.pump()
        self.host.recover()
        self.accessible(p, keys)
        self.type_dimension(p, "height", "17")
        self.assertAlmostEqual(p.change.model.parts[self.d.target].shapes[p.change.uid].BoundBox.ZLength, 17)
        self.press(p.cancel)
        self.assertIsNone(v.dimensions)

    def test_insufficient_space_hides_only_the_callouts_until_the_host_moves(self):
        self.w.resize(min(self.w.width(), 880), 662)
        self.pump()
        p = self.open("block")
        self.v.fit()
        self.pump()
        before = p.change, self.d.depth
        self.host.resize(self.v.width() - 80, self.v.height() + 20)
        self.host.move(self.v.mapToGlobal(QPoint(40, -10)))
        self.pump()
        self.assertTrue(p.show_dims.isChecked())
        self.assertFalse(any(box.isVisible() for box, _, _ in p.dimensions.boxes.values()))
        self.host.move(self.w.mapToGlobal(QPoint(4, 12)))
        self.accessible(p, ("length", "width", "height"))
        self.assertEqual((p.change, self.d.depth), before)
        self.press(p.cancel)

    def test_host_movement_does_not_restore_pending_or_disabled_callouts(self):
        d, w, v = self.d, self.w, self.v
        loop = d.create("sketch", "Outline", plane="ABS.XY",
                        elements=[dict(type="rectangle", x=0, y=0, width=40, height=16)])
        w.sync()
        w.select(loop)
        v.fit()
        p = self.ribbon("extrude")
        self.assertTrue(p.dimensions.segments)
        p.collector.choose_rule("Tangent")
        self.pump()
        self.assertFalse(p.dimensions.segments)
        active = p.active
        self.host.move(self.host.pos() + QPoint(10, 10))
        self.host.resize(318, 405)
        self.pump()
        self.assertEqual(p.active, active)
        self.assertFalse(any(box.isVisible() for box, _, _ in p.dimensions.boxes.values()))
        p.collector.choose_rule("section")
        self.pump()
        self.assertTrue(p.dimensions.segments)
        p.show_dims.setChecked(False)
        self.host.recover()
        self.pump()
        self.assertFalse(any(box.isVisible() for box, _, _ in p.dimensions.boxes.values()))
        self.press(p.cancel)
