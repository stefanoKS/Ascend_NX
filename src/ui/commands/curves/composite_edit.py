"""Pointed rule changes and member removal in an ordered Composite Curve."""

from PySide6.QtCore import Qt

from ui.selection.collectors import PICK_ERRORS
from ui.selection.quick_gestures import pick_context
from ui.selection.selection_art import option_icon, rule_icon


def _matches(c, hits):
    for uid in hits:
        for i, members in enumerate(c.memberships):
            if uid in members:
                yield i, uid


def _highlight(c, stamp, members=None):
    if stamp != pick_context(c.w):
        return
    marks = c.marks
    if members is not None:
        by_owner = {}
        for uid in members:
            owner, _, number = uid.partition(":Edge")
            by_owner.setdefault(owner, []).append(int(number))
        marks = tuple((owner, "candidate", (), tuple(ids)) for owner, ids in by_owner.items())
    c.w.view.selection_marks = marks
    c.w.view.update()


def _apply(c, stamp, i, uid, action):
    if stamp != pick_context(c.w):
        c.w.prompt.setText("The selection has changed. Pick again.")
        return
    try:
        c.edit_group(i, uid, action)
    except PICK_ERRORS as exc:
        c.w.prompt.setText(str(exc))


def _member(c, menu, stamp, i, uid, rules):
    w = c.w
    dark = w.tabs.dark
    rule = c.groups[i].rule
    members = c.memberships[i]
    title = w.title_for(uid).replace("&", "&&")
    sub = menu.addMenu(rule_icon(rule, dark, family=c.family),
                       f"{w.tabs.caption('Edit Selection')} · {title} ({i+1})")
    sub.setObjectName("composite_member")
    sub.addSection(f"{w.tabs.caption(dict(rules)[rule])} ({len(members)})")

    def show(names):
        if w.popup is menu and menu.isVisible():
            _highlight(c, stamp, names)

    def action(key, title, icon, names):
        item = sub.addAction(icon, title)
        item.setObjectName("replace_" + key if key in dict(rules) else key)
        item.hovered.connect(lambda: show(names))
        item.triggered.connect(lambda: w.popup is menu and not menu.property("expired")
                               and _apply(c, stamp, i, uid, key))

    sub.aboutToShow.connect(lambda: show(members))
    sub.aboutToHide.connect(lambda: show(None))
    for key, title in rules:
        # Only rules that can start and finish on this one edge.
        if key in ("Chain", "Face edges", "Perimeter"):
            continue
        if key in ("Tangent", "Connected") and c.modifiers.get("chain_between"):
            continue
        try:
            names = c.members(c.collect(uid, key))
        except PICK_ERRORS:
            continue
        action(key, title, rule_icon(key, dark, family=c.family), names)
    sub.addSeparator()
    if len(members) > 1:
        action("remove_member", "Remove This Curve", option_icon("remove_last", dark), (uid,))
    action("remove_intent", "Remove Collection", option_icon("clear", dark), members)


def context(c, menu, pos, rules):
    if not c.quick_delay or c.pending_chain or c.w.intent.target is not c:
        return False
    view = c.w.view
    stamp = pick_context(c.w)
    found = list(_matches(c, view.scene.hits(view, pos, "edge")))
    if found:
        menu.aboutToHide.connect(lambda: _highlight(c, stamp))
        # Qt hides the menu before emitting triggered for a real click.
        menu.aboutToHide.connect(lambda: menu.setProperty("expired", True), Qt.QueuedConnection)
    for i, uid in found:
        _member(c, menu, stamp, i, uid, rules)
    return bool(found)


def quick_remove(c, choices, *, support=""):
    """Offer distinct Shift actions for the pointed segment and its original pick."""
    w = c.w
    stamp = pick_context(w)
    options = []
    offered = set()

    def offer(i, uid, entire):
        members = c.memberships[i] if entire else (uid,)
        rule = c.groups[i].rule if entire else "Single"
        action = "remove_intent" if entire else "remove_member"
        title = (f"All of Intent · {w.intent.rule.itemText(w.intent.rule.findData(rule))}"
                 f" ({len(members)})" if entire else w.title_for(uid).replace("&", "&&"))
        options.append((support or uid, f"{title} · {i+1}", rule_icon(rule, w.tabs.dark, family=c.family),
                        lambda: _apply(c, stamp, i, uid, action),
                        lambda: _highlight(c, stamp, members)))

    if not c.pending_chain:
        for i, uid in _matches(c, choices):
            offer(i, uid, False)
            if len(c.memberships[i]) > 1 and i not in offered:
                offer(i, uid, True)
                offered.add(i)
    if options:
        w.selection.quick_pick((), remove=True, collections=options)
        w.popup.aboutToHide.connect(lambda: _highlight(c, stamp))
    else:
        w.selection.cursor_point = None
        w.prompt.setText("Choose a selected segment or remove its row")
