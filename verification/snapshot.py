"""Run against one immutable copy of the program, tests and synthetic fixtures."""
from pathlib import Path
import hashlib
import os
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]


def sources(base):
    for package in sorted(base.iterdir()):
        if package.is_dir() and (package/"__init__.py").is_file():
            for module in sorted(package.rglob("*.py")):
                yield module.relative_to(base)
    yield from map(Path,("run.cmd","Ascend NX.cmd","Open UR10e.cmd","runtime/setup.ps1","docs/FEATURES.md",
                         "bat/Install.bat","bat/Install Offline.bat","bat/Create Desktop Shortcut.bat",
                         "bat/Setup.ps1","bat/Welcome.ps1","bat/Setup.xaml","bat/Install-Core.ps1",
                         "bat/Launch.pyw","bat/stage.py","bat/GettingStarted.html","bat/AscendNX.ico",
                         "bat/AscendNX.png","runtime/README.md","verification/check_installer.ps1",
                         "docs/fixtures/guide-fixture.json","examples/Guide.step",
                         "docs/evidence/nx2406-schemas.json","docs/evidence/nx2406-output.json",
                         "docs/evidence/nx2406-series.json","docs/evidence/nx2406-stage.json",
                         "Open STEP Guide.cmd","docs/evidence/nx2406-seat.json","docs/evidence/nx2406-extract.json",
                         "examples/IndexSet.step","Open Index Set.cmd","docs/evidence/nx2406-moves.json",
                         "examples/LinearStage.step","Open Linear Stage.cmd","docs/evidence/nx2406-local.json","docs/evidence/nx2406-shapes.json"))


def fingerprint(base):
    digest=hashlib.sha256()
    for path in sources(base):
        digest.update(path.as_posix().encode()+b"\0")
        digest.update((base/path).read_bytes().replace(b"\r\n",b"\n")+b"\0")
    return digest.hexdigest()


def main():
    checks=(ROOT/".runtime/checks").resolve()
    if not checks.is_relative_to(ROOT):
        raise ValueError("Test data directory must be inside the application workspace")
    checks.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=checks,prefix="frozen-") as folder:
        copy=Path(folder)
        for path in sources(ROOT):
            (copy/path).parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(ROOT/path,copy/path)
        if fingerprint(copy)!=fingerprint(ROOT):
            raise RuntimeError("Source changed during copy. Retry verification")
        (copy/"docs/evidence").mkdir(exist_ok=True)
        result=subprocess.run([sys.executable,"-Es","-m","verification"],cwd=copy)
        if result.returncode:
            return result.returncode
        if fingerprint(copy)!=fingerprint(ROOT):
            print("The working tree changed during verification. The report describes the tested snapshot.")
        for dest in ("docs/evidence/regression.json","docs/COVERAGE.md","docs/evidence/actions.json","docs/ACTIONS.md"):
            os.replace(copy/dest,ROOT/dest)
    return 0


if __name__=="__main__":
    sys.exit(main())
