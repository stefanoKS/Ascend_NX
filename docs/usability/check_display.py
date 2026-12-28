"""Observe command panels, rule menus and the five method families in both languages.

Use a disposable profile, pinned FreeCAD Python and a new directory. This
script never changes the Windows theme, display scale or real mouse position.
"""
import FreeCAD
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
from PySide6.QtCore import Qt, QObject, QEvent, qVersion
from PySide6.QtWidgets import QApplication, QWidget, QDialogButtonBox
from shiboken6 import isValid
from verification.selection_checks import (fixture, Window, flush, close_window, open_options,
                                           SelectRow, FieldRow, ReferenceStep)
from verification.snapshot import fingerprint

COMMANDS = ("extrude", "revolve", "sweep", "swept", "through_curves", "curve_mesh",
            "law_extension", "thicken", "fillet", "chamfer", "extract_geometry", "extend_sheet",
            "composite", "bridge", "divide_curve", "move_face", "plane", "sketch", "studio_spline")
FAMILIES = ("plane", "axis", "point", "csys", "wcs")


class Invisible(QObject):
    def eventFilter(self, target, event):
        if (event.type() in (QEvent.Polish, QEvent.Show) and isinstance(target, QWidget)
                and target.isWindow() and not target.testAttribute(Qt.WA_DontShowOnScreen)):
            target.setAttribute(Qt.WA_DontShowOnScreen)
        return False


def save(widget, folder, name):
    image = widget.grab()
    assert not image.isNull() and image.save(str(folder / (name + ".png")))


def check_methods(w, folder, palette):
    datum = {}
    for family in FAMILIES:
        w.select("")
        w.command(family)
        flush()
        box = w.editor.mode
        items = []
        for i in range(box.count()):
            assert not box.itemIcon(i).isNull(), (family, i)
            items.append(dict(key=box.itemData(i), label=box.itemText(i)))
        assert len(items) == len({item["key"] for item in items}) and items
        datum[family] = dict(items=items)
        w.cancel()
        flush()
    return dict(datum=datum)


def check_panel(w, folder, kind, palette):
    w.select("")
    w.command(kind)
    flush()
    p = w.editor
    assert p and p.kind == kind, (kind, w.prompt.text())
    host = w.command_host
    sizes = []
    for width, height in ((330, 560), (396, 712)):
        host.resize(width, height)
        flush()
        sizes.append(dict(width=host.width(), height=host.height(),
                          overflow=p.scroll.horizontalScrollBar().maximum()))
        if width == 330:
            save(host, folder, kind + "-" + palette)
    inputs = []
    for cls in (SelectRow, FieldRow, ReferenceStep):
        for row in p.findChildren(cls):
            if not row.more.isVisible() or not row.more.isEnabled():
                continue
            p.scroll.ensureWidgetVisible(row)
            flush()
            box, modes = open_options(p, row)
            assert box.isVisible(), (kind, row.key)
            try:
                n = box.rule.count() if box.rule else 0
                for i in range(n):
                    assert not box.rule.itemIcon(i).isNull(), (kind, row.key, i)
                inputs.append(dict(name=row.key, rule_count=n, type_count=box.type.count()))
                if modes:
                    inputs[-1]["snap_modes"] = modes
                if n and not any(x["rule_count"] for x in inputs[:-1]):
                    save(box, folder, kind + "-" + palette + "-options")
            finally:
                box.actions.button(QDialogButtonBox.Cancel).click()
                flush()
            assert w.editor is p and (not isValid(box) or not box.isVisible())
    w.cancel()
    flush()
    assert w.editor is None
    return dict(palette=palette, command=kind, sizes=sizes, inputs=inputs)


def run(folder):
    app = QApplication.instance() or QApplication([])
    assert __debug__ and app.platformName() in ("offscreen", "windows")
    gate = Invisible()
    if app.platformName() == "windows":
        app.installEventFilter(gate)
    folder.mkdir(exist_ok=False)
    source = fingerprint(ROOT)
    doc = fixture()
    w = Window(doc)
    w.resize(1480, 895)
    w.show()
    flush()
    before = doc.state(), doc.depth
    methods, visits = {}, []
    try:
        for lang in ("en", "ja"):
            for theme in ("light", "dark"):
                palette = lang + "-" + theme
                print(palette, flush=True)
                w.appearance.apply(lang, theme)
                flush()
                methods[palette] = check_methods(w, folder, palette)
                for kind in COMMANDS:
                    case = check_panel(w, folder, kind, palette)
                    visits.append(case)
                    assert before == (doc.state(), doc.depth), (palette, kind)
    finally:
        close_window(w)
        app.removeEventFilter(gate)
    assert source == fingerprint(ROOT)
    stats = dict(rows=sum(len(v["inputs"]) for v in visits), visits=len(visits),
                 widths=sum(len(v["sizes"]) for v in visits),
                 horizontal_overflow=sum(s["overflow"] > 0 for v in visits for s in v["sizes"]))
    result = dict(source_sha256=source, qt_platform=app.platformName(), qt=qVersion(),
                  methods=methods, visits=visits, summary=stats,
                  scope="Synthetic part. Open and cancel available selection options. Check method and rule icons, "
                        "and horizontal scrolling. Two panel sizes and four palette/language combinations. "
                        "No human recognition, monitor or live NX comparison.")
    with (folder / "report.json").open("x", encoding="utf-8", newline="\n") as out:
        json.dump(result, out, indent=2, ensure_ascii=False, allow_nan=False)
        out.write("\n")
    print(stats)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
