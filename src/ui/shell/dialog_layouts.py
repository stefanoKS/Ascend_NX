"""Position hints and named dialog layouts. No document or task values are persisted."""
import json
from PySide6.QtCore import QIODevice, QPoint, QSaveFile, QSize, Qt
from PySide6.QtWidgets import QInputDialog


def snap_position(host, pos, modifiers=Qt.NoModifier):
    if modifiers & Qt.ControlModifier:
        return pos
    view = host._owner.view
    resources = host._owner.resources
    top = view.mapToGlobal(QPoint(0,0))
    left = top.x()
    right = left+view.width()-host.width()
    # Restore Position can place the panel over the navigator on small displays.
    # Keep that position reachable by dragging as well as both viewport edges.
    xs = [host._anchor().x(),left+6,right-6]
    if resources.isVisible():
        xs.append(resources.mapToGlobal(QPoint(resources.width(),0)).x())
    near = min(xs,key=lambda x: abs(x-pos.x()))
    # Leave the lower graphics border free for prompts and dynamic inputs.
    return QPoint(near if abs(near-pos.x())<=15 else pos.x(),
                  top.y()+6 if abs(top.y()+6-pos.y())<=15 else pos.y())


class DialogLayouts:
    """Favorites apply to the current command family. Never load parameter values."""
    def __init__(self, host):
        self.host = host

    def file(self):
        return self.host._owner.appearance.path.with_name("command-layouts.json")

    def read(self):
        try:
            data = json.loads(self.file().read_text(encoding="utf-8"))
            if data.get("version") == 1 and isinstance(data.get("dialogs"),dict):
                return {k:v for k,v in data["dialogs"].items() if isinstance(v,dict)}
        except (AttributeError,OSError,ValueError):
            pass
        return {}

    def write(self, dialogs):
        payload = json.dumps({"version":1,"dialogs":dialogs}, ensure_ascii=False).encode("utf-8")
        try:
            self.file().parent.mkdir(exist_ok=True,parents=True)
            out = QSaveFile(str(self.file()))
            if out.open(QIODevice.WriteOnly) and out.write(payload)==len(payload) and out.commit():
                return True
        except OSError:
            pass
        self.host._owner.prompt.setText("Could not save this dialog layout in the current profile.")
        return False

    def groups(self):
        from ui.task import _Section
        return self.host.panel.findChildren(_Section) if self.host.panel else []

    def key(self):
        command = self.host._size_key
        return command+("/edit" if getattr(self.host.panel,"uid",None) else "/new")

    def save(self, name):
        name = name.strip()
        if not name or len(name)>80 or not self.host.panel:
            return False
        data = self.read()
        p = self.host.panel
        snapshot = dict(groups={h.accessibleName():h.isChecked() for h in self.groups()},
                        hidden=bool(getattr(p,"hide_folded_groups",False)),
                        size=[self.host.width(),self.host.height()])
        if hasattr(p,"alignment_fold"):
            snapshot["more"] = p.alignment_fold.isChecked()
        data.setdefault(self.key(),{})[name] = snapshot
        return self.write(data)

    def remove(self, name):
        data = self.read()
        if name in data.get(self.key(),{}):
            del data[self.key()][name]
            return self.write(data)
        return False

    def load(self, name):
        if not self.host.panel:
            return False
        value = self.read().get(self.key(),{}).get(name)
        if not isinstance(value,dict) or not isinstance(value.get("groups"),dict):
            return False
        self.host.set_collapsed(False)
        for h in self.groups():
            state = value["groups"].get(h.accessibleName())
            if type(state) is bool:
                h.setChecked(state)
        self.reveal(value.get("hidden") is not True)
        p = self.host.panel
        if hasattr(p,"alignment_fold") and type(value.get("more")) is bool:
            p.alignment_fold.setChecked(value["more"])
        size = value.get("size")
        if (self.host.isFloating() and isinstance(size,list) and len(size)==2
                and all(type(i) is int and 80<=i<=32768 for i in size)):
            self.host.resize(QSize(*size))
            self.host._place(self.host.pos())
        return True

    def reveal(self, visible):
        self.host.panel.hide_folded_groups = not visible
        for h in self.groups():
            h.hide_collapsed = not visible
            h.setVisible(h.isChecked() or visible)

    def detailed(self, show):
        p = self.host.panel
        if p is None:
            return
        self.host.set_collapsed(False)
        self.reveal(True)
        for i, header in enumerate(self.groups()):
            header.setChecked(show or i==0 or getattr(header,"primary_group",False))
        if hasattr(p,"alignment_fold"):
            p.alignment_fold.setChecked(show)

    def save_as(self):
        panel = self.host.panel
        name, ok = QInputDialog.getText(self.host,"Save Favorite","Layout name")
        if ok and self.host.panel is panel and panel:
            self.save(name)

    def populate(self, menu):
        p = self.host.panel
        if p is None:
            return
        if len(self.groups())>1 or hasattr(p,"alignment_fold"):
            menu.addAction("Less",lambda:self.detailed(False))
            menu.addAction("More",lambda:self.detailed(True))
        menu.addAction("Expand Dialog" if self.host.is_collapsed() else "Collapse Dialog",
                       lambda:self.host.set_collapsed(not self.host.is_collapsed()))
        favorites = menu.addMenu("Favorites")
        favorites.addAction("Save Favorite…",self.save_as)
        names = sorted(self.read().get(self.key(),{}),key=str.casefold)
        if names:
            favorites.addSeparator()
            for name in names:
                item = favorites.addAction(name,lambda checked=False,key=name:self.load(key))
                item.setProperty("userLabel",True)
            delete = favorites.addMenu("Delete Favorite")
            for name in names:
                item = delete.addAction(name,lambda checked=False,key=name:self.remove(key))
                item.setProperty("userLabel",True)
        menu.addSeparator()
