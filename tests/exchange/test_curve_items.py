"""Exchange exact drawing-free model curves, visible paths and consumed sections."""

import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QDialogButtonBox, QCheckBox
import Part
from core.model import Document
from core.frames import ABS
from core.organize import modify
from exchange._curves import chains
from exchange.step import read_step, write_step
from ui.window import Window
from verification.shape_trials import curves, measure_curves
from .test_step import product


class Curves(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "Paths.step"

    def test_all_protocols_mixed_and_wire_only(self):
        for protocol, unit, mixed in (
            ("AP242", "mm", True),
            ("AP214", "in", False),
            ("AP203", "mm", True),
        ):
            with self.subTest(protocol=protocol):
                d = curves(mixed)
                self.addCleanup(d.close)
                before = (d.state(), d.depth)
                r = d.export_step(self.path, schema=protocol, units=unit, include_curves=True)
                self.assertEqual(r["curve_edges"], 7)
                self.assertAlmostEqual(r["curve_length_mm"], 110 + 17 * math.pi)
                self.assertEqual((r["solids"], r["sheets"]), (int(mixed), 0))
                self.assertEqual((d.state(), d.depth), before)
                other, report = Document.from_step(self.path)
                self.addCleanup(other.close)
                item = measure_curves(other, d, report)
                self.assertEqual(item["paths"], 4)
                self.assertAlmostEqual(item["extrusion_mm3"], 1000)
                contour = next(
                    uid for uid, c in other.active.outputs.items() if c["name"] == "Loop"
                )
                solid = other.create("extrude", "Lug", section=contour, end=8)
                save = self.path.with_suffix(".FCStd")
                other.save(save)
                reopened = Document.open(save)
                self.addCleanup(reopened.close)
                self.assertAlmostEqual(reopened.active.shapes[solid].Volume, 1600)
                reopened.revise(solid, end=11)
                self.assertAlmostEqual(reopened.active.shapes[solid].Volume, 2200)
                reopened.undo()
                self.assertAlmostEqual(reopened.active.shapes[solid].Volume, 1600)

    def test_explicit_opt_in_excludes_hidden_construction_and_unselected_items(self):
        d = curves(True)
        self.addCleanup(d.close)
        ids = {r["name"]: i for i, r in d.active.outputs.items()}
        d.commit(modify(d, ids["Rail"], construction=True))
        d.commit(modify(d, ids["Turn"], hidden=True))
        self.assertEqual(d.export_step(self.path)["curve_edges"], 0)
        v = d.export_step(self.path, visible_only=True, include_curves=True)
        self.assertEqual(v["curve_edges"], 5)
        v = d.export_step(
            self.path, visible_only=True, include_curves=True, visible={("", ids["Profile"])}
        )
        self.assertEqual((v["solids"], v["curve_edges"]), (0, 1))
        self.assertAlmostEqual(v["curve_length_mm"], 12 * math.pi)
        d.create("extrude", "Pad", section=ids["Loop"], end=4)
        v = d.export_step(self.path, "selection", selection=[ids["Loop"]], include_curves=True)
        self.assertEqual((v["solids"], v["curve_edges"]), (0, 4))
        data = self.path.read_bytes()
        with self.assertRaises(ValueError):
            d.export_step(self.path, "selection", selection=[ids["Rail"]], include_curves=True)
        self.assertEqual(self.path.read_bytes(), data)

    def test_preserve_repeated_paths_and_reject_corruption(self):
        root = product("Path group")
        line = Part.makeLine((0, 0, 0), (5, 0, 0))
        source = dict(root=root, path=product("Rail", line))
        for i in range(2):
            root["children"].append(
                dict(
                    name="Path " + str(i),
                    definition="path",
                    frame=ABS.offset((10 * i, 0, 0), (0, 0, i * math.pi / 2)),
                )
            )
        report = write_step(self.path, "root", source, include_curves=True)
        self.assertEqual(report["curve_edges"], 2)
        self.assertLess(math.dist(report["curve_centroid_mm"], (6.25, 1.25, 0)), 1e-7)
        key, graph, report = read_step(self.path)
        self.assertEqual(len(graph), 2)
        self.assertEqual(len({c["definition"] for c in graph[key]["children"]}), 1)
        before = self.path.read_bytes()
        with patch("exchange.step.Part.read", return_value=line):
            with self.assertRaisesRegex(ValueError, "validation"):
                write_step(self.path, "root", source, include_curves=True)
        self.assertEqual(self.path.read_bytes(), before)

    def test_unordered_connected_edges_independent_circle_and_branch(self):
        a, b, c, d = (0, 0, 0), (0, 10, 0), (10, 10, 0), (0, 10, 3)
        ab, bc, bd = [Part.makeLine(*pts) for pts in ((a, b), (b, c), (b, d))]
        self.assertEqual(list(map(len, chains([bc, Part.makeCircle(2), ab]))), [2, 1])
        self.assertEqual(list(map(len, chains([bc, bd, ab]))), [1, 1, 1])

    def test_visible_option_enables_wire_only_export_and_cancel_leaves_project(self):
        app = QApplication.instance() or QApplication([])
        w = Window(curves())
        w.show()
        app.processEvents()

        def pick(dialog):
            ok = dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Ok)
            self.assertFalse(ok.isEnabled())
            curves_box = dialog.findChild(QCheckBox, "step_curves")
            self.assertFalse(curves_box.isChecked())
            curves_box.click()
            self.assertTrue(ok.isEnabled())
            return QDialog.DialogCode.Accepted

        try:
            before = w.doc.state(), w.doc.depth
            with (
                patch.object(QDialog, "exec", return_value=0),
                patch.object(QFileDialog, "getSaveFileName") as choose,
            ):
                w.command("export_step")
                choose.assert_not_called()
            with (
                patch.object(QDialog, "exec", pick),
                patch.object(QFileDialog, "getSaveFileName", return_value=(str(self.path), "")),
                patch("ui.transfer.show_report") as message,
            ):
                w.command("export_step")
                self.assertEqual(message.call_args.args[1]["curve_edges"], 7)
            self.assertEqual((w.doc.state(), w.doc.depth), before)
        finally:
            w.doc.saved = w.doc.state()
            w.close()
            w.deleteLater()
            app.processEvents()
