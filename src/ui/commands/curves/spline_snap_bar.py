"""Snap Point choices shared by the Studio Spline row and graphics view."""

from functools import lru_cache

from PySide6.QtCore import QPoint, QSize, Qt
from PySide6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QLabel, QMenu, QToolButton

from ui.selection.intent_bar import SelectRow
from ui.selection.pick_controls import current, show_options
from ui.selection.selection_art import decorate_button, filter_icon, option_icon, rule_icon
from ui.style import render_svg
from ui.tool_icons import svg_layers
from ui.viewport.glyphs import line, oval, points, wire


MODES = {"infer": "Inferred", "point": "Existing Point", "center": "Arc Center",
         "end": "End Point", "mid": "Mid Point", "quadrant": "Quadrant",
         "intersection": "Intersection", "curve": "Point on Curve",
         "free": "Cursor Location"}
ART = {
    "center": (wire(oval(16,16,12)), line("M16 6V26M6 16H26"), points((16,16), r=4)),
    "end": (wire("M4 26L26 6"), points((26,6),r=5)),
    "mid": (wire("M3 25L29 7"), line("M3 20L8 28M24 4L29 12"), points((16,16),r=4.6)),
    "quadrant": (wire(oval(16,16,11)), points((5,16),(16,5),(27,16),(16,27),r=3.1)),
    "intersection": (wire("M4 4L28 28M4 28L28 4"), points((16,16),r=4.4)),
    "curve": (wire("M2 28Q12 0 30 10"), points((13,11),r=4.6)),
    "free": (line("M3 16H11M21 16H29M16 3V11M16 21V29"), points((16,16),r=3)),
}


@lru_cache(maxsize=14)
def snap_icon(mode, dark):
    if mode == "infer":
        return rule_icon("Infer", dark)
    if mode == "point":
        return filter_icon("point", dark)
    return render_svg(svg_layers(ART[mode], dark), "snap/" + mode)


def drawing(p):
    inputs = getattr(p, "input_rows", None)
    return (current(p) and p.add_points.isChecked() and not p.spline_pick
            and not (inputs and inputs.current()))


def point_step(p, table):
    def activate():
        if not current(p):
            return
        continuing = drawing(p) or p.grips.bar.reference_filter is not None
        p.spline_pick = ""
        p.active = "points"
        if getattr(p, "input_rows", None):
            p.input_rows.update()
        p.add_points.setChecked(True)
        if not continuing:
            p.window.filters.restore(getattr(p, "starting_types", None))
        p.grips.bar.sync()
        p.window.prompt.setText(p.window.tabs.caption(MODES[p.grips.bar.mode]))

    step = SelectRow(p, "points", "Specify Points", activate, button=p.add_points)
    step.more.setToolTip("Snap Point and Selection Options")
    step.setToolTip("Pick a point in the view. Use the arrow to edit the coordinates.")
    step.details.toggled.disconnect()
    step.details.setChecked(True)
    step.details.toggled.connect(lambda shown: p.form.setRowVisible(table, shown))
    step.clear.clicked.disconnect()
    step.clear.clicked.connect(lambda: p.spline_tools["clear"].click() if current(p) else None)
    step.more.clicked.disconnect()
    step.more.clicked.connect(lambda: p.grips.bar.options(step.more))
    step.target.customContextMenuRequested.disconnect()
    step.target.customContextMenuRequested.connect(lambda _: p.grips.bar.options(step.target))
    p.form.insertRow(2, step)
    return step


class SnapBar(QFrame):
    def __init__(self, p):
        super().__init__(p.window.view)
        self.panel = p
        self.mode = "infer"
        self.reference_filter = None
        self.theme = None
        self.setObjectName("splineSnapBar")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 2, 3, 2)
        layout.setSpacing(2)
        self.label = QLabel()
        layout.addWidget(self.label)
        self.group = QButtonGroup(self)
        self.buttons = {}
        for mode in MODES:
            button = QToolButton()
            button.setObjectName("spline_snap_" + mode)
            button.setFixedSize(25, 24)
            button.setIconSize(QSize(19, 19))
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(lambda checked, key=mode: self.choose(key))
            self.group.addButton(button)
            layout.addWidget(button)
            self.buttons[mode] = button
        self.buttons["infer"].setChecked(True)
        self.hide()

    def sync(self, *, temporary=None):
        p = self.panel
        if not current(p):
            self.hide()
            return
        filters = p.window.filters
        if temporary is not None:
            # A reference row borrows the filter. Save the user's point types
            # once, even if they arm Frame twice or switch to another row.
            saved = self.reference_filter
            prior = saved[0] if saved and filters.rules == saved[1] else filters.snapshot()
            self.reference_filter = prior, temporary
            return
        caption = p.window.tabs.caption
        active = drawing(p)
        if self.reference_filter and not p.input_rows.current():
            prior, borrowed = self.reference_filter
            self.reference_filter = None
            if filters.rules == borrowed:
                filters.restore(prior)
            if active:
                p.window.prompt.setText(caption(MODES[self.mode]))
        poles = p.value("method") == "By poles"
        title = caption("Specify Poles" if poles else "Specify Points")
        step = p.point_step
        group = p.form.section_heading(step)
        if group:
            heading = caption("Pole Location" if poles else "Point Location")
            group.setText(heading)
            group.setAccessibleName(heading)
        p.form.set_section_visible(p.fields["start_condition"], not poles and not p.value("closed"))
        mark = "pole_spline" if poles else "spline_place"
        if step.select.property("artKey") != mark:
            decorate_button(step.select, mark, p.window.tabs.dark)
        step.title = title
        step.select.setText(title)
        step.select.setAccessibleName(title)
        step.details.setText("▾" if step.details.isChecked() else "▸")
        step.update_step(active, p.fields["points"].rowCount())
        self.setVisible(active)
        if not active:
            p.grips.clear_hint()
            return
        theme = (p.window.tabs.dark, p.window.appearance.language)
        if self.theme != theme:
            self.theme = theme
            dark = theme[0]
            paper, ink, border, checked = (("#263b49","#e0edf7","#728ca1","#206580")
                                          if dark else ("#f5f8fb","#183b4e","#91a9bb","#c6e7f6"))
            self.setStyleSheet(
                "QFrame#splineSnapBar {background:"+paper+";border:1px solid "+border+";}"
                "QFrame#splineSnapBar QLabel {background:transparent;color:"+ink+";border:0;}"
                "QToolButton {border:1px solid transparent; background:transparent;padding:1px;}"
                "QToolButton:checked, QToolButton:hover, QToolButton:focus {"
                "border-color:"+border+";background:"+checked+";}")
            self.label.setText(caption("Snap Point"))
            for key, button in self.buttons.items():
                button.setIcon(snap_icon(key, dark))
                button.setAccessibleName(caption(MODES[key]))
                button.setToolTip(caption(MODES[key]) + "   ·   " + caption("Alt for free placement"))
        self.place()
        self.raise_()

    def place(self):
        if self.isHidden():
            return
        bar = self.panel.window.intent
        area = bar.available_strip()
        self.label.setVisible(area.width() >= 395)
        compact = area.width() < 255
        for key, button in self.buttons.items():
            button.setVisible(not compact or key in ("infer", "center", "end", "mid", "curve", self.mode))
        self.adjustSize()
        x, y = area.center().x() - self.width()//2, area.top()
        if bar.pointer.isVisible():
            box = bar.pointer.geometry()
            if box.right()+5+self.width() <= area.right():
                x = box.right()+5
            else:
                y = box.bottom()+4
        self.move(max(area.left(), x), y)

    def choose(self, key):
        if not current(self.panel):
            return
        self.mode = key
        self.buttons[key].setChecked(True)
        self.panel.grips.clear_hint()
        self.panel.point_step.activate()

    def options(self, source):
        p = self.panel
        if not current(p):
            return
        menu = QMenu(source)
        menu.setObjectName("spline_snap_choices")
        menu.setAttribute(Qt.WA_DeleteOnClose)
        caption = p.window.tabs.caption
        epoch = (p.epoch, p.active, self.mode, p.fields["points"].records())
        def valid():
            return current(p) and epoch == (p.epoch, p.active, self.mode, p.fields["points"].records())
        for key, text in MODES.items():
            action = menu.addAction(snap_icon(key, p.window.tabs.dark), caption(text))
            action.setObjectName("snap_" + key)
            action.setCheckable(True)
            action.setChecked(key == self.mode)
            action.triggered.connect(lambda checked, name=key: self.choose(name) if valid() else None)
        menu.addSeparator()
        follow = menu.addAction(caption("Associative"))
        follow.setCheckable(True)
        follow.setChecked(p.value("snap_associative"))
        follow.triggered.connect(lambda yes: p.set_value("snap_associative", yes) if valid() else None)
        options = menu.addAction(option_icon("selection_options", p.window.tabs.dark),
                                 caption("Selection Options…"))
        options.setObjectName("snap_selection_options")
        options.triggered.connect(lambda: show_options(p.point_step) if valid() else None)
        menu.popup(source.mapToGlobal(QPoint(0, source.height())))
