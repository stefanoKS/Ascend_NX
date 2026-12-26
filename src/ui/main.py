"""Start the local workspace using run.cmd."""

# isort: skip_file
import FreeCAD  # noqa: F401  FreeCAD resets __main__ globals on first import.
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from core.model import Document
from core.product import NAME
from core.example import example
from ui.branding import app_icon
from ui.window import Window


def main():
    app = QApplication(sys.argv[:1])
    from ui.shell.theme import apply_desktop
    apply_desktop(app)
    app.setApplicationName(NAME)
    app.setApplicationDisplayName(NAME)
    app.setWindowIcon(app_icon())
    smoke = sys.argv[1:2] == ["--smoke-test"]
    args = sys.argv[2:] if smoke else sys.argv[1:]
    robot = None
    try:
        if args==["--guide"]:
            from core.guide import guide
            document=guide()
        elif args==["--index-set"]:
            from detailing.index_example import index_set
            document=index_set()
        elif args==["--stage"]:
            from assembly.kinematics.stage_example import stage
            document=stage()
        elif args==["--four-bar"]:
            from assembly.kinematics.loops_example import four_bar
            document=four_bar()
        elif args==["--ur10e"]:
            from ui.robot_example import READY_PATH, startup
            from ui.shell.loading import opening
            with opening("Checking the native UR10e assembly", enabled=not smoke and READY_PATH.is_file()):
                document, robot = startup()
        elif args and Path(args[0]).suffix.lower() in (".step",".stp"):
            document,report=Document.from_step(args[0])
            if smoke:
                document.saved=document.state()
        elif args == ["--example"]:
            document = example()
        elif not args:
            from core.templates import new_project
            document = new_project()
        else:
            document = Document.open(Path(args[0]))
    except (ValueError, RuntimeError, OSError) as error:
        if smoke:
            raise
        QMessageBox.warning(None, "Could not open project", str(error))
        document = Document()
    from ui.shell.loading import opening
    with opening("Displaying the assembly", enabled=not smoke and robot is False):
        window = Window(document)
    if robot is not None:
        from ui.robot_example import hint
        window.prompt.setText(hint(robot))
    if not args:
        from ui.shell.new_part import show_origin
        show_origin(window)
    if args and Path(args[0]).suffix.lower() in (".step",".stp") and document.model.occurrences:
        window.prompt.setText("STEP assembly · Select a plate, then Seat Components to review shafts and bores")
    if args==["--index-set"]:
        window.prompt.setText("Edit Index set to change the copies. Station and Twist are in Expressions.")
    if args==["--stage"]:
        window.prompt.setText("Change Turns in Expressions to rotate the handwheel and move the saddle")
    if args==["--four-bar"]:
        window.prompt.setText("Edit InputAngle in Expressions to move the four-bar linkage")
    if smoke:
        window.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    window.show()
    if smoke:
        # A cold first paint can take several seconds on Windows. Check the
        # actual open/close cycle, not how quickly the graphics driver starts.
        def check_workspace():
            name, count = document.host.Name, len(document.nodes)
            if not window.isVisible() or not window.close():
                app.exit(2)
                return
            print("Workspace ready", name, app.platformName(), count, flush=True)
            app.exit(0)

        QTimer.singleShot(140, check_workspace)
        QTimer.singleShot(30000, lambda: app.exit(2))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
