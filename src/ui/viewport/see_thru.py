"""Session-only See-Thru preferences and occurrence-aware display emphasis."""

from dataclasses import replace

from PySide6.QtCore import QObject
from PySide6.QtGui import QAction, QActionGroup


SHELL = "Shell"
ORIGINAL = "Original Color Shell"
LAYERS = "Layers"
STYLES = (SHELL, ORIGINAL, LAYERS)
TOGGLES = (
    ("all", "See-Thru All", "Dim geometry outside the selection, active constraint or preview."),
    ("preview", "See-Thru Preview", "Dim other geometry while showing a model preview."),
    ("deemphasized", "See-Thru De-emphasized Objects", "Dim components outside the Work Part."),
)


class _Settings:
    """Share check states across the graphics bar and rebuilt shortcut menus."""

    def __init__(self, view):
        owner = view if isinstance(view, QObject) else None
        self.actions = {}
        self.quick_pick_uid = ""
        self.styles = QActionGroup(owner)
        self.styles.setExclusive(True)
        for key, text, hint in TOGGLES:
            action = QAction(text, owner)
            action.setToolTip(hint)
            self.actions[key] = action
        for style in STYLES:
            self.actions[style] = self.styles.addAction(style)
        for key, action in self.actions.items():
            action.setCheckable(True)
            tag = "see_thru_" + key.lower().replace(" ", "_")
            action.setData(tag)
            action.setObjectName(tag)
            if hasattr(view, "update"):
                action.toggled.connect(view.update)
        self.actions[SHELL].setChecked(True)

    @property
    def style(self):
        current = self.styles.checkedAction()
        return next((name for name in STYLES if current is self.actions[name]), SHELL)

    def enabled(self, key):
        return self.actions[key].isChecked()


def settings(view):
    if not hasattr(view, "see_thru"):
        view.see_thru = _Settings(view)
    return view.see_thru


def menu_theme(window, menu, dark):
    """Update independent submenu symbols and the shared checkable actions."""
    from ui.style import icon
    menu.setIcon(icon("see_thru", dark))
    for item in menu.actions():
        if item.menu() and item.menu().objectName() == "see_thru_style":
            item.setIcon(icon("layers", dark))
    for key, action in settings(window.view).actions.items():
        action.setIcon(icon("see_thru/" + key, dark))


def add_menu(window, parent_menu):
    """The two menus have independent lifetimes but identical session actions."""
    state = settings(window.view)
    dark = getattr(getattr(window, "tabs", None), "dark", False)
    menu = parent_menu.addMenu("See-Thru")
    menu.setObjectName("see_thru")
    for key, _, _ in TOGGLES:
        menu.addAction(state.actions[key])
    menu.addSeparator()
    styles = menu.addMenu("See-Thru Style")
    styles.setObjectName("see_thru_style")
    for style in STYLES:
        styles.addAction(state.actions[style])
    menu_theme(window, menu, dark)
    return menu


def _constraint_focus(view):
    """Use full occurrence paths, including repeated definitions under different parents."""
    window = view.window()
    panel = getattr(window, "editor", None)
    important = set()

    def participant(parent, cid, ref):
        if cid:
            important.add("/".join(filter(None, (parent, cid))))
        elif cid == "" and ref:
            # A reference on the parent assembly can be a single support
            # feature. Highlight that support without revealing every child.
            owner = ref.partition(".")[0]
            if parent and parent != window.doc.work:
                owner = parent + "@" + owner
            important.add(owner)

    previewing = False
    if getattr(panel, "kind", "") == "constraint":
        delay = getattr(panel, "delay", None) or panel.fields.get("delay_position")
        previewing = bool(panel.change and not (delay and delay.isChecked()))
        selected = getattr(panel, "selected", None)
        for side, axis in (("moving", "local"), ("reference", "remote")):
            if isinstance(selected, dict):
                value = selected.get(side) or selected.get(axis)
                if value:
                    participant(panel.parent_path, *value[:2])
            else:
                cid = panel.value(side) if side in panel.fields else None
                ref = panel.value(axis) if axis in panel.fields else None
                participant(panel.parent_path, cid, ref)
    navigator = getattr(view, "constraint_painter", None)
    if navigator and not panel:
        if navigator.isVisible() and navigator.component:
            important.add(navigator.component)
        if navigator.selected and (navigator.isVisible() or view.selected == navigator.selected):
            mate = navigator.graph.by_id.get(navigator.selected, {})
            for key, axis in (("moving", "local"), ("reference", "remote")):
                participant(navigator.parent_path, mate.get(key), mate.get(axis))
    return important, previewing


def _focused(uid, important):
    if uid in important:
        return True
    path, sep, _ = uid.partition("@")
    if not sep:
        return False
    while path:
        if path in important:
            return True
        path = path.rpartition("/")[0]
    return False


def emphasis(view, items):
    """Return the effective render key. Disabled modes add no work per item."""
    state = getattr(view, "see_thru", None)
    if not state:
        return ()
    # Ordinary pointer motion stays in Item.style. Only explicit QuickPick
    # list inspection can temporarily focus an otherwise occluded candidate.
    important = {state.quick_pick_uid} if state.quick_pick_uid else None
    if important and any(_focused(item.uid, important) for item in items):
        dim_all = True
    else:
        if not any(state.enabled(k) for k, _, _ in TOGGLES):
            return ()
        important, previewing = _constraint_focus(view)
        previewing = previewing or any(item.preview for item in items)
        dim_all = state.enabled("all") or (state.enabled("preview") and previewing)
        if not dim_all and not state.enabled("deemphasized"):
            return ()
        if view.selected:
            important.add(view.selected.partition(":")[0])
        important.update(uid for uid, *_ in getattr(view, "selection_marks", ()))
    dim = frozenset(
        item.uid for item in items
        if (dim_all or item.context) and not item.preview and not _focused(item.uid, important)
    )
    if not dim:
        return ()
    return ("Wireframe" if view.display_style == "Wireframe" else state.style, dim)


def display_items(items, effect):
    """Make disposable drawing records. Geometry, pick data and export colors stay canonical."""
    if not effect:
        return items
    style, dim = effect
    result = []
    for item in items:
        if item.uid not in dim:
            result.append(item)
            continue
        if style == "Wireframe" or item.mesh.kind in ("point", "curve"):
            result.append(replace(item, emphasis="Wireframe"))
        else:
            # Each intersected surface contributes independently in Layers.
            # Preserve a user's more transparent appearance in every mode.
            opacity = min(item.opacity, 0.16 if style == LAYERS else 0.30)
            result.append(replace(item, emphasis=style, opacity=opacity))
    return result
