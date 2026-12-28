"""Recheck that the dimensions leave Extend Sheet's next free edge pickable."""

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QStyle, QStyleOptionComboBox

from tests.surface_options.test_extend_sheet_picks import SheetBoundaries


def check(out, pointer, choose):
    app = QApplication.instance() or QApplication([])
    test = SheetBoundaries()
    test.setUpClass()
    test.setUp()
    layouts = []
    trials = []
    try:
        test.part()
        w = test.w
        host = test.host
        view = w.view
        scale = view.devicePixelRatioF()
        for language, theme in (("en", "light"), ("ja", "dark"), ("ja", "light"), ("en", "dark")):
            w.appearance.apply(language, theme)
            test.pump()
            w.select(test.owner)
            p = test.open("extend_sheet")
            tag = language + "-" + theme

            def pick(x, y):
                pointer(view, view.project((x, y, 0)).toPoint())

            for width in (376, 330):
                host.resize(width, 560)
                test.pump()
                view.fit()
                test.pump()
                rule = p.edge_rule
                style = QStyleOptionComboBox()
                rule.initStyleOption(style)
                rect = rule.style().subControlRect(QStyle.CC_ComboBox, style, QStyle.SC_ComboBoxEditField, rule)
                needed = max(rule.fontMetrics().horizontalAdvance(rule.itemText(i))
                             for i in range(rule.count())) + rule.iconSize().width() + 4
                assert rect.width() >= needed and not p.scroll.horizontalScrollBar().maximum()
                edit = p.dimensions.boxes["distance"][1]
                assert app.widgetAt(edit.mapToGlobal(edit.rect().center())) is edit
                for x in (0, 20):
                    pos = view.project((x, 7.4, 0)).toPoint()
                    assert app.widgetAt(view.mapToGlobal(pos)) is view, (tag, width, x)
                layouts.append(dict(setting=tag, width_px=host.width(), scale=scale, rule_width_px=rect.width(),
                                    minimum_rule_width_px=needed, distance_target=type(edit).__name__,
                                    left_and_right_target=type(view).__name__))
            test.area(p, 500)
            pick(0, 7.4)
            test.area(p, 250)
            last = p.change
            pick(10, 5)
            assert p.change is last
            assert host.grab().save(str(out / ("extend-" + tag + ".png")))
            pointer(p.edge_step.clear)
            pick(20, 7.4)
            test.area(p, 250)
            pointer(w.intent.result)
            edit = p.dimensions.boxes["distance"][1]
            pointer(edit)
            edit.selectAll()
            QTest.keyClicks(edit, "6")
            QTest.keyClick(edit, Qt.Key_Return)
            test.pump()
            test.area(p, 260)
            pointer(w.intent.result)
            pick(0, 7.4)
            test.area(p, 320)
            pointer(p.edge_step.clear)
            choose(p.edge_rule, "Outer edges of faces")
            pick(5, 5)
            test.area(p, 380)
            pointer(p.cancel)
            assert test.state() == test.before
            trials.append(dict(scale=scale, setting=tag, whole_mm2=500, single_mm2=250, edited_mm2=260,
                               both_mm2=320, perimeter_mm2=380, seam_unchanged=True, cancelled=True))
    finally:
        test.tearDown()
        test.doCleanups()
    return dict(layouts=layouts, trials=trials)
