"""Run the selection examples against U21 without changing the recorded evidence.

Use Python 3.10+ on a Windows checkout with the pinned runtime already present.
Run from the project root. Every run creates a new folder under .runtime/checks.
The optional --display switch also exercises both Qt platforms at two widths.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory, mkdtemp

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNTIME = ROOT / ".runtime" / "FreeCAD_26.3-Windows-x86_64"
PYTHON = RUNTIME / "bin" / "python.exe"
CASES = (
    ("check_history", "U21-history", "offscreen"),
    ("check_sections", "U21-sections", "offscreen"),
    ("check_surfaces_and_edges", "U21-surfaces", "offscreen"),
    ("check_rail", "U21-composite", "offscreen"),
    ("check_network", "U21-network", "offscreen"),
    ("check_mirrored_pins", "U21-pins", "offscreen"),
)
DISPLAY = (
    ("check_pick_feedback", "U21-feedback", "offscreen"),
    ("check_display", "U21-art", "offscreen"),
    ("check_display", "U21-windows", "windows"),
)


def read(file):
    return json.loads(file.read_text(encoding="utf-8"))


def run(case, folder, *, capture=False):
    script, name, platform = case
    target = folder / name
    plugins = RUNTIME / "lib/qt6/plugins"
    with TemporaryDirectory(dir=folder) as profile:
        env = dict(os.environ, FREECAD_USER_HOME=profile, APPDATA=profile,
                   LOCALAPPDATA=profile, TEMP=profile, TMP=profile,
                   QT_PLUGIN_PATH=str(plugins),
                   QT_QPA_PLATFORM_PLUGIN_PATH=str(plugins / "platforms"),
                   QT_QPA_PLATFORM=platform, QT_SCALE_FACTOR="1")
        env["PATH"] = str(PYTHON.parent) + os.pathsep + os.environ["PATH"]
        if script in ("check_network", "check_pick_feedback"):
            config = Path(profile) / "screen.json"
            screen = dict(name="Ascend", x=0, y=0, width=1920, height=1080,
                          logicalDpi=96, logicalBaseDpi=96, devicePixelRatio=1)
            config.write_text(json.dumps(dict(screens=[screen])), encoding="utf8")
            # Qt interprets the drive colon as a platform option separator.
            env["QT_QPA_PLATFORM"] = "offscreen:configfile=" + config.relative_to(ROOT).as_posix()
        print(name, platform, flush=True)
        subprocess.run([str(PYTHON), "-IB", "-X", "utf8", str(HERE / (script + ".py")),
                        str(target)], cwd=ROOT, env=env, check=True)
    display = script == "check_display"
    current = read(target / ("report.json" if display else "measurements.json"))
    if current.get("qt_platform", current.get("platform", "offscreen")) != platform:
        raise RuntimeError(f"{name} used an unexpected Qt platform")
    if display and current["summary"]["horizontal_overflow"]:
        raise RuntimeError(f"Horizontal overflow in {name}")
    if capture:
        return dict(source_sha256=current["source_sha256"], platform=platform, compared=[])
    expected = read(HERE / "evidence" / (name + ".json"))
    keys = ("summary", "methods", "visits") if display else ("checks",)
    if script == "check_network":
        keys = ("measurements",)
    matched = all(current[key] == expected[key] for key in keys)
    same_build = current["source_sha256"] == expected["source_sha256"]
    if not matched:
        raise RuntimeError(f"{name} differs from the stored example. Inspect {target}")
    return dict(source_sha256=current["source_sha256"], same_build=same_build,
                compared=list(keys), platform=platform)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--display", action="store_true", help="also check overlapping picks, floating controls and both Qt platforms")
    parser.add_argument("--capture", action="store_true",
                        help="collect a fresh local candidate without comparing or publishing results")
    args = parser.parse_args()
    if not PYTHON.exists():
        parser.error("Run the project launcher once to prepare the pinned runtime.")
    parent = ROOT / ".runtime/checks"
    parent.mkdir(parents=True, exist_ok=True)
    folder = Path(mkdtemp(prefix="selection-", dir=parent))
    print("Results", folder, flush=True)
    cases = CASES + (DISPLAY if args.display else ())
    results = {case[1]: run(case, folder, capture=args.capture) for case in cases}
    if len({v["source_sha256"] for v in results.values()}) != 1:
        raise RuntimeError("The program changed during the checks. Repeat on a frozen checkout.")
    (folder / "summary.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf8")
    if args.capture:
        print("Captured", len(results), "reports for review. No comparison made.")
        return
    print("Matched", len(results), "reports on",
          "the recorded build" if all(v["same_build"] for v in results.values()) else "a different build")


if __name__ == "__main__":
    main()
