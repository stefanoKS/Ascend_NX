"""T15 native cycles on a linked assembly and a parametric blind-hole array."""

import FreeCAD as App
import Part
import ctypes as ct
from ctypes import wintypes
from datetime import datetime, timezone
import gc
import json
import math
from pathlib import Path
import platform
from statistics import median
import sys
import tempfile
import time

from core.guide import guide
from core.model import Document
from .snapshot import ROOT, fingerprint


class Memory(ct.Structure):
    _fields_=[("size",wintypes.DWORD),("faults",wintypes.DWORD)]
    _fields_+=[(name,ct.c_size_t) for name in ("peak","working","p1","p2","p3","p4","page","page_peak","private")]


def memory():
    gc.collect()
    kernel=ct.WinDLL("kernel32",use_last_error=True)
    kernel.GetCurrentProcess.restype=wintypes.HANDLE
    handle=wintypes.HANDLE(kernel.GetCurrentProcess())
    count=wintypes.DWORD()
    info=Memory()
    info.size=ct.sizeof(info)
    if not kernel.K32GetProcessMemoryInfo(handle,ct.byref(info),info.size) or not kernel.GetProcessHandleCount(handle,ct.byref(count)):
        raise ct.WinError(ct.get_last_error())
    return dict(working_mib=round(info.working/2**20,3),private_mib=round(info.private/2**20,3),
                peak_working_mib=round(info.peak/2**20,3),handles=count.value,documents=len(App.listDocuments()))


def check(value,reason):
    if not value:
        raise RuntimeError(reason)


def patterned():
    d=Document()
    d.parameter("Pitch","length",6)
    stock=d.create("block","Bar",length=100,width=16,height=6)
    pilot=d.create("hole","Pilot",target=stock,x=4,y=8,diameter=2,depth=3,through=False)
    d.create("pattern","Stations",base=stock,target=pilot,count=12,pitch="Pitch")
    d.host.clearUndos()
    return d


def inspect(d,kind,value):
    volumes=[]
    for path,pid in d.model.owners.items():
        p=d.model.parts[pid]
        for key in p.outputs:
            shape=p.shapes[key]
            if shape.Solids:
                check(shape.isValid(),f"Invalid solid in {path}")
                volumes.extend(s.Volume for s in shape.Solids)
    if kind=="Guide":
        check(len(volumes)==5 and len(d.model.owners)==7,"Changed product structure")
        paths={r["name"]:k for k,r in d.model.occurrences.items()}
        check(d.model.owners[paths["Pin-L"]]==d.model.owners[paths["Pin-R"]],"Lost pin instance")
        for name,x in (("Pin-L",-value),("Pin-R",value)):
            check(math.dist(d.model.world[paths[name]].o,(x,0,10))<1e-6,"Mate drift")
        expected=72000+512*math.pi+2*(3072-12*math.pi)
    else:
        check(len(volumes)==1,"Extra stock after pattern")
        s=d.active.shapes[next(iter(d.active.outputs))]
        for i in range(12):
            pt=App.Vector(4+i*value,8,5)
            check(not s.isInside(pt,1e-7,True),"Pilot did not follow pitch")
            pt.z=1
            check(s.isInside(pt,1e-7,True),"Blind hole floor missing")
        expected=9600-36*math.pi
    actual=sum(volumes)
    check(abs(expected-actual)<1e-5,"Solid volume drift")
    return abs(expected-actual)


def run_fixture(root,kind,parameter,values,count):
    d=guide() if kind=="Guide" else patterned()
    current=values[0]
    path=Path(root,kind+".FCStd")
    timings={}
    def timed(name,fn,*args):
        tick=time.perf_counter()
        out=fn(*args)
        timings.setdefault(name,[]).append((time.perf_counter()-tick)*1000)
        return out
    deviation=0
    samples=[]
    try:
        for i in range(count):
            before=d.state()
            value=values[(i+1)%len(values)]
            timed("edit",d.parameter,parameter,"length",value)
            saved=d.state()
            check(saved!=before and d.depth==1,"Lost edit transaction")
            deviation=max(deviation,inspect(d,kind,value))
            timed("undo",d.undo)
            check(d.state()==before,"Undo lost native content")
            deviation=max(deviation,inspect(d,kind,current))
            timed("redo",d.redo)
            check(d.state()==saved,"Redo lost native content")
            timed("save",d.save,path)
            d.close()
            d=timed("reopen",Document.open,path)
            check(d.state()==saved and not d.dirty and d.depth==0,"Reopen changed the document")
            deviation=max(deviation,inspect(d,kind,value))
            current=value
            if (i+1) in (1,5,count) or (i+1)%10==0:
                status=memory()
                check(status["documents"]==1,"Leaked host documents")
                samples.append(dict(cycle=i+1,**status))
                print(kind,i+1,status,flush=True)
    finally:
        d.close()
    stats={}
    for op,data in timings.items():
        stats[op]=dict(median=round(median(data),3),p95=round(sorted(data)[math.ceil(len(data)*.95)-1],3),worst=round(max(data),3))
    return dict(model=kind,parameter=parameter,values_mm=values,cycles=count,milliseconds=stats,
                max_volume_error_mm3=deviation,process_samples=samples,bytes_saved=path.stat().st_size)


def main():
    quick="--quick" in sys.argv
    extended="--extended" in sys.argv
    count=3 if quick else 250 if extended else 50
    start=time.perf_counter()
    report=dict(command=r".\run.cmd endurance"+(" --extended" if extended else ""),started_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                source_sha256=fingerprint(ROOT),fixture="Guide revision 1 and a 100 x 16 x 6 mm bar with 12 blind holes",
                system=platform.system()+" "+platform.release()+" "+platform.machine(),freecad=App.Version()[:4],
                occt=Part.OCC_VERSION,python=platform.python_version(),start=memory())
    with tempfile.TemporaryDirectory(prefix="Native cycles ") as tmp:
        report["results"]=[
            run_fixture(tmp,"Guide","HalfSpacing",[35,32,36,37,34],count),
            run_fixture(tmp,"Bar","Pitch",[6,6.25,5.5,7,6.5],count),
        ]
    report.update(end=memory(),elapsed_seconds=round(time.perf_counter()-start,3))
    check(report["end"]["documents"]==report["start"]["documents"]==0,"Leaked documents")
    if not quick:
        out=ROOT/"docs/evidence"/("endurance-extended.json" if extended else "endurance.json")
        out.write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")
    print(f"{count*2} edit/undo/redo/save/reopen cycles passed in {report['elapsed_seconds']}s")


if __name__=="__main__":
    main()
