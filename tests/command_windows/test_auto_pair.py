"""Auto Align from a real left-button drag, including invalid gestures."""

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from assembly.actions import add_component
from core.frames import ABS, Frame
from .test_host import WindowCase


class AutoPair(WindowCase):
    def panel(self):
        d,w = self.d,self.w
        self.a = d.commit(add_component(d,"Shoe"))
        d.make_work_part(self.a)
        self.stock = d.create("block","Stock",length=12,width=10,height=6)
        d.make_work_part("")
        self.b = d.commit(add_component(d,"Target",d.model.owners[self.a],frame=Frame((26,0,20))))
        w.sync()
        w.select("")
        w.view.orient(ABS)
        w.view.fit()
        self.pump()
        self.before = d.state(),d.depth
        return self.open("constraint/Auto Align")

    def drag(self, start, end):
        v=self.w.view
        a,b=(v.project(x).toPoint() for x in (start,end))
        QTest.mousePress(v,Qt.LeftButton,pos=a)
        QTest.mouseMove(v,b)
        QTest.mouseRelease(v,Qt.LeftButton,pos=b)
        self.pump()

    def test_drag_infers_alignment_and_reverses_before_one_commit(self):
        p=self.panel()
        self.assertFalse(p.fields["reverse"].isEnabled())
        self.drag((6,5,6),(32,5,26))
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.assertEqual((p.value("moving"),p.value("reference")),(self.a,self.b))
        self.assertEqual(p.value("local"),self.stock+".Top")
        self.assertEqual(p.value("remote"),self.stock+".Top")
        self.assertTrue(p.feedback.text().startswith("Align"))
        p.fields["reverse"].click()
        self.pump()
        self.assertTrue(p.feedback.text().startswith("Touch"))
        self.assertEqual((self.d.state(),self.d.depth),self.before)
        self.click(p.ok)
        self.assertEqual(self.d.depth,self.before[1]+1)
        self.assertEqual(self.d.design[self.d.target]["mates"][-1]["kind"],"Auto Align")
        self.d.undo()
        self.assertEqual((self.d.state(),self.d.depth),self.before)

    def test_invalid_or_ambiguous_drop_preserves_the_previous_inputs(self):
        p=self.panel()
        p.fields["delay_position"].click()
        self.w.selection.delay.enabled=False
        self.drag((6,5,6),(32,5,26))
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        before=p.inputs()
        self.drag((2,2,6),(8,6,6))
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("different component",p.feedback.text())
        self.assertEqual(p.inputs(),before)
        first=self.a+"@"+self.stock+":Face"
        p.drag_pair([first+"1",first+"2"],[self.b+"@"+self.stock+":Face1"])
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("overlap",p.feedback.text())
        self.assertEqual(p.inputs(),before)
        self.drag((6,5,6),(32,5,26))
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.click(p.cancel)
        self.assertEqual((self.d.state(),self.d.depth),self.before)

    def test_prefer_center_rejects_unsupported_sphere_when_unchecked(self):
        p=self.panel()
        self.click(p.cancel)
        self.d.make_work_part(self.a)
        sphere=self.d.create("sphere","Ball",diameter=10)
        self.d.make_work_part("")
        self.w.sync()
        self.w.select("")
        p=self.open("constraint/Auto Align")
        a,b=([item+"@"+sphere+":Face1"] for item in (self.a,self.b))
        p.pair_controls.prefer.click()
        p.drag_pair(a,b)
        self.assertFalse(p.ok.isEnabled())
        self.assertFalse(p.value("moving"))
        p.pair_controls.prefer.click()
        p.drag_pair(a,b)
        self.assertTrue(p.ok.isEnabled(),p.feedback.text())
        self.assertFalse(p.fields["reverse"].isEnabled())
        self.assertIn("Coincident",p.feedback.text())
        self.click(p.cancel)
