"""Verify interpart references in exact local coordinates and repair through Relink."""

from math import pi

from assembly import actions, links
from core.frames import ABS
from core.organize import modify, remove
from tests.mate_options.test_values import Panel
from verification.actions import record, roundtrip, undo_redo

from .trial import Trial, volume


class Associations(Trial, Panel):
    def test_published_and_direct_inputs(self):
        d = self.d
        d.parameter("Web", "length", "4 mm")
        face = d.add("plane", "Support", mode="offset", plane="ABS.XY", distance="Web")
        stock = d.create("block", "Plate", length=10, width=6, height="Web")
        a = d.commit(
            actions.add_component(d, "Pocket", frame=ABS.offset((20, 5, 0), (0, 0, pi / 2)))
        )
        b = self.add("Die", (0, 0, 15))
        before = d.state()
        pub = d.commit(links.publish(d, "Mounting plane", face))
        undo_redo(d, before)
        thick = self.check(
            "A058",
            "Publish the Support datum and Web dimension for the Die part.",
            lambda: links.publish(d, "Stock thickness", "=Web"),
            lambda r, k: [
                [p["name"], p["kind"], p["item"] in (face, "=Web")]
                for p in r.design["root"]["interfaces"]
            ],
            [["Mounting plane", "plane", True], ["Stock thickness", "expression", True]],
            lambda: links.publish(d, "Mounting plane", "=Web"),
            "Duplicate publication name rejected. Both publications are consumed in the die.",
        )
        d.make_work_part(a)
        uid = self.check(
            "A055",
            "Link the 10 × 6 × 4 mm plate into Pocket at (20, 5, 0) mm, rotated 90°.",
            lambda: links.link(d, "Reference plate", "", stock),
            lambda r, k: [
                list(r.active.shapes[k].CenterOfMass),
                r.active.shapes[k].Volume,
                r.active.shapes[k].BoundBox.XLength,
                r.active.shapes[k].BoundBox.YLength,
            ],
            [[-2, 15, 2], 240, 6, 10],
            lambda: links.link(d, "Loop", a, stock),
            "A self-reference to Pocket was rejected without a history entry.",
        )
        d.make_work_part(b)
        self.reject(lambda: links.link(d, "Unpublished", "", interface=stock), "published")
        before = d.state()
        datum = d.commit(links.link(d, "Seat", "", interface=pub))
        undo_redo(d, before)
        before = d.state()
        d.commit(links.link(d, "StockThickness", "", interface=thick))
        undo_redo(d, before)
        before = d.state()
        body = d.create("block", "Shoe", plane=datum, length=4, width=5, height="StockThickness")
        undo_redo(d, before)

        def shoe(r):
            s = r.model.at(b).shapes[body]
            return [s.BoundBox.ZMin, s.BoundBox.ZMax, s.Volume]

        read = shoe(d)
        roundtrip(d, lambda r: self.assertEqual(shoe(r), read))
        record(
            "A057",
            "Build a shoe at the published mounting plane in a die translated 15 mm along Z.",
            [-11, -7, 80],
            read,
            "A raw body ID was rejected as a publication.",
            "Undid and redid the linked plane, linked thickness and resulting shoe separately.",
            "Reopened the die and measured local Z limits and volume.",
        )
        d.make_work_part("")
        self.reject(lambda: links.publish(d, "", None, uid=pub, remove=True), "Relink")
        self.show(d)
        before = d.state()
        d.parameter("Web", "length", "7 mm")
        self.w.sync()
        p = self.panel("associations")
        depth = d.depth
        p.sync()
        self.assertIn("recomputed", p.feedback.text())
        self.assertEqual(d.depth, depth)
        self.w.cancel()

        def results(r):
            return [volume(r), r.model.at(a).shapes[uid].Volume, shoe(r)]

        changed = results(d)
        undo_redo(d, before)
        self.assertEqual(results(d), changed)
        roundtrip(d, lambda r: self.assertEqual(results(r), changed))
        record(
            "A064",
            "Change Web from 4 to 7 mm and synchronize the plate, pocket and die.",
            [420, 420, [-8, -1, 140]],
            changed,
            "Removing the used mounting plane publication was blocked.",
            "The update took one undo step. Synchronize added no redundant transaction.",
            "All three volumes and both shoe elevations regenerated on reopen.",
        )

    def test_missing_parent_recovery(self):
        d = self.d
        original = d.create("block", "Original", length=12, width=5, height=8)
        spare = d.create("block", "Replacement", x=50, length=14, width=8, height=3)
        child = self.add("Check fixture", (25, 0, 0))
        d.make_work_part(child)
        uid = d.commit(links.link(d, "Envelope", "", original))
        d.make_work_part("")
        self.reject(lambda: remove(d, original))
        d.make_work_part(child)
        d.commit(modify(d, uid, suppressed=True))
        d.make_work_part("")
        d.commit(remove(d, original))
        d.make_work_part(child)
        self.reject(lambda: modify(d, uid, suppressed=False))
        self.show(d)
        initial = d.state(), d.depth
        p = self.panel("associations")
        info = [
            p.list.count(),
            p.state,
            p.selected_pair() == ("", child),
            p.rows_data[0][1]["args"]["feature"] not in d.model.at("").shapes,
        ]
        p.relink()
        self.app.processEvents()
        e = self.w.editor
        self.assertTrue(e.set_value("item", spare))
        self.assertFalse(e.ok.isEnabled())
        self.w.cancel()
        self.assertEqual((d.state(), d.depth), initial)

        def suspended(r):
            owner, rec = next(links.associations(r))
            self.assertEqual(links.occurrence_pairs(r.model, owner, rec["args"]), [("", child)])
            self.assertTrue(rec["suppressed"])
            self.assertNotIn(rec["args"]["feature"], r.model.at("").shapes)

        roundtrip(d, suspended)
        record(
            "A056",
            "Inspect the suspended envelope and its missing parent in Associations.",
            [1, "Suppressed", True, True],
            info,
            "Deleting an active source failed. The suspended link cannot resume with the parent missing.",
            "Canceling the proposed repair preserved state and depth.",
            "Reopened the suspended link and verified its source and destination paths.",
            limits="The manager labels this inactive link Suppressed. The missing feature is detected on resume.",
        )
        e = self.panel("relink", link=uid, item=spare)
        self.assertFalse(e.ok.isEnabled())
        self.assertTrue(e.set_value("verified", True))
        self.click(e.ok)
        undo_redo(d, initial[0])
        if uid not in d.active.shapes:
            before = d.state()
            d.commit(modify(d, uid, suppressed=False))
            undo_redo(d, before)

        def inspect(r):
            rec = next(links.associations(r))[1]
            return [
                rec["id"] == uid,
                rec["args"]["feature"] == spare,
                list(r.model.at(child).shapes[uid].CenterOfMass),
                volume(r, child),
            ]

        result = inspect(d)
        roundtrip(d, lambda r: self.assertEqual(inspect(r), result))
        record(
            "A062",
            "Confirm the replacement plate then restore the envelope with the same link ID.",
            [True, True, [32, 4, 1.5], 336],
            result,
            "The task blocked OK until explicit confirmation and Cancel preserved the suspended link.",
            "Undo restored the old parent reference. Redo retained the verified one.",
            "The replacement source ID, local center and volume survived native reopen.",
        )
