r"""Optional offscreen U12 datum input evidence. Run at the checkout root.

    .runtime\FreeCAD_26.3-Windows-x86_64\bin\python.exe -IB docs\usability\datum_inputs.py .runtime\datum-inputs.json

Use a new destination under an existing scratch folder. No profile is reused.
Run only on an unchanged source tree with a provisioned pinned runtime.
The report describes the menus offered by the UI on a synthetic fixture.
It does not prove every geometry will be accepted or compare against live NX.
"""
from pathlib import Path
import os
import sys


def prepare():
    root = Path.cwd()
    runtime = root / ".runtime" / "FreeCAD_26.3-Windows-x86_64"
    if len(sys.argv) != 2 or sys.argv[1] in ("-h", "--help"):
        raise SystemExit(__doc__)
    dest = Path(sys.argv[1]).resolve()
    if dest.exists() or dest.suffix.lower() != ".json" or not dest.parent.is_dir():
        raise SystemExit("Choose a new JSON file in an existing scratch folder.")
    if not (root / "src/ui/editor.py").is_file() or not (runtime / "bin/python.exe").is_file():
        raise SystemExit("Run from the repository root using its pinned FreeCAD Python.")
    from tempfile import TemporaryDirectory
    home = TemporaryDirectory(prefix="datum-profile-", dir=dest.parent)
    for key in ("TEMP", "TMP", "FREECAD_USER_HOME", "APPDATA", "LOCALAPPDATA"):
        os.environ[key] = home.name
    os.environ["PATH"] = str(runtime / "bin") + os.pathsep + os.environ["PATH"]
    plugins = runtime / "lib/qt6/plugins"
    os.environ.update(QT_PLUGIN_PATH=str(plugins), QT_QPA_PLATFORM="offscreen",
                      QT_QPA_PLATFORM_PLUGIN_PATH=str(plugins / "platforms"))
    sys.path[:0] = [str(root / "src"), str(root)]
    return home, dest


if __name__ == "__main__":
    _profile, _output = prepare()

import FreeCAD
import Part
from collections import Counter
import json
from PySide6.QtCore import QCoreApplication, QEvent, Qt, qVersion
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QDialogButtonBox, QLabel, QPushButton

from ui.editor import value_of
from ui.parameters.reference_steps import ReferenceStep
from verification.base_trials import Window, close_window, fixture, flush
from verification.selection_checks import _filters, _items
from verification.snapshot import ROOT, fingerprint


FAMILIES = ("plane", "axis", "point", "csys", "wcs")


def check(result, *where):
    if not result:
        raise AssertionError(" / ".join(map(str, where)))


def click(button):
    check(button.isEnabled() and button.isVisible(), "Unavailable button", button.accessibleName())
    check(button.visibleRegion().contains(button.rect().center()), "Obscured", button.accessibleName())
    QTest.mouseClick(button, Qt.LeftButton)
    flush()


def choose(box, data):
    """Exercise the real popup, including its scrollable last row."""
    index = box.findData(data)
    check(index >= 0, "Missing choice", data)
    box.showPopup()
    flush()
    view = box.view()
    item = view.model().index(index, 0)
    view.scrollTo(item, view.ScrollHint.PositionAtCenter)
    flush()
    center = view.visualRect(item).center()
    check(view.viewport().rect().contains(center), "Invisible choice", data)
    QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=center)
    flush()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


def selection(w):
    return (w.filter.currentData(), w.filters.snapshot(), w.selection.scope.currentData(),
            w.selection.priority.currentData())


def state(p):
    # Frame editors don't have Task.value(). Capture both editor types
    # independently of the dialog and of text in its temporary controls.
    return (p.mode.currentData(), p.active, selection(p.window), p.window.intent.rule.currentData(),
            {key:value_of(field) for key,field in p.fields.items()},
            {key:row.box.currentIndex() for key,row in p.steps.items()},
            p.window.doc.state(), p.window.doc.depth)


def fields(p):
    labels = {}
    choices = {}
    for key, field in p.fields.items():
        if key in ("method", "name") or key in p.steps:
            continue
        box = field[0] if isinstance(field, (tuple, list)) else field
        if not box.isVisibleTo(p):
            continue
        if isinstance(box, QCheckBox):
            name = box.text()
        elif hasattr(p.form, "labelForField"):
            label = p.form.labelForField(box)
            name = label.text() if label else box.accessibleName()
        else:
            # XYZ controls live inside nested horizontal layouts.
            outer = box
            while outer and p.form.indexOf(outer) < 0:
                outer = outer.parentWidget()
            index = p.form.indexOf(outer) if outer else -1
            label = p.form.itemAt(index-1).widget() if index > 0 else None
            name = label.text() if isinstance(label, QLabel) else box.accessibleName()
        check(bool(name), "Field without a title", p.kind, key)
        labels[key] = " ".join(name.split())
        if isinstance(box, QComboBox):
            choices[key] = [box.itemText(i) for i in range(box.count())]
    return labels, choices


def inspect_row(p, row, subtypes, stats):
    check(isinstance(row, ReferenceStep), p.kind, row.key, "Unexpected input widget")
    record = dict(input=row.key, label=row.text(), control="ReferenceStep", opened=False)
    if not row.more.isVisibleTo(p) or not row.more.isEnabled():
        return record
    check(not row.more.icon().isNull() and not row.target.icon().isNull(), "Missing art", p.kind,row.key)
    p.scroll.ensureWidgetVisible(row.more)
    flush()
    click(row.more)
    dialog = getattr(row, "options_dialog", None)
    check(dialog and dialog.isVisible() and dialog.key == row.key, "Options did not open",p.kind,row.key)
    # Opening a picker arms the input and can set its active tool filter.
    # Only the staged edits below must be discarded by the child Cancel.
    initial = state(p)
    check(p.active == row.key, "Wrong active reference", p.kind, row.key)
    record.update(opened=True, types=_filters(dialog, subtypes), rules={}, rule_types={})
    # Exercise a real subtype when any category offers one. Do not commit it.
    for i, kind in enumerate(record["types"]):
        if kind in subtypes:
            dialog.type.setCurrentIndex(i)
            if dialog.subtype.count() > 1:
                dialog.subtype.setCurrentIndex(1)
                stats["subtypes_staged"] += 1
                break
    if dialog.rule:
        for i, key in enumerate(_items(dialog.rule)):
            dialog.rule.setCurrentIndex(i)
            record["rules"][key] = list(dialog.modifiers)
            record["rule_types"][key] = _filters(dialog,subtypes)
    for box in (dialog.scope,dialog.priority):
        values = _items(box)
        check(len(values)>1, "Missing scope or priority", p.kind, row.key)
        box.setCurrentIndex((box.currentIndex()+1) % len(values))
    candidates = dialog.candidates
    record["references"] = candidates.count() if candidates else 0
    if candidates:
        available = [i for i in range(candidates.count()) if candidates.item(i).data(Qt.UserRole)]
        record["named"] = len(available)
        other = next((i for i in available if i != candidates.currentRow()), None)
        if other is not None:
            candidates.setCurrentRow(other)
            stats["alternate_references_staged"] += 1
    flush()
    check(initial == state(p), "Staged controls leaked before Cancel",p.kind,row.key)
    click(dialog.actions.button(QDialogButtonBox.Cancel))
    check(p.window.editor is p and p.isVisible(), "Options closed command",p.kind,row.key)
    check(initial == state(p), "Options Cancel changed model, reference or filter",p.kind,row.key)
    stats["staged_cancels"] += 1
    return record


def visible(p):
    return {key:row for key,row in p.steps.items() if row.isVisibleTo(p)}


def branches(p, data, subtypes, stats):
    """Expose conditional reference rows in the on-curve methods."""
    base = set(visible(p))
    for control in ("location", "curve_direction"):
        box = p.fields.get(control)
        if not isinstance(box,QComboBox) or not box.isVisibleTo(p):
            continue
        initial = box.currentData()
        for i in range(box.count()):
            choice = box.itemData(i)
            if choice == initial:
                continue
            p.scroll.ensureWidgetVisible(box)
            flush()
            choose(box,choice)
            check(box.currentData() == choice, "Wrong conditional choice",p.kind,control,choice)
            targets = [row for key,row in visible(p).items() if key not in base]
            labels, _ = fields(p)
            extra = {k:v for k,v in labels.items() if k not in data["fields"]}
            if targets or extra:
                entry = dict(when={control:choice}, fields=extra,
                             inputs=[inspect_row(p,row,subtypes,stats) for row in targets])
                data.setdefault("branches",[]).append(entry)
        p.scroll.ensureWidgetVisible(box)
        flush()
        choose(box,initial)


def inspect():
    app = QApplication.instance() or QApplication([])
    check(app.platformName()=="offscreen", "Requires isolated offscreen Qt")
    doc = fixture()
    w = Window(doc)
    w.resize(1480,860)
    w.show()
    w.view.fit()
    flush()
    baseline = doc.state(), doc.depth
    before = selection(w)
    methods = {}
    subtypes = {}
    stats = Counter()
    families = {}
    try:
        for family in FAMILIES:
            w.select("")
            w.command(family)
            flush()
            first = w.editor.mode
            choices = [(first.itemData(i),first.itemText(i)) for i in range(first.count())]
            families[family] = len(choices)
            for i,(key,title) in enumerate(choices):
                if i:
                    w.select("")
                    w.command(family)
                    flush()
                editor = ("geometry_" if key.startswith("support/") else "") + family
                method = key.removeprefix("support/")
                route = editor+"/"+method
                print("Checking",route,flush=True)
                check(route not in methods,"Duplicate method",route)
                choose(w.editor.mode,key)
                p = w.editor
                check(p and p.isVisible() and p.kind==editor and p.mode.currentData()==method,
                      "Wrong editor after method click",route)
                data = methods[route] = dict(title=title,family=family,inputs=[])
                labels, options = fields(p)
                data["fields"] = labels
                if options:
                    data["choices"] = options
                actions = [button for button in p.findChildren(QPushButton)
                           if button.isVisibleTo(p) and button.text().lower().startswith(("pick ", "select "))]
                if actions:
                    data["separate_actions"] = [button.text() for button in actions]
                    missing = [button.text() for button in actions if button.icon().isNull()]
                    if missing:
                        data["missing_shortcut_art"] = missing
                for row in visible(p).values():
                    data["inputs"].append(inspect_row(p,row,subtypes,stats))
                branches(p,data,subtypes,stats)
                check((doc.state(),doc.depth)==baseline,route,"Preview committed early")
                click(p.cancel)
                check(not w.editor and not w.command_host.isVisible(),route,"Command stayed open")
                check(not w.intent.isVisible() and not w.intent.pointer.isVisible(),route,"Stale picker")
                check((doc.state(),doc.depth)==baseline,route,"Cancel changed model or history")
                check(selection(w)==before,route,"Command Cancel changed filters")
                stats["command_cancels"] += 1
    finally:
        close_window(w)
    rows = [r for m in methods.values() for r in m["inputs"]]
    conditional = [r for m in methods.values() for b in m.get("branches",[]) for r in b["inputs"]]
    stats.update(methods=len(methods),startup_rows=len(rows),opened=sum(r["opened"] for r in rows),
                 with_options=sum(any(r["opened"] for r in m["inputs"]) for m in methods.values()),
                 conditional_rows=len(conditional),conditional_opened=sum(r["opened"] for r in conditional),
                 rule_rows=sum(bool(r.get("rules")) for r in rows+conditional),
                 missing_shortcut_art=sum(len(m.get("missing_shortcut_art",())) for m in methods.values()),
                 shortcut_buttons=sum(len(m.get("separate_actions",())) for m in methods.values()))
    check(families == dict(plane=27, axis=18, point=25, csys=18, wcs=12),
          "Method register changed. Review coverage before publishing.", families)
    check(stats["staged_cancels"]==stats["opened"]+stats["conditional_opened"],"Missing option checks")
    return dict(methods=methods, stats={**stats,"families":families}, subtypes=subtypes)


def main(dest):
    source = fingerprint(ROOT)
    report = inspect()
    check(source==fingerprint(ROOT),"Build changed during inspection")
    report = dict(source_sha256=source,**report,freecad=FreeCAD.Version()[:4],qt=qVersion(),occt=Part.OCC_VERSION)
    with dest.open("x",encoding="utf8",newline="\n") as stream:
        json.dump(report,stream,ensure_ascii=False,separators=(",",":"))
        stream.write("\n")
    print(report["stats"],flush=True)


if __name__ == "__main__":
    with _profile:
        main(_output)
