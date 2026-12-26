"""Edit an existing named value from a feature callout in the same preview."""

from PySide6.QtCore import QEvent, Qt, QSignalBlocker
from PySide6.QtWidgets import QFrame, QGridLayout, QLabel, QLineEdit, QToolButton

from core.library_graph import DependencyGraph
from .callout_controls import step, ACCEPT
from ui.editor import label, button, row


class SharedFormula(QFrame):
    def __init__(self, owner):
        view = owner.panel.window.view
        super().__init__(view)
        self.owner = owner
        self.view = view
        self.anchor = None
        self.hide()
        self.setObjectName("sharedFormula")
        self.setStyleSheet("""
            #sharedFormula { background:#fbfeff; border:1px solid #187e83; border-radius:6px; }
            #sharedFormula QLabel { font-size:12px; color:#244966; }
            #sharedFormula QLineEdit { font-size:13px; min-height:21px; padding:2px 5px; }
            #sharedFormula QToolButton { font-size:15px; min-width:24px; min-height:22px; background:#e5f4f4; color:#085d61; border-radius:4px; }
            #sharedFormula QToolButton:hover { background:#bcdfdf; }
        """)
        grid = QGridLayout(self)
        grid.setContentsMargins(9, 7, 9, 7)
        grid.setVerticalSpacing(5)
        grid.setHorizontalSpacing(5)
        self.title = QLabel()
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.title.setStyleSheet("font-weight:600")
        self.formula = QLineEdit()
        self.formula.setObjectName("sharedFormulaValue")
        self.formula.setAccessibleName("Formula for all uses")
        self.formula.textChanged.connect(self.changed)
        self.formula.installEventFilter(self)
        self.impact = QLabel()
        self.impact.setTextFormat(Qt.TextFormat.PlainText)
        self.impact.setWordWrap(True)
        self.keep = QToolButton()
        self.keep.setText("✓")
        self.keep.setToolTip("Keep in preview · Enter")
        self.keep.clicked.connect(self.accept)
        self.revert = QToolButton()
        self.revert.setText("×")
        self.revert.setToolTip("Restore previous formula · Esc")
        self.revert.clicked.connect(self.discard)
        grid.addWidget(self.title, 0, 0, 1, 3)
        grid.addWidget(self.formula, 1, 0)
        grid.addWidget(self.keep, 1, 1)
        grid.addWidget(self.revert, 1, 2)
        grid.addWidget(self.impact, 2, 0, 1, 3)
        self.setFixedWidth(302)

    def begin(self, name, anchor, description):
        self.anchor = anchor
        self.name = name
        self.prior = self.owner.pending.get(name)
        value = self.prior if self.prior is not None else str(self.owner.saved[name][1])
        self.title.setText(
            "All uses  ·  " + self.fontMetrics().elidedText(name, Qt.TextElideMode.ElideRight, 202)
        )
        self.title.setToolTip(name)
        self.impact.setText(description[:176] + ("…" if len(description) > 176 else ""))
        self.impact.setToolTip(description)
        with QSignalBlocker(self.formula):
            self.formula.setText(value)
        self.keep.setEnabled(self.owner.panel.ok.isEnabled())
        self.setFixedWidth(max(160, min(302, self.view.width() - 12)))
        self.show()
        self.adjustSize()
        self.place()
        self.raise_()
        self.formula.setFocus()
        self.formula.selectAll()

    def place(self):
        if self.isHidden():
            return
        v = self.view
        w, h = self.width(), self.height()
        x, y = (v.width() - w) // 2, 48
        if self.anchor is not None and self.anchor.isVisible():
            rect = self.anchor.geometry()
            x = rect.center().x() - w // 2
            y = rect.bottom() + 6
            if y + h + 8 > v.height():
                y = rect.top() - h - 6
        self.move(max(5, min(v.width() - w - 5, x)), max(5, min(v.height() - h - 5, y)))

    def eventFilter(self, obj, event):
        if obj is self.formula and event.type() in (
            QEvent.Type.KeyPress,
            QEvent.Type.ShortcutOverride,
        ):
            key = event.key()
            if key in (*ACCEPT, Qt.Key.Key_Escape, Qt.Key.Key_Up, Qt.Key.Key_Down):
                event.accept()
                if event.type() == QEvent.Type.KeyPress:
                    if key == Qt.Key.Key_Escape:
                        self.discard()
                    elif key in ACCEPT:
                        self.accept()
                    else:
                        val = step(obj.text(), 1 if key == Qt.Key.Key_Up else -1, event.modifiers())
                        if val is not None:
                            obj.setText(val)
                            obj.selectAll()
                return True
        return super().eventFilter(obj, event)

    def changed(self, text):
        self.owner.set(self.name, text.strip())
        ready = self.owner.panel.ok.isEnabled()
        self.keep.setEnabled(ready)
        self.formula.setStyleSheet("" if ready else "border:1px solid #b65122;background:#fff4e8")
        self.place()

    def accept(self):
        if self.owner.panel.ok.isEnabled():
            self.hide()
            self.view.setFocus()
        else:
            self.formula.selectAll()
            self.formula.setFocus()

    def discard(self):
        self.hide()
        self.owner.set(self.name, self.prior)
        self.view.setFocus()


class LinkedValues:
    """The user explicitly opts into a project-wide value change. No silent relinking."""

    def __init__(self, panel):
        self.panel = panel
        self.saved = panel.d.meta["parameters"]
        self.pending = {}
        self.notice = label("")
        self.notice.setTextFormat(Qt.TextFormat.PlainText)
        self.banner = row(self.notice, button("Reset", self.clear))
        self.banner.setVisible(False)
        panel.layout_main.insertWidget(2, self.banner)
        self.popup = None

    def can_edit(self, name, kind):
        return name in self.saved and self.saved[name][0] == kind

    def open(self, name, anchor=None):
        if self.popup and not self.popup.isHidden() and not self.panel.ok.isEnabled():
            self.popup.formula.setFocus()
            return
        if name not in self.saved:
            return
        if self.popup is None:
            self.popup = SharedFormula(self)
        graph = DependencyGraph(self.panel.d)
        uses = graph.trace("=" + name, "Downstream")
        names = list(dict.fromkeys(r["name"] for r in uses))
        paths = {}
        for entry in uses:
            pid = graph.owners.get(entry["id"])
            if pid and pid in self.panel.d.model.parts:
                for path in self.panel.d.model.uses(pid):
                    if path:
                        paths[path] = self.panel.d.model.label(path)
        description = "Used by " + ", ".join(names) if names else "Shared project expression"
        if paths:
            description += "\nOccurrences   " + ", ".join(paths.values())
        self.popup.begin(name, anchor, description)

    def parameters(self):
        values = self.saved.copy()
        for name, formula in self.pending.items():
            values[name] = [self.saved[name][0], formula]
        return values

    def set(self, name, formula):
        if formula is None or formula == str(self.saved[name][1]):
            self.pending.pop(name, None)
        else:
            self.pending[name] = formula
        self.refresh()

    def refresh(self):
        text = ", ".join(self.pending)
        self.notice.setText(
            "Shared edits   "
            + self.notice.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, 130)
        )
        self.notice.setToolTip("Apply or OK changes all uses of " + text)
        self.banner.setVisible(bool(self.pending))
        self.panel.input_changed()

    def clear(self):
        if self.popup:
            self.popup.hide()
        self.pending.clear()
        self.refresh()

    def committed(self):
        self.pending.clear()
        self.saved = self.panel.d.meta["parameters"]
        self.banner.hide()
        if self.popup:
            self.popup.hide()

    def close(self):
        if self.popup:
            self.popup.hide()
            self.popup.deleteLater()
            self.popup = None
