"""Check the painted value area rather than the width of the whole combo."""
import os
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtWidgets import QStyle, QStyleOptionComboBox

from .test_host import WindowCase


class DatumSizing(WindowCase):
    def setUp(self):
        profile = TemporaryDirectory()
        self.addCleanup(profile.cleanup)
        home = patch.dict(os.environ, FREECAD_USER_HOME=profile.name)
        home.start()
        self.addCleanup(home.stop)
        super().setUp()

    def assert_references_fit(self, panel):
        self.assertFalse(panel.scroll.horizontalScrollBar().isVisible())
        for step in panel.steps.values():
            box = step.box
            if not box.isVisibleTo(panel):
                continue
            value = box.currentText() or box.placeholderText()
            option = QStyleOptionComboBox()
            box.initStyleOption(option)
            area = box.style().subControlRect(
                QStyle.CC_ComboBox, option, QStyle.SC_ComboBoxEditField, box
            )
            # Qt insets the text inside the edit field, after the arrow and border.
            needed = box.fontMetrics().horizontalAdvance(value) + 4
            self.assertGreaterEqual(area.width(), needed, (step.key, value))
            self.assertGreaterEqual(step.pick.width(), step.pick.sizeHint().width(), step.key)

    def test_default_and_long_reference_rows_in_both_palettes(self):
        before = self.d.state(), self.d.depth
        for theme in ("light", "dark"):
            self.w.appearance.apply("en", theme)
            self.pump()
            for kind, alternate in (
                ("plane", "offset"), ("axis", "perpendicular"),
                ("point", "cylindrical"), ("csys", "directions"), ("wcs", "orient"),
            ):
                panel = self.open(kind)
                with self.subTest(theme=theme, kind=kind, method="default"):
                    self.assert_footer(panel)
                    if kind == "plane":
                        self.assertEqual(panel.mode.currentData(), "inferred")
                        self.assert_references_fit(panel)
                        panel.mode.setCurrentIndex(panel.mode.findData("principal"))
                        self.pump()
                    if kind in ("plane", "csys", "point"):
                        self.assertEqual(panel.steps["parent"].box.currentText(), "Absolute CSYS")
                    self.assert_references_fit(panel)
                with self.subTest(theme=theme, kind=kind, method=alternate):
                    index = panel.mode.findData(alternate)
                    self.assertGreaterEqual(index, 0)
                    panel.mode.setCurrentIndex(index)
                    self.pump()
                    self.assert_references_fit(panel)
                self.click(panel.cancel)
                self.assertEqual(before, (self.d.state(), self.d.depth))
