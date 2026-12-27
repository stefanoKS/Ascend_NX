"""All commands remain accessible when ribbon groups compact or overflow."""
from collections import Counter
import unittest
from PySide6.QtWidgets import QApplication
from ui.style import GLYPHS,PATHS
from ui.window import NAMES, TABS, Window


def actions(menu):
    for action in menu.actions():
        if action.menu():
            yield from actions(action.menu())
        else:
            yield action.text()


class Ribbon(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.w=Window()
        self.w.show()
        self.app.processEvents()
        self.addCleanup(self.close)

    def close(self):
        self.w.cancel()
        self.w.doc.saved=self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def test_every_registered_action_has_its_own_icon_definition(self):
        self.assertFalse(NAMES.keys()-GLYPHS.keys()-PATHS.keys())

    def test_direct_access_resize_and_no_lost_commands(self):
        w=self.w
        w.select("ABS.XY")
        w.command("sketch")
        w.editor.ok.click()
        self.app.processEvents()
        original=w.editor
        required={"Assembly":"add_component move_component constraint mirror_component",
                  "Surface":"sweep swept tube","Modeling":"sketch extrude revolve hole",
                  "Sketch":"rapid_dimension finish_sketch","Home":"csys plane sketch extrude"}
        for width in (1000,1366,1920):
            w.resize(width,800)
            for i in range(w.tabs.count()):
                w.tabs.setCurrentIndex(i)
                self.app.processEvents()
                tab=w.tabs.tabText(i)
                with self.subTest(width=width,tab=tab):
                    found=[]
                    visible=set()
                    for key,b in w.ribbon_buttons.items():
                        if b.isVisible():
                            if key=="overflow":
                                found.extend(actions(b.menu()))
                            else:
                                found.append(NAMES[key])
                                visible.add(key)
                    for _,_,menu,_,_ in w.ribbon_groups:
                        if menu.isVisible():
                            found.extend(actions(menu.menu()))
                    all_keys=" ".join(TABS[tab]).split()
                    self.assertEqual(Counter(found),Counter(NAMES[k] for k in all_keys))
                    self.assertIs(w.editor,original)
                    self.assertEqual(w.doc.depth,0)
                    for j in range(w.tools.count()):
                        b=w.tools.itemAt(j).widget()
                        if b and b.isVisible():
                            self.assertLessEqual(b.geometry().right(),w.ribbon.width())
                    if width>=1366:
                        self.assertFalse(set(required.get(tab,"").split())-visible)
