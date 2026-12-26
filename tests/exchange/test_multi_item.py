"""F009-F014. One multi-body part must stay one product, even under two placements."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import math

import FreeCAD as App
import Part

from core.frames import ABS
from core.model import Document
from exchange.step import read_step, write_step
from exchange._p21 import Table
from tests.exchange.test_step import product
from verification.shape_trials import specimen, measure


class ProductItems(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "Multi.step"

    def mixed(self):
        sheets = Part.makePlane(8, 5, App.Vector(15, 0, 11))
        shape = Part.makeCompound(
            [Part.makeBox(2, 3, 4), Part.makeBox(2, 3, 4, App.Vector(4, 0, 0))]
        )
        motor = product("Drive", sheets, shape, Part.makeCylinder(1, 7))
        for i, body in enumerate(motor["bodies"]):
            body.update(name=("Ramp α", "Pair", "Spindle")[i], color=(0.3 * (i + 1), 0.56, 0.8))
        return motor

    def test_rotated_leaf_with_nested_body_groups_and_shared_identity(self):
        root = product("Root")
        for i, angle in enumerate([0.62, -1.1]):
            frame = ABS.offset((90 * i, 10, 2), (0.1, 0.2, angle))
            root["children"].append(
                dict(name="Unit " + str(i + 1), frame=frame, definition="drive")
            )
        for schema in ("AP214", "AP203", "AP242"):
            with self.subTest(schema=schema):
                write_step(
                    self.path,
                    "root",
                    dict(root=root, drive=self.mixed()),
                    schema=schema,
                    units="in",
                )
                table = Table(self.path)
                self.assertEqual(len(table.products), 2)
                self.assertEqual(len(table.kinds["NEXT_ASSEMBLY_USAGE_OCCURRENCE"]), 2)
                entry, graph, report = read_step(self.path)
                self.assertEqual((report["solids"], report["open_sheets"]), (6, 2))
                uses = graph[entry]["children"]
                self.assertEqual(uses[0]["definition"], uses[1]["definition"])
                records = graph[uses[0]["definition"]]["bodies"]
                self.assertEqual([r["name"] for r in records], ["Ramp α", "Pair", "Spindle"])
                self.assertEqual(len(records[1]["shape"].Solids), 2)
                self.assertAlmostEqual(records[1]["shape"].Volume, 48)
                self.assertAlmostEqual(records[0]["shape"].Area, 40)
                if schema != "AP203":
                    self.assertLess(math.dist(records[2]["color"], (0.9, 0.56, 0.8)), 1e-5)
                native = self.path.with_suffix(".FCStd")
                d, _ = Document.from_step(self.path)
                try:
                    d.save(native)
                finally:
                    d.close()
                d = Document.open(native)
                try:
                    self.assertEqual(len(d.model.parts), 2)
                    self.assertEqual(len(d.model.occurrences), 2)
                    self.assertAlmostEqual(
                        d.export_step(self.path)["volume_mm3"], 96 + 14 * math.pi, places=5
                    )
                finally:
                    d.close()

    def test_ordinary_linked_representations_are_local_bodies(self):
        # The AP203 writer links its solid/sheet representations to one part.
        write_step(self.path, "root", dict(root=self.mixed()), schema="AP203")
        data = self.path.read_text().replace("GPT_NX AP203 body products 1", "Plain STEP file")
        self.path.write_text(data)
        entry, graph, report = read_step(self.path)
        self.assertEqual((report["definitions"], report["occurrences"]), (1, 0))
        self.assertEqual(len(graph[entry]["bodies"]), 4)
        self.assertCountEqual(
            [r["name"] for r in graph[entry]["bodies"]], ["Pair", "Pair", "Spindle", "Ramp α"]
        )

    def test_bad_groups_and_unresolved_shapes_rejected_without_destroying_destination(self):
        write_step(self.path, "root", dict(root=self.mixed()))
        data = self.path.read_bytes()
        self.assertIn(b"GPT_NX body groups 1 1,1,2,0", data)
        self.path.write_bytes(data.replace(b"1,1,2,0'", b"1,1,5,0'"))
        with self.assertRaisesRegex(ValueError, "body index"):
            read_step(self.path)
        self.path.write_bytes(data)
        with patch(
            "exchange.step.pack",
            return_value=(Part.makeBox(5, 6, 7), dict(items=[], owners=[0, 1])),
        ):
            with self.assertRaisesRegex(ValueError, "item count"):
                write_step(self.path, "root", dict(root=self.mixed()))
        self.assertEqual(self.path.read_bytes(), data)

    def test_twist_sheet_and_solids_before_independent_return(self):
        d = specimen("mixed")
        self.addCleanup(d.close)
        d.export_step(self.path, schema="AP242")
        details = measure(self.path, "AP242", "mm", "mixed", d)
        self.assertEqual((details["solids"], details["sheets"]), (2, 1))
        self.assertEqual(sum(c.get("probes", 0) for c in details["comparisons"]), 85)

    def test_mixed_product_with_real_child_preserves_local_part_and_occurrence(self):
        source = dict(top=product("Table", Part.makeBox(1, 3, 6)), leaf=self.mixed())
        source["top"]["children"].append(dict(name="Mounted", definition="leaf", frame=ABS))
        info = write_step(self.path, "top", source)
        self.assertNotIn("auxiliary STEP body products", " ".join(info["warnings"]))
        self.assertEqual(len(Table(self.path).products), 2)
        root, graph, r = read_step(self.path)
        self.assertEqual((r["definitions"], r["occurrences"]), (2, 1))
        self.assertEqual(graph[root]["children"][0]["name"], "Mounted")
        self.assertEqual(len(graph[root]["bodies"]), 1)
