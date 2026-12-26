"""One headless STEP job. Only the UI process can publish a destination."""

# FreeCAD initializes the embedded interpreter on first import.
import FreeCAD  # noqa: F401
import json
from pathlib import Path
import sys

from core.model import Document


def stage(message):
    print("STEP> " + message, flush=True)


def restore_scope(doc, job):
    """Restore the session-only paths and occurrence-qualified visibility pairs."""
    doc.make_work_part(job["work"])
    if job["unloaded"]:
        doc.set_loaded(job["unloaded"], False)
    options = job["options"].copy()
    options["visible"] = {tuple(pair) for pair in options["visible"]}
    return options


def run(folder):
    job = json.loads((folder / "request.json").read_text(encoding="utf-8"))
    native = folder / "snapshot.FCStd"
    if job["operation"] == "import":
        stage("Reading and checking STEP geometry and placements")
        doc, report = Document.from_step(job["source"])
        try:
            stage("Preparing the editable import")
            doc.host.saveCopy(str(native))
        finally:
            doc.close()
        artifact = native
    elif job["operation"] == "export":
        stage("Checking the native snapshot")
        # Document.open reads only the validated project subset. Work Part
        # and residency are session state and are absent from the FCStd file.
        doc = Document.open(native)
        try:
            options = restore_scope(doc, job)
            artifact = Path(job["staging"]) / "verified.step"
            stage("Writing STEP and checking the result by reading it back")
            report = doc.export_step(artifact, **options)
        finally:
            doc.close()
    else:
        raise ValueError("Unknown STEP operation")
    stage("Preparing the transfer report")
    with (folder / "result.json").open("x", encoding="utf-8") as out:
        json.dump({"report": report, "size": artifact.stat().st_size}, out,
                  ensure_ascii=False, allow_nan=False)


if __name__ == "__main__":
    try:
        run(Path(sys.argv[1]))
    except Exception as exc:
        print("STEP! " + " ".join(str(exc).splitlines()), flush=True)
        sys.exit(1)
