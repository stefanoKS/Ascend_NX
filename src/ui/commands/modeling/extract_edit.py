"""Pointed face edits and delayed removal for Extract Geometry."""

from ui.selection.collectors import FACES, PICK_ERRORS
from ui.selection.quick_gestures import pick_context
from ui.selection.selection_art import option_icon, rule_icon


def _groups(c):
    rule = c.panel.value("extract")
    if len(c.chosen) < 2 or rule == "Face chain":
        return (c.result,)
    if rule == "Faces":
        return tuple((n,) for n in c.chosen)
    # Two independent seeds may grow through the same member.
    return tuple(tuple(n for n in c.faces(rule, (seed,)) if n in c.result)
                 for seed in c.chosen)


def _matches(c, hits, groups):
    for uid in hits:
        owner, _, name = uid.partition(":")
        if owner != c.owner:
            continue
        if name in c.stops:
            yield 0, name
            continue
        for i, members in enumerate(groups):
            if name in members or name in c.chosen and (len(groups) == 1 or c.chosen[i] == name):
                yield i, name


def _highlight(c, stamp, names=None):
    if stamp != pick_context(c.w):
        return
    view = c.w.view
    view.selection_marks = c.marks if names is None else (
        (c.owner, "candidate", tuple(int(name[4:]) for name in names), ()),)
    view.update()


def _replacement(c, groups, index, name, key):
    rule = c.panel.value("extract")
    if key == "remove_intent":
        if len(groups) == 1:
            return ("Faces" if rule == "All faces" else rule), (), ()
        return rule, c.chosen[:index] + c.chosen[index+1:], ()
    if key == "All faces":
        return key, (), ()
    if len(groups) == 1:
        return key, (name,), c.stops if rule == key else ()
    if key == rule:
        return key, c.chosen[:index] + (name,) + c.chosen[index+1:], ()
    # Extraction has a single persisted face rule. A mixed edit retains
    # unrelated members as actual faces, in the user's original order.
    updated = list(groups)
    updated[index] = c.faces(key, (name,))
    return "Faces", tuple(dict.fromkeys(n for group in updated for n in group)), ()


def _apply(c, stamp, groups, index, name, key):
    if stamp != pick_context(c.w):
        c.w.prompt.setText("The selection has changed. Pick again.")
        return
    try:
        c.require_input()
        if key == "remove_member":
            c.remove(c.owner + ":" + name)
        else:
            c.assign_faces(*_replacement(c, groups, index, name, key))
    except PICK_ERRORS as exc:
        c.w.prompt.setText(str(exc))


def _member(c, menu, groups, index, name, stamp):
    w = c.w
    dark = w.tabs.dark
    rule = c.panel.value("extract")
    title = f"Edit Selection · {name}"
    if len(groups) > 1:
        title += f" ({index + 1})"
    sub = menu.addMenu(rule_icon(rule, dark, family="extract"), title)
    sub.setObjectName("extract_member")

    def action(key, title, icon, names):
        item = sub.addAction(icon, title)
        item.setObjectName("replace_" + key if key in dict(FACES) else key)
        item.hovered.connect(lambda: _highlight(c, stamp, names))
        item.triggered.connect(lambda: w.popup is menu and _apply(c, stamp, groups, index, name, key))

    sub.aboutToHide.connect(lambda: _highlight(c, stamp))
    if name in c.stops:
        action("remove_member", "Remove Boundary Face", option_icon("remove_last", dark), (name,))
        return
    for key, label in FACES:
        if key in ("Face chain", "Region boundary faces") or key == "Region" and rule != "Region":
            continue
        try:
            names = c.faces(*_replacement(c, groups, index, name, key))
        except PICK_ERRORS:
            continue
        action(key, label, rule_icon(key, dark, family="extract"), names)
    sub.addSeparator()
    action("remove_member", "Remove This Face", option_icon("remove_last", dark), (name,))
    if len(groups[index]) > 1:
        action("remove_intent", "Remove Collection", option_icon("clear", dark), groups[index])


def context(c, menu, pos):
    if not c.quick_delay or c.w.intent.target is not c:
        return
    stamp = pick_context(c.w)
    hits = c.w.view.scene.hits(c.w.view, pos, "face")
    if not c.result and not c.chosen:
        return
    try:
        groups = _groups(c)
    except PICK_ERRORS:
        return
    found = tuple(_matches(c, hits, groups))
    for index, name in found:
        _member(c, menu, groups, index, name, stamp)
    if found:
        menu.addSeparator()


def quick_remove(c, choices):
    w = c.w
    stamp = pick_context(w)
    options = []
    try:
        groups = _groups(c)
    except PICK_ERRORS as exc:
        w.prompt.setText(str(exc))
        return

    def offer(index, name, all_faces):
        uid = c.owner + ":" + name
        names = groups[index] if all_faces else (name,)
        rule = c.panel.value("extract") if all_faces else "Faces"
        title = (f"All of Intent · {dict(FACES)[rule]} ({len(names)}) · {index + 1}" if all_faces
                 else w.title_for(uid).replace("&", "&&"))
        action = "remove_intent" if all_faces else "remove_member"
        options.append((uid, title, rule_icon(rule, w.tabs.dark, family="extract"),
                        lambda: _apply(c, stamp, groups, index, name, action),
                        lambda: _highlight(c, stamp, names)))

    offered = set()
    for index, name in _matches(c, choices, groups):
        if name not in offered:
            offer(index, name, False)
            offered.add(name)
        if name not in c.stops and len(groups[index]) > 1 and index not in offered:
            offer(index, name, True)
            offered.add(index)
    if options:
        w.selection.quick_pick((), remove=True, collections=options)
        w.popup.aboutToHide.connect(lambda: _highlight(c, stamp))
    else:
        w.selection.cursor_point = None
        w.prompt.setText("Choose a selected face to remove.")
