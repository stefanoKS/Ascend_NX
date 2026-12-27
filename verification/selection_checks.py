"""Exercise command-local input controls on the same part used for base trials.

The report records the startup configuration. Hidden rows and commands outside
PART_COMMANDS remain untested by this check. It carries no private model data.
"""
import FreeCAD  # The host resets __main__ on first import. Initialize it first.
import Part
from collections import Counter
import json
from pathlib import Path
import sys

from PySide6.QtCore import QCoreApplication, QEvent, Qt, qVersion
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu, QPushButton

from ui.selection.field_rows import FieldRow
from ui.selection.intent_bar import SelectRow
from ui.parameters.reference_steps import ReferenceStep
from .base_trials import PART_COMMANDS, NAMES, TABS, paths, Window, fixture, close_window, flush
from .snapshot import ROOT, fingerprint


def _items(box):
    """Read stable IDs and check the artwork seen in the actual menu."""
    result = []
    for i in range(box.count()):
        value = box.itemData(i)
        if box.itemIcon(i).isNull():
            raise AssertionError(f"Missing {box.accessibleName()} icon for {value}")
        result.append(value)
    return result


def _filters(dialog, catalog):
    values = _items(dialog.type)
    for index, kind in enumerate(values):
        dialog.type.setCurrentIndex(index)
        if dialog.subtype.count() > 1:
            subs = _items(dialog.subtype)
            catalog[kind] = [dialog.subtype.itemText(i) for i, sub in enumerate(subs) if sub]
    return values


def _state(panel, key):
    w = panel.window
    return (w.filter.currentData(), w.selection.scope.currentData(), w.selection.priority.currentData(),
            w.intent.rule.currentData(), repr(panel.value(key)) if key in panel.fields else None)


def open_options(p, row):
    """Exercise the visible route, including an intermediate snap menu."""
    if row.more.icon().isNull() or row.target.icon().isNull():
        raise AssertionError(f"Missing input artwork on {p.kind}.{row.key}")
    row.more.click()
    flush()
    modes = []
    if p.kind == "studio_spline" and row.key == "points":
        # The point collector offers the snap menu first. Inspect every snap
        # symbol, then exercise the same full options window as other rows.
        from ui.commands.curves.spline_snap_bar import MODES
        menu = row.more.findChild(QMenu, "spline_snap_choices")
        if not menu or not menu.isVisible():
            raise AssertionError("Snap Point menu did not open")
        choices = {a.objectName(): a for a in menu.actions() if a.objectName()}
        for mode in MODES:
            if choices["snap_" + mode].icon().isNull():
                raise AssertionError("Missing snap symbol for " + mode)
        modes = list(MODES)
        action = choices["snap_selection_options"]
        QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(action).center())
        flush()
    dialog = getattr(row, "options_dialog", None)
    if dialog is None or not dialog.isVisible():
        raise AssertionError(f"Selection Options did not open for {p.kind}.{row.key}")
    return dialog, modes


def _step(p, row, catalog):
    title = row.title if isinstance(row, SelectRow) else row.text()
    data = {"input":row.key, "label":title, "control":type(row).__name__, "opened":False}
    if row.isHidden() or not row.more.isVisible() or not row.more.isEnabled():
        return data
    dialog, modes = open_options(p, row)
    if modes:
        data["snap_modes"] = modes
    try:
        initial = _state(p, row.key)
        _items(dialog.priority)
        _items(dialog.scope)
        data.update(opened=True, types=_filters(dialog, catalog), rules={}, rule_types={})
        if dialog.rule:
            for i, key in enumerate(_items(dialog.rule)):
                dialog.rule.setCurrentIndex(i)
                data["rules"][key] = list(dialog.modifiers)
                data["rule_types"][key] = _filters(dialog, catalog)
        data["references"] = dialog.candidates.count() if dialog.candidates else 0
    finally:
        dialog.reject()
    flush()
    if p.window.editor is not p:
        raise AssertionError(f"Closing options ended the command {p.kind}")
    if _state(p, row.key) != initial:
        raise AssertionError(f"Closing options changed the input or filters on {p.kind}.{row.key}")
    return data


def inspect_commands(keys=PART_COMMANDS):
    app = QApplication.instance() or QApplication([])
    doc = fixture()
    window = Window(doc)
    window.resize(1480, 860)
    window.show()
    window.view.fit()
    flush()
    start = doc.state(), doc.depth
    result = {}
    locations = paths(TABS, NAMES)
    catalog = {}
    try:
        for key in keys:
            print("Checking", key, flush=True)
            window.select("")
            window.command(key)
            flush()
            p = window.editor
            if p is None or p.kind != key:
                raise AssertionError(f"{key} did not open")
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            rows = [r for cls in (FieldRow, SelectRow, ReferenceStep) for r in p.findChildren(cls)]
            data = result[key] = dict(title=NAMES[key], locations=locations.get(key, []),
                                      inputs=[], separate_actions=[])
            for b in p.findChildren(QPushButton):
                if (b.isVisible() and b.text().lower().startswith(("pick ", "select ", "specify "))
                        and not isinstance(b.parentWidget(), SelectRow)):
                    data["separate_actions"].append(b.text())
                    if b.icon().isNull():
                        raise AssertionError(f"Missing shortcut icon on {key} · {b.text()}")
            for row in rows:
                data["inputs"].append(_step(p, row, catalog))
            window.cancel()
            flush()
            if window.editor or (doc.state(), doc.depth) != start:
                raise AssertionError(f"{key} changed the model on Cancel")
            if not window.intent.isHidden() or not window.intent.pointer.isHidden():
                raise AssertionError(f"{key} left an active picker over the next command")
    finally:
        close_window(window)
    all_rows = [row for data in result.values() for row in data["inputs"]]
    seen = [row for row in all_rows if row["opened"]]
    stats = dict(commands=len(result), constructed=len(all_rows), opened=len(seen),
                 shortcut_buttons=sum(len(data["separate_actions"]) for data in result.values()),
                 distinct_shortcuts=len({v for data in result.values() for v in data["separate_actions"]}),
                 commands_with_dialog=sum(any(r["opened"] for r in data["inputs"])
                                          for data in result.values()),
                 rule_rows=sum(bool(r["rules"]) for r in seen),
                 rules=dict(sorted(Counter(rule for row in seen for rule in row["rules"]).items())))
    return {"commands":result, "subtypes":catalog, "summary":stats}


def main():
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / ".runtime" / "selection-check.json"
    if dest.suffix.lower() != ".json" or dest.exists():
        raise ValueError("Choose a new JSON destination")
    source = fingerprint(ROOT)
    report = inspect_commands()
    if fingerprint(ROOT) != source:
        raise AssertionError("Source changed during inspection. Run on a stable build.")
    report.update(command=r".\run.cmd check-picks", source_sha256=source,
                  freecad=FreeCAD.Version()[:4], qt=qVersion(), occt=Part.OCC_VERSION)
    with dest.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    print(report["summary"], flush=True)


if __name__ == "__main__":
    main()
