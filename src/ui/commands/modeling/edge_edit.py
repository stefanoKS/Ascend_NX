"""Edit just the collection under the pointer, leaving the global rule menu intact."""

from modeling.detail.edge_selections import RULES
from ui.selection.collectors import EDGES, PICK_ERRORS
from ui.selection.quick_gestures import pick_context
from ui.selection.selection_art import option_icon, rule_icon


def matches(c, hits):
    c.fresh()
    for uid in hits:
        owner, _, name = uid.partition(":")
        if owner == c.owner:
            for i, members in enumerate(c.memberships):
                if name in members:
                    yield i, name


def _mark(c, names):
    view = c.w.view
    view.selection_marks = ((c.owner, "candidate", (), tuple(int(n[4:]) for n in names)),)
    view.update()


def _restore(c, stamp):
    if stamp == pick_context(c.w):
        c.w.view.selection_marks = c.marks
        c.w.view.update()


def _apply(c, stamp, index, name, action):
    if stamp != pick_context(c.w):
        c.w.prompt.setText("The selection has changed. Pick again.")
        return
    try:
        c.edit_group(index, name, action)
    except PICK_ERRORS as exc:
        c.w.prompt.setText(str(exc))


def _member(c, menu, index, name, stamp):
    w = c.w
    dark = w.tabs.dark
    rule = c.groups[index][0]
    members = c.memberships[index]
    menu.setProperty("memberRules", True)
    title = w.tabs.caption("Edit Selection")
    sub = menu.addMenu(rule_icon(rule, dark, family="edge"),
                       f"{title} · {name} ({index+1})")
    sub.setObjectName("edge_member")
    sub.addSection(f"{w.tabs.caption(dict(EDGES)[rule])} ({len(members)})")

    def show(names):
        if w.popup is menu and stamp == pick_context(w):
            _mark(c, names)

    def action(key, title, icon, names):
        item = sub.addAction(icon, title)
        item.setObjectName("replace_" + key if key in RULES else key)
        item.hovered.connect(lambda: show(names))
        item.triggered.connect(lambda: w.popup is menu and _apply(c, stamp, index, name, key))

    sub.aboutToShow.connect(lambda: show(members))
    sub.aboutToHide.connect(lambda: _restore(c, stamp))
    for key, label in EDGES:
        if key not in RULES:
            continue
        try:
            names = c.expand(key, name)
        except PICK_ERRORS:
            continue
        action(key, label, rule_icon(key, dark, family="edge"), names)
    sub.addSeparator()
    if len(members) > 1:
        action("remove_member", "Remove This Curve", option_icon("remove_last", dark), (name,))
    action("remove_intent", "Remove Collection", option_icon("clear", dark), members)


def context(c, menu, pos):
    w = c.w
    if not c.quick_delay or w.intent.target is not c or c.pending_chain:
        return
    hits = w.view.scene.hits(w.view, pos, "edge")
    try:
        found = list(matches(c, hits))
    except PICK_ERRORS as exc:
        w.prompt.setText(str(exc))
        return
    stamp = pick_context(w)
    for index, name in found:
        _member(c, menu, index, name, stamp)
    if found:
        menu.addSeparator()


def quick_remove(c, choices):
    """Shift and delayed QuickPick disambiguate an edge from all of its intent."""
    w = c.w
    stamp = pick_context(w)
    options = []
    offered = set()

    def offer(i, name, entire):
        uid = c.owner + ":" + name
        names = c.memberships[i] if entire else (name,)
        rule = c.groups[i][0] if entire else "Single"
        action = "remove_intent" if entire else "remove_member"
        title = (f"All of Intent · {dict(EDGES)[rule]} ({len(names)}) · {i+1}" if entire else
                 w.title_for(uid).replace("&", "&&") + f" · {i+1}")
        options.append((uid, title, rule_icon(rule, w.tabs.dark, family="edge"),
                        lambda: _apply(c, stamp, i, name, action), lambda: _mark(c, names)))

    if not c.pending_chain:
        for i, name in matches(c, choices):
            offer(i, name, False)
            if len(c.memberships[i]) > 1 and i not in offered:
                offer(i, name, True)
                offered.add(i)
    if options:
        w.selection.quick_pick((), remove=True, collections=options)
        w.popup.aboutToHide.connect(lambda: _restore(c, stamp))
    else:
        w.selection.cursor_point = None
        w.prompt.setText("Choose a selected edge to remove.")
