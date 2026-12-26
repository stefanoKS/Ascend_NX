"""Template, feature replay, dependency color and direct expression workflows."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtCore import Qt,QPoint,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QLineEdit

from core.model import Document
from core.templates import new_project
from ui.window import Window
from ui.shell.new_part import NewPart


class PartNavigator(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.w = Window()
        self.w.resize(1440,900)
        self.w.show()
        self.pump()

    def pump(self):
        for _ in range(3):
            self.app.processEvents()

    def tearDown(self):
        if self.w.caller:
            self.w.cancel()
        if self.w.editor:
            self.w.cancel()
        self.w.doc.saved = self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.pump()

    def make(self):
        d = self.w.doc
        b = d.create("block","Stock",length=60,width=34,height=12)
        h = d.create("hole","Pilot",target=b,x=17,y=12,diameter=8)
        self.w.sync()
        self.w.select(b)
        self.w.part_nav.open.click()
        self.pump()
        return b,h

    def select_cell(self,uid,col):
        tree = self.w.tree
        tree.scrollToItem(self.w.items[uid])
        rect = tree.visualItemRect(self.w.items[uid])
        x = tree.header().sectionViewportPosition(col)+tree.columnWidth(col)//2
        QTest.mouseClick(tree.viewport(),Qt.LeftButton,pos=QPoint(x,rect.center().y()))
        self.pump()

    def edit_cell(self,path,value):
        nav = self.w.part_nav
        idx = next(i for i,entry in enumerate(nav.rows) if entry.path==path)
        val = nav.table.item(idx,1)
        nav.table.scrollToItem(val)
        nav.table.setCurrentItem(val)
        nav.table.editItem(val)
        self.pump()
        editor = next(c for c in nav.table.findChildren(QLineEdit) if c.isVisible())
        editor.selectAll()
        QTest.keyClicks(editor,value)
        QTest.keyClick(editor,Qt.Key_Return)
        self.pump()

    def test_new_template_nested_sketch_and_cancel(self):
        w = self.w
        original = w.doc
        QTimer.singleShot(0,lambda:self.app.activeModalWidget().reject())
        w.command("new")
        self.assertIs(w.doc,original)
        def create():
            panel = self.app.activeModalWidget()
            self.assertIsInstance(panel,NewPart)
            panel.title.setText("Mount")
            panel.units.setCurrentIndex(1)
            panel.accept()
        QTimer.singleShot(0,create)
        w.command("new")
        self.assertEqual(w.doc.units,"in")
        self.assertEqual(w.doc.depth,0)
        self.assertFalse(w.doc.dirty)
        self.assertEqual(w.doc.design[w.doc.target]["name"],"Mount")
        key, = w.doc.local_nodes
        self.assertEqual(w.doc.local_nodes[key]["kind"],"csys")
        self.assertTrue(w.items[key].isExpanded())
        self.assertTrue(w.items["ABS"].isHidden() or not w.items["ABS"].isExpanded())
        w.select(key+".XY")
        w.command("extrude")
        outer = w.editor
        outer.set_value("end","1.25")
        w.search("Sketch Line")
        self.assertIs(w.caller,outer)
        self.assertEqual(w.editor.element_type,"line")
        w.cancel()
        self.assertIs(w.editor,outer)
        self.assertEqual(outer.value("end"),"1.25")
        self.assertEqual(outer.support,key+".XY")
        w.cancel()
        self.assertEqual(w.doc.depth,0)
        blank = new_project("Blank")
        self.assertFalse(blank.local_nodes)
        blank.close()

    def test_inline_feature_name_formula_invalid_undo_and_reopen(self):
        b,h = self.make()
        d = self.w.doc
        self.edit_cell(("length",),"Span = 70 mm")
        self.assertAlmostEqual(d.active.shapes[h].BoundBox.XMax,70)
        self.assertEqual(d.meta["parameters"]["Span"],["length","70 mm"])
        self.edit_cell(("length",),"80 mm")
        self.assertAlmostEqual(d.active.shapes[h].BoundBox.XMax,80)
        before = d.state()
        self.edit_cell(("length",),"-3")
        self.assertEqual(before,d.state())
        self.w.command("undo")
        self.assertAlmostEqual(d.active.shapes[h].BoundBox.XMax,70)
        self.w.command("redo")
        self.assertEqual(d.state(),before)
        with TemporaryDirectory() as td:
            path = Path(td)/"stock.FCStd"
            d.save(path)
            other = Document.open(path)
            try:
                self.assertEqual(other.meta["parameters"]["Span"],["length","80 mm"])
                self.assertAlmostEqual(other.active.shapes[h].BoundBox.XMax,80)
            finally:
                other.close()

    def test_parent_child_highlight_visibility_and_current_feature(self):
        b,h = self.make()
        w = self.w
        self.assertEqual(w.items[h].foreground(0).color().name(),"#075ec5")
        self.assertIn((h,"picked",(),()),w.view.navigator_marks)
        w.select(h)
        self.assertEqual(w.items[b].foreground(0).color().name(),"#b13328")
        before = w.doc.state()
        self.select_cell(b,1)
        self.assertFalse(w.scene_ids)
        self.select_cell(b,1)
        self.assertIn(h,w.scene_ids)
        self.assertEqual(w.doc.state(),before)
        self.select_cell(b,2)
        self.assertEqual(w.part_nav.current,b)
        self.assertEqual(set(w.doc.active.outputs),{b})
        self.select_cell(h,2)
        self.assertEqual(w.part_nav.current,h)
        self.assertEqual(w.doc.state(),before)
        w.command("undo")
        self.assertEqual(w.part_nav.current,b)
        w.command("redo")
        self.assertEqual(w.part_nav.current,h)

    def test_datum_and_sketch_values_edit_with_rollback(self):
        w = self.w
        d = w.doc
        key = d.add("csys","Fixture",mode="offset")
        s = d.create("sketch","Outline",plane=key+".XY",
                     elements=[dict(type="rectangle",x=0,y=0,width=20,height=12)])
        b = d.create("extrude","Plate",section=s,end=8,plane=key+".XY")
        w.sync()
        w.select(key)
        w.part_nav.open.click()
        self.pump()
        self.edit_cell(("offset",2),"12 mm")
        self.assertAlmostEqual(d.active.shapes[b].BoundBox.ZMin,12)
        w.select(s)
        self.edit_cell(("elements",0,"width"),"35 mm")
        self.assertAlmostEqual(d.active.shapes[b].Volume,35*12*8)
        before = d.state()
        w.search("Edit Parameters")
        self.assertIn(b,w.scene_ids)
        self.assertFalse(w.part_nav.table.isVisible())
        w.cancel()
        w.search("Edit With Rollback")
        self.assertNotIn(b,w.scene_ids)
        self.assertEqual(w.editor.uid,s)
        w.cancel()
        self.assertIn(b,w.scene_ids)
        self.assertEqual(d.state(),before)

    def test_curve_and_sketch_finder_context_and_explicit_routes(self):
        w = self.w
        w.tabs.setCurrentIndex(next(i for i in range(w.tabs.count()) if w.tabs.tabText(i)=="Curve"))
        for title,key in (("Line","curve_line"),("Circle","curve_circle"),("Arc","curve_arc"),
                          ("Ellipse","ellipse"),("Spline","studio_spline")):
            w.search(title)
            self.assertEqual(w.editor.kind,key)
            w.cancel()
        w.search("Sketch Line")
        self.assertEqual(w.editor.kind,"sketch")
        w.search("Circle")
        self.assertEqual(w.editor.element_type,"circle")
        w.search("Ellipse")
        self.assertEqual(w.editor.element_type,"sketch_ellipse")
        w.cancel()
        w.search("Draft")
        self.assertEqual(w.editor.kind,"draft_body")
