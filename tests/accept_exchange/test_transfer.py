"""STEP import, export, product handedness and independent translator evidence."""

import json
from pathlib import Path
from math import pi
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from FreeCAD import Vector
import Part

from core.cad_values import center
from core.guide import guide
from core.model import Document
from core import organize
from exchange.audit import save_report
from exchange.step import write_step, read_step
from ui.transfer import summary
from verification.actions import match, record, reopened, roundtrip, undo_redo
from verification.snapshot import ROOT
from verification.protocols import assembly


def metrics(report):
    return [
        report[k]
        for k in ("schema", "source_units", "definitions", "occurrences", "solids", "sheets")
    ]


def volume():
    return 72000 - 500 * pi + 2 * 506 * pi + 2 * (24 * 16 * 8 - 12 * pi)


def expected_fields():
    return dict(
        plate=[0, 0, 0],
        pins=[[-35, 0, 10], [35, 0, 10]],
        parent=[0, 12, 10],
        rotated_x=[0, 1, 0],
        hands=[[-52, 12, 10], [52, 12, 10]],
        shared=True,
    )


def positions(doc):
    m = doc.model
    names = {m.label(k): k for k in m.world}
    f = {name: m.world[k] for name, k in names.items()}
    return dict(
        plate=f["Plate-1"].o,
        pins=[f["Pin-L"].o, f["Pin-R"].o],
        parent=f["Stops-1"].o,
        rotated_x=f["Stops-1"].x,
        hands=[f["Stops-1 / " + key].o for key in ("Left", "Right")],
        shared=m.owners[names["Pin-L"]] == m.owners[names["Pin-R"]],
    )


def prior(filename):
    return json.loads((ROOT / "docs" / "evidence" / filename).read_text(encoding="utf8"))["results"]


class Transfer(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "Trial.step"

    def source(self):
        d = guide()
        self.addCleanup(d.close)
        return d

    def imported(self):
        d, report = Document.from_step(self.path)
        self.addCleanup(d.close)
        return d, report

    def test_ap214_import_mixed_and_direct_cut(self):
        items = {
            "fixture": dict(
                name="Support",
                children=[],
                bodies=[
                    dict(name="Stock", shape=Part.makeBox(36, 20, 8)),
                    dict(name="Tab", shape=Part.makePlane(15, 12, Vector(0, 0, 15))),
                ],
            )
        }
        write_step(self.path, "fixture", items, schema="AP214", units="in")
        d, r = self.imported()
        stock = next(k for k, s in d.active.shapes.items() if s.Solids)
        plate = next(s for s in d.active.shapes.values() if not s.Solids)
        self.assertTrue(all(x["op"] == "imported" for x in d.active.outputs.values()))
        before = d.state()
        h = d.create("hole", "Reworked", target=stock, x=10, y=10, diameter=4)
        undo_redo(d, before)
        with reopened(d) as other:
            actual = other.active.shapes[h].Volume
        self.path.write_bytes(b"ISO-10303-21;HEADER;")
        accepted = d.state()
        with self.assertRaises(ValueError):
            Document.from_step(self.path)
        self.assertEqual(d.state(), accepted)
        record(
            "F009",
            "Read one AP214 inch product with a solid and a separate open sheet. Add a Ø4 through hole to the imported stock.",
            dict(
                info=["AP214", "in", 1, 0, 1, 1], scale=25.4, sheet_area=180, volume=5760 - 32 * pi
            ),
            dict(info=metrics(r), scale=r["source_to_mm"], sheet_area=plate.Area, volume=actual),
            "A truncated STEP failed while the native rework remained open.",
            "Undid and redid the new cut without losing either imported shape.",
            "The native copy regenerated the new hole on the imported body.",
            limits="Exact base geometry and new edits. Source feature history is unavailable.",
        )

    def test_export_assembly_and_mirror(self):
        d = self.source()
        before = d.state(), d.depth
        d.export_step(self.path)
        old = self.path.read_bytes()
        with self.assertRaises(ValueError):
            d.export_step(self.path, scope="selection", selection=["unknown"])
        self.assertEqual(old, self.path.read_bytes())
        self.assertEqual((d.state(), d.depth), before)
        imported, r = self.imported()
        with reopened(imported) as other:
            actual = positions(other)
        record(
            "F010",
            "Write the AP214 Guide assembly. Reload the products and compare absolute origins and the rotated parent X axis.",
            dict(
                transfer=["AP214", "mm", 6, 6, 5, 0], volume=volume(), placements=expected_fields()
            ),
            dict(transfer=metrics(r), volume=r["volume_mm3"], placements=actual),
            "An invalid selection left the existing STEP file byte-identical.",
            "Export is read-only. Checked unchanged document state and undo depth.",
            "Reopened the STEP result and then a native copy containing its exact geometry.",
            atol=1e-5,
        )

        def hand(doc):
            rows = []
            m = doc.model
            for path, f in m.world.items():
                if "/" not in path:
                    continue
                shape = next(iter(m.at(path).shapes.values()))
                bore = next(face for face in shape.Faces if isinstance(face.Surface, Part.Cylinder))
                rows.append(
                    [
                        *f.point(tuple(center(bore.Surface))),
                        bore.Surface.Radius,
                        abs(bore.ParameterRange[-1] - bore.ParameterRange[-2]),
                    ]
                )
            return sorted(rows)

        result = hand(imported)
        with reopened(imported) as other:
            match(result, hand(other))
        imported.make_work_part(
            next(path for path in imported.model.world if imported.model.label(path) == "Pin-L")
        )
        before = imported.state()
        item = next(iter(imported.active.outputs))
        imported.commit(organize.rename(imported, item, "Shared inserted pin"))
        undo_redo(imported, before)
        d.parameter("HalfSpacing", "length", 40)
        with self.assertRaisesRegex(ValueError, "Geometry mismatch for Plate"):
            assembly(self.path, "AP214", d)
        d.undo()
        measured = assembly(self.path, "AP214", d)
        record(
            "F011",
            "Verify shared pin identity, nested axes and the actual mirrored blind sockets. Each socket row holds center XYZ, radius and depth.",
            dict(
                shared_uses=2,
                rotated_x=[0, 1, 0],
                sockets=[[-47, 16, 18, 2, 3], [47, 16, 18, 2, 3]],
                difference=0,
            ),
            dict(
                shared_uses=measured["repeated_product_uses"],
                rotated_x=actual["rotated_x"],
                sockets=result,
                difference=max(row["symmetric_difference_mm3"] for row in measured["geometry"]),
            ),
            "Moving the two bores by 5 mm triggered a geometry mismatch on the plate.",
            "Reversed the reference shift. Also undid and redid an imported shared-body rename.",
            "The native re-save retained both sockets and the two pin occurrences.",
            atol=1e-5,
        )

    def test_transfer_report_scope_losses_and_safe_overwrite(self):
        d = self.source()
        before = d.state(), d.depth
        r = d.export_step(self.path, units="in")
        saved = self.path.with_suffix(".step.json")
        save_report(saved, r)
        previous = saved.read_bytes()
        with patch("exchange.audit.os.replace", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                save_report(saved, {"new": True})
        self.assertEqual(previous, saved.read_bytes())
        self.assertEqual((d.state(), d.depth), before)
        recovered = json.loads(saved.read_text(encoding="utf8"))
        self.assertIn("construction features 1", summary(recovered))
        self.assertIn("failed entities", summary(recovered))
        self.assertEqual(recovered["excluded"]["examples"][0]["item"], "Back limit")
        _, _, inbound = read_step(self.path)
        record(
            "F013",
            "Export in inches. Check the saved JSON report against the reopened product and name the construction sheet omitted from Guide.",
            dict(
                transfer=["AP214", "in", 6, 6, 5, 0],
                repairs=0,
                failures=0,
                omissions={"Construction features": 1},
                history_notice=True,
            ),
            dict(
                transfer=metrics(inbound),
                repairs=len(recovered["repairs"]),
                failures=len(recovered["failed_entities"]),
                omissions=recovered["excluded"]["occurrence_counts"],
                history_notice=any("history" in x.lower() for x in recovered["losses"]),
            ),
            "A simulated interruption during report replacement left the original JSON intact.",
            "No project change or new undo entry was made.",
            "Read the report and the actual AP214 file independently after the write.",
        )

    def test_independent_reference_and_protocols(self):
        reference = prior("nx2406-output.json")
        inbound = prior("nx2406-schemas.json")
        nested = prior("nx2406-local.json")
        self.assertEqual(
            {(r["schema"], r["units"]) for r in reference},
            {(p, u) for p in ["AP203", "AP214", "AP242"] for u in ["mm", "in"]},
        )
        for row in reference:
            self.assertEqual(row["native_files"], 6)
            self.assertNotEqual(row["input_sha256"], row["return_sha256"])
        for row in inbound:
            match([120, 60, 10], row["metric"]["dimensions_mm"])
            match([25.4, 50.8, 76.2], row["inch"]["dimensions_mm"])
        products = [r["returned"] for r in reference] + [r["assembly"] for r in inbound]
        for data in products:
            self.assertEqual(
                [
                    data[k]
                    for k in ("definitions", "occurrences", "solids", "repeated_product_uses")
                ],
                [6, 6, 5, 2],
            )
            self.assertAlmostEqual(data["volume_mm3"], volume(), delta=1e-4)
        bodies = [b for r in products for b in r["geometry"]]
        d = self.source()
        before = d.state(), d.depth
        d.export_step(self.path)
        with self.assertRaisesRegex(ValueError, "schema"):
            assembly(self.path, "AP203", d)
        compare = assembly(self.path, "AP214", d)
        self.assertEqual((d.state(), d.depth), before)
        record(
            "F012",
            "Recheck the archived NX 2406 measurements from six Guide returns and nine NX-authored imports. Compare a fresh Guide export using the same geometry criteria.",
            dict(
                returns=6,
                nx_inputs=9,
                placed_bodies=45,
                worst_center_mm=0,
                worst_difference_mm3=0,
                fresh_solids=5,
            ),
            dict(
                returns=len(reference),
                nx_inputs=3 * len(inbound),
                placed_bodies=len(bodies),
                worst_center_mm=max(b["center_error_mm"] for b in bodies),
                worst_difference_mm3=max(b["symmetric_difference_mm3"] for b in bodies),
                fresh_solids=compare["solids"],
            ),
            "The same validator rejected a mismatched protocol declaration.",
            "Reading the reports and comparing the new export did not change the design or its undo history.",
            "Reopened the fresh AP214 and checked the archived return geometry against analytic volume.",
            limits="The offline suite checks archived independent trials. Only the separate NX comparison runs invoke a different translator.",
            atol=1e-5,
        )
        results = []
        for protocol in ["AP203", "AP242"]:
            for units in ["mm", "in"]:
                report = d.export_step(self.path, schema=protocol, units=units)
                info = assembly(self.path, protocol, d, units)
                self.assertTrue(report["losses"])
                results.append(info["solids"])
        old = self.path.read_bytes()
        with self.assertRaises(ValueError):
            d.export_step(self.path, schema="AP000")
        self.assertEqual((d.state(), d.depth), before)
        self.assertEqual(old, self.path.read_bytes())
        record(
            "F014",
            "Write and reopen AP203 and AP242 in millimetres and inches. Include the measured mixed-product returns for both protocols.",
            dict(guide_solids=[5] * 4, returned=[[9, 2], [9, 2]], nx_input_editions=3),
            dict(
                guide_solids=results,
                returned=[
                    [r["returned"]["solids"], r["returned"]["sheets"]]
                    for r in nested
                    if r["schema"] != "AP214"
                ],
                nx_input_editions=len(inbound),
            ),
            "An unsupported protocol preserved the prior valid output.",
            "Protocol comparisons and loss reports left both model and undo history unchanged.",
            "Each new file was read back, with a symmetric difference test on all five located solids.",
            limits="Configuration-control AP203 omits colors. AP242 exchanges geometry and structure. Semantic PMI, parametric history, assembly constraints and label fidelity are excluded.",
        )

    def test_explicit_exclusions_and_curves(self):
        d = Document()
        self.addCleanup(d.close)
        d.create("block", "Main", length=10, width=12, height=8)
        hidden = d.create("sphere", "Hidden", diameter=2)
        suppressed = d.create("sphere", "Disabled", diameter=4)
        line = d.create("curve_line", "Reference", x2=18, z2=0)
        d.create("point_set", "Samples", guide=line, count=4)
        d.commit(organize.modify(d, hidden, hidden=True))
        d.commit(organize.modify(d, suppressed, suppressed=True))
        report = d.export_step(self.path, visible_only=True)
        self.assertEqual(
            report["excluded"]["occurrence_counts"],
            {
                "Hidden outputs": 1,
                "Suppressed features": 1,
                "Point sets": 1,
                "Standalone curves": 1,
            },
        )
        curves = d.export_step(self.path, include_curves=True)
        self.assertEqual(
            curves["excluded"]["occurrence_counts"], {"Suppressed features": 1, "Point sets": 1}
        )
        self.assertEqual(curves["curve_edges"], 1)
        roundtrip(d)
