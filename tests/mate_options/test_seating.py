"""Build new constraints from STEP geometry and drive local changes in the same assembly."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from PySide6.QtCore import Qt
from assembly import actions
from assembly.constraints import seating
from core.frames import Frame
from core.model import Document
from direct.seeds import face_options, resolve
from verification.seat_trials import inventory, poses, rebuild
from .test_values import Panel


STEP = Path(__file__).resolve().parents[2] / "examples/Guide.step"


def matches(d):
    plate, pins, other = inventory(d)
    scan = seating.scan(d, plate)
    return plate, pins, other, scan


def attach(d, **opts):
    plate, pins, other, scan = matches(d)
    d.commit(seating.plan(d, scan, scan.rows, fix_reference=True, **opts)[0])
    return plate, pins, other


def shaft(d):
    plate = d.commit(actions.add_component(d, "Base"))
    d.make_work_part(plate)
    block = d.create("block", "Plate", x=-20, y=-20, length=40, width=40, height=10)
    d.create("hole", "Seat", target=block, x=0, y=0, diameter=10)
    d.make_work_part("")
    pin = d.commit(actions.add_component(d, "Post", frame=Frame((0.04, 0, 1))))
    d.make_work_part(pin)
    shape = d.create("cylinder", "Plug", diameter="9.9 mm", height=6)
    d.make_work_part("")
    return plate, pin, shape


class Seating(unittest.TestCase):
    def setup_step(self):
        d, _ = Document.from_step(STEP)
        self.addCleanup(d.close)
        return d

    def test_step_analytic_contact_freedom_atomic_application_and_stale_review(self):
        d = self.setup_step()
        before = d.state(), d.depth
        plate, pins, other, scan = matches(d)
        self.assertEqual({r.moving for r in scan.rows}, set(pins))
        self.assertEqual([other], [x[0] for x in scan.notes])
        for row in scan.rows:
            self.assertTrue(row.seated)
            self.assertAlmostEqual(row.engagement_mm, 10)
            self.assertAlmostEqual(row.bore_mm, 10)
        c, stats = seating.plan(d, scan, scan.rows, fix_reference=True)
        self.assertEqual((d.state(), d.depth), before)
        for area, freedom in stats:
            self.assertAlmostEqual(area, 39 * pi)
            self.assertEqual(freedom, 1)
        d.commit(c)
        self.assertEqual(len(d.design["root"]["mates"]), 4)
        self.assertEqual(d.active.freedom[plate], 0)
        self.assertEqual(d.active.freedom[other], 6)
        self.assertFalse(seating.scan(d, plate).rows)
        with self.assertRaisesRegex(ValueError, "changed"):
            seating.plan(d, scan, scan.rows)
        d.undo()
        self.assertEqual((d.state(), d.depth), before)
        d.redo()
        self.assertEqual([d.active.freedom[p] for p in pins], [1, 1])

    def test_rebuild_save_revision_and_step_has_positions_without_mates(self):
        with TemporaryDirectory() as tmp:
            d, report = rebuild(STEP, Path(tmp, "Revised.FCStd"))
            try:
                self.assertAlmostEqual(
                    report["volume_mm3"], 12 * (7200 - 2 * pi * 5.1**2), places=5
                )
                self.assertEqual(len(d.design[d.target]["mates"]), 4)
                target = Path(tmp, "Final.step")
                d.export_step(target, units="in", schema="AP242")
            finally:
                d.close()
            read, _ = Document.from_step(target)
            try:
                plate, pins, other = inventory(read)
                poses(read, pins, -43, 12)
                self.assertEqual(len(read.model.occurrences), 6)
                self.assertEqual(len(read.design["root"]["mates"]), 0)
                self.assertEqual(len(seating.scan(read, plate, clearance="0.21 mm").rows), 2)
            finally:
                read.close()

    def test_empty_and_ambiguous_matches_and_prevent_both_on_one_bore(self):
        d = self.setup_step()
        plate, pins, _, scan = matches(d)
        before = d.state(), d.depth
        ambiguous = seating.scan(d, plate, linear="80 mm")
        self.assertEqual(len(ambiguous.rows), 4)
        rows = [r for r in ambiguous.rows if r.moving == pins[0]]
        with self.assertRaisesRegex(ValueError, "at most one"):
            seating.plan(d, ambiguous, rows)
        duplicate = [r for r in ambiguous.rows if r.remote == rows[0].remote]
        with self.assertRaisesRegex(ValueError, "Interference"):
            seating.plan(d, ambiguous, duplicate)
        with self.assertRaises(ValueError):
            seating.plan(d, scan, [])
        with self.assertRaises(ValueError):
            seating.scan(d, pins[0])
        self.assertEqual((d.state(), d.depth), before)

    def test_shaft_clearances_endpoint_overlap_and_lock_switch(self):
        d = Document()
        self.addCleanup(d.close)
        plate, pin, shape = shaft(d)
        self.assertFalse(seating.scan(d, plate, linear="0.03 mm").rows)
        self.assertFalse(seating.scan(d, plate, clearance="0.08 mm").rows)
        review = seating.scan(d, plate, clearance="0.12 mm")
        (row,) = review.rows
        self.assertFalse(row.seated)
        self.assertAlmostEqual(row.engagement_mm, 6)
        self.assertAlmostEqual(row.offset_mm, 0.04)
        for lock in (False, True):
            c, details = seating.plan(d, review, review.rows, lock=lock)
            self.assertEqual(details, [(0, 1 if lock else 2)])
            self.assertAlmostEqual(c.model.world[pin].o[0], 0)
            self.assertAlmostEqual(d.model.world[pin].o[0], 0.04)
        d.commit(actions.move(d, pin, Frame((0, 0, 11))))
        self.assertFalse(seating.scan(d, plate).rows)
        d.commit(actions.move(d, pin, Frame((0, 0, 1))))
        d.make_work_part(pin)
        d.revise(shape, diameter="10.01 mm")
        d.make_work_part("")
        self.assertFalse(seating.scan(d, plate).rows)
        with self.assertRaises(ValueError):
            seating.scan(d, plate, angular="90 deg")
        with self.assertRaises(ValueError):
            seating.scan(d, plate, clearance="-1 mm")

    def test_coordinate_changes_follow_new_direct_features_and_undo(self):
        d = self.setup_step()
        plate, pins, _ = attach(d)
        d.make_work_part(plate)
        (imported,) = d.active.outputs
        shape = d.active.shapes[imported]
        left = min(
            (k for k, _ in face_options(shape, "resize_hole")),
            key=lambda ref: resolve(shape, ref).CenterOfMass.x,
        )
        m = d.create(
            "move_face",
            "Shift",
            target=imported,
            face=[left],
            motion="XYZ",
            x=5,
            face_rule="Mirror",
            end_plane="ABS.YZ",
        )
        self.assertEqual(sorted(round(d.model.world[k].o[0]) for k in pins), [-30, 30])
        height = d.create("move_face", "Raise", target=m, face=["Top"], distance=2)
        self.assertTrue(all(abs(d.model.world[p].o[2] - 12) < 1e-6 for p in pins))
        d.revise(m, x=-5)
        self.assertEqual(sorted(round(d.model.world[k].o[0]) for k in pins), [-40, 40])
        d.undo()
        d.undo()
        self.assertTrue(all(abs(d.model.world[p].o[2] - 10) < 1e-6 for p in pins))
        d.redo()
        d.redo()
        d.revise(height, distance=1)
        self.assertTrue(all(abs(d.model.world[p].o[2] - 11) < 1e-6 for p in pins))

    def test_without_follow_uses_original_feature_and_keeps_native_choice(self):
        d = self.setup_step()
        plate, pins, _ = attach(d, follow=False, lock=True)
        self.assertTrue(all(d.active.freedom[p] == 0 for p in pins))
        d.make_work_part(plate)
        (base,) = d.active.outputs
        d.create("move_face", "Raised", target=base, face=["Top"], distance=1)
        poses(d, pins, -35, 10)


class SeatPanel(Panel):
    def setUp(self):
        doc, _ = Document.from_step(STEP)
        self.addCleanup(doc.close)
        self.show(doc)
        self.base, self.pins, self.other = inventory(doc)

    def test_selected_reference_preview_subset_limit_clear_cancel_commit(self):
        w, d = self.w, self.d
        w.select_occurrence(self.base)
        w.search("constrain STEP")
        self.app.processEvents()
        p = w.editor
        self.assertEqual(p.kind, "seat_components")
        self.assertEqual(p.value("reference"), self.base)
        self.assertEqual(p.hits.count(), 2)
        self.assertFalse(p.ok.isEnabled())
        before = d.state(), d.depth
        p.hits.item(1).setCheckState(Qt.Checked)
        self.assertEqual(len(p.stats), 1)
        self.assertIn("2 new constraints", p.feedback.text())
        self.assertTrue(p.set_value("linear", "-1 mm"))
        self.assertFalse(p.ok.isEnabled())
        self.assertEqual(p.hits.count(), 0)
        p.set_value("linear", "0.1 mm")
        self.click(p.all)
        self.assertEqual(len(p.stats), 2)
        self.click(p.clear)
        self.assertFalse(p.ok.isEnabled())
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), before)
        p = self.panel("seat_components", self.base, lock=True, fix_reference=True)
        self.click(p.all)
        self.assertIn("4 new constraints", p.feedback.text())
        self.assertIn("Contact", p.details.text())
        self.assertTrue(all(p.change.model.parts["root"].freedom[k] == 0 for k in self.pins))
        self.assertEqual((d.state(), d.depth), before)
        self.click(p.ok)
        self.assertIsNone(w.editor)
        self.assertEqual(len(d.design["root"]["mates"]), 4)
        self.assertEqual(len(d.model.occurrences), 6)
        w.command("undo")
        self.assertEqual((d.state(), d.depth), before)

    def test_no_auto_choice_if_ambiguous_and_axis_only(self):
        p = self.panel("seat_components", self.base, linear="80 mm")
        self.click(p.all)
        self.assertEqual(p.choices(), [])
        self.assertFalse(p.ok.isEnabled())
        p.set_value("linear", "0.1 mm")
        p.set_value("seats", False)
        self.click(p.all)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertEqual(list(p.stats.values()), [(0, 2), (0, 2)])
        self.click(p.cancel)
