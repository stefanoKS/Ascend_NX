"""Derive small, independent practice parts from a successful U21 part walk.

Run python -IB -X utf8 docs/usability/make_practice.py <part-walk-folder>.
The input folder must come from check_part_flow.py on this checkout.
"""
import sys

if __name__ == "__main__" and sys.argv[1:2] == ["--worker"]:
    import FreeCAD

import hashlib
from html import escape
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
CHECKS = ROOT / ".runtime" / "checks"
CASES = [
    ("Place a sketch", 0, "02-placement",
     "Start Sketch, pick Datum Plane 1 and press OK. The plane is 5 mm above the XY plane. Check that placement closes and the grid appears."),
    ("Choose a tangent", 1, "03-tangent",
     "Double-click Sketch 1. Start a line at (20, 0), move near (5, 8.66) and then (5, −8.66). Check both tangent cues. Click the side you want and finish."),
    ("Snap the spline", 1, "05-center",
     "Start Studio Spline. Hover near the circle center, the rim and the midpoint of the separate line. Each accepted click should add one row at Z = 5 mm. If the center overlaps both origins, use QuickPick to choose Sketch 1 → Circle."),
    ("Extrude the spline", 2, "07-spline-sheet",
     "Select Studio Spline 1 and open Extrude. Leave the body type on Inferred. Set End to 5 mm. Expect a curved sheet of about 121.315232 mm²."),
    ("Pick a single line", 3, "08-open-line",
     "Start Extrude with nothing selected. Click the separate line away from its midpoint. Travel 5 mm and check the 100 mm² sheet. Try the three dots to compare Single Curve."),
    ("Show the sketch", 4, "09-complete",
     "Use the Show cell beside Sketch 1, then beside Datum Plane 1. Click blank space. The sketch and the plane should stay visible. Only the sketch override is saved."),
    ("Edit the datum", 4, "10-redisplay",
     "Ctrl-click Now beside Sketch 1 and then Extrude 2. Edit the datum offset from 5 to 11 mm. Both sheets should move together to Z = 11–16 mm with their areas unchanged."),
    ("Extrude an open chain", 1, "",
     "This separate sketch contains a 12 mm line and an 8 mm return. Pick the connected profile in Extrude. At 5 mm travel, the two faces total 100 mm². Single Curve on the longer leg gives 60 mm²."),
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(case, count, title, original, path):
    from core.model import Document

    d = Document.open(original)
    try:
        design = d.design
        part = design[d.target]
        part["name"] = title
        rows = part["features"]
        assert [f["op"] for f in rows] == ["sketch", "studio_spline", "extrude", "extrude"]
        del rows[count:]
        if rows and case != 7:
            rows[0].pop("show_consumed", None)
        if case == 2:
            a = rows[0]["args"]
            a["elements"] = a["elements"][:1]
            a["relations"] = [r for r in a["relations"] if r["refs"] == ["1.center", "origin"]]
            assert len(a["relations"]) == 1
        if case == 8:
            rows[0]["args"].update(elements=[dict(type="polyline", closed=False,
                                           points=[[-10, -20], [2, -20], [2, -12]])], relations=[])
        d.commit(d.plan_design(design))
        state = d.state()
        d.save(path)
    finally:
        d.close()
    d = Document.open(path)
    try:
        assert d.state() == state
        rows = d.design[d.target]["features"]
        assert len(rows) == count
        if rows:
            sketch = d.active.shapes[rows[0]["id"]]
            assert len(sketch.Edges) == {2: 1, 8: 2}.get(case, 7)
        if count >= 3:
            assert abs(d.active.shapes[rows[2]["id"]].Area - 121.315232351) < 1e-5
        if count >= 4:
            assert abs(d.active.shapes[rows[3]["id"]].Area - 100) < 1e-6
            assert bool(rows[0].get("show_consumed")) == (case == 7)
        if case == 8:
            uid = d.create("extrude", "Test", section=rows[0]["id"], output="Sheet", end=5)
            shape = d.active.shapes[uid]
            assert abs(shape.Area - 100) < 1e-6 and len(shape.Faces) == 2 and not shape.Solids
    finally:
        d.close()


def guide():
    body = []
    for i, (title, _, shot, note) in enumerate(CASES, 1):
        file = f"{i:02} {title}.FCStd"
        link = f'<a download href="{quote(file)}">{escape(file)}</a>'
        button = f'<a href="{shot}.png">View example</a>' if shot else ""
        body.append(f'<article><div>{link} {button}</div><p>{escape(note)}</p></article>')
    return """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Datum to sheet · Ascend NX practice</title>
<style>*{box-sizing:border-box}body{margin:0;background:#eef4f7;color:#123649;font:16px/1.5 "Segoe UI",system-ui}
header{background:#132e44;color:white;padding:28px 0;border-bottom:4px solid #0db5af}
main,header div{max-width:950px;margin:auto;padding:0 4%}main{padding-bottom:40px}
h1,p{margin:6px 0}h1{line-height:1.1;font-size:clamp(26px,4vw,38px)}
article{background:white;border:1px solid #c5d8e0;border-radius:6px;padding:18px;margin:12px 0}
article div{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap}
a{color:#006455;font-weight:600;text-underline-offset:3px}article div a+a{font-size:14px}
@media print{article{break-inside:avoid;margin:6px 0;padding:5px}body{font-size:10pt}}
</style><header><div>ASCEND NX &nbsp; / &nbsp; U21<h1>From a datum to two sheets</h1>
<p>Eight independent parts and one STEP example</p></div></header>
<main><p>In Ascend NX, choose <b>File → Open</b> and select a native part in this folder.
Start at any step. Use Save As to keep your changes. Coordinates are in millimeters.
For a fresh start, choose New → Model, open Datum Plane in Inferred and pick the model CSYS XY plane.</p>""" + "".join(body) + """
<article><div><a download href="09%20Two%20sheets.step">09 Two sheets.step</a></div>
<p>Import this AP242 file to check the two open sheets. Use a native project above to edit the original sketch, references and extrusion history.</p></article>
<p>These files contain only synthetic geometry. Screen examples show the reference workflow. A fitted camera, window position or theme can differ.</p></main></html>
"""


def make(source, folder):
    sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
    from verification.snapshot import fingerprint

    data = json.loads((source / "summary.json").read_text(encoding="utf8"))
    start = fingerprint(ROOT)
    assert len(data) == 3 and {row["source_sha256"] for row in data.values()} == {start}
    source = source / "en-light-100"
    assert (source / "U21.FCStd").is_file() and (source / "U21.step").is_file()
    folder.mkdir(exist_ok=False)
    files = []
    for i, (title, count, shot, _) in enumerate(CASES, 1):
        path = folder / f"{i:02} {title}.FCStd"
        build(i, count, title, source / "U21.FCStd", path)
        if shot:
            shutil.copyfile(source / (shot + ".png"), folder / (shot + ".png"))
        files.append(dict(file=path.name, sha256=sha(path), features=count))
        print("Reopened", path.name, flush=True)
    shutil.copyfile(source / "U21.step", folder / "09 Two sheets.step")
    (folder / "Read me.html").write_text(guide(), encoding="utf8", newline="\n")
    assert fingerprint(ROOT) == start
    report = dict(source_sha256=start, native=files, step_sha256=sha(source / "U21.step"))
    (folder / "practice.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")


def main():
    if not __debug__ or len(sys.argv) not in (2, 3):
        raise SystemExit("Supply one U21 part walk output directory. Keep Python assertions enabled.")
    source = Path(sys.argv[-1]).resolve(strict=True)
    if not source.is_relative_to(CHECKS.resolve()) or not (source / "summary.json").is_file():
        raise SystemExit("Use a fresh result from check_part_flow.py under .runtime/checks.")
    folder = source / "Practice"
    if sys.argv[1:2] == ["--worker"]:
        make(source, folder)
        return
    runtime = ROOT / ".runtime/FreeCAD_26.3-Windows-x86_64/bin"
    with TemporaryDirectory(dir=CHECKS) as home:
        env = dict(os.environ, PATH=str(runtime) + os.pathsep + os.environ["PATH"],
                   FREECAD_USER_HOME=home, APPDATA=home, LOCALAPPDATA=home, TEMP=home, TMP=home)
        subprocess.run([str(runtime / "python.exe"), "-IB", "-X", "utf8", str(Path(__file__).resolve()),
                        "--worker", str(source)], env=env, cwd=ROOT, check=True)
    print("Practice folder", folder)


if __name__ == "__main__":
    main()
