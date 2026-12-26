"""QuickPick refines the offered hits. Neither the global filter nor a saved part changes."""
import Part
from FreeCAD import Vector
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from core.design import packed_shape
from core.frames import ABS
from tests.command_windows.test_host import WindowCase


class PickDetails(WindowCase):
    def setUp(self):
        super().setUp()
        self.w.resize(1260, 830)
        hole = Part.makeCylinder(2, 7, Vector(10, 10, 0))
        self.plate = self.add("Plate", Part.makeBox(30, 20, 7).cut(hole))
        self.base = self.add("Support", Part.makePlane(30, 20, Vector(0, 0, 12)))
        self.cap = self.add("Cap", Part.makePlane(30, 20, Vector(0, 0, 17)))
        self.guide = self.d.create("curve_line", "Guide & bore", x=2, y=10, z=19,
                                    x2=28, y2=10, z2=19)
        self.sketch = self.d.create("sketch", "Rail", plane="ABS.XY",
                                    elements=[dict(type="line", x=0, y=10, x2=30, y2=10)])
        self.view = self.w.view
        self.w.sync()
        self.view.orient(ABS)
        self.view.fit()
        self.w.select("")
        self.pump()
        self.before = self.snapshot()

    def add(self, name, shape):
        return self.d.create("imported", name, brep=packed_shape(shape))

    def snapshot(self):
        return (self.d.state(), self.d.depth, self.view.pick_filter, self.view.camera,
                self.w.selection.scope.currentData(), self.w.selection.priority.currentData())

    def menu(self, ids):
        self.w.selection.quick_pick(ids)
        self.pump()
        return self.w.popup

    def tearDown(self):
        if getattr(self.w, "popup", None):
            self.w.popup.close()
        super().tearDown()

    def visible(self, m, key):
        idx = m.filter.findData(key)
        self.assertGreaterEqual(idx, 0, key)
        m.filter.setCurrentIndex(idx)
        self.pump()
        return [a.data() for a, _ in m.candidates if a.isVisible()]

    def test_actual_bore_rim_hits_use_subtypes_and_filter_without_affecting_model(self):
        v = self.view
        choices = self.w.selection.list_at(v.project((12, 10, 0)))
        m = self.menu(choices)
        self.assertIn(self.guide, choices)
        self.assertIn(self.sketch, choices)
        self.assertTrue(all(not m.filter.itemIcon(i).isNull() for i in range(m.filter.count())))
        self.assertEqual(self.visible(m, "body/solid"), [self.plate])
        self.assertCountEqual(self.visible(m, "body/sheet"), (self.cap, self.base))
        self.assertCountEqual(self.visible(m, "body"), (self.plate, self.cap, self.base))
        self.assertEqual(self.visible(m, "construction/sketch"), [self.sketch])
        self.assertEqual(self.visible(m, "construction/curve"), [self.guide])
        rims = self.visible(m, "edge/Circle")
        self.assertEqual(len(rims), 2)
        self.assertIn(f"2 / {len(choices)}", m.title_drag.text())
        for uid in rims:
            owner, name = uid.split(":")
            self.assertEqual(owner, self.plate)
            self.assertAlmostEqual(self.d.active.shapes[owner].getElement(name).Curve.Radius, 2)
        self.assertNotIn(self.plate, self.visible(m, "edge"))
        self.assertEqual(self.visible(m, ""), list(choices))
        QTest.keyClick(m, Qt.Key_Escape)
        self.pump()
        self.assertEqual(self.snapshot(), self.before)
        self.assertFalse(v.selected or v.hover)

    def test_cylinder_and_plane_hit_the_right_face_and_query_preserves_ampersand(self):
        shape = self.d.active.shapes[self.plate]
        ids = [self.plate+f":Face{i}" for i in range(1, len(shape.Faces)+1)]
        cylinder = next(u for u in ids if isinstance(shape.getElement(u.split(":")[1]).Surface, Part.Cylinder))
        for lang, theme in (("en", "light"), ("ja", "dark")):
            self.w.appearance.apply(lang, theme)
            m = self.menu([self.guide, *ids])
            self.assertEqual(self.visible(m, "face/Cylinder"), [cylinder])
            self.assertEqual(len(self.visible(m, "face/Plane")), 6)
            self.visible(m, "")
            m.search.setText("guide & bore")
            self.assertEqual([a.data() for a, _ in m.candidates if a.isVisible()], [self.guide])
            m.search.setText("no such curve")
            self.assertTrue(m.no_matches.isVisible())
            self.assertFalse(self.view.hover)
            m.search.setText("Guide & bore")
            QTest.keyClick(m.search, Qt.Key_Return)
            self.pump()
            self.assertEqual(self.view.selected, self.guide)
            self.w.select("")
            self.assertEqual(self.snapshot(), self.before)

    def test_newer_and_older_are_feature_order_independent_of_depth_or_names(self):
        for ids in ([self.cap, self.base], [self.base, self.cap]):
            m = self.menu(ids)
            labels = {a.data():a.text() for a, _ in m.candidates}
            self.assertIn("Newer", labels[self.cap])
            self.assertIn("Older", labels[self.base])
            self.assertEqual(self.w.title_for(self.cap), "Cap")
            m.close()
        m = self.menu([self.cap, self.plate])
        self.assertTrue(all("Older" not in a.text() and "Newer" not in a.text() for a, _ in m.candidates))
        self.assertEqual(self.before, self.snapshot())

    def test_standalone_imported_line_arc_pair_and_filtered_out_action(self):
        line = self.add("Trace", Part.makeLine(Vector(0, 0, 0), Vector(10, 0, 0)))
        arc = self.add("Turn", Part.makeCircle(5, Vector(5, 0, 0), Vector(0, 0, 1), 0, 180))
        self.w.sync()
        self.w.select("")
        before = self.snapshot()
        m = self.menu([arc, line])
        actions = {a.data():a for a, _ in m.candidates}
        self.assertIn("Newer", actions[arc].text())
        self.assertIn("Older", actions[line].text())
        m.search.setText("Trace")
        actions[arc].trigger()
        self.assertFalse(self.view.selected)
        m.choose_unique()
        self.assertEqual(self.view.selected, line)
        self.assertEqual(before, self.snapshot())
