"""Repeat the U21 drawing and offset on a matching staged Windows app.

From a full checkout run python -IB -X utf8 docs/usability/check_installed_picks.py
with the installation's app/<build> directory. This test creates temporary
profiles. It launches only the pinned Python from the prepared checkout.
"""
from sys import argv

if __name__ == "__main__" and argv[1:2] == ["--worker"]:
    import FreeCAD

import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, mkdtemp

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "docs/usability")]
from bat.setup.stage import PACKAGES, manifest
from verification.snapshot import fingerprint

DISPLAYS = (
    (1920, 1080, 1.25, 1430, 810, "en"),
    (2560, 1440, 1.75, 1380, 770, "ja"),
)


def device_pointer(view, position, *, hover=False, on_hover=None):
    """Round once at the virtual screen pixel. Keep move, down and up on that pixel."""
    from PySide6.QtCore import QEvent, QObject, QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication
    from part_flow import POINTERS, pump

    pump()
    top = view.window()
    screen = view.screen()
    scale = screen.devicePixelRatio()
    base = QPointF(screen.geometry().topLeft())
    pixel = ((view.mapToGlobal(QPointF(position)) - base) * scale).toPoint()
    desktop = base + QPointF(pixel) / scale
    assert screen.availableGeometry().contains(desktop.toPoint())
    assert QApplication.widgetAt(desktop.toPoint()) is view
    local = top.mapFromGlobal(desktop)
    move, down, up = QEvent.MouseMove, QEvent.MouseButtonPress, QEvent.MouseButtonRelease
    requested = (move,) if hover else (move, down, up)
    received = []

    class Observer(QObject):
        def eventFilter(self, obj, event):
            if obj is view and event.type() in (move, down, up):
                received.append((event.type(), event.position(), event.globalPosition()))
            return False

    watch = Observer()
    view.installEventFilter(watch)
    try:
        for kind in requested:
            button = Qt.NoButton if kind == move else Qt.LeftButton
            buttons = Qt.LeftButton if kind == down else Qt.NoButton
            mouse = QMouseEvent(kind, local, local, desktop, button, buttons, Qt.NoModifier)
            QApplication.sendEvent(top.windowHandle(), mouse)
            pump()
            if kind == move and on_hover:
                on_hover()
    finally:
        view.removeEventFilter(watch)
    assert [kind for kind, _, _ in received] == list(requested), received
    for _, at, global_at in received:
        assert (at - received[0][1]).manhattanLength() < 1e-6
        assert (global_at - desktop).manhattanLength() < 1e-6
    if not hover:
        POINTERS.append(view.metaObject().className())
    return received


def exercise(app, out, index, mode):
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import qVersion

    source = fingerprint(ROOT)
    assert manifest(app) == manifest(ROOT)
    # Bind every top-level package to the installed tree before importing
    # the checkout's test harness. Check every loaded module again at exit.
    sys.path.insert(0, str(app / "src"))
    for name in PACKAGES:
        importlib.import_module(name)
    import part_flow
    import check_new_model

    session = QApplication.instance() or QApplication([])
    assert session.platformName() == "offscreen"
    x, y, scale, width, height, lang = DISPLAYS[index]
    logical = [round(x / scale), round(y / scale)]
    screen = session.primaryScreen()
    assert screen.devicePixelRatio() == scale
    assert list(screen.availableGeometry().size().toTuple()) == logical
    if mode == "model":
        measured = check_new_model.exercise(out, width, height, scale, lang, typed=True,
                                            viewport_input=device_pointer)
        assert measured.pop("source_sha256") == source and measured["logical_px"] == logical
    else:
        from wall_flow import exercise as compare, part
        doc = part()
        window = part_flow.Window(doc)
        theme = "light" if lang == "ja" else "dark"
        window.appearance.apply(lang, theme)
        window.resize(width, height)
        window.move(2, 2)
        window.show()
        window.activateWindow()
        part_flow.pump()
        try:
            assert (window.width(), window.height()) == (width, height)
            def route(widget, pos=None, **options):
                if widget is window.view:
                    return device_pointer(widget, pos, **options)
                return part_flow.pointer(widget, pos, **options)
            result = compare(window, out, route, part_flow.choose, part_flow.type_value, part_flow.pump)
            measured = dict(width=width, height=height, scale=scale, logical_px=logical, language=lang, theme=theme,
                            checks=result, presses=len(part_flow.POINTERS))
        finally:
            if session.activePopupWidget():
                session.activePopupWidget().close()
            while window.editor:
                window.cancel()
            doc.saved = doc.state()
            window.close()
            window.deleteLater()
            part_flow.pump()
    names = set()
    for k, mod in list(sys.modules.items()):
        if getattr(mod, "__file__", None) and k.partition(".")[0] in PACKAGES:
            path = Path(mod.__file__).resolve()
            assert path.is_relative_to(app / "src"), k
            names.add(path)
    assert len(names) > 100
    assert fingerprint(ROOT) == source and manifest(app) == manifest(ROOT)
    return dict(source_sha256=source, qt=qVersion(), installed_modules_loaded=len(names),
                platform="offscreen", pixels=[x, y], task=mode, **measured)


def main():
    if not __debug__ or len(sys.argv) not in (2, 6):
        raise SystemExit("Supply the path of a matching app/<build> directory.")
    checks = ROOT / ".runtime/checks"
    if sys.argv[1] == "--worker" and len(sys.argv) == 6:
        app = Path(sys.argv[2]).resolve(strict=True)
        out = Path(sys.argv[3]).resolve(strict=True)
        assert out.is_relative_to(checks.resolve())
        report = exercise(app, out, int(sys.argv[4]), sys.argv[5])
        with (out / "result.json").open("x", encoding="utf8", newline="\n") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
        return

    from check_part_flow import RUNTIME, PYTHON, read
    app = Path(sys.argv[1]).resolve(strict=True)
    if app == ROOT or app.parent.name != "app" or manifest(app) != manifest(ROOT):
        raise SystemExit("Use a staged app/<build> folder matching the checkout.")
    if not PYTHON.is_file():
        raise SystemExit("Prepare the pinned runtime first.")
    checks.mkdir(parents=True, exist_ok=True)
    out = Path(mkdtemp(prefix="installed-picks-", dir=checks))
    print("Installed picks", out, flush=True)
    plugins = RUNTIME / "lib/qt6/plugins"
    results = []
    for index, (x, y, scale, *_) in enumerate(DISPLAYS):
        for mode in ("model", "wall"):
            folder = out / f"{mode}-{int(100*scale)}"
            folder.mkdir()
            with TemporaryDirectory(dir=checks) as profile:
                cfg = Path(profile) / "screen.json"
                display = dict(name="Review", x=0, y=0, width=x, height=y, logicalDpi=96,
                               logicalBaseDpi=96, dpr=1.0)
                cfg.write_text(json.dumps(dict(screens=[display])), encoding="utf8")
                env = dict(os.environ, PATH=str(PYTHON.parent) + os.pathsep + os.environ["PATH"],
                           APPDATA=profile, LOCALAPPDATA=profile, FREECAD_USER_HOME=profile,
                           TEMP=profile, TMP=profile, QT_PLUGIN_PATH=str(plugins),
                           QT_QPA_PLATFORM_PLUGIN_PATH=str(plugins / "platforms"),
                           QT_QPA_PLATFORM="offscreen:configfile=" + cfg.relative_to(ROOT).as_posix(),
                           QT_SCALE_FACTOR=str(scale))
                subprocess.run([PYTHON, "-IB", "-X", "utf8", Path(__file__).resolve(), "--worker",
                                app, folder, str(index), mode], env=env, cwd=ROOT, check=True, timeout=300)
            results.append(read(folder / "result.json"))
            print(folder.name, results[-1]["theme"], results[-1]["presses"], flush=True)
    source, = {row.pop("source_sha256") for row in results}
    report = dict(source_sha256=source, checked_files=len(manifest(app)), profiles=results,
                  scope="Matching installed modules. The checkout supplies the test harness and pinned "
                        "runtime. Virtual Qt screens at 125 and 175 percent. Projected geometry uses "
                        "one screen pixel for hover, press and release. No physical monitor test.")
    (out / "summary.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
