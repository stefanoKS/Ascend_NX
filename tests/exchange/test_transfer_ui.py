"""File command tests. Only small, generated projects enter the real worker."""

import json
from pathlib import Path
import os
from unittest.mock import patch
from uuid import uuid4

import Part
from FreeCAD import Vector
from PySide6.QtCore import Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QFileDialog, QProgressDialog

from assembly.actions import add_component
from core.frames import Frame
from exchange._p21 import Table
from tests.command_windows.test_host import WindowCase
from ui import transfer_progress as jobs
from ui.transfer import transfer


class FileCase(WindowCase):
    def setUp(self):
        super().setUp()
        # This is already the pinned launcher's isolated test profile.
        self.path = Path(os.environ["FREECAD_USER_HOME"]) / ("step trial " + uuid4().hex + ".step")
        self.addCleanup(self.path.unlink, missing_ok=True)
        self.addCleanup(self.path.with_suffix(".step.json").unlink, missing_ok=True)
        self.d.create("block", "Current body", length=4, width=5, height=6)
        self.w.sync()

    def state(self):
        d = self.w.doc
        return (d, d.state(), d.saved, d.path, d.depth, d.work, d.wcs,
                self.w.display_root, self.w.selected_ids(), d.model.unloaded)

    def export(self, scope="displayed", *, visible=False, curves=False, sidecar=False):
        def choose(dialog):
            for key, value in (("step_scope", scope), ("step_schema", "AP242"), ("step_units", "in")):
                box = dialog.findChild(QComboBox, key)
                box.setCurrentIndex(box.findData(value))
            for box in dialog.findChildren(QCheckBox):
                if box.text().startswith("Visible"):
                    box.setChecked(visible)
                elif box.text().startswith("Save report"):
                    box.setChecked(sidecar)
                elif box.objectName() == "step_curves":
                    box.setChecked(curves)
            return QDialog.Accepted

        with (patch.object(QDialog, "exec", choose),
              patch.object(QFileDialog, "getSaveFileName", return_value=(str(self.path), "")),
              patch.object(jobs, "large_export", return_value=True),
              patch("ui.transfer.show_report") as report):
            transfer(self.w, "export_step")
            if report.called:
                return report.call_args.args[1]

    def nested(self):
        d = self.d
        group = d.commit(add_component(d, "Group"))
        d.make_work_part(group)
        first = d.commit(add_component(d, "First", frame=Frame((5, 0, 0))))
        work = group + "/" + first
        d.make_work_part(work)
        body = d.create("block", "Stock", length=8, width=5, height=3)
        extra = d.create("block", "Second body", x=12, length=2, width=2, height=2)
        rail = d.create("curve_line", "Rail", x=0, y=10, z=0, x2=11, y2=10, z2=0)
        definition = d.target
        d.make_work_part(group)
        second = d.commit(add_component(d, "Second", definition, frame=Frame((32, 0, 0))))
        d.make_work_part(work)
        self.w.display_root = group
        self.w.sync()
        return work, group + "/" + second, body, extra, rail


class Worker(FileCase):
    def test_selection_work_part_and_verified_inch_export(self):
        work, other, body, extra, rail = self.nested()
        self.d.set_loaded([other], False)
        self.w.sync()
        self.w.select(rail)
        self.assertEqual(self.w.selected_ids(), [rail])
        self.path.write_bytes(b"previous destination")
        before = self.state()
        report = self.export("selection", curves=True, sidecar=True)
        self.assertEqual(self.state(), before)
        self.assertEqual((report["curve_edges"], report["solids"]), (1, 0))
        self.assertAlmostEqual(report["curve_length_mm"], 11)
        self.assertEqual((report["schema"], report["output_units"]), ("AP242", "in"))
        self.assertEqual(Table(self.path).units, "in")
        audit = json.loads(self.path.with_suffix(".step.json").read_text(encoding="utf-8"))
        self.assertEqual(audit["excluded"]["scope"], "selection")
        report = self.export("work")
        self.assertEqual((report["definitions"], report["solids"], report["curve_edges"]), (1, 2, 0))
        self.assertAlmostEqual(report["volume_mm3"], 128)
        self.assertEqual(report["excluded"]["occurrence_counts"]["Standalone curves"], 1)
        self.assertEqual(self.state(), before)

    def test_nested_visible_variants_and_import_review(self):
        first, second, body, extra, rail = self.nested()
        visible = {(first, body), (second, body), (second, extra)}
        before = self.state()
        with patch("ui.transfer.visible_items", return_value=visible):
            report = self.export(visible=True)
        self.assertEqual((report["definitions"], report["occurrences"], report["solids"]), (3, 2, 3))
        self.assertAlmostEqual(report["volume_mm3"], 248)
        self.assertTrue(any("visibility variants" in x for x in report["warnings"]))
        self.assertEqual(self.state(), before)
        original = self.path.read_bytes()
        with (patch.object(jobs, "IMPORT_BYTES", 0),
              patch("ui.transfer.show_report", return_value=False) as review,
              patch.object(self.w, "allow_replace") as allow):
            transfer(self.w, "import_step", self.path)
            allow.assert_not_called()
            self.assertTrue(review.call_args.kwargs["accept"])
            self.assertEqual(review.call_args.args[1]["source_units"], "in")
        self.assertEqual(self.state(), before)
        with (patch.object(jobs, "IMPORT_BYTES", 0),
              patch("ui.transfer.show_report", return_value=True),
              patch.object(self.w, "allow_replace", return_value=True)):
            transfer(self.w, "import_step", self.path)
        doc = self.w.doc
        self.assertIsNot(doc, self.d)
        self.assertIsNone(self.d.host)
        self.d = doc  # WindowCase tears down the newly accepted project.
        self.assertTrue(doc.dirty)
        self.assertIsNone(doc.path)
        self.assertEqual((doc.work, self.w.display_root, doc.depth), ("", "", 0))
        self.assertEqual(sorted(round(doc.model.world[p].o[0], 5) for p in doc.model.occurrences), [5, 32])
        self.assertEqual(original, self.path.read_bytes())

    def test_truncated_import_and_wrong_schema(self):
        before = self.state()
        self.path.write_bytes(b"ISO-10303-21;HEADER;")
        with patch.object(jobs, "IMPORT_BYTES", 0), self.assertRaisesRegex(ValueError, "STEP"):
            transfer(self.w, "import_step", self.path)
        options = dict(scope="work", schema="bad", units="mm", visible=set())
        with self.assertRaisesRegex(ValueError, "STEP|AP203"):
            jobs.export_step(self.w, self.path, options)
        self.assertEqual(self.state(), before)
        self.assertEqual(self.path.read_bytes(), b"ISO-10303-21;HEADER;")

    def test_cancel_real_process_before_publish(self):
        before = self.state()
        self.path.write_bytes(b"preserve this file")
        seen = []
        original = jobs.QProcess.start

        def launch(proc, *args):
            original(proc, *args)
            def stop():
                popup = next((p for p in self.w.findChildren(QProgressDialog, "step_progress")
                              if p.isVisible()), None)
                if popup is not None:
                    seen.append((proc.state(), popup.isVisible()))
                    QTest.keyClick(popup, Qt.Key_Escape)
            QTimer.singleShot(0, proc, stop)

        with patch.object(jobs.QProcess, "start", launch):
            self.assertIsNone(self.export(sidecar=True))
            self.pump()
            with patch.object(jobs, "IMPORT_BYTES", 0), patch("ui.transfer.show_report") as review:
                transfer(self.w, "import_step", self.path)
                review.assert_not_called()
        self.assertEqual(len(seen), 2)
        self.assertTrue(all(s != jobs.QProcess.NotRunning and visible for s, visible in seen))
        self.assertEqual(self.path.read_bytes(), b"preserve this file")
        self.assertFalse(self.path.with_suffix(".step.json").exists())
        self.assertEqual(self.state(), before)

    def test_cancel_after_verification_and_concurrent_replacement(self):
        before = self.state()
        self.path.write_bytes(b"previous")
        run = jobs._run
        def finished(folder, progress, request, artifact):
            result = run(folder, progress, request, artifact)
            self.assertTrue(artifact.is_file())
            self.assertEqual(self.path.read_bytes(), b"previous")
            progress.popup.cancel()
            return result
        with patch.object(jobs, "_run", finished):
            self.assertIsNone(self.export(sidecar=True))
        self.assertEqual(self.path.read_bytes(), b"previous")
        self.assertFalse(self.path.with_suffix(".step.json").exists())

        def changed(folder, progress, request, artifact):
            result = run(folder, progress, request, artifact)
            self.path.write_bytes(b"saved separately")
            return result
        with patch.object(jobs, "_run", changed), self.assertRaisesRegex(ValueError, "destination changed"):
            self.export()
        self.assertEqual(self.path.read_bytes(), b"saved separately")
        self.assertEqual(self.state(), before)


class FastPath(FileCase):
    def test_scope_transport_and_geometry_without_file_io(self):
        from exchange.scope import products
        from ui.transfer_worker import restore_scope

        first, second, body, extra, rail = self.nested()
        visible = {(first, body), (second, body), (second, extra)}
        options = dict(scope="displayed", visible_only=True, selection=[rail],
                       display_root=self.w.display_root, visible=visible, include_curves=True)
        request = json.loads(json.dumps(jobs._export_request(self.d, options)))
        self.d.make_work_part("")
        restored = restore_scope(self.d, request)
        self.assertEqual(restored, options)
        self.assertEqual(self.d.work, first)
        root, graph, warnings = products(self.d, **restored)
        self.assertEqual(len(graph), 3)
        self.assertTrue(any("visibility variants" in text for text in warnings))
        children = graph[root]["children"]
        self.assertEqual([c["frame"].o[0] for c in children], [5, 32])
        self.assertAlmostEqual(sum(b["shape"].Volume for p in graph.values() for b in p["bodies"]), 248)
        self.d.set_loaded([second], False)
        options.update(scope="selection", visible_only=False)
        request = json.loads(json.dumps(jobs._export_request(self.d, options)))
        self.d.set_loaded([second], True)
        self.d.make_work_part("")
        root, graph, _ = products(self.d, **restore_scope(self.d, request))
        self.assertEqual(self.d.model.unloaded, {second})
        self.assertEqual(len(graph[root]["bodies"]), 1)
        self.assertAlmostEqual(graph[root]["bodies"][0]["shape"].Length, 11)

    def test_worker_missing_request_and_escape_during_launch(self):
        # Exercise child startup and its error channel independently of STEP I/O.
        # The isolated test profile has no job request. This must fail closed.
        self.assertFalse((self.path.parent / "request.json").exists())
        before = self.state()
        for cancel in (False, True):
            progress = jobs.Progress(self.w, "Import STEP", "Opening")
            try:
                if cancel:
                    QTimer.singleShot(0, progress.popup, lambda: QTest.keyClick(progress.popup, Qt.Key_Escape))
                    self.assertFalse(jobs._translate(self.path.parent, progress))
                    self.assertTrue(progress.popup.wasCanceled())
                else:
                    with self.assertRaisesRegex(ValueError, "request.json"):
                        jobs._translate(self.path.parent, progress)
            finally:
                progress.close()
        self.assertEqual(self.state(), before)

    def test_progress_escape_and_close(self):
        before = self.state()
        for escape in (True, False):
            progress = jobs.Progress(self.w, "Export STEP", "Checking the native snapshot")
            try:
                self.pump()
                self.assertTrue(progress.popup.isVisible())
                self.assertTrue(progress.popup.isModal())
                self.assertFalse(progress.cancelled("Preparing the report"))
                self.assertIn("Preparing the report", progress.popup.labelText())
                if escape:
                    QTest.keyClick(progress.popup, Qt.Key_Escape)
                else:
                    progress.popup.close()
                self.assertTrue(progress.cancelled())
            finally:
                progress.close()
        self.assertEqual(self.state(), before)

    def test_atomic_boundary_mismatch_lock_and_newer_file(self):
        # Exercise the final rename independently of translator or profile permissions.
        self.path.write_bytes(b"previous")
        staged = self.path.with_suffix(".stp")
        self.addCleanup(staged.unlink, missing_ok=True)
        staged.write_bytes(b"verified")
        original = jobs._version(self.path)
        options = dict(scope="work", schema="AP214", units="mm")
        report = dict(schema="AP214", output_units="mm", failed_entities=[],
                      excluded=dict(scope="work", visible_only=False, include_curves=False))
        for mismatch in (dict(schema="AP203"), dict(output_units="in"), dict(failed_entities=[1]),
                         dict(excluded=dict(scope="selection", visible_only=True, include_curves=True))):
            with self.assertRaisesRegex(ValueError, "options"):
                jobs._publish(staged, self.path, original, options, report | mismatch)
        with patch.object(jobs.os, "replace", side_effect=PermissionError("locked")):
            with self.assertRaisesRegex(ValueError, "file locks"):
                jobs._publish(staged, self.path, original, options, report)
        self.assertEqual(self.path.read_bytes(), b"previous")
        self.path.write_bytes(b"independent change")
        with self.assertRaisesRegex(ValueError, "destination changed"):
            jobs._publish(staged, self.path, original, options, report)
        self.assertEqual(self.path.read_bytes(), b"independent change")
        jobs._publish(staged, self.path, jobs._version(self.path), options, report)
        self.assertFalse(staged.exists())
        self.assertEqual(self.path.read_bytes(), b"verified")

    def test_small_dialog_passes_options_without_worker(self):
        def choose(dialog):
            for key, value in (("step_scope", "work"), ("step_schema", "AP203"), ("step_units", "in")):
                field = dialog.findChild(QComboBox, key)
                field.setCurrentIndex(field.findData(value))
            dialog.findChild(QCheckBox, "step_curves").click()
            return QDialog.Accepted
        before = self.state()
        with (patch.object(QDialog, "exec", choose),
              patch.object(QFileDialog, "getSaveFileName", return_value=(str(self.path), "")),
              patch.object(self.d, "export_step", return_value={}) as direct,
              patch.object(jobs, "export_step") as worker,
              patch("ui.transfer.show_report") as report):
            transfer(self.w, "export_step")
        worker.assert_not_called()
        report.assert_called_once()
        self.assertEqual(direct.call_args.args, (self.path,))
        opts = direct.call_args.kwargs
        self.assertEqual((opts["scope"], opts["schema"], opts["units"], opts["include_curves"]),
                         ("work", "AP203", "in", True))
        self.assertEqual(self.state(), before)

    def test_size_policy_and_small_cancel(self):
        shape = Part.makeBox(2, 3, 4)
        graph = {"a": {"bodies": [{"shape": shape}], "children": []}}
        self.assertFalse(jobs.large_export(graph))
        graph["a"]["children"] = [{}]*31
        self.assertTrue(jobs.large_export(graph))
        graph["a"]["children"] = []
        graph["a"]["bodies"][0]["step_solid"] = {"payload": "A"*jobs.IMPORT_BYTES}
        self.assertTrue(jobs.large_export(graph))
        graph["a"]["bodies"][0].pop("step_solid")
        graph["a"]["bodies"][0]["shape"] = Part.makeCompound(
            [Part.makeBox(2, 3, 4, Vector(i*4, 0, 0)) for i in range(34)])
        self.assertTrue(jobs.large_export(graph))
        before = self.state()
        with (patch.object(QDialog, "exec", return_value=QDialog.Rejected),
              patch.object(QFileDialog, "getSaveFileName") as save, patch.object(jobs, "_run") as run):
            transfer(self.w, "export_step")
            save.assert_not_called()
            run.assert_not_called()
        self.assertEqual(self.state(), before)

    def test_small_import_keeps_direct_reader(self):
        self.path.write_bytes(b"short input")
        before = self.state()
        with (patch.object(jobs.Document, "from_step", side_effect=ValueError("direct read")) as small,
              patch.object(jobs, "_run") as worker, self.assertRaisesRegex(ValueError, "direct read")):
            transfer(self.w, "import_step", self.path)
        small.assert_called_once_with(self.path)
        worker.assert_not_called()
        self.assertEqual(self.state(), before)
