import json
from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from assembly import actions
from assembly.components import insert
from assembly import links
from core.design import index
from core.model import Document
from modules import commands as commands, templates
from modules.procedure import rail, RAIL


class ModuleTests(TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def source(self):
        d = self.d
        receiver = d.commit(actions.add_component(d, "Receiver"))
        publisher = d.commit(actions.add_component(d, "Publisher"))
        d.make_work_part(publisher)
        d.parameter("Stock", "length", "14 mm")
        d.parameter("Fit", "length", "3 mm")
        blank = d.create("cylinder", "Blank", plane="ABS.XY", diameter="Stock", height=20)
        hole = d.create(
            "hole", "Bore", target=blank, plane=blank + ".Top", x=0, y=0, diameter=6, through=True
        )
        d.commit(
            commands.publish(
                d,
                "Bushing",
                [blank, hole],
                [(hole, "diameter", "Bore", 1, 8), (blank, "height", "Height", 10, 40)],
                [(hole, "Sleeve")],
            )
        )
        owner = d.target
        d.make_work_part(receiver)
        inst = d.commit(commands.instantiate(d, owner, hole, "Short", ["ABS.XY"], ["Fit", ""]))
        return publisher, receiver, blank, hole, inst

    def test_t010_t013_publisher_and_receiver_regenerate_named_output_and_consumer(self):
        d = self.d
        pub, recv, blank, hole, inst = self.source()
        exposed = d.design[d.target]["interfaces"][0]
        self.assertEqual(exposed["item"], inst)
        self.assertEqual(exposed["name"], "Short · Sleeve")
        cap = d.create("cylinder", "Cap", diameter="Stock", height=3, plane=inst + ".Top")
        body = d.create("boolean", "Capped", target=exposed["item"], tool=cap, boolean="Unite")

        def volume(doc, r, h, bore):
            shape = doc.active.shapes[body]
            self.assertTrue(shape.isValid())
            self.assertAlmostEqual(
                shape.Volume, pi * (r**2 * (h + 3) - (bore / 2) ** 2 * h), delta=1e-5
            )

        volume(d, 7, 20, 3)
        d.make_work_part(pub)
        d.revise(blank, height=25)
        d.parameter("Stock", "length", 16)
        d.make_work_part(recv)
        volume(d, 8, 25, 3)
        d.parameter("Fit", "length", 4)
        volume(d, 8, 25, 4)
        d.commit(commands.bind(d, inst, ["ABS.XY"], ["Fit + 1 mm", 30]))
        volume(d, 8, 30, 5)
        d.commit(commands.rename_output(d, inst, exposed["id"], "Cap seat"))
        self.assertEqual(d.design[d.target]["interfaces"][0]["item"], inst)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "Bush.FCStd"
            d.save(path)
            opened = Document.open(path)
            self.addCleanup(opened.close)
            opened.make_work_part(recv)
            volume(opened, 8, 30, 5)
            opened.commit(commands.update(opened, inst, action="Reset overrides"))
            volume(opened, 8, 25, 6)
            opened.undo()
            volume(opened, 8, 30, 5)
            opened.commit(commands.update(opened, inst, action="Detach"))
            opened.revise(inst, diameter=7)
            volume(opened, 8, 30, 7)
            other = Document()
            self.addCleanup(other.close)
            product = insert.stage(path)
            other.commit(insert.insert(other, product, "Bush product", d.model.world[""]))
            self.assertEqual(len(list(commands.publishers(other))), 1)

    def test_bounds_unit_errors_missing_references_and_guarded_direct_edits(self):
        d = self.d
        pub, recv, blank, hole, inst = self.source()
        prior = d.state(), d.depth
        for refs, values in [
            (["ABS.Z"], ["", 20]),
            (["ABS.XY"], [0, 20]),
            (["ABS.XY"], [3, "20 deg"]),
        ]:
            with self.assertRaises(ValueError):
                commands.bind(d, inst, refs, values)
        with self.assertRaisesRegex(ValueError, "module inputs"):
            d.revise(inst, diameter=5)
        with self.assertRaisesRegex(ValueError, "Bore"):
            d.parameter("Fit", "length", 10)
        graph = d.design
        graph[d.target]["features"].pop()
        with self.assertRaisesRegex(ValueError, "whole module"):
            d.plan_design(graph)
        self.assertEqual((d.state(), d.depth), prior)
        d.make_work_part(pub)
        with self.assertRaisesRegex(ValueError, "Height"):
            d.revise(blank, height=50)
        self.assertEqual(d.state(), prior[0])

    def test_chained_publications_compile_in_dependency_order_and_reject_cycles(self):
        d = self.d
        pub, recv, blank, hole, inst = self.source()
        link = dict(commands.instances(d))[inst]
        members = link["members"]
        d.commit(commands.publish(d, "Second", members, [], [(inst, "Result")]))
        middle = d.target
        d.make_work_part("")
        result = d.commit(commands.instantiate(d, middle, inst, "Third", ["ABS.YZ"]))
        d.make_work_part(pub)
        d.revise(blank, height=28)
        d.make_work_part("")
        self.assertAlmostEqual(d.active.shapes[result].BoundBox.XLength, 28)
        graph = d.design
        tail = graph[middle]["features"][-1]["module_instance"]
        tail["source"] = middle
        tail["publication"] = inst
        with self.assertRaisesRegex(ValueError, "Circular module"):
            d.plan_design(graph)

    def test_oblique_receiver_live_product_interface_and_changed_source_face(self):
        d = self.d
        pub, recv, blank, hole, inst = self.source()
        axis = d.add("csys", "Tilt", offset=(35, 2, 24), angles=(17, 29, 37))
        d.commit(commands.bind(d, inst, [axis + ".XY"], ["Fit", 26]))
        point = d.active.frames[axis].point((0, 0, 13))
        for a, b in zip(d.active.shapes[inst].CenterOfMass, point):
            self.assertAlmostEqual(a, b)
        exposed = d.design[d.target]["interfaces"][0]["id"]
        d.make_work_part("")
        linked = d.commit(links.link(d, "Published sleeve", recv, interface=exposed))
        self.assertAlmostEqual(d.active.shapes[linked].Volume, pi * (7**2 - 1.5**2) * 26)
        d.make_work_part(pub)
        old = d.state()
        with self.assertRaisesRegex(ValueError, "original face"):
            d.revise(hole, plane=blank + ".Bottom")
        self.assertEqual(old, d.state())
        d.parameter("Stock", "length", 18)
        d.make_work_part(recv)
        d.edit(axis, offset=(5, 10, 15), angles=(19, 7, 33))
        point = d.active.frames[axis].point((0, 0, 13))
        d.make_work_part("")
        self.assertAlmostEqual(d.active.shapes[linked].Volume, pi * (9**2 - 1.5**2) * 26)
        for a, b in zip(d.active.shapes[linked].CenterOfMass, point):
            self.assertAlmostEqual(a, b)

    def test_sketch_section_extrusion_and_changed_local_support(self):
        d = self.d
        sketch = d.create(
            "sketch", "Profile", elements=[dict(type="circle", x=0, y=0, diameter=12)]
        )
        pad = d.create("extrude", "Pad", section=sketch, end=5)
        d.commit(
            commands.publish(
                d,
                "Pad",
                [sketch, pad],
                [(sketch, "elements.0.diameter", "Size", 2, 20)],
                [(pad, "Boss")],
            )
        )
        instance = d.commit(commands.instantiate(d, d.target, pad, "Side", ["ABS.YZ"], [18]))
        self.assertAlmostEqual(d.active.shapes[instance].Volume, pi * 9**2 * 5)
        self.assertAlmostEqual(d.active.shapes[instance].BoundBox.XLength, 5)
        d.revise(pad, end=8)
        self.assertAlmostEqual(d.active.shapes[instance].BoundBox.XLength, 8)

    def test_make_unique_rekeys_local_publisher_instance_and_output(self):
        d = self.d
        first = d.commit(actions.add_component(d, "First"))
        second = d.commit(actions.add_component(d, "Second", d.model.owners[first]))
        d.make_work_part(first)
        body = d.create("block", "Base", length=10, width=12, height=4)
        d.commit(commands.publish(d, "Base", [body], [], [(body, "Stock")]))
        placed = d.commit(commands.instantiate(d, d.target, body, "Copy", ["ABS.ZX"]))
        d.make_work_part("")
        d.commit(actions.make_unique(d, second, "Independent"))
        d.make_work_part(second)
        ((clone, link),) = commands.instances(d)
        self.assertEqual(d.target, link["source"])
        self.assertNotEqual(clone, placed)
        self.assertEqual(d.design[d.target]["interfaces"][0]["item"], clone)
        d.revise(link["publication"], height=9)
        self.assertAlmostEqual(d.active.shapes[clone].Volume, 10 * 12 * 9)
        d.make_work_part(first)
        self.assertAlmostEqual(d.active.shapes[placed].Volume, 10 * 12 * 4)

    def test_t009_template_files_are_unitsafe_portable_data_only(self):
        d = self.d
        source = d.create("block", "Plate", length=75, width=20, height=5)
        data = templates.capture(d, source, "Plate", [("length", "Length", 50, 100)])
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "plate.json"
            templates.save(data, path)
            current = templates.load(path)
            self.assertEqual(current, data)
            receiver = Document("in")
            self.addCleanup(receiver.close)
            receiver.parameter("Span", "length", "3 in")
            placed = receiver.commit(
                templates.place(receiver, current, "Test", ["ABS.YZ"], ["Span"])
            )
            bounds = receiver.active.shapes[placed].BoundBox
            self.assertAlmostEqual(bounds.XLength, 5)
            self.assertAlmostEqual(bounds.YLength, 76.2)
            old = receiver.state()
            with self.assertRaises(ValueError):
                receiver.parameter("Span", "length", 5)
            self.assertEqual(receiver.state(), old)
            bad = dict(data, dimensions={**data["dimensions"], "length": "run()"})
            for payload in [
                dict(data, op="run"),
                bad,
                dict(data, program="x"),
                dict(data, inputs=[None]),
            ]:
                path.write_text(json.dumps(payload), encoding="utf-8")
                with self.assertRaises(ValueError):
                    templates.load(path)
            path.write_bytes(b"x" * 65537)
            with self.assertRaisesRegex(ValueError, "Oversized"):
                templates.load(path)

    def test_t014_named_algorithmic_rail_parameters_drive_all_holes(self):
        d = self.d
        last = d.commit(rail(d, "Plate", "ABS.YZ", 4, RAIL))
        self.assertAlmostEqual(d.active.shapes[last].Volume, (120 * 32 - 4 * pi * 16) * 8)
        d.parameter("Plate_length", "length", 180)
        d.parameter("Plate_diameter", "length", 10)
        self.assertAlmostEqual(d.active.shapes[last].Volume, (180 * 32 - 4 * pi * 25) * 8)
        x = index(d.design[d.target]["features"])[last]["args"]["x"]
        self.assertAlmostEqual(d.result.quantities.read(x, "length"), 78)
        old = d.state()
        with self.assertRaises(ValueError):
            d.parameter("Plate_inset", "length", 2)
        self.assertEqual(old, d.state())
