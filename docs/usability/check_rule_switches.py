"""Exercise OK, reopen and Cancel on the measured part inputs with rules.

The selection options are accepted inside a disposable command. The feature
itself is never committed. Supply a new JSON filename. Use the pinned Python
with an isolated offscreen profile as in verification/README.md.
"""
import FreeCAD  # Initialize the pinned CAD runtime before Qt.
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from check_optional_inputs import (
    _Section, available, change, FieldRow, ReferenceStep, SelectRow, ROOT,
    QApplication, Window, close_window, fingerprint, fixture, flush,
)
from PySide6.QtCore import Qt, qVersion
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox


def press(button):
    assert available(button), "Required action unavailable"
    QTest.mouseClick(button, Qt.LeftButton)
    flush()


def scenarios(source, paths):
    for filename in paths:
        record = json.loads(filename.read_text(encoding="utf8"))
        assert source == record["source_sha256"]
        for key, cmd in record["commands"].items():
            for row in cmd["inputs"]:
                if row.get("rules"):
                    yield key, row, cmd.get("actions", [])[:row.get("after", 0)]


def activate(panel, actions):
    for action in actions:
        if action.startswith("expand="):
            label = action.partition("=")[-1]
            section, = (s for s in panel.findChildren(_Section) if s.text() == label and available(s))
            if not section.isChecked():
                section.click()
        else:
            assert change(panel, action), (panel.kind, action)
        flush()


def open_options(panel, row):
    control, = (r for cls in (FieldRow, ReferenceStep, SelectRow) for r in panel.findChildren(cls)
                if cls.__name__ == row["control"] and r.key == row["input"] and available(r.more))
    press(control.more)
    options = control.options_dialog
    assert options and options.isVisible() and options.rule
    assert [options.rule.itemData(i) for i in range(options.rule.count())] == list(row["rules"])
    return options


def trial(window, doc, key, row, actions, name):
    window.select("")
    before = doc.state(), doc.depth
    filters = window.filter.currentData(), window.selection.scope.currentData(), window.selection.priority.currentData()
    window.command(key)
    flush()
    p = window.editor
    try:
        assert p and p.kind == key
        activate(p, actions)
        options = open_options(p, row)
        index = options.rule.findData(name)
        assert index >= 0 and not options.rule.itemIcon(index).isNull()
        options.rule.setCurrentIndex(index)
        flush()
        assert options.rule.currentData() == name
        accepted = []
        options.accepted.connect(lambda: accepted.append(True))
        press(options.actions.button(QDialogButtonBox.Ok))
        assert accepted, "Options were not accepted"
        assert window.editor is p and (doc.state(), doc.depth) == before
        # The chosen rule can move to a different row. Clicking the original
        # row again would deliberately change the selection mode.
        bar = window.intent
        assert bar.target and bar.rule.currentData() == name, (key, name, bar.rule.currentData())
        field = bar.target.field
        source = bar.source_row()
        press(bar.options)
        reopened = source.options_dialog
        assert reopened.isVisible() and reopened.rule.currentData() == name
        press(reopened.actions.button(QDialogButtonBox.Cancel))
        assert window.editor is p and bar.rule.currentData() == name
        return field
    finally:
        if window.editor is p and p:
            press(p.cancel)
        assert window.editor is None
        assert (doc.state(), doc.depth) == before, "Command cancellation changed history"
        assert not window.intent.isVisible() and not window.intent.pointer.isVisible()
        assert filters == (window.filter.currentData(), window.selection.scope.currentData(),
                           window.selection.priority.currentData()), "Filter not restored"


def run(paths):
    app = QApplication.instance() or QApplication([])
    source = fingerprint(ROOT)
    doc = fixture()
    window = Window(doc)
    window.resize(1480, 940)
    window.show()
    window.view.fit()
    flush()
    visits = []
    try:
        for key, row, actions in scenarios(source, paths):
            for name in row["rules"]:
                print(key, row["input"], name, flush=True)
                field = trial(window, doc, key, row, actions, name)
                visits.append(dict(command=key, field=row["input"], rule=name, active_field=field))
    finally:
        close_window(window)
    assert fingerprint(ROOT) == source
    print("Checked", len(visits), "option changes")
    return dict(source_sha256=source, qt=qVersion(), checks=visits,
                summary=dict(accepted_and_reopened=len(visits),
                             retargeted=sum(v["field"] != v["active_field"] for v in visits),
                             commands=len({v["command"] for v in visits})),
                scope="Choose each listed rule via the input ellipsis. Reopen the active Selection Options "
                      "from the viewport bar, cancel and check filters, history and document. The enclosing "
                      "feature is never committed. This trial does not validate each geometric result.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--picks", type=Path, default=HERE / "evidence/U12-picks.json")
    parser.add_argument("--optional", type=Path, default=HERE / "evidence/U12-optional.json")
    args = parser.parse_args()
    out = args.out
    if out.exists() or out.suffix.lower() != ".json":
        raise ValueError("Use a new .json file")
    result = run((args.picks, args.optional))
    with out.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
