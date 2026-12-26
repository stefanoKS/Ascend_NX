"""Visible input steps and a contextual selection toolbar inside the graphics area."""
from PySide6.QtCore import QEvent, QPoint, QRect, Qt, QSignalBlocker, QSize
from PySide6.QtWidgets import (
    QBoxLayout, QCheckBox, QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QToolButton,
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
        self.actions = QHBoxLayout()
        self.actions.setSpacing(5)
        line.addLayout(self.actions)
        self.options = QToolButton()
        self.options.setAccessibleName("Selection Options")
        self.options.setToolTip("Selection Options…")
        self.options.clicked.connect(self.settings)
        self.actions.addWidget(self.options)
        self.reverse = QToolButton()
        self.reverse.setCheckable(True)
        self.reverse.setToolTip("Reverse chain direction")
        self.reverse.setAccessibleName("Reverse chain direction")
        self.reverse.clicked.connect(self.flip)
        self.actions.addWidget(self.reverse)
        self.total = QLabel("")
        self.total.setAlignment(Qt.AlignCenter)
        self.actions.addWidget(self.total)
        self.back = QToolButton()
        self.back.setIconSize(QSize(16, 16))
        self.back.setToolTip("Remove the last pick in this input")
        self.back.setAccessibleName("Remove last pick")
        self.back.clicked.connect(lambda: self.target and self.target.remove_last())
        self.actions.addWidget(self.back)
        self.result = QToolButton()
        self.result.setText("Show Result")
        self.result.setCheckable(True)
        self.result.setToolTip("Switch between source selections and the proposed geometry")
        self.result.toggled.connect(self.toggle)
        self.actions.addWidget(self.result)
        self.setProperty("selectionArtwork", "panel")
        self.refresh_artwork(False)
        self.setFocusPolicy(Qt.NoFocus)
        self.hide()
        window.view.installEventFilter(self)
        window.command_host.installEventFilter(self)
        window.installEventFilter(self)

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
        if event.type() in (QEvent.Resize, QEvent.Move, QEvent.Show, QEvent.Hide):
            if not self.isHidden() or not self.pointer.isHidden():
                self.place()
        return super().eventFilter(obj, event)

    def available_strip(self):
        """Keep the entire pick group in one unobstructed part of the graphics area."""
        view = self.parentWidget()
        area = view.rect().adjusted(6, 7, -6, -6)
        host = self.window.command_host
        if not host.isFloating() or not host.isVisible():
            return area
        frame = host.frameGeometry()
        frame.moveTopLeft(view.mapFromGlobal(frame.topLeft()))
        frame.adjust(-6, -5, 6, 5)
        if not frame.intersects(area) or frame.top() >= area.y() + 38:
            return area
        left, right = QRect(area), QRect(area)
        left.setRight(frame.left()-1)
        right.setLeft(frame.right()+1)
        side = max((left, right), key=QRect.width)
        if side.width() < 175 and area.bottom()-frame.bottom() >= 42:
            area.setTop(frame.bottom()+1)
            return area
        return side if side.width() > 0 else area

    def place(self):
        if self.isHidden():
            self.pointer.place()
            return
        area = self.available_strip()
        gap = 0 if self.pointer.isHidden() else self.pointer.width()+3
        # When even the compact row will not fit, stack its controls beside
        # the dialog. Keep their text alternatives and the rule itself.
        width = area.width() - gap
        stacked = width < 295
        if stacked:
            width = area.width()
        self.layout().setDirection(QBoxLayout.TopToBottom if stacked else QBoxLayout.LeftToRight)
        self.actions.setDirection(QBoxLayout.TopToBottom if width < 156 else QBoxLayout.LeftToRight)
        self.kind.setVisible(not stacked and width >= 500)
        self.total.setVisible(not stacked and width >= 385 and bool(self.total.text()))
        self.result.setToolButtonStyle(Qt.ToolButtonTextBesideIcon if not stacked and width >= 505
                                       else Qt.ToolButtonIconOnly)
        self.rule.setFixedWidth(195)
        layout = self.layout()
        # The host can move without a viewport resize. Recompute the nested
        # action row now, before measuring its newly icon-only buttons.
        self.actions.invalidate()
        layout.invalidate()
        layout.activate()
        for label in (self.kind, self.total):
            if layout.sizeHint().width() > width:
                label.hide()
                self.actions.invalidate()
                layout.invalidate()
                layout.activate()
        excess = layout.sizeHint().width()-width
        if excess > 0:
            self.rule.setFixedWidth(max(48, 195-excess))
        layout.activate()
        self.resize(layout.sizeHint())
        lead = gap if not stacked else 0
        group = self.width() + lead
        x = max(area.left(), min((self.parentWidget().width()-group)//2, area.right()+1-group))
        self.move(x+lead, area.y()+(self.pointer.height()+3 if stacked and gap else 0))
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
