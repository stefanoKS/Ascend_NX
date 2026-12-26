"""Component identity through topology changes, shared installs and exact STEP."""

from math import dist, pi
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from assembly import actions
from assembly.components import insert
from assembly.configuration import edit_pattern, find_pattern
from assembly.components.deform_parts import install
from assembly.components.parts_library import preset
from assembly.components.parts_placement import place
from core.frames import ABS, Frame
from core.model import Document
from core.organize import modify, remove
from core.rigid import compose


def fixture(d, parent="", **settings):
    """A row of clearance holes through a part and one ordinary library bolt."""
    d.make_work_part(parent)
    plate = d.commit(actions.add_component(d, "Carrier plate"))
    path = "/".join(filter(None, (parent, plate)))
    d.make_work_part(path)
    d.parameter("Thickness", "length", "8 mm")
    d.parameter("Pitch", "length", "16 mm")
    base = d.create("block", "Stock", x=-20, y=-15, length=120, width=60, height="Thickness")
    cut = d.create("hole", "Clearance", target=base, x=0, y=0, diameter=7)
    feature = d.create(
        "pattern", "Bolt holes", target=cut, base=base, **(dict(count=4, pitch="Pitch") | settings)
    )
    d.make_work_part("")
    bolt = d.commit(place(d, kind="hex_bolt", forms=preset("hex_bolt")))
    return path, feature, bolt


def array(d, plate, feature, bolt, *, exclude=(), **settings):
    return d.commit(
        actions.pattern(
            d,
            bolt,
            layout="Reference",
            exclude=exclude,
            options=dict(feature=feature, carrier=plate, **settings),
        )
    )


def record(d, key):
    return find_pattern(d.design[d.target], key)


def member(r, key):
    return r["members"][r["slots"].index(key)]


class Reference(TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def blocked(self, message, action):
        d = self.d
        before = d.state(), d.depth
        with self.assertRaisesRegex(ValueError, message):
            action()
        self.assertEqual((d.state(), d.depth), before)

    def test_seating_spacing_quantity_undo_native_and_step(self):
        d = self.d
        plate, feature, bolt = fixture(d)
        before = d.depth
        last = array(d, plate, feature, bolt)
        self.assertEqual(d.depth, before + 1)
        slots = record(d, last)["members"]
        owner = d.model.owners[bolt]
        self.assertEqual(len(d.model.uses(owner)), 4)
        self.assertEqual(d.active.poses[bolt].o, (0, 0, 8))
        self.assertEqual(d.active.poses[last].o, (48, 0, 8))
        self.assertEqual(d.active.freedom[bolt], 0)
        d.parameter("Thickness", "length", "12 mm")
        d.parameter("Pitch", "length", "21 mm")
        self.assertEqual(d.active.poses[last].o, (63, 0, 12))
        d.make_work_part(plate)
        d.revise(feature, count=3)
        d.make_work_part("")
        self.assertEqual(len(d.model.uses(owner)), 3)
        self.assertNotIn(last, d.active.poses)
        d.undo()
        d.make_work_part("")
        self.assertEqual(record(d, last)["members"], slots)
        self.assertEqual(d.active.poses[last].o, (63, 0, 12))
        d.commit(edit_pattern(d, last, exclude=[3]))
        self.assertEqual(len(d.model.uses(owner)), 3)
        with TemporaryDirectory() as temp:
            native = Path(temp) / "fixture.FCStd"
            step = Path(temp) / "fixture.step"
            d.save(native)
            other = Document.open(native)
            self.addCleanup(other.close)
            self.assertEqual(record(other, last)["members"], slots)
            other.parameter("Pitch", "length", "19 mm")
            self.assertEqual(other.model.world[last].o, (57, 0, 12))
            report = other.export_step(step)
            self.assertEqual(report["solids"], 4)
            imported, _ = Document.from_step(step)
            self.addCleanup(imported.close)
            owners = set(imported.model.owners.values())
            paths = next(imported.model.uses(k) for k in owners if len(imported.model.uses(k)) == 3)
            self.assertEqual(
                {tuple(round(v, 5) for v in imported.model.world[k].o) for k in paths},
                {(0, 0, 12), (19, 0, 12), (57, 0, 12)},
            )
            other.commit(edit_pattern(other, last, exclude=[]))
            self.assertEqual(other.model.world[slots[1]].o, (38, 0, 12))

    def test_sparse_grid_row_identity_overrides_and_exclusions(self):
        d = self.d
        plate, feature, bolt = fixture(d, count=3, count2=2, pitch2=20, skip="2")
        last = array(d, plate, feature, bolt, exclude=[3], overrides=[[4, 0, 0, "2 mm", "90 deg"]])
        r = record(d, last)
        a, b, c = [member(r, key) for key in ("Axis3", "Axis1001", "Axis1002")]
        self.assertNotIn(b, d.model.world)
        self.assertEqual(d.model.world[a].o, (32, 0, 8))
        self.assertEqual(d.model.world[c].o, (16, 20, 10))
        self.assertLess(dist(d.model.world[c].x, (0, 1, 0)), 1e-6)
        d.make_work_part(plate)
        d.revise(feature, count=4, skip="")
        d.make_work_part("")
        self.assertEqual(record(d, last)["exclude"], [5])
        self.assertEqual(d.model.world[c].o, (16, 20, 10))
        self.assertNotIn(b, d.model.world)
        d.commit(edit_pattern(d, last, exclude=[]))
        self.assertEqual(d.model.world[b].o, (0, 20, 8))
        self.assertEqual(len(d.model.uses(d.model.owners[bolt])), 8)

    def test_dependent_mate_source_and_missing_axis_never_silently_rebound(self):
        d = self.d
        plate, feature, bolt = fixture(d)
        last = array(d, plate, feature, bolt)
        follower = d.commit(actions.add_component(d, "Witness"))
        d.commit(actions.constrain(d, "Rigid", follower, last, name="Witness seat"))
        self.blocked("Witness seat", lambda: edit_pattern(d, last, exclude=[4]))
        self.blocked("blocked", lambda: actions.move(d, last, ABS))
        self.blocked("reference component", lambda: modify(d, plate, suppressed=True))
        self.blocked("reference component", lambda: remove(d, plate))
        d.make_work_part(plate)
        self.blocked("Witness seat", lambda: d.revise(feature, count=3))
        self.blocked("Witness seat", lambda: d.revise(feature, skip="4"))
        self.blocked("named axes", lambda: modify(d, feature, suppressed=True))
        d.make_work_part("")
        d.commit(edit_pattern(d, last, options={"origin": "Axis2"}))
        self.assertEqual(d.model.world[bolt].o, (16, 0, 8))
        d.make_work_part(plate)
        self.blocked("seed axis", lambda: d.revise(feature, skip="2"))

    def test_nested_motion_and_regroup_with_unique_copy(self):
        d = self.d
        sub = d.commit(actions.add_component(d, "Machine"))
        plate, feature, bolt = fixture(d, sub)
        last = array(d, plate, feature, bolt, height=2, twist="90 deg")
        d.make_work_part(sub)
        carrier = Frame((5, -3, 7)).offset((0, 0, 0), (pi / 4, pi / 3, 0))
        d.commit(actions.move(d, plate.split("/")[1], carrier))
        d.make_work_part("")
        moved = Frame((64, 0, 50)).offset((0, 0, 0), (0, pi / 4, pi / 2))
        d.commit(actions.move(d, sub, moved))
        expected = compose(moved, carrier)
        self.assertLess(dist(d.model.world[last].o, expected.point((48, 0, 10))), 1e-6)
        self.assertLess(dist(d.model.world[last].x, expected.y), 1e-6)
        self.blocked("Group the reference", lambda: actions.regroup(d, [bolt], "Bolts"))
        shared = d.commit(actions.regroup(d, [sub, bolt], "Jig", Frame((0, 40, 7))))
        self.assertLess(
            dist(d.model.world[shared + "/" + last].o, expected.point((48, 0, 10))), 1e-6
        )
        copy = d.commit(actions.add_component(d, "Copy", definition=d.model.owners[shared]))
        d.commit(actions.make_unique(d, copy, "Jig copy"))
        original = d.design[d.model.owners[shared]]["patterns"][0]
        other = d.design[d.model.owners[copy]]["patterns"][0]
        self.assertNotEqual(original["options"]["carrier"][0], other["options"]["carrier"][0])
        self.assertEqual(original["options"]["carrier"][1], other["options"]["carrier"][1])
        self.assertEqual(len(d.model.uses(d.model.owners[shared + "/" + bolt])), 8)

    def test_preserve_seed_mate_and_change_plate_orientation(self):
        d = self.d
        plate, feature, bolt = fixture(d)
        d.commit(
            actions.constrain(
                d,
                "Rigid",
                bolt,
                plate,
                "ABS.Z",
                feature + ".Axis",
                distance=3,
                angle=45,
                name="Locate bolt",
            )
        )
        self.blocked("Locate bolt", lambda: array(d, plate, feature, bolt))
        last = array(d, plate, feature, bolt, mount=False)
        d.parameter("Thickness", "length", "13 mm")
        p = Frame((9, 24, 17)).offset((0, 0, 0), (pi / 3, pi / 5, pi / 2))
        d.commit(actions.move(d, plate, p))
        self.assertLess(dist(d.model.world[last].o, p.point((48, 0, 16))), 1e-6)
        self.assertLess(dist(d.model.world[last].x, d.model.world[bolt].x), 1e-6)

    def test_circular_feature_orientation_and_renumbered_axis_identity(self):
        d = self.d
        plate = d.commit(actions.add_component(d, "Flange"))
        d.make_work_part(plate)
        body = d.create("block", "Plate", x=-40, y=-40, length=80, width=80, height=6)
        hole = d.create("hole", "Bore", target=body, x=25, diameter=7)
        fid = d.create(
            "pattern",
            "Circle",
            target=hole,
            axis="ABS.Z",
            layout="Circular",
            count=4,
            spacing="Fill",
        )
        d.make_work_part("")
        seed = d.commit(place(d, kind="hex_bolt", forms=preset("hex_bolt")))
        last = array(d, plate, fid, seed)
        self.assertLess(dist(d.model.world[last].o, (0, -25, 6)), 1e-6)
        self.assertLess(dist(d.model.world[last].x, (0, -1, 0)), 1e-6)
        d.make_work_part(plate)
        d.revise(fid, count=6, skip="2", orientation="Fixed")
        self.assertLess(dist(d.model.world[last].o, (-25, 0, 6)), 1e-6)
        self.assertEqual(d.model.world[last].x, ABS.x)
        self.assertEqual(len(d.model.uses(d.model.owners[seed])), 5)

    def test_local_work_part_multihole_and_missing_mount(self):
        d = self.d
        base = d.create("block", "Base", length=80, width=40, height=6)
        hole = d.create("hole", "Row", target=base, diameter=7, centers=[[10, 10], [40, 15]])
        bolt = d.commit(place(d, kind="hex_bolt", forms=preset("hex_bolt")))
        self.blocked("mounting frame", lambda: array(d, "", hole, bolt, local="no.Frame"))
        last = array(d, "", hole, bolt, reverse_axis=True, height="1 mm")
        self.assertEqual(d.model.world[last].o, (40, 15, 7))
        self.assertEqual(d.model.world[bolt].z, (0, 0, -1))
        d.revise(hole, centers=[[5, 10], [30, 8], [35, 22]])
        self.assertEqual(len(d.model.uses(d.model.owners[bolt])), 3)
        self.assertEqual(d.model.world[last].o, (30, 8, 7))

    def test_installed_and_unique_carrier_retargets_only_its_feature(self):
        d = self.d
        plate, feature, bolt = fixture(d)
        last = array(d, plate, feature, bolt)
        pid = d.model.owners[plate]
        sibling = d.commit(
            actions.add_component(d, "Other", definition=pid, frame=Frame((0, 50, 0)))
        )
        stock = d.design[pid]["features"][0]["id"]
        d.commit(install(d, plate, "14 mm", feature=stock, field="height"))
        self.assertEqual(d.model.world[last].o, (48, 0, 14))
        self.assertEqual(d.model.at(sibling).anchors[feature + ".Axis"].o, (0, 0, 8))
        d.commit(actions.make_unique(d, plate, "Carrier"))
        replacement = record(d, last)["options"]["feature"]
        self.assertNotEqual(replacement, feature)
        self.assertIn(replacement + ".Axis", d.model.at(plate).anchors)
        self.assertIn(feature + ".Axis", d.model.at(sibling).anchors)
        d.parameter("Carrier_Pitch", "length", "19 mm")
        self.assertEqual(d.model.world[last].o, (57, 0, 14))
        self.assertEqual(d.model.at(sibling).anchors[feature + ".Axis4"].o, (48, 0, 8))

    def test_import_preserves_station_keys_and_renames_formula_references(self):
        d = self.d
        plate, feature, bolt = fixture(d)
        d.parameter("Axis", "length", "1 mm")
        d.parameter("Reference", "length", "2 mm")
        array(d, plate, feature, bolt, height="Axis", overrides=[[4, 0, 0, "Reference", 0]])
        host = Document()
        self.addCleanup(host.close)
        for key in ("Pitch", "Axis", "Reference"):
            host.parameter(key, "length", "5 mm")
        with TemporaryDirectory() as temp:
            path = Path(temp) / "Jig.FCStd"
            d.save(path)
            staged = insert.stage(path)
            for i in (2, 3):
                root = host.commit(insert.insert(host, staged, "Assembly", Frame((0, i * 100, 0))))
                r = host.design[host.model.owners[root]]["patterns"][0]
                self.assertEqual(r["options"]["origin"], "Axis")
                self.assertEqual(r["options"]["height"], f"Axis_{i}")
                self.assertEqual(r["options"]["overrides"][0][3], f"Reference_{i}")
                self.assertEqual(r["options"]["spacing"], "Pitch")
                last_path = root + "/" + member(r, "Axis4")
                self.assertEqual(host.model.world[last_path].o, (48, i * 100, 11))
                host.parameter(f"Pitch_{i}", "length", "18 mm")
                self.assertEqual(host.model.world[last_path].o, (54, i * 100, 11))
