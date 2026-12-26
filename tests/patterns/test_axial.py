"""Conical rings, classic and current face patterns in one modeling workspace."""

from math import hypot, pi, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtWidgets import QApplication
from core.cad_values import center_of_mass
from core.design import index
from core.renew import renew, available
from ui.window import Window
from FreeCAD import Vector
import Part
from core.design import packed_shape

from core.model import Document


def plate(d):
    blank = Part.makeBox(100, 100, 10, Vector(-50, -50, 0))
    tool = Part.makeCylinder(2, 10, Vector(-20, -20, 0))
    s = blank.cut(tool)
    uid = d.create("imported", "Plate", brep=packed_shape(s))
    i = next(
        i
        for i, f in enumerate(d.active.shapes[uid].Faces, 1)
        if isinstance(f.Surface, Part.Cylinder)
    )
    return uid, "Face" + str(i)


class AxialAndClassic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.d = self.w.doc
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def task(self, uid, command, **fields):
        self.w.sync()
        self.w.select(uid)
        self.w.command(command)
        p = self.w.editor
        self.assertIsNotNone(p, self.w.prompt.text())
        for k, value in fields.items():
            self.assertTrue(p.set_value(k, value), k)
        return p

    def accept(self, p):
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        uid = p.change.uid
        p.ok.click()
        self.assertIsNone(self.w.editor, self.w.prompt.text())
        return uid

    def seed(self):
        return self.d.create("block", "Tooth", x=8, y=-1, z=-1, length=4, width=2, height=2)

    def test_conical_ring_step_pitch_stagger_symmetric_and_errors(self):
        d = self.d
        b = self.seed()
        args = dict(
            target=b,
            layout="Axial",
            axis="ABS.Z",
            count=4,
            spacing="Fill",
            pitch2=5,
            count2=3,
            symmetric2=True,
            taper="45 deg",
            stagger=True,
        )
        p = d.create("body_pattern", "Rings", **args)
        centers = [tuple(center_of_mass(s)) for s in d.active.shapes[p].Solids]
        self.assertEqual(len(centers), 12)
        for i, (x, y, z) in enumerate(centers):
            self.assertAlmostEqual(hypot(x, y), 10 + z)
            self.assertAlmostEqual(z, (0, 5, -5)[i // 4])
            if i >= 4:
                self.assertAlmostEqual(abs(x), abs(y))
        self.assertAlmostEqual(centers[4][0], 15 / sqrt(2))
        self.assertAlmostEqual(centers[4][1], 15 / sqrt(2))
        before = d.state(), d.depth
        for update in (
            dict(count2=2),
            dict(pitch2=0),
            dict(taper="90 deg"),
            dict(taper=70),
            dict(taper="2 mm"),
        ):
            with self.subTest(update=update):
                with self.assertRaises(ValueError):
                    d.revise(p, **update)
                self.assertEqual(before, (d.state(), d.depth))

    def test_axial_values_in_view_skip_restore_undo(self):
        d = self.d
        b = self.seed()
        p = self.task(
            b,
            "body_pattern",
            axis="ABS.Z",
            layout="Axial",
            count=4,
            count2=2,
            spacing="Fill",
            pitch2="Gap=0.5 in",
            taper="Conicity=5 deg",
        )
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        for k in ("pitch2", "taper"):
            self.assertIn(k, self.w.view.dimensions.segments)
        p.station_number.setValue(6)
        p.toggle_station.click()
        uid = self.accept(p)
        self.assertEqual(len(d.active.shapes[uid].Solids), 7)
        args = index(d.design[d.target]["features"])[uid]["args"]
        self.assertEqual(args["taper"], "Conicity")
        self.assertEqual(args["pitch2"], "Gap")
        self.assertAlmostEqual(max(center_of_mass(b).z for b in d.active.shapes[uid].Solids), 12.7)
        p = self.task(uid, "edit")
        self.assertEqual(p.value("layout"), "Axial")
        p.restore_all.click()
        self.accept(p)
        self.assertEqual(len(d.active.shapes[uid].Solids), 8)
        d.undo()
        self.assertEqual(len(d.active.shapes[uid].Solids), 7)

    def test_classic_rectangular_circular_mirror_and_renewal(self):
        d = self.d
        b, face = plate(d)
        for layout, settings, holes in [
            ("Linear", dict(count=3, pitch=12, count2=2, pitch2=15, skip="2"), 5),
            ("Circular", dict(axis="ABS.Z", angle=90, count=4), 4),
            ("Mirror", dict(plane="ABS.YZ"), 2),
        ]:
            with self.subTest(layout=layout):
                before = d.state()
                p = self.task(b + ":" + face, "classic_pattern_face", layout=layout, **settings)
                self.assertTrue(p.classic)
                self.assertFalse(p.form.isRowVisible(p.fields["spacing"]))
                pid = self.accept(p)
                self.assertAlmostEqual(d.active.shapes[pid].Volume, 100000 - holes * 40 * pi, 5)
                p = self.task(pid, "edit")
                self.assertTrue(p.classic)
                self.assertEqual(p.value("layout"), layout)
                self.w.cancel()
                p = self.task(pid, "renew_feature")
                self.assertEqual(p.selected(), pid)
                self.accept(p)
                self.assertAlmostEqual(d.active.shapes[pid].Volume, 100000 - holes * 40 * pi, 5)
                p = self.task(pid, "edit")
                self.assertFalse(p.classic)
                self.assertGreaterEqual(p.fields["layout"].findData("Axial"), 0)
                self.assertEqual(p.value("layout"), layout)
                self.w.cancel()
                self.w.command("undo")
                self.assertEqual([r["id"] for r in available(d)], [pid])
                self.w.command("undo")
                self.assertEqual(d.state(), before)

    def test_single_wall_and_classic_mirror_roundtrip(self):
        d = self.d
        b, face = plate(d)
        from direct.seeds import face_options

        face = face_options(d.active.shapes[b], "mirror_face")[0][0]
        for k, settings in [
            ("mirror_face", dict(plane="ABS.YZ")),
            ("pattern_face", dict(layout="Mirror", plane="ABS.ZX", classic=True)),
        ]:
            pid = d.create(k, k, target=b, face=face, **settings)
            d.commit(renew(d, pid)[0])
        with TemporaryDirectory() as td:
            fn = Path(td) / "Reflected.FCStd"
            d.save(fn)
            model = Document.open(fn)
            try:
                self.assertFalse(available(model))
                for rec in model.design[model.target]["features"][1:]:
                    self.assertEqual(rec["args"]["face"], [face])
                    self.assertAlmostEqual(
                        model.active.shapes[rec["id"]].Volume, 100000 - 80 * pi, 5
                    )
            finally:
                model.close()
