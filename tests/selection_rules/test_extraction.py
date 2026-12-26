"""U2 extraction preview, native FCStd persistence and regeneration."""

from math import pi
import os
from pathlib import Path
import unittest
from uuid import uuid4

from core.design import index
from core.model import Document
from core.selection_rules import resolve
from detailing.extraction import GROW, TYPES, mode
from tests.selection_rules.test_topology import face


class ExtractionRules(unittest.TestCase):
    def setUp(self):
        self.doc = Document()
        self.addCleanup(self.doc.close)
        self.block = self.doc.create("block", "Fixture", length=30, width=20, height=10)

    def reopen(self):
        # Use the launcher's unique private test profile. Exercise the native
        # host writer and the normal project loader, independent of STEP.
        path = Path(os.environ["FREECAD_USER_HOME"]) / f"u2-{uuid4().hex}.FCStd"
        self.addCleanup(path.unlink, missing_ok=True)
        self.doc.host.saveCopy(str(path))
        self.doc.close()
        reopened = Document.open(path)
        self.addCleanup(reopened.close)
        return reopened

    def test_gate_area_undo_redo_and_saved_selection_intent(self):
        d, block = self.doc, self.block
        args = dict(target=block, extract="Region", face=["Right"],
                    boundary_faces=["Top", "Bottom"], associative=True)
        original = d.state(), d.depth
        preview = d.plan_feature("extract_geometry", "Walls", args)
        walls = preview.model.parts[d.target].shapes[preview.uid]
        self.assertEqual(len(walls.Faces), 4)
        self.assertAlmostEqual(walls.Area, 1000)
        self.assertEqual((d.state(), d.depth), original)
        region = d.commit(preview)
        self.assertEqual(d.depth, original[1] + 1)
        for key in ("Adjacent only", "Connected faces"):
            self.assertIn(key, TYPES)
            self.assertIn(key, GROW)
        adjacent = d.create("extract_geometry", "Neighbors", target=block,
                            extract="Adjacent only", face=["Top"])
        connected = d.create("extract_geometry", "Component", target=block,
                             extract="Connected faces", face=["Right"])
        plus = d.create("extract_geometry", "Ring", target=block, extract="Adjacent faces", face="Top")
        self.assertEqual([len(d.active.shapes[n].Faces) for n in (adjacent, connected, plus)], [4, 6, 5])
        d.revise(block, length=36)
        self.assertAlmostEqual(d.active.shapes[region].Area, 1120)
        d.undo()
        self.assertAlmostEqual(d.active.shapes[region].Area, 1000)
        d.redo()
        d = self.reopen()
        records = index(d.design[d.target]["features"])
        for uid, name, area in [
            (region, "Region", 1120), (adjacent, "Adjacent only", 1120),
            (connected, "Connected faces", 2560), (plus, "Adjacent faces", 1840),
        ]:
            self.assertEqual(records[uid]["args"]["extract"], name)
            self.assertAlmostEqual(d.active.shapes[uid].Area, area)
            self.assertEqual(d.active.parents[uid], [block])
        self.assertEqual(records[region]["args"]["boundary_faces"], ["Top", "Bottom"])
        self.assertEqual(records[region]["args"]["face"], ["Right"])
        d.revise(block, height=14)
        self.assertAlmostEqual(d.active.shapes[region].Area, 1568)
        self.assertAlmostEqual(d.active.shapes[adjacent].Area, 1568)
        self.assertAlmostEqual(d.active.shapes[connected].Area, 3008)

    def test_tangent_stop_reopens_and_tracks_parent_fillet(self):
        d = self.doc
        blend = d.create("fillet", "Corner", target=self.block, edges=[[0, 10, 10]], radius=2)
        wall = d.create("extract_geometry", "Smooth", target=blend, extract="Tangent faces",
                        face=["Top"], boundary_faces=["Left"], angle_tolerance="0.1 deg")
        body = d.active.shapes[blend]
        picked = resolve(body, "Tangent faces", (face(body, "Top"),), stops=(face(body, "Left"),))
        self.assertEqual(len(picked.faces), 2)
        self.assertAlmostEqual(d.active.shapes[wall].Area, 20 * (28 + pi))
        d = self.reopen()
        d.revise(blend, radius=3)
        self.assertEqual(len(d.active.shapes[wall].Faces), 2)
        self.assertAlmostEqual(d.active.shapes[wall].Area, 20 * (27 + 1.5 * pi))
        before = d.state(), d.depth
        with self.assertRaises(ValueError):
            d.revise(wall, boundary_faces=["Bottom"])
        self.assertEqual((d.state(), d.depth), before)

    def test_legacy_without_method_and_snapshot_keep_original_meaning(self):
        d, block = self.doc, self.block
        body = d.create("extract_geometry", "Old body", target=block)
        cap = d.create("extract_geometry", "Old cap", target=block, face="Top")
        rail = d.create("extract_geometry", "Old rail", target=block, edges=[[0, 10, 0]])
        frozen = d.create("extract_geometry", "Snapshot", target=block,
                          face="Top", extract="Adjacent only", associative=False)
        d = self.reopen()
        records = index(d.design[d.target]["features"])
        for uid, method in ((body, "Body"), (cap, "Faces"), (rail, "Edges")):
            args = records[uid]["args"]
            self.assertNotIn("extract", args)
            self.assertEqual(mode(args), method)
        self.assertEqual(records[frozen]["op"], "imported")
        d.revise(block, length=36)
        self.assertAlmostEqual(d.active.shapes[body].Volume, 7200)
        self.assertAlmostEqual(d.active.shapes[cap].Area, 720)
        self.assertAlmostEqual(d.active.shapes[rail].Length, 20)
        self.assertAlmostEqual(d.active.shapes[frozen].Area, 1000)

    def test_invalid_selection_and_stale_preview_are_atomic(self):
        d, block = self.doc, self.block
        preview = d.plan_feature("extract_geometry", "Pending",
                                 dict(target=block, face="Top", extract="Adjacent only"))
        d.revise(block, length=36)
        before = d.state(), d.depth
        with self.assertRaisesRegex(ValueError, "Stale"):
            d.commit(preview)
        for args in [
            dict(extract="Connected faces", face=["Right"], boundary_faces=["Top"]),
            dict(extract="Adjacent only", face=["Missing"]),
            dict(extract="Region", face=["Front"], boundary_faces=["Front"]),
            dict(extract="Connected faces", face=["Right", "Right"]),
            dict(extract="Tangent faces", face=["Top"], boundary_faces=["Top"]),
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                d.create("extract_geometry", "Invalid", target=block, **args)
            self.assertEqual((d.state(), d.depth), before)
