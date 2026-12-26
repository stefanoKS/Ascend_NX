"""Load a prepared UR arm, a fresh STEP assembly or the offline training example."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from PySide6.QtCore import QEventLoop, QProcess, QProcessEnvironment, Qt
from PySide6.QtWidgets import QFileDialog, QMessageBox, QProgressDialog

from core.locations import ROOT, SOURCE
from core.model import Document


READY_PATH = ROOT/"local-models"/"UR10e.FCStd"
SOLVED_PATH = ROOT/"local-models"/"UR10e-target.FCStd"


def hint(example):
    source = "Analytic training arm" if example else "UR10e · STEP geometry"
    return source+"   ·   Assembly → Inverse Kinematics   ·   Drag the tool or edit XYZ in mm"


def startup():
    """The launcher never scans Downloads or needs a network connection."""
    if READY_PATH.is_file():
        return Document.open(READY_PATH), False
    from assembly.ur10e import example
    return example(), True


def choose(w):
    msg = QMessageBox(w)
    msg.setWindowTitle("UR10e assembly")
    msg.setText("Choose the assembly to open")
    msg.setInformativeText("The base is fixed and six hinge angles drive the tip. "
                           "Use your UR10e/UR12e STEP for exact geometry or try the simplified training arm.")
    choices = {}
    for path, text in ((READY_PATH, "Ready pose"), (SOLVED_PATH, "Solved pose")):
        if path.is_file():
            choices[msg.addButton(text, QMessageBox.ActionRole)] = path
    choices[msg.addButton("Open STEP or ZIP…", QMessageBox.ActionRole)] = "step"
    choices[msg.addButton("Training arm", QMessageBox.ActionRole)] = "training"
    msg.setStandardButtons(QMessageBox.Cancel)
    msg.setDefaultButton(next(iter(choices)))
    msg.exec()
    action = choices.get(msg.clickedButton())
    if action == "step":
        filename, _ = QFileDialog.getOpenFileName(
            w, "Select the UR10e/UR12e assembly", "", "UR assembly (*.zip *.step *.stp)")
        return Path(filename) if filename else None
    return action


def prepare(w, path, folder):
    """Keep the GUI responsive and make cancellation safe during the long STEP read."""
    proc = QProcess(w)
    env = QProcessEnvironment.systemEnvironment()
    env.insert("FREECAD_USER_HOME", str(folder.parent))
    env.insert("APPDATA", str(folder.parent))
    env.insert("LOCALAPPDATA", str(folder.parent))
    proc.setProcessEnvironment(env)
    proc.setWorkingDirectory(str(SOURCE))
    proc.setProcessChannelMode(QProcess.MergedChannels)
    progress = QProgressDialog("Opening UR10e", "Cancel", 0, 0, w)
    progress.setWindowTitle("Prepare assembly")
    progress.setMinimumDuration(0)
    progress.setMinimumWidth(390)
    progress.setWindowModality(Qt.WindowModal)
    loop = QEventLoop()
    last_error = []

    def update():
        while proc.canReadLine():
            message = bytes(proc.readLine()).decode("utf-8", "replace").strip()
            if message.startswith("UR> "):
                progress.setLabelText(message[4:])
            elif message.startswith("UR! "):
                last_error.append(message[4:])

    proc.readyReadStandardOutput.connect(update)
    proc.finished.connect(loop.quit)
    proc.errorOccurred.connect(loop.quit)
    progress.canceled.connect(loop.quit)
    try:
        proc.start(sys.executable, ["-B", "-Es", "-X", "utf8", "-m", "assembly.ur10e_prepare",
                                    str(path.resolve()), str(folder.resolve())])
        progress.show()
        if proc.state() != QProcess.NotRunning:
            loop.exec()
        if progress.wasCanceled():
            return None
        update()
        if (proc.state() != QProcess.NotRunning or proc.exitStatus() != QProcess.NormalExit
                or proc.exitCode() or not (folder/"measurements.json").is_file()):
            raise ValueError(last_error[-1] if last_error else
                             "Cannot prepare this STEP. Select the seven-link UR10e/UR12e model.")
        return json.loads((folder/"measurements.json").read_text(encoding="utf-8"))
    finally:
        if proc.state() != QProcess.NotRunning:
            proc.kill()
            proc.waitForFinished(-1)
        proc.deleteLater()
        progress.reset()
        progress.deleteLater()


def load_step(w, path):
    from .transfer import show_report
    with TemporaryDirectory(prefix="ascend-ur-") as tmp:
        folder = Path(tmp)/"transfer"
        audit = prepare(w, path, folder)
        if audit is None or not show_report(w, audit["step"], accept=True):
            return None
        from .shell.loading import opening
        with opening("Checking the native UR10e assembly", w):
            doc = Document.open(folder/"assembly.FCStd")
        doc.path = None
        doc.saved = None
        return doc


def open_ur10e(w):
    from .shell.loading import opening
    action = choose(w)
    if not action or not w.allow_replace():
        return False
    training = action == "training"
    if training:
        from assembly.ur10e import example
        doc = example()
    elif action.suffix.lower() == ".fcstd":
        with opening("Checking the native UR10e assembly", w):
            doc = Document.open(action)
    else:
        doc = load_step(w, action)
        if doc is None:
            return False
    with opening("Displaying the assembly", w, enabled=not training):
        w.replace(doc)
    if doc.path:
        w.resources.history.remember(doc.path)
    w.prompt.setText(hint(training))
    return True
