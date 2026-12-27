"""In-view controls and a display-only sketch grid in the support plane."""

from math import floor, log10

from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import QLabel, QToolButton

from core.grid import DEFAULTS
from core.units import UNITS
from ui.style import icon
from ui.viewport.grid import draw_grid
from .geometry import intersect
from .live import CanvasBar
from .menus import constraints_menu


class SketchMode(CanvasBar):
    """Keep session controls reachable even when the floating parameters are hidden."""

    def __init__(self, task):
        super().__init__(task)
        self.setAccessibleName("Sketch mode")
        self.setObjectName("sketchMode")
        self.setStyleSheet("""
            #sketchMode {background:#07596b; border:1px solid #307c89; border-radius:4px}
            #sketchMode QLabel {color:#ffffff; background:transparent; font-weight:600}
            #sketchMode QToolButton {color:#ffffff; background:transparent;
                                      padding:3px; border:1px solid transparent}
            #sketchMode QToolButton:checked {background:#124352; border-color:#a8eeef}
            #sketchMode QToolButton:hover {background:#267587; border-color:#a8eeef}
            #sketchMode QToolButton:disabled {color:#b1c8ce}
        """)
        self.name = QLabel("Sketch")
        self.name.setToolTip(task.target.text())
        self.row.addWidget(self.name)
        self.shared = None
        if "\n" in task.target.text():
            self.shared = QLabel(task.target.text())
            self.shared.setTextFormat(Qt.TextFormat.PlainText)
            self.shared.setWordWrap(True)
            self.shared.setStyleSheet("background:#fff1cf; color:#734300; padding:3px")
            self.stack.insertWidget(0, self.shared)

        def tool(key, name, action=None):
            control = QToolButton()
            control.setObjectName("mode_" + key)
            control.setText(name)
            control.setIcon(icon(key, light=True))
            control.setToolTip(name)
            control.setAccessibleName(name)
            control.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            if action:
                control.clicked.connect(action)
            self.row.addWidget(control)
            return control

        self.panel = tool("sketch", "Sketch parameters", self.toggle_panel)
        self.constraints = tool("sketch_constraints", "Constraints")
        self.constraints.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.constraints.setMenu(constraints_menu(task.window, self.constraints))
        self.grid = tool("sketch_grid", "Sketch grid", lambda: task.tool("sketch_grid"))
        self.grid.setCheckable(True)
        self.grid.setChecked(task.show_grid)
        from ui.selection.selection_art import rule_icon
        self.snap = tool("snap_view", "Snap")
        self.infer = tool("infer", "Infer")
        self.infer.setIcon(rule_icon("Infer", True))
        for control, source in ((self.snap, task.snap), (self.infer, task.infer)):
            control.setCheckable(True)
            control.setChecked(source.isChecked())
            control.setToolTip(source.toolTip())
            control.toggled.connect(source.setChecked)
            source.toggled.connect(control.setChecked)
        self.open_path = tool("polyline", "End open", task.open_path.click)
        self.close_path = tool("circle", "Close loop", task.close_path.click)
        for button in (self.open_path, self.close_path):
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.finish = tool("finish_sketch", "Finish Sketch", task.ok.click)
        self.finish_shortcut = QShortcut("Ctrl+Q", self)
        self.finish_shortcut.activated.connect(self.finish.click)
        self.finish.setToolTip("Finish Sketch (Ctrl+Q)")
        self.cancel = tool("cancel_sketch", "Cancel Sketch", task.cancel.click)
        self.finish.setEnabled(task.ok.isEnabled())
        task.ok.installEventFilter(self)
        self.show()
        self.update_path()

    def groups(self):
        return ((self.name, self.panel, self.constraints), (self.grid, self.snap, self.infer),
                (self.open_path, self.close_path), (self.finish, self.cancel))

    def update_path(self):
        t = self.task
        path = t.drawing and t.element_type in ("polyline", "spline", "pole_spline")
        self.open_path.setVisible(path)
        self.close_path.setVisible(path and t.element_type != "pole_spline")
        self.open_path.setEnabled(t.open_path.isEnabled())
        self.close_path.setEnabled(t.close_path.isEnabled())
        self.position()

    def status(self, result):
        self.dof = result["dof"] if result else None
        self.position()

    def eventFilter(self, obj, event):
        if obj is self.task.ok and event.type() == QEvent.Type.EnabledChange:
            self.finish.setEnabled(obj.isEnabled())
        return super().eventFilter(obj, event)

    def dispose(self):
        self.finish_shortcut.setEnabled(False)
        self.task.ok.removeEventFilter(self)
        super().dispose()

    def position(self):
        style = Qt.ToolButtonStyle
        t = self.task
        if self.shared:
            self.shared.setFixedWidth(max(100, min(540, self.view.width() - 30)))
        dof = getattr(self, "dof", None)
        label = "Sketch"
        if self.view.width() >= 570:
            label = self.name.fontMetrics().elidedText(
                t.name.text() or label, Qt.TextElideMode.ElideRight, 123
            )
            if dof is not None:
                label += f" · {dof} DOF" if dof else " · Fully defined"
        if "\n" in t.target.text():
            label += " · Shared"
        self.name.setText(label)
        self.name.setToolTip(t.name.text() + "\n" + t.target.text())
        self.finish.setToolButtonStyle(
            style.ToolButtonTextBesideIcon if self.view.width() >= 345 else style.ToolButtonIconOnly
        )
        self.panel.setToolButtonStyle(
            style.ToolButtonTextBesideIcon if self.view.width() >= 630 else style.ToolButtonIconOnly
        )
        self.constraints.setToolButtonStyle(
            style.ToolButtonTextBesideIcon if self.view.width() >= 480 else style.ToolButtonIconOnly
        )
        for toggle in (self.snap, self.infer):
            toggle.setToolButtonStyle(
                style.ToolButtonTextBesideIcon if self.view.width() >= 830 else style.ToolButtonIconOnly
            )
        super().position()
        self.move(self.x(), max(0, self.view.height() - self.height() - 10))

    def toggle_panel(self):
        host = self.task.window.command_host
        if host.isHidden() or host.is_collapsed():
            host.recover()
        else:
            host.hide()
        self.task.focus_canvas()


def grid_pitch(scale, unit):
    """Choose readable 1, 2, 5 intervals in the current document's length unit."""
    desired = 15 / (scale * unit)
    decade = 10 ** floor(log10(desired))
    return next(n * decade * unit for n in (1, 2, 5, 10) if n * decade >= desired)


def paint_grid(view, frame, task):
    if view.scale <= 0:
        return
    ref = task.value("plane")
    pitch = task.d.result.patches.get(ref, (0, 0, 0))[2]
    if pitch and ref in task.d.active.frames:
        # An explicit datum grid may have a shifted origin and rotated axes.
        # Its snap locations remain authoritative in that case.
        frame = task.d.active.frames[ref]
        options = task.d.result.grids[ref.split(".")[0]]
        options = dict(options, show_labels=False, show_origin=False)
    else:
        pitch = grid_pitch(view.scale, UNITS[task.d.units][0])
        options = dict(DEFAULTS, origin_x=0, origin_y=0, rotation=0, major_every=5,
                       major_width=1, minor_width=0.65, minor_style="solid")
    try:
        corners = [
            intersect(view, frame, QPointF(x, y))
            for x in (0, view.width()) for y in (0, view.height())
        ]
    except ValueError:
        # There is no useful 2D grid when the support is edge-on.
        return
    xs, ys = zip(*corners)
    center = ((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2)
    draw_grid(
        view, frame, max(xs) - min(xs) + pitch, max(ys) - min(ys) + pitch,
        pitch, options, "#216889", center_xy=center,
    )
