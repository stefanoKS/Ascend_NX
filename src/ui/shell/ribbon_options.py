"""Per-user ribbon visibility and named layouts. No changes to CAD documents."""
from copy import deepcopy
import json
import os
from pathlib import Path

from PySide6.QtCore import QIODevice, QSaveFile, QSignalBlocker, Qt
from PySide6.QtWidgets import QInputDialog, QMenu, QToolButton

from core.locations import ROOT
from .ribbon import sections
from ui.style import icon

DEFAULT = "Modeling"


def profile_path():
    root = os.environ.get("FREECAD_USER_HOME", ROOT / ".runtime/profile")
    return Path(root) / "ribbon-layouts.json"


def standard():
    return {"hidden": {}, "tabs": [], "minimized": False}


def role_name(name):
    if not isinstance(name, str) or not name.strip() or len(name) > 64 or not name.isprintable():
        raise ValueError("Use a layout name between 1 and 64 characters.")
    return name.strip()


class RibbonOptions:
    def __init__(self, owner, catalog, names, file_button):
        self.owner = owner
        self.catalog = catalog
        self.names = names
        self.path = profile_path()
        self.general = [k for k in catalog if k != "Sketch"]
        self.ids = {k: set(" ".join(g).split()) for k, g in catalog.items()}
        self.data = {"version": 1, "current": DEFAULT, "roles": {DEFAULT: standard()}}
        self.button = b = QToolButton(owner.ribbon)
        b.setObjectName("ribbonOptions")
        b.setText("▾")
        b.setFixedSize(19, 19)
        b.setAccessibleName("Ribbon Options")
        b.setToolTip("Ribbon Options\nShow or hide commands, tabs and groups. Save a layout as a role.")
        self.menu = QMenu(b)
        self.menu.setObjectName("ribbonOptionsMenu")
        self.menu.aboutToShow.connect(self.populate)
        b.setMenu(self.menu)
        b.setPopupMode(QToolButton.InstantPopup)
        self.position()
        self.tabs_menu = QMenu(owner.tabs)
        self.tabs_menu.aboutToShow.connect(lambda: self.tab_choices(self.tabs_menu))
        for item in (file_button, owner.tabs):
            item.setContextMenuPolicy(Qt.CustomContextMenu)
            item.customContextMenuRequested.connect(
                lambda pos, obj=item: self.tabs_menu.popup(obj.mapToGlobal(pos))
            )
        owner.tabs.tabBarDoubleClicked.connect(lambda n: self.toggle() if n >= 0 else None)
        owner.tabs.tabBarClicked.connect(lambda n: self.toggle() if n >= 0 and self.layout["minimized"] else None)
        owner.ribbon.setContextMenuPolicy(Qt.CustomContextMenu)
        owner.ribbon.customContextMenuRequested.connect(
            lambda pos: self.menu.popup(owner.ribbon.mapToGlobal(pos))
        )
        if self.path.is_file():
            try:
                if self.path.stat().st_size > 1_048_576:
                    raise ValueError("Layout file is too large.")
                source = json.loads(self.path.read_text(encoding="utf-8"))
                self.validate(source)
                self.data = source
            except (OSError, KeyError, TypeError, AttributeError, ValueError) as exc:
                b.setToolTip("Using the standard ribbon. Could not load saved layouts.\n" + str(exc))
        self.apply(render=False)

    @property
    def layout(self):
        return self.data["roles"][self.data["current"]]

    def position(self):
        r = self.owner.ribbon
        self.button.move(r.width() - self.button.width() - 1, r.height() - self.button.height() - 1)
        self.button.raise_()

    def validate(self, data):
        if data["version"] != 1 or not isinstance(data["roles"], dict) or data["current"] not in data["roles"]:
            raise ValueError("Unknown ribbon layout format.")
        for name, role in data["roles"].items():
            role_name(name)
            tabs = role["tabs"]
            if (not isinstance(tabs, list) or not set(tabs).issubset(self.general)
                    or not set(self.general).difference(tabs)):
                raise ValueError("Keep at least one non-contextual tab visible.")
            if not isinstance(role["minimized"], bool) or not isinstance(role["hidden"], dict):
                raise ValueError("Invalid ribbon settings.")
            for tab, hidden in role["hidden"].items():
                if (not isinstance(hidden, list) or tab not in self.ids
                        or not set(hidden).issubset(self.ids[tab])):
                    raise ValueError("Unknown ribbon command.")

    def change(self, edit):
        """Only update the visible ribbon after a successful atomic write."""
        data = deepcopy(self.data)
        try:
            edit(data, data["roles"][data["current"]])
            self.validate(data)
            content = json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8")
            if len(content) > 1_048_576:
                raise ValueError("Remove an unused layout before adding another.")
            self.path.parent.mkdir(exist_ok=True, parents=True)
            file = QSaveFile(str(self.path))
            if not (file.open(QIODevice.WriteOnly) and file.write(content) == len(content) and file.commit()):
                raise OSError(file.errorString())
        except (OSError, KeyError, ValueError) as exc:
            self.owner.prompt.setText("Ribbon layout unchanged. " + str(exc))
            return False
        self.data = data
        self.apply()
        return True

    def apply(self, render=True):
        owner, layout = self.owner, self.layout
        bar = owner.tabs
        with QSignalBlocker(bar):
            for i in range(bar.count()):
                if bar.key(i) not in layout["tabs"]:
                    bar.setTabVisible(i, True)
            for i in range(bar.count()):
                if bar.key(i) in layout["tabs"]:
                    bar.setTabVisible(i, False)
            if not bar.isTabVisible(bar.currentIndex()):
                bar.setCurrentIndex(next(i for i in range(bar.count()) if bar.isTabVisible(i)))
        self.button.setAccessibleName(self.current_tab() + " Ribbon Options")
        owner.ribbon.setVisible(not layout["minimized"])
        # The tab strip stays teal in both themes.
        owner.minimize_ribbon.setIcon(icon("ribbon_expand" if layout["minimized"] else "ribbon_minimize", True))
        owner.minimize_ribbon.setToolTip(("Show" if layout["minimized"] else "Minimize") + " Ribbon (Ctrl+F1)")
        if render:
            owner.render_tab()

    def current_tab(self):
        return self.owner.tabs.key(self.owner.tabs.currentIndex())

    def hidden(self, tab):
        return set(self.layout["hidden"].get(tab, []))

    def set_commands(self, tab, keys, visible):
        def edit(data, spec):
            current = self.hidden(tab)
            mask = current.difference(keys) if visible else current.union(keys)
            if mask:
                spec["hidden"][tab] = sorted(mask)
            else:
                spec["hidden"].pop(tab, None)
            if visible and tab in spec["tabs"]:
                spec["tabs"].remove(tab)
        return self.change(edit)

    def set_tab(self, tab, visible):
        def edit(data, spec):
            before = set(spec["tabs"])
            spec["tabs"] = sorted(before.difference({tab}) if visible else before.union({tab}))
        return self.change(edit)

    def toggle(self):
        return self.change(lambda data, spec: spec.update(minimized=not spec["minimized"]))

    def new_role(self, name):
        def edit(data, spec):
            valid = role_name(name)
            if valid.casefold() in {key.casefold() for key in data["roles"]}:
                raise ValueError("Choose a different name for the new role.")
            data["roles"][valid] = deepcopy(spec)
            data["current"] = valid
        return self.change(edit)

    def save_as(self):
        name, ok = QInputDialog.getText(self.owner, "New User Role", "Save this ribbon layout as")
        if ok:
            self.new_role(name)

    def activate(self, name):
        return self.change(lambda data, spec: data.update(current=name))

    def reset(self, tab=None):
        def edit(data, spec):
            if tab is None:
                data["roles"][data["current"]] = standard()
            else:
                spec["hidden"].pop(tab, None)
        return self.change(edit)


    def tab_choices(self, menu):
        menu.clear()
        hidden = self.layout["tabs"]
        for name in self.general:
            action = menu.addAction(name)
            action.setCheckable(True)
            action.setChecked(name not in hidden)
            action.setEnabled(name in hidden or len(self.general)-len(hidden)>1)
            action.triggered.connect(lambda on, tab=name: self.set_tab(tab, on))

    def role_choices(self, menu):
        menu.clear()
        for role in self.data["roles"]:
            action = menu.addAction(role.replace("&", "&&"))
            action.setCheckable(True)
            action.setChecked(role == self.data["current"])
            action.triggered.connect(lambda on, name=role: self.activate(name))
        menu.addSeparator()
        menu.addAction("New User Role…", self.save_as)

    def populate(self):
        menu = self.menu
        menu.clear()
        tab = self.current_tab()
        hidden = self.hidden(tab)
        menu.addSection(tab + " Ribbon Options")
        for group in sections(tab, self.catalog[tab], self.names):
            branch = menu.addMenu(group.name)
            keys = group.commands
            branch.addAction("Show group", lambda selected=keys: self.set_commands(tab, selected, True))
            branch.addAction("Hide group", lambda selected=keys: self.set_commands(tab, selected, False))
            branch.addSeparator()
            for key in keys:
                a = branch.addAction(icon(key), self.names[key])
                a.setCheckable(True)
                a.setChecked(key not in hidden)
                a.setData(key)
                a.triggered.connect(lambda on, k=key: self.set_commands(tab, [k], on))
        menu.addSeparator()
        self.tab_choices(menu.addMenu("Show Tabs"))
        self.role_choices(menu.addMenu("Roles"))
        menu.addAction("Customize Favorites…", lambda: self.owner.favorites.edit())
        menu.addAction("Minimize Ribbon", self.toggle)
        menu.addSeparator()
        menu.addAction("Reset " + tab + " Tab", lambda: self.reset(tab)).setEnabled(bool(hidden))
        menu.addAction("Reset Current Role", lambda: self.reset())

    def add_from_search(self, key, popup, pos):
        menu = QMenu(self.owner)
        for tab in self.catalog:
            if key in self.ids[tab] and (key in self.hidden(tab) or tab in self.layout["tabs"]):
                action = menu.addAction("Add to Ribbon Tab   ›   " + tab)
                action.triggered.connect(lambda checked=False, t=tab: self.set_commands(t, (key,), True))
        if key in self.owner.favorites.names:
            pinned = any(k == key for k, seq in self.owner.favorites.rows)
            label = "Remove from Favorites" if pinned else "Add to Favorites"
            menu.addAction(icon("favorites"), label, lambda: self.owner.favorites.toggle(key))
        if key in self.names:
            menu.addAction("Command Help   F1",lambda:self.owner.resources.help_for(key))
        if menu.isEmpty():
            menu.deleteLater()
            return
        menu.setAttribute(Qt.WA_DeleteOnClose)
        self.search_menu = menu
        menu.popup(popup.viewport().mapToGlobal(pos))
