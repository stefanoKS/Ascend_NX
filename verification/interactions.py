"""Trace the real Qt menus, then open and cancel the datum and relation windows.

Use run.cmd check-ui FILE.json. Dispatch tracing ends at Window.command, so file
operations, modeling and other edits cannot run as a side effect of inspection.
The independent panel trials below run with normal dispatch restored.
"""
import FreeCAD  # FreeCAD initializes __main__ on its first import.
import Part
import json
import sys
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, Qt, qVersion
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from assembly.solver import KINDS
from core.geometry_datums import METHODS
from core.frames import ABS
from core.options import MODES, WCS_MODES
from ui.shell.language import japanese
from ui.shell.ribbon import paths
from ui.style import icon
from ui.window import Window, NAMES, TABS
from .snapshot import ROOT, fingerprint


def pump():
    for _ in range(2):
        QApplication.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)


def children(menu, path=()):
    for item in menu.actions():
        if item.menu():
            yield from children(item.menu(), (*path, item.text()))
        elif not item.isSeparator():
            yield path, item


def has_icon(item):
    return not item.icon().pixmap(24, 24).isNull()


def accept_sketch_support(w):
    task = w.editor
    if not task or task.kind != "sketch" or not task.set_value("plane", "ABS.XY"):
        raise AssertionError("The sketch attachment is missing")
    QTest.mouseClick(task.ok, Qt.LeftButton)
    pump()
    if w.command_host.isVisible() or w.tabs.key(w.tabs.currentIndex()) != "Sketch":
        raise AssertionError("The contextual Sketch tab is missing")


def record_routes(w):
    """Activate every entry in Menu (including the contextual Sketch tab)."""
    where = paths(TABS, NAMES)
    data = {}
    labels = w.finder.completer().model().stringList()
    for key, title in NAMES.items():
        assert all(not icon(key, night).pixmap(24, 24).isNull() for night in (False, True)), key
        data[key] = dict(title=title, ja=japanese(title), paths=where.get(key, []), menu=[],
                         finder=next((s for s in labels if w.lookup.get(s.lower()) == key), ""))
    w.command("sketch")
    pump()
    accept_sketch_support(w)
    menu = w.menu_button.menu()
    menu.aboutToShow.emit()
    trials = []
    def check(key, action):
        trials.clear()
        action.trigger()
        if trials != [key]:
            raise AssertionError((key, action.text(), trials))
    w.command = trials.append
    try:
        for path, action in children(menu):
            key = action.data()
            if key in data:
                check(key, action)
                assert has_icon(action), (key, "Menu icon")
                data[key]["menu"].append(path)
        for path, action in children(w.file_button.menu()):
            if action.text() not in NAMES.values():
                continue
            trials.clear()
            action.trigger()
            if len(trials) != 1 or NAMES[trials[0]] != action.text():
                raise AssertionError((action.text(),trials))
            data[trials[0]]["menu"].append(("File", *path))
        for key, entry in data.items():
            target = entry["finder"]
            if target:
                trials.clear()
                w.search(target)
                if trials == [key]:
                    entry["finder_verified"] = True
        for key in ("new", "open", "save", "undo", "redo"):
            trials.clear()
            w.quick[key].click()
            assert trials == [key], key
            data[key]["quick_access"] = True
    finally:
        del w.command
        w.cancel()
        pump()
    missing = sorted(k for k in where if not data[k]["menu"])
    if missing:
        raise AssertionError(("Commands missing from Menu", missing))
    missing = sorted(k for k, entry in data.items() if not entry.get("finder_verified"))
    if missing:
        raise AssertionError(("No distinct finder route", missing))
    return data


def record_bar(w):
    trials = []
    w.command = trials.append
    try:
        for key, button in w.view_toolbar.buttons.items():
            trials.clear()
            assert has_icon(button), key
            button.click()
            if trials != [key]:
                raise AssertionError((key, trials))
    finally:
        del w.command
        w.view_toolbar.sync()
    return list(w.view_toolbar.buttons)


def capture_menus(w):
    """Use physical Qt button events at projected points on the synthetic stock."""
    v = w.view
    before = w.doc.state(), w.doc.depth
    w.command("navigator_part")
    w.select("")
    v.orient(ABS)
    v.fit()
    pump()
    point = v.project((7, 3, 12)).toPoint()
    blank = QPoint(30, v.height()-46)
    menus = {}

    def context(label, widget=v, pos=blank, modifiers=Qt.NoModifier):
        QTest.mouseClick(widget, Qt.RightButton, modifiers, pos)
        pump()
        popup = w.popup
        if not popup or not popup.isVisible():
            raise AssertionError(("No shortcut menu", label))
        menus[label] = [dict(path=list(path), label=action.text().replace("&&","&"),
                             enabled=action.isEnabled())
                        for path, action in children(popup) if action.text()]
        popup.close()
        pump()
        assert menus[label], label

    context("Background")
    context("Body", pos=point)
    context("View popup", pos=point, modifiers=Qt.ControlModifier)
    context("Part Navigator columns", w.tree.header().viewport(), QPoint(34,8))
    for route, title in (("plane", "Active command"), ("sketch", "Sketch")):
        w.select("")
        w.command(route)
        pump()
        if route == "sketch":
            context("Create Sketch")
            accept_sketch_support(w)
        context(title)
        w.cancel()
        pump()
    assert (w.doc.state(), w.doc.depth) == before
    return menus


def trials(w):
    d = w.doc
    d.redo()
    w.sync()
    w.select("")
    w.command("fit")
    pump()
    before = d.state(), d.depth
    result = {}

    def complete(key, title, method=""):
        panel = w.editor
        assert panel is not None and w.command_host.isVisible(), (key, w.prompt.text())
        if method:
            assert panel.mode.currentData() == method, (key, panel.mode.currentData())
            assert not panel.mode.itemIcon(panel.mode.currentIndex()).pixmap(28, 28).isNull(), key
        visible = []
        for name, value in panel.fields.items():
            controls = value if isinstance(value, (list,tuple)) else [value]
            if any(callable(getattr(c,"isVisible",None)) and c.isVisible() for c in controls):
                visible.append(name)
        result[key] = dict(title=title, panel=type(panel).__name__, fields=sorted(panel.fields),
                           visible=visible)
        panel.cancel.click()
        pump()
        assert w.editor is None and (d.state(), d.depth) == before, key

    from ui.parameters.datum_methods import frame_modes
    opening = {method: (title, "") for method, title in frame_modes("plane")}
    options = {**MODES, "plane": opening, "wcs": WCS_MODES}
    for family, modes in options.items():
        for mode, (name, _) in modes.items():
            key = family + "/" + mode
            w.select("")
            w.search(NAMES[family]+" / "+name)
            pump()
            complete(key, name, mode)
    for family, names in METHODS.items():
        for method in names:
            w.select("")
            w.search(NAMES[family.removeprefix("geometry_")]+" / "+method)
            pump()
            complete(family+"/"+method, method, method)
    for route, tab in (("constraint", "Assembly"), ("boolean", "Modeling")):
        w.tabs.setCurrentIndex(next(i for i in range(w.tabs.count()) if w.tabs.key(i) == tab))
        pump()
        menu = w.ribbon_buttons[route].menu()
        choices = dict((item.data(), item) for _, item in children(menu) if item.data())
        expected = (*KINDS,"Align/Lock") if route == "constraint" else ("Unite","Subtract","Intersect")
        assert set(choices) == {route+"/"+name for name in expected}, choices.keys()
        for key, item in choices.items():
            w.select("")
            assert has_icon(item), key
            item.trigger()
            pump()
            complete(key, item.text())
    return result


def inspect_window():
    app = QApplication.instance() or QApplication([])
    w = Window()
    # A non-empty undo and redo stack makes both history buttons actionable.
    w.doc.create("curve_line", "Rail", x=0, y=0, z=0, x2=80, y2=0, z2=0)
    w.doc.create("block", "Stock", length=15, width=6, height=12)
    w.doc.undo()
    w.sync()
    w.resize(1500, 860)
    w.show()
    pump()
    try:
        data = record_routes(w)
        opened = trials(w)
        return dict(commands=data, opened=opened, toolbar=record_bar(w), context=capture_menus(w))
    finally:
        if w.editor:
            w.cancel()
        w.doc.saved = w.doc.state()
        w.close()
        w.deleteLater()
        pump()


def main():
    destination = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT/".runtime"/"ui-check.json"
    if destination.suffix.lower() != ".json" or destination.exists():
        raise ValueError("Choose a new JSON destination")
    source = fingerprint(ROOT)
    report = inspect_window()
    rows = list(report["commands"].values())
    report["summary"] = dict(commands=len(rows), menu=sum(bool(x["menu"]) for x in rows),
        finder=sum(bool(x.get("finder_verified")) for x in rows), opened=len(report["opened"]),
        entries=sum(len(x["menu"]) for x in rows))
    report.update(command=r".\run.cmd check-ui", source_sha256=source,
                  freecad=FreeCAD.Version()[:4], qt=qVersion(), occt=Part.OCC_VERSION)
    if fingerprint(ROOT) != source:
        raise AssertionError("The source changed during the check. Run again.")
    with destination.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(report,stream,indent=2,ensure_ascii=False)
        stream.write("\n")
    print(report["summary"],flush=True)


if __name__ == "__main__":
    main()
