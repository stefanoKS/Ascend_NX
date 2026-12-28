"""Check U21's two touching sheets, with separate STEP export and return files.

Run with system Python and two paths. The first is the U21 AP242 output and
the second is its AP214 return. The returning CAD system is external to this
check. No software identity is inferred from the STEP header.
"""
import sys

if __name__ == "__main__" and sys.argv[1:2] == ["--worker"]:
    import FreeCAD

from hashlib import sha256
import json
from math import isclose
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory, mkdtemp

ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def examine(path):
    import Part
    from core.cad_values import bounds

    raw = Part.read(str(path))
    assert raw.isValid() and not raw.Solids and len(raw.Shells) == len(raw.Faces) == 2
    contact = raw.Shells[0].distToShape(raw.Shells[1])[0]
    assert contact < 1e-6
    for shell in raw.Shells:
        shell.check(True)
        assert len(shell.Faces) == 1
    rows = []
    ordered = sorted(raw.Faces, key=lambda face: face.Area)
    for face, expected in zip(ordered, (100, 121.315232351), strict=True):
        box = bounds(face)
        assert face.isValid() and len(face.Edges) == 4
        assert isclose(face.Area, expected, abs_tol=1e-5)
        assert abs(box.ZMin - 5) < 1e-6 and abs(box.ZMax - 10) < 1e-6
        rows.append(dict(area_mm2=round(face.Area, 9), edges=len(face.Edges),
                         surface=type(face.Surface).__name__,
                         z_limits_mm=[round(box.ZMin, 6), round(box.ZMax, 6)], valid=True))
    return raw, dict(sha256=digest(path), bytes=path.stat().st_size, sheet_count=len(raw.Shells),
                     solids=len(raw.Solids), contact_mm=contact, faces=rows)


def distances(source, target):
    """Sample in both directions so a missing strip cannot pass just on one subset."""
    import Part

    rows = []
    for first, second in zip(sorted(source.Faces, key=lambda face: face.Area),
                             sorted(target.Faces, key=lambda face: face.Area), strict=True):
        ua, ub, va, vb = first.ParameterRange
        gaps = []
        for i in range(17):
            for j in range(17):
                pt = first.valueAt(ua + (ub-ua)*i/16, va + (vb-va)*j/16)
                vertex = Part.Vertex(pt)
                assert vertex.distToShape(first)[0] < 1e-6, "Unexpected trim on the U21 sheet"
                gaps.append(vertex.distToShape(second)[0])
        assert max(gaps) < 1e-6, "Sheet position changed"
        rows.append(dict(surface=type(first.Surface).__name__, sample_count=len(gaps),
                         max_gap_mm=max(gaps)))
    return rows


def via_application(path, schema, output):
    from core.model import Document
    from core.inspect_design import bodies
    from ui.window import Window
    from PySide6.QtWidgets import QApplication

    original = digest(path)
    doc, report = Document.from_step(path)
    try:
        assert report["schema"] == schema and report["source_units"] == "mm"
        assert report["sheets"] == report["open_sheets"] == 2 and not report["solids"]
        assert not report["failed_entities"] and not report["repairs"]
        assert isclose(report["area_mm2"], 221.315232351, abs_tol=1e-5)
        state = doc.state()
        doc.save(output)
    finally:
        doc.close()

    reopened = Document.open(output)
    window = None
    try:
        assert reopened.state() == state
        areas = sorted(row[2].Area for row in bodies(reopened))
        assert len(areas) == 2 and abs(areas[0] - 100) < 1e-5 and abs(areas[1] - 121.315232351) < 1e-5
        window = Window(reopened)
        window.show()
        window.view.fit()
        QApplication.processEvents()
        objects = window.view.scene.items
        assert len(objects) == 2 and all(item.mesh.kind == "sheet" for item in objects)
        assert original == digest(path)
        return dict(schema=schema, sheets=report["sheets"], scene_objects=len(objects),
                    native_reopen=True, solids=report["solids"], area_mm2=report["area_mm2"],
                    no_failed_entities=True, reported_repairs=len(report["repairs"]),
                    input_unchanged=True, source_file_sha256=original)
    finally:
        if window is not None:
            window.close()
            window.deleteLater()
            QApplication.processEvents()
        else:
            reopened.close()


def measure(sent, returned, folder):
    sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
    from verification.snapshot import fingerprint
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen"
    source = fingerprint(ROOT)
    a, outgoing = examine(sent)
    b, incoming = examine(returned)
    samples = dict(sent_to_return=distances(a, b), return_to_sent=distances(b, a))
    models = {"Guide.step": via_application(sent, "AP242", folder / "Imported.FCStd"),
              "Returned.step": via_application(returned, "AP214", folder / "Returned.FCStd"),
              "source_sha256": source}
    assert outgoing["sha256"] == models["Guide.step"]["source_file_sha256"]
    assert incoming["sha256"] == models["Returned.step"]["source_file_sha256"]
    assert source == fingerprint(ROOT)
    result = dict(source_sha256=source, input="STEP AP242", returned="STEP AP214", units="mm",
                  outgoing=outgoing, incoming=incoming, samples=samples, ascend_import=models,
                  sample_note="Each trimmed face was sampled on a 17 by 17 grid including the boundary, "
                              "in both directions. This does not bound the deviation between samples.")
    with (folder / "report.json").open("x", encoding="utf8", newline="\n") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print("Two separate sheets returned. Both native saves reopened. Largest sampled gap in mm",
          max(item["max_gap_mm"] for group in samples.values() for item in group))


def main():
    if not __debug__:
        raise SystemExit("Use Python with assertions enabled.")
    checks = ROOT / ".runtime/checks"
    if sys.argv[1:2] == ["--worker"]:
        folder, sent, returned = (Path(arg).resolve(strict=True) for arg in sys.argv[2:])
        assert folder.is_relative_to(checks.resolve())
        measure(sent, returned, folder)
        return

    if len(sys.argv) != 3:
        raise SystemExit("Supply the U21 AP242 path and its separate AP214 return.")
    sent, returned = (Path(arg).resolve(strict=True) for arg in sys.argv[1:])
    if not sent.is_file() or not returned.is_file() or sent.samefile(returned):
        raise SystemExit("Use two separate files.")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from check_part_flow import RUNTIME, PYTHON
    if not PYTHON.is_file():
        raise SystemExit("Prepare the pinned runtime first.")
    checks.mkdir(parents=True, exist_ok=True)
    folder = Path(mkdtemp(dir=checks, prefix="sheet-return-"))
    print("Sheet report", folder, flush=True)
    plugins = RUNTIME / "lib/qt6/plugins"
    with TemporaryDirectory(dir=checks) as profile:
        env = dict(os.environ, PATH=str(PYTHON.parent) + os.pathsep + os.environ["PATH"],
                   FREECAD_USER_HOME=profile, APPDATA=profile, LOCALAPPDATA=profile, TEMP=profile, TMP=profile,
                   QT_PLUGIN_PATH=str(plugins), QT_QPA_PLATFORM_PLUGIN_PATH=str(plugins/"platforms"),
                   QT_QPA_PLATFORM="offscreen", QT_SCALE_FACTOR="1")
        subprocess.run([PYTHON, "-IB", "-X", "utf8", Path(__file__).resolve(), "--worker",
                        folder, sent, returned], cwd=ROOT, env=env, check=True, timeout=300)


if __name__ == "__main__":
    main()
