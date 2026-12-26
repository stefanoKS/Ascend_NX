"""The two legacy surface dialogs share the live picker without losing their inputs."""
from pathlib import Path
from tempfile import TemporaryDirectory

import Part
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox

from core.frames import ABS
from core.model import Document
from tests.command_windows.test_host import WindowCase
from .test_thicken_options import body


class SurfaceInputs(WindowCase):
    def start(self, kind, shape):
        w = self.w
        w.resize(1400,850)
        self.uid = body(self.d, shape)
        w.sync()
        w.select(self.uid)
        w.view.fit()
        w.view.orient(ABS)
        self.pump()
        self.initial = self.d.state(), self.d.depth
        return self.open(kind)

    def select_rule(self, dialog, key):
        index = dialog.rule.findData(key)
        self.assertGreaterEqual(index,0)
        self.assertFalse(dialog.rule.itemIcon(index).isNull(),key)
        dialog.rule.showPopup()
        self.pump()
        view = dialog.rule.view()
        row = view.model().index(index,0)
        QTest.mouseClick(view.viewport(),Qt.LeftButton,pos=view.visualRect(row).center())
        self.pump()
        self.assertEqual(dialog.rule.currentData(),key)

    def point(self, xyz, shift=False):
        pos = self.w.view.project(tuple(xyz)).toPoint()
        modifier = Qt.ShiftModifier if shift else Qt.NoModifier
        QTest.mouseClick(self.w.view,Qt.LeftButton,modifier,pos=pos)
        self.pump()
        popup = getattr(self.w,"popup",None)
        if popup and popup.isVisible():
            # Front and rear faces project to the same point in top view.
            action = next(a for a in popup.actions() if a.data() == self.uid + ":Face6")
            QTest.mouseClick(popup,Qt.LeftButton,pos=popup.actionGeometry(action).center())
            self.pump()

    def test_face_rules_and_live_tangent_transaction(self):
        p = self.start("thicken",Part.makeBox(10,10,10))
        w = self.w
        self.click(p.pick_face)
        self.assertIs(w.intent.source_row(),p.wall_step)
        self.click(p.wall_step.more)
        dialog = p.wall_step.options_dialog
        self.select_rule(dialog,"Tangent faces")
        dialog.modifiers["tangent_angle"].setValue(11.5)
        self.click(dialog.actions.button(QDialogButtonBox.Cancel))
        self.assertEqual(p.value("face_rule"),"Faces")
        self.assertEqual(p.value("angle"),"0.5 deg")
        self.click(w.intent.options)
        dialog = p.wall_step.options_dialog
        self.select_rule(dialog,"Tangent faces")
        dialog.modifiers["tangent_angle"].setValue(3.5)
        self.click(dialog.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(p.value("face_rule"),"Tangent faces")
        self.assertEqual(p.value("angle"),"3.5 deg")
        self.point((5,5,10))
        self.assertEqual(p.proposed["face_rules"],["Tangent faces"])
        self.assertEqual(p.proposed["face_keys"],["Top"])
        self.assertAlmostEqual(p.change.model.parts[self.d.target].shapes[p.change.uid].Volume,200)
        self.assertEqual(self.initial,(self.d.state(),self.d.depth))
        self.click(w.intent.back)
        self.assertEqual(p.wall_sources.value(),[])
        self.assertFalse(p.ok.isEnabled())
        self.click(p.cancel)
        self.assertTrue(w.intent.isHidden())
        self.assertTrue(w.intent.pointer.isHidden())
        self.assertEqual(self.initial,(self.d.state(),self.d.depth))

    def test_named_tangent_not_overwritten_and_chain_is_transient(self):
        p = self.start("thicken",Part.makeBox(10,10,10))
        self.click(p.pick_face)
        p.set_value("face_rule","Tangent faces")
        p.set_value("angle","Smoothing = 3 deg")
        self.point((5,5,10))
        self.assertEqual(p.proposed["angle"],"Smoothing")
        self.click(p.wall_step.more)
        dialog = p.wall_step.options_dialog
        self.assertAlmostEqual(dialog.modifiers["tangent_angle"].value(),3)
        dialog.modifiers["tangent_angle"].setValue(7)
        self.click(dialog.actions.button(QDialogButtonBox.Ok))
        self.assertTrue(dialog.problem.isVisible())
        self.assertEqual(p.value("angle"),"Smoothing = 3 deg")
        self.click(dialog.actions.button(QDialogButtonBox.Cancel))
        chain = p.wall_sets.chains
        self.click(chain.add)
        self.assertTrue(chain.active)
        self.assertFalse(p.wall_step.more.isEnabled())
        self.assertIs(self.w.intent.source_row(),chain.step)
        self.click(self.w.intent.options)
        options = chain.step.options_dialog
        self.assertEqual(options.rule.count(),5)
        for i in range(options.rule.count()):
            self.assertFalse(options.rule.itemIcon(i).isNull())
        self.select_rule(options,"curve")
        self.assertEqual(options.type.currentData(),"curve")
        self.assertEqual(options.type.findData("edge"),-1)
        self.select_rule(options,"Face edges")
        self.assertEqual(options.type.currentData(),"face")
        self.assertEqual(options.type.findData("curve"),-1)
        self.click(options.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(self.w.filter.currentData(),"face")
        self.point((5,5,10))
        self.assertEqual(len(chain.members),4)
        self.click(self.w.intent.back)
        self.assertFalse(chain.members)
        self.click(chain.stop)
        self.assertIs(self.w.intent.source_row(),p.wall_step)
        self.assertEqual(self.w.intent.rule.currentData(),"Tangent faces")
        self.assertEqual(p.proposed["angle"],"Smoothing")
        self.click(p.cancel)
        self.assertEqual(self.initial,(self.d.state(),self.d.depth))

    def test_law_edge_group_literal_side_save_reopen_undo(self):
        p = self.start("law_extension",Part.makePlane(20,10))
        w = self.w
        self.assertNotIn("target",p.input_rows.rows)
        self.click(p.law_curve_step.more)
        dialog = p.law_curve_step.options_dialog
        self.select_rule(dialog,"Connected")
        dialog.type.setCurrentIndex(dialog.type.findData("edge"))
        self.click(dialog.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(w.filter.currentData(),"edge")
        self.assertEqual(p.edge_rule.currentData(),"Connected")
        self.point((0,5,0))
        self.assertEqual(len(p.value("edges")),4)
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.click(w.intent.back)
        self.assertEqual(p.value("edges"),[])
        p.arm_edges()
        self.assertIs(w.intent.source_row(),p.law_curve_step)
        self.click(w.intent.options)
        dialog = p.law_curve_step.options_dialog
        self.select_rule(dialog,"Tangent")
        dialog.modifiers["tangent_angle"].setValue(8)
        self.click(dialog.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(p.collector.selection_options()[0][-1],8)
        with self.assertRaises(ValueError):
            p.collector.set_selection_options({"tangent_angle":91})
        self.assertEqual(p.collector.selection_options()[0][-1],8)
        self.point((0,5,0))
        self.assertEqual(len(p.value("edges")),1)
        # A later rule change cannot expand a Shift removal to unrelated edges.
        p.edge_rule.setCurrentIndex(p.edge_rule.findData("Connected"))
        self.point((0,5,0),shift=True)
        self.assertEqual(p.value("edges"),[])
        p.edge_rule.setCurrentIndex(p.edge_rule.findData("Single"))
        self.assertEqual(w.intent.rule.currentData(),"Single")
        self.point((0,5,0))
        self.assertEqual(p.value("edges"),[["U min"]])
        self.assertTrue(p.collector.advance())
        self.assertIs(w.intent.source_row(),p.law_face_step)
        self.click(w.intent.options)
        dialog = p.law_face_step.options_dialog
        self.assertEqual(dialog.type.currentData(),"face")
        self.assertIsNotNone(dialog.candidates)
        self.click(dialog.actions.button(QDialogButtonBox.Cancel))
        self.assertEqual(self.initial,(self.d.state(),self.d.depth))
        uid = p.change.uid
        self.click(p.ok)
        self.assertAlmostEqual(self.d.active.shapes[uid].Area,55)
        with TemporaryDirectory() as temp:
            path = Path(temp)/"law.FCStd"
            self.d.save(path)
            reopened = Document.open(path)
            try:
                self.assertAlmostEqual(reopened.active.shapes[uid].Area,55)
            finally:
                reopened.close()
        self.d.undo()
        self.assertNotIn(uid,self.d.active.shapes)

    def test_unrelated_law_input_detaches_curve_toolbar_and_rearms(self):
        p = self.start("law_extension",Part.makePlane(20,10))
        p.set_value("reference","Vector")
        self.pump()
        row = p.input_rows.rows["direction"]
        self.click(row.pick)
        self.assertTrue(self.w.intent.isHidden())
        self.assertIs(self.w.intent.pointer.source,row)
        self.click(p.law_curve_button)
        self.assertIs(self.w.intent.source_row(),p.law_curve_step)
        self.assertIs(self.w.intent.pointer.source,p.law_curve_step)
        self.assertEqual(self.w.intent.rule.currentData(),"Single")
        self.click(p.law_curve_step.clear)
        self.assertFalse(p.value("target"))
        self.click(p.cancel)
        self.assertEqual(self.initial,(self.d.state(),self.d.depth))

    def test_switching_base_owner_clears_only_obsolete_edge_group(self):
        line = self.d.create("curve_line","Free",x2=20,y2=0,z2=0)
        p = self.start("law_extension",Part.makePlane(20,10))
        p.arm_edges()
        self.point((0,5,0))
        self.assertEqual(p.value("edges"),[["U min"]])
        self.click(self.w.intent.options)
        dialog = p.law_curve_step.options_dialog
        item = next(dialog.candidates.item(i) for i in range(dialog.candidates.count())
                    if dialog.candidates.item(i).data(Qt.UserRole) == line)
        dialog.candidates.setCurrentItem(item)
        self.click(dialog.actions.button(QDialogButtonBox.Ok))
        self.assertEqual(p.value("target"),line)
        self.assertFalse(p.value("edges"))
        self.assertFalse(p.collector.edge_groups)
        self.click(p.cancel)
        self.assertEqual(self.initial,(self.d.state(),self.d.depth))
