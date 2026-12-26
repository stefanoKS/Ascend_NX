"""Exercise overlapping picks and actual floating command hit targets on a virtual Qt screen.

Run from a Windows source checkout with a prepared runtime and a fresh destination.
The test uses a 1920 × 1080 offscreen configuration and an isolated Qt profile.
"""
# FreeCAD initializes the embedded interpreter namespace on first import.
import FreeCAD
import json
from pathlib import Path
import sys

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
from tests.command_windows.test_selection_strip import SelectionStrip
from tests.integration.test_quickpick_geometry import PickDetails
from verification.snapshot import fingerprint


def capture(t, out, name):
    t.pump()
    screen = t.app.primaryScreen()
    shot = screen.grabWindow(0, *t.w.frameGeometry().getRect())
    assert not shot.isNull() and shot.save(str(out / (name+".png")))


def crowded(t, out):
    w, v = t.w, t.view
    counts = {}
    for lang, theme in (("en", "light"), ("ja", "dark")):
        w.appearance.apply(lang, theme)
        w.select("")
        t.pump()
        point = v.project((12, 10, 0)).toPoint()
        QTest.mouseMove(v, QPoint(7, 33))
        t.pump()
        timeout = QSignalSpy(w.selection.delay.timer.timeout)
        QTest.mouseMove(v, point)
        t.pump()
        assert timeout.count() or timeout.wait(3000)
        assert w.selection.delay.armed
        QTest.mouseClick(v, Qt.LeftButton, pos=point)
        t.pump()
        m = w.popup
        assert m.isVisible() and not v.selected
        assert all(not m.filter.itemIcon(i).isNull() for i in range(m.filter.count()))
        capture(t, out, "U18-overlap-"+lang)
        ids = t.visible(m, "edge/Circle")
        assert len(ids)==2 and all(uid.startswith(t.plate+":Edge") for uid in ids)
        assert not v.selected
        capture(t, out, "U18-rims-"+lang)
        t.visible(m, "construction")
        m.search.setText("Guide & bore")
        t.pump()
        assert [a.data() for a, _ in m.candidates if a.isVisible()]==[t.guide]
        capture(t, out, "U18-search-"+lang)
        QTest.keyClick(m.search, Qt.Key_Return)
        t.pump()
        assert v.selected == t.guide and t.before == t.snapshot()
        counts[lang] = dict(candidates=len(m.candidates), filters=m.filter.count(),
                            rims=len(ids), exact_name=True)
    return counts


def targets(t, out):
    t.open_sheet()
    v = t.view
    log = []
    for width in (1400, 1150, 1024, 920):
        t.w.resize(width, 850)
        t.pump()
        if width != 1400:
            t.host.move(v.mapToGlobal(QPoint(6,6)))
        v.fit()
        t.check_targets()
        controls = (t.bar.pointer.button, t.bar.rule, t.bar.options, t.bar.result)
        for widget in controls:
            pt = widget.mapToGlobal(widget.rect().center())
            assert t.app.screenAt(pt) is not None and t.app.widgetAt(pt) is widget
        capture(t, out, "U20-strip-"+str(width))
        log.append(dict(width=width, viewport=list(v.size().toTuple()),
                        bar=list(t.bar.geometry().getRect()), rule_width=t.bar.rule.width(),
                        pointer=list(t.bar.pointer.geometry().getRect()), recipients=4))
    t.click(t.window.cancel)
    assert t.before == t.state()
    return log


def run(out):
    app = QApplication.instance() or QApplication([])
    assert __debug__ and app.platformName()=="offscreen"
    assert app.primaryScreen().availableGeometry().size().toTuple()==(1920, 1080)
    out.mkdir(parents=True, exist_ok=False)
    source = fingerprint(ROOT)
    result = {}
    for case, check in ((PickDetails, crowded), (SelectionStrip, targets)):
        case.setUpClass()
        t = case()
        try:
            t.setUp()
            try:
                result[check.__name__] = check(t, out)
            finally:
                t.tearDown()
        finally:
            t.doCleanups()
            case.tearDownClass()
    assert source == fingerprint(ROOT)
    record = dict(source_sha256=source, checks=result, screen="Qt offscreen 1920 × 1080",
                  scope="Synthetic overlapping picks, delayed click, search, local filters, "
                        "active command position and actual Qt hit recipients. No monitor test.")
    (out/"measurements.json").write_text(json.dumps(record, indent=2, ensure_ascii=False)+"\n",
                                         encoding="utf8", newline="\n")
    print(result)


if __name__=="__main__":
    run(Path(sys.argv[1]))
