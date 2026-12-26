"""Creation, reuse, replacement, group structure and occurrence-level variants."""

from math import pi

from assembly import actions as a
from assembly.components import insert
from assembly.components.parts_placement import place
from assembly.components.removal import remove_occurrences
from assembly.components.structure import reparent
from core.frames import ABS, Frame
from verification.actions import record, roundtrip, undo_redo

from .trial import Trial, volume


class Product(Trial):
    def test_create_and_share(self):
        d = self.d
        graph = d.design
        graph["root"]["name"] = "Guide"
        d.commit(d.plan_design(graph))
        child = self.check(
            "A003",
            "Create Plate in place in an empty Guide assembly.",
            lambda: a.add_component(d, "Plate"),
            lambda r, k: [
                r.design["root"]["name"],
                r.design[r.model.owners[k]]["name"],
                len(r.active.poses),
                len(r.design) - 1,
            ],
            ["Guide", "Plate", 1, 1],
            lambda: a.add_component(d, ""),
            "A blank component name left Guide empty.",
        )
        d.make_work_part(child)
        d.create("block", "Plate", length=20, width=10, height=3)
        d.make_work_part("")
        self.check(
            "A000",
            "Add an 8 × 6 × 4 mm block to a parent already containing a 600 mm³ plate.",
            lambda: d.plan_feature("block", "Support", dict(length=8, width=6, height=4)),
            lambda r, k: dict(
                parent_mm3=volume(r), child_mm3=volume(r, child), children=len(r.active.poses)
            ),
            dict(parent_mm3=192, child_mm3=600, children=1),
            lambda: d.plan_feature("block", "Invalid", dict(length=0, width=6, height=4)),
            "Zero-length stock was rejected with the plate still present.",
        )

    def test_saved_native_reuse(self):
        source = self.new_doc()
        source.create("block", "Rail", length=5, width=3, height=2)
        path = self.folder / "Rail.FCStd"
        source.save(path)
        data = insert.stage(path)
        d = self.d
        self.reject(lambda: place(d, source=data, quantity=2, pitch=0))
        before = d.state()
        d.commit(place(d, source=data, quantity=2, pitch="18 mm"))
        undo_redo(d, before)
        first, second = d.active.poses
        original = d.active.poses[second].o
        before = d.state()
        d.commit(a.move(d, first, Frame((4, 2, 0))))
        undo_redo(d, before)
        path.unlink()

        def inspect(r):
            self.assertEqual(r.model.owners[first], r.model.owners[second])
            return [
                len(r.design) - 1,
                r.active.poses[first].o,
                r.active.poses[second].o,
                volume(r, first),
                volume(r, second),
            ]

        values = inspect(d)
        roundtrip(d, lambda r: self.assertEqual(values, inspect(r)))
        record(
            "A002",
            "Insert a saved rail twice at 18 mm pitch and move just the first rail.",
            [[18, 0, 0], [1, [4, 2, 0], [18, 0, 0], 30, 30]],
            [original, values],
            "A zero-pitch row failed before insertion.",
            "Undid and redid both insertion and the independent move.",
            "Deleted the temporary source file and reopened the embedded pair with shared ownership.",
        )

    def test_regroup_and_move_between_parents(self):
        d = self.d
        left, right = self.pair()
        assembly = self.check(
            "A004",
            "Group two shoes under a parent translated to (8, 5, 2) mm and rotated 90°.",
            lambda: a.regroup(d, [left, right], "Pair", ABS.offset((8, 5, 2), (0, 0, pi / 2))),
            lambda r, k: [
                r.model.world[k + "/" + left].o,
                r.model.world[k + "/" + right].o,
                r.model.at(k).poses[left].o,
            ],
            [[3, 5, 2], [23, 5, 2], [0, 5, 0]],
            lambda: a.regroup(d, [], "Empty"),
            "An empty selection left both siblings in the original parent.",
        )
        destination = self.add("Housing", (10, 0, 2))
        d.make_work_part(destination)
        peer = self.add("Second mount", (-7, 5, 0), d.model.owners[assembly + "/" + left])
        d.make_work_part(assembly)
        bond = d.commit(a.constrain(d, "Bond", right, left, name="Keeper"))
        self.check(
            "A099",
            "Move the bonded shoe into Housing and explicitly match its reference to the second mount.",
            lambda: reparent(d, [right], destination, mapping={bond: peer}),
            lambda r, k: [
                r.model.world[destination + "/" + right].o,
                r.model.at(destination).poses[right].o,
                r.design[r.model.owners[destination]]["mates"][0]["reference"] == peer,
                len(r.active.poses),
            ],
            [[23, 5, 2], [13, 5, 0], True, 1],
            lambda: reparent(d, [right], destination),
            "Leaving Keeper unresolved blocked transfer and retained both original poses.",
            error="Keeper",
        )

    def test_remove_and_make_unique(self):
        d = self.d
        left, right = self.pair()
        parent = d.model.owners[left]
        third = self.add("Third", (45, 5, 2), parent)
        keeper = d.commit(a.constrain(d, "Bond", third, left, name="Keeper"))
        self.check(
            "A098",
            "Remove one of three shared 480 mm³ shoes and explicitly release its bond.",
            lambda: remove_occurrences(d, [third], release=[keeper]),
            lambda r, k: [
                len(r.model.uses(parent)),
                len(r.design),
                volume(r, left) + volume(r, right),
                len(r.design["root"]["mates"]),
            ],
            [2, 2, 960, 0],
            lambda: remove_occurrences(d, [third]),
            "A removal without permission to release Keeper was rejected.",
        )
        self.reject(lambda: a.make_unique(d, right, ""))
        before = d.state()
        d.commit(a.make_unique(d, right, "Custom shoe"))
        undo_redo(d, before)
        d.make_work_part(right)
        fid = d.design[d.target]["features"][0]["id"]
        before = d.state()
        d.revise(fid, height=13)
        undo_redo(d, before)

        def count(r):
            return [
                volume(r, left),
                volume(r, right),
                len(r.design) - 1,
                r.model.owners[left] != r.model.owners[right],
            ]

        values = count(d)
        roundtrip(d, lambda r: self.assertEqual(count(r), values))
        record(
            "A032",
            "Make the right shoe unique and increase its height from 8 to 13 mm.",
            [480, 780, 2, True],
            values,
            "An empty unique-part name preserved the shared definition.",
            "Undid and redid separation and the height edit independently.",
            "Both different volumes and definition identities survived reopen.",
        )

    def test_replacement_repairs_a_missing_role(self):
        d = self.d
        base = self.stock()
        larger = self.stock("Large", (60, 0, 0), 14)
        renamed = self.add("Replacement", (90, 0, 0))
        d.make_work_part(renamed)
        new = d.create("block", "Different label", length=12, width=5, height=18)
        d.make_work_part("")
        old = d.design[d.model.owners[base]]["features"][0]["id"]
        tool = self.add("Follower")
        mate = d.commit(a.constrain(d, "Align", tool, base, "ABS.XY", old + ".Top"))
        initial = d.active.poses[tool].o[2]
        before = d.state()
        d.commit(a.replace(d, base, d.model.owners[larger]))
        named = d.active.poses[tool].o[2]
        undo_redo(d, before)
        self.check(
            "A034",
            "Replace the supporting block by matching its top face by name, then repair a renamed face.",
            lambda: a.replace(d, base, d.model.owners[renamed], {(mate, "remote"): new + ".Top"}),
            lambda r, k: [
                initial,
                named,
                r.active.poses[tool].o[2],
                r.design["root"]["mates"][0]["remote"] == new + ".Top",
            ],
            [8, 14, 18, True],
            lambda: a.replace(d, base, d.model.owners[renamed]),
            "No matching top name blocked replacement until the new face was explicitly chosen.",
            error="replacement reference",
        )
