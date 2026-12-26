"""Keep sketch input on the graphics window beside the modeless command."""

from PySide6.QtCore import QEvent, QRect, Qt

from .sketch_tools import live, rapid


class _Placement:
    def __init__(self, task):
        self.host = getattr(task.window, "command_host", None)
        super().__init__(task)
        if self.host is not None:
            self.host.installEventFilter(self)

    def dispose(self):
        if self.host is not None:
            self.host.removeEventFilter(self)
        super().dispose()

    def eventFilter(self, obj, event):
        if obj is self.host:
            if not self.isHidden() and event.type() in (
                QEvent.Type.Move, QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.Hide
            ):
                self.position()
            return False
        return super().eventFilter(obj, event)

    def position(self):
        v = self.view
        host = self.host
        left, right = 4, v.width() - 4
        y = 34
        if host is not None and host.isVisible() and host.isFloating():
            frame = host.frameGeometry()
            rect = QRect(v.mapFromGlobal(frame.topLeft()), frame.size()).adjusted(-6,-6,6,6)
            if rect.intersects(QRect(0, y, v.width(), max(44, self.height()))):
                if max(rect.left(), v.width() - rect.right()) < 265 and rect.bottom() + 60 < v.height():
                    y = rect.bottom() + 1
                elif rect.left() > v.width() - rect.right():
                    right = rect.left()
                else:
                    left = rect.right() + 1
        available = right - left - 18
        if available >= v.width() - 30:
            self.rearrange()
        else:
            self._wrap(available)
        self.stack.activate()
        self.resize(self.stack.sizeHint())
        self.move(max(4, min(right - self.width(), max(left, (v.width()-self.width())//2))), y)
        self.raise_()

    def _wrap(self, width):
        # Keep a lock next to its editor when space permits.
        rows, used = [[]], 0
        for group in self.groups():
            items = [w for w in group if not w.isHidden()]
            sizes = [w.sizeHint().boundedTo(w.maximumSize()).expandedTo(w.minimumSize()).width()+5
                     for w in items]
            if used and used + sum(sizes) > width:
                rows.append([])
                used = 0
            for item, size in zip(items, sizes):
                if used and used + size > width:
                    rows.append([])
                    used = 0
                rows[-1].append(item)
                used += size
        if rows == self.rows:
            return
        self.rows = rows
        for line in self.lines:
            while line.count():
                line.takeAt(0)
        while len(self.lines) < len(rows):
            self._line()
        for line, items in zip(self.lines, rows):
            for item in items:
                line.addWidget(item)


class Rapid(_Placement, rapid.Rapid):
    pass


class LiveInput(_Placement, live.LiveInput):
    def update_cursor(self):
        # A seed for drawing a tentative glyph is not a user-picked location.
        raw = self.raw
        super().update_cursor()
        self.raw = raw

    def eventFilter(self, obj, event):
        if obj is self.view and event.type() in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress):
            t = self.task
            if event.key() == live.ESC and not t.rapid.active and (
                t.pick_role or t.rules.target is not None
                or (t.drawing and t.elements and not t.clicks and not self.locked())
            ):
                if event.type() == QEvent.Type.ShortcutOverride:
                    event.accept()
                elif t.pick_role:
                    t.arm("")
                elif t.rules.target is not None:
                    t.rules.arm(None)
                else:
                    t.select(len(t.elements)-1)
                return True
        return super().eventFilter(obj, event)
