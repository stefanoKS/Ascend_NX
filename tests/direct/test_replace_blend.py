"""Replace Blend keeps a rolling radius and still replays old two-setback files."""
from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import Part
from FreeCAD import Vector
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.design import packed_shape
from core.frames import Frame
from core.model import Document
from direct.seeds import face_options, resolve
from ui.window import Window
from .test_advanced import block, corner_edge, notch


def rounded(radius=2, second=None):
    body = block()
    body = body.makeFillet(radius, [corner_edge(body)])
    if second:
        edge = next(e for e in body.Edges if abs(e.CenterOfMass.x-30)+abs(e.CenterOfMass.y)<1e-7)
        body = body.makeFillet(second, [edge])
    return body


def rounds(body):
    return sorted((key for key, _ in face_options(body, "replace_blend")),
                  key=lambda key: resolve(body, key).CenterOfMass.x)


def hit(d, uid, seed):
    body = d.active.shapes[uid]
    face = resolve(body, seed)
    i = next(i for i, f in enumerate(body.Faces, 1) if f.isSame(face))
    return f"{uid}:Face{i}"


def record(d, uid):
    return next(r for r in d.design[d.target]["features"] if r["id"] == uid)


class ReplaceBlend(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/"Round.FCStd"
        self.d = Document()
        self.w = None
        self.addCleanup(self.close)

    def close(self):
        if self.w is not None:
            if self.w.editor:
                self.w.cancel()
            self.d.saved = self.d.state()
            self.w.close()
            self.w.deleteLater()
            self.app.processEvents()
            self.w = None
        else:
            self.d.close()

    def save_reopen(self):
        self.d.save(self.path)
        self.close()
        self.d = Document.open(self.path)

    def open_task(self, source=None, seed=None):
        if not self.w:
            self.w = Window(self.d)
            self.w.resize(1410, 880)
            self.w.show()
        if not source:
            self.w.command("replace_blend")
        elif seed:
            self.w.select(hit(self.d, source, seed))
            self.w.command("replace_blend")
        else:
            self.w.activation(source)
        self.app.processEvents()
        self.assertIsNotNone(self.w.editor, self.w.prompt.text())
        self.assertEqual(self.w.editor.kind, "replace_blend")
        return self.w.editor

    def source(self, shape):
        uid = self.d.create("imported", "Stock", brep=packed_shape(shape))
        return uid, rounds(self.d.active.shapes[uid])

    def click(self, button):
        self.assertTrue(button.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(button, Qt.LeftButton)
        self.app.processEvents()

    def pick_in_view(self, source, seed):
        v = self.w.view
        wall = resolve(self.d.active.shapes[source], seed)
        a,b,c,d = wall.ParameterRange
        pos = v.project(tuple(wall.valueAt((a+b)/2, (c+d)/2))).toPoint()
        QTest.mouseClick(v, Qt.LeftButton, pos=pos)
        self.app.processEvents()
        menu = QApplication.activePopupWidget()
        if menu:  # A projected back face can also be under the pointer.
            self.assertEqual(menu.objectName(), "quickPick")
            uid = hit(self.d, source, seed)
            action = next(a for a in menu.actions() if a.data()==uid)
            QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(action).center())
            self.app.processEvents()

    def check_round(self, body, radius, *, index=0):
        self.assertTrue(body.isValid())
        self.assertTrue(body.Solids[0].isClosed())
        wall = resolve(body, rounds(body)[index])
        self.assertIsInstance(wall.Surface, Part.Cylinder)
        self.assertAlmostEqual(wall.Surface.Radius, radius, places=6)
        supports = []
        for edge in wall.Edges:
            if not isinstance(edge.Curve, Part.Line):
                continue
            side, = [f for f in body.ancestorsOfType(edge, Part.Face) if not f.isSame(wall)]
            self.assertIsInstance(side.Surface, Part.Plane)
            normal = side.normalAt(0, 0)
            self.assertAlmostEqual(abs(normal.dot(edge.CenterOfMass-wall.Surface.Center)), radius, places=6)
            supports.append(normal)
        self.assertEqual(len(supports), 2)
        self.assertAlmostEqual(supports[0].dot(supports[1]), 0, places=6)

    def check_downgrade_guard(self, uid):
        args = record(self.d, uid)["args"]
        self.assertEqual(args["replacement"], "Round")
        self.assertEqual(args["setback"], 0)
        self.assertEqual(args["setback2"], 0)
        without_marker = {k:v for k,v in args.items() if k!="replacement"}
        with self.assertRaisesRegex(ValueError, "positive setback"):
            self.d.plan_feature("replace_blend", "Unsupported old reader", without_marker, uid)

    def test_enter_radius_cancel_apply_native_edit_and_undo(self):
        source, (seed,) = self.source(rounded(3))
        before = self.d.state(), self.d.depth
        p = self.open_task(source, seed)
        self.assertIn("radius", p.fields)
        self.assertNotIn("setback", p.fields)
        self.assertFalse(p.ok.isEnabled())
        QTest.keyClicks(p.fields["radius"], "2 mm + 3 mm")
        self.assertTrue(p.apply.isEnabled(), p.feedback.text())
        preview = p.change.model.parts[self.d.target].shapes[p.change.uid]
        self.check_round(preview, 5)
        self.assertAlmostEqual(preview.Volume, 6000-250*(1-pi/4), places=5)
        self.assertIn("radius", p.dimensions.segments)
        self.assertTrue(p.dimensions.boxes["radius"][0].isVisible())
        self.assertEqual(before, (self.d.state(), self.d.depth))
        self.click(p.cancel)
        self.assertEqual(before, (self.d.state(), self.d.depth))
        p = self.open_task(source, seed)
        p.set_value("radius", "5 mm")
        output = p.change.uid
        self.click(p.apply)
        self.assertIs(self.w.editor, p)
        self.assertFalse(p.apply.isEnabled())
        self.click(p.cancel)
        self.check_round(self.d.active.shapes[output], 5)
        self.check_downgrade_guard(output)
        self.save_reopen()
        self.check_round(self.d.active.shapes[output], 5)
        p = self.open_task(output)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        p.set_value("radius", 4)
        self.click(p.ok)
        self.check_round(self.d.active.shapes[output], 4)
        self.w.command("undo")
        self.check_round(self.d.active.shapes[output], 5)

    def test_legacy_setback_record_stays_bevel_after_edit_and_reopen(self):
        source, (seed,) = self.source(rounded())
        uid = self.d.create("replace_blend", "Previous bevel", target=source,
                            face=seed, setback=3, setback2=4)
        self.save_reopen()
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 5940)
        p = self.open_task(uid)
        self.assertNotIn("radius", p.fields)
        p.set_value("setback", 2)
        self.click(p.ok)
        self.assertNotIn("replacement", record(self.d, uid)["args"])
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 5960)
        self.save_reopen()
        self.assertFalse(rounds(self.d.active.shapes[uid]))
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 5960)

    def test_same_body_donor_in_view_rejects_self_and_can_return_to_custom(self):
        source, (seed, donor) = self.source(rounded(2, 4))
        p = self.open_task(source, seed)
        w, v = self.w, self.w.view
        before = self.d.state(), self.d.depth
        v.orient(Frame(y=(0,0,1), z=(0,-1,0)))
        v.fit()
        p.set_value("radius", 3)
        QTest.keyClick(p.fields["inherit_radius"], Qt.Key_Space)
        self.assertFalse(p.ok.isEnabled())
        self.assertTrue(p.fields["radius"].isHidden())
        self.click(p.steps["face2"].pick)
        p.take(hit(self.d, source, seed))
        self.assertFalse(p.ok.isEnabled())
        self.assertEqual(p.value("face"), seed)
        self.click(p.steps["face2"].pick)
        self.app.processEvents()
        self.pick_in_view(source, donor)
        self.assertEqual(p.value("face2"), donor)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertNotIn("radius", p.dimensions.segments)
        self.assertFalse(p.dimensions.boxes["radius"][0].isVisible())
        self.check_round(p.change.model.parts[self.d.target].shapes[p.change.uid], 4)
        p.set_value("inherit_radius", False)
        self.check_round(p.change.model.parts[self.d.target].shapes[p.change.uid], 3)
        p.set_value("inherit_radius", True)
        self.click(p.steps["face2"].clear)
        self.assertFalse(p.ok.isEnabled())
        p.take(hit(self.d, source, donor))
        output = p.change.uid
        self.click(p.ok)
        self.assertNotIn("radius", record(self.d, output)["args"])
        self.check_round(self.d.active.shapes[output], 4)
        w.command("undo")
        self.assertEqual(before[0], self.d.state())

    def test_command_first_then_repick_consumed_input_while_editing(self):
        stock, (left, right) = self.source(rounded(2, 4))
        p = self.open_task()
        w = self.w
        self.assertFalse(p.value("face"))
        self.assertFalse(p.ok.isEnabled())
        w.view.orient(Frame(y=(0,0,1), z=(0,-1,0)))
        w.view.fit()
        self.click(p.steps["face"].pick)
        self.pick_in_view(stock, left)
        self.assertEqual(p.value("face"), left)
        p.set_value("radius", "3 mm")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        output = p.change.uid
        self.click(p.ok)
        self.assertNotIn(stock, w.scene_ids)
        before = self.d.state(), self.d.depth
        p = self.open_task(output)
        self.click(p.steps["face"].clear)
        self.assertIn(stock, w.scene_ids)
        self.assertNotIn(output, w.scene_ids)
        self.pick_in_view(stock, right)
        self.assertEqual(p.value("face"), right)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        preview = p.change.model.parts[self.d.target].shapes[output]
        self.check_round(preview, 2)
        self.check_round(preview, 3, index=1)
        self.click(p.cancel)
        self.assertEqual(before, (self.d.state(), self.d.depth))
        self.assertNotIn(stock, w.scene_ids)
        self.assertIn(output, w.scene_ids)
        self.check_round(self.d.active.shapes[output], 3)
        self.check_round(self.d.active.shapes[output], 4, index=1)

    def test_linked_donor_tracks_changed_radius_and_rejects_lost_support(self):
        stock, (seed,) = self.source(rounded())
        donor, (other,) = self.source(rounded(4))
        p = self.open_task(stock, seed)
        p.set_value("inherit_radius", True)
        self.click(p.steps["face2"].pick)
        p.take(hit(self.d, donor, other))
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        output = p.change.uid
        self.click(p.ok)
        args = record(self.d, output)["args"]
        self.assertEqual(args["base"], donor)
        self.check_downgrade_guard(output)
        self.assertIn(donor, self.d.active.parents[output])
        self.assertIn(donor, self.d.active.outputs)
        self.assertNotIn(stock, self.d.active.outputs)
        self.assertEqual(len(args["radius_supports"]), 2)
        self.assertNotEqual(*args["radius_supports"])
        self.check_round(self.d.active.shapes[output], 4)
        def revise(shape):
            edit = self.d.plan_feature("imported", "Donor", {"brep":packed_shape(shape)}, donor)
            self.d.commit(edit)
        revise(rounded(5))
        self.check_round(self.d.active.shapes[output], 5)
        self.save_reopen()
        self.check_round(self.d.active.shapes[output], 5)
        p = self.open_task(output)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertTrue(p.value("inherit_radius"))
        self.assertEqual(p.value("face2"), rounds(self.d.active.shapes[donor])[0])
        self.click(p.ok)
        revise(rounded(6))
        self.check_round(self.d.active.shapes[output], 6)
        before = self.d.state(), self.d.depth
        for shape in (block(), notch()):
            with self.assertRaises(ValueError):
                revise(shape)
            self.assertEqual(before, (self.d.state(), self.d.depth))
        for offset in (Vector(1,0,0), Vector(0,1,0)):
            moved = rounded(4)
            moved.translate(offset)
            with self.assertRaises(ValueError):
                revise(moved)
            self.assertEqual(before, (self.d.state(), self.d.depth))
        split = rounded(4).cut(Part.makeBox(7, 7, 2, Vector(-1,-1,4)))
        self.assertTrue(split.isValid())
        self.assertEqual(sum(isinstance(f.Surface,Part.Cylinder) for f in split.Faces), 2)
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            revise(split)
        self.assertEqual(before, (self.d.state(), self.d.depth))
        args = record(self.d, output)["args"]
        reflected = args["face2"].split()
        reflected[2] = str(-float(reflected[2]))
        for malformed in ({"radius_supports":args["radius_supports"][:1]*2},
                          {"face2":" ".join(reflected)},
                          {"radius":"2 mm"}):
            with self.assertRaises(ValueError, msg=str(malformed)):
                self.d.plan_feature("replace_blend", "Invalid", {**args, **malformed}, output)
            self.assertEqual(before, (self.d.state(), self.d.depth))

    def test_inch_part_uses_the_same_physical_donor_radius(self):
        self.d.close()
        self.d = Document("in")
        stock, (seed, donor) = self.source(rounded(2, 2.54))
        p = self.open_task(stock, seed)
        p.set_value("radius", "0.125")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.check_round(p.change.model.parts[self.d.target].shapes[p.change.uid], 3.175)
        p.set_value("inherit_radius", True)
        p.take(hit(self.d, stock, donor))
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertIn("0.1 in", p.inherited_size.text())
        output = p.change.uid
        self.click(p.ok)
        self.save_reopen()
        self.assertEqual(self.d.units, "in")
        self.check_round(self.d.active.shapes[output], 2.54)

    def test_concave_target_and_bad_values_are_atomic(self):
        source, seeds = self.source(notch())
        p = self.open_task(source, seeds[0])
        before = self.d.state(), self.d.depth
        for radius in (0, -1, "3 deg", "1000 mm", 2):
            p.set_value("radius", radius)
            self.assertFalse(p.apply.isEnabled(), str(radius))
            self.assertIsNone(p.change)
        p.set_value("radius", "1 mm")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.check_round(p.change.model.parts[self.d.target].shapes[p.change.uid], 1)
        self.click(p.cancel)
        self.assertEqual(before, (self.d.state(), self.d.depth))
        with self.assertRaises(ValueError):
            self.d.plan_feature("replace_blend", "Invalid", dict(
                target=source, face=seeds[0], replacement="Unknown", setback=1, setback2=1))
        self.assertEqual(before, (self.d.state(), self.d.depth))

    def test_concave_donor_has_reversed_plane_offsets(self):
        stock, (seed,) = self.source(rounded(3))
        donor, (left, right) = self.source(notch())
        p = self.open_task(stock, seed)
        p.set_value("inherit_radius", True)
        p.take(hit(self.d, donor, right))
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertNotEqual(p.value("face2"), left)
        output = p.change.uid
        self.click(p.ok)
        self.save_reopen()
        self.check_round(self.d.active.shapes[output], 2)

    def test_matching_sheet_cannot_select_an_unrelated_solid_face(self):
        stock, (left, right) = self.source(rounded(2, 4))
        sheet, (other,) = self.source(resolve(self.d.active.shapes[stock], right))
        self.assertEqual(right, other)
        p = self.open_task(stock, left)
        p.set_value("inherit_radius", True)
        p.take(hit(self.d, sheet, other))
        self.assertFalse(p.ok.isEnabled())
        self.assertFalse(p.value("face2"))
        self.assertEqual(p.value("face"), left)
        self.click(p.steps["face"].pick)
        p.take(hit(self.d, sheet, other))
        self.assertFalse(p.value("face"))
        self.assertFalse(p.ok.isEnabled())
