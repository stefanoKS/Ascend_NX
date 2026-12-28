"""Repeat the U21 part walk with the pinned runtime and disposable Qt profiles.

From the project root, run python -IB -X utf8 docs/usability/check_part_flow.py.
A fresh folder under .runtime/checks receives images, a native file and a STEP
file per screen. No existing example, profile or published report is modified.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, mkdtemp

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / ".runtime" / "FreeCAD_26.3-Windows-x86_64"
PYTHON = RUNTIME / "bin" / "python.exe"
SCREENS = (
    ("en", "light", 1.0, 1920, 1080),
    ("en", "light", 1.5, 2560, 1440),
    ("ja", "dark", 2.0, 3840, 2160),
)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    if not PYTHON.is_file():
        raise SystemExit("Prepare the pinned runtime with the launcher first.")
    base = ROOT / ".runtime/checks"
    base.mkdir(parents=True, exist_ok=True)
    folder = Path(mkdtemp(prefix="U21-", dir=base))
    print("Local results", folder, flush=True)
    plugins = RUNTIME / "lib/qt6/plugins"
    result = {}
    walls = {}
    extend = dict(layouts=[], trials=[])
    for language, theme, scale, width, height in SCREENS:
        key = f"{language}-{theme}-{int(scale * 100)}"
        case = folder / key
        for task in ("draw", "reopen", "extend", "wall"):
            with TemporaryDirectory(dir=folder) as home:
                config = Path(home) / "screen.json"
                screen = dict(name="Review", x=0, y=0, width=width, height=height,
                              logicalDpi=96, logicalBaseDpi=96, dpr=1.0)
                config.write_text(json.dumps(dict(screens=[screen])), encoding="utf8")
                env = dict(os.environ, PATH=str(PYTHON.parent) + os.pathsep + os.environ["PATH"],
                           FREECAD_USER_HOME=home, APPDATA=home, LOCALAPPDATA=home, TEMP=home, TMP=home,
                           QT_PLUGIN_PATH=str(plugins), QT_QPA_PLATFORM_PLUGIN_PATH=str(plugins / "platforms"),
                           QT_QPA_PLATFORM="offscreen:configfile=" + config.relative_to(ROOT).as_posix(),
                           QT_SCALE_FACTOR=str(scale))
                subprocess.run([str(PYTHON), "-IB", "-X", "utf8", str(Path(__file__).with_name("part_flow.py")),
                                task, str(case), language, theme], cwd=ROOT, env=env, check=True)
        drawn, native = read(case / "draw.json"), read(case / "reopen.json")
        layout = read(case / "extend.json")
        wall = read(case / "wall.json")
        if (not drawn["source_sha256"] == native["source_sha256"] == layout["source_sha256"] == wall["source_sha256"]
                or any(wall[k] != drawn[k] for k in ("platform", "scale", "logical_px", "language", "theme"))
                or drawn["logical_px"] != [round(width / scale), round(height / scale)]
                or drawn["scale"] != scale or drawn["platform"] != "offscreen"
                or any(r["scale"] != scale for r in layout["layouts"])):
            raise RuntimeError("Source or display changed during the checks")
        result[key] = dict(**drawn, pixels=[width, height], reopen=native["checks"])
        walls[key] = wall
        extend["source_sha256"] = layout["source_sha256"]
        for group in ("layouts", "trials"):
            extend[group].extend(layout[group])
    if len({record["source_sha256"] for record in result.values()}) != 1:
        raise RuntimeError("Repeat on a stable checkout")
    (folder / "summary.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    (folder / "extend.json").write_text(json.dumps(extend, indent=2) + "\n", encoding="utf8")
    (folder / "wall.json").write_text(json.dumps(walls, indent=2) + "\n", encoding="utf8")
    print("Passed", len(result), "walks with separate native and STEP reopens and a sheet to wall comparison")


if __name__ == "__main__":
    main()
