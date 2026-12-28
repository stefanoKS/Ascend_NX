"""Replay the part and capture real Qt targets for the illustrated U21 walkthrough.

Use the project root and python -IB -X utf8 docs/usability/check_pick_targets.py.
The click map is specific to this fixture and scale. It is never used by the app.
"""
import sys

if __name__ == "__main__" and sys.argv[1:2] == ["--worker"]:
    import FreeCAD

from pathlib import Path
import hashlib
import json
import os
import subprocess
from tempfile import TemporaryDirectory, mkdtemp

ROOT = Path(__file__).resolve().parents[2]
CHECKS = ROOT / ".runtime" / "checks"
FRAMES = (2, 4, 7, 15, 22, 23, 26, 28, 30, 31, 36, 38, 40, 46, 48, 49, 51, 53, 54)


def worker(parent):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import part_flow as flow
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QPainter
    from PySide6.QtWidgets import QApplication, QDialog
    from verification.snapshot import fingerprint

    before = fingerprint(ROOT)
    events = []
    shots = {}

    def observe(widget, pos, hover, modifiers):
        windows = QApplication.topLevelWidgets()
        w, = [win for win in windows if isinstance(win, flow.Window)]
        pt = w.mapFromGlobal(widget.mapToGlobal(pos))
        number = len(events)
        assert w.rect().contains(pt)
        events.append(dict(event=number, action="hover" if hover else "click",
                           ctrl=bool(modifiers & flow.Qt.ControlModifier),
                           target=widget.metaObject().className(), x=pt.x(), y=pt.y()))
        if number not in FRAMES:
            return
        # The panel and the staged Options window float over the application.
        # Capture only our own widgets in their original on-screen positions.
        layers = [w.command_host]
        layers.extend(win for win in windows if isinstance(win, QDialog) and win.isVisible())
        layers.append(QApplication.activePopupWidget())
        image = w.grab()
        assert image.devicePixelRatio() == 1
        painter = QPainter(image)
        seen = set()
        try:
            for win in layers:
                if win is None or win in seen or not win.isVisible() or not win.isWindow():
                    continue
                seen.add(win)
                painter.drawPixmap(w.mapFromGlobal(win.mapToGlobal(QPoint())), win.grab())
        finally:
            painter.end()
        assert QApplication.widgetAt(widget.mapToGlobal(pos)) is widget
        name = f"target-{number:02}.png"
        assert image.save(str(parent / name))
        shots[str(number)] = hashlib.sha256((parent / name).read_bytes()).hexdigest()

    flow.ON_TARGET = observe
    try:
        result = flow.run(parent / "part")
    finally:
        flow.ON_TARGET = None
    assert len(events) == 55 and result["checks"]["verified_press_targets"] == 48
    assert [e["event"] for e in events if e["ctrl"]] == [53, 54]
    assert before == fingerprint(ROOT)
    report = dict(source_sha256=before, width=1560, height=920, scale=result["scale"],
                  scope="Local coordinates in the synthetic English part. Captures immediately precede the recorded input. "
                        "The typed values, programmatic camera setup and automatic checks are separate.",
                  events=events, images=shots, checks=result["checks"])
    (parent / "targets.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print("Matched", len(events), "events and", len(shots), "illustrated targets")


def main():
    if not __debug__:
        raise SystemExit("Enable assertions.")
    if sys.argv[1:2] == ["--worker"]:
        parent = Path(sys.argv[2]).resolve()
        assert parent.is_relative_to(CHECKS.resolve())
        worker(parent)
        return
    runtime = ROOT / ".runtime" / "FreeCAD_26.3-Windows-x86_64"
    plugins = runtime / "lib/qt6/plugins"
    CHECKS.mkdir(exist_ok=True, parents=True)
    parent = Path(mkdtemp(dir=CHECKS, prefix="targets-"))
    print("Target report", parent, flush=True)
    with TemporaryDirectory(dir=parent) as tmp:
        config = Path(tmp) / "screen.json"
        display = dict(name="Review", x=0, y=0, width=1920, height=1080, logicalDpi=96,
                       logicalBaseDpi=96, dpr=1.0)
        config.write_text(json.dumps({"screens": [display]}), encoding="utf8")
        env = dict(os.environ, PATH=str(runtime / "bin") + os.pathsep + os.environ["PATH"],
                   FREECAD_USER_HOME=tmp, TEMP=tmp, TMP=tmp, APPDATA=tmp, LOCALAPPDATA=tmp,
                   QT_PLUGIN_PATH=str(plugins), QT_QPA_PLATFORM_PLUGIN_PATH=str(plugins / "platforms"),
                   QT_QPA_PLATFORM="offscreen:configfile=" + config.relative_to(ROOT).as_posix(),
                   QT_SCALE_FACTOR="1")
        subprocess.run([str(runtime / "bin/python.exe"), "-IB", "-X", "utf8", str(Path(__file__).resolve()),
                        "--worker", str(parent)], env=env, cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
