"""Array, state, true reflection and nested subassembly verification."""

from math import pi

import Part
from assembly import actions as a
from assembly.configuration import arrangement, edit_pattern, find_pattern, suppression_rule
from core.frames import Frame, cross, dot
from core.model import Document, placement
from core.inspect_design import bodies
from core.organize import modify
from verification.actions import record, roundtrip, undo_redo
from .trial import Trial


def xcoords(d):
    return sorted(f.o[0] for f in d.active.poses.values())


def bore(d, path):
    state = d.model.at(path)
    (uid,) = state.outputs
    shape = state.shapes[uid].copy()
    f = d.model.world[path]
    shape.Placement = placement(f).multiply(shape.Placement)
    (wall,) = [face for face in shape.Faces if isinstance(face.Surface, Part.Cylinder)]
    x, y, z = wall.CenterOfMass
    return [x, y, wall.BoundBox.ZMin, wall.BoundBox.ZMax, dot(cross(f.x, f.y), f.z)]


class Variants(Trial):
    def test_axial_repetition_and_circular_increment(self):
        d = self.d
        seed = self.stock("Post", (12, 0, 1))
        radial = d.commit(a.pattern(d, seed, "ABS.Z", 4, pi / 2, circular=True))
        initial = d.active.poses[radial].o
        self.check(
            "A030",
            "Change a four-post quarter-turn pattern to five positions at 60° and omit station 3.",
            lambda: edit_pattern(d, radial, count=5, spacing="60 deg", exclude=[3]),
            lambda r, k: [
                initial,
                len(r.active.poses),
                find_pattern(r.design["root"], k)["exclude"],
                sorted(round(f.o[0], 7) for f in r.active.poses.values()),
            ],
            [[0, -12, 1], 4, [3], [-12, -6, 6, 12]],
            lambda: edit_pattern(d, radial, spacing="360 deg"),
            "A complete turn as the pitch would repeat the seed and was refused.",
            error="repeats",
        )

    def test_grid_sharing_and_exclusion_retention(self):
        d = self.d
        seed = self.stock()

        def pattern(rows):
            return a.pattern(
                d,
                seed,
                "ABS.X",
                4,
                20,
                layout="Linear",
                options=dict(count2=rows, axis2="ABS.Y", pitch2=16),
                exclude=[3],
            )

        last = self.check(
            "A036",
            "Create a two-row, four-column grid of one shoe, omitting station 3.",
            lambda: pattern(2),
            lambda r, k: [
                len(r.model.occurrences),
                len(set(r.model.owners.values())) - 1,
                len(r.model.uses(r.model.owners[seed])),
                r.active.poses[k].o,
            ],
            [7, 1, 7, [60, 16, 0]],
            lambda: pattern(400),
            "A 1,600-position request exceeded the station limit and allocated no occurrences.",
        )
        rule = find_pattern(d.design["root"], last)
        missing = rule["members"][1]
        self.check(
            "A037",
            "Adjust grid pitches from 20 and 16 mm to 24 and 19 mm, retaining the excluded ID.",
            lambda: edit_pattern(d, last, spacing=24, options=dict(pitch2=19)),
            lambda r, k: [
                r.active.poses[last].o,
                missing not in r.active.poses,
                find_pattern(r.design["root"], last)["retired"][0]["id"] == missing,
            ],
            [[72, 19, 0], True, True],
            lambda: edit_pattern(d, last, exclude=[1]),
            "Excluding the seed was rejected. The omitted station remained recoverable.",
        )

    def test_arrangements_and_expression(self):
        d = self.d
        left, right = self.pair()
        d.commit(arrangement(d, "Working"))
        d.commit(a.move(d, right, Frame((53, 5, 2))))
        d.commit(modify(d, left, suppressed=True))
        d.commit(arrangement(d, "Service"))

        def state(r, key):
            service = arrangement(r, "Service", "Restore").model.world
            return [xcoords(r), service[right].o, left in service]

        self.check(
            "A024",
            "Restore Working and preview Service from its stored placement and suppression settings.",
            lambda: arrangement(d, "Working", "Restore"),
            state,
            [[3, 23], [53, 5, 2], False],
            lambda: arrangement(d, "Missing", "Restore"),
            "A missing arrangement left the Service position unchanged.",
        )
        d.parameter("Span", "length", "9 mm")
        d.commit(suppression_rule(d, right, "Span > 20 mm"))
        self.reject(lambda: suppression_rule(d, right, "Span > 2 deg"))
        before = d.state()
        d.commit(suppression_rule(d, right, "Span > 10 mm"))
        undo_redo(d, before)
        active = len(d.active.poses)
        before = d.state()
        d.parameter("Span", "length", "12 mm")
        undo_redo(d, before)
        roundtrip(d, lambda r: self.assertNotIn(right, r.active.poses))
        record(
            "A039",
            "Lower the length threshold to 10 mm and drive Span from 9 to 12 mm.",
            [2, 1, True],
            [active, len(d.active.poses), right not in d.model.world],
            "A length-to-angle comparison was refused.",
            "Undid and redid the predicate edit and dimension change.",
            "Reopened the rule with the right shoe inactive.",
        )

    def test_suppress_and_resume_under_a_bond(self):
        d = self.d
        left, right = self.pair()
        owner = d.model.owners[right]
        d.commit(a.constrain(d, "Bond", right, left, name="Tie"))

        def exported(r, uid):
            file = self.folder / "single.step"
            r.export_step(file)
            test, _ = Document.from_step(file)
            try:
                solids = [s for _, _, item, _ in bodies(test) for s in item.Solids]
                return [
                    right in r.active.poses,
                    owner in r.design,
                    len(solids),
                    sum(s.Volume for s in solids),
                ]
            finally:
                test.close()

        self.check(
            "A040",
            "Suppress the moving shoe and read back the default STEP assembly.",
            lambda: modify(d, right, suppressed=True),
            exported,
            [False, True, 1, 480],
            lambda: modify(d, left, suppressed=True),
            "A suppressed reference would break Tie, so only the follower could be suppressed.",
            limits="The STEP readback used the integrated reader.",
        )
        d.commit(modify(d, left, suppressed=True))
        self.reject(lambda: modify(d, right, suppressed=False), "Tie")
        d.undo()
        d.commit(a.move(d, left, Frame((12, 8, 4))))
        before = d.state()
        d.commit(modify(d, right, suppressed=False))
        undo_redo(d, before)
        roundtrip(d, lambda r: self.assertEqual(r.active.poses[right].o, (32, 8, 4)))
        record(
            "A041",
            "Resume the follower after moving its reference and recover the bonded 20 mm offset.",
            [[32, 8, 4], 0, 2],
            [d.active.poses[right].o, d.active.freedom[right], len(d.model.uses(owner))],
            "Restoration first failed with the reference suppressed. Restoring it allowed reseating.",
            "Undo removed the follower again. Redo restored the solved pair.",
            "Reopened the pair and checked the recovered follower placement.",
        )

    def test_keyed_stop(self):
        d = self.d
        source = self.add("Original", (-52, 12, 10))
        d.make_work_part(source)
        stock = d.create("block", "Stop", length=24, width=16, height=8)
        cut = d.create("hole", "Blind", target=stock, x=5, y=4, diameter=4, through=False, depth=3)
        d.make_work_part("")
        linked = self.check(
            "A038",
            "Reflect a stop with a 3 mm blind bore across the assembly YZ plane.",
            lambda: a.mirror(d, source, "ABS.YZ", "Partner", "Linked hand"),
            lambda r, k: bore(r, k),
            [47, 16, 15, 18, 1],
            lambda: a.mirror(d, source, "ABS.X", "Wrong", "Linked hand"),
            "An axis selected as the mirror plane was rejected.",
            limits="Values are bore X and Y, lower and upper Z in mm and rotation determinant.",
        )
        before = d.state()
        independent = d.commit(a.mirror(d, source, "ABS.YZ", "Separate", "Independent hand"))
        undo_redo(d, before)
        d.make_work_part(source)
        self.reject(lambda: d.revise(cut, x=80))
        before = d.state()
        d.revise(cut, x=7)
        undo_redo(d, before)

        def centers(r):
            return [bore(r, p)[0] for p in (source, linked, independent)]

        roundtrip(d, lambda r: self.assertEqual([round(x) for x in centers(r)], [-45, 45, 47]))
        record(
            "A103",
            "Move the original bore from local X = 5 to 7 mm and compare the two reflected definitions.",
            [-45, 45, 47],
            centers(d),
            "Moving the bore outside the stock was rejected.",
            "Undid and redid both the independent mirror and the original hole edit.",
            "Remeasured original, linked and independent bore X coordinates after reopen.",
        )

    def test_nested_mapped_hand(self):
        d = self.d
        left, right = self.pair()
        d.commit(a.constrain(d, "Bond", right, left))
        assembly = d.commit(a.regroup(d, [left, right], "Unit"))
        seat = d.commit(
            a.constrain(
                d, "Distance", assembly, local="ABS.XY", remote="ABS.XY", distance=4, name="Seat"
            )
        )

        def mirror(mapping):
            return a.mirror(d, assembly, "ABS.YZ", "Hand", "Linked hand", mapping=mapping)

        def result(r, key):
            members = [p for p in r.model.world if p.startswith(key + "/")]
            return [
                sorted(r.model.world[p].o for p in members),
                len({r.model.owners[p] for p in members}),
                r.design["root"]["mates"][-1]["moving"] == key,
            ]

        self.check(
            "A104",
            "Mirror a nested bonded unit and explicitly remap its 4 mm seat to the parent plane.",
            lambda: mirror({seat: "ABS.XY"}),
            result,
            [[[-23, 5, 6], [-3, 5, 6]], 1, True],
            lambda: mirror({}),
            "The missing Seat mapping blocked the nested mirror.",
            error="Seat",
        )
