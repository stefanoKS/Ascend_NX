"""Replace from an actual file without switching or modifying the active document."""

from math import dist, pi
from unittest.mock import patch

import FreeCAD as App
import Part
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from assembly import actions as a
from assembly.components import insert
from annotations3d import records as annotations
from assembly.components.replacement_source import prepare
from core.model import Document
from core.frames import Frame, ABS
from core.display import reference_set, assign_reference_set
from core.design import index
from tests.accept_assembly.trial import Trial, volume
from tests.mate_options.test_values import Panel
from tests.packaging.test_insert import linked_product
from verification.actions import roundtrip, undo_redo


class External(Trial, Panel):
    def test_shared_work_parent_links_annotations_and_unsaved_edits(self):
        d = self.d
        native = self.folder / "Web.FCStd"
        source = self.new_doc()
        nested = linked_product(source)
        body = source.design[source.model.owners[nested]]["features"][-1]["id"]
        source.commit(
            annotations.plan(
                source,
                "annotation_dimension",
                "New gauge",
                target=nested + "@" + body,
                measure="Length Z",
            )
        )
        source.save(native)
        base = self.add("Carrier", (10, 0, 0))
        d.make_work_part(base)
        item = self.stock("Inner")
        path = base + "/" + item
        d.make_work_part("")
        other = self.add("Shared", (60, 0, 0), d.model.owners[base])
        current = next(iter(d.model.at(path).outputs))
        old = d.commit(
            annotations.plan(
                d,
                "annotation_dimension",
                "Old size",
                target=path + "@" + current,
                measure="Length Z",
            )
        )
        d.save(self.folder / "Project.FCStd")
        d.parameter("Web", "length", 20)
        self.show(d)
        self.w.switch_work(base)
        before = d.state()
        self.w.select_occurrence(path)
        self.w.command("replace_component")
        p = self.w.editor
        self.browse(p, native)
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("shared", p.feedback.text().lower())
        self.assertIn("selected replacement", p.source_notice.text())
        self.assertIn("Web → Web_2", p.source_notice.text())
        p.set_value("shared", True)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertIn("Old size", p.transfer.solved.text())
        self.assertIn("3D annotation", p.feedback.text())
        self.assertFalse(d.model.annotations[old]["errors"])
        self.click(p.ok)
        self.assertIs(self.w.doc, d)
        self.assertTrue(d.dirty)
        self.assertEqual(d.work, base)
        self.assertEqual(d.model.owners[path], d.model.owners[other + "/" + item])
        self.assertTrue(d.model.annotations[old]["errors"])
        undo_redo(d, before)
        d.parameter("Web_2", "length", 7)

        def inspect(doc):
            self.assertEqual(len(doc.model.annotations), 2)
            imported = next(r for r in doc.model.annotations.values() if r["name"] == "New gauge")
            self.assertTrue(imported["target"].startswith(path + "/"))
            self.assertIn("7.000 mm", imported["text"])
            self.assertFalse(imported["errors"])
            self.assertAlmostEqual(volume(doc, path), 10 * 12 * 7)
            self.assertAlmostEqual(volume(doc, other + "/" + item), 10 * 12 * 7)
            self.assertEqual(doc.meta["parameters"]["Web"][1], 20)

        inspect(d)
        roundtrip(d, inspect)

    def test_step_reference_pick_on_unaccepted_geometry_replaces_atomically(self):
        d = self.d
        source = self.new_doc()
        source.create("cylinder", "Sleeve", x=4, y=2, diameter=8, height=10)
        step = self.folder / "Sleeve.step"
        source.export_step(step)
        old = self.add("Legacy", (-20, 0, 0))
        d.make_work_part(old)
        original = d.create("cylinder", "Core", diameter=6, height=8)
        d.make_work_part("")
        follower = self.add("Pin")
        d.make_work_part(follower)
        d.create("cylinder", "Gauge", diameter=1, height=1)
        d.make_work_part("")
        mid = d.commit(
            a.constrain(d, "Coaxial", follower, old, "ABS.Z", original + ".Axis", name="Bore")
        )
        before = d.state()
        self.show(d)
        p = self.panel("replace_component", old)
        self.browse(p, step)
        self.assertFalse(p.ok.isEnabled())
        self.assertIsNone(p.change)
        self.assertIn("Picking geometry only", p.feedback.text())
        preview = p.transfer.pick
        temp = preview.uid
        self.assertNotIn(temp, d.model.owners)
        self.assertEqual(preview.model.world[temp].o, (-20, 0, 0))
        self.assertEqual(d.state(), before)
        self.click(p.cancel)
        self.assertEqual(d.state(), before)
        self.assertFalse(any(s.startswith(temp) for s in self.w.scene_ids))
        self.assertTrue(any(s.startswith(old) for s in self.w.scene_ids))
        p = self.panel("replace_component", old)
        self.browse(p, step)
        step.unlink()
        preview = p.transfer.pick
        temp = preview.uid
        state = preview.model.at(temp)
        fid = next(iter(state.outputs))
        self.w.set_filter("edge")
        view = self.w.view
        view.orient(ABS.offset((0, 0, 0), (0.6, 0.1, 0)))
        view.fit()
        field = mid + "_remote"
        self.app.processEvents()
        self.assertEqual(p.active, field)
        view.repaint()
        hit = None
        for i, edge in enumerate(state.shapes[fid].Edges, 1):
            if not isinstance(edge.Curve, Part.Circle):
                continue
            for t in (0.31, 0.48, 0.72, 0.17):
                point = tuple(
                    edge.valueAt(
                        edge.FirstParameter + (edge.LastParameter - edge.FirstParameter) * t
                    )
                )
                pos = view.project(preview.model.world[temp].point(point)).toPoint()
                if list(view.candidates(pos)) == [f"{temp}@{fid}:Edge{i}"]:
                    hit = pos
                    break
            if hit is not None:
                break
        self.assertIsNotNone(hit)
        QTest.mouseClick(view, Qt.LeftButton, pos=hit)
        self.app.processEvents()
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertIn(".Axis ", p.value(field))
        self.assertNotIn(temp, p.change.model.owners)
        self.assertIsNone(p.transfer.pick)
        self.assertEqual(d.state(), before)
        self.assertLess(dist(p.change.model.world[follower].o, (-16, 2, 0)), 1e-6)
        self.click(p.ok)
        self.assertEqual(len(d.model.occurrences), 2)
        self.assertNotIn(temp, d.model.owners)
        self.assertAlmostEqual(volume(d, old), 160 * pi, places=6)
        self.assertLess(dist(d.model.world[follower].o, (-16, 2, 0)), 1e-6)
        undo_redo(d, before)
        roundtrip(d)

    def browse(self, p, path, accept=True):
        """Exercise the real modal STEP report. Mock only the platform file chooser."""
        prompts = []
        timer = QTimer()

        def answer():
            dialog = QApplication.activeModalWidget()
            if isinstance(dialog, QMessageBox):
                prompts.append((dialog.windowTitle(), dialog.text()))
                choice = dialog.button(QMessageBox.Ok if accept else QMessageBox.Cancel)
                if choice is not None:
                    choice.click()
                else:
                    dialog.reject()

        timer.timeout.connect(answer)
        timer.start(5)
        try:
            with patch.object(QFileDialog, "getOpenFileName", return_value=(str(path), "")):
                self.click(p.browse)
        finally:
            timer.stop()
        return prompts

    def assembly(self, path):
        source = self.new_doc()
        source.parameter("Span", "length", 6)
        top = source.create("block", "Pad", length=13, width=6, height="Span")
        pin = source.commit(a.add_component(source, "Pin", frame=Frame((2, 3, 6))))
        source.make_work_part(pin)
        source.create("cylinder", "Pin", diameter=2, height=4)
        source.make_work_part("")
        peer = source.commit(
            a.add_component(source, "Peer", source.model.owners[pin], frame=Frame((11, 3, 6)))
        )
        for k in (pin, peer):
            source.commit(
                a.constrain(source, "Align", k, "", "ABS.XY", top + ".Top", name="On plate")
            )
        source.commit(reference_set(source, "Base", [top]))
        source.commit(assign_reference_set(source, pin, ""))
        if path.suffix.lower() == ".fcstd":
            source.save(path)
        else:
            source.export_step(path, units="in")
        return source

    def test_native_assembly_repeated_with_editable_history_and_mate_transfer(self):
        d = self.d
        path = self.folder / "New support.FCStd"
        source = self.assembly(path)
        original = path.read_bytes()
        d.parameter("Span", "length", 29)
        left, right = self.pair()
        rider = self.stock("Rider", (-20, 0, 0), height=1)
        seat = d.commit(
            a.constrain(
                d,
                "Align",
                rider,
                left,
                "ABS.XY",
                next(iter(d.model.at(left).outputs)) + ".Top",
                name="Seat",
            )
        )
        d.save(self.folder / "Active.FCStd")
        self.show(d)
        before = d.state(), d.path, d.depth, d.work, set(App.listDocuments())
        p = self.panel("replace_component", left, matching=True)
        self.assertFalse(self.browse(p, path))
        self.assertIs(self.w.doc, d)
        self.assertEqual((d.state(), d.path, d.depth, d.work, set(App.listDocuments())), before)
        self.assertIn("Span → Span_2", p.source_notice.text())
        self.assertIn("views", p.source_notice.text())
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertEqual(p.change.model.world[rider].o[2], 8)
        pid = p.value("definition")
        self.assertNotIn(pid, d.design)
        self.assertEqual(p.change.model.owners[right], pid)
        role = p.value(seat + "_remote")
        self.assertNotIn(role, source.active.frames)
        self.assertTrue(p.set_value("reference_set", "set:Base"))
        self.assertEqual(p.value(seat + "_remote"), role)
        self.assertTrue(p.set_value("reference_set", "full"))
        self.click(p.cancel)
        self.assertEqual((d.state(), d.path, d.depth, d.work, set(App.listDocuments())), before)
        p = self.panel("replace_component", left, matching=True)
        self.browse(p, path)
        pid = p.value("definition")
        self.click(p.apply)
        self.assertIsNone(p.staged)
        self.assertEqual(p.value("definition"), pid)
        self.assertNotIn("Embed", p.fields["definition"].currentText())
        self.click(p.cancel)
        self.assertEqual(d.path, before[1])
        self.assertEqual(d.depth, before[2] + 1)
        self.assertEqual(path.read_bytes(), original)
        path.unlink()
        undo_redo(d, before[0])
        d.parameter("Span_2", "length", 9)

        def check(doc):
            self.assertEqual(doc.model.owners[left], doc.model.owners[right])
            self.assertEqual(doc.model.world[rider].o[2], 11)
            self.assertAlmostEqual(volume(doc, left), 13 * 6 * 9)
            self.assertEqual(doc.meta["parameters"]["Span"][1], 29)
            self.assertEqual(len(doc.design[pid]["mates"]), 2)
            self.assertTrue(index(doc.design[doc.target]["mates"])[seat]["remote"].endswith(".Top"))
            paths = [k for k in doc.model.owners if "/" in k]
            self.assertEqual(len({doc.model.owners[k] for k in paths}), 1)
            self.assertEqual(
                sorted(doc.model.world[k].o for k in paths),
                [(5, 8, 11), (14, 8, 11), (25, 8, 11), (34, 8, 11)],
            )

        check(d)
        roundtrip(d, check)
        self.step_readback(d, 11, 2 * 13 * 6 * 9 + 16 * pi + 60)

    def step_readback(self, d, z, total):
        output = self.folder / "Assembly.step"
        report = d.export_step(output)
        self.assertAlmostEqual(report["volume_mm3"], total, places=4)
        copied, _ = Document.from_step(output)
        self.addCleanup(copied.close)
        paths = [k for k in copied.model.owners if "/" in k]
        self.assertEqual(len(paths), 4)
        self.assertEqual(len({copied.model.owners[k] for k in paths}), 1)
        for k, x in zip(
            sorted(paths, key=lambda k: copied.model.world[k].o[0]), (5, 14, 25, 34), strict=True
        ):
            self.assertLess(dist(copied.model.world[k].o, (x, 8, z)), 1e-5)
            self.assertAlmostEqual(volume(copied, k), 4 * pi, places=5)

    def test_step_nested_report_cancel_accept_and_reuse(self):
        d = self.d
        file = self.folder / "Nested.stp"
        self.assembly(file)
        left, right = self.pair()
        before = d.state()
        self.show(d)
        p = self.panel("replace_component", left, matching=True)
        report = self.browse(p, file, accept=False)
        self.assertEqual(report[0][0], "STEP import")
        self.assertIn("→ mm", report[0][1])
        self.assertIsNone(p.staged)
        self.assertEqual(d.state(), before)
        self.assertFalse(p.ok.isEnabled())
        report = self.browse(p, file)
        self.assertEqual(report[0][0], "STEP import")
        self.assertTrue(p.change, p.feedback.text())
        self.assertIn("history", p.source_notice.text())
        self.assertEqual(len(p.change.model.occurrences), 6)
        self.click(p.ok)
        self.assertEqual(d.model.owners[left], d.model.owners[right])
        self.assertAlmostEqual(volume(d, right), 13 * 6 * 6, places=5)
        self.assertFalse(d.design[d.model.owners[left]]["mates"])
        undo_redo(d, before)
        roundtrip(d)
        self.step_readback(d, 8, 2 * 13 * 6 * 6 + 16 * pi)

    def test_cancel_invalid_units_empty_or_stale_retains_original_candidate(self):
        d = self.d
        file = self.folder / "Replacement.FCStd"
        source = self.new_doc()
        source.create("block", "Pad", length=9, width=5, height=4)
        source.save(file)
        old = self.stock()
        before = d.state(), d.depth
        self.show(d)
        p = self.panel("replace_component", old)
        self.browse(p, file)
        good = p.change
        self.assertIsNotNone(good, p.feedback.text())
        candidate = p.staged
        bad = self.folder / "broken.FCStd"
        bad.write_bytes(b"invalid native file")
        empty = self.folder / "Empty.FCStd"
        self.new_doc().save(empty)
        inch = Document("in")
        self.addCleanup(inch.close)
        inch.create("cylinder", "Inch", diameter=4, height=2)
        inches = self.folder / "in.FCStd"
        inch.save(inches)
        self.assertFalse(self.browse(p, ""))
        for target, error in ((bad, "GPT_NX"), (inches, "matching"), (empty, "reference datums")):
            result = self.browse(p, target)
            self.assertEqual(result[0][0], "Cannot load replacement")
            self.assertIn(error, result[0][1])
            self.assertIs(p.change, good)
            self.assertIs(p.staged, candidate)
            self.assertEqual((d.state(), d.depth), before)
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), before)
        d.parameter("New", "length", 1)
        self.reject(lambda: a.replace(d, old, candidate.definition, candidate=candidate), "Stale")
        other = self.new_doc()
        stale = prepare(other, insert.stage(file))
        self.reject(lambda: a.replace(d, old, stale.definition, candidate=stale), "Stale")
