"""Read-only native and STEP validation. One report per file, even after failures."""

import os
from pathlib import Path

from core.library_graph import model_check
from core.model import Document
from .session import preserve_host


SUFFIXES = (".fcstd", ".step", ".stp")


def files(folder, recursive=False):
    path = Path(folder)
    if not path.is_dir():
        raise ValueError("Choose a folder of native or STEP files")

    def error(exc):
        raise exc

    for base, dirs, names in os.walk(path, followlinks=False, onerror=error):
        dirs[:] = (
            sorted(
                d
                for d in dirs
                if not (Path(base) / d).is_symlink() and not (Path(base) / d).is_junction()
            )
            if recursive
            else []
        )
        for name in sorted(names, key=str.casefold):
            item = Path(base) / name
            if item.suffix.lower() in SUFFIXES and not item.is_symlink() and item.is_file():
                yield item


def validate_file(path):
    path = Path(path)
    report = dict(path=str(path), status="Failed", issues=[], definitions=0, occurrences=0)
    with preserve_host():
        doc = None
        try:
            if path.suffix.lower() == ".fcstd":
                doc = Document.open(path)
            elif path.suffix.lower() in (".step", ".stp"):
                doc, transfer = Document.from_step(path)
                report["transfer"] = transfer
            else:
                raise ValueError("Choose a native project or STEP file")
            report.update(
                definitions=len(doc.design), occurrences=len(doc.model.occurrences), units=doc.units
            )
            issues = model_check(doc)
            checked = set()
            for occurrence in doc.model.world:
                state = doc.model.at(occurrence)
                key = getattr(state, "installed_key", None)
                if key and key not in checked:
                    checked.add(key)
                    for uid in state.outputs:
                        if not state.shapes[uid].isValid():
                            issues.append(
                                dict(
                                    id=uid,
                                    name=doc.model.label(occurrence),
                                    category="Geometry",
                                    message="Invalid installed shape",
                                )
                            )
            report["issues"] = issues
            report["status"] = (
                "Failed"
                if any(i["category"] in ("Reference", "Geometry", "Metadata") for i in issues)
                else "Review"
                if issues or report.get("transfer", {}).get("warnings")
                else "Passed"
            )
        except (
            ValueError,
            OSError,
            RuntimeError,
            ArithmeticError,
            TypeError,
            KeyError,
            IndexError,
        ) as exc:
            report["issues"].append(dict(name=path.name, category="Read", message=str(exc)))
        finally:
            if doc is not None:
                doc.close()
    return report


def validate_folder(folder, recursive=False):
    """Stream in deterministic order. Stop iteration to cancel without touching files."""
    for path in files(folder, recursive):
        yield validate_file(path)
