"""Visible input steps and a contextual selection toolbar inside the graphics area."""
from PySide6.QtCore import QEvent, Qt, QSignalBlocker, QSize
from PySide6.QtWidgets import (
    QCheckBox, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QToolButton,
)
from ui.editor import combo
from .pick_controls import add_controls, recolor, show_options, TypeSelector
from .selection_art import decorate_rules, option_icon, refresh_artwork


class SelectRow(QFrame):
    def __init__(self, panel, field, title, activate, *, button=None):
        super().__init__()
        self.panel = panel
        self.key = field
        self.setObjectName("collector_" + field)
        self.title = title
        self.activate = activate
        line = QHBoxLayout(self)
        line.setContentsMargins(2, 0, 0, 0)
        line.setSpacing(1)
        self.indicator = QLabel()
        self.indicator.setAlignment(Qt.AlignCenter)
        self.indicator.setFixedWidth(15)
        line.addWidget(self.indicator)
        self.select = button or QPushButton(title)
        if button is None:
            self.select.clicked.connect(activate)
        self.select.setFocusPolicy(Qt.NoFocus)
        self.select.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.select.setAccessibleName(title)
        self.select.setStyleSheet("QPushButton {text-align:left; color:#1a2b34; background:transparent;"
                                  "border:0; padding:3px 2px; font-weight:500;}")
        line.addWidget(self.select, 1)
        self.count = QLabel()
        self.count.setMinimumWidth(24)
        self.count.setAlignment(Qt.AlignCenter)
        line.addWidget(self.count)
        self.details = QToolButton()
        self.details.setCheckable(True)
        self.details.setText("▸")
        self.details.setToolTip("Show individual selections")
        self.details.setAccessibleName("Show details for " + title)
        self.details.toggled.connect(self.expand)
        self.clear = QToolButton()
        self.clear.setText("×")
        self.clear.setAccessibleName("Clear " + title)
        self.clear.setToolTip("Clear this input")
        self.clear.clicked.connect(lambda: panel.collector.clear(field))
        for widget in (self.details, self.clear):
            widget.setFixedSize(22, 23)
            widget.setStyleSheet("QToolButton {padding:0; color:#0f3444; font-size:14px;}"
                                 "QToolButton:hover {background:#cce5ee;}")
            line.addWidget(widget)
        add_controls(self, line)
        self.update_step(False, 0)
        self.setToolTip("Select geometry in the graphics window. Shift-click to remove a pick.")

    def expand(self, show):
        self.details.setText("▾" if show else "▸")
        self.panel.show_field(self.key, show and not self.isHidden())

    def arm_row(self):
        if self.activate:
            self.activate()
        else:
            self.select.click()
        self.panel.window.intent.pointer.bind(self)

    def update_step(self, active, count, required=True):
        changed = self.select.property("keepContrast") != active
        for widget in (self.indicator,self.select,self.count,self.details,self.clear):
            widget.setProperty("keepContrast",active)
            if not hasattr(widget,"_normal_style"):
                widget._normal_style = getattr(widget,"_untinted",(widget.styleSheet(),))[0]
            css = widget._normal_style
            if active:
                css += widget.metaObject().className()+" {color:#162933;}"
            if widget.styleSheet() != css:
                widget.setStyleSheet(css)
        if changed and self.select.property("selectionArtwork"):
            refresh_artwork(self.select, self.panel.window.tabs.dark)
        self.indicator.setText("✓" if count else "✱" if required else "")
        self.indicator.setStyleSheet(
            "color:#007347; font-weight:700;" if count else "color:#a82d00;"
        )
        self.count.setText(f"({count})")
        self.clear.setEnabled(bool(count))
        self.setAccessibleName(self.title + " · " + str(count) + " selected")
        self.setProperty("collecting", active)
        recolor(self.target, active)
        pointer = self.panel.window.intent.pointer
        pointer.bind(self) if active else pointer.detach(self)
        bg, border = ("#ffda59", "#cc9d06") if active else ("#edf2f5", "#c5d0d6")
        css = "QFrame#" + self.objectName() + "{background:" + bg + ";border:1px solid " + border + ";}"
        if self.styleSheet() != css:
            self.setStyleSheet(css)


class IntentBar(QFrame):
    """One per viewport. The active panel provides only supported choices."""
    def __init__(self, window):
        super().__init__(window.view)
        self.window = window
        self.pointer = TypeSelector(window)
        self.target = None
        self.setObjectName("intentBar")
        self.setAccessibleName("Selection intent")
        self.setStyleSheet("""
            #intentBar {border:1px solid #92a6af; background:#f8fafb;}
            #intentBar QComboBox {border-radius:1px; font-size:12px; min-height:18px; padding:2px 17px 2px 4px;}
            #intentBar QToolButton {padding:1px 5px; border-radius:1px;}
            #intentBar QToolButton:checked {background:#ceedf7; border:1px solid #3291b2;}
            #intentBar QLabel {font-size:12px; color:#173444;}
        """)
        line = QHBoxLayout(self)
        line.setContentsMargins(4, 3, 4, 3)
        line.setSpacing(5)
        self.kind = QLabel()
        line.addWidget(self.kind)
        self.rule = combo([])
        self.rule.setMinimumWidth(190)
        self.rule.currentIndexChanged.connect(self.changed)
        self.rule.activated.connect(self.reselect)
        line.addWidget(self.rule)
        self.options = QToolButton()
        self.options.setAccessibleName("Selection Options")
        self.options.setToolTip("Selection Options…")
        self.options.clicked.connect(self.settings)
        line.addWidget(self.options)
        self.reverse = QToolButton()
        self.reverse.setCheckable(True)
        self.reverse.setToolTip("Reverse chain direction")
        self.reverse.setAccessibleName("Reverse chain direction")
        self.reverse.clicked.connect(self.flip)
        line.addWidget(self.reverse)
        self.total = QLabel("")
        self.total.setAlignment(Qt.AlignCenter)
        line.addWidget(self.total)
        self.back = QToolButton()
        self.back.setIconSize(QSize(16, 16))
        self.back.setToolTip("Remove the last pick in this input")
        self.back.setAccessibleName("Remove last pick")
        self.back.clicked.connect(lambda: self.target and self.target.remove_last())
        line.addWidget(self.back)
        self.result = QToolButton()
        self.result.setText("Show Result")
        self.result.setCheckable(True)
        self.result.setToolTip("Switch between source selections and the proposed geometry")
        self.result.toggled.connect(self.toggle)
        line.addWidget(self.result)
        self.setProperty("selectionArtwork", "panel")
        self.refresh_artwork(False)
        self.setFocusPolicy(Qt.NoFocus)
        self.hide()
        window.view.installEventFilter(self)

    def refresh_artwork(self, dark):
        for item, key in ((self.reverse, "reverse"), (self.back, "back"),
                          (self.options, "selection_options"),
                          (self.result, "input" if self.result.isChecked() else "result")):
            item.setIcon(option_icon(key, dark))

    def source_row(self):
        if not self.target:
            return None
        return getattr(self.target, "rows", {}).get(self.target.field)

    def settings(self):
        source = self.source_row()
        if source is not None:
            show_options(source, arm=False)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Resize:
            if self.isVisible():
                self.place()
            self.pointer.place()
        return super().eventFilter(obj, event)

    def place(self):
        view = self.parentWidget()
        # Prefer the full label. On a narrow viewport retain the icon, its
        # screen-reader name and the click target, and drop redundant text.
        width = view.width()
        self.kind.setVisible(width >= 525)
        self.total.setVisible(width >= 395 and bool(self.total.text()))
        self.result.setToolButtonStyle(Qt.ToolButtonTextBesideIcon if width >= 560
                                       else Qt.ToolButtonIconOnly)
        self.rule.setMinimumWidth(max(96, min(195, width-195)))
        self.adjustSize()
        room = view.width()-self.width()-8
        # Stay clear of a floating command window when it overlaps the scene.
        start = max(5, room//2)
        host = self.window.command_host
        if host.isFloating() and host.isVisible():
            edge = view.mapFromGlobal(host.frameGeometry().topRight()).x()+8
            if edge < view.width():
                start = max(start, edge)
        self.move(max(4, min(start, room)), 7)
        self.raise_()
        self.pointer.place()

    def bind(self, collector, title, choices, current, count, last, hint):
        self.target = collector
        mini = self.window.active_selection
        if mini.owner and (current!=mini.rule or not mini.current()):
            mini.dismiss()
        self.kind.setText(title)
        self.rule.setAccessibleName(title)
        with QSignalBlocker(self.rule):
            if (self.rule.property("selectionFamily") != collector.family or
                    [self.rule.itemData(i) for i in range(self.rule.count())] != [k for k, _ in choices]):
                self.rule.clear()
                for key, label in choices:
                    self.rule.addItem(label, key)
                decorate_rules(self.rule, self.window.tabs.dark, family=collector.family)
            self.rule.setCurrentIndex(self.rule.findData(current))
        self.rule.setToolTip(hint)
        self.options.setVisible(self.source_row() is not None)
        reverse = getattr(collector, "reversed", False)
        reversible = current == "Chain" or getattr(collector, "bounded", False)
        if collector.family == "section":
            hover = collector.panel.edge_hover
            reversible = current == "Loop" or (current in ("Connected", "Tangent", "Chain")
                                                and hover.bounded)
            reverse = hover.settings.get("reverse", False)
        self.reverse.setVisible(reversible)
        self.reverse.setChecked(reverse)
        self.total.setText(count)
        self.total.setToolTip(hint)
        self.back.setVisible(current not in ("region_pick", "region_toggle"))
        self.back.setEnabled(last)
        self.result.setVisible(collector.supports_review)
        self.result.setEnabled(bool(collector.panel.change))
        with QSignalBlocker(self.result):
            self.result.setChecked(collector.show_result)
        self.result.setText("Select Input" if collector.show_result else "Show Result")
        self.result.setAccessibleName(self.result.text())
        self.refresh_artwork(self.window.tabs.dark)
        self.show()
        self.place()

    def detach(self, panel):
        if self.pointer.source and self.pointer.source.panel is panel:
            self.pointer.detach()
        if self.target and self.target.panel is panel:
            self.window.active_selection.dismiss()
            self.target = None
            self.hide()
            self.window.view.selection_marks = ()

    def flip(self):
        if self.target:
            self.target.flip()

    def changed(self):
        if self.target and self.rule.currentData() is not None:
            self.target.choose_rule(self.rule.currentData())

    def reselect(self, index):
        # Qt does not emit currentIndexChanged when the same row is picked.
        if (self.target and self.target.family=="section"
                and self.rule.itemData(index)=="region_pick"
                and not self.target.panel.region_picker.running):
            self.target.choose_rule("region_pick")

    def toggle(self, value):
        if self.target:
            self.target.preview(value)
