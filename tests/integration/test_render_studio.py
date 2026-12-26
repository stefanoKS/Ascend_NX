"""Exercise the CPU image window from the ribbon, finder and graphics bar."""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
import numpy as np

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel

from core.model import Document
from core.product import NAME
from tests.mate_options.test_values import Panel
from ui.commands.review.render_studio import snapshot


class StudioWindow(Panel):
    def setUp(self):
        d = Document()
        self.addCleanup(d.close)
        self.b = d.create("block","Bracket",length=30,width=20,height=10)
        self.show(d)
        self.w.resize(1350,783)
        self.app.processEvents()
        self.w.view.fit()

    def settle(self,s,limit=20):
        # Real worker threads require the GIL between events.
        until=monotonic()+limit
        while s.worker or s.tick.isActive() or s.queued:
            self.app.processEvents()
            if s.worker:
                s.worker.wait(15)
            if monotonic()>until:
                s.cancel()
                self.fail("A cancelled or superseded render did not finish")
        self.app.processEvents()

    def test_brand_ribbon_iterations_tone_and_save(self):
        w = self.w
        self.assertIn(NAME,w.windowTitle())
        self.assertEqual(w.findChild(QLabel,"brand").text(),"Ascend NX")
        w.tabs.setCurrentIndex(next(i for i in range(w.tabs.count()) if w.tabs.tabText(i)=="Render"))
        self.app.processEvents()
        old = self.d.state(), self.d.depth, w.view.camera, w.view.lighting
        QTest.mouseClick(w.ribbon_buttons["render_studio"],Qt.LeftButton)
        s=w.studio
        self.assertTrue(s.isVisible())
        self.assertIn(NAME,s.windowTitle())
        self.settle(s)
        self.assertEqual(s.progress.value(),4,s.message.text())
        self.assertTrue(s.save.isEnabled())
        size = s.picture.image.size()
        self.assertEqual(size.width(),480)
        tone = s.picture.image.copy()
        s.brightness.setValue(100)
        self.assertNotEqual(tone,s.picture.image)
        self.assertFalse(s.worker)
        with TemporaryDirectory() as folder:
            path=Path(folder)/"Bracket.png"
            with self.assertRaises(ValueError):
                s.write_image(path.with_suffix(".pdf"))
            s.write_image(path)
            self.assertEqual(QImage(str(path)).size(),size)
        s.close()
        self.assertEqual((self.d.state(),self.d.depth,w.view.camera,w.view.lighting),old)

    def test_render_during_pending_edit_restart_and_close(self):
        w=self.w
        p=self.panel("block", length="13 mm", x="45 mm")
        state=self.d.state(), self.d.depth, p.change
        w.view_toolbar.buttons["render_studio"].click()
        s=w.studio
        self.assertIs(w.editor,p)
        s.widths.setCurrentIndex(0)
        s.count.setValue(2)
        s.finish.setCurrentText("Copper")
        s.start_render()
        self.settle(s)
        self.assertEqual(s.progress.value(),2,s.message.text())
        self.assertEqual(s.picture.image.width(),320)
        self.assertIn("2 objects",s.source.text())
        self.assertIn("Copper",s.finish.currentText())
        s.follow.setChecked(False)
        previous=s.current
        w.command("reset_view")
        self.assertEqual(s.current,previous)
        s.follow.setChecked(True)
        w.command("perspective")
        self.assertFalse(w.view.perspective)
        self.settle(s)
        self.assertGreater(s.current,previous)
        self.assertEqual((self.d.state(), self.d.depth, p.change),state)
        s.count.setValue(128)
        s.start_render()
        s.close()
        self.settle(s)
        self.assertIsNone(s.raw)
        self.assertIs(p,w.editor)
        w.cancel()
        self.assertEqual(self.d.state(),state[0])

    def test_cancellation_does_not_publish_stale_data_and_follow_updates(self):
        w=self.w
        w.search("Ray Traced Studio")
        s=w.studio
        s.stop.click()
        self.settle(s)
        self.assertTrue(s.picture.image.isNull())
        self.assertFalse(s.save.isEnabled())
        s.widths.setCurrentIndex(0)
        s.count.setValue(1)
        w.command("perspective")
        self.settle(s)
        self.assertTrue(w.view.perspective)
        self.assertTrue(s.save.isEnabled(),s.message.text())
        first=s.picture.image.copy()
        w.command("orthographic")
        self.settle(s)
        self.assertNotEqual(s.picture.image,first)
        w.command("undo")
        self.settle(s)
        self.assertFalse(s.save.isEnabled())
        self.assertIn("solid or sheet",s.message.text())
        s.close()
        w.command("redo")
        w.search("Render")
        self.assertIs(s,w.studio)
        self.settle(s)
        self.assertTrue(s.save.isEnabled())
        s.close()

    def test_pause_resume_static_freezes_camera_erase_and_cancel_while_paused(self):
        w=self.w
        w.command("render_studio")
        s=w.studio
        s.widths.setCurrentIndex(0)
        s.count.setValue(5)
        s.capture.click()
        self.assertFalse(s.follow.isChecked())
        until=monotonic()+10
        while not s.worker or s.progress.value()<1:
            self.app.processEvents()
            if s.worker:
                s.worker.wait(10)
            self.assertLess(monotonic(),until,s.message.text())
        job=s.current
        thread=s.worker
        s.pause.click()
        self.assertTrue(thread.paused.is_set())
        self.assertEqual(s.pause.text(),"Resume")
        self.assertFalse(thread.wait(100))
        self.app.processEvents()
        progress=s.progress.value()
        w.command("perspective")
        self.assertFalse(thread.wait(100))
        self.app.processEvents()
        self.assertEqual(s.current,job)
        self.assertEqual(s.progress.value(),progress)
        self.assertTrue(s.save.isEnabled())
        s.pause.click()
        self.assertIs(s.worker,thread)
        self.settle(s)
        self.assertEqual(s.progress.value(),5)
        self.assertEqual(s.current,job)
        self.assertFalse(s.pause.isEnabled())
        old=s.picture.image.copy()
        raw=s.raw.copy()
        s.denoiser.click()
        self.assertNotEqual(old,s.picture.image)
        self.assertTrue(np.array_equal(s.raw,raw))
        s.denoiser.click()
        self.assertEqual(old,s.picture.image)
        s.erase.click()
        self.assertTrue(s.picture.image.isNull())
        self.assertIsNone(s.raw)
        self.assertFalse(s.save.isEnabled())
        s.count.setValue(120)
        s.start_render()
        s.pause.click()
        s.stop.click()
        self.settle(s)
        self.assertFalse(s.pause.isChecked())
        s.close()

    def test_bilateral_filter_suppresses_noise_preserves_edges_and_invalid_data(self):
        from ui.rendering.denoise import bilateral
        image=np.random.default_rng(31).normal(0,.02,(120,186,3))
        image[:,:93]+=.12
        image[:,93:]+=.91
        smooth=bilateral(image)
        self.assertLess(smooth[:,:93].std(),image[:,:93].std()*.65)
        self.assertGreater((smooth[:,93]-smooth[:,92]).mean(),.77)
        with self.assertRaises(ValueError):
            bilateral(np.full((1,5,3),np.nan))

    def test_snapshot_is_detached_clipped_and_never_uses_highlight_colors(self):
        w=self.w
        w.select(self.b)
        w.view.set_hover(self.b)
        job=snapshot(w,320,"Interactive","Model colors",1)
        self.assertEqual(len(job.items),1)
        original=job.items[0]
        self.assertEqual(original["color"],w.scene_ids[self.b]["filter_color"])
        self.assertFalse(original["points"].flags.writeable)
        self.assertFalse(original["normals"].flags.writeable)
        with self.assertRaises(ValueError):
            original["triangles"][0,0]=42
        from core.frames import ABS
        w.view.set_clip(ABS,5)
        other=snapshot(w,320,"Interactive","Model colors",1)
        visible=other.items[0]
        self.assertAlmostEqual(visible["points"][visible["triangles"]][:,:,2].max(),5)
        self.assertAlmostEqual(visible["points"][:,2].min(),0)
        self.assertAlmostEqual(original["points"][:,2].max(),10)
        w.view.set_clip(ABS,5,True)
        other=snapshot(w,320,"Interactive","Model colors",1)
        self.assertAlmostEqual(other.items[0]["points"][:,2].min(),5)
        self.assertAlmostEqual(other.items[0]["points"][:,2].max(),10)
        self.assertIsNone(job.camera["eye"])
