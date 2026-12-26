"""Run against one immutable copy of the program, tests and synthetic fixtures."""
from pathlib import Path
import hashlib
import os
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def sources(base):
    for package in [*sorted((base / "src").iterdir()), base / "tests", base / "verification"]:
        if package.is_dir() and (package / "__init__.py").is_file():
            for module in sorted(package.rglob("*.py")):
                yield module.relative_to(base)
    yield from map(Path, (
        "run.cmd",
        "Ascend NX.cmd",
        "runtime/README.md",
        "runtime/entry.py",
        "runtime/setup.ps1",
        "bat/AscendNX.ico",
        "bat/AscendNX.png",
        "bat/Create Desktop Shortcut.bat",
        "bat/GettingStarted.html",
        "bat/Install Offline.bat",
        "bat/Install.bat",
        "bat/Launch.pyw",
        "bat/setup/Install-Core.ps1",
        "bat/setup/Setup.ps1",
        "bat/setup/Setup.xaml",
        "bat/setup/Welcome.ps1",
        "bat/setup/stage.py",
        "verification/check_installer.ps1",
        "examples/Guide.step",
        "examples/IndexSet.step",
        "examples/LinearStage.step",
        "examples/Open Four Bar.cmd",
        "examples/Open Guide.cmd",
        "examples/Open Index Set.cmd",
        "examples/Open Linear Stage.cmd",
        "examples/Open STEP Guide.cmd",
        "examples/Open UR10e.cmd",
        "examples/Open example.cmd",
        "docs/FEATURES.md",
        "docs/evidence/nx2406-extract.json",
        "docs/evidence/nx2406-local.json",
        "docs/evidence/nx2406-moves.json",
        "docs/evidence/nx2406-output.json",
        "docs/evidence/nx2406-schemas.json",
        "docs/evidence/nx2406-seat.json",
        "docs/evidence/nx2406-series.json",
        "docs/evidence/nx2406-shapes.json",
        "docs/evidence/nx2406-stage.json",
        "docs/fixtures/guide-fixture.json",
    ))


def fingerprint(base):
    digest = hashlib.sha256()
    for path in sources(base):
        data = (base / path).read_bytes()
        if path.suffix.lower() in {".py", ".pyw", ".cmd", ".bat", ".md", ".html", ".ps1", ".xaml"}:
            data = data.replace(b"\r\n", b"\n")
        digest.update(path.as_posix().encode() + b"\0" + data + b"\0")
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
        result=subprocess.run([sys.executable,"-IB","runtime/entry.py","verification"],cwd=copy)
        if result.returncode:
            return result.returncode
        if fingerprint(copy)!=fingerprint(ROOT):
            print("The working tree changed during verification. The report describes the tested snapshot.")
        for dest in ("docs/evidence/regression.json","docs/COVERAGE.md","docs/evidence/actions.json","docs/ACTIONS.md"):
            os.replace(copy/dest,ROOT/dest)
    return 0


if __name__=="__main__":
    sys.exit(main())
