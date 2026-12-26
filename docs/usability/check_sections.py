"""Recreate U13–U14 geometry and interaction evidence in a new output folder.

Use the pinned runtime with an isolated profile and the offscreen Qt platform.
No example or production model is needed. The report also records the source
fingerprint so that an unrelated build cannot silently refresh the evidence.
"""
import FreeCAD
from contextlib import contextmanager
import json
from math import pi
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu, QToolButton
from core.design import index
from core.frames import ABS
from core.model import Document
from ui.window import Window
from verification.base_trials import close_window, flush
from verification.snapshot import fingerprint


@contextmanager
def workspace(d, kind, frame=ABS, *, selected="", **fields):
    w = Window(d)
    try:
        w.resize(1490, 938)
        w.show()
        w.view.orient(frame)
        w.select(selected)
        flush()
        w.command(kind)
        flush()
        p = w.editor
        for field, value in fields.items():
            assert p.set_value(field, value), field
        w.view.fit()
        flush()
        yield w, p
    finally:
        if w.editor:
            w.cancel()
        close_window(w)


def capture(widget, out, name):
    flush()
    assert widget.isVisible() and widget.grab().save(str(out / (name + ".png")))


def point(w, xyz, *, button=Qt.LeftButton, hover=False):
    pos = w.view.project(xyz).toPoint()
    assert w.view.rect().contains(pos), pos
    if hover:
        QTest.mouseMove(w.view, pos)
    else:
        QTest.mouseClick(w.view, button, pos=pos)
    flush()


def choose(w, value):
    box = w.intent.rule
    entry = box.findData(value)
    assert entry >= 0
    box.setCurrentIndex(entry)
    flush()
    assert box.currentData() == value


def measure(shape, key, expected):
    assert shape.isValid() and bool(shape.Solids) == (key == "Volume")
    value = getattr(shape, key)
    assert abs(value - expected) < 1e-5, (key, value, expected)
    return round(value, 8)


def preview(w):
    p = w.editor
    assert p.change, p.feedback.text()
    return p.change.model.parts[w.doc.target].shapes[p.change.uid]


def commit(w, before, folder, key, expected, inspect=None):
    p, d = w.editor, w.doc
    assert p.ok.isEnabled() and (d.state(), d.depth) == before
    uid = p.change.uid
    result = dict(quantity="volume_mm3" if key == "Volume" else "area_mm2",
                  preview=measure(preview(w), key, expected))
    QTest.mouseClick(p.ok, Qt.LeftButton)
    flush()
    assert w.editor is None and d.depth == before[1] + 1
    result["accepted"] = measure(d.active.shapes[uid], key, expected)
    accepted = d.state(), d.depth
    w.command("undo")
    flush()
    assert (d.state(), d.depth) == before
    w.command("redo")
    flush()
    assert (d.state(), d.depth) == accepted
    result["redone"] = measure(d.active.shapes[uid], key, expected)
    path = folder / (uid + ".FCStd")
    d.save(path)
    other = Document.open(path)
    try:
        result["reopened"] = measure(other.active.shapes[uid], key, expected)
        if inspect:
            inspect(other, uid, result)
    finally:
        other.close()
    return result


def plate(x):
    return [dict(type="rectangle", x=0, y=0, width=40, height=24),
            dict(type="line", x=x, y=0, x2=x, y2=24)]


def region(out, folder):
    d = Document()
    a = d.create("sketch", "Mounting plate", plane="ABS.XY",
                 elements=plate(16) + [dict(type="circle", x=7, y=12, diameter=6)])
    b = d.create("sketch", "Second profile", plane="ABS.XY",
                 elements=[dict(type="rectangle", x=-20, y=0, width=17, height=21)])
    before = d.state(), d.depth
    with workspace(d, "extrude", end=5) as (w, p):
        choose(w, "region_pick")
        point(w, (11, 8, 0), hover=True)
        assert p.value("section") == b and "Mounting plate" in p.feedback.text()
        assert {"_region_hover", "_region_outline"} <= {i.uid for i in w.view.scene.items}
        assert not p.change and not p.ok.isEnabled()
        capture(w, out, "U13-region")
        capture(w.command_host, out, "U13-input")
        point(w, (11, 8, 0))
        assert p.value("section") == a
        capture(w.command_host, out, "U13-preview")
        return commit(w, before, folder, "Volume", (16*24 - 9*pi)*5)


def guard(out, folder):
    def inspect(other, uid, result):
        original = other.state(), other.depth
        for x in (20, 20.1):
            try:
                other.parameter("SplitX", "length", f"{x} mm")
            except ValueError:
                assert (other.state(), other.depth) == original
                assert abs(other.active.shapes[uid].CenterOfMass.x - 29.95) < 1e-6
            else:
                raise AssertionError("An ambiguous or opposite side was accepted")
        result.update(rejected_x_mm=[20, 20.1], centroid_x_mm=29.95)
        other.parameter("SplitX", "length", "19.8 mm")
        result["at_19_8_mm"] = measure(other.active.shapes[uid], "Volume", 2424)
        other.undo()
        assert (other.state(), other.depth) == original

    d = Document()
    d.parameter("SplitX", "length", "19.9 mm")
    a = d.create("sketch", "Two bays", plane="ABS.XY", elements=plate("SplitX"))
    before = d.state(), d.depth
    with workspace(d, "extrude", selected=a, end=5) as (w, p):
        v = w.view
        v.scale, v.focus = 12, (20., 12., 0.)
        v.pan = QPointF((v.width() % 2)/2, (v.height() % 2)/2)
        choose(w, "region_pick")
        point(w, (20, 6, 0))
        return commit(w, before, folder, "Volume", 2412, inspect)


def members(out, folder):
    def lines(coords):
        return [dict(type="line", x=x, y=y, x2=u, y2=v) for x, y, u, v in coords]

    d = Document()
    a = d.create("sketch", "Rail", plane="ABS.XY",
                 elements=lines([(2, 0, 10, 0), (10, 0, 10, 6), (10, 6, 4, 6)]))
    b = d.create("sketch", "Spare", plane="ABS.XY", elements=lines([(-8, 0, -4, 0)]))
    before = d.state(), d.depth
    with workspace(d, "extrude", output="Sheet", end=2) as (w, p):
        choose(w, "Connected")
        for x in (6, -6):
            point(w, (x, 0, 0))
        initial = measure(preview(w), "Area", 48)
        point(w, (10, 3, 0), button=Qt.RightButton)
        menu = w.popup
        sub = menu.findChild(QMenu, "section_member")
        action = next(item for item in sub.actions() if item.objectName() == "replace_Tangent")
        assert action.isEnabled() and not action.icon().isNull()
        sub.popup(menu.mapToGlobal(menu.actionGeometry(sub.menuAction()).topRight()))
        sub.setActiveAction(action)
        capture(sub, out, "U13-member")
        assert p.edge_hover.count == 4
        QTest.mouseClick(sub, Qt.LeftButton, pos=sub.actionGeometry(action).center())
        flush()
        assert set(p.edge_hover.member_ids) == {a + ":Edge2", b + ":Edge1"}
        assert [row["rule"] for row in p.proposed["section_intents"]] == ["Tangent", "Connected"]
        return dict(initial=initial, **commit(w, before, folder, "Area", 20))


def stations(out, folder):
    def inspect(other, uid, result):
        args = index(other.design[other.target]["features"])[uid]["args"]
        assert args["sections"] == ids[::2] and set(args["station_sources"]) == set(ids[1::2])
        result.update(ordered_sections=2, parents=4)

    d = Document()
    ids = []
    for z in (0, 20):
        ids.append(d.create("curve_line", f"Leg {z}", x=0, y=0, z=z, x2=12, y2=0, z2=z))
        ids.append(d.create("curve_line", f"Return {z}", x=12, y=6, z=z, x2=12, y2=0, z2=z))
    before = d.state(), d.depth
    with workspace(d, "through_curves", ABS.offset((0, 0, 0), (.82, 0, 0)),
                   section_match="Segments") as (w, p):
        choose(w, "Chain")
        for z in (0, 20):
            point(w, (6, 0, z))
            assert p.collector.pending_chain and not (p.ok.isEnabled() or p.apply.isEnabled())
            point(w, (12, 3, z))
            assert not p.collector.pending_chain
        assert set(p.collector.member_ids) == {x + ":Edge1" for x in ids}
        p.scroll.ensureWidgetVisible(p.fields["sections"])
        capture(w.command_host, out, "U14-joined")
        if not p.collector.show_result:
            QTest.mouseClick(w.intent.result, Qt.LeftButton)
        w.view.orient(ABS.offset((0, 0, 0), (.82, -.26, -.37)))
        w.view.fit()
        capture(w, out, "U14-sheet")
        return commit(w, before, folder, "Area", 360, inspect)


def replace(out, folder):
    d = Document()
    lines = [d.create("curve_line", name, x=-10, y=y, z=0, x2=10, y2=y, z2=0)
             for name, y in (("Lower", -9), ("Middle", 0), ("Upper", 9), ("New lower", -5))]
    before = d.state(), d.depth
    with workspace(d, "through_curves", output="Sheet", section_match="Arc length") as (w, p):
        p.collector.arm_list("sections")
        point(w, (1, -9, 0))
        point(w, (1, 0, 0))
        initial = measure(preview(w), "Area", 180)
        box = p.fields["sections"]
        box.list.setCurrentRow(0)
        p.scroll.ensureWidgetVisible(box)
        button = box.findChild(QToolButton, "replace_sections")
        assert button.isEnabled() and not button.icon().isNull()
        QTest.mouseClick(button, Qt.LeftButton)
        flush()
        assert not (p.ok.isEnabled() or p.apply.isEnabled())
        capture(w.command_host, out, "U14-replace")
        point(w, (1, 0, 0))
        assert p.value("sections") == lines[:2] and p.station_edit.replacing
        point(w, (1, -5, 0))
        assert p.value("sections") == [lines[3], lines[1]] and box.list.currentRow() == 0
        return dict(initial=initial, duplicate_rejected=True, **commit(w, before, folder, "Area", 100))


def run(out, checks):
    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen" and __debug__
    out.mkdir(exist_ok=False)
    report = {}
    source = fingerprint(ROOT)
    for check in checks:
        print(check.__name__, flush=True)
        with TemporaryDirectory() as folder:
            report[check.__name__] = check(out, Path(folder))
    assert source == fingerprint(ROOT), "Repeat with a stable build"
    result = dict(source_sha256=source, checks=report,
                  scope="Isolated offscreen Qt. Synthetic geometry, preset command parameters, "
                        "viewport clicks, geometry checks, undo, redo and native reopen.")
    with (out / "measurements.json").open("x", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write("\n")
    print("Verified", len(report), "cases on", source)


if __name__ == "__main__":
    run(Path(sys.argv[1]), (region, guard, members, stations, replace))
