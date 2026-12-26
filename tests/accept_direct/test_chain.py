"""M028 complete blend chains in the shared editor, with independent cross-sections."""

from math import pi

import Part
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.design import packed_shape
from direct.seeds import face_options
from tests.accept_modeling.checks import Trial
from ui.window import Window


def blank(curved):
    s = Part.makeBox(40, 25, 10)
    if curved:
        s = s.makeFillet(5, [e for e in s.Edges if abs(e.CenterOfMass.z - 5) < 1e-6])
    return s.makeFillet(2, [e for e in s.Edges if abs(e.CenterOfMass.z - 10) < 1e-6])


def expected_volume(radius, curved):
    # Integrate A(u) = A(0) - perimeter*u + c*u² over the quarter-round
    # where the setback u = r - sqrt(r²-z²). The corner term is 4 or pi.
    area, perimeter, c = (1000 - 25 * (4 - pi), 90 + 10 * pi, pi) if curved else (1000, 130, 4)
    return 10 * area - perimeter * radius**2 * (1 - pi / 4) + c * radius**3 * (5 / 3 - pi / 2)


def seed(s):
    return next(key for key, _ in face_options(s, "resize_blend") if key.startswith("Round 2 "))


def residuals(s):
    dots = []
    for e in s.Edges:
        if abs(e.CenterOfMass.z) < 1e-6:
            continue  # The bottom perimeter is intentionally sharp.
        a, b = s.ancestorsOfType(e, Part.Face)
        if isinstance(a.Surface, Part.Plane) and isinstance(b.Surface, Part.Plane):
            continue
        p = e.valueAt(sum(e.ParameterRange) / 2)

        def normal(f):
            return f.normalAt(*f.Surface.parameter(p))

        dots.append(normal(a).dot(normal(b)))
    return dots


class Chain(Trial):
    def test_connected_miters_and_stale_membership(self):
        d = self.d
        stock = blank(False)
        base = d.create("imported", "Mitered", brep=packed_shape(stock))
        args = dict(target=base, face=seed(stock), face_rule="Connected", radius=3)
        result = d.create("resize_blend", "Perimeter", **args)
        self.assertAlmostEqual(
            d.active.shapes[result].Volume, expected_volume(3, False), delta=1e-5
        )
        self.reject(d.revise, result, radius=0)
        self.reject(d.revise, result, radius=15)
        # The left-hand seed still resolves if only two of the four rounds survive.
        s = Part.makeBox(40, 25, 10)
        partial = s.makeFillet(
            2,
            [
                e
                for e in s.Edges
                if abs(e.CenterOfMass.z - 10) < 1e-6
                and min(abs(e.CenterOfMass.x), abs(e.CenterOfMass.y)) < 1e-6
            ],
        )
        self.assertIn(seed(stock), dict(face_options(partial, "resize_blend")))
        self.assertIn("group changed", self.reject(d.revise, base, brep=packed_shape(partial)))
        d.revise(result, radius=1)
        self.assertAlmostEqual(
            d.active.shapes[result].Volume, expected_volume(1, False), delta=1e-5
        )

    def test_ui_review_regenerate_rounds_and_tori(self):
        app = QApplication.instance() or QApplication([])
        d = self.d
        stock = blank(True)
        target = d.create("imported", "Round plate", brep=packed_shape(stock))
        w = Window(d)
        w.resize(1440, 870)
        w.show()

        def finish():
            w.cancel()
            d.saved = d.state()
            w.close()
            w.deleteLater()
            app.processEvents()

        self.addCleanup(finish)
        app.processEvents()
        before = d.state()
        w.select(target)
        w.command("resize_blend")
        p = w.editor
        p.set_value("face", seed(stock))
        p.set_value("face_rule", "Connected")
        self.assertFalse(p.ok.isEnabled())
        p.set_value("radius", 2.5)
        app.processEvents()
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertIn("7 related", p.feedback.text())
        QTest.mousePress(p.review_button, Qt.LeftButton)
        app.processEvents()
        self.assertTrue(any(i.uid.endswith(":related") for i in w.view.scene.items))
        QTest.mouseRelease(p.review_button, Qt.LeftButton)
        app.processEvents()
        self.assertFalse(any(i.uid.endswith(":related") for i in w.view.scene.items))
        w.view.dimensions.boxes["radius"][1].setText("Lip = 3 mm")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        uid = p.change.uid
        self.assertEqual(d.state(), before)
        QTest.mouseClick(p.ok, Qt.LeftButton)
        app.processEvents()
        self.assertIsNone(w.editor)
        w.select(uid)
        w.command("edit")
        self.assertEqual(w.editor.value("face_rule"), "Connected")
        self.assertEqual(w.editor.value("radius"), "Lip")
        w.editor.set_value("radius", 0)
        self.assertFalse(w.editor.ok.isEnabled())
        QTest.mouseClick(w.editor.cancel, Qt.LeftButton)
        app.processEvents()

        def result(doc):
            s = doc.active.shapes[uid]
            dots = residuals(s)
            return [
                s.isValid(),
                s.Volume,
                sorted(f.Surface.Radius for f in s.Faces if isinstance(f.Surface, Part.Cylinder)),
                sorted(
                    f.Surface.MinorRadius for f in s.Faces if isinstance(f.Surface, Part.Toroid)
                ),
                len(dots),
                min(dots),
            ]

        self.check(
            "M028",
            "Review connected blends on a rounded plate and enter Lip = 3 mm. Inspect volume, radii, seam count and minimum normal dot product.",
            before,
            [True, expected_volume(3, True), [3] * 4 + [5] * 4, [3] * 4, 32, 1],
            result,
            "Changed a no-op radius, then canceled a zero radius on re-edit.",
            limits="Equal exterior quarter-rounds between planar walls, joined by miters or toroidal corners. No variable-radius chains.",
            atol=1e-5,
        )
