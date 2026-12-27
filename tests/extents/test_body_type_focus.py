"""Keep Extrude's Body type reachable after a rejected open solid."""

from PySide6.QtCore import QRect

from tests.command_windows.test_host import WindowCase
from tests.sketch_workflow import test_sketch_session


class BodyTypeFocus(WindowCase):
    press = test_sketch_session.SketchSession.press
    ribbon = test_sketch_session.SketchSession.ribbon

    def setUp(self):
        super().setUp()
        w = self.w
        screen = w.screen().availableGeometry()
        w.move(screen.topLeft())
        w.resize(min(1280, screen.width()-12), min(780, screen.height()-60))
        w.activateWindow()
        self.spline = self.d.create("studio_spline", "Open spline",
                                    points=[[0, 0, 5], [6, -8, 5], [0, -20, 5]])
        w.sync()
        self.pump()
        self.before = self.d.state(), self.d.depth

    def start(self):
        w = self.w
        index = w.tree.indexFromItem(w.items[self.spline], 0)
        w.tree.scrollTo(index)
        self.pump()
        self.press(w.tree.viewport(), w.tree.visualRect(index).center())
        p = self.ribbon("extrude")
        self.host.resize(330, 500)
        self.pump()
        self.assertEqual(p.proposed["output"], "Sheet")
        # Stop as soon as the chooser is fully visible at the bottom.
        box = p.fields["output"]
        viewport = p.scroll.viewport()
        bar = p.scroll.verticalScrollBar()
        bottom = box.mapTo(viewport, box.rect().bottomLeft()).y()
        bar.setValue(bar.value() + bottom - viewport.rect().bottom() + 6)
        self.pump()
        self.reachable(p)
        return p

    def reachable(self, p):
        box = p.fields["output"]
        viewport = p.scroll.viewport()
        rect = QRect(box.mapTo(viewport, box.rect().topLeft()), box.size())
        self.assertTrue(viewport.rect().contains(rect), (viewport.rect(), rect))
        self.assertIs(self.app.widgetAt(box.mapToGlobal(box.rect().center())), box)

    def choose(self, p, mode):
        box = p.fields["output"]
        self.press(box)
        item = box.model().index(box.findData(mode), 0)
        view = box.view()
        view.scrollTo(item)
        self.pump()
        self.press(view.viewport(), view.visualRect(item).center())

    def test_recover_from_solid_without_rescrolling_or_losing_the_section(self):
        for lang, theme, choice in (("en", "light", "Inferred"), ("ja", "dark", "Sheet")):
            self.w.appearance.apply(lang, theme)
            self.pump()
            p = self.start()
            self.choose(p, "Solid")
            self.assertFalse(p.ok.isEnabled() or p.change)
            self.assertEqual(p.value("output"), "Solid")
            self.reachable(p)
            self.choose(p, choice)
            self.assertTrue(p.ok.isEnabled(), p.feedback.text())
            self.assertEqual(p.value("section"), self.spline)
            self.assertEqual(p.proposed["output"], "Sheet")
            self.reachable(p)
            self.press(p.cancel)
            self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_later_focus_and_replacement_win_over_body_type(self):
        p = self.start()

        def focus_name():
            p.name.setFocus()
            p.scroll.verticalScrollBar().setValue(0)

        p.fields["output"].activated.connect(focus_name)
        self.choose(p, "Solid")
        self.assertIs(p.focusWidget(), p.name)
        self.assertEqual(p.scroll.verticalScrollBar().value(), 0)
        self.press(p.cancel)
        p = self.start()

        def replace_panel():
            self.w.cancel()
            self.w.command("extrude")

        p.fields["output"].activated.connect(replace_panel)
        self.choose(p, "Solid")
        self.assertIsNot(self.w.editor, p)
        self.assertEqual(self.w.editor.value("output"), "Inferred")
        self.assertEqual(self.w.editor.scroll.verticalScrollBar().value(), 0)
        self.press(self.w.editor.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)
