"""Exercise common window, preview, selection and assembly links off screen."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from assembly import actions
from core.design import index
from core.frames import ABS, Frame
from core.model import Document
from core.organize import remove
from structures.schedule import cuts
from ui.commands.applications.fabrication_tasks import StructureTask
from ui.view import VIEWS
from ui.window import Window


class StructureWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = w = Window()
        self.d = w.doc
        w.resize(1560, 860)
        w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def task(self, term):
        self.w.search(term)
        self.app.processEvents()
        t = self.w.editor
        self.assertIsInstance(t, StructureTask)
        return t

    def click(self, button):
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def accept(self):
        t = self.w.editor
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        uid = t.change.uid
        self.click(t.ok)
        self.assertIsNone(self.w.editor)
        return uid

    def action(self, text):
        buttons = self.w.editor.findChildren(QPushButton)
        self.click(next(b for b in buttons if b.text() == text))

    def point(self, xyz):
        w = self.w
        QTest.mouseClick(w.view, Qt.MouseButton.LeftButton, pos=w.view.project(xyz).toPoint())
        self.app.processEvents()
        if getattr(w, "popup", None) and w.popup.isVisible():
            w.popup.actions()[1].trigger()
            w.popup.close()
            self.app.processEvents()

    def test_seam_picks_intervals_preview_cancel_edit_and_undo(self):
        w, d = self.w, self.d
        web = d.create("block", "Web", length=80, width=4, height=28, x=10, y=28, z=4)
        base = d.create("block", "Plate", length=100, width=60, height=4)
        w.sync()
        before = d.state(), d.depth
        original = w.filter.currentData()
        t = self.task("Fillet Weld")
        w.view.orient(VIEWS["Isometric"])
        self.app.processEvents()
        self.action("Pick seam")
        self.assertEqual(w.filter.currentData(), "edge")
        self.point((50, 28, 4))
        self.assertEqual(t.value("source"), web)
        self.assertIn("faces", t.value("edge_seed"))
        self.action("Pick support")
        self.point((50, 10, 4))
        self.assertEqual(t.value("other"), base)
        self.assertEqual(t.value("support"), "Top")
        self.assertEqual(w.filter.currentData(), original)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        t.set_value("intermittent", True)
        t.set_value("pitch", 8)
        self.assertFalse(t.ok.isEnabled())
        self.assertFalse(any(item.get("preview") for item in w.scene_ids.values()))
        t.set_value("pitch", 20)
        self.assertIn("4 beads", t.feedback.text())
        self.assertEqual((d.state(), d.depth), before)
        uid = self.accept()
        self.assertEqual(len(d.active.shapes[uid].Solids), 4)
        saved = d.state(), d.depth
        w.select(uid)
        w.command("edit")
        t = w.editor
        self.assertEqual(t.uid, uid)
        t.set_value("count", 2)
        self.assertIn("2 beads", t.feedback.text())
        self.action("Pick seam")
        self.click(t.cancel)
        self.assertEqual(w.filter.currentData(), original)
        self.assertEqual((d.state(), d.depth), saved)
        d.undo()
        self.assertEqual(d.state(), before[0])

    def test_cut_list_batch_edit_trims_roll_and_grade_atomic_undo(self):
        d, w = self.d, self.w
        t = self.task("Frame Member")
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        t.set_value("section_type", "Channel")
        t.set_value("mark", "Run A")
        self.assertTrue(t.fields["flange"].isVisible())
        a = self.accept()
        b = d.create(
            "frame_member", "Run B", points=[[0, 60, 0], [90, 60, 0]], section_type="Flat bar"
        )
        w.sync()
        before = d.state(), d.depth
        t = self.task("Cut List")
        self.assertFalse(t.ok.isEnabled())
        self.assertEqual(t.table.rowCount(), 2)
        t.table.selectRow(0)
        t.set_value("wall", "3 mm")
        t.set_value("end_trim", "5 mm")
        self.assertEqual(t.table.item(0, 3).text(), "115")
        t.table.selectRow(1)
        t.set_value("grade", "Billet")
        t.set_value("roll", "90 deg")
        t.set_value("width", 0)
        self.assertFalse(t.ok.isEnabled())
        t.set_value("width", 10)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        t.table.selectRow(0)
        self.assertEqual(t.value("wall"), "3 mm")
        self.assertEqual((d.state(), d.depth), before)
        self.accept()
        self.assertEqual(d.depth, before[1] + 1)
        self.assertAlmostEqual(d.active.shapes[a].BoundBox.XLength, 115)
        self.assertAlmostEqual(d.active.shapes[b].BoundBox.ZLength, 10)
        self.assertEqual([r["grade"] for r in cuts(d.model)], ["", "Billet"])
        d.undo()
        self.assertEqual(d.state(), before[0])

    def test_plane_trim_and_xy_input_in_work_part(self):
        d, w = self.d, self.w
        t = self.task("Frame Member")
        t.set_value("points", [[0, 0, 0]])
        self.assertFalse(t.ok.isEnabled())
        w.view.camera = ABS
        w.view.focus = (0, 0, 0)
        w.view.scale = 2
        self.action("Append XY point")
        self.point((120, 0, 0))
        uid = self.accept()
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 208 * 120, delta=100)
        w.select(uid)
        t = self.task("Trim Member")
        self.assertEqual(t.value("target"), uid)
        t.set_value("offset", 10)
        cut = self.accept()
        self.assertAlmostEqual(d.active.shapes[cut].BoundBox.XMin, 10, places=4)
        self.assertNotIn(uid, d.active.outputs)
        self.assertEqual(cuts(d.model)[0]["uid"], uid)

    def test_spot_supports_through_face_controls(self):
        d, w = self.d, self.w
        a = d.create("block", "Upper", length=100, width=60, height=2, z=4)
        b = d.create("block", "Lower", length=100, width=60, height=4)
        w.sync()
        t = self.task("Spot Weld")
        for title, fid, z in (("Pick first face", a, -1), ("Pick second face", b, 1)):
            self.action(title)
            sub = next(
                i
                for i, f in enumerate(d.active.shapes[fid].Faces, 1)
                if abs(f.normalAt(0, 0).z - z) < 1e-7
            )
            w.select(f"{fid}:Face{sub}")
        w.view.orient(ABS)
        self.action("Place first spot")
        self.point((20, 20, 4))
        t.set_value("count", 3)
        self.assertIn("3 spots", t.feedback.text())
        self.assertEqual(len(w.view.overlay.rings), 3)
        first = t.change.model.parts[d.target].structures[t.change.uid]["centers"][0]
        self.assertAlmostEqual(first[0], 20, delta=0.2)
        self.assertAlmostEqual(first[1], 20, delta=0.2)
        t.set_value("pitch", 2)
        self.assertFalse(w.view.overlay.rings)
        t.set_value("pitch", 20)
        uid = self.accept()
        self.assertIsNone(w.view.overlay)
        self.assertEqual(len(d.active.shapes[uid].Solids), 5)
        self.assertEqual(list(d.active.outputs), [uid])

    def test_assembly_weld_rejects_a_broken_joint_and_prunes_on_repick(self):
        d, w = self.d, self.w
        base = d.create("block", "Plate", length=100, width=60, height=4)
        path = d.commit(actions.add_component(d, "Web", frame=Frame((10, 28, 4))))
        d.make_work_part(path)
        web = d.create("block", "Wall", length=80, width=4, height=28)
        d.make_work_part("")
        w.sync()
        t = self.task("Fillet Weld")
        w.view.orient(VIEWS["Isometric"])
        self.app.processEvents()
        self.action("Pick seam")
        self.point((50, 28, 4))
        t.set_value("other", base)
        t.set_value("support", "Top")
        self.assertEqual(len(t.staged), 1)
        weld = self.accept()
        helper = d.active.structures[weld]
        self.assertAlmostEqual(helper["length"], 80)
        parents = d.active.parents[weld]
        self.assertEqual(len(parents), 2)
        self.assertEqual(d.active.outputs[parents[0]]["args"]["feature"], web)
        before = d.state()
        with self.assertRaises(ValueError):
            actions.move(d, path, Frame((10, 28, 4.2)))
        self.assertEqual(d.state(), before)
        d.commit(actions.move(d, path, Frame((15, 28, 4))))
        w.sync()
        w.select(weld)
        w.command("edit")
        t = w.editor
        self.action("Pick seam")
        candidates = w.view.candidates(w.view.project((50, 32, 4)).toPoint())
        self.assertTrue(any(uid.startswith(path+"@"+web+":Edge") for uid in candidates))
        self.assertFalse(any(uid.startswith(weld+":") for uid in candidates))
        self.point((50, 32, 4))
        self.assertEqual(self.accept(), weld)
        self.assertTrue(w.selection.accepts(weld+":Edge2"))
        self.assertNotIn(parents[0], d.active.shapes)
        self.assertEqual(len(d.design[d.target]["features"]), 3)

    def test_nested_path_cancel_move_reopen_cleanup_and_reuse(self):
        w, d = self.w, self.d
        outer = d.commit(
            actions.add_component(d, "Station", frame=ABS.offset((80, 30, 10), (0, 0, pi / 2)))
        )
        d.make_work_part(outer)
        inner = d.commit(actions.add_component(d, "Guide", frame=Frame((10, 0, 0))))
        path = outer + "/" + inner
        d.make_work_part(path)
        rail = d.create("block", "Support", length=115, width=25, height=8)
        edge = next(
            i for i, e in enumerate(d.active.shapes[rail].Edges, 1) if e.BoundBox.XLength > 100
        )
        d.make_work_part("")
        w.sync()
        before = d.state(), d.depth

        def pick():
            t = self.task("Frame Member")
            self.action("Pick edge")
            w.select(f"{path}@{rail}:Edge{edge}")
            self.assertTrue(t.ok.isEnabled(), t.feedback.text())
            self.assertEqual(len(t.staged), 1)
            return t

        t = pick()
        self.click(t.cancel)
        self.assertEqual((d.state(), d.depth), before)
        w.view.selected = ""
        pick()
        m = self.accept()
        (helper,) = d.active.parents[m]
        self.assertTrue(d.active.outputs[helper]["construction"])
        self.assertAlmostEqual(d.active.shapes[m].BoundBox.YLength, 115)
        d.commit(actions.move(d, outer, Frame((20, 30, 40))))
        self.assertAlmostEqual(d.active.shapes[m].BoundBox.XLength, 115)
        self.assertAlmostEqual(d.active.shapes[m].BoundBox.XMin, 30)
        with TemporaryDirectory() as folder:
            native = Path(folder, "Linked.FCStd")
            d.save(native)
            fresh = Document.open(native)
            self.addCleanup(fresh.close)
            self.assertEqual(fresh.active.parents[m], [helper])
            fresh.export_step(native.with_suffix(".step"))
            restored, _ = Document.from_step(native.with_suffix(".step"))
            self.addCleanup(restored.close)
            self.assertEqual(sum(len(i["shape"].Solids) for i in restored.model.scene()), 2)
        d.commit(remove(d, m))
        self.assertNotIn(helper, d.active.shapes)
        d.undo()
        d.create("frame_member", "Reuse", source=helper, offset_y=50)
        d.commit(remove(d, m))
        self.assertIn(helper, d.active.shapes)
        self.assertNotIn("structure_owner", index(d.design[d.target]["features"])[helper])
