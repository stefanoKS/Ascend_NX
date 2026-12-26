"""Exact primitive sizes, referenced dimensions, interactive placement and Booleans."""

from math import pi
from PySide6.QtWidgets import QApplication
import Part
from core.cad_values import center_of_mass, bounds
from modeling.primitives import BLOCK, CONE, CYLINDER, SPHERE
from ui.window import Window
from verification.actions import match, roundtrip, undo_redo
from .checks import Trial


def size(s):
    b = bounds(s)
    return [b.XLength, b.YLength, b.ZLength]


class Bases(Trial):
    def test_block_methods_in_local_coordinates(self):
        d = self.d
        frame = d.add("csys", "Turned", offset=(4, 6, 8), angles=(0, 0, 90))
        plane = frame + ".XY"
        a = d.create("block", "Corner", plane=plane, x=2, y=4, z=1, length=6, width=8, height=10)
        b = d.create(
            "block",
            "Bottom",
            method=BLOCK[1],
            plane=plane,
            x=8,
            y=12,
            z=11,
            x2=2,
            y2=4,
            height=10,
            reverse=True,
        )
        start = d.add("point", "From", xyz=(-8, 14, 19))
        end = d.add("point", "To", xyz=(0, 8, 9))
        before = d.state()
        c = d.create("block", "Box", method=BLOCK[2], plane=plane, position=start, end_ref=end)
        self.reject(d.edit, end, xyz=(-8, 8, 9))

        def measure(doc):
            u, v, w = [doc.active.shapes[fid] for fid in (a, b, c)]
            return dict(
                volume=w.Volume,
                center=tuple(center_of_mass(w)),
                extents=size(w),
                intersection=[w.common(s).Volume for s in (u, v)],
            )

        self.check(
            "M056",
            "Make the same block by lengths, two points and reversed height, and diagonal point datums in a translated frame turned 90°.",
            before,
            dict(volume=480, center=(-4, 11, 14), extents=[8, 6, 10], intersection=[480, 480]),
            measure,
            "Moving the far datum onto the first X plane was refused. No saved coordinates changed.",
        )

    def test_cylinder_axis_arc_and_snapshot(self):
        d = self.d
        arc = d.create("curve_arc", "Quarter", radius=3, plane="ABS.YZ", x=4, y=5, z=2)
        fixed = d.create(
            "cylinder",
            "Fixed",
            method=CYLINDER[1],
            source=arc,
            height=5,
            reverse=True,
            associative=False,
        )
        live = d.create(
            "cylinder", "Linked", method=CYLINDER[1], source=arc, height=5, reverse=True
        )
        origin = d.add("point", "Station", xyz=(2, 4, 5))
        direct = d.create(
            "cylinder",
            "Axial",
            direction="ABS.X",
            position=origin,
            height=5,
            diameter=8,
            reverse=True,
        )
        before = d.state()
        d.revise(arc, radius=4)
        self.reject(d.revise, live, height=-1)

        def measure(doc):
            model = doc.active
            axis = model.frames[live + ".Axis"]
            shape = model.shapes[live]
            return dict(
                origin=axis.o,
                axis=axis.z,
                volume=shape.Volume,
                shared=shape.common(model.shapes[direct]).Volume,
                fixed=model.shapes[fixed].Volume,
            )

        self.check(
            "M057",
            "Use a reversed X axis and a circular arc. Increase its radius to 4 mm. Compare the linked body with a fully dimensioned cylinder and a frozen copy.",
            before,
            dict(origin=(2, 4, 5), axis=(-1, 0, 0), volume=80 * pi, shared=80 * pi, fixed=45 * pi),
            measure,
            "A negative height failed without modifying the existing bodies.",
        )

    def test_cones_taper_zero_ends_and_two_arcs(self):
        d = self.d
        arc = d.create("curve_circle", "Base", radius=8)
        tip = d.create("curve_arc", "Top", radius=2, z=6)
        common = [
            dict(diameter=16, top_diameter=4, height=6),
            dict(diameter=16, top_diameter=4, half_angle=45),
            dict(diameter=16, height=6, half_angle="45 deg"),
            dict(top_diameter=4, height=6, half_angle=45),
            dict(source=arc, second=tip),
        ]
        ids = [
            d.create("cone", f"C{i}", method=method, **args)
            for i, (method, args) in enumerate(zip(CONE, common))
        ]
        tip_a = d.create("cone", "Point up", diameter=12, top_diameter=0, height=6)
        before = d.state()
        tip_b = d.create("cone", "Point down", method=CONE[2], diameter=0, height=6, half_angle=-45)
        self.reject(d.revise, tip, x=1)
        self.reject(d.revise, ids[1], half_angle=90)
        self.reject(d.revise, ids[0], top_diameter=16)
        self.reject(d.revise, ids[2], half_angle=70)

        def measure(doc):
            shapes = doc.active.shapes
            return dict(
                frustums=[shapes[k].Volume for k in ids],
                extents=[size(shapes[k]) for k in ids],
                point_up=shapes[tip_a].Volume,
                point_down=shapes[tip_b].Volume,
            )

        self.check(
            "M058",
            "Compare five cone definitions at radii 8 and 2 mm over 6 mm. Regenerate apex forms with a zero diameter at either end.",
            before,
            dict(
                frustums=[168 * pi] * 5,
                extents=[[16, 16, 6]] * 5,
                point_up=72 * pi,
                point_down=72 * pi,
            ),
            measure,
            "Rejected displaced arcs, a right angle, equal ends and a negative inferred radius.",
        )

    def test_sphere_from_arc_and_point(self):
        d = self.d
        point = d.add("point", "Center", xyz=(7, -3, 2))
        a = d.create("sphere", "Full", position=point, diameter="1 in")
        circle = d.create("curve_arc", "Equator", radius=12.7, x=7, y=-3, z=2, start=70, end=225)
        before = d.state()
        b = d.create("sphere", "Arc", method=SPHERE[-1], source=circle)
        self.reject(d.revise, a, diameter=0)
        self.reject(d.revise, b, source=a)

        def measure(doc):
            left, right = doc.active.shapes[a], doc.active.shapes[b]
            return dict(
                center=tuple(center_of_mass(right)),
                diameter=size(right)[0],
                area=right.Area,
                volume=right.Volume,
                common=left.common(right).Volume,
            )

        v = 4 * pi * 12.7**3 / 3
        self.check(
            "M059",
            "Compare a one-inch sphere at a datum with a sphere defined by an arc of radius 12.7 mm.",
            before,
            dict(center=(7, -3, 2), diameter=25.4, area=4 * pi * 12.7**2, volume=v, common=v),
            measure,
            "Zero diameter and a body without an explicit edge selection were rejected.",
        )

    def test_primitive_booleans(self):
        d = self.d
        a = d.create("block", "Stock", length=20, width=20, height=10)
        for mode, expected in (
            ("Subtract", 4000 - 40 * pi),
            ("Intersect", 40 * pi),
            ("Unite", 4000 + 40 * pi),
        ):
            with self.subTest(mode=mode):
                before = d.state()
                b = d.create(
                    "cylinder", mode, target=a, x=10, y=10, height=20, diameter=4, boolean=mode
                )
                self.assertNotIn(a, d.active.outputs)
                self.assertAlmostEqual(d.active.shapes[b].Volume, expected)
                self.reject(d.revise, b, x=500)
                undo_redo(d, before)
                roundtrip(d)
                d.undo()


class Panels(Trial):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def window(self):
        w = Window(self.d)
        self.addCleanup(self.finish, w)
        w.show()
        self.app.processEvents()
        return w

    def finish(self, w):
        w.cancel()
        w.doc.saved = w.doc.state()
        w.close()
        w.deleteLater()
        self.app.processEvents()

    def accept(self, p):
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        uid = p.change.uid
        p.ok.click()
        self.app.processEvents()
        return uid

    def test_preview_calls_drag_and_hidden_method_formula(self):
        d = self.d
        w = self.window()
        before = d.state()
        w.command("cone")
        p = w.editor
        p.set_value("top_diameter", "Unused = 7")
        p.set_value("method", CONE[2])
        self.assertTrue(p.fields["top_diameter"].isHidden())
        p.dimensions.boxes["half_angle"][1].setText("ConeAngle = 45 deg")
        p.adjust(8)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertIsNotNone(w.view.handle)
        self.assertNotIn("top_diameter", p.proposed)
        p.set_value("half_angle", 90)
        self.assertFalse(p.ok.isEnabled())
        self.assertEqual(before, d.state())
        p.set_value("half_angle", "ConeAngle = 45 deg")
        fid = self.accept(p)
        self.assertNotIn("Unused", d.meta["parameters"])
        self.assertEqual(d.meta["parameters"]["ConeAngle"][0], "angle")
        self.assertAlmostEqual(d.active.shapes[fid].Volume, 8 * pi * (100 + 20 + 4) / 3)
        undo_redo(d, before)
        roundtrip(d)

    def test_project_corner_in_perspective_and_orthographic(self):
        d = self.d
        w = self.window()
        before = d.state()
        w.command("block")
        p = w.editor
        p.set_value("method", BLOCK[2])
        v = w.view
        for perspective in (False, True):
            v.perspective = perspective
            v.fit()
            p.pick_origin.click()
            self.assertTrue(p.place_from_view(v.project((2, 3, 0))))
            self.assertTrue(p.place_from_view(v.project((18, 10, 10))))
            self.assertTrue(p.ok.isEnabled(), p.feedback.text())
            self.assertAlmostEqual(p.change.model.parts[d.target].shapes[p.change.uid].Volume, 1120)
            self.assertIn("z2", p.dimensions.boxes)
        w.cancel()
        self.assertEqual(before, d.state())

    def test_pick_edge_edit_frozen_and_relink(self):
        d = self.d
        seed = d.create("cylinder", "Seed", height=8, diameter=12)
        shape = d.active.shapes[seed]
        n = next(
            i
            for i, e in enumerate(shape.Edges, 1)
            if isinstance(e.Curve, Part.Circle) and abs(e.valueAt(0).z - 8) < 1e-6
        )
        w = self.window()
        w.select(seed + ":Edge" + str(n))
        w.command("cylinder")
        p = w.editor
        self.assertEqual(p.value("method"), CYLINDER[-1])
        self.assertTrue(p.value("base_arc").startswith(seed + "|"))
        p.set_value("associative", False)
        uid = self.accept(p)
        d.revise(seed, diameter=16)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 360 * pi)
        w.sync()
        w.select(uid)
        w.command("edit")
        p = w.editor
        self.assertFalse(p.value("associative"))
        self.assertTrue(p.fields["base_arc"].isHidden())
        p.set_value("height", 4)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        p.set_value("associative", True)
        self.assertFalse(p.ok.isEnabled())
        p.pick_arc.click()
        p.take(seed + ":Edge" + str(n))
        self.accept(p)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 256 * pi)
        d.revise(seed, diameter=20)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 400 * pi)
        roundtrip(d)

    def test_two_arcs_preselection_and_cancel(self):
        d = self.d
        a = d.create("curve_arc", "First", radius=8)
        b = d.create("curve_circle", "Last", radius=2, z=6)
        w = self.window()
        w.select(a)
        w.command("cone")
        p = w.editor
        self.assertFalse(p.ok.isEnabled())
        p.take(b)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertEqual(p.value("top_arc"), b + "|")
        match(168 * pi, p.change.model.parts[d.target].shapes[p.change.uid].Volume)
        before = d.state()
        w.cancel()
        self.assertEqual(before, d.state())
