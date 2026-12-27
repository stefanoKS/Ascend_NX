"""Live in-view dimensions must fit immediately after a language change."""

import os
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import QPoint

from core.templates import new_project
from tests.sketch_workflow import test_sketch_session
from ui.parameters.callout_controls import Caption

from .test_host import WindowCase


class LiveLabels(WindowCase):
    press = test_sketch_session.SketchSession.press

    def setUp(self):
        profile = TemporaryDirectory()
        self.addCleanup(profile.cleanup)
        home = patch.dict(os.environ, FREECAD_USER_HOME=profile.name)
        home.start()
        self.addCleanup(home.stop)
        super().setUp()
        w = self.w
        screen = w.screen().availableGeometry()
        w.move(screen.topLeft())
        w.resize(min(1536, screen.width() - 12), min(940, screen.height() - 60))
        self.d = d = new_project()
        frame, = d.nodes
        plane = d.add("plane", "Raised", mode="offset", plane=frame+".XY", distance=5)
        self.sketch = d.create("sketch", "Open chain", plane=plane, elements=[
            dict(type="line", x=0, y=0, x2=12, y2=0),
            dict(type="line", x=12, y=0, x2=12, y2=8),
        ])
        w.replace(d)
        w.select(self.sketch)
        self.before = d.state(), d.depth

    def wall(self):
        p = self.open("extrude")
        p.fields["end"].setText("5")
        self.pump()
        self.assertIn("100.00000 mm²", p.feedback.text())
        offset = self.section(p, "Offset")
        p.scroll.ensureWidgetVisible(offset)
        self.pump()
        self.press(offset)
        box = p.fields["offset_mode"]
        box.setCurrentIndex(box.findData("Two-Sided"))
        p.fields["first_offset"].setText("0")
        p.fields["second_offset"].setText("1")
        self.pump()
        self.assertIs(p.form.section_heading(p.fields["reverse_section"]), offset)
        self.assertIn("105.00000 mm³", p.feedback.text())
        return p

    def check_boxes(self, p):
        occupied = []
        for key in ("first_offset", "second_offset", "start", "end"):
            box, edit, _ = p.dimensions.boxes[key]
            caption = box.findChild(Caption)
            self.assertTrue(box.isVisible(), key)
            self.assertGreaterEqual(caption.width(), caption.fontMetrics().horizontalAdvance(caption.text()),
                                    caption.text())
            self.assertTrue(box.rect().contains(edit.geometry()), key)
            self.assertFalse(any(box.geometry().intersects(r) for r in occupied), key)
            occupied.append(box.geometry())
            self.assertIs(self.app.widgetAt(edit.mapToGlobal(edit.rect().center())), edit)

    def test_switch_preserves_the_active_editor_and_resizes_both_offsets(self):
        w, a = self.w, self.w.appearance
        p = self.wall()
        self.host.resize(315, 560)
        self.pump()
        w.activateWindow()
        self.pump()
        field = p.dimensions.boxes["first_offset"][1]
        self.press(field)
        field.selectAll()
        selection = field.selectedText(), field.cursorPosition(), field.selectionStart()
        self.assertEqual(selection[0], "0")
        preview = p.change
        self.press(a.language_button)
        self.press(a.theme_button)
        self.check_boxes(p)
        self.assertIs(self.app.focusWidget(), field)
        self.assertEqual((field.selectedText(), field.cursorPosition(), field.selectionStart()), selection)
        self.assertIs(p.change, preview)
        reverse = p.fields["reverse_section"]
        self.assertEqual(reverse.text(), "オフセット方向を反転")
        note = p.extent_note
        self.assertIn("進行方向の右側", note.text())
        self.assertGreaterEqual(note.height(), note.heightForWidth(note.width()))
        p.scroll.ensureWidgetVisible(reverse)
        self.pump()
        self.press(reverse, QPoint(10, reverse.height() // 2))
        self.assertIn("進行方向の左側", p.extent_note.text())
        self.assertIn("95.00000 mm³", p.feedback.text())
        preview = p.change
        self.press(a.language_button)
        self.press(a.theme_button)
        self.check_boxes(p)
        self.assertIs(p.change, preview)
        self.assertTrue(reverse.isChecked())
        self.assertIs(p.extent_note, note)
        self.assertIn("left on open paths", note.text())
        self.assertGreaterEqual(note.height(), note.heightForWidth(note.width()))
        self.press(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), self.before)

    def test_immediate_cancel_and_replace_leaves_only_the_new_callouts(self):
        w = self.w
        old = self.wall().dimensions
        w.appearance.apply("ja", "dark")
        w.cancel()
        w.select(self.sketch)
        w.command("extrude")
        self.pump()
        self.assertIsNot(w.view.dimensions, old)
        self.assertIs(w.view.dimensions, w.editor.dimensions)
        self.assertFalse(old.boxes)
        self.assertEqual(w.editor.value("offset_mode"), "Single")
        self.assertIn("シート", w.editor.feedback.text())
        self.assertEqual((self.d.state(), self.d.depth), self.before)
