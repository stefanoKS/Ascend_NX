"""Mixed products keep the assembly level, the sheet and both repeated definitions."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import re

import FreeCAD as App
import Part

from core.frames import ABS
from core.model import Document
from exchange._p21 import Table
from exchange.step import write_step, read_step, _export
from verification.local_trials import products, measure, product


class LocalGeometry(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "Tree.step"

    def scan(self, path):
        t = Table(path)
        self.assertEqual(len(t.products), 3)
        self.assertEqual(len(t.kinds["NEXT_ASSEMBLY_USAGE_OCCURRENCE"]), 4)
        self.assertFalse(any(marked for _, marked in t.products.values()))
        self.assertEqual(set(re.findall(r"#(\d+)", path.read_text())) - t.rows.keys(), set())
        return t

    def test_inch_shared_subassembly_local_sheet_solid_counts_and_poses(self):
        for schema in ("AP214", "AP203", "AP242"):
            with self.subTest(schema=schema):
                report = write_step(self.file, *products(), schema=schema, units="in")
                self.assertFalse(any("auxiliary" in s for s in report["warnings"]))
                self.scan(self.file)
                case = measure(self.file, schema)
                self.assertEqual(case["occurrences"], 6)
                self.assertEqual(len(case["comparisons"]), 11)
                self.assertEqual(len(case["transforms"]), 6)

    def test_mm_same_origin_multiple_solids_one_feature_and_unicode(self):
        root, source = products(False, False, False)
        shape = Part.makeCompound(
            [Part.makeBox(1, 2, 3), Part.makeBox(1, 2, 3, App.Vector(5, 2, 3))]
        )
        source[root]["bodies"] = [dict(shape=shape, name="Couple ◇ #25", color=(0.2, 0.5, 0.3))]
        source[root]["children"][0]["frame"] = ABS
        for schema in ("AP203", "AP214", "AP242"):
            write_step(self.file, root, source, schema=schema)
            entry, graph, _ = read_step(self.file)
            node = graph[entry]
            self.assertEqual([r["name"] for r in node["bodies"]], ["Couple ◇ #25"])
            self.assertEqual(len(node["bodies"][0]["shape"].Solids), 2)
            self.assertAlmostEqual(node["bodies"][0]["shape"].Volume, 12)
            self.assertEqual(node["children"][0]["frame"], ABS)
            self.assertEqual(len(graph), 2)

    def test_read_legacy_single_auxiliary_and_keep_real_occurrences(self):
        with patch("exchange._local_items.attach"):
            _export(self.file, *products(False, False, False), "AP214", "mm")
        entry, graph, report = read_step(self.file)
        self.assertIn("auxiliary", " ".join(report["warnings"]))
        self.assertEqual(len(graph[entry]["bodies"]), 1)
        self.assertEqual(graph[entry]["bodies"][0]["name"], "Floor")
        self.assertEqual(len(graph[entry]["children"]), 1)
        self.assertEqual(report["definitions"], 2)

    def test_step_native_reopen_keep_parent_shape_and_shared_children(self):
        write_step(self.file, *products())
        doc, _ = Document.from_step(self.file)
        file = self.file.with_suffix(".FCStd")
        try:
            self.assertEqual(len(doc.active.shapes), 1)
            doc.save(file)
        finally:
            doc.close()
        d = Document.open(file)
        try:
            self.assertEqual(len(d.model.occurrences), 6)
            uses = d.design["root"]["components"]
            owner = uses[0]["definition"]
            self.assertEqual(uses[1]["definition"], owner)
            self.assertEqual(len(d.model.parts[owner].outputs), 3)
            self.assertEqual(len(d.design[owner]["components"]), 2)
            d.export_step(self.file)
            self.scan(self.file)
        finally:
            d.close()

    def test_ap203_writer_replaces_automatic_person_and_organization(self):
        write_step(
            self.file,
            "root",
            dict(root=product("User part", Part.makeBox(1, 3, 6))),
            schema="AP203",
        )
        t = Table(self.file)
        self.assertTrue(t.kinds["PERSON"])
        self.assertTrue(t.kinds["ORGANIZATION"])
        for k in t.kinds["PERSON"]:
            self.assertEqual(t.strings(k), ["", "Anonymous", ""])
        for k in t.kinds["ORGANIZATION"]:
            self.assertEqual(t.strings(k), ["", "Unspecified", ""])

    def test_hierarchy_loss_cannot_replace_an_existing_file(self):
        self.file.write_bytes(b"prior data")
        with patch("exchange._local_items.attach", side_effect=ValueError("Unresolved placement")):
            with self.assertRaisesRegex(ValueError, "placement"):
                write_step(self.file, *products())
        self.assertEqual(self.file.read_bytes(), b"prior data")

    def test_local_paths_and_rigid_children_do_not_create_curve_parts(self):
        root, source = products()
        source["hub"]["bodies"].append(
            dict(name="Motion rail", shape=Part.makeLine(App.Vector(0, 0, 0), App.Vector(1, 2, 3)))
        )
        for schema in ("AP203", "AP214", "AP242"):
            write_step(self.file, root, source, schema=schema, include_curves=True)
            self.scan(self.file)
            entry, graph, report = read_step(self.file)
            self.assertEqual((report["definitions"], report["curve_edges"]), (3, 2))
            housing = graph[entry]["children"][0]["definition"]
            path = graph[housing]["bodies"][-1]
            self.assertEqual(path["name"], "Motion rail")
            self.assertAlmostEqual(path["shape"].Length, 14**0.5)

    def test_local_solid_in_direct_or_secondary_product_binding(self):
        for method in ("direct", "secondary"):
            write_step(self.file, *products(False, False, False), schema="AP242")
            table = Table(self.file)
            (relation,) = table.kinds["SHAPE_REPRESENTATION_RELATIONSHIP"]
            parent, local = table.refs[relation]
            item = table.refs[local][0]
            context = table.refs[parent][-1]
            self.assertEqual(table.refs[local][-1], context)
            if method == "direct":
                items = ",".join("#" + i for i in table.refs[parent][:-1] + [item])
                table.rows[parent] = f"#{parent} = SHAPE_REPRESENTATION('',({items}),#{context});"
                del table.rows[relation], table.rows[local]
            else:
                binding = next(
                    table.refs[k][0]
                    for k in table.kinds["SHAPE_DEFINITION_REPRESENTATION"]
                    if table.refs[k][1] == parent
                )
                table.rows[relation] = (
                    f"#{relation} = SHAPE_DEFINITION_REPRESENTATION(#{binding},#{local});"
                )
            table.header = table.header.replace("GPT_NX AP242 body products 1", "Neutral transfer")
            table.save(self.file)
            root, graph, info = read_step(self.file)
            self.assertEqual((info["definitions"], info["solids"], info["occurrences"]), (2, 2, 1))
            self.assertEqual(graph[root]["bodies"][0]["name"], "Floor")
            self.assertAlmostEqual(graph[root]["bodies"][0]["shape"].Volume, 576)
