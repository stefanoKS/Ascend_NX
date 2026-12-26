"""F009–14 · Actual OCCT protocols and unit conversions, including nested products."""

import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import FreeCAD as App
import Part
from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QDialog, QFileDialog

from core.guide import guide as design
from exchange._p21 import Table
from exchange.step import read_step, write_step
from tests.exchange.test_step import guide, product
from ui.transfer import summary
from ui.window import Window


class ProtocolOutput(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "trial.step"

    def test_all_protocols_in_both_units_preserve_geometry_and_graph(self):
        source = guide()
        for schema, signature in (
            ("AP242", "AP242_MANAGED_MODEL_BASED_3D_ENGINEERING_MIM_LF"),
            ("AP203", "CONFIG_CONTROL_DESIGN"),
            ("AP214", "AUTOMOTIVE_DESIGN"),
        ):
            for unit in ("mm", "in"):
                with self.subTest(schema=schema, unit=unit):
                    report = write_step(self.path, "Guide", source, schema=schema, units=unit)
                    table = Table(self.path)
                    self.assertIn(signature, table.header)
                    self.assertEqual(table.units, unit)
                    self.assertEqual((report["schema"], report["output_units"]), (schema, unit))
                    self.assertTrue(table.own_profile)
                    self.assertEqual(bool(table.kinds["STYLED_ITEM"]), schema != "AP203")
                    self.assertEqual(len(table.kinds["PRODUCT"]), 6)
                    self.assertEqual(len(table.kinds["NEXT_ASSEMBLY_USAGE_OCCURRENCE"]), 6)
                    self.assertEqual(len(table.kinds["MANIFOLD_SOLID_BREP"]), 4)
                    root, parts, result = read_step(self.path)
                    self.assertEqual(result["schema"], schema)
                    self.assertEqual(result["source_units"], unit)
                    self.assertEqual(result["solids"], 5)
                    self.assertAlmostEqual(result["volume_mm3"], 79677.09721495, delta=1e-5)
                    pins = [c for c in parts[root]["children"] if c["name"].startswith("Pin-")]
                    self.assertEqual(len(pins), 2)
                    self.assertEqual(pins[0]["definition"], pins[1]["definition"])
                    self.assertAlmostEqual(math.dist(*[p["frame"].o for p in pins]), 70)
                    pin = parts[pins[0]["definition"]]["bodies"][0]
                    if schema == "AP203":
                        self.assertNotIn("color", pin)
                        self.assertIn("omits body colors", summary(report))
                    else:
                        self.assertLess(math.dist(pin["color"], [0.1, 0.3, 0.85]), 1e-6)
        self.assertEqual(source["Pin"]["bodies"][0]["color"], [0.1, 0.3, 0.85])

    def test_solid_and_sheet_in_unicode_named_mixed_product(self):
        node = product(
            "Arm α", Part.makeBox(25.4, 50.8, 12.7), Part.makePlane(6, 7, App.Vector(1, 0, 40))
        )
        node["bodies"][1].update(name="Offset plane Ω", color=[0.6, 0.3, 0.5])
        for schema in ("AP203", "AP242"):
            with self.subTest(schema=schema):
                write_step(self.path, "part", {"part": node}, schema=schema, units="in")
                root, parts, report = read_step(self.path)
                self.assertEqual(parts[root]["name"], "Arm α")
                self.assertEqual(parts[root]["bodies"][1]["name"], "Offset plane Ω")
                self.assertEqual(
                    (report["solids"], report["sheets"], report["open_sheets"]), (1, 1, 1)
                )
                self.assertAlmostEqual(report["bounds_mm"][-1], 40)

    def test_reject_unsupported_and_failed_writes_restore_defaults(self):
        self.path.write_bytes(b"original")
        body = Part.makeBox(3, 4, 5)
        p = {"part": product("Part", body)}
        for invalid in ({"schema": "AP239"}, {"units": "yards"}):
            with self.assertRaises(ValueError):
                write_step(self.path, "part", p, **invalid)
        with patch("exchange.step.Import.export", side_effect=RuntimeError("Trial failure")):
            with self.assertRaises(ValueError):
                write_step(self.path, "part", p, schema="AP242", units="in")
        self.assertEqual(self.path.read_bytes(), b"original")
        body.exportStep(str(self.path))
        table = Table(self.path)
        self.assertEqual((table.schema, table.units), ("AP214", "mm"))

    def test_export_dialog_protocol_units_report_cancel_and_undo_depth(self):
        self.app = QApplication.instance() or QApplication([])
        w = Window(design())
        w.show()
        self.app.processEvents()

        def choose(dialog):
            for key, value in (("step_schema", "AP242"), ("step_units", "in")):
                field = dialog.findChild(QComboBox, key)
                field.setCurrentIndex(field.findData(value))
                self.assertEqual(field.currentData(), value)
            next(b for b in dialog.findChildren(QCheckBox) if "report" in b.text()).setChecked(True)
            return QDialog.DialogCode.Accepted

        try:
            before = w.doc.state(), w.doc.depth
            with (
                patch.object(QDialog, "exec", return_value=QDialog.DialogCode.Rejected),
                patch.object(QFileDialog, "getSaveFileName") as save,
            ):
                w.command("export_step")
                save.assert_not_called()
            with (
                patch.object(QDialog, "exec", choose),
                patch.object(QFileDialog, "getSaveFileName", return_value=(str(self.path), "")),
                patch("ui.transfer.show_report") as message,
            ):
                w.command("export_step")
                message.assert_called_once()
            self.assertEqual((w.doc.state(), w.doc.depth), before)
            info = json.loads(self.path.with_suffix(".step.json").read_text(encoding="utf-8"))
            self.assertIn("mm → in", summary(info))
            self.assertEqual(info["schema"], "AP242")
            self.assertEqual(Table(self.path).units, "in")
        finally:
            w.doc.saved = w.doc.state()
            w.close()
            w.deleteLater()
            self.app.processEvents()
