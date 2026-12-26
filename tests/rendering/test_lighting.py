"""V013. Camera-relative lighting leaves physical material and picking alone."""
import unittest

import FreeCAD as App
import Part
from PySide6.QtGui import QImage,QPainter
from PySide6.QtWidgets import QApplication

from core.frames import ABS
from ui.rendering.lighting import DEFAULT,Lighting
from ui.rendering.software import Renderer as Software
from ui.view import View
from ui.window import Window


class Studio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_native_appearance_and_cancel(self):
        w=Window()
        try:
            d=w.doc
            d.create("block","Test stock",length=14,width=12,height=4)
            w.sync()
            before=d.state(),d.depth
            w.command("lighting")
            e=w.editor
            self.assertTrue(e.set_value("finish","Copper"))
            self.assertEqual(w.view.lighting.finish,"Copper")
            e.sliders["elevation"].setValue(85)
            self.assertEqual(w.view.lighting.elevation,85)
            e.set_value("key","nan")
            self.assertFalse(e.ok.isEnabled())
            self.assertEqual(w.view.lighting,DEFAULT)
            e.set_value("key",100)
            e.apply.click()
            saved=w.view.lighting
            self.assertNotEqual(saved,DEFAULT)
            e.set_value("finish","Black rubber")
            e.cancel.click()
            self.assertEqual(w.view.lighting,saved)
            w.command("lighting")
            w.editor.reset()
            w.editor.ok.click()
            self.assertEqual(w.view.lighting,DEFAULT)
            self.assertEqual(before,(d.state(),d.depth))
        finally:
            w.cancel()
            w.doc.saved=w.doc.state()
            w.close()
            w.deleteLater()
            self.app.processEvents()

    def test_pixel_change_and_selection(self):
        v=View()
        self.addCleanup(v.close)
        self.addCleanup(v.scene.close)
        v.resize(300,250)
        v.scale=7
        v.camera=ABS
        plate=Part.makeBox(20,20,4,App.Vector(-10,-10,0))
        point=(0,0,4)
        def draw(finish):
            v.lighting=finish
            img=QImage(v.size(),QImage.Format.Format_ARGB32)
            img.fill(0)
            v.p=QPainter(img)
            try:
                v.scene.draw(v)
            finally:
                v.p.end()
            self.assertEqual(v.scene.hits(v,v.project(point),"body"),["plate"])
            return img.pixelColor(v.project(point).toPoint())
        for backend in ("system","software"):
            with self.subTest(backend=backend):
                v.scene.close()
                if backend=="software":
                    v.scene._renderer=Software()
                v.scene.set_items([dict(id="plate",shape=plate,color=(.16,.26,.72))])
                old=draw(DEFAULT)
                self.assertGreater(old.blue(),old.red())
                lit=draw(Lighting("Copper"))
                self.assertGreater(lit.red(),lit.blue())
                dim=draw(Lighting("Copper",key=0,fill=0))
                self.assertLess(dim.red(),lit.red()-20)
                self.assertEqual(old,draw(DEFAULT))
