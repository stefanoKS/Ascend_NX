"""Isolated, cancellable STEP translation for the two File menu commands."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic

from PySide6.QtCore import QEventLoop, QProcess, QProcessEnvironment, Qt, QTimer
from PySide6.QtWidgets import QApplication, QProgressDialog

from core.model import Document

ROOT = Path(__file__).resolve().parents[1]
IMPORT_BYTES = 1024 * 1024


def large_export(graph):
    """Use the already resolved scope, without meshing or serializing any bodies."""
    records = faces = edges = retained = 0
    for product in graph.values():
        records += len(product["children"]) + len(product["bodies"])
        if records >= 32:
            return True
        for body in product["bodies"]:
            retained += len(body.get("step_solid", {}).get("payload", ""))
            if retained >= IMPORT_BYTES:
                return True
            shape = body["shape"]
            faces += len(shape.Faces)
            if faces >= 200:
                return True
            edges += len(shape.Edges)
            if edges >= 800:
                return True
    return False


class Progress:
    def __init__(self, w, title, message):
        self.started = monotonic()
        self.message = message
        self.popup = QProgressDialog(message, "Cancel", 0, 0, w)
        self.popup.setObjectName("step_progress")
        self.popup.setWindowTitle(title)
        self.popup.setWindowModality(Qt.ApplicationModal)
        self.popup.setMinimumWidth(420)
        self.popup.setMinimumDuration(0)
        # Escape can arrive before the Cancel button's shortcut activates.
        # In that interval QDialog.reject hides the window but leaves the
        # progress flag clear. Route this path through the same cancel signal.
        self.popup.rejected.connect(self.popup.canceled)
        self.timer = QTimer(self.popup)
        self.timer.timeout.connect(self.tick)
        self.timer.start(500)
        self.popup.show()

    def tick(self):
        elapsed = int(monotonic() - self.started)
        self.popup.setLabelText(f"{self.message}\nElapsed {elapsed//60}:{elapsed%60:02d}")

    def cancelled(self, message=None):
        # Deliver Cancel even if the click arrived during synchronous saveCopy,
        # native validation, or between the final worker signal and publication.
        if message:
            self.message = message
            self.tick()
        QApplication.processEvents()
        return self.popup.wasCanceled()

    def close(self):
        self.timer.stop()
        self.popup.reset()
        self.popup.deleteLater()


@contextmanager
def _job(w, title, message):
    if Path(sys.executable).stem.lower() not in ("python", "pythonw", "python3"):
        raise ValueError("Large STEP transfers require the Ascend NX Python launcher")
    with TemporaryDirectory(prefix="ascend-step-") as tmp:
        progress = Progress(w, title, message)
        try:
            yield Path(tmp).absolute(), progress
        finally:
            progress.close()


def _translate(folder, progress):
    """Drain translator output while the modal event loop continues to service Cancel."""
    proc = QProcess()
    env = QProcessEnvironment.systemEnvironment()
    for name in ("FREECAD_USER_HOME", "APPDATA", "LOCALAPPDATA", "TMP", "TEMP", "TMPDIR"):
        env.insert(name, str(folder))
    proc.setProcessEnvironment(env)
    proc.setProcessChannelMode(QProcess.MergedChannels)
    proc.setWorkingDirectory(str(ROOT))
    loop = QEventLoop()
    failure = ""

    def read():
        nonlocal failure
        while proc.canReadLine():
            line = bytes(proc.readLine()).decode("utf-8", "replace").strip()
            if line.startswith("STEP> "):
                progress.message = line[6:]
                progress.tick()
            elif line.startswith("STEP! "):
                failure = line[6:]

    def check_cancel():
        # Programmatic cancellation may not emit canceled.
        if progress.popup.wasCanceled():
            loop.quit()

    proc.readyReadStandardOutput.connect(read)
    proc.finished.connect(loop.quit)
    proc.errorOccurred.connect(loop.quit)
    progress.popup.canceled.connect(loop.quit)
    progress.timer.timeout.connect(check_cancel)
    try:
        proc.start(sys.executable, ["-B", "-Es", "-X", "utf8", "-m", "ui.transfer_worker", str(folder)])
        if proc.state() != QProcess.NotRunning:
            loop.exec()
        if progress.cancelled():
            return False
        read()
        if proc.error() == QProcess.FailedToStart:
            raise ValueError("Could not start the STEP worker. Check the Python launcher "
                             "and child process permissions. " + proc.errorString())
        if (proc.state() != QProcess.NotRunning or proc.exitStatus() != QProcess.NormalExit
                or proc.exitCode() != 0):
            raise ValueError(failure or "The STEP worker stopped before completing verification")
        return True
    finally:
        progress.timer.timeout.disconnect(check_cancel)
        if proc.state() != QProcess.NotRunning:
            proc.kill()
            proc.waitForFinished(-1)
        proc.deleteLater()


def _run(folder, progress, request, artifact):
    with (folder / "request.json").open("x", encoding="utf-8") as out:
        json.dump(request, out, ensure_ascii=False, allow_nan=False)
    if not _translate(folder, progress):
        return None
    result = folder / "result.json"
    if not result.is_file() or not artifact.is_file():
        raise ValueError("The STEP worker did not produce a complete result")
    data = json.loads(result.read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or not isinstance(data.get("report"), dict)
            or not data.get("size") or data["size"] != artifact.stat().st_size):
        raise ValueError("The staged STEP result is incomplete")
    report = data["report"]
    required = {"schema", "source_units", "definitions", "occurrences", "solids",
                "sheets", "volume_mm3", "warnings", "losses", "failed_entities"}
    if not required.issubset(report) or report["failed_entities"]:
        raise ValueError("The STEP transfer report is incomplete or contains failed entities")
    return report


def _version(path):
    try:
        st = path.stat()
        return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns
    except FileNotFoundError:
        return None


def import_step(w, source):
    path = Path(source).absolute()
    original = _version(path)
    with _job(w, "Import STEP", "Starting the STEP reader") as (folder, progress):
        if progress.cancelled():
            return None
        native = folder / "snapshot.FCStd"
        report = _run(folder, progress, dict(operation="import", source=str(path)), native)
        if report is None or progress.cancelled("Checking the imported project"):
            return None
        if _version(path) != original:
            raise ValueError("The STEP source changed during import. Open it again.")
        doc = Document.open(native)
        doc.saved = doc.path = None
        if progress.cancelled():
            doc.close()
            return None
        return doc, report


def _publish(artifact, dest, original, options, report):
    excluded = report.get("excluded", {})
    if (report.get("schema") != options["schema"] or report.get("output_units") != options["units"]
            or report.get("failed_entities")
            or any(excluded.get(key) != options.get(key, False)
                   for key in ("scope", "visible_only", "include_curves"))):
        raise ValueError("The verified export does not match the requested STEP options")
    if _version(dest) != original:
        raise ValueError("The destination changed during STEP export. Choose the file again.")
    try:
        os.replace(artifact, dest)
    except OSError as exc:
        raise ValueError("Cannot replace the STEP file. Check permissions and file locks.") from exc


def _export_request(doc, options):
    return dict(operation="export", work=doc.work, unloaded=sorted(doc.model.unloaded),
                options={**options, "visible": sorted(options["visible"])})


def export_step(w, destination, options):
    dest = Path(destination).absolute()
    original = _version(dest)
    doc = w.doc
    revision, work = doc.revision, doc.work
    request = _export_request(doc, options)
    with _job(w, "Export STEP", "Preparing a copy of the current project") as (folder, progress):
        if progress.cancelled():
            return None
        doc.host.saveCopy(str(folder / "snapshot.FCStd"))
        if progress.cancelled("Starting the STEP writer"):
            return None
        # Only STEP output is staged on the destination volume. The unsaved
        # native snapshot, profile and request always stay in the local job.
        with TemporaryDirectory(dir=dest.parent, prefix=".ascend-step-") as staging:
            request["staging"] = staging
            artifact = Path(staging) / "verified.step"
            report = _run(folder, progress, request, artifact)
            if report is None or progress.cancelled("Checking the verified export"):
                return None
            if (w.doc is not doc or doc.revision != revision or doc.work != work
                    or w.display_root != options.get("display_root", "")):
                raise ValueError("The project changed during STEP export. Export it again.")
            _publish(artifact, dest, original, options, report)
            return report
