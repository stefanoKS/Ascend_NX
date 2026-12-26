"""T15 interactive cost with exact reused boxes, a working plate and the Qt viewport.

The local benchmark renders the full viewport at each sample. It excludes physical
monitor scan-out and does not depend on a running instance of another CAD program.
"""
import os
import time
os.environ['GPT_NX_MEASURE_START']=str(time.perf_counter())
import FreeCAD as App
import time
import json
import math
import os
import platform
from statistics import median
import sys
from datetime import datetime, timezone

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
import Part

from core.design import part,feature,token,component
from core.frames import Frame,ABS
from core.guide import guide
from core.model import Document
from ui.window import Window
from .snapshot import fingerprint,ROOT


def timed(fn,count):
    samples=[]
    for i in range(count+6):
        tick=time.perf_counter()
        fn(i)
        dt=(time.perf_counter()-tick)*1000
        if i>=6:
            samples.append(dt)
    return {"n":len(samples),"median_ms":round(median(samples),3),"mean_ms":round(sum(samples)/len(samples),3),
            "p95_ms":round(sorted(samples)[math.ceil(.95*count)-1],3),"max_ms":round(max(samples),3)}


def array(n=500):
    d=Document()
    d.parameter("Stock","length","3 mm")
    design=d.design
    key=token("P")
    source=part("Repeated stock")
    body=feature("block","Sample",dict(length=8,width=6,height="Stock"))
    source["features"].append(body)
    design[key]=source
    for i in range(n):
        f=Frame((10*(i%25),8*(i//25),0))
        design["root"]["components"].append(component(key,f"Item {i+1}",f,fixed=True))
    d.commit(d.plan_design(design))
    assert len(d.model.occurrences)==n
    return d


def window(d):
    w=Window(d)
    w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    w.resize(1920,1080)
    w.show()
    QApplication.processEvents()
    w.view.fit()
    w.view.grab()
    return w


def close(w):
    w.cancel()
    w.doc.saved=w.doc.state()
    w.close()
    w.deleteLater()
    QApplication.processEvents()


def bench(count):
    app=QApplication.instance() or QApplication([])
    w=window(Document())
    cold=1000*(time.perf_counter()-float(os.environ.pop('GPT_NX_MEASURE_START')))
    close(w)
    report=dict(date_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        fixture="T15 revision 1. One 8 x 6 x 3 mm solid, 25 columns, row pitch 8 mm, column pitch 10 mm",
        machine=platform.machine(),processor=platform.processor(),system=platform.system()+" "+platform.release(),
        python=platform.python_version(),occt=Part.OCC_VERSION,freecad=App.Version()[:4],qt_platform=app.platformName(),
        source_sha256=fingerprint(ROOT),command=r".\run.cmd benchmark-assembly",
        cold_blank_python_to_first_paint_ms=round(cold,2))
    w=window(guide())
    d=w.doc
    def preview(i):
        change=d.prepare_parameter("HalfSpacing","length",f"{35+i%2} mm")
        w.refresh_scene(change)
        w.view.grab()
    report["plate_preview"]=timed(preview,count)
    close(w)
    d=array(100)
    def update(i):
        d.parameter("Stock","length",f"{3+i%2} mm")
        assert len(d.model.owners)==101
        owner=next(k for k in d.model.parts if k!="root")
        assert abs(next(iter(d.model.parts[owner].shapes.values())).Volume-48*(3+i%2))<1e-6
    report["commit_100"]=timed(update,count)
    d.close()
    d=array()
    w=window(d)
    v=w.view
    assert len(v.scene.items)==500
    report["window_px"]=[w.width(),w.height()]
    report["viewport_px"]=[v.width(),v.height()]
    report["pixel_ratio"]=v.devicePixelRatioF()
    renderer=v.scene._renderer
    report["renderer"]=renderer.__class__.__module__
    report["triangles"]=sum(len(item.mesh.triangles) for item in v.scene.items)
    if hasattr(renderer,"window"):
        report["adapter"]=next((s.strip() for s in renderer.window.ReportCapabilities().splitlines() if "renderer string" in s.lower()),"")
    def orbit(i):
        v.orbit(v.pivot(),2 if i%2 else -2,1 if i%2 else -1)
        v.grab()
    report["orbit_500"]=timed(orbit,count)
    report["orbit_fps"]=round(1000/report["orbit_500"]["mean_ms"],2)
    v.orient(ABS)
    v.fit()
    v.grab()
    def hover(i):
        p=v.project((10*(i%25)+4,8*(i//25%20)+3,3))
        hits=v.candidates(p)
        if not hits:
            raise AssertionError(f"Missed component at {p}")
        v.set_hover(hits[0])
        v.grab()
    report["hover_500"]=timed(hover,count)
    close(w)
    report["targets_met"]=dict(orbit=report["orbit_fps"]>=30,hover=report["hover_500"]["p95_ms"]<100,
        preview=report["plate_preview"]["p95_ms"]<250,update=report["commit_100"]["p95_ms"]<1000)
    return report


def main():
    short="--short" in sys.argv
    report=bench(6 if short else 40)
    content=json.dumps(report,indent=2)
    print(content,flush=True)
    if not short:
        (ROOT/"docs/evidence/performance.json").write_text(content+"\n",encoding="utf8")

if __name__=="__main__":
    main()
