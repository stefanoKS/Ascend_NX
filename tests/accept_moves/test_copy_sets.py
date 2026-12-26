"""Check reference-set assignments at individual and repeated assembly paths."""

from assembly import actions
from core import display
from core.frames import Frame
from tests.accept_assembly.trial import Trial, volume
from tests.mate_options.test_values import Panel
from verification.actions import roundtrip, undo_redo


def visible(model, path):
    return sorted(
        round(i["shape"].Volume, 6)
        for i in model.scene()
        if i["path"] == path or i["path"].startswith(path + "/")
    )


class SetTransfer(Trial, Panel):
    def shoe(self):
        d = self.d
        parent = d.work
        cid = self.stock("Shoe", (12, 4, 0))
        d.make_work_part("/".join(filter(None, (parent, cid))))
        key = d.create("block", "Cap", x=20, length=4, width=4, height=4)
        d.commit(display.reference_set(d, "Cap only", [key]))
        d.make_work_part(parent)
        return cid, key

    def test_mirror_and_copy_choices(self):
        d = self.d
        shoe, cap = self.shoe()
        d.commit(display.assign_reference_set(d, shoe, "Cap only"))
        self.show(d)
        before = d.state(), d.depth
        p = self.panel("move_component", shoe, copy=True, x=25)
        self.assertEqual(visible(p.change.model, p.change.uid), [64])
        p.set_value("copy_sets", False)
        self.assertEqual(visible(p.change.model, p.change.uid), [64, 480])
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), before)
        p = self.panel("mirror_component", shoe, method="Linked hand")
        self.assertEqual(visible(p.change.model, p.change.uid), [64])
        p.set_value("copy_sets", False)
        self.assertEqual(visible(p.change.model, p.change.uid), [64, 480])
        p.set_value("copy_sets", True)
        linked = p.change.uid
        self.click(p.ok)
        undo_redo(d, before[0])
        copy = d.commit(actions.move(d, shoe, Frame((45, 3, 0)), duplicate=True))
        reuse = d.commit(actions.mirror(d, shoe, "ABS.YZ", "Opposite"))
        independent = d.commit(actions.mirror(d, shoe, "ABS.YZ", "Separate", "Independent hand"))

        def inspect(r):
            self.assertEqual(visible(r.model, independent), [64])
            for path in (shoe, reuse, copy, linked, independent):
                self.assertAlmostEqual(volume(r, path), 544)
                self.assertEqual(visible(r.model, path), [64])

        inspect(d)
        roundtrip(d, inspect)
        # A set on a generated hand is local, and its body ID remains stable
        # across the first downstream machining feature on the source.
        d.make_work_part(shoe)
        d.create("hole", "Bore", target=cap, x=22, y=2, diameter=2)
        self.assertEqual(visible(d.model, linked), [51.433629])
        self.assertEqual(visible(d.model, independent), [64])
        d.undo()
        inspect(d)

    def test_nested_shared_parent_overrides(self):
        d = self.d
        first = self.add("West")
        d.make_work_part(first)
        shoe, _ = self.shoe()
        other = self.stock("Stop", (9, 10, 10))
        d.commit(display.reference_set(d, "Shoe only", [shoe]))
        d.make_work_part("")
        second = self.add("East", (100, 0, 0), d.model.owners[first])
        d.commit(display.assign_reference_set(d, first + "/" + shoe, "Cap only"))
        d.commit(display.assign_reference_set(d, first, "Shoe only"))
        d.make_work_part(first)
        duplicate = d.commit(actions.move(d, shoe, Frame((50, 0, 0)), duplicate=True))
        self.assertEqual(
            d.model.display["assignments"][first + "/" + duplicate]["name"], "Cap only"
        )
        self.assertNotIn(second + "/" + duplicate, d.model.display["assignments"])
        d.make_work_part("")
        before = d.state()
        hand = d.commit(actions.mirror(d, first, "ABS.YZ", "West RH", "Linked hand"))
        undo_redo(d, before)

        def check(r):
            partner = r.design[r.model.owners[hand]]
            children = {c["hand_driver"]["member"]: c["id"] for c in partner["components"]}
            self.assertEqual(set(children), {shoe, other, duplicate})
            self.assertEqual(partner["reference_sets"][0]["members"], [children[shoe]])
            self.assertEqual(visible(r.model, first), [64])
            self.assertEqual(visible(r.model, second), [64, 64, 480, 480, 480])
            self.assertEqual(visible(r.model, hand), [64])
            for k in (shoe, duplicate):
                assigned = r.model.display["assignments"][hand + "/" + children[k]]
                self.assertEqual(assigned["name"], "Cap only")
                self.assertEqual(assigned["owner"], r.model.owners[hand + "/" + children[k]])

        check(d)
        roundtrip(d, check)

    def test_unmapped_reference_set_requires_full_model(self):
        d = self.d
        shoe, _ = self.shoe()
        d.make_work_part(shoe)
        key = d.create("curve_line", "Witness", x=0, y=0, z=0, x2=3, y2=2, z2=1)
        d.commit(display.reference_set(d, "Witness only", [key]))
        d.make_work_part("")
        d.commit(display.assign_reference_set(d, shoe, "Witness only"))
        self.reject(
            lambda: actions.mirror(d, shoe, "ABS.YZ", "Other", "Linked hand"), "Witness only"
        )
        other = d.commit(actions.mirror(d, shoe, "ABS.YZ", "Other", "Linked hand", copy_sets=False))
        self.assertEqual(visible(d.model, other), [64, 480])
