"""Nested native insertion, parameter ownership and context navigation."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtWidgets import QApplication

from annotations3d import records as annotations
from assembly import actions
from assembly.components import insert
from assembly import links
from core.frames import ABS, Frame
from core.model import Document
from ui.window import Window


def linked_product(d):
    d.parameter("XY", "length", 4)
    d.parameter("Web", "length", 4)
    top = d.add("plane", "Upper", mode="offset", plane="ABS.XY", distance="Web")
    d.create("block", "Web", height="Web", width=12, length=10)
    plane = d.commit(links.publish(d, "Start", top))
    web = d.commit(links.publish(d, "Wall thickness", "=Web"))
    child = d.commit(actions.add_component(d, "Die", frame=Frame((0, 0, 10))))
    d.make_work_part(child)
    local = d.add("csys", "Local")
    datum = d.commit(links.link(d, "Stock start", "", interface=plane))
    d.commit(links.link(d, "StockThickness", "", interface=web))
    d.create("block", "Follower", plane=datum, length=18, width=6, height="StockThickness")
    d.make_work_part("")
    d.commit(actions.constrain(d, "Planar", child, "", local + ".XY", "ABS.XY", distance=10))
    return child


class Insert(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.folder = TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.source = Document()
        self.addCleanup(self.source.close)
        linked_product(self.source)
        path = Path(self.folder.name, "Plate.FCStd")
        self.source.save(path)
        self.staged = insert.stage(path)
        self.d = Document()
        self.addCleanup(self.d.close)

    def test_import_twice_and_remap_published_expressions(self):
        d = self.d
        d.parameter("Web", "length", 20)
        d.parameter("XY", "length", 12)
        d.parameter("StockThickness", "length", 30)
        for i in (2, 3):
            key = d.commit(insert.insert(d, self.staged, "Assembly", Frame((i * 100, 2, 3))))
            child = next(k for k in d.model.world if k.startswith(key + "/"))
            rec = d.design[d.model.owners[child]]
            self.assertEqual(rec["linked_parameters"][0]["name"], f"StockThickness_{i}")
            self.assertEqual(len(rec["datums"]), 1)
            self.assertEqual(len(d.design[d.model.owners[key]]["datums"]), 1)
            self.assertEqual(d.design[d.model.owners[key]]["mates"][0]["remote"], "ABS.XY")
            fid = rec["features"][-1]["id"]
            self.assertAlmostEqual(d.model.at(child).shapes[fid].Volume, 432)

    def test_annotation_ids_paths_and_control_references_follow_each_import(self):
        s = self.source
        root = s.design["root"]["features"][0]["id"]
        target = "@" + root
        child = next(iter(s.model.occurrences))
        body = s.design[s.model.owners[child]]["features"][-1]["id"]
        dim = s.commit(
            annotations.plan(
                s, "annotation_dimension", "Web extent", target=target, measure="Length Z"
            )
        )
        s.commit(
            annotations.plan(
                s, "linked_annotation", "Dependent", target=child + "@" + body, source=dim
            )
        )
        datum = s.commit(
            annotations.plan(s, "inspection_datum", "Datum", target=target, label="A", face="Top")
        )
        s.commit(
            annotations.plan(
                s,
                "feature_control",
                "Control",
                target=target,
                face="Right",
                control="Perpendicularity",
                primary=datum,
            )
        )
        file = Path(self.folder.name, "Annotated.FCStd")
        s.save(file)
        source = insert.stage(file)
        d = self.d
        d.parameter("Web", "length", 25)
        for x in (20, 70):
            first = d.commit(insert.insert(d, source, "Repeated", Frame((x, 0, 0))))
            rows = [r for r in d.model.annotations.values() if r["target"].startswith(first)]
            self.assertEqual(len(rows), 4)
            self.assertEqual(rows[1]["source"], rows[0]["id"])
            self.assertEqual(rows[-1]["primary"], rows[-2]["id"])
            self.assertFalse(annotations.issues(d.model))
        self.assertEqual(len(d.model.annotations), 8)
        d.parameter("Web_2", "length", 8)
        linked = [r for r in d.model.annotations.values() if r["kind"] == "linked_annotation"]
        self.assertIn("8.000 mm", linked[0]["text"])
        self.assertIn("4.000 mm", linked[1]["text"])

    def test_snapshot_inside_repeated_work_part_is_local_exact_and_independent(self):
        d = self.d
        host = d.commit(insert.insert(d, self.staged, "Source", Frame((40, 8, 3))))
        receiver = next(p for p in d.model.world if p.startswith(host + "/"))
        donor = d.design[d.model.owners[host]]["features"][0]["id"]
        d.make_work_part(receiver)
        w = Window(d)
        try:
            w.show()
            w.command("geometry_link")
            task = w.editor
            task.set_value("path", host)
            task.set_value("item", donor)
            task.set_value("snapshot", True)
            task.set_value("construction", False)
            self.assertTrue(task.ok.isEnabled(), task.feedback.text())
            self.assertIn("snapshot", task.feedback.text())
            uid = task.change.uid
            task.ok.click()
            record = d.design[d.target]["features"][-1]
            self.assertEqual(record["op"], "imported")
            self.assertEqual(set(record["args"]), {"brep"})
            self.assertAlmostEqual(d.active.shapes[uid].BoundBox.ZMin, -10)
            d.parameter("Web", "length", 6)
            self.assertAlmostEqual(d.active.shapes[uid].Volume, 480)
            self.assertAlmostEqual(d.model.at(host).shapes[donor].Volume, 720)
            d.make_work_part(host)
            consumer = d.design[d.model.owners[receiver]]["features"][1]["id"]
            before = d.state()
            with self.assertRaisesRegex(ValueError, "Circular"):
                links.link(d, "Cycle", receiver, consumer)
            self.assertEqual(d.state(), before)
            file = Path(self.folder.name, "Snapshot.FCStd")
            d.save(file)
            reopened = Document.open(file)
            self.addCleanup(reopened.close)
            self.assertAlmostEqual(reopened.model.at(receiver).shapes[uid].Volume, 480)
        finally:
            w.cancel()
            d.saved = d.state()
            w.close()
            self.app.processEvents()

    def test_ambiguous_root_needs_explicit_use_and_nested_relink_resets_confirmation(self):
        d = self.d
        key = d.commit(insert.insert(d, self.staged, "Same", ABS))
        second = d.commit(
            actions.add_component(d, "Same", d.model.owners[key], frame=Frame((50, 0, 0)))
        )
        receiver = next(k for k in d.model.world if k.startswith(second + "/"))
        d.set_loaded([second], False)
        w = Window(d)
        try:
            w.show()
            w.command("associations")
            panel = w.editor
            self.assertIsNone(panel.selected_pair())
            panel.follow()
            self.assertEqual(d.work, "")
            panel.uses.setCurrentIndex(2)
            self.assertEqual(panel.selected_pair(), (second, receiver))
            panel.follow()
            self.assertEqual(d.work, second)
            self.assertNotIn(second, d.model.unloaded)
            w.command("associations")
            w.editor.relink()
            panel = w.editor
            self.assertEqual(d.work, receiver)
            self.assertEqual(panel.value("path"), second)
            self.assertFalse(panel.ok.isEnabled())
            panel.set_value("verified", True)
            self.assertTrue(panel.ok.isEnabled(), panel.feedback.text())
            panel.set_value("path", key)
            self.assertFalse(panel.value("verified"))
            self.assertFalse(panel.ok.isEnabled())
            panel.set_value("path", second)
            panel.set_value("verified", True)
            panel.ok.click()
            self.assertIsNone(w.editor)
            ctx = d.design[d.target]["features"][0]["args"]["context"]
            self.assertEqual(ctx["base"], d.model.owners[second])
            self.assertEqual(ctx["origin"], [])
        finally:
            w.cancel()
            d.saved = d.state()
            w.close()
            self.app.processEvents()

    def test_association_manager_follows_nested_shared_instance(self):
        d = self.d
        key = d.commit(insert.insert(d, self.staged, "First", Frame((100, 2, 3))))
        copy = d.commit(
            actions.add_component(d, "Second", d.model.owners[key], frame=Frame((200, 0, 0)))
        )
        child = next(k for k in d.model.world if k.startswith(copy + "/"))
        d.make_work_part(child)
        w = Window(d)
        try:
            w.show()
            w.command("associations")
            self.app.processEvents()
            w.editor.follow()
            self.assertEqual(d.work, copy)
        finally:
            w.cancel()
            d.saved = d.state()
            w.close()
            self.app.processEvents()
