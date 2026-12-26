"""Expose the active command's actual selection actions in the viewport menu."""
from .pick_controls import show_options
from .selection_art import option_icon


def add_selection_actions(w, menu):
    p = w.editor
    bar = w.intent
    if p is None or getattr(p, "applied", False):
        return
    target = bar.target if not bar.isHidden() else None
    source = bar.source_row() if target else bar.pointer.source
    if source is None or source.panel is not p:
        return
    epoch = (w.doc.owner, w.doc.revision, w.doc.work)
    field = target.field if target else None
    dark = w.tabs.dark

    def guard(callback):
        def invoke(checked=False):
            if (w.editor is not p or getattr(p, "applied", False)
                    or epoch != (w.doc.owner, w.doc.revision, w.doc.work)
                    or (target and (bar.target is not target or target.field != field))
                    or (not target and bar.pointer.source is not source)):
                w.prompt.setText("The selection has changed. Pick again.")
                return
            callback()
        return invoke

    if target and target.family not in ("composite", "path_input"):
        box = bar.rule
        # An explicit member menu retargets its seed to the pointed geometry.
        # A duplicate global submenu here would retain the previous seed.
        if box.count() > 1 and not menu.property("memberRules"):
            rules = menu.addMenu(box.itemIcon(box.currentIndex()), bar.kind.text())
            rules.setObjectName(p.kind + "_rules")
            for i in range(box.count()):
                rule = box.itemData(i)
                action = rules.addAction(box.itemIcon(i), box.itemText(i),
                                         guard(lambda key=rule: target.choose_rule(key)))
                action.setObjectName("rule_" + rule)
                action.setCheckable(True)
                action.setChecked(i == box.currentIndex())
        if not bar.reverse.isHidden():
            action = menu.addAction(option_icon("reverse", dark), "Reverse Direction", guard(bar.flip))
            action.setCheckable(True)
            action.setChecked(bar.reverse.isChecked())
        if not bar.back.isHidden():
            menu.addAction(option_icon("back", dark), "Remove Last Pick",
                           guard(target.remove_last)).setEnabled(bar.back.isEnabled())
    action = menu.addAction(option_icon("selection_options", dark), "Selection Options…",
                            guard(lambda: show_options(source, arm=False)))
    action.setObjectName("active_input_options")
    menu.addSeparator()
