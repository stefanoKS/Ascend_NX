"""Synthetic AP214 interoperability checks. Both local readers use OCCT."""

import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import FreeCAD as App
import Part
from core.frames import ABS, Frame
from exchange.step import read_step, write_step

ROOT = Path(__file__).resolve().parents[2]
GUIDE = json.loads((ROOT / "docs/fixtures/guide-fixture.json").read_text(encoding="utf-8"))


def product(name, *bodies):
    return dict(name=name, children=[], bodies=[dict(name=name, shape=b) for b in bodies])


def guide():
    products = {key: product(key) for key in GUIDE["definitions"]}
    plate = Part.makeBox(120, 60, 10, App.Vector(-60, -30, 0))
    for x in (-35, 35):
        plate = plate.cut(Part.makeCylinder(5, 10, App.Vector(x, 0, 0)))
    products["Plate"] = product("Plate", plate)
    pin = Part.makeCylinder(5, 10, App.Vector(0, 0, -10)).fuse(Part.makeCylinder(8, 4))
    products["Pin"] = product("Pin", pin)
    products["Pin"]["bodies"][0]["color"] = [0.1, 0.3, 0.85]
    for key, x in (("StopL", 5), ("StopR", -5)):
        block = Part.makeBox(24, 16, 8, App.Vector(0 if x > 0 else -24, 0, 0))
        products[key] = product(key, block.cut(Part.makeCylinder(2, 3, App.Vector(x, 4, 5))))
    for occ in GUIDE["occurrences"]:
        pose = ABS.offset(tuple(occ["translation"]), (0, 0, math.radians(occ["rz"])))
        products[occ["parent"]]["children"].append(
            dict(name=occ["id"], definition=occ["definition"], frame=pose)
        )
    return products


class StepExchange(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "private-filename.step"

    def run_child(self, code):
        profile = self.path.parent / "profile"
        profile.mkdir()
        env = dict(
            os.environ,
            FREECAD_USER_HOME=str(profile),
            APPDATA=str(profile),
            LOCALAPPDATA=str(profile),
        )
        result = subprocess.run(
            [sys.executable, "-EsB", "-c", "import FreeCAD, Part, sys\n" + code, str(self.path)],
            cwd=ROOT / "src",
            env=env,
            timeout=60,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, (result.stderr, result.stdout))

    def test_guide_nested_reuse_blind_side_and_second_reader(self):
        previous = App.activeDocument()
        source = guide()
        source["Pin"]["bodies"][0]["name"] = "Pin head and shaft"
        report = write_step(self.path, "Guide", source)
        self.assertEqual(App.activeDocument(), previous)
        self.assertNotIn(self.path.name, json.dumps(report))
        plain = self.path.read_text()
        self.assertNotIn(self.path.name, plain)
        # Inspect the actual wire graph before either reader can collapse
        # auxiliary products or otherwise normalize the assembly hierarchy.
        self.assertCountEqual(re.findall(r"=\s*PRODUCT\('([^']*)'", plain), source)
        self.assertCountEqual(
            re.findall(r"=\s*NEXT_ASSEMBLY_USAGE_OCCURRENCE\('[^']*','([^']*)'", plain),
            [occ["id"] for occ in GUIDE["occurrences"]],
        )
        self.assertCountEqual(
            re.findall(r"=\s*MANIFOLD_SOLID_BREP\('([^']*)'", plain),
            ["Plate", "Pin head and shaft", "StopL", "StopR"],
        )
        self.assertEqual(report["schema"], "AP214")
        self.assertEqual(report["source_units"], "mm")
        self.assertEqual((report["definitions"], report["occurrences"]), (6, 6))
        self.assertEqual((report["solids"], report["sheets"]), (5, 0))
        self.assertAlmostEqual(report["volume_mm3"], GUIDE["expected"]["total_volume"], delta=0.001)
        for value, target in zip(report["bounds_mm"], [-60, -30, 0, 60, 30, 18]):
            self.assertAlmostEqual(value, target, delta=0.001)
        root, products, _ = read_step(self.path)
        uses = {u["name"]: u for u in products[root]["children"]}
        self.assertEqual(uses["Pin-L"]["definition"], uses["Pin-R"]["definition"])
        pin = products[uses["Pin-L"]["definition"]]["bodies"][0]
        self.assertEqual(pin["name"], "Pin head and shaft")
        self.assertLess(math.dist(pin["color"], [0.1, 0.3, 0.85]), 1e-6)
        sub = uses["Stops-1"]
        left, right = products[sub["definition"]]["children"]
        self.assertNotEqual(left["definition"], right["definition"])
        for hand, expected in [(left, -52), (right, 52)]:
            self.assertLess(
                math.dist(sub["frame"].point(hand["frame"].o), (expected, 12, 10)), 1e-6
            )
            self.assertLess(math.dist(sub["frame"].vector(hand["frame"].x), (1, 0, 0)), 1e-9)
        self.run_child("""
from exchange.step import read_step
_,products,report=read_step(sys.argv[1])
assert len(products)==6 and report['occurrences']==6
shape=Part.read(sys.argv[1])
assert len(shape.Solids)==5
for x in (-47,47):
    def filled(z):
        return any(s.isInside(FreeCAD.Vector(x,16,z),1e-6,False) for s in shape.Solids)
    assert filled(14) and not filled(17)
""")

    def test_mixed_sheet_and_solid_with_placement_and_unicode(self):
        sheet = Part.makePlane(4, 7)
        sheet.Placement = App.Placement(App.Vector(9, -3, 1), App.Rotation(App.Vector(1, 0, 0), 90))
        node = product("O'Brien · Ø 12", Part.makeBox(2, 3, 4), sheet)
        node["bodies"][1].update(name="Sheet; #2", color=[0.9, 0.6, 0.2])
        outbound = write_step(self.path, "root", {"root": node})
        self.assertNotIn("auxiliary STEP body products", " ".join(outbound["warnings"]))
        from exchange._p21 import Table
        table = Table(self.path)
        self.assertEqual(len(table.products), 1)
        self.assertEqual(len(table.kinds["NEXT_ASSEMBLY_USAGE_OCCURRENCE"]), 0)
        self.assertEqual(len(table.kinds["SHELL_BASED_SURFACE_MODEL"]), 1)
        self.assertEqual(len(table.kinds["MANIFOLD_SOLID_BREP"]), 1)
        root, products, report = read_step(self.path)
        self.assertEqual((report["solids"], report["open_sheets"]), (1, 1))
        self.assertEqual(products[root]["name"], node["name"])
        solid, surface = products[root]["bodies"]
        self.assertNotIn("color", solid)
        self.assertAlmostEqual(solid["shape"].Volume, 24)
        self.assertEqual(surface["name"], "Sheet; #2")
        self.assertAlmostEqual(surface["shape"].Area, 28)
        self.assertLess(math.dist(surface["shape"].CenterOfMass, (11, -3, 4.5)), 1e-6)
        self.assertLess(math.dist(surface["color"], [0.9, 0.6, 0.2]), 1e-6)
        self.assertFalse(surface["shape"].Solids)

    def test_distinct_coincident_products_and_repeated_uses(self):
        cube = Part.makeBox(2, 3, 4)
        source = {"root": product("Root"), "A": product("Cube", cube), "B": product("Cube", cube)}
        for i, uid in enumerate(("A", "A", "B")):
            source["root"]["children"].append(dict(name=f"C{i}", definition=uid, frame=Frame()))
        report = write_step(self.path, "root", source)
        self.assertEqual(report["solids"], 3)
        self.assertCountEqual(
            re.findall(r"=\s*PRODUCT\('([^']*)'", self.path.read_text()), ["Root", "Cube", "Cube_2"]
        )
        root, products, _ = read_step(self.path)
        a, b, c = products[root]["children"]
        self.assertEqual([u["name"] for u in (a, b, c)], ["C0", "C1", "C2"])
        self.assertEqual(a["definition"], b["definition"])
        self.assertNotEqual(b["definition"], c["definition"])

    def test_native_import_reopen_and_displaced_wcs_export(self):
        from core.model import Document

        write_step(self.path, "Guide", guide())
        doc, report = Document.from_step(self.path)
        native = self.path.with_suffix(".FCStd")
        try:
            doc.save(native)
        finally:
            doc.close()
        doc = Document.open(native)
        try:
            doc.move_wcs((71, 32, 94), (0, 0, 90))
            active = App.activeDocument()
            after = doc.export_step(self.path.with_suffix(".stp"))
            self.assertEqual(App.activeDocument(), active)
            self.assertEqual(doc.wcs.o, (71, 32, 94))
            for key in ("definitions", "occurrences", "solids", "sheets"):
                self.assertEqual(after[key], report[key])
            self.assertLess(math.dist(after["bounds_mm"], report["bounds_mm"]), 1e-5)
            self.assertLess(
                math.dist(after["solid_centroid_mm"], report["solid_centroid_mm"]), 1e-5
            )
            self.assertAlmostEqual(after["volume_mm3"], report["volume_mm3"], delta=0.001)
        finally:
            doc.close()

    def test_unmarked_inch_file_from_plain_part_writer(self):
        # Run global translator options only in a separate process.
        self.run_child("""
box=Part.makeBox(25.4,50.8,76.2)
box.exportStep(sys.argv[1])
Part.setStaticValue('write.step.unit','INCH')
box.exportStep(sys.argv[1])
""")
        root, products, report = read_step(self.path)
        self.assertEqual((report["source_units"], report["units"]), ("in", "mm"))
        box = products[root]["bodies"][0]["shape"]
        self.assertAlmostEqual(box.BoundBox.XLength, 25.4, delta=1e-6)
        self.assertAlmostEqual(box.Volume, 6 * 25.4**3, delta=0.001)
        self.path.write_text(
            self.path.read_text().replace(
                "LENGTH_MEASURE_WITH_UNIT(25.4,", "LENGTH_MEASURE_WITH_UNIT(2.54,"
            )
        )
        with self.assertRaisesRegex(ValueError, "conversion factor"):
            read_step(self.path)

    def test_reject_missing_units_and_truncation(self):
        Part.makeBox(1, 1, 1).exportStep(str(self.path))
        text = self.path.read_text()
        for malformed in (text.replace("LENGTH_UNIT()", "NOT_A_LENGTH()"), text[:-100]):
            self.path.write_text(malformed)
            with self.assertRaises(ValueError):
                read_step(self.path)

    def test_external_product_with_matching_body_label_stays_an_occurrence(self):
        source = {"root": product("Assembly"), "child": product("Body1A", Part.makeBox(2, 3, 4))}
        source["root"]["children"].append(dict(name="Block", definition="child", frame=ABS))
        write_step(self.path, "root", source)
        # The same product name, id and description in an ordinary STEP file
        # must not be taken as instructions to collapse a child product.
        text = self.path.read_text().replace("GPT_NX AP214 body products 1", "Plain assembly")
        text = text.replace("'Body1A','Body1A',''", "'Body1A','Body1A','GPT_NX body'")
        self.assertIn("'GPT_NX body'", text)
        self.path.write_text(text)
        root, products, report = read_step(self.path)
        self.assertEqual((report["definitions"], report["occurrences"]), (2, 1))
        self.assertFalse(products[root]["bodies"])
        child = products[root]["children"][0]["definition"]
        self.assertAlmostEqual(products[child]["bodies"][0]["shape"].Volume, 24)

    def test_placed_sheet_is_a_single_leaf_with_independent_body_name(self):
        face = Part.makePlane(2, 3)
        face.Placement = App.Placement(App.Vector(9, -3, 1), App.Rotation(App.Vector(1, 0, 0), 90))
        source = {"root": product("Assembly"), "leaf": product("Sheet panel", face)}
        source["leaf"]["bodies"][0].update(name="Sheet Ø 12", color=[0.1, 0.4, 0.8])
        source["root"]["children"].append(
            dict(name="Panel 1", definition="leaf", frame=Frame(o=(3, 4, 5)))
        )
        report = write_step(self.path, "root", source)
        data = self.path.read_text()
        self.assertEqual(data.count("= PRODUCT("), 2)
        self.assertEqual(data.count("= NEXT_ASSEMBLY_USAGE_OCCURRENCE("), 1)
        self.assertLess(math.dist(report["bounds_mm"], [12, 1, 6, 14, 1, 9]), 1e-6)
        root, products, _ = read_step(self.path)
        use = products[root]["children"][0]
        self.assertEqual(use["frame"].o, (3, 4, 5))
        body = products[use["definition"]]["bodies"][0]
        self.assertEqual(body["name"], "Sheet Ø 12")
        self.assertLess(math.dist(body["color"], [0.1, 0.4, 0.8]), 1e-6)

    def test_external_blank_names_use_identifiers_and_report_synthesis(self):
        source = {"root": product("Root"), "leaf": product("Box", Part.makeBox(2, 3, 4))}
        source["root"]["children"].append(dict(name="Instance", definition="leaf", frame=ABS))
        write_step(self.path, "root", source)
        data = self.path.read_text().replace("GPT_NX AP214 body products 1", "Plain assembly")
        data = data.replace("PRODUCT('Box','Box'", "PRODUCT('Box',' '")
        data = re.sub(
            r"NEXT_ASSEMBLY_USAGE_OCCURRENCE\('[^']*','Instance',''",
            "NEXT_ASSEMBLY_USAGE_OCCURRENCE('1001',' ','BOX'",
            data,
        )
        self.path.write_text(data)
        root, products, report = read_step(self.path)
        use = products[root]["children"][0]
        self.assertEqual(use["name"], "1001")
        self.assertEqual(products[use["definition"]]["name"], "Box")
        self.assertIn("Synthesized a missing STEP product name", report["warnings"])
        self.assertIn("Synthesized a missing STEP occurrence name", report["warnings"])

    @unittest.skipUnless(os.name == "nt", "Windows file sharing")
    def test_locked_save_keeps_older_step(self):
        write_step(self.path, "root", {"root": product("Earlier", Part.makeBox(1, 2, 3))})
        with self.path.open("rb") as locked:
            previous = locked.read()
            with self.assertRaisesRegex(ValueError, "lock"):
                write_step(self.path, "root", {"root": product("Changed", Part.makeBox(4, 5, 6))})
        self.assertTrue(self.path.read_bytes() == previous)
        self.assertAlmostEqual(read_step(self.path)[2]["volume_mm3"], 6)

    def test_invalid_graph_or_failed_verification_keeps_original(self):
        self.path.write_bytes(b"original")
        for kind in ("missing", "root"):
            node = product("root")
            node["children"].append(dict(name="broken", definition=kind, frame=ABS))
            with self.assertRaises(ValueError):
                write_step(self.path, "root", {"root": node})
        with self.assertRaises(ValueError):
            write_step(
                self.path, "root", {"root": product("wire", Part.makeLine((0, 0, 0), (1, 0, 0)))}
            )
        with patch("exchange.step.Part.read", return_value=Part.makeBox(1, 1, 1)):
            with self.assertRaisesRegex(ValueError, "validation"):
                write_step(self.path, "root", {"root": product("box", Part.makeBox(2, 3, 4))})
        self.assertEqual(self.path.read_bytes(), b"original")
