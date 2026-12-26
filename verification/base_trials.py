"""Replay synthetic base-command edits in a real, isolated Qt session.

Only in-memory projects from successful unit tests enter the editor trial. The
published record contains command IDs, source tests and geometry measurements.
No serialized fixture, username, file path, proprietary input or screen capture
is copied to the report. UI reachability never implies option completeness.
"""

import FreeCAD as App
import Part
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch

from PySide6.QtCore import qVersion
from PySide6.QtWidgets import QApplication
from core.model import Document
from ui.workspace import PART_COMMANDS
from ui.window import Window,NAMES,TABS
from ui.shell.ribbon import paths
from .snapshot import fingerprint,ROOT


def collect(suite,wanted=None):
    """Observe successful commits without changing the inputs, validation or results."""
    saved = {}
    pending = {}
    original = Document.commit

    def observe(doc,change):
        uid = original(doc,change)
        if not uid or change.work or len(change.design)>150_000:
            return uid
        project = json.loads(change.design)
        if len(project)>1:
            return uid
        features = project["root"]["features"]
        if not features or features[-1]["id"]!=uid:
            return uid
        op = features[-1]["op"]
        if op not in PART_COMMANDS or op in pending or op in saved:
            return uid
        # Several synthetic tests intentionally use an exact, history-free
        # solid made from a box or cylinders so direct edits cannot use history.
        if any(r["op"] in ("linked","facet_mesh") for r in features):
            return uid
        pending[op] = dict(uid=uid,units=doc.units,design=project,
                           parameters=json.loads(change.parameters),nodes=json.loads(change.data))
        return uid

    class Result(unittest.TextTestResult):
        def startTest(self,test):
            pending.clear()
            super().startTest(test)

        def addSuccess(self,test):
            for op,data in pending.items():
                if wanted is None or wanted.get(op)==test.id():
                    saved[op] = dict(data,test=test.id())
            super().addSuccess(test)

    with patch.object(Document,"commit",observe):
        result = unittest.TextTestRunner(resultclass=Result,verbosity=2).run(suite)
    return saved,result


def fixture():
    d = Document()
    block = d.create("block","Housing",length=30,width=20,height=10)
    d.create("cylinder","Sleeve",x=43,y=16,height=18,diameter=12)
    d.create("extract_geometry","Lid",target=block,face="Top")
    d.create("curve_line","Segment",x=24,y=-8,x2=38,y2=-8,z2=0)
    d.create("curve_circle","Bore",x=10,y=-8,radius=4)
    d.create("curve_arc","Sweep",x=0,y=-6,radius=3,start=0,end=110)
    return d


def measure(shape):
    if shape is None:
        return {}
    if shape.isNull() or not shape.isValid():
        raise AssertionError("Invalid shape")
    from core.cad_values import bounds
    box = bounds(shape)
    return dict(solids=len(shape.Solids),faces=len(shape.Faces),edges=len(shape.Edges),
                mm=round(shape.Length,6),mm2=round(shape.Area,6),
                mm3=round(shape.Volume,6) if shape.Solids else 0,
                xyz_min_max_mm=[round(v,6) for v in (box.XMin,box.YMin,box.ZMin,box.XMax,box.YMax,box.ZMax)])


def equivalent(reference,actual):
    """Compare topology inventory, bounding box and integral measures after regeneration."""
    from math import isclose
    def same(a,b):
        return isclose(a,b,abs_tol=.00001,rel_tol=1e-7)
    if set(reference)!=set(actual):
        return False
    for key,value in reference.items():
        other = actual[key]
        if key=="xyz_min_max_mm":
            if any(not same(a,b) for a,b in zip(value,other)):
                return False
        elif not same(value,other):
            return False
    return True


def fresh(data):
    d = Document(data["units"])
    try:
        d.commit(d.plan_design(data["design"],data["uid"],data["nodes"],data["parameters"]))
        return d
    except Exception:
        d.close()
        raise


def flush():
    for _ in range(3):
        QApplication.processEvents()


def replay(w,op,data,folder):
    uid = data["uid"]
    path = folder/(op+".FCStd")
    initial = fresh(data)
    try:
        target = measure(initial.active.shapes.get(uid))
        initial.save(path)
    finally:
        initial.close()
    d = Document.open(path)
    w.replace(d)
    w.view.fit()
    flush()
    saved = measure(d.active.shapes.get(uid))
    if not equivalent(target,saved):
        raise AssertionError("Native reopen changed geometry")
    before = d.state(),d.depth
    w.activation(uid)
    flush()
    p = w.editor
    if not p or p.kind!=op:
        raise AssertionError("Activation did not restore this command")
    if not p.ok.isEnabled() or not p.change:
        raise AssertionError(p.feedback.text() if hasattr(p,"feedback") else "Disabled")
    preview = measure(p.change.model.parts[d.target].shapes.get(uid))
    if not equivalent(target,preview):
        raise AssertionError(f"Changed preview {target} vs {preview}")
    w.cancel()
    flush()
    if w.editor or (d.state(),d.depth)!=before:
        raise AssertionError("Cancel changed the native model")
    return dict(test=data["test"],measure=target)


def close_window(w):
    if w.caller:
        w.cancel()
    if w.editor:
        w.cancel()
    w.doc.saved = w.doc.state()
    w.close()
    w.deleteLater()
    flush()


def replay_all(samples):
    from tempfile import TemporaryDirectory
    import traceback
    app = QApplication.instance() or QApplication([])
    w = Window()
    w.resize(1480,860)
    w.show()
    flush()
    ok,bad = {},[]
    try:
        with TemporaryDirectory() as name:
            for key,data in sorted(samples.items()):
                print("Editing",key,flush=True)
                try:
                    ok[key] = replay(w,key,data,Path(name))
                except Exception as exc:
                    traceback.print_exc()
                    print("REJECT",key,str(exc),flush=True)
                    bad.append(key)
                    if w.editor:
                        w.cancel()
                flush()
    finally:
        close_window(w)
    print("Native editor trials",len(ok),"passed,",len(bad),"unresolved",*bad)
    return ok,bad


def open_and_cancel():
    from tempfile import TemporaryDirectory
    app = QApplication.instance() or QApplication([])
    d = fixture()
    w = Window(d)
    w.resize(1480,860)
    w.show()
    w.view.fit()
    flush()
    initial = d.state(),d.depth
    count = len(d.design[d.target]["features"])
    checked,samples = {},{}
    try:
        with TemporaryDirectory() as folder:
            for key in PART_COMMANDS:
                print("Opening",key,flush=True)
                w.select("")
                w.command(key)
                flush()
                p = w.editor
                if not p or p.kind!=key:
                    raise AssertionError(f"{key} did not open")
                labels = sorted(getattr(p,"fields",{}))
                if key=="isolate_geometry":
                    # The point of this command is to discard history. Check
                    # independent geometry via direct save/open, not re-edit.
                    first = d.design[d.target]["features"][0]["id"]
                    p.take(first)
                    flush()
                    if not p.ok.isEnabled():
                        raise AssertionError(p.feedback.text())
                active = p.ok.isEnabled()
                checked[key] = dict(fields=labels)
                if not active:
                    w.cancel()
                else:
                    p.ok.click()
                    flush()
                    if w.editor or d.depth!=initial[1]+1:
                        raise AssertionError(key+" did not commit exactly once")
                    adds = d.design[d.target]["features"][count:]
                    if not adds:
                        raise AssertionError(key+" did not create a feature")
                    r = adds[-1]
                    uid = r["id"]
                    result = measure(d.active.shapes.get(uid))
                    checked[key]["committed"] = result
                    if r["op"]==key:
                        samples[key] = dict(units=d.units,uid=uid,nodes=d.nodes,
                                            parameters=d.meta["parameters"],design=d.design,
                                            test="verification.base_trials.fixture")
                    elif key=="isolate_geometry":
                        if r["op"]!="imported" or d.active.parents[uid] or not result:
                            raise AssertionError("Isolation retained a source")
                        path = Path(folder)/"Independent.FCStd"
                        d.save(path)
                        check = Document.open(path)
                        try:
                            assert equivalent(result,measure(check.active.shapes[uid]))
                        finally:
                            check.close()
                        checked[key]["independent"] = True
                    w.command("undo")
                flush()
                if w.editor or (d.state(),d.depth)!=initial:
                    raise AssertionError(key+" changed the document on Cancel or Undo")
    finally:
        close_window(w)
    return checked,samples


def run_trials():
    from .base_sources import SOURCES
    from .snapshot import fingerprint,ROOT
    start = datetime.now(timezone.utc)
    tick = time.perf_counter()
    source = fingerprint(ROOT)
    if set(PART_COMMANDS)!=set(SOURCES)|{"isolate_geometry"}:
        raise AssertionError("Update the trial inputs for the changed part catalog")
    app = QApplication.instance() or QApplication([])
    cases = sorted(set(SOURCES.values())-{"verification.base_trials.fixture"})
    suite = unittest.defaultTestLoader.loadTestsFromNames(cases)
    saved,result = collect(suite,SOURCES)
    if (not result.wasSuccessful() or result.skipped or result.expectedFailures
            or result.testsRun!=len(cases)):
        raise AssertionError("Source tests failed or were skipped. No report published.")
    opened,initial = open_and_cancel()
    for key,test in SOURCES.items():
        if test=="verification.base_trials.fixture" and key in initial:
            saved[key] = initial[key]
    missing = set(SOURCES)-set(saved)
    if missing:
        raise AssertionError("Missing synthetic models for "+", ".join(sorted(missing)))
    verified,bad = replay_all(saved)
    if bad or set(verified)!=set(SOURCES):
        raise AssertionError("One or more native edits could not be verified")
    if not opened["isolate_geometry"].get("independent"):
        raise AssertionError("Missing independent geometry test")
    where = paths(TABS,NAMES)
    for k,v in verified.items():
        if not v["measure"]:
            raise AssertionError(k+" has no measured shape")
        opened[k]["reopened"] = v
    if fingerprint(ROOT)!=source:
        raise AssertionError("Source changed during the audit")
    return dict(
        command=r".\run.cmd benchmark-base",started_utc=start.isoformat(timespec="seconds"),
        seconds=round(time.perf_counter()-tick,3),source_sha256=source,freecad=App.Version()[:4],
        occt=Part.OCC_VERSION,qt=qVersion(),source_tests=result.testsRun,
        summary=dict(commands=len(NAMES),ribbon=len(where),opened=len(opened),
                     committed=sum("committed" in a for a in opened.values()),native=len(verified),
                     independent=sum("independent" in a for a in opened.values())),
        commands={k:dict(title=title,paths=where.get(k,[]),**opened.get(k,{}))
                  for k,title in sorted(NAMES.items())},
    )


def main():
    import shutil
    import subprocess
    from tempfile import TemporaryDirectory
    from .snapshot import sources
    if sys.argv[1:]==["--snapshot"]:
        report = run_trials()
        with (ROOT/"benchmark.json").open("x",encoding="utf-8",newline="\n") as out:
            out.write(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
        print("Base trials passed",report["summary"],flush=True)
        return 0
    destination = (Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/".runtime"/"base-review.json").resolve()
    if destination.suffix.lower()!=".json" or destination.exists():
        raise ValueError("Choose a new JSON report path")
    destination.parent.mkdir(parents=True,exist_ok=True)
    checks = ROOT/".runtime"/"checks"
    checks.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=checks,prefix="base-") as name:
        build = Path(name)
        for file in sources(ROOT):
            (build/file).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/file,build/file)
        source = fingerprint(build)
        if source!=fingerprint(ROOT):
            raise RuntimeError("Source changed during copy. Retry verification.")
        result = subprocess.run([sys.executable,"-IB","runtime/entry.py","verification.base_trials","--snapshot"],cwd=build)
        if result.returncode:
            return result.returncode
        body = (build/"benchmark.json").read_bytes()
        if json.loads(body)["source_sha256"]!=source:
            raise AssertionError("Audit result does not match the source")
        with destination.open("xb") as f:
            f.write(body)
        print("Saved",destination)
        if source!=fingerprint(ROOT):
            print("Working tree changed. Results identify the tested snapshot.")
    return 0


if __name__=="__main__":
    sys.exit(main())



