"""Command actions attached to the viewport shortcut menu."""

from PySide6.QtCore import QPointF
from ui.selection.selection_art import filter_icon, option_icon, rule_icon, spline_icon
from ui.style import icon


def _art(panel, name):
    dark = panel.window.tabs.dark
    if name.startswith(("start_condition_", "end_condition_")):
        return spline_icon(name.partition("_condition_")[2], dark)
    if name.startswith("pick_"):
        return filter_icon("edge", dark)
    if name in ("chain_reverse", "curve_undo", "curve_clear", "curve_preview"):
        return option_icon({"chain_reverse":"reverse", "curve_undo":"remove_last", "curve_clear":"clear",
                            "curve_preview":"input" if getattr(getattr(panel,"collector",None),"show_result",False)
                            else "preview"}[name], dark)
    return icon({"spline_edit":"edit", "spline_add":"point", "spline_delete":"remove"}.get(name,name), dark)


def _item(panel, menu, name, text, callback, *, active=True, checked=None, plate=None):
    epoch = panel.epoch
    target = getattr(panel, "collector", None)
    field = getattr(target, "field", None)

    def invoke():
        d = panel.d
        if (panel.window.editor is not panel or panel.applied or epoch != panel.epoch
                or epoch != (d.owner, d.revision, d.work)
                or (target is not None and (panel.window.intent.target is not target
                                            or target.field != field))):
            panel.window.prompt.setText("The selection has changed. Pick again.")
            return
        try:
            callback()
        except (ValueError, KeyError, RuntimeError) as exc:
            panel.window.prompt.setText(str(exc))

    action = menu.addAction(_art(panel, name) if plate is None else plate, text, invoke)
    action.setObjectName(name)
    if checked is not None:
        action.setCheckable(True)
        action.setChecked(checked)
    action.setEnabled(active)


def rule_menu(collector, menu, choices):
    p = collector.panel
    def picture(rule):
        return rule_icon(rule, p.window.tabs.dark, family=collector.family)
    rules = menu.addMenu(picture(collector.rule), "Curve Rule")
    rules.setObjectName(p.kind + "_rules")
    for rule, title in choices:
        _item(p, rules, "rule_" + rule, title, lambda r=rule: collector.choose_rule(r),
              checked=rule == collector.rule, plate=picture(rule))


def composite(collector, menu, pos):
    from . import composite_edit
    from .composite_selection import RULES

    p = collector.panel
    if not collector.show_result:
        if not composite_edit.context(collector, menu, pos, RULES):
            rule_menu(collector, menu, RULES)
        if collector.bounded:
            _item(p, menu, "chain_reverse", "Reverse Chain Direction", collector.flip,
                  checked=collector.reversed)
        has_picks = bool(collector.first or p.value("sections"))
        _item(p, menu, "curve_undo", "Remove Last Pick", collector.remove_last, active=has_picks)
        _item(p, menu, "curve_clear", "Clear Path", collector.clear, active=has_picks)
    _item(p, menu, "curve_preview", "Select Input" if collector.show_result else "Show Result",
          lambda: collector.preview(not collector.show_result),
          active=bool(p.change) and not collector.pending_chain)
    menu.addSeparator()


def path_input(collector, menu, pos):
    if collector.field and collector.w.intent.target is collector:
        rule_menu(collector, menu, collector.choices)
        if collector.bounded:
            _item(collector.panel, menu, "chain_reverse", "Reverse Chain Direction", collector.flip,
                  checked=collector.reversed)
        _item(collector.panel, menu, "curve_undo", "Remove Last Pick", collector.remove_last,
              active=bool(collector.first or collector.chosen))
        menu.addSeparator()


def studio(p, menu, pos):
    from . import studio_spline as spline
    from .spline_points import edit_rows

    table = p.fields["points"]
    hits = [(p.window.view.project(pt) - QPointF(pos)).manhattanLength() for pt in p.grips.xyz]
    hit = None
    nearest_distance = min(hits, default=12)
    if nearest_distance <= 11:
        nearest = [i for i, d in enumerate(hits) if d - nearest_distance < 0.5]
        if len(nearest) == 1:
            hit = nearest[0]
        elif table.currentRow() in nearest:
            hit = table.currentRow()

    def row_action(name):
        table.setCurrentCell(hit, 0)
        if name == "edit":
            table.editItem(table.item(hit, 0))
        else:
            edit_rows(p, name)

    def set_mode(mode, value, source):
        p.set_value(mode, value)
        spline._choose_mode(p, mode, source)

    if hit is not None:
        title = f"Point {hit + 1}"
        if hit in table.locked and table.refs[hit]:
            _item(p, menu, "spline_release", "Release " + title, lambda: row_action("unlink"))
        if hit not in table.locked:
            _item(p, menu, "spline_edit", "Edit " + title, lambda: row_action("edit"))
        _item(p, menu, "spline_delete", "Remove " + title, lambda: row_action("delete"),
              active=hit not in p.grips.constraints)
    elif not p.spline_pick:
        _item(p, menu, "spline_add", "Add Point Here", lambda: spline.insert_at(p, pos))
    _item(p, menu, "spline_place", "Add Points in View", p.add_points.click,
          checked=p.add_points.isChecked())
    if not p.value("closed") and p.value("method") == "Through points":
        for last, (mode, axis, source, *_) in enumerate(spline.END_FIELDS):
            if hit is not None and hit != (table.rowCount() - 1 if last else 0):
                continue
            ends = menu.addMenu(icon("spline_end" if last else "spline_start",p.window.tabs.dark),
                                "End Condition" if last else "Start Condition")
            ends.setObjectName("spline_" + mode)
            current = p.value(mode)
            for value, title in spline.END_CHOICES:
                _item(p, ends, mode + "_" + value, title,
                      lambda m=mode, v=value, s=source: set_mode(m, v, s),
                      checked=current == value)
            if current in spline.MATCHES:
                ends.addSeparator()
                _item(p, ends, "pick_" + source, "Select Support",
                      lambda s=source: spline._arm_edge(p, s))
    _item(p, menu, "spline_comb", "Show Curvature Comb", p.fields["comb"].click,
          checked=p.value("comb"))
    menu.addSeparator()
