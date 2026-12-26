"""Create a private offline copy from explicit program files and the untouched upstream runtime."""
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time
import zipfile

from .snapshot import ROOT,fingerprint,sources

ARCHIVE=Path(".runtime/FreeCAD_26.3-Windows-x86_64.7z")
CHECKSUM="097f7bb05e43770583599ed9f079ae3a70649be23a776fa7c426cb33c3413a5a"
ARTIFACT=ROOT/"dist/Ascend_NX-Windows-x64-offline.zip"
PROGRAMS = {
    "additive", "analysis_tools", "annotations3d", "assembly", "automation_api",
    "cam_review", "composites", "core", "curve_tools", "detailing",
    "direct", "exchange", "faceted", "forming", "immersive",
    "lightweight", "machining", "modeling", "modules", "neutral_io",
    "pcb", "revisions", "routing", "sheetmetal", "sketching",
    "structures", "studies2d", "tooling", "ui",
}


def files():
    first_party = set(sources(ROOT))
    support = {Path("bat/setup/stage.py"), Path("runtime/entry.py")}
    for path in first_party:
        if path.suffix != ".py" or path in support or path.parts[0] in {"tests", "verification"}:
            continue
        if path.parts[0] != "src" or path.parts[1] not in PROGRAMS:
            raise ValueError(f"Review the package allowlist before adding {path}")
    for name in (
        "README.md", "HANDOVER.md", "STATUS.md", "PLAN.md", "AGENTS.md",
        "bat/README.md", "src/README.md", "src/automation_api/README.md", "examples/README.md",
        "tests/README.md", "verification/README.md", "docs/HANDOVER-SHA256.txt",
    ):
        if (ROOT / name).is_file():
            first_party.add(Path(name))
    for pattern in (
        "docs/*.md", "docs/guides/*.md", "docs/reports/*.pdf", "docs/reports/*.xlsx",
        "docs/evidence/*.json", "docs/evidence/*.png", "docs/evidence/play-stage.mp4",
        "docs/fixtures/*.json", "docs/usability/*.py", "docs/usability/*.html",
        "docs/usability/*.md", "docs/usability/*.svg", "docs/usability/*.css",
        "docs/usability/reviews.json", "docs/usability/gallery.inc",
        "docs/usability/evidence/*.png", "docs/usability/evidence/*.svg",
        "docs/usability/evidence/*.json",
    ):
        first_party.update(p.relative_to(ROOT) for p in ROOT.glob(pattern))
    return sorted(first_party)


def sha(source):
    with source.open("rb") as fh:
        return hashlib.file_digest(fh,"sha256").hexdigest()


def contents():
    if sha(ROOT/ARCHIVE)!=CHECKSUM:
        raise ValueError("Pinned runtime package failed verification")
    manifest=[]
    source_hash=fingerprint(ROOT)
    for path in files():
        source=ROOT/path
        if source.is_symlink() or not source.resolve().is_relative_to(ROOT):
            raise ValueError("Only workspace files belong in a local package")
        data=source.read_bytes()
        manifest.append((path.as_posix(),data))
    if source_hash!=fingerprint(ROOT):
        raise ValueError("Program changed during packaging. Run again")
    return manifest,source_hash


def package():
    entries,source=contents()
    ARTIFACT.parent.mkdir(exist_ok=True)
    if not ARTIFACT.parent.resolve().is_relative_to(ROOT):
        raise ValueError("Use a local dist directory")
    data=dict(source_sha256=source,created_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
              runtime_sha256=CHECKSUM,files={path:hashlib.sha256(content).hexdigest() for path,content in entries})
    with tempfile.TemporaryDirectory(dir=ARTIFACT.parent) as stage:
        temp=Path(stage)/ARTIFACT.name
        with zipfile.ZipFile(temp,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=5) as archive:
            for name,blob in entries:
                archive.writestr("Ascend_NX/"+name,blob)
            archive.writestr("Ascend_NX/OFFLINE-MANIFEST.json",json.dumps(data,indent=2)+"\n")
            archive.writestr("Ascend_NX/.runtime/offline-only","The included runtime archive is required.\n")
            archive.write(ROOT/ARCHIVE,"Ascend_NX/"+ARCHIVE.as_posix(),compress_type=zipfile.ZIP_STORED)
        with zipfile.ZipFile(temp) as z:
            if z.testzip() is not None:
                raise ValueError("Archive failed its integrity check")
            for entry in z.namelist():
                if entry.lower().endswith((".prt",".fcstd",".log",".dll",".exe")):
                    raise ValueError("Unexpected private or unpackaged file in archive")
        os.replace(temp,ARTIFACT)
    digest=sha(ARTIFACT)
    ARTIFACT.with_suffix(".zip.sha256").write_text(digest+"  "+ARTIFACT.name+"\n",encoding="ascii")
    print(ARTIFACT.name,ARTIFACT.stat().st_size,"bytes",digest,flush=True)


def verify():
    """Exercise setup with a clean profile and sanitized environment on this host."""
    if sha(ARTIFACT)!=ARTIFACT.with_suffix(".zip.sha256").read_text(encoding="ascii").split()[0]:
        raise ValueError("Archive differs from its recorded checksum")
    root=(ROOT/".runtime/checks").resolve()
    if not root.is_relative_to(ROOT):
        raise ValueError("Tests require a local temporary directory")
    root.mkdir(exist_ok=True,parents=True)
    record={"host":platform.system()+" "+platform.release()+" "+platform.machine(),
            "date_utc":datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "scope":"Fresh extraction and isolated standard Windows process environment on the development host. No network fallback in setup. No clean virtual machine or packet capture.",
            "archive":ARTIFACT.name,"runtime_sha256":CHECKSUM,"commands":[]}
    with tempfile.TemporaryDirectory(dir=root,prefix="Offline ") as folder:
        stage=Path(folder).resolve()
        if stage.parent!=root:
            raise RuntimeError("Unexpected test destination")
        with zipfile.ZipFile(ARTIFACT) as z:
            for entry in z.infolist():
                if not (stage/entry.filename).resolve().is_relative_to(stage/"Ascend_NX"):
                    raise ValueError("Unexpected archive member")
            z.extractall(stage)
        app=stage/"Ascend_NX"
        data=json.loads((app/"OFFLINE-MANIFEST.json").read_text())
        for name,expected in data["files"].items():
            path=(app/name).resolve()
            if not path.is_relative_to(app) or sha(path)!=expected:
                raise ValueError(f"Invalid package file {name}")
        if sha(app/ARCHIVE)!=CHECKSUM or not (app/".runtime/offline-only").is_file():
            raise ValueError("Test requires the unmodified runtime and offline marker")
        record["source_sha256"]=data["source_sha256"]
        record["manifest_files"]=len(data["files"])
        profile=stage/"profile"
        profile.mkdir()
        temp=stage/"tmp"
        temp.mkdir()
        system=Path(os.environ["SystemRoot"])
        env={key:os.environ[key] for key in ("SystemRoot","WINDIR","COMSPEC","PATHEXT","PROCESSOR_ARCHITECTURE",
             "NUMBER_OF_PROCESSORS","PROGRAMDATA","OS","SystemDrive","ProgramFiles","ProgramFiles(x86)","ProgramW6432") if key in os.environ}
        env.update(PATH=os.pathsep.join(map(str,[system/"System32",system,system/"System32/WindowsPowerShell/v1.0"])),
                   USERPROFILE=str(profile),APPDATA=str(profile),LOCALAPPDATA=str(profile),TEMP=str(temp),TMP=str(temp))
        for args in (["--smoke-test"],["--smoke-test","--guide"],["--smoke-test","--four-bar"],["--smoke-test","--stage"],["--smoke-test","--index-set"],["--smoke-test","examples/Guide.step"],
                     ["test","tests.independent.test_t00","tests.integration.test_continuous","tests.integration.test_expressions","tests.exchange.test_step","tests.exchange.test_step_output","tests.exchange.test_trim_exchange","tests.exchange.test_multi_item","tests.exchange.test_curve_items","tests.integration.test_grip_values","tests.accept_modeling.test_primitives","tests.history_edits.test_group_panel","tests.history_edits.test_dimensions","tests.integration.test_navigation","tests.motion.test_screw","tests.motion.test_articulation","tests.accept_exchange.test_machine","tests.exchange.test_local_products","tests.detailing.test_move_object","tests.detailing.test_move_ui","tests.detailing.test_separate","tests.detailing.test_extraction","tests.detailing.test_extraction_ui","tests.face_options.test_translation","tests.face_options.test_driving","tests.face_options.test_drive_ui","tests.mate_options.test_seating","tests.mate_options.test_seat_evidence"]):
            begin=time.monotonic()
            result=subprocess.run([str(app/"run.cmd"),*args],cwd=app,env=env,timeout=540,stdout=subprocess.PIPE,
                 stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
            output=result.stdout.decode(errors="replace")
            sec=round(time.monotonic()-begin,3)
            if result.returncode!=0 or "Traceback" in output or (args[0]=="test" and "OK" not in output):
                print(output[-1800:])
                raise RuntimeError("Offline verification failed for "+" ".join(args))
            record["commands"].append(dict(command="run.cmd "+" ".join(args),elapsed_seconds=sec,exit_code=result.returncode))
            print("Passed"," ".join(args),sec,"seconds",flush=True)
    (ROOT/"docs/evidence/offline.json").write_text(json.dumps(record,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    if "--verify-only" not in sys.argv:
        package()
    if "--verify" in sys.argv or "--verify-only" in sys.argv:
        verify()
