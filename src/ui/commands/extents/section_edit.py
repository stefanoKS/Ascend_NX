"""Edit the collection under a section member without retargeting its neighbors."""

from PySide6.QtCore import QSignalBlocker

from ui.selection.input_geometry import restore_inputs
from modeling.curve.section_intent import replay_intent, resolve_intent
from ui.selection.quick_gestures import pick_context
from ui.selection.selection_art import option_icon, rule_icon
from . import extent_sections as sections


def _internal_input(p):
    """Resolve the same normalized sketch as Finish, even if the full extrusion fails."""
    owner = sections.internal_id(p)
    if not owner or (p.value("extent_rule") != "Single" and p.extent_owner != owner):
        return None
    hover = p.edge_hover
    try:
        sections._fresh(p)
        params = p.dimension_parameters(for_sketch=True)
        stamp = (p.nested, params.copy())
        if hover.internal and hover.internal[0] == stamp:
            return hover.internal[1]
        from sketching.declarations import normalize

        values = normalize(p.nested["args"], params)
        plan = p.d.plan_feature("sketch", p.nested["name"], values, parameters=params)
        item = next((row for row in plan.model.scene(p.d.work)
                     if row["id"] == plan.uid and row.get("pickable", True)), None)
    except sections.ERRORS:
        item = None
    # Edits can replace Edge1 with a different curve in the same command.
    # Discard all cached hits and invalidate pending QuickPick actions.
    hover.generation += 1
    hover.cache.clear()
    hover.internal = None
    if item is not None:
        item.update(id=owner, feature=owner, color=(.025, .38, .51), section_sketch=True)
        item["filter_color"] = item["color"]
        hover.internal = stamp, item
    hover.sync()
    if item is not None and p.extent_owner == owner and hover.count:
        # A retained witness can have a different display number after re-edit.
        # Refresh labels without changing the ordered tokens or firing a pick.
        box = p.fields["section_keys"]
        keys = box.value()
        labels = sections._labels(p, sections._records(p), legacy=not keys[0].startswith("@"))
        for i, (_, label) in enumerate(labels):
            box.options[keys[i]] = label
            box.list.item(i).setText(label)
            box.menu.setItemText(box.menu.findData(keys[i]), label)
    return item


def input_scene(p, sources, preview):
    """Keep the original edges under a non-pickable, translucent result."""
    if p.uid:
        sources.pop(p.uid, None)
        owners = {p.extent_owner or p.value("section"), *p.value("sections")}
        for data in sections._records(p):
            owners.update((data["section"], *data.get("sections", ())))
        restore_inputs(p, sources, owners)
    internal = _internal_input(p)
    if internal is not None:
        view = p.window.view
        if not set(internal.get("layers", ())).intersection(view.hidden_layers):
            sources[internal["id"]] = internal
            p.window.names[internal["id"]] = p.nested["name"]
    items = list(sources.values())
    if preview and preview.uid:
        for item in preview.model.scene(p.d.work, preview.uid):
            if item["feature"] == preview.uid and item.get("pickable", True):
                # A preview may have its own Edge1, Face1, etc. It participates
                # only in painting. Multi-pick must always use the input shape.
                items.append(dict(item, id="_section_result_" + item["id"],
                                  opacity=.36, pickable=False))
    return items


def _stamp(p):
    return (pick_context(p.window), p.extent_owner, tuple(p.value("section_keys")),
            tuple(p.value("sections")), p.value("angle"), p.edge_hover.pending,
            tuple(sorted(p.edge_hover.settings.items())))


def _matches(p, hits):
    """Never decide between coincident entities or overlapping collections here."""
    sections._fresh(p)
    for index, record in enumerate(sections._records(p)):
        row = sections._row(record)
        angle = sections._angle(p) if row["rule"] == "Tangent" else .5
        selected = replay_intent(record, sections.source_shapes(p), angle)
        for uid in hits:
            if uid in selected.members:
                yield index, uid, selected.members, row


def _replace(p, index, replacements, rule=None):
    # Build all labels and validate every dependency before changing the list.
    # Never send a rule activation signal here. It would change *all* seeds.
    entries = sections._records(p)
    entries[index:index+1] = replacements
    keys = [sections._key(data) for data in entries]
    if len(set(keys)) != len(entries):
        raise ValueError("That edge selection is already in the section.")
    reset = rule is not None
    rule = rule or p.value("extent_rule")
    legacy = sections._legacy(p, entries, rule)
    sections._assign(p, entries, legacy=legacy, notify=False)
    with QSignalBlocker(p.fields["extent_rule"]):
        p.set_value("extent_rule", rule)
    h = p.edge_hover
    h.rule = rule
    h.last = tuple(sections._key(data) for data in replacements)
    if reset:
        h.settings.clear()
    h.cache.clear()
    p.active = "section_keys"
    p.input_changed()
    if entries and p.change:
        p.window.set_filter("face" if rule in sections.FACE else
                            "all" if rule in ("Feature", "Group", "Infer") else "edge")
        p.show_field("angle", rule == "Tangent")
        h.sync()
    else:
        sections.begin(p)
    p.collector.update()
    p.window.prompt.setText(f"{h.count} section edges" if entries else "Pick a section edge")


def _drop(p, match):
    index, uid, members, row = match
    if len(members) == 1:
        _replace(p, index, [])
        return
    if row.get("stop_at_intersection"):
        raise ValueError("Remove the trimmed collection or select its spans again.")
    keep = [resolve_intent(sections.source_shapes(p), key, "Single").args
            for key in dict.fromkeys(members) if key != uid]
    _replace(p, index, keep, "Single")


def remove_member(p, uid):
    """A Shift-click turns only the edited collection into explicit curves."""
    if p.edge_hover.pending or ":Edge" not in uid:
        return sections.remove(p, uid)
    matches = list(_matches(p, (uid,)))
    if not matches:
        raise ValueError("Choose a section edge to remove.")
    if len(matches) != 1:
        raise ValueError("This edge belongs to several selections. Right-click to choose one.")
    _drop(p, matches[0])
    return True


def quick_remove(p, choices):
    """Shift and delayed QuickPick offer both the member and its collection."""
    w = p.window
    if p.edge_hover.pending:
        w.selection.quick_pick(choices, remove=True)
        return
    initial = _stamp(p)
    dark = w.tabs.dark
    options = []

    def offer(match, entire):
        index, uid, members, row = match
        ids = members if entire else (uid,)
        icon = rule_icon(row["rule"] if entire else "Single", dark, family="section")
        caption = (f"All of Intent · {row['rule']} ({len(members)}) · {index+1}" if entire
                   else w.title_for(uid).replace("&", "&&") + f" · {index+1}")

        def perform():
            if w.editor is not p or _stamp(p) != initial:
                w.prompt.setText("The selection has changed. Pick again.")
                return
            try:
                if entire:
                    _replace(p, index, [])
                else:
                    _drop(p, match)
            except sections.ERRORS as exc:
                w.prompt.setText(str(exc))

        options.append((uid, caption, icon, perform, lambda: p.edge_hover.mark((uid,), ids)))

    try:
        offered = set()
        for match in _matches(p, choices):
            index, uid, members, row = match
            if len(members) == 1 or not row.get("stop_at_intersection"):
                offer(match, False)
            if len(members) > 1 and index not in offered:
                offer(match, True)
                offered.add(index)
        if options:
            w.selection.quick_pick((), remove=True, collections=options)
        else:
            w.selection.cursor_point = None
            w.prompt.setText("Choose an existing section member to remove.")
    except sections.ERRORS as exc:
        w.selection.cursor_point = None
        w.prompt.setText(str(exc))


def _resolve(p, uid, rule):
    owner = uid.partition(":")[0]
    return resolve_intent(sections.source_shapes(p), uid, rule, visible=sections._visible(p),
                          group=sections._group(p, owner) if rule == "Group" else (),
                          tangent_angle=sections._angle(p) if rule == "Tangent" else .5)


def _member_actions(p, menu, match, valid):
    from .section_bar import SECTIONS

    index, uid, members, row = match
    w = p.window
    dark = w.tabs.dark
    owner, _, edge = uid.partition(":")
    icon = rule_icon(row["rule"], dark, family="section")
    menu.setProperty("memberRules", True)
    title = w.tabs.caption("Edit Selection")
    branch = menu.addMenu(icon, f"{title} · {sections.entry(p, owner)['name']} · {edge} ({index+1})")
    branch.setObjectName("section_member")
    branch.addSection(f"{w.tabs.caption(dict(SECTIONS)[row['rule']])} ({len(members)})")
    shape = sections.source_shapes(p)[owner]
    choices = {"Single", "Tangent", "Connected", "Loop"}
    if shape.Faces:
        choices.add("Body edges" if shape.Solids else "Sheet edges")
    else:
        choices.update(("Feature", "Group"))

    def apply(callback):
        if not valid():
            w.prompt.setText("The selection has changed. Pick again.")
            return
        try:
            callback()
        except sections.ERRORS as exc:
            w.prompt.setText(str(exc))

    def show(membership):
        if valid():
            p.edge_hover.mark((uid,), membership)

    def restore():
        if valid():
            p.edge_hover.sync()

    branch.aboutToShow.connect(lambda: show(members))
    branch.aboutToHide.connect(restore)
    for rule, label in SECTIONS:
        if rule not in choices:
            continue
        try:
            result = _resolve(p, uid, rule)
        except sections.ERRORS:
            # For instance a sketch with no group, or an open unbounded loop.
            continue
        action = branch.addAction(rule_icon(rule, dark, family="section"), label)
        action.setObjectName("replace_" + rule)
        action.hovered.connect(lambda ids=result.members: show(ids))
        action.triggered.connect(lambda checked=False, r=rule:
                                 apply(lambda: _replace(p, index, [_resolve(p, uid, r).args], r)))
    branch.addSeparator()
    if len(members) > 1 and not row.get("stop_at_intersection"):
        remove = branch.addAction(option_icon("remove_last", dark), "Remove This Curve")
        remove.setObjectName("remove_member")
        remove.hovered.connect(lambda: show((uid,)))
        remove.triggered.connect(lambda: apply(lambda: _drop(p, match)))
    remove = branch.addAction(option_icon("clear", dark), "Remove Collection")
    remove.setObjectName("remove_intent")
    remove.hovered.connect(lambda: show(members))
    remove.triggered.connect(lambda: apply(lambda: _replace(p, index, [])))


def context(p, menu, pos):
    """Only add member controls over selected input geometry in the active row."""
    w = p.window
    if (p.applied or p.active != "section_keys" or w.intent.target is not p.collector
            or p.edge_hover.pending or not p.extent_owner or p.region_picker.running):
        return
    ids = set(p.edge_hover.member_ids)
    hits = tuple(key for key in w.view.scene.hits(w.view, pos, "edge") if key in ids)
    if not hits:
        return
    try:
        matches = list(_matches(p, hits))
    except sections.ERRORS as exc:
        w.prompt.setText(str(exc))
        return
    initial = _stamp(p)

    def current():
        return w.editor is p and w.popup is menu and not p.applied and initial == _stamp(p)

    for match in matches:
        _member_actions(p, menu, match, current)
    if matches:
        menu.addSeparator()
