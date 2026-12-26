"""Start the desktop application without a console using the private interpreter."""
from pathlib import Path
import ctypes
import os
import sys
import tempfile
import traceback

APP = Path(__file__).resolve().parents[1]
BIN = Path(sys.executable).resolve().parent
RUNTIME = BIN.parent
PROFILE = RUNTIME.parent / "profile"


def launch(profile):
    os.chdir(APP)
    profile.mkdir(parents=True, exist_ok=True)
    for key in ("FREECAD_USER_HOME", "APPDATA", "LOCALAPPDATA"):
        os.environ[key] = str(profile)
    os.environ["PATH"] = str(BIN) + os.pathsep + os.environ.get("PATH", "")
    plugins = RUNTIME / "lib" / "qt6" / "plugins"
    os.environ["QT_PLUGIN_PATH"] = str(plugins)
    os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = str(plugins / "platforms")
    os.environ["QT_QPA_PLATFORM"] = "windows"
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("AscendNX.Desktop")
    sys.path.insert(0, str(APP / "src"))
    # pythonw has no console. Native components can still write diagnostics.
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf8")
    from ui.main import main
    # Keep the default Save As location outside the versioned program files.
    # Command-line file arguments and launch tests still resolve from the app.
    if sys.argv[1:] in ([], ["--guide"]):
        from PySide6.QtCore import QStandardPaths
        documents = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
        if documents and os.path.isdir(documents):
            try:
                os.chdir(documents)
            except OSError:
                pass  # A redirected Documents folder may be temporarily offline.
    return main()


def run():
    checking = sys.argv[1:2] == ["--smoke-test"]
    try:
        if checking:
            with tempfile.TemporaryDirectory(prefix="ascend-check-") as temporary:
                return launch(Path(temporary))
        return launch(PROFILE)
    except Exception as error:
        if checking:
            raise
        message = str(error) + "\n\nRun Install.bat again to repair the application."
        try:
            PROFILE.mkdir(parents=True, exist_ok=True)
            log = PROFILE / "startup.log"
            log.write_text(traceback.format_exc(), encoding="utf8")
            message += f"\n\nDetails saved to {log}"
        except OSError:
            pass
        ctypes.windll.user32.MessageBoxW(None, message, "Ascend NX could not start", 0x10)
        return 1


if __name__ == "__main__":
    sys.exit(run())
