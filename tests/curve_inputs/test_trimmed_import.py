"""U21 · An independently trimmed parabola on a STEP sheet beside a three-way branch."""
from math import asinh, dist, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory

import Part
from FreeCAD import Vector
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest

from core.cad_values import point
from core.design import packed_shape
from core.frames import ABS
from tests.command_windows.test_host import WindowCase
from tests.curve_inputs import test_curve_interaction
from verification.actions import reopened, undo_redo


def arc_length(width):
    # Integral of sqrt(1 + (x/10)^2) from -width to +width for y=x²/20.
    return width * sqrt(1+(width/10)**2) + 10*asinh(width/10)


def trim_sheet(width=10, *, sign=1, shift=0, inflection=False):
    """Two coplanar faces. A seam and two outer edges meet at each seam end."""
    bottom = shift + sign*width**2/20
    a, b, c, d, e, f = (Vector(x,y,0) for x,y in (
        (-width,bottom), (width,bottom), (width,15), (-width,15), (20,bottom), (20,15)))
    if inflection:
        # y = ±x³/200. The mirrors share length, center, tangent and zero
        # curvature at their midpoint, yet bend to opposite sides elsewhere.
        curve = Part.BSplineCurve()
        poles = [Vector(x, sign*y, 0) for x,y in (
            (-20,-40), (-20/3,40), (20/3,-40), (20,40))]
        curve.buildFromPolesMultsKnots(poles,[4,4],[0,1],False,3)
        edge = curve.toShape(.5-width/40, .5+width/40)
        a, b = point(edge.firstVertex(True)), point(edge.lastVertex(True))
        e = Vector(20,b.y,0)
    elif sign:
        curve = Part.BSplineCurve()
        poles = [Vector(x,shift+sign*y,0) for x,y in [(-20,20),(0,-20),(20,20)]]
        curve.buildFromPolesMultsKnots(poles, [3,3], [0,1], False, 2)
        edge = curve.toShape(.5-width/40, .5+width/40)
    else:
        edge = Part.makeLine(a,b)
    boundary = Part.makeLine(b,c)
    left = Part.Face(Part.Wire([edge, boundary, Part.makeLine(c,d), Part.makeLine(d,a)]))
    right = Part.Face(Part.Wire([Part.makeLine(b,e), Part.makeLine(e,f),
                                 Part.makeLine(f,c), boundary.reversed()]))
    shell = Part.makeShell([left,right])
    shell.sewShape()
    shell.check(True)
    # Deliberately cross the neutral-file boundary, with no retained edge IDs.
    with TemporaryDirectory() as folder:
        filename = str(Path(folder)/"split.step")
        shell.exportStep(filename)
        return Part.read(filename)


class ImportedTrim(WindowCase):
    choose = test_curve_interaction.CurveInteraction.choose

    def setUp(self):
        super().setUp()
        self.w.resize(1440,900)
        self.v=self.w.view
        self.owner=self.d.create("imported","Split plate",brep=packed_shape(trim_sheet()))
        shape = self.d.active.shapes[self.owner]
        self.assertEqual((len(shape.Faces), len(shape.Edges)), (2,7))
        name, = [f"Edge{i}" for i, e in enumerate(shape.Edges,1)
                 if isinstance(e.Curve, Part.BSplineCurve)]
        self.edge = self.owner + ":" + name
        self.w.sync()
        self.w.select("")
        self.before = self.d.state(), self.d.depth

    def panel(self):
        p = self.open("composite")
        self.v.orient(ABS)
        self.v.focus = (2,7,0)
        self.v.scale = 15
        self.v.pan = QPointF(60,0)
        self.v.update()
        self.pump()
        return p

    def pick(self, *, delayed=False, remove=False):
        v = self.v
        pos = v.project((-4,.8,0)).toPoint()
        self.assertTrue(v.rect().contains(pos))
        if delayed:
            QTest.mouseMove(v, v.project((12, 23, 0)).toPoint())
            self.pump()
        QTest.mouseMove(v,pos)
        self.pump()
        if delayed:
            QTest.qWait(self.w.selection.delay.delay+90)
            self.pump()
            self.assertIsNotNone(self.w.selection.delay.armed)
        mod = Qt.ShiftModifier if remove else Qt.NoModifier
        QTest.mousePress(v,Qt.LeftButton,mod,pos)
        QTest.mouseRelease(v,Qt.LeftButton,mod,pos)
        self.pump()

    def test_trimmed_member_joins_native_retrim_and_invalid_mirror(self):
        p=self.panel()
        self.pick()
        self.assertTrue(p.change, p.feedback.text())
        self.assertIn("22.95587",p.feedback.text())
        for mode in ("Single spline", "Cubic", "Quintic", "Keep segments"):
            self.choose(p.fields["join_option"], mode)
            self.assertTrue(p.change, (mode,p.feedback.text()))
            shape = p.change.model.parts[self.d.target].shapes[p.change.uid]
            self.assertEqual(len(shape.Edges),1)
            self.assertAlmostEqual(shape.Edges[0].Length,arc_length(10))
            self.assertEqual((self.d.state(),self.d.depth), self.before)
        self.click(p.reverse_row)
        self.assertEqual(p.proposed["reversed_rows"],[1])
        uid=p.change.uid
        self.click(p.ok)
        self.assertEqual(self.d.depth, self.before[1]+1)
        undo_redo(self.d,self.before[0])
        with reopened(self.d) as native:
            edge=native.active.shapes[uid].OrderedEdges[0]
            self.assertLess(dist(point(edge.firstVertex(True)), (10,5,0)),1.e-7)
            flipped = trim_sheet()
            flipped.reverse()
            native.revise(self.owner,brep=packed_shape(flipped))
            edge=native.active.shapes[uid].OrderedEdges[0]
            self.assertLess(dist(point(edge.firstVertex(True)), (10,5,0)),1.e-7)
            native.revise(self.owner,brep=packed_shape(trim_sheet(8)))
            edge=native.active.shapes[uid].OrderedEdges[0]
            self.assertAlmostEqual(edge.Length,arc_length(8))
            self.assertLess(dist(point(edge.firstVertex(True)), (8,3.2,0)),1.e-7)
            before=native.state(),native.depth
            for candidate in (trim_sheet(sign=-1), trim_sheet(sign=0), trim_sheet(shift=3)):
                with self.assertRaisesRegex(ValueError, "missing or ambiguous edge"):
                    native.revise(self.owner,brep=packed_shape(candidate))
                self.assertEqual((native.state(),native.depth),before)

    def test_inflection_witness_rejects_the_other_bend_after_retrim(self):
        from core.geometry_datums import edge_token
        sheet = trim_sheet(inflection=True)
        d = self.d
        d.revise(self.owner, brep=packed_shape(sheet))
        shape = d.active.shapes[self.owner]
        name, = [f"Edge{i}" for i, e in enumerate(shape.Edges,1)
                 if isinstance(e.Curve, Part.BSplineCurve)]
        uid = d.create("composite", "Inflected curve", sections=[self.owner],
                       section_keys=[edge_token(shape, name)])
        d.revise(self.owner, brep=packed_shape(trim_sheet(8,inflection=True)))
        self.assertAlmostEqual(d.active.shapes[uid].Edges[0].valueAt(.375).y, -.625)
        before=d.state(),d.depth
        with self.assertRaisesRegex(ValueError, "missing or ambiguous edge"):
            d.revise(self.owner,brep=packed_shape(trim_sheet(8,inflection=True,sign=-1)))
        self.assertEqual((d.state(),d.depth),before)

    def test_reject_fork_then_remove_and_discard_delayed_pick(self):
        p=self.panel()
        self.choose(self.w.intent.rule,"Connected")
        self.pick()
        self.assertFalse(p.change or p.value("sections"))
        self.assertIn("Branch",self.w.prompt.text())
        self.choose(self.w.intent.rule,"Single")
        self.pick()
        self.assertTrue(p.change,p.feedback.text())
        self.pick(remove=True)
        self.assertFalse(p.value("sections"))
        self.assertFalse(p.change)
        self.pick(delayed=True)
        menu = self.w.popup
        self.assertTrue(menu.isVisible())
        hit = next(action for action,_ in menu.candidates if action.data()==self.edge)
        menu.close()
        self.click(p.cancel)
        self.w.select("")
        other = self.open("composite")
        self.assertFalse(other.value("sections") or other.change)
        hit.trigger()
        self.pump()
        self.assertFalse(other.value("sections") or other.change)
        self.assertEqual((self.d.state(),self.d.depth),self.before)
