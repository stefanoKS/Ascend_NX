"""History and dependency actions on real native records and a live navigator."""

from math import pi
from PySide6.QtWidgets import QApplication
from core import history_edits as h, organize as o, library, suppression
from core.cad_values import bounds
from core.design import index
from core.inspect_design import metrics
from core.library_graph import DependencyGraph
from ui.window import Window
from verification.actions import match, reopened, roundtrip, undo_redo
from .checks import Trial


def project(doc):
    return doc.design[doc.target]


def output_names(doc):
    return [f["name"] for f in doc.active.outputs.values()]


def names(doc):
    return [r["name"] for r in project(doc)["features"]]


class Operations(Trial):
    def stock(self, name="Base", height=10):
        return self.d.create("block", name, length=30, width=20, height=height)

    def drill(self, base, name="Pilot", **updates):
        return self.d.create("hole", name, **(dict(target=base, x=8, y=10, diameter=4) | updates))

    def sketch(self, plane="ABS.XY", width=5):
        return self.d.create(
            "sketch",
            "Key outline",
            plane=plane,
            elements=[dict(type="rectangle", x=1, y=1, width=width, height=3)],
        )

    def test_delete(self):
        d = self.d
        base = self.stock()
        child = self.drill(base)
        self.stock("Spare")
        before = d.state()
        marker = d.commit(h.delete_body(d, child))
        self.reject(h.delete_body, d, base)

        def inspect(doc):
            return dict(
                outputs=output_names(doc),
                linked=doc.active.parents[marker] == [child],
                stock=doc.active.shapes[base].Volume,
            )

        self.check(
            "M083",
            "Delete the drilled result and trace the deletion marker to its input while keeping another body.",
            before,
            dict(outputs=["Spare"], linked=True, stock=6000),
            inspect,
            "Rejected deleting the already consumed stock. Its downstream bore stayed in history.",
        )

    def test_organize(self):
        d = self.d
        b = self.stock()
        self.stock("Spare")
        p = self.drill(b)
        before = d.state()
        g = d.commit(o.group(d, "Machined", [b, p]))
        self.reject(o.group, d, "Duplicate", [b])

        def inspect(doc):
            part = project(doc)
            rec = index(part["groups"])[g]
            by_id = index(part["features"])
            return dict(timeline=names(doc), members=[by_id[k]["name"] for k in rec["members"]])

        self.check(
            "M029",
            "Create a floating group from two features separated by another body.",
            before,
            dict(timeline=["Base", "Spare", "Pilot"], members=["Base", "Pilot"]),
            inspect,
            "A second group claiming the same member failed without reordering the timeline.",
        )

    def test_replacement(self):
        d = self.d
        parent = self.stock()
        prof = self.sketch(parent + ".Top")
        boss = d.create("extrude", "Pad", section=prof, end=7)
        alternate = self.stock("Taller", 16)
        bad = d.create("sphere", "Round", diameter=5)
        self.reject(h.replace_feature, d, parent, bad)
        before = d.state()
        d.commit(h.replace_feature(d, parent, alternate))

        def inspect(doc):
            s = doc.active.shapes[boss]
            return dict(
                swapped=doc.active.parents[prof] == [alternate],
                volume=s.Volume,
                z_max=bounds(s).ZMax,
            )

        self.check(
            "M031",
            "Replace a 10 mm plate with a 16 mm one under a top-face sketch. Recheck the dependent extrusion.",
            before,
            dict(swapped=True, volume=105, z_max=23),
            inspect,
            "A sphere lacks the required top plane. The attempted replacement left the initial support intact.",
        )

    def test_expression_rule(self):
        d = self.d
        d.parameter("Depth", "length", "5 mm")
        a = self.stock()
        p = self.drill(a)
        d.commit(h.feature_rule(d, p, "Depth < 1 cm"))
        self.assertEqual(output_names(d), ["Base"])
        before = d.state()
        d.parameter("Depth", "length", "16 mm")
        self.reject(o.modify, d, p, suppressed=True)
        self.reject(h.feature_rule, d, p, "Missing < 6 mm")
        self.check(
            "M035",
            "Suppress the pilot below 1 cm and raise Depth from 5 to 16 mm. Confirm the drilled stock returns.",
            before,
            dict(outputs=["Pilot"], volume=6000 - 40 * pi),
            lambda doc: dict(outputs=output_names(doc), volume=doc.active.shapes[p].Volume),
            "The expression remained authoritative after an invalid rule and a refused manual override.",
        )

    def test_density(self):
        d = self.d
        base = self.stock()
        d.commit(library.material(d, "Test alloy", 2700, "kg/m³"))
        d.commit(library.assign_material(d, base, "Test alloy"))

        def measure(doc):
            density = doc.active.outputs[base]["density"]
            return dict(
                density_g_cm3=density, mass_g=metrics(doc.active.shapes[base], density)["mass"]
            )

        match(dict(density_g_cm3=2.7, mass_g=16.2), measure(d))
        before = d.state()
        d.commit(library.material(d, "Test alloy", 5.4))
        self.reject(library.material, d, "Test alloy", 0)
        self.check(
            "M036",
            "Assign a 2700 kg/m³ material to a 6000 mm³ block. Change its density from 2.7 to 5.4 g/cm³.",
            before,
            dict(density_g_cm3=5.4, mass_g=32.4),
            measure,
            "A material update to zero density was rejected. Its assigned value stayed at 5.4.",
        )

    def test_independent_sketch(self):
        d = self.d
        d.parameter("BaseWidth", "length", 4)
        d.parameter("Span", "length", "2 * BaseWidth")
        prof = self.sketch(width="Span")
        first = d.create("extrude", "Short", section=prof, end=3)
        second = d.create("extrude", "Tall", section=prof, end=5)
        self.reject(h.independent_sketch, d, prof, "Wrong", [prof])
        copy = d.commit(h.independent_sketch(d, prof, "Independent", [first]))
        before = d.state()
        d.parameter("BaseWidth", "length", 8)
        self.check(
            "M038",
            "Detach one of two extrusions from a shared rectangle and double the original driving width.",
            before,
            dict(volumes=[72, 240], separate=True),
            lambda doc: dict(
                volumes=[doc.active.shapes[k].Volume for k in [first, second]],
                separate=doc.active.parents[first] == [copy]
                and doc.active.parents[second] == [prof],
            ),
            "A sketch cannot consume itself. That failed selection left both original links intact.",
        )

    def test_repair(self):
        d = self.d
        a = self.stock()
        b = self.stock("Alternate", 15)
        profile = self.sketch(a + ".Top")
        d.commit(o.modify(d, profile, suppressed=True))
        d.commit(o.remove(d, a))
        self.reject(h.repair_references, d, profile, "plane", "ABS.Z", resume=True)
        before = d.state()
        d.commit(h.repair_references(d, profile, "plane", b + ".Top", resume=True))

        def measure(doc):
            s = doc.active.shapes[profile]
            return [s.Length, bounds(s).XLength, bounds(s).YLength, bounds(s).ZMin]

        self.check(
            "M039",
            "Reseat a suspended sketch whose supporting feature was deleted. Measure perimeter, width, height and elevation on the new top face.",
            before,
            [16, 5, 3, 15],
            measure,
            "A Z axis was refused as a plane. The alternate planar face restored regeneration.",
        )

    def test_history_steps(self):
        d = self.d
        b = self.stock()
        self.drill(b)
        self.stock("Spare")
        for code, action, expected in [
            ("M040", "first_feature", ["Base"]),
            ("M044", "next_feature", ["Pilot"]),
            ("M041", "previous_feature", ["Base"]),
            ("M043", "last_feature", ["Pilot", "Spare"]),
        ]:
            before = d.state()
            d.commit(h.timeline(d, action))
            if action == "last_feature":
                self.reject(h.timeline, d, "next_boolean")
                recovery = "No later Boolean existed. Seeking one preserved the last valid state."
            else:
                self.reject(o.reorder, d, b, 1)
                recovery = (
                    "A reorder while rolled back was refused without altering the history cursor."
                )
            self.check(
                code,
                "Move the cursor with "
                + action.replace("_", " ")
                + " in a base, through bore and independent block sequence.",
                before,
                expected,
                output_names,
                recovery,
            )

    def test_appearance(self):
        d = self.d
        b = self.stock()
        color = [0.2, 0.45, 0.74]
        d.commit(o.modify(d, b, color=color))
        before = d.state()
        d.revise(b, height=14)
        self.reject(o.modify, d, b, color=[1, 3, 0])
        self.check(
            "M092",
            "Assign an RGB color to the stock and increase its height to 14.",
            before,
            dict(rgb=color, volume=8400),
            lambda doc: dict(
                rgb=doc.active.outputs[b]["color"], volume=doc.active.shapes[b].Volume
            ),
            "Out-of-range green was rejected and the saved color retained.",
        )

    def test_edge_and_body_groups(self):
        d = self.d
        a = self.stock()
        p = self.drill(a)
        d.commit(h.edge_group(d, "Rims", p, "Circular"))
        self.assertEqual(len(h.edges_for(d.active, p, "Circular")), 2)
        before = d.state()
        d.revise(p, style="Counterbore", head_diameter=8, head_depth=3)
        self.reject(h.edge_group, d, "Invalid", a, "Circular")

        def measure(doc):
            g = project(doc)["edge_groups"][0]
            return sorted(e.Curve.Radius for e in h.edges_for(doc.active, g["target"], g["rule"]))

        self.check(
            "M094",
            "Use a circular edge rule and convert a straight bore to a counterbore. Resolve the new set of rim radii.",
            before,
            [2, 2, 4, 4],
            measure,
            "A circular rule with no matching edges on a plain box did not create a group.",
        )
        group = d.commit(h.body_group(d, "Manufactured", [p]))
        before = d.state()
        d.commit(o.rename(d, p, "Finished plate"))
        self.reject(h.body_group, d, "Missing", ["missing"])

        def members(doc):
            g = index(project(doc)["groups"])[group]
            return [g["name"], [doc.active.outputs[uid]["name"] for uid in g["members"]]]

        self.check(
            "M095",
            "Rename a grouped body while preserving its membership by persistent ID.",
            before,
            ["Manufactured", ["Finished plate"]],
            members,
            "An absent body could not be added to a new collection.",
        )

    def test_reorder(self):
        d = self.d
        a = self.stock()
        p = self.drill(a)
        spare = self.stock("Spare")
        before = d.state()
        d.commit(o.reorder(d, spare, -1))
        self.reject(o.reorder, d, p, -2)
        self.check(
            "M154",
            "Move a spare body between stock and bore without breaking the target reference.",
            before,
            ["Base", "Spare", "Pilot"],
            names,
            "Moving the hole ahead of its target failed and retained the valid order.",
        )

    def test_dependency_graph(self):
        d = self.d
        d.parameter("CutSize", "length", 4)
        plate = self.stock()
        datum = d.create("geometry_plane", "Deck", source=plate, method="Planar face", face="Top")
        s = d.create(
            "sketch", "Locations", plane=datum, elements=[dict(type="sketch_point", x=0, y=0)]
        )
        before = d.state()
        hole = d.create("hole", "Pilot", target=plate, source=s, diameter="CutSize")
        self.reject(DependencyGraph(d).trace, "missing", "Upstream")

        def follow(doc):
            graph = DependencyGraph(doc)
            rows = {r["id"]: r["depth"] for r in graph.trace(hole, "Upstream")}
            return dict(
                expression=rows["=CutSize"],
                sketch=rows[s],
                plane=rows[datum],
                bore_in_children=hole in {row["id"] for row in graph.trace(datum, "Downstream")},
            )

        self.check(
            "M156",
            "Trace a linked hole upstream through a points sketch to its plane and driving expression. Follow the reverse graph to the bore.",
            before,
            dict(expression=1, sketch=1, plane=2, bore_in_children=True),
            follow,
            "Looking up a missing object failed without changing any links.",
        )


class Panels(Trial):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def show(self):
        w = self.w = Window(self.d)
        self.addCleanup(self.finish)
        w.show()
        self.app.processEvents()

    def finish(self):
        w = self.w
        w.cancel()
        self.d.saved = self.d.state()
        w.close()
        w.deleteLater()
        self.app.processEvents()

    def panel(self, uid, op):
        w = self.w
        w.sync()
        w.select(uid)
        w.command(op)
        self.app.processEvents()
        self.assertIsNotNone(w.editor, w.prompt.text())
        return w.editor

    def test_direct_label_and_parameter_removal(self):
        d = self.d
        b = d.create("block", "Stock", length=30, width=20, height=10)
        hole = d.create("hole", "Pilot", target=b, x=10, y=8, diameter=4)
        self.show()
        before = d.state()
        p = self.panel(b, "dimension")
        height = p.dimensions.boxes["height"][1]
        height.setText("-2")
        self.assertFalse(p.ok.isEnabled())
        self.assertEqual(d.state(), before)
        height.setText("Rise = 14 mm")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        p.ok.click()
        self.check(
            "M030",
            "Edit the block height in its viewport label. Introduce Rise = 14 mm and measure the dependent through-hole.",
            before,
            dict(height=14, volume=(600 - 4 * pi) * 14),
            lambda doc: dict(
                height=doc.result.quantities.read("Rise", "length"),
                volume=doc.active.shapes[hole].Volume,
            ),
            "Negative height turned off OK and left the document unchanged until corrected.",
        )
        before = d.state()
        task = self.panel(hole, "remove_parameters")
        self.assertIn("Stock", task.note.text())
        self.assertEqual(d.state(), before)
        task.cancel.click()
        self.assertEqual(d.state(), before)
        task = self.panel(hole, "remove_parameters")
        self.assertTrue(task.ok.isEnabled(), task.feedback.text())
        task.ok.click()
        self.check(
            "M037",
            "Preview Stock among the inputs to detach. Freeze the hole as exact BRep and confirm its axis and volume remain.",
            before,
            dict(parents=0, diameter_axis=(10, 8, 14), volume=(600 - 4 * pi) * 14),
            lambda doc: dict(
                parents=len(doc.active.parents[hole]),
                diameter_axis=doc.ref(hole + ".Axis").o,
                volume=doc.active.shapes[hole].Volume,
            ),
            "Cancel on the first preview retained the editable pilot and the original stock parent.",
        )

    def test_suppress_preview_named_children_resume_previous(self):
        d = self.d
        a = d.create("block", "Plate", length=50, width=25, height=10)
        b = d.create("hole", "Pilot", target=a, x=10, y=10, diameter=4)
        c = d.create("hole", "Optional", target=b, x=25, y=10, diameter=4)
        d.commit(o.modify(d, c, suppressed=True))
        self.show()
        before = d.state()
        task = self.panel(a, "suppress")
        self.assertEqual(task.list_view.count(), 2)
        self.assertIn("Pilot", task.list_view.item(0).text())
        self.assertIn("Stays off", task.list_view.item(1).text())
        task.set_value("include", False)
        self.assertFalse(task.ok.isEnabled())
        task.cancel.click()
        self.assertEqual(before, d.state())
        task = self.panel(a, "suppress")
        self.assertTrue(task.ok.isEnabled(), task.feedback.text())
        task.ok.click()
        self.assertEqual(output_names(d), [])
        undo_redo(d, before)
        with reopened(d) as copy:
            copy.commit(suppression.plan(copy, a, False))
            self.assertEqual(output_names(copy), ["Pilot"])
        before = d.state()
        task = self.panel(a, "suppress")
        self.assertIn("Will resume", task.list_view.item(0).text())
        task.ok.click()
        self.check(
            "M155",
            "Preview the named children, suppress the plate and resume after a native round trip. The optional hole was already off.",
            before,
            dict(outputs=["Pilot"], optional=False),
            lambda doc: dict(outputs=output_names(doc), optional=c in doc.active.shapes),
            "Declining to include required children blocked OK. Cancel retained the original history.",
        )

    def test_nested_masks_expression_group_and_rollback(self):
        d = self.d
        d.parameter("Choice", "scalar", 2)
        a = d.create("block", "Plate", length=50, width=25, height=10)
        b = d.create("hole", "Pilot", target=a, x=10, y=10, diameter=4)
        c = d.create("hole", "Optional", target=b, x=25, y=10, diameter=4)
        g = d.commit(o.group(d, "Blank", [a]))
        tail = d.commit(o.group(d, "Cuts", [b, c]))
        d.commit(h.feature_rule(d, c, "Choice < 2"))
        d.commit(suppression.plan(d, g, True))
        self.reject(o.modify, d, c, suppressed=False)
        d.commit(o.modify(d, tail, suppressed=True))
        d.commit(h.timeline(d, "first_feature"))
        d.parameter("Choice", "scalar", 1)
        d.commit(suppression.plan(d, g, False))
        d.commit(h.timeline(d, "last_feature"))
        d.commit(o.modify(d, tail, suppressed=False))
        self.assertEqual(output_names(d), ["Pilot"])
        d.parameter("Choice", "scalar", 2)
        self.assertEqual(output_names(d), ["Optional"])
        roundtrip(d)
