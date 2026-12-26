"""Shared resource width and navigator columns, kept outside of the part file."""

import json

from PySide6.QtCore import QEvent, QIODevice, QObject, QSaveFile, Qt
from PySide6.QtGui import QPainter, QPalette
from PySide6.QtWidgets import QHeaderView, QMenu, QStackedWidget, QWidget

from .favorites import profile_path


NAVIGATOR_JA = {
    "Ctrl+click a time stamp to make that feature current":"タイムスタンプを Ctrl+クリックして現在のフィーチャに設定",
    "Ctrl+click to make this feature current":"Ctrl+クリックして現在のフィーチャに設定",
    "Show Sketch":"スケッチを表示", "Show Sketches":"親スケッチを表示",
    "Show the containing feature group first":"先に親のフィーチャグループを表示してください",
    "End isolation before showing this sketch":"このスケッチを表示する前に分離表示を終了してください",
    "Show the sketch layer first":"先にスケッチのレイヤを表示してください",
    "Show the parent component and its layer first":"先に親コンポーネントとそのレイヤを表示してください",
    "Finish the current command before changing sketch visibility":"スケッチの表示を切り替える前に現在のコマンドを終了してください",
    "Finish the current command before changing model history":"履歴を変更する前に現在のコマンドを終了してください",
    "Group by Constraints":"拘束別にグループ化",
    "Group by Constraint Status":"拘束ステータス別にグループ化",
    "Group by Inherited":"継承の有無でグループ化",
    "Group by Components":"構成部品別にグループ化",
    "Group by Component Status":"構成部品のステータス別にグループ化",
    "Group by Component Level":"構成部品の階層別にグループ化",
    "Constraint Status":"拘束ステータス", "Constraint Type":"拘束タイプ",
    "Filter constraints or components":"拘束または構成部品を絞り込み",
    "All Types":"すべてのタイプ", "All":"すべて", "Active":"アクティブ",
    "Inactive":"非アクティブ", "Redundant":"冗長", "Suppressed":"抑制中",
    "Direction to Fixed":"固定ジオメトリへの方向", "Loaded":"ロード済み",
    "Alerts":"警告", "Layer":"レイヤ", "Value":"値", "Second Value":"第2の値",
    "Driven":"被駆動", "Lower Limit":"下限", "Upper Limit":"上限",
    "Second Lower Limit":"第2の下限", "Second Upper Limit":"第2の上限",
    "User Defined Name":"ユーザー定義名", "Expand All":"すべて展開",
    "Collapse All":"すべて折りたたむ", "Immediate Children":"直下の構成部品",
    "Toward Fixed Geometry":"固定ジオメトリに向かう", "Away from Fixed Geometry":"固定ジオメトリから離れる",
    "No Fixed Geometry":"固定ジオメトリなし", "Unloaded Geometry":"未ロードのジオメトリ",
    "Owning Assembly":"拘束を所有するアセンブリ", "Work Part":"ワークパート",
    "Error":"エラー", "Warning":"警告", "Info":"情報", "Solved":"解決済み",
    "Fixed":"固定", "Driver":"駆動側", "Loop":"ループ",
    "Unconstrained":"拘束なし", "Fully Constrained":"完全拘束", "Partially Constrained":"部分拘束",
    "Constraints Suppressed":"すべての拘束を抑制中", "Suppressed Component":"抑制中の構成部品",
    "Make Parent Work Part":"親をワークパートに設定",
    "Select a constraint to locate its references.":"拘束を選択して参照位置を表示します。",
    "No constraints match this selection.":"選択条件に一致する拘束はありません。",
    "Right-click to choose navigator columns":"右クリックで表示する列を選択します",
}


def suppression_cell(item, column, record):
    # Draw a native checkbox. The model transaction owns the state, including
    # cancellation, dependency checks and expression-controlled suppression.
    item.setFlags(item.flags() & ~Qt.ItemIsUserCheckable)
    if "before_rollback" in record:
        state = "Rolled Back"
        hint = "Roll forward before changing suppression"
    elif "before_group" in record or "before_parent" in record:
        state = "Suppressed"
        hint = "Unsuppress the parent or containing group first"
    else:
        off = record.get("suppressed",False)
        state = "Suppressed" if off else "Active"
        hint = "Unsuppress" if off else "Suppress"
        item.setCheckState(column,Qt.Checked if off else Qt.Unchecked)
    item.setToolTip(column,hint)
    return state


class NavigatorPreferences:
    def __init__(self, window):
        self.window = window
        self.path = profile_path().with_name("navigators.json")
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.data = data if isinstance(data, dict) else {}
        except (ValueError, OSError):
            self.data = {}

    def get(self, key, default):
        value = self.data.get(key)
        return value if type(value) is type(default) else default

    def put(self, key, value):
        if self.data.get(key) == value:
            return
        self.data[key] = value
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            payload = json.dumps(self.data).encode()
            file = QSaveFile(str(self.path))
            if not file.open(QIODevice.WriteOnly) or file.write(payload) != len(payload) or not file.commit():
                raise OSError(file.errorString())
        except OSError as exc:
            self.window.prompt.setText("Could not save navigator settings · " + str(exc))


class NavigatorColumns(QObject):
    """A primary name and optional columns. Stable English keys survive language changes."""

    def __init__(self, w, tree, key, columns, extra=None):
        super().__init__(tree)
        self.w, self.tree, self.key = w, tree, key
        self.columns, self.extra = columns, extra
        self.default = [title for title, _, visible in columns if visible]
        tree.setHeaderHidden(False)
        tree.setHeaderLabels([name for name, _, _ in columns])
        tree.setExpandsOnDoubleClick(False)
        header = tree.header()
        header.setStretchLastSection(False)
        header.setMinimumSectionSize(31)
        header.setSectionsMovable(False)
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        header.sectionResized.connect(self.fit_name)
        header.setContextMenuPolicy(Qt.CustomContextMenu)
        header.customContextMenuRequested.connect(self.popup)
        header.viewport().installEventFilter(self)
        self.body = tree.viewport()
        self.body.installEventFilter(self)
        header.setToolTip("Right-click to choose navigator columns")
        self.apply(w.nav_settings.get(key, self.default))

    def eventFilter(self, obj, event):
        if obj is self.body:
            if event.type() == QEvent.Resize:
                self.fit_name()
        elif event.type() == QEvent.MouseButtonPress and event.button() == Qt.RightButton:
            self.popup(event.position().toPoint())
            return True
        return False

    def fit_name(self, changed=-1, *_):
        # Let the optional columns scroll horizontally before the tree label
        # collapses into an indentation marker on a narrow sidebar.
        if changed==0:
            return
        tree = self.tree
        optional = sum(tree.columnWidth(i) for i in range(1,len(self.columns)))
        tree.setColumnWidth(0,max(137,tree.viewport().width()-optional))

    def apply(self, visible):
        tree = self.tree
        for i, (name, width, _) in enumerate(self.columns):
            if i:
                tree.header().setSectionResizeMode(i, QHeaderView.Interactive)
                tree.setColumnWidth(i, max(width, tree.fontMetrics().horizontalAdvance(name) + 12))
                tree.headerItem().setTextAlignment(i, Qt.AlignCenter)
                tree.setColumnHidden(i, name not in visible)
        self.fit_name()

    def toggle(self, i, visible):
        self.tree.setColumnHidden(i, not visible)
        self.fit_name()
        self.save()

    def save(self):
        visible = [name for i, (name, *_) in enumerate(self.columns) if not self.tree.isColumnHidden(i)]
        self.w.nav_settings.put(self.key, visible)

    def reset(self):
        self.apply(self.default)
        self.save()

    def popup(self, pos):
        menu = self.w.popup = QMenu(self.tree)
        menu.setAttribute(Qt.WA_DeleteOnClose)
        if self.extra:
            self.extra(menu)
        menu.addSection("Columns")
        for i, (name, *_) in enumerate(self.columns):
            action = menu.addAction(name)
            action.setCheckable(True)
            action.setChecked(not self.tree.isColumnHidden(i))
            action.setEnabled(i != 0)
            action.toggled.connect(lambda on, i=i: self.toggle(i, on))
        menu.addSeparator()
        menu.addAction("Reset Columns", self.reset)
        menu.addAction("Reset Navigator Width", self.w.resources.stack.reset)
        menu.popup(self.tree.header().mapToGlobal(pos))


class _WidthHandle(QWidget):
    def __init__(self, stack):
        super().__init__(stack)
        self.stack = stack
        self.start = None
        self.setAccessibleName("Resize navigator")
        self.setToolTip("Drag to resize. Double-click to reset. Use left or right arrow keys for fine adjustment.")
        self.setCursor(Qt.SplitHCursor)
        self.setFocusPolicy(Qt.StrongFocus)

    def paintEvent(self, event):
        painter = QPainter(self)
        color = QPalette.Highlight if self.underMouse() or self.hasFocus() else QPalette.Mid
        painter.fillRect(self.rect(), self.palette().color(color))
        painter.setPen(self.palette().color(QPalette.WindowText))
        for offset in range(-12, 13, 4):
            y = self.height() // 2 + offset
            painter.drawLine(2, y, self.width() - 3, y)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.start = event.globalPosition().x() - self.stack.width()

    def mouseMoveEvent(self, event):
        if self.start is not None:
            self.stack.adjust_width(round(event.globalPosition().x() - self.start))

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.start is not None:
            self.mouseMoveEvent(event)
            self.start = None
            self.stack.remember()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.start = None
            self.stack.reset()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Left, Qt.Key_Right):
            self.stack.adjust_width(self.stack.width() + (8 if event.key() == Qt.Key_Right else -8))
            self.stack.remember()
        else:
            super().keyPressEvent(event)


class NavigatorStack(QStackedWidget):
    """The same accessible drag handle works when pinned or floating over the view."""

    DEFAULT = 374
    MINIMUM = 208
    GRIP = 7

    def __init__(self, w):
        super().__init__()
        self.w = w
        self.setContentsMargins(0, 0, self.GRIP, 0)
        self.handle = _WidthHandle(self)
        self.preferred = w.nav_settings.get("width", self.DEFAULT)
        self.adjust_width(self.preferred)
        w.installEventFilter(self)

    def add_page(self, widget):
        widget.setMinimumWidth(0)
        widget.setMaximumWidth(16777215)
        self.addWidget(widget)

    def adjust_width(self, value):
        # Reserve space for the graphics area even on a smaller monitor.
        self.setFixedWidth(max(self.MINIMUM, min(value, self.w.width() - 430)))

    def remember(self):
        self.preferred = self.width()
        self.w.nav_settings.put("width", self.preferred)

    def reset(self):
        self.adjust_width(self.DEFAULT)
        self.remember()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Resize and self.handle.start is None:
            self.adjust_width(self.preferred)
        return False

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.handle.setGeometry(self.width() - self.GRIP, 0, self.GRIP, self.height())
        self.handle.raise_()
