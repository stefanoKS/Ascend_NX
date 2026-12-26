"""Select the exact crossing rail of a wrapped Through Curve Mesh."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory

from FreeCAD import Vector
import Part
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox

from core.design import index, packed_shape
from core.frames import ABS
from core.model import Document
from tests.command_windows.test_host import WindowCase
from tests.curve_inputs import test_station_transitions as stations
from . import test_through_ui as through


class StationWindow(WindowCase):
    """Shared view and pointer actions for periodic station selections."""

    rule = stations.StationTransitions.rule
    line = through.ThroughUI.line
    preview = through.ThroughUI.preview
    edit = through.ThroughUI.edit

    def setUp(self):
        super().setUp()
        self.w.resize(1440, 880)
        self.bar = self.w.intent

    def state(self):
        return self.d.state(), self.d.depth

    def orient(self):
        self.w.view.orient(ABS.offset((0, 0, 0), (.87, .43, .19)))
        self.w.view.fit()
        self.pump()

    def rings(self):
        return [self.d.create("curve_circle", f"Ring {z}", radius=10, z=z) for z in (0, 20)]

    def start(self, kind, **values):
        self.before = self.state()
        p = through.ThroughUI.start(self, kind, **values)
        self.orient()
        return p

    def tap(self, xyz, expected):
        view = self.w.view
        pos = view.project(xyz).toPoint()
        self.assertIn(expected, view.scene.hits(view, pos, "edge"))
        QTest.mousePress(view, Qt.LeftButton, Qt.NoModifier, pos)
        QTest.mouseRelease(view, Qt.LeftButton, Qt.NoModifier, pos)
        self.pump()
        popup = getattr(self.w, "popup", None)
        if popup and popup.isVisible():
            action = next(a for a in popup.actions() if a.data() == expected)
            QTest.mouseClick(popup, Qt.LeftButton, pos=popup.actionGeometry(action).center())
            self.pump()

    def reopen(self, uid):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "stations.FCStd"
        self.d.save(path)
        self.w.replace(Document.open(path))
        self.d = self.w.doc
        self.orient()
        return index(self.d.design[self.d.target]["features"])[uid]["args"]


class MeshOriginPicks(StationWindow):
    def rails(self, count=3):
        return [self.line((x, y, 0), (x, y, 20))
                for x, y in ((-10, 0), (0, -10), (10, 0), (0, 10))[:count]]

    def mesh(self, rails, **settings):
        p = self.start("curve_mesh", sections=self.rings(), guides=rails, output="Solid", **settings)
        self.click(p.edge_collectors["guide"])
        self.rule("Connected")
        return p

    def quadrant(self, p, x, y):
        # The same cylinder can have four different first patches.
        # A 90-degree cylindrical face has mean x and y of ±2R/π.
        shape = self.preview(p)
        self.assertTrue(shape.isValid())
        self.assertAlmostEqual(shape.Volume, 2000 * pi, places=4)
        center = shape.Faces[0].CenterOfMass
        self.assertAlmostEqual(center.x, x * 20 / pi, places=5)
        self.assertAlmostEqual(center.y, y * 20 / pi, places=5)
        self.assertAlmostEqual(center.z, 10)

    def test_reversed_row_and_consumed_rail_switch_after_reopen(self):
        rails = self.rails()
        north = self.line((0, 10, 20), (0, 10, 0))
        p = self.mesh(rails, auto_orient=False)
        self.tap((0, 10, 5), north + ":Edge1")
        self.assertFalse(p.ok.isEnabled())
        self.click(p.guide_order.flip)
        self.assertEqual(p.proposed["guide_reverse_rows"], [4])
        self.quadrant(p, -1, -1)
        key = north + ":" + p.proposed["guide_keys"][3]
        self.click(p.pick_origin)
        self.assertTrue(self.bar.isHidden())
        self.tap((0, 10, 15), north + ":Edge1")
        self.assertEqual(p.value("wrap_origin"), key)
        self.quadrant(p, -1, 1)
        self.assertEqual(self.state(), self.before)
        uid = p.change.uid
        self.click(p.ok)
        self.assertEqual(self.d.depth, self.before[1] + 1)
        self.d.undo()
        self.assertEqual(self.state(), self.before)
        self.d.redo()
        self.assertEqual(self.reopen(uid)["wrap_origin"], key)
        self.assertNotIn(rails[2], self.d.active.outputs)
        before = self.state()
        p = self.edit(uid)
        self.quadrant(p, -1, 1)
        self.click(p.pick_origin)
        self.assertNotIn(uid, self.w.scene_ids)
        self.assertIn(rails[2], self.w.scene_ids)
        self.tap((10, 0, 6), rails[2] + ":Edge1")
        self.quadrant(p, 1, 1)
        self.assertEqual(p.value("wrap_origin"), rails[2])
        self.click(p.ok)
        self.assertEqual(self.d.depth, before[1] + 1)
        self.d.undo()
        self.assertEqual(self.state(), before)
        self.d.redo()
        saved = self.reopen(uid)
        self.assertEqual(saved["wrap_origin"], rails[2])
        self.assertEqual(saved["guide_reverse_rows"], [4])
        self.assertEqual(saved["guide_keys"][3], key.partition(":")[2])

    def test_shared_owner_requires_the_selected_member_and_rejects_stale_options(self):
        rails = self.rails(2)
        curves = Part.makeCompound([Part.makeLine(Vector(x, y, 0), Vector(x, y, 20))
                                    for x, y in ((10, 0), (0, 10), (16, 2))])
        owner = self.d.create("imported", "Three lines", brep=packed_shape(curves))
        p = self.mesh(rails)
        self.tap((10, 0, 5), owner + ":Edge1")
        self.click(p.station_edit.buttons["guides"][0])
        self.tap((0, 10, 5), owner + ":Edge2")
        east, north = [owner + ":" + key for key in p.proposed["guide_keys"][2:]]
        self.assertNotEqual(east, north)
        self.click(self.bar.options)
        draft = self.bar.source_row().options_dialog
        draft.rule.setCurrentIndex(draft.rule.findData("Chain"))
        self.click(p.pick_origin)
        self.click(draft.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(p.active, "wrap_origin")
        self.assertEqual(p.collector.rules["guides"], "Connected")
        self.tap((0, 10, 5), owner + ":Edge2")
        self.assertEqual(p.value("wrap_origin"), north)
        self.quadrant(p, -1, 1)
        self.click(p.pick_origin)
        previous = p.change
        self.w.select(owner)
        self.assertIs(p.change, previous)
        self.tap((16, 2, 5), owner + ":Edge3")
        self.assertIs(p.change, previous)
        self.assertEqual(p.value("wrap_origin"), north)
        self.tap((10, 0, 5), owner + ":Edge1")
        self.assertEqual(p.value("wrap_origin"), east)
        self.quadrant(p, 1, 1)
        self.click(p.cancel)
        self.assertEqual(self.state(), self.before)
        self.click(self.open("block").cancel)
        self.assertFalse(self.w.view.selection_marks)

    def test_stop_uses_only_the_retained_interval_of_the_same_source_edge(self):
        rails = self.rails()
        curves = Part.makeCompound([Part.makeLine(Vector(0, 10, -10), Vector(0, 10, 30)),
                                    *[Part.makeLine(Vector(-4, 10, z), Vector(4, 10, z))
                                      for z in (-2, 22)]])
        owner = self.d.create("imported", "Trimmed north rail", brep=packed_shape(curves))
        p = self.mesh(rails)
        # Only the two cutters on the selected source should limit the span.
        self.w.view.hidden.update(p.value("sections"))
        p.collector.set_selection_options({"stop_at_intersection": True})
        self.w.display()
        self.tap((0, 10, 5), owner + ":Edge1")
        self.quadrant(p, -1, -1)
        key = owner + ":" + p.proposed["guide_keys"][3]
        self.click(p.pick_origin)
        previous = p.change
        self.tap((0, 10, 26), owner + ":Edge1")
        self.assertIs(p.change, previous)
        self.assertEqual(p.value("wrap_origin"), "")
        self.tap((0, 10, 5), owner + ":Edge1")
        self.assertEqual(p.value("wrap_origin"), key)
        self.quadrant(p, -1, 1)
        self.click(p.cancel)
        self.assertEqual(self.state(), self.before)

    def test_swapped_families_keep_closed_paths_out_of_the_rail_menu(self):
        rings, rails = self.rings(), self.rails(4)
        p = self.start("curve_mesh", sections=rails[:3], guides=rings[:1], output="Solid")
        self.click(p.edge_collectors["section"])
        self.rule("Connected")
        self.tap((0, 10, 10), rails[3] + ":Edge1")
        self.click(p.edge_collectors["guide"])
        self.rule("Connected")
        self.tap((6, 8, 20), rings[1] + ":Edge1")
        self.quadrant(p, -1, -1)
        box = p.fields["wrap_origin"]
        self.assertTrue(p.proposed["guide_keys"][1])
        self.assertEqual(box.count(), 5)  # Default and four open primaries.
        self.click(p.pick_origin)
        previous = p.change
        self.tap((6, 8, 20), rings[1] + ":Edge1")
        self.assertIs(p.change, previous)
        self.tap((0, 10, 10), rails[3] + ":Edge1")
        self.assertEqual(p.value("wrap_origin"), rails[3] + ":" + p.proposed["section_keys"][3])
        self.quadrant(p, -1, 1)
        self.click(p.pick_origin)
        self.assertFalse(p.collector.show_result)
        QTest.keyClick(box, Qt.Key_Up)
        self.pump()
        self.assertTrue(p.collector.show_result)
        self.assertEqual(p.value("wrap_origin"), rails[2])
        self.quadrant(p, 1, 1)
        uid = p.change.uid
        self.click(p.ok)
        self.d.revise(rails[2], z2=25)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 2000 * pi, places=4)
        before = self.state()
        with self.assertRaisesRegex(ValueError, "unique crossing"):
            self.d.revise(rails[2], z2=13)
        self.assertEqual(self.state(), before)

    def test_joined_rail_remains_unsupported_in_wrapped_mode(self):
        rails = self.rails()
        first = self.line((0, 10, 0), (0, 10, 10))
        last = self.line((0, 10, 10), (0, 10, 20))
        p = self.mesh(rails)
        self.rule("Chain")
        self.tap((0, 10, 5), first + ":Edge1")
        self.assertFalse(p.ok.isEnabled())
        self.tap((0, 10, 15), last + ":Edge1")
        self.assertEqual(len(p.value("guides")), 4)
        self.assertIn("single-edge", p.feedback.text())
        self.assertFalse(p.ok.isEnabled())
        self.assertEqual(p.fields["wrap_origin"].count(), 4)  # Default and the three open rails.
        self.click(p.cancel)
        self.assertEqual(self.state(), self.before)
