"""An independent pair of eyes over the existing work viewport."""

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, QTimer, QElapsedTimer, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

from core.frames import ABS, Frame, children
from ui.rendering.section import Clip
from ui.scene import Scene
from .stereo import MODES, Rig, anaglyph


class Canvas(QWidget):
    picked = Signal(str)
    message = Signal(str)
    changed = Signal()

    def __init__(self, view, entries):
        super().__init__(view)
        self.host = view
        self.entries = entries
        self.scene = Scene()
        self.rig = Rig(camera=view.camera)
        self.mode = MODES[0]
        self.swap = False
        self.style = view.display_style
        self.lighting = view.lighting
        self.initial_clip = view.clip
        self.section = "Current"
        self.offset = 0.0
        self.flip = False
        self.hidden = set()
        self.selected = ""
        self.drag = self.start_pos = None
        self.button = None
        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.tick)
        self.elapsed = QElapsedTimer()
        self.rate = 15.0
        self.closed = False
        self.setObjectName("StereoCanvas")
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setGeometry(view.rect())
        self.setFocusPolicy(Qt.StrongFocus)
        view.installEventFilter(self)
        self.reload()
        self.all_points = self.scene.points()
        if self.all_points:
            self.fit()

    def eventFilter(self, obj, event):
        if obj is self.host and event.type() == QEvent.Resize:
            old = self.eye_size()
            self.setGeometry(self.host.rect())
            self.rescale(old)
        return False

    def eye_size(self):
        return max(1, self.width() // (2 if self.mode == MODES[0] else 1)), max(1, self.height())

    def rescale(self, old):
        w, h = self.eye_size()
        ratio = min(w, h) / min(old)
        self.rig.scale *= ratio
        self.rig.pan = tuple(v * ratio for v in self.rig.pan)
        self.update()

    def reload(self):
        self.scene.set_items(
            [v for uid, v in self.entries.items() if uid.partition(":")[0] not in self.hidden]
        )
        self.update()

    def fit(self, selected=False, focus=None):
        if not self.all_points:
            return
        chosen = [
            tuple(map(float, p))
            for item in self.scene.items
            if not selected or item.uid == self.selected
            for p in item.mesh.bounds
        ]
        self.rig.fit(self.all_points, *self.eye_size(), selection=chosen, focus=focus)
        self.changed.emit()
        self.update()

    def clip(self):
        if self.section == "Current":
            return self.initial_clip
        if self.section == "None":
            return None
        frame = self.rig.camera if self.section == "Screen" else children(ABS)[self.section]
        frame = Frame(self.rig.focus, frame.x, frame.y, frame.z)
        return Clip(frame, self.offset * self.rig.radius, self.flip)

    def eye(self, side):
        v = self.rig.eye(-side if self.swap else side, *self.eye_size())
        v.clip = self.clip()
        v.selected = self.selected
        return v

    def image(self, side):
        return self.eye(side).render(self.scene, self.style, self.lighting)

    def hit(self, pos):
        w, _ = self.eye_size()
        p = QPointF(pos)
        side = 0
        if self.mode == MODES[0]:
            side = -1 if p.x() < w else 1
            if side == 1:
                p -= QPointF(w, 0)
        hits = self.scene.hits(self.eye(side), p)
        return hits[0] if hits else ""

    def paintEvent(self, event):
        painter = QPainter(self)
        try:
            painter.fillRect(self.rect(), QColor("#e9eff4"))
            if self.closed:
                return
            if not self.scene.items:
                painter.drawText(self.rect(), Qt.AlignCenter, "No visible model geometry")
                return
            if self.mode == MODES[0]:
                w, h = self.eye_size()
                painter.drawImage(QPointF(), self.image(-1))
                painter.drawImage(QPointF(w, 0), self.image(1))
                painter.fillRect(QRectF(w - 1, 0, 2, h), QColor("#183448"))
                painter.setPen(QColor("#354c5d"))
                painter.drawText(14, 22, "R" if self.swap else "L")
                painter.drawText(w + 14, 22, "L" if self.swap else "R")
            elif self.mode == MODES[1]:
                painter.drawImage(QPointF(), anaglyph(self.image(-1), self.image(1)))
            else:
                painter.drawImage(QPointF(), self.image(0))
        except (ArithmeticError, RuntimeError, ValueError, MemoryError) as exc:
            self.timer.stop()
            self.message.emit("Review unavailable · " + str(exc))
        finally:
            painter.end()

    def mousePressEvent(self, e):
        self.setFocus()
        self.drag = self.start_pos = e.position()
        self.button = e.button()

    def mouseMoveEvent(self, e):
        if self.drag is None or not e.buttons():
            return
        delta = e.position() - self.drag
        if self.button == Qt.LeftButton and not e.modifiers() & Qt.ShiftModifier:
            self.rig.orbit(delta.x(), delta.y())
        else:
            self.rig.shift(delta.x(), delta.y())
        self.drag = e.position()
        self.update()

    def mouseReleaseEvent(self, e):
        if (
            self.start_pos is not None
            and self.button == Qt.LeftButton
            and (e.position() - self.start_pos).manhattanLength() < 3
        ):
            self.picked.emit(self.hit(e.position()))
        self.drag = self.start_pos = None
        self.button = None

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            key = self.hit(e.position())
            if key:
                self.picked.emit(key)
                self.fit(True)
        self.drag = self.start_pos = None

    def wheelEvent(self, e):
        w, h = self.eye_size()
        x, y = e.position().toTuple()
        if self.mode == MODES[0] and x >= w:
            x -= w
        self.rig.zoom(1.16 ** max(-6, min(6, e.angleDelta().y() / 120)), (x - w / 2, y - h / 2))
        self.update()
        e.accept()

    def keyPressEvent(self, e):
        arrows = {
            Qt.Key_Left: (-12, 0),
            Qt.Key_Right: (12, 0),
            Qt.Key_Up: (0, -12),
            Qt.Key_Down: (0, 12),
        }
        if e.key() in arrows:
            dx, dy = arrows[e.key()]
            if e.modifiers() & Qt.ShiftModifier:
                self.rig.shift(dx, dy)
            else:
                self.rig.orbit(dx, dy)
        elif e.key() == Qt.Key_F:
            self.fit()
        else:
            return super().keyPressEvent(e)
        self.update()

    def spin(self, on):
        if on and self.scene.items:
            self.elapsed.start()
            self.timer.start()
        else:
            self.timer.stop()

    def tick(self):
        if self.closed or self.drag is not None or not self.isVisible():
            self.elapsed.restart()
            return
        self.rig.turn(self.rate * min(100, self.elapsed.restart()) / 1000)
        self.update()

    def dispose(self):
        self.closed = True
        self.timer.stop()
        self.host.removeEventFilter(self)
        self.hide()
        self.scene.close()
        self.deleteLater()
