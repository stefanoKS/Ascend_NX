"""Independent synthetic IDF 3.0 text, geometric checks and protected review."""

from copy import deepcopy
from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import unittest
from unittest.mock import patch

from core.model import Document
from core.units import Quantities
from pcb import idf, review
from pcb.kernel import build


BOARD = """
.HEADER
BOARD_FILE 3.0 "Mechanical test" 2026/10/31.10:14:15 8
"LED Board" THOU
.END_HEADER
# A semicircular right edge and one circular hole in the outline
.BOARD_OUTLINE ECAD
60
0 0 0 0
0 2000 0 0
0 2000 1600 180
0 0 1600 0
0 0 0 0
1 200 200 0
1 250 200 360
.END_BOARD_OUTLINE
.DRILLED_HOLES
80 500 600 PTH D1 PIN ECAD
100 1900 200 NPTH BOARD MTG MCAD
.END_DRILLED_HOLES
.PLACE_KEEPOUT UNOWNED
BOTTOM 0
0 1500 1000 0
0 1650 1000 360
.END_PLACE_KEEPOUT
.PLACEMENT
"LED single" "D-01" D1
500 600 100 90 BOTTOM PLACED
"LED single" "D-01" D2
1200 600 0 0 TOP MCAD
.END_PLACEMENT
"""

LIBRARY = """
.HEADER
LIBRARY_FILE 3.0 "Mechanical test" 2026/10/31.10:14:15 5
.END_HEADER
.ELECTRICAL
"LED single" "D-01" MM 1.9
0 0 0 0
0 5 0 0
0 5 2 0
0 0 2 0
0 0 0 0
PROP "Material" "Frosted lens"
.END_ELECTRICAL
"""


class BoardExchange(unittest.TestCase):
    def setUp(self):
        self.name, self.raw = idf.loads(BOARD, LIBRARY)
        self.q = Quantities("in", {})

    def test_thou_board_metric_envelope_flip_rotation_and_properties(self):
        shape, r, lines = build("pcb_layout", idf.native(self.raw), self.q, {}, {})
        self.assertEqual(self.name, "LED Board")
        data = r["layout"]
        self.assertEqual(data["owner"], "ECAD")
        self.assertEqual(data["holes"][0]["plating"], "PTH")
        self.assertEqual(data["components"][1]["properties"], [["Material", "Frosted lens"]])
        self.assertEqual(len(lines.Wires), 1)
        pcb, bottom, top = shape.Solids
        area = 2000 * 1600 + pi * (800**2 / 2 - 50**2 - 40**2 - 50**2)
        self.assertAlmostEqual(pcb.Volume, area * 60 * 0.0254**3, places=5)
        self.assertAlmostEqual(pcb.BoundBox.XMax, 2800 * 0.0254)
        # Bottom mirror maps each vertex (x,y) to (-x,y), then -90 degrees to (y,x).
        self.assertAlmostEqual(bottom.BoundBox.XMin, 500 * 0.0254)
        self.assertAlmostEqual(bottom.BoundBox.XMax, 500 * 0.0254 + 2)
        self.assertAlmostEqual(bottom.BoundBox.YMin, 600 * 0.0254)
        self.assertAlmostEqual(bottom.BoundBox.YMax, 600 * 0.0254 + 5)
        self.assertAlmostEqual(bottom.BoundBox.ZMax, -2.54)
        self.assertAlmostEqual(top.BoundBox.ZMin, 60 * 0.0254)
        self.assertAlmostEqual(top.Volume, 19)

    def test_pair_readback_reuses_package_preserves_cutouts_and_ownership(self):
        with TemporaryDirectory() as tmp:
            for units in ("MM", "THOU"):
                path = Path(tmp, units + ".emn")
                files = idf.write(path, self.name, idf.evaluate(self.raw), units)
                self.assertEqual(files, (path, path.with_suffix(".emp")))
                name, data = idf.read(files[0])
                self.assertEqual(name, self.name)
                self.assertEqual(review.changes(self.raw, data), [])
                self.assertEqual(files[1].read_text().count(".ELECTRICAL"), 1)
                self.assertIn('"LED Board" ' + units, path.read_text())
        # Even a board with no electrical placements is a complete mechanical exchange.
        blank = dict(self.raw, components=[], holes=[])
        board, _ = idf.dumps(self.name, blank)
        self.assertEqual(idf.loads(board)[1]["components"], [])

    def test_clockwise_arcs_and_origin_invariant_comparison(self):
        loops = [
            [[0, 0, 0], [50, 0, 0], [50, 50, 0], [0, 50, 0], [0, 0, 0]],
            [[20, 25, 0], [30, 25, -180], [20, 25, -180]],
        ]
        shape, r, _ = build("pcb_layout", dict(mode="Outline", outline=loops), self.q, {}, {})
        self.assertAlmostEqual(shape.Volume, (2500 - 25 * pi) * 1.6)
        data = r["layout"]
        self.assertAlmostEqual(data["outline"][1][1][2], -180)
        same = deepcopy(data)
        same["outline"][0] = loops[0][1:] + [loops[0][1]]
        self.assertEqual(review.changes(data, same), [])
        out = idf.loads(*idf.dumps("Curved relief", data))
        self.assertEqual(review.changes(idf.evaluate(out[1]), data), [])

    def test_review_declines_protected_changes_keeps_native_formula_and_support(self):
        raw = deepcopy(self.raw)
        raw["components"].append(dict(raw["components"][1], ref="D3", status="PLACED", x=44))
        old = idf.native(raw)
        old.update(plane="Anchor", angle="Rotation", thickness="Laminate")
        old["components"][0]["x"] = "PinX"
        old["components"][1]["x"] = "PinCenter"
        modified = deepcopy(raw)
        modified["thickness"] = 2
        modified["holes"][1]["diameter"] = 3
        modified["components"][0]["y"] = 20
        modified["components"][1]["x"] = 35
        modified["components"][2]["ref"] = "D4"
        flags = {r["scope"]: r["protected"] for r in review.changes(raw, modified)}
        self.assertEqual(
            flags,
            {
                "thickness": False,
                "holes": True,
                "part:D1": False,
                "part:D2": True,
                "part:D3": False,
                "part:D4": False,
            },
        )
        for keys in ([], ["part:D2"], ["part:D1", "holes"], ["unknown"]):
            with self.assertRaises(ValueError):
                review.merge(old, raw, modified, keys)
        merged = review.merge(old, raw, modified, ["part:D1", "part:D3", "part:D4"])
        self.assertEqual([x["ref"] for x in merged["components"]], ["D1", "D2", "D4"])
        self.assertEqual(merged["components"][0]["y"], "20 mm")
        self.assertEqual(merged["components"][0]["x"], "PinX")
        self.assertNotEqual(merged["components"][0]["y"], old["components"][0]["y"])
        self.assertEqual(merged["components"][1]["x"], "PinCenter")
        self.assertEqual(merged["angle"], "Rotation")
        self.assertEqual(merged["plane"], "Anchor")
        self.assertEqual(merged["thickness"], "Laminate")

    def test_invalid_data_never_becomes_a_partial_board(self):
        for damaged in (
            BOARD.replace("3.0", "2.0"),
            BOARD.replace("THOU", "INCH"),
            BOARD.replace("60\n0", "nan\n0"),
            BOARD.replace("180", "1e90"),
            BOARD.replace("PTH", "UNKNOWN"),
            BOARD.replace("PLACED", "UNPLACED"),
            BOARD.replace("D2", "D1"),
            BOARD.replace("D-01", "Unknown"),
            BOARD.replace("PTH D1", "PTH D9"),
            BOARD.replace("0 0 0 0\n1 200", "0 1 0 0\n1 200"),
            BOARD.replace("DRILLED_HOLES", "ROUTE_KEEPOUT"),
            BOARD.replace(".END_PLACEMENT", ""),
            BOARD.replace('"LED Board"', '"LED Board'),
            BOARD + "\0",
            BOARD.replace("2000 0 0", "2000 0 -400"),
        ):
            with self.subTest(damaged=damaged[:85]), self.assertRaises(ValueError):
                idf.evaluate(idf.loads(damaged, LIBRARY)[1])
        with self.assertRaises(ValueError):
            idf.loads(BOARD, None)
        with self.assertRaises(ValueError):
            idf.loads(BOARD, LIBRARY.replace("ELECTRICAL", "MECHANICAL"))

    def test_idf_import_is_self_contained_with_board_local_export(self):
        d = Document()
        self.addCleanup(d.close)
        with TemporaryDirectory() as incoming:
            path = Path(incoming, "Incoming.emn")
            path.write_text(BOARD)
            path.with_suffix(".emp").write_text(LIBRARY)
            name, snapshot = idf.read(path)
            args = idf.native(snapshot)
            uid = d.create("pcb_layout", name, plane="ABS.YZ", angle=25, x=100, **args)
        with TemporaryDirectory() as tmp:
            native = Path(tmp, "Installed.FCStd")
            d.save(native)
            fresh = Document.open(native)
            self.addCleanup(fresh.close)
            fresh.revise(uid, offset=6)
            self.assertAlmostEqual(fresh.active.boards[uid]["frame"].o[0], 6)
            out = Path(tmp, "Reviewed.emn")
            idf.write(out, name, fresh.active.boards[uid]["layout"])
            self.assertEqual(review.changes(snapshot, idf.read(out)[1]), [])

    def test_no_overwrite_and_rollback_second_rename_failure(self):
        with TemporaryDirectory() as tmp:
            board = Path(tmp, "Existing.emn")
            lib = board.with_suffix(".emp")
            lib.write_text("Original library")
            with self.assertRaises(ValueError):
                idf.write(board, self.name, self.raw)
            self.assertFalse(board.exists())
            board.write_text("Original board")
            original = os.replace

            def fail_last(source, dest):
                if source.name == lib.name and dest == lib:
                    raise PermissionError("Synthetic write failure")
                original(source, dest)

            with (
                patch.object(idf.os, "replace", side_effect=fail_last),
                self.assertRaisesRegex(PermissionError, "Synthetic"),
            ):
                idf.write(board, self.name, self.raw, replace=True)
            self.assertEqual(lib.read_text(), "Original library")
            self.assertEqual(board.read_text(), "Original board")
            self.assertEqual(len(list(Path(tmp).iterdir())), 2)
