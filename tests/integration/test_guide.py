"""Numerical and native checks of the guide fixture through the public document API."""

from itertools import combinations
import json
from math import cos, pi, radians, sin
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree
from zipfile import ZipFile

import FreeCAD as App
import Part

from assembly import actions
from core.design import feature, from_products
from core.frames import ABS, Frame
from core.guide import guide
from core.model import Document
from core.organize import modify, rename, reorder

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = json.loads((ROOT / "docs/fixtures/guide-fixture.json").read_text(encoding="utf-8"))


def paths(doc):
    return {record["name"]: path for path, record in doc.model.occurrences.items()}


def features(doc):
    return {f["name"]: f["id"] for f in doc.design[doc.target]["features"]}


def body(doc, path):
    part = doc.model.parts[doc.model.owners[path]]
    (result,) = (part.shapes[key] for key in part.outputs if part.shapes[key].Solids)
    return result


def world_body(doc, path):
    frame = doc.model.world[path]
    shape = body(doc, path).copy()
    rotation = App.Rotation(*(App.Vector(*v) for v in (frame.x, frame.y, frame.z)), "XYZ")
    shape.Placement = App.Placement(App.Vector(*frame.o), rotation).multiply(shape.Placement)
    return shape


def inspect_native(path, output):
    """Run from a child interpreter using a fresh host profile."""
    doc = Document.open(path)
    try:
        pin = paths(doc)["Pin-L"]
        result = dict(
            state=doc.state(),
            uses=doc.model.uses(doc.model.owners[pin]),
            origin=doc.model.world[pin].o,
            freedom=doc.active.freedom[pin],
            depth=doc.depth,
            dirty=doc.dirty,
            volume=body(doc, pin).Volume,
        )
        doc.parameter("HalfSpacing", "length", 40)
        result["edited"] = doc.model.world[pin].o
        doc.undo()
        result["restored"] = doc.model.world[pin].o
        Path(output).write_text(json.dumps(result), encoding="utf-8")
    finally:
        doc.close()


class GuideTrial(unittest.TestCase):
    def fixture(self, full=False):
        d = guide(full)
        self.addCleanup(d.close)
        return d, paths(d)

    def assertPoint(self, actual, expected):
        for a, b in zip(actual, expected, strict=True):
            self.assertAlmostEqual(a, b, delta=1e-6)

    def assertPose(self, frame, origin, yaw):
        c, s = cos(radians(yaw)), sin(radians(yaw))
        self.assertPoint(frame.o, origin)
        self.assertPoint(frame.x, (c, s, 0))
        self.assertPoint(frame.y, (-s, c, 0))
        self.assertPoint(frame.z, (0, 0, 1))

    def test_t01_work_part_context_wcs_and_mixed_owner(self):
        d, p = self.fixture(True)
        state = d.state()
        d.make_work_part(p["Plate-1"])
        self.assertEqual(len(d.local_nodes), 2)
        csys = next(uid for uid, n in d.local_nodes.items() if n["kind"] == "csys")
        d.move_wcs((73, -12, 9), (0, 0, 90))
        self.assertEqual(d.ref(csys + ".XY"), ABS)
        self.assertEqual(d.state(), state)
        d.make_work_part(p["Left"])
        self.assertEqual(d.wcs, ABS)
        displayed = {item["path"]: item for item in d.model.scene(d.work)}
        self.assertEqual(set(displayed), set(p.values()) - {p["Stops-1"]})
        self.assertFalse(displayed[p["Left"]]["context"])
        self.assertTrue(displayed[p["Right"]]["context"])
        self.assertPose(displayed[p["Right"]]["frame"], (104, 0, 0), 0)
        self.assertEqual(d.depth, 0)
        child = d.commit(
            actions.add_component(d, "Insert", new_name="Insert", frame=Frame((5, 4, 8)))
        )
        d.make_work_part(p["Left"] + "/" + child)
        d.create("cylinder", "Insert body", diameter=4, height=2)
        self.assertPose(d.model.world[d.work], (-47, 16, 18), 0)
        self.assertAlmostEqual(body(d, p["Left"]).Volume, 3072 - 12 * pi)
        self.assertAlmostEqual(body(d, d.work).Volume, 8 * pi)
        d.undo()
        d.undo()
        self.assertEqual(d.work, p["Left"])
        self.assertEqual(d.state(), state)

    def test_t02_nested_section_cancel_atomic_undo_and_stale_previews(self):
        d, p = self.fixture()
        d.make_work_part(p["Plate-1"])
        start = d.state()
        section = feature(
            "sketch", "Circle", dict(plane="ABS.XY", elements=[dict(type="circle", diameter=4)])
        )
        change = d.plan_feature(
            "extrude", "Tube blank", dict(section=section["id"], end=10), nested=section
        )
        preview = change.model.parts[d.target].shapes
        self.assertAlmostEqual(preview[change.uid].Volume, 40 * pi)
        self.assertNotIn(section["id"], d.active.shapes)
        self.assertEqual(d.state(), start)
        d.make_work_part(p["Pin-R"])
        with self.assertRaisesRegex(ValueError, "Stale"):
            d.commit(change)
        d.make_work_part(p["Plate-1"])
        accepted = d.plan_feature(
            "extrude", "Tube blank", dict(section=section["id"], end=10), nested=section
        )
        d.commit(accepted)
        self.assertEqual(d.depth, 1)
        d.undo()
        self.assertEqual(d.state(), start)
        with self.assertRaisesRegex(ValueError, "Stale"):
            d.commit(accepted)
        d.redo()
        self.assertIn(section["id"], d.active.shapes)
        self.assertAlmostEqual(d.active.shapes[accepted.uid].Volume, 40 * pi)

    def test_t04_spacing_undo_preview_boolean_and_repeated_blind_cut(self):
        d, p = self.fixture()
        d.make_work_part(p["Plate-1"])
        ids = features(d)
        self.assertAlmostEqual(d.active.shapes[ids["Plate blank"]].Volume, 76800)
        self.assertAlmostEqual(d.active.shapes[ids["Square back"]].Volume, 72000)
        before = d.state()
        d.parameter("HalfSpacing", "length", 40)
        for name, x in (("Pin-L", -40), ("Pin-R", 40)):
            self.assertPose(d.model.world[p[name]], (x, 0, 10), 0)
        d.undo()
        self.assertEqual(d.state(), before)
        self.assertAlmostEqual(sum(body(d, key).Volume for key in p.values()), 72000 + 512 * pi)
        with self.assertRaises(ValueError):
            d.parameter("HalfSpacing", "length", 80)
        self.assertEqual(d.state(), before)
        section = d.create(
            "sketch",
            "Auxiliary",
            elements=[dict(type="rectangle", x=50, y=-10, width=20, height=20)],
        )
        block = d.create("extrude", "Second solid", section=section, end=10)
        self.assertAlmostEqual(d.active.shapes[block].Volume, 4000)
        for mode, volume in (
            ("Unite", 74000 - 500 * pi),
            ("Subtract", 70000 - 500 * pi),
            ("Intersect", 2000),
        ):
            result = d.create("boolean", mode, boolean=mode, target=ids["Right bore"], tool=block)
            self.assertAlmostEqual(d.active.shapes[result].Volume, volume)
            d.undo()
        first = d.create(
            "hole", "Pilot", target=block, x=54, y=0, diameter=2, depth=2, through=False
        )
        pattern = d.create("pattern", "Pilots", base=block, target=first, count=3, pitch=5)
        self.assertAlmostEqual(d.active.shapes[pattern].Volume, 4000 - 6 * pi)
        d.revise(first, depth=4)
        d.revise(pattern, pitch=6)
        result = d.active.shapes[pattern]
        self.assertAlmostEqual(result.Volume, 4000 - 12 * pi)
        for x in (54, 60, 66):
            self.assertFalse(result.isInside(App.Vector(x, 0, 7), 1e-7, True))
            self.assertTrue(result.isInside(App.Vector(x, 0, 5), 1e-7, True))

    def test_t07_reorder_suppression_and_support_repair(self):
        d, p = self.fixture()
        d.make_work_part(p["Plate-1"])
        ids = features(d)
        d.commit(reorder(d, ids["Trim line"], -1))
        self.assertEqual(features(d), ids)
        datum = ids["Plate footprint"]
        d.revise(datum, elements=[dict(type="rectangle", x=-60, y=-30, width=120, height=65)])
        self.assertAlmostEqual(d.active.shapes[ids["Plate blank"]].Volume, 78000)
        self.assertAlmostEqual(body(d, d.work).Volume, 72000 - 500 * pi)
        state, depth = d.state(), d.depth
        with self.assertRaisesRegex(ValueError, "Left bore.*Square back"):
            modify(d, ids["Square back"], suppressed=True)
        with self.assertRaisesRegex(ValueError, "Left bore"):
            d.revise(ids["Left bore"], plane=ids["Square back"] + ".Missing")
        self.assertEqual((d.state(), d.depth), (state, depth))
        d.revise(ids["Left bore"], plane="ABS.XY")
        self.assertEqual(features(d), ids)
        self.assertAlmostEqual(body(d, d.work).Volume, 72000 - 500 * pi)
        d.undo()
        self.assertEqual(d.state(), state)

    def test_t08_freedoms_lock_and_conflicting_distance(self):
        d, p = self.fixture()
        plate, pin = p["Plate-1"], p["Pin-L"]
        axis, seat = (m for m in d.design["root"]["mates"] if m["moving"] == pin)
        d.commit(modify(d, seat["id"], suppressed=True))
        d.commit(modify(d, axis["id"], suppressed=True))
        self.assertEqual(d.active.freedom[pin], 6)
        d.commit(actions.move(d, pin, Frame((-20, 8, 16))))
        d.commit(modify(d, axis["id"], suppressed=False))
        self.assertEqual(d.active.freedom[pin], 2)
        self.assertPose(d.active.poses[pin], (-35, 0, 16), 0)
        d.commit(modify(d, seat["id"], suppressed=False))
        self.assertEqual(d.active.freedom[pin], 1)
        self.assertPose(d.active.poses[pin], (-35, 0, 10), 0)
        lock = d.commit(actions.constrain(d, "Lock rotation", pin, plate))
        self.assertEqual(d.active.freedom[pin], 0)
        d.commit(modify(d, lock, suppressed=True))
        self.assertEqual(d.active.freedom[pin], 1)
        state, depth = d.state(), d.depth
        with self.assertRaisesRegex(ValueError, "Left axis"):
            actions.move(d, pin, Frame((-34, 0, 10)))
        with self.assertRaisesRegex(ValueError, "Shoulder contact.*Extra gap.*conflict"):
            actions.constrain(
                d, "Distance", pin, plate, "ABS.XY", seat["remote"], distance=3, name="Extra gap"
            )
        self.assertEqual((d.state(), d.depth), (state, depth))
        self.assertPose(d.active.poses[pin], (-35, 0, 10), 0)
        with self.assertRaisesRegex(ValueError, "fixed"):
            actions.move(d, plate, Frame((2, 0, 0)))
        d.commit(actions.fix(d, plate, False))
        self.assertEqual(d.active.freedom[plate], 6)

    def test_t08_suppress_touch_move_cancel_commit_and_reseat(self):
        d, p = self.fixture()
        pin = p["Pin-L"]
        seat = next(
            m for m in d.design["root"]["mates"] if m["moving"] == pin and m["kind"] == "Touch"
        )
        d.commit(modify(d, seat["id"], suppressed=True))
        self.assertEqual(d.active.freedom[pin], 2)
        self.assertPose(d.active.poses[pin], (-35, 0, 10), 0)
        motion = actions.displacement(d.active.poses[pin], (0, 0, 3), (0, 0, 0))
        preview = actions.move(d, pin, motion)
        self.assertPose(preview.model.world[pin], (-35, 0, 13), 0)
        self.assertPose(d.model.world[pin], (-35, 0, 10), 0)
        d.commit(actions.move(d, pin, motion))
        self.assertPose(d.model.world[pin], (-35, 0, 13), 0)
        d.commit(modify(d, seat["id"], suppressed=False))
        self.assertPose(d.model.world[pin], (-35, 0, 10), 0)

    def test_t09_shared_and_unique_head_height(self):
        d, p = self.fixture()
        left, right = p["Pin-L"], p["Pin-R"]
        shared = d.model.owners[right]
        self.assertEqual(set(d.model.uses(shared)), {left, right})
        d.make_work_part(right)
        d.parameter("HeadHeight", "length", "5 mm")
        for pin in (left, right):
            self.assertAlmostEqual(body(d, pin).Volume, 570 * pi)
            self.assertAlmostEqual(d.model.world[pin].o[2], 10)
        d.undo()
        d.make_work_part("")
        d.commit(actions.make_unique(d, right, "Unique"))
        self.assertNotEqual(d.model.owners[right], shared)
        self.assertEqual(d.model.uses(shared), [left])
        d.make_work_part(right)
        self.assertIn("Unique_HeadHeight", d.meta["parameters"])
        d.parameter("Unique_HeadHeight", "length", 5)
        self.assertAlmostEqual(body(d, right).Volume, 570 * pi)
        self.assertAlmostEqual(body(d, left).Volume, 506 * pi)
        d.undo()
        d.undo()
        self.assertEqual(d.target, shared)
        self.assertEqual(set(d.model.uses(shared)), {left, right})

    def test_t09_linked_and_independent_hands(self):
        d, p = self.fixture(True)
        stops = p["Stops-1"]
        d.make_work_part(stops)
        left = p["Left"].split("/")[-1]
        # Parent Z rotation carries its local ZX plane onto the root YZ plane.
        copy = d.commit(actions.mirror(d, left, "ABS.ZX", "Independent", "Independent hand"))
        independent = stops + "/" + copy
        self.assertPose(d.model.world[independent], (52, 12, 10), 0)
        d.make_work_part(p["Left"])
        d.revise(features(d)["Blind bore"], x=7)
        for path, x in ((p["Left"], -45), (p["Right"], 45), (independent, 47)):
            stop = world_body(d, path)
            (bore,) = (f for f in stop.Faces if isinstance(f.Surface, Part.Cylinder))
            self.assertPoint((bore.Surface.Center.x, bore.Surface.Center.y), (x, 16))
            self.assertAlmostEqual(bore.BoundBox.ZMax, 18)
            self.assertAlmostEqual(bore.BoundBox.ZMin, 15)
            self.assertAlmostEqual(bore.Surface.Radius, 2)
            self.assertTrue(stop.isInside(App.Vector(x, 16, 14), 1e-7, True))
            self.assertFalse(stop.isInside(App.Vector(x, 16, 17), 1e-7, True))

    def test_t10_nested_reference_poses_quantities_contact_and_overlap(self):
        d, p = self.fixture(True)
        self.assertEqual(len(d.design), FIXTURE["expected"]["definitions_including_root"])
        self.assertEqual(len(p), FIXTURE["expected"]["nonroot_occurrences"])
        solids = {}
        for rec in FIXTURE["occurrences"]:
            name = rec["id"]
            path = p[name]
            part = d.model.owners[path]
            self.assertEqual(d.design[part]["name"], rec["definition"])
            parent, _, child = path.rpartition("/")
            owner = d.model.owners[parent]
            self.assertEqual(d.design[owner]["name"], rec["parent"])
            local = d.model.parts[owner]
            self.assertPose(local.poses[child], rec["translation"], rec["rz"])
            self.assertPose(
                d.model.world[path], rec["expected_world_origin"], rec["expected_world_rz"]
            )
            self.assertEqual(local.freedom[child], 1 if rec["definition"] == "Pin" else 0)
            desc = FIXTURE["definitions"][rec["definition"]]
            if desc["type"] == "part":
                solid = solids[name] = world_body(d, path)
                self.assertEqual(len(solid.Solids), 1)
                self.assertAlmostEqual(solid.Volume, desc["expected_volume"], delta=1e-5)
        expected = FIXTURE["expected"]
        self.assertEqual(len(solids), expected["leaf_occurrences"])
        self.assertAlmostEqual(
            sum(s.Volume for s in solids.values()), expected["total_volume"], delta=1e-5
        )
        for end, fn in (("Min", min), ("Max", max)):
            point = [fn(getattr(s.BoundBox, key + end) for s in solids.values()) for key in "XYZ"]
            self.assertPoint(point, expected["world_" + end.lower()])
        for a, b in combinations(solids.values(), 2):
            self.assertFalse(a.common(b).Solids)
        self.assertAlmostEqual(solids["Plate-1"].distToShape(solids["Pin-L"])[0], 0)
        d.make_work_part(p["Stops-1"])
        right = p["Right"].split("/")[-1]
        d.commit(actions.fix(d, right, False))
        goal = actions.displacement(d.active.poses[right], (0, 80, 0), (0, 0, 0))
        d.commit(actions.move(d, right, goal))
        overlap = solids["Left"].common(world_body(d, p["Right"]))
        # Both boxes coincide. The two opposite blind holes remove distinct regions.
        self.assertAlmostEqual(overlap.Volume, 3072 - 24 * pi)
        d.undo()
        self.assertPose(d.model.world[p["Right"]], (52, 12, 10), 0)

    def test_t10_regroup_replace_and_excluded_pattern_instance(self):
        d, p = self.fixture(True)
        stops = p["Stops-1"]
        original = d.state()
        nested = d.commit(
            actions.regroup(d, [stops], "Outer", ABS.offset((4, 5, 6), (0, 0, -pi / 2)))
        )
        self.assertPose(d.model.world[nested + "/" + p["Left"]], (-52, 12, 10), 0)
        d.undo()
        self.assertEqual(d.state(), original)
        with self.assertRaisesRegex(ValueError, "constraint"):
            actions.regroup(d, [p["Pin-L"]], "Unmapped")
        d.make_work_part(stops)
        right = p["Right"].split("/")[-1]
        left = p["Left"].split("/")[-1]
        key = d.model.owners[p["Left"]]
        d.commit(actions.replace(d, right, key))
        self.assertEqual(set(d.model.uses(key)), {p["Left"], p["Right"]})
        d.undo()
        d.commit(actions.pattern(d, left, "ABS.Z", 4, 30, exclude=[3]))
        levels = sorted(d.model.world[path].o[2] for path in d.model.uses(key))
        self.assertPoint(levels, (10, 40, 100))
        d.undo()
        self.assertEqual(d.state(), original)

    def test_t11_native_fresh_process_interrupted_save_and_corrupt_metadata(self):
        d, p = self.fixture(True)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "Guide.FCStd")
            d.save(path)
            before = path.read_bytes()
            state = d.state()
            d.parameter("HalfSpacing", "length", 37)
            with patch("core.model.os.replace", side_effect=OSError("Interrupted")):
                with self.assertRaisesRegex(OSError, "Interrupted"):
                    d.save(path)
            self.assertTrue(d.dirty)
            self.assertEqual(path.read_bytes(), before)
            d.close()
            profile = Path(folder, "relocated")
            profile.mkdir()
            moved = profile / path.name
            shutil.copyfile(path, moved)
            report = profile / "report.json"
            cmd = "import sys; sys.path.insert(0, 'src'); from tests.integration.test_guide import inspect_native; import sys; inspect_native(*sys.argv[1:])"
            env = dict(
                os.environ,
                FREECAD_USER_HOME=str(profile),
                APPDATA=str(profile),
                LOCALAPPDATA=str(profile),
            )
            check = subprocess.run(
                [sys.executable, "-EsB", "-c", cmd, str(moved), str(report)],
                env=env,
                cwd=ROOT,
                capture_output=True,
                timeout=60,
            )
            self.assertEqual(check.returncode, 0, (check.stdout, check.stderr))
            values = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(values["state"], state)
            self.assertEqual(set(values["uses"]), {p["Pin-L"], p["Pin-R"]})
            self.assertPoint(values["origin"], (-35, 0, 10))
            self.assertPoint(values["edited"], (-40, 0, 10))
            self.assertEqual(values["restored"], values["origin"])
            self.assertEqual(values["freedom"], 1)
            self.assertEqual(values["depth"], 0)
            self.assertFalse(values["dirty"])
            self.assertAlmostEqual(values["volume"], 506 * pi)
            with ZipFile(path) as archive:
                xml = ElementTree.fromstring(archive.read("Document.xml"))
            field = xml.find(
                "./ObjectData/Object[@name='Project']/Properties/Property[@name='DatumProject']/String"
            )
            good = field.attrib["value"]
            damaged = Path(folder, "invalid.FCStd")
            for case in ("schema", "units", "definition", "truncated"):
                with self.subTest(case=case):
                    data = json.loads(good)
                    if case == "schema":
                        data["schema"] = "unknown"
                    elif case == "units":
                        del data["units"]
                    elif case == "definition":
                        data["design"]["root"]["components"][0]["definition"] = "missing"
                    field.set("value", json.dumps(data))
                    with ZipFile(damaged, "w") as archive:
                        archive.writestr("Document.xml", ElementTree.tostring(xml))
                    if case == "truncated":
                        damaged.write_bytes(before[:30])
                    with self.assertRaisesRegex(ValueError, "Cannot read"):
                        Document.open(damaged)
            self.assertEqual(path.read_bytes(), before)

    def test_t12_t13_product_inputs_scope_visibility_duplicate_names(self):
        d, p = self.fixture()
        left, right = p["Pin-L"], p["Pin-R"]
        d.commit(rename(d, right, "Pin-L"))
        d.commit(modify(d, left, hidden=True))
        d.move_wcs((500, -4, 12), (20, 0, 90))
        products = d.model.products(d.design)
        pin_key = d.model.owners[left]
        self.assertEqual(len(products), 3)
        uses = [c for c in products["root"]["children"] if c["definition"] == pin_key]
        self.assertEqual([c["name"] for c in uses], ["Pin-L", "Pin-L"])
        self.assertEqual(sorted(c["frame"].o[0] for c in uses), [-35, 35])
        self.assertEqual(len(products[d.model.owners[p["Plate-1"]]]["bodies"]), 1)
        visible = d.model.products(d.design, visible_only=True)
        self.assertEqual(len(visible["root"]["children"]), 2)
        d.commit(modify(d, right, suppressed=True))
        self.assertEqual(d.model.uses(pin_key), [left])
        self.assertEqual(len(d.model.products(d.design)["root"]["children"]), 2)
        self.assertNotIn(pin_key, d.model.products(d.design, visible_only=True))
        d.undo()
        self.assertEqual(set(d.model.uses(pin_key)), {left, right})

    def test_w6_native_history_after_imported_body_cut_and_blend(self):
        # The foreign-body adapter starts with exact product geometry, without STEP I/O.
        original, _ = self.fixture()
        products = original.model.products(original.design)
        edited = Document()
        self.addCleanup(edited.close)
        edited.commit(edited.plan_design(from_products("root", products)))
        p = paths(edited)
        self.assertEqual(edited.model.owners[p["Pin-L"]], edited.model.owners[p["Pin-R"]])
        edited.make_work_part(p["Plate-1"])
        (imported,) = edited.design[edited.target]["features"]
        self.assertEqual(imported["op"], "imported")
        base = imported["id"]
        section = edited.create(
            "sketch", "Resize", elements=[dict(type="circle", x=-35, y=0, diameter=12)]
        )
        cut = edited.create(
            "extrude", "Enlarge", section=section, start=-1, end=11, boolean="Subtract", target=base
        )
        self.assertAlmostEqual(edited.active.shapes[cut].Volume, 72000 - 610 * pi)
        blend = edited.create("fillet", "Round", target=cut, edges=[[-60, -30, 5]], radius=1)
        self.assertAlmostEqual(
            edited.active.shapes[blend].Volume, 72000 - 610 * pi - 10 * (1 - pi / 4)
        )
        edited.undo()
        self.assertAlmostEqual(edited.active.shapes[base].Volume, 72000 - 500 * pi)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "Foreign.FCStd")
            edited.save(path)
            fresh = Document.open(path)
            self.addCleanup(fresh.close)
            fresh.make_work_part(p["Plate-1"])
            self.assertAlmostEqual(fresh.active.shapes[cut].Volume, 72000 - 610 * pi)
            self.assertEqual(fresh.design[fresh.target]["features"][0], imported)
