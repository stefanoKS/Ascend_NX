"""Assembly modifications stay local to the intended occurrence and STEP scope."""
import math
import tempfile
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication
from assembly import actions,operations
from core import organize,display
from core.guide import guide
from core.model import Document
from core.library_graph import model_check
from core.frames import Frame
from exchange.scope import visible_items
from exchange.step import read_step
from ui.window import Window


class AssemblyModification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def open(self,d):
        self.w=w=Window(d)
        w.show()
        self.app.processEvents()
        def close():
            w.cancel()
            d.saved=d.state()
            w.close()
            w.deleteLater()
            self.app.processEvents()
        self.addCleanup(close)
        return w

    def stock(self):
        d=Document()
        a=d.commit(actions.add_component(d,"A",frame=Frame((20,0,0))))
        d.make_work_part(a)
        block=d.create("block","Stock",length=30,width=30,height=20)
        d.make_work_part("")
        b=d.commit(actions.add_component(d,"B",d.model.owners[a],frame=Frame((60,0,0))))
        self.open(d)
        return d,a,b,block

    def task(self,k,**args):
        self.w.command(k)
        panel=self.w.editor
        self.assertIsNotNone(panel,self.w.prompt.text())
        for key,v in args.items():
            self.assertTrue(panel.set_value(key,v),key)
        return panel

    def accept(self,e):
        self.assertTrue(e.ok.isEnabled(),e.feedback.text())
        uid=e.change.uid
        e.ok.click()
        self.app.processEvents()
        self.assertIsNone(self.w.editor)
        return uid

    def test_cut_one_instance_native_and_undo(self):
        d,a,b,stock=self.stock()
        tool=d.create("cylinder","Tool",x=35,y=15,z=-1,diameter=5,height=31)
        master=d.model.owners[b]
        w=self.w
        w.sync()
        w.select(a)
        before=d.state()
        e=self.task("assembly_cut",name="Tap",tool=tool)
        e.set_value(b,True)
        self.assertFalse(e.ok.isEnabled())
        self.assertEqual(d.state(),before)
        e.set_value(b,False)
        uid=self.accept(e)
        variant=d.model.owners[a]
        self.assertNotEqual(variant,master)
        self.assertIn(uid,w.items)
        def volume(pid):
            built=d.model.parts[pid]
            return sum(built.shapes[k].Volume for k in built.outputs)
        self.assertAlmostEqual(volume(variant),18000-125*math.pi)
        self.assertAlmostEqual(volume(master),18000)
        self.assertEqual(model_check(d),[])
        self.assertNotIn(tool,w.scene_ids)
        w.command("undo")
        self.assertEqual(d.state(),before)
        w.command("redo")
        w.select(uid)
        w.command("suppress")
        self.assertAlmostEqual(volume(variant),18000)
        w.select(uid)
        w.command("suppress")
        self.assertAlmostEqual(volume(variant),18000-125*math.pi)
        d.make_work_part(b)
        d.revise(stock,height=23)
        self.assertAlmostEqual(volume(variant),(900-6.25*math.pi)*23)
        d.make_work_part("")
        d.revise(tool,diameter=6)
        self.assertAlmostEqual(volume(variant),(900-9*math.pi)*23)
        old=d.state()
        with self.assertRaises(ValueError):
            d.revise(tool,x=1000)
        self.assertEqual(old,d.state())
        w.sync()
        w.select(uid)
        e=self.task("edit",name="Bore A")
        self.assertEqual(e.value("tool"),tool)
        self.accept(e)
        with tempfile.TemporaryDirectory() as td:
            path=Path(td,"variant.FCStd")
            d.save(path)
            other=Document.open(path)
            try:
                out=other.export_step(path.with_suffix(".step"))
                self.assertEqual(out["solids"],2)
                self.assertAlmostEqual(out["volume_mm3"],(1800-9*math.pi)*23)
                self.assertEqual(out["definitions"],3)
            finally:
                other.close()
        d.commit(organize.remove(d,uid))
        d.commit(operations.restore(d,a))
        self.assertEqual(d.model.owners[a],master)
        self.assertFalse(d.active.outputs[tool].get("construction"))

    def test_promoted_mating_support_and_restoration(self):
        d=guide(False)
        w=self.open(d)
        ids={v["name"]:path for path,v in d.model.occurrences.items()}
        plate=ids["Plate-1"]
        old=d.model.owners[plate]
        w.select(plate)
        self.accept(self.task("promote_body",name="Machine in assembly"))
        self.assertNotEqual(old,d.model.owners[plate])
        self.assertEqual(d.active.poses[ids["Pin-L"]].o,(-35,0,10))
        d.parameter("HalfSpacing","length",37)
        self.assertEqual(d.active.poses[ids["Pin-L"]].o,(-37,0,10))
        w.sync()
        w.select(plate)
        self.accept(self.task("restore_component"))
        self.assertEqual(d.model.owners[plate],old)
        self.assertEqual(d.active.poses[ids["Pin-R"]].o,(37,0,10))

    def test_visible_export_preserves_share_or_splits_only_different_subsets(self):
        d,a,b,f=self.stock()
        d.make_work_part(a)
        g=d.create("block","Small",x=33,length=2,width=2,height=3)
        d.commit(display.reference_set(d,"Small only",[g]))
        d.make_work_part("")
        w=self.w
        w.sync()
        self.assertEqual(len(visible_items(w)),4)
        d.commit(display.assign_reference_set(d,a,"Small only"))
        w.sync()
        self.assertEqual(len(visible_items(w)),3)
        with tempfile.TemporaryDirectory() as td:
            path=Path(td,"view.step")
            report=d.export_step(path,visible_only=True,visible=visible_items(w))
            self.assertEqual(report["definitions"],3)
            self.assertEqual(report["solids"],3)
            self.assertTrue(any("variants" in warning for warning in report["warnings"]))
            root,items,report=read_step(path)
            self.assertEqual(len(items[root]["children"]),2)
            self.assertEqual(len(items),3)
            full=d.export_step(path)
            self.assertEqual(full["definitions"],2)
            self.assertEqual(full["solids"],4)
            w.select(b)
            w.visibility("toggle")
            report=d.export_step(path,visible_only=True,visible=visible_items(w))
            self.assertEqual(report["solids"],1)
            w.visibility("all")
            w.select(b)
            w.command("make_displayed")
            sub=d.export_step(path,display_root=w.display_root)
            self.assertEqual(sub["occurrences"],0)
            self.assertEqual(sub["solids"],2)
