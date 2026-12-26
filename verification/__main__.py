"""Run discovery and publish its reproducible, non-sensitive evidence on success."""

import FreeCAD as App  # Load host modules before Python test discovery.
import os
import platform
import sys
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path

import numpy
import Part
import PySide6
import scipy
import vtk
from PySide6.QtCore import qVersion

from .coverage import write,register
from . import actions
from .snapshot import fingerprint

ROOT=Path(__file__).resolve().parents[1]


class Results(unittest.TextTestResult):
    def __init__(self,*a,**kw):
        super().__init__(*a,**kw)
        self.passed=[]
    def startTest(self,test):
        actions.begin(test)
        super().startTest(test)
    def addSuccess(self,test):
        self.passed.append(test.id())
        super().addSuccess(test)


def main():
    started=datetime.now(timezone.utc).isoformat(timespec="seconds")
    before=fingerprint(ROOT)
    suite=unittest.defaultTestLoader.discover("tests",top_level_dir=".")
    t0=time.perf_counter()
    result=unittest.TextTestRunner(resultclass=Results,verbosity=2).run(suite)
    duration=round(time.perf_counter()-t0,3)
    if not result.wasSuccessful() or result.skipped or len(result.passed)!=result.testsRun:
        print("A test failed or was skipped. The previous successful report is unchanged.")
        return 1
    after=fingerprint(ROOT)
    if before!=after:
        print("Source changed during discovery. Rerun verify on a stable tree.")
        return 2
    report=dict(started_utc=started,command=r".\run.cmd verify",elapsed_seconds=duration,
        system=platform.system()+" "+platform.release()+" "+platform.machine(),
        platform=os.environ.get("QT_QPA_PLATFORM","default"),freecad=App.Version()[:4],
        occt=Part.OCC_VERSION,python=platform.python_version(),qt=qVersion(),pyside=PySide6.__version__,
        scipy=scipy.__version__,numpy=numpy.__version__,vtk=vtk.vtkVersion.GetVTKVersion(),
        source_sha256=after,tests_run=result.testsRun,passed=sorted(result.passed))
    report["measured_commands"]=actions.publish(report,ROOT/"docs",register())
    write(report)
    print(f"Verified {result.testsRun} tests in {duration}s. See docs/COVERAGE.md.")
    return 0


if __name__=="__main__":
    sys.exit(main())
