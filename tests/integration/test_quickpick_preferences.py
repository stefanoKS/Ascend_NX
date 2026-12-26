"""QuickPick preferences are profile data. The model and search history stay separate."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication, QToolButton

from core.frames import ABS
from core.model import Document
from ui.selection.quick_preferences import DEFAULTS, QuickPickPreferences
from ui.viewport.see_thru import ORIGINAL, SHELL, settings
from ui.window import Window


class QuickPickSettings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = self.root/"quickpick.json"
        profile = patch("ui.selection.quick_preferences.profile_path",return_value=self.root/"commands.json")
        profile.start()
        self.addCleanup(profile.stop)
        self.w = None
        self.menu = None
        self.addCleanup(self.close)

    def pump(self):
        for _ in range(3):
            self.app.processEvents()

    def open(self):
        d = Document()
        self.rear = d.create("block","Housing",length=24,width=18,height=5)
        self.front = d.create("block","Cover",x=-2,y=-2,z=16,length=28,width=22,height=5)
        self.w = w = Window(d)
        w.resize(1140,730)
        w.move(0,0)
        w.show()
        w.activateWindow()
        w.select("")
        w.view.orient(ABS)
        w.view.fit()
        self.pump()
        self.v = w.view
        self.sel = w.selection
        return w

    def close(self):
        if self.w is None:
            return
        if self.menu:
            self.menu.close()
            self.menu = None
        self.w.doc.saved = self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.pump()
        self.w = None

    def display(self, hits=None):
        self.sel.quick_pick(hits or (self.rear,self.front,self.rear+":Face1"))
        self.pump()
        menu = self.menu = self.w.popup
        self.options = {a.data():a for a in menu.options.actions() if a.data()}
        self.delays = next(a.menu() for a in menu.options.actions() if a.menu()).actions()
        return menu

    def drag(self, offset):
        title = self.menu.title_drag
        center = title.rect().center()
        QTest.mousePress(title,Qt.LeftButton,pos=center)
        QTest.mouseMove(title,center+offset)
        QTest.mouseRelease(title,Qt.LeftButton,pos=center)
        self.pump()

    def test_display_switches_restart_without_search_text_filter_or_history(self):
        w = self.open()
        before = w.doc.state(),w.doc.depth
        m = self.display()
        self.assertTrue(m.search.isVisible() and m.filter.isVisible())
        self.assertTrue(self.sel.delay.enabled)
        self.assertEqual(self.sel.delay.delay,550)
        self.assertFalse(self.options["pin"].isChecked())
        self.assertFalse(self.options["see_thru"].isChecked())
        m.filter.setCurrentIndex(m.filter.findData("body"))
        m.search.setText("Housing")
        m.close()
        self.pump()
        self.assertFalse(self.path.exists())
        m = self.display()
        self.assertIn("Housing",m.search.completer().model().stringList())
        self.assertEqual(m.filter.currentIndex(),0)
        for key in ("search","filter","highlight","delay"):
            self.options[key].trigger()
        self.delays[2].trigger()
        self.assertFalse(m.footer.isVisible())
        self.assertFalse(self.sel.delay.enabled)
        self.assertEqual(self.sel.delay.delay,950)
        self.assertEqual(before,(w.doc.state(),w.doc.depth))
        raw = self.path.read_text(encoding="utf-8")
        data = json.loads(raw)
        self.assertEqual(set(data),{"version","delay_ms",*DEFAULTS})
        self.assertNotIn("Housing",raw)
        self.assertNotIn(self.rear,raw)
        self.close()
        self.open()
        m = self.display()
        self.assertFalse(m.search.isVisible() or m.filter.isVisible())
        self.assertFalse(self.sel.delay.enabled)
        self.assertEqual(self.sel.delay.delay,950)
        self.assertEqual([a.isChecked() for a in self.delays],[False,False,True])
        self.assertFalse(m.search.text())
        self.assertEqual(m.search.completer().model().stringList(),[])
        self.assertEqual(m.filter.currentIndex(),0)
        m.hovered.emit(m.candidates[0][0])
        self.assertFalse(self.v.hover)
        for key in ("search","filter","highlight","delay"):
            self.options[key].trigger()
        self.pump()
        self.assertTrue(m.search.isVisible() and m.filter.isVisible())
        self.assertTrue(self.sel.delay.enabled)
        m.hovered.emit(m.candidates[0][0])
        self.assertEqual(self.v.hover,self.rear)
        self.assertFalse(self.v.selected)
        m.close()
        self.assertFalse(self.v.hover)

    def test_delay_values_restart_and_actually_arm_on_hover(self):
        self.open()
        self.display()
        for i,ms in enumerate((250,550,950)):
            self.delays[i].trigger()
            self.assertEqual(QuickPickPreferences().delay_ms,ms)
            self.assertEqual(self.sel.delay.delay,ms)
        self.delays[0].trigger()
        self.close()
        self.open()
        self.assertEqual(self.sel.delay.delay,250)
        pos = self.v.project((8,6,21)).toPoint()
        timer = QSignalSpy(self.sel.delay.timer.timeout)
        QTest.mouseMove(self.v,pos+QPoint(10,5))
        QTest.mouseMove(self.v,pos)
        self.assertEqual(self.sel.delay.timer.interval(),250)
        self.assertTrue(timer.wait(2000) or timer.count())
        self.assertTrue(self.sel.delay.armed)
        QTest.mouseClick(self.v,Qt.LeftButton,pos=pos)
        self.pump()
        self.menu = self.w.popup
        self.assertEqual(self.menu.objectName(),"quickPick")
        self.assertFalse(self.v.selected)

    def test_candidates_keep_their_selection_order_below_the_controls(self):
        self.open()
        m = self.display()
        self.assertEqual([a for a in m.actions() if not a.isSeparator()],
                         [a for a,_ in m.candidates])
        first = m.candidates[0][0]
        self.assertGreater(m.actionGeometry(first).top(),m.footer.geometry().bottom())
        m.search.setText("no-such-reference-in-this-model")
        self.pump()
        self.assertTrue(m.no_matches.isVisible())
        self.assertTrue(m.rect().contains(m.no_matches.geometry()))
        m.search.clear()
        self.pump()
        self.assertFalse(m.no_matches.isVisible())
        self.assertGreater(m.actionGeometry(first).top(),m.footer.geometry().bottom())

    def test_title_button_menu_clears_hidden_filters_and_preserves_live_command(self):
        w = self.open()
        w.command("block")
        panel = w.editor
        self.assertIsNotNone(panel)
        before = w.doc.state(), w.doc.depth, panel.change
        m = self.display()
        m.filter.setCurrentIndex(m.filter.findData("body"))
        m.search.setText("housing")
        self.assertEqual([a.data() for a,_ in m.candidates if a.isVisible()],[self.rear])
        button = next(b for b in m.findChildren(QToolButton) if b.menu() is m.options)
        action = self.options["search"]
        clicked = []
        def click_option():
            if m.options.isVisible():
                clicked.append(action.text())
                QTest.mouseClick(m.options,Qt.LeftButton,pos=m.options.actionGeometry(action).center())
        QTimer.singleShot(0,m.options,click_option)
        QTimer.singleShot(1500,m.options,m.options.close)
        QTest.mouseClick(button,Qt.LeftButton)
        self.pump()
        self.assertEqual(clicked,["Show Search"])
        self.assertFalse(QuickPickPreferences().flags["search"])
        self.assertFalse(m.search.text())
        self.assertEqual([a.data() for a,_ in m.candidates if a.isVisible()],[self.rear,self.front])
        self.options["filter"].trigger()
        self.assertEqual(m.filter.currentIndex(),0)
        self.assertTrue(all(a.isVisible() for a,_ in m.candidates))
        m.close()
        self.assertIs(w.editor,panel)
        self.assertEqual(before,(w.doc.state(),w.doc.depth,panel.change))
        w.cancel()

    def test_pin_remembers_local_drag_and_unpin_restores_session_scope(self):
        self.open()
        self.sel.list_position = QPoint(72,53)
        m = self.display()
        original = m.pos()
        self.drag(QPoint(32,26))
        self.assertNotEqual(m.pos(),original)
        self.assertFalse(self.path.exists())
        self.options["pin"].trigger()
        pinned = self.v.mapFromGlobal(m.pos())
        self.assertEqual(self.sel.list_position,pinned)
        self.assertEqual(QuickPickPreferences().position,pinned)
        self.drag(QPoint(-23,35))
        self.assertEqual(self.v.mapFromGlobal(m.pos()),pinned)
        self.close()
        self.open()
        m = self.display()
        self.assertTrue(self.options["pin"].isChecked())
        self.assertEqual(self.v.mapFromGlobal(m.pos()),pinned)
        self.options["pin"].trigger()
        self.drag(QPoint(-12,14))
        self.assertNotEqual(self.v.mapFromGlobal(m.pos()),pinned)
        self.assertNotIn("position",json.loads(self.path.read_text(encoding="utf-8")))
        self.close()
        self.open()
        self.assertIsNone(self.sel.list_position)

    def test_see_thru_hover_is_independent_and_restores_render_and_picks(self):
        w = self.open()
        v = self.v
        state = settings(v)
        point = v.project((9,8,21))
        hits = v.scene.hits(v,point,"body")
        self.assertEqual(hits,[self.front,self.rear])
        w.select(self.front)
        before = w.doc.state(),w.doc.depth,v.selected,v.camera
        initial = v.grab().toImage()
        m = self.display()
        self.options["highlight"].trigger()
        self.options["see_thru"].trigger()
        rear = m.candidates[2][0]
        QTest.mouseMove(m,m.actionGeometry(rear).center())
        self.pump()
        self.assertFalse(v.hover)
        self.assertEqual(state.quick_pick_uid,self.rear)
        focused = v.grab().toImage()
        self.assertNotEqual(initial,focused)
        self.assertEqual(v.scene._emphasis,(SHELL,{self.front}))
        self.assertEqual(v.scene.hits(v,point,"body"),hits)
        self.assertFalse(state.enabled("all"))
        m.search.setText("cover")
        self.assertFalse(state.quick_pick_uid)
        m.search.clear()
        m.hovered.emit(rear)
        m.close()
        self.pump()
        self.assertFalse(state.quick_pick_uid)
        self.assertEqual(initial,v.grab().toImage())
        self.assertEqual(before,(w.doc.state(),w.doc.depth,v.selected,v.camera))
        state.actions["all"].trigger()
        state.actions[ORIGINAL].trigger()
        v.grab()
        self.assertEqual(v.scene._emphasis,(ORIGINAL,{self.rear}))
        m = self.display()
        m.hovered.emit(m.candidates[0][0])
        v.grab()
        self.assertEqual(v.scene._emphasis,(ORIGINAL,{self.front}))
        QTest.keyClick(m,Qt.Key_Escape)
        self.pump()
        v.grab()
        self.assertEqual(v.scene._emphasis,(ORIGINAL,{self.rear}))
        self.assertTrue(state.enabled("all"))
        self.assertEqual(before,(w.doc.state(),w.doc.depth,v.selected,v.camera))
        self.close()
        self.open()
        self.assertTrue(self.sel.list_settings["see_thru"])
        self.assertFalse(settings(self.v).enabled("all"))
        self.assertFalse(settings(self.v).quick_pick_uid)

    def test_corrupt_file_and_save_failure_leave_session_usable(self):
        for text in ("{","[]",'{"version":false,"search":false}',
                     '{"version":1,"delay_ms":7,"highlight":0,"filter":"false","pin":true,"position":[true,2]}'):
            self.path.write_text(text,encoding="utf-8")
            saved = QuickPickPreferences()
            self.assertEqual(saved.flags,DEFAULTS)
            self.assertEqual(saved.delay_ms,550)
            self.assertIsNone(saved.position)
        self.path.write_text('{"version":1,"pin":true,"position":[0,0]}',encoding="utf-8")
        w = self.open()
        m = self.display()
        self.assertEqual(self.v.mapFromGlobal(m.pos()),QPoint(0,0))
        self.sel.preferences.path = self.path/"unavailable.json"
        self.options["filter"].trigger()
        self.assertTrue(m.filter.isHidden())
        self.assertIn("session only",w.prompt.text())
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["position"],[0,0])
        m.search.setText("cover")
        m.choose_unique()
        self.assertEqual(self.v.selected,self.front)
