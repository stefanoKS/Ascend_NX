"""Disposable worker used by the UR10e ZIP/STEP picker. No installation required."""
import FreeCAD  # noqa: F401
import json
from pathlib import Path
import sys

from .ur10e_step import from_step


def prepare(source, folder):
    # Only use the new worker directory. The UI validates the native copy before
    # allowing a document replacement. Never modify the source or a user save.
    folder.mkdir()
    doc, audit = from_step(source, progress=lambda message: print("UR> "+message, flush=True))
    try:
        print("UR> Preparing the native assembly", flush=True)
        doc.host.saveCopy(str(folder/"assembly.FCStd"))
        with (folder/"measurements.json").open("x", encoding="utf-8") as stream:
            json.dump(audit, stream, ensure_ascii=False, allow_nan=False)
    finally:
        doc.close()


if __name__ == "__main__":
    try:
        prepare(Path(sys.argv[1]), Path(sys.argv[2]))
    except (RuntimeError, OSError, ValueError) as exc:
        print("UR! "+str(exc), flush=True)
        sys.exit(1)
