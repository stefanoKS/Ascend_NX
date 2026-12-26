"""Assembly-only machining, exact ownership and occurrence-scoped export."""

from math import pi
from FreeCAD import Vector

from assembly import operations
from core.inspect_design import bodies
from core.model import Document
from verification.actions import match, record, roundtrip, undo_redo
from tests.accept_assembly.trial import Trial, volume


class Machining(Trial):
    def test_precise_promotion(self):
        d = self.d
        left, right = self.pair()
        source = d.model.owners[left]
        raw = d.design[source]
        before = d.state()
        d.commit(operations.promote(d, left, "Machined shoe"))
        undo_redo(d, before)
        self.reject(lambda: operations.promote(d, left), "already")
        promoted = d.model.owners[left]
        d.make_work_part(left)
        linked = next(iter(d.active.outputs))
        before = d.state()
        bore = d.create("hole", "Ream", target=linked, x=3, y=2.5, diameter=3)
        undo_redo(d, before)

        def inspect(r):
            variant = r.model.at(left).shapes[bore]
            master = next(iter(r.model.at(right).outputs))
            original = r.model.at(right).shapes[master]
            probe = Vector(3, 2.5, 4)
            return [
                r.model.owners[left] != source,
                r.model.owners[right] == source,
                r.design[promoted]["promotion"]["source"] == source,
                r.design[source] == raw,
                original.isInside(probe, 1e-7, False),
                variant.isInside(probe, 1e-7, False),
                volume(r, left),
                volume(r, right),
            ]

        values = inspect(d)
        d.make_work_part("")
        roundtrip(d, lambda r: match(values, inspect(r)))
        before = d.state()
        d.commit(operations.restore(d, left))
        self.assertEqual(d.model.owners[left], source)
        self.assertAlmostEqual(volume(d, left), 480)
        d.undo()
        self.assertEqual(d.state(), before)
        record(
            "M075",
            "Promote the left shoe, machine a through bore, then restore and undo the restoration.",
            [True, True, True, True, True, False, 480 - 18 * pi, 480],
            values,
            "A second promotion failed. Restore removed the drilled variant and brought back the master.",
            "Promotion and machining were undone and redone separately. Undo of Restore recovered the bore.",
            "Reopened and checked the untouched source definition and material at the bore center.",
        )

    def test_selective_assembly_cut(self):
        d = self.d
        left, right = self.pair()
        source = d.model.owners[left]
        spare = self.add("Reserve", (50, 5, 2), source)
        master = d.design[source]
        # The tool overlaps both the left and right shoes. Only Left is selected.
        tool = d.create("block", "Cutter", x=8, y=6, z=-1, length=24, width=2, height=12)

        def plan(targets):
            return operations.cut(d, "Clearance", tool, {path: "" for path in targets})

        self.reject(lambda: plan([left, spare]))
        before = d.state()
        uid = d.commit(plan([left]))

        def inspect(r):
            values = {title.split(" / ")[0]: s for _, title, s, _ in bodies(r)}
            self.assertEqual(set(values), {"Left", "Right", "Reserve"})
            return [
                values["Left"].Volume,
                values["Right"].Volume,
                values["Reserve"].Volume,
                values["Left"].isInside(Vector(10, 7, 5), 1e-7, False),
                values["Right"].isInside(Vector(27, 7, 5), 1e-7, False),
                r.model.owners[right] == r.model.owners[spare] == source,
                r.design[source] == master,
            ]

        values = inspect(d)
        undo_redo(d, before)
        self.reject(lambda: operations.restore(d, left), "Remove the assembly cuts")
        before = d.state()
        d.commit(operations.edit_cut(d, uid, suppressed=True))
        self.assertAlmostEqual(volume(d, left), 480)
        d.undo()
        self.assertEqual(d.state(), before)
        roundtrip(d, lambda r: match(values, inspect(r)))
        dest = self.folder / "Shoes.step"
        d.export_step(dest)
        decoded, _ = Document.from_step(dest)
        self.addCleanup(decoded.close)
        reread = sorted(s.Volume for _, _, s, _ in bodies(decoded))
        record(
            "M085",
            "Cut Left only with a tool intersecting Left and Right. Keep Right and Reserve on their master.",
            [[368, 480, 480, False, True, True, True], [368, 480, 480]],
            [values, reread],
            "Selecting a missed target failed atomically. Restore remained blocked until the cut was removed.",
            "Undo and redo checked the cut. Suppression restored 480 mm³ and undo restored the notch.",
            "Native reopen retained ownership and material. STEP readback measured three solid volumes.",
            limits="STEP verified locally with the pinned translator.",
        )
