"""Per-user pointer shortcuts. Settings stay outside the native CAD project."""

from copy import deepcopy
import json
from PySide6.QtCore import QIODevice, QSaveFile, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .favorites import profile_path
from ui.style import icon

BANKS = ("Left", "Middle", "Right", "Sketch")
SECTORS = ("North", "North east", "East", "South east", "South", "South west", "West", "North west")
CLICK = ("OK", "Apply", "No action")
PIVOTS = ("Hold to set", "Under pointer", "Selection or view center", "View center")
DEFAULTS = dict(
    click=CLICK[0],
    control=CLICK[1],
    pivot=PIVOTS[0],
    delay=350,
    step=16,
    reverse=False,
    rotation=1.0,
    double_fit=True,
    radial=True,
    commands=[
        ["sketch", "extrude", "hole", "fillet", "dimension", "revolve", "plane", "csys"],
        [
            "add_component",
            "constraint",
            "move_component",
            "mirror_component",
            "component_pattern",
            "replace_component",
            "work_part",
            "parent_part",
        ],
        ["fit", "@Isometric", "@Right", "@Front", "@Top", "@Trimetric", "orient", "visibility"],
        ["line", "rectangle", "circle", "arc", "rapid_dimension", "slot", "polyline", "spline"],
    ],
)
# Buttons which act immediately on persistent data or external files do not belong
# to an unconfirmed pointer gesture. The usual menus and shortcuts still work.
OMIT = set(
    "delete remove ungroup suppress construction rollback rollforward earlier later reparent make_unique fix undo redo new open save saveas guide four_bar linear_stage index_set new_assembly quit import_step export_step record_commands stop_recording replay_commands batch_validate scripting_api independent_sketch remove_parameters remove_mate remove_component cancel_sketch finish_sketch delete_body import_package package_project".split()
)


def available(names):
    from ui.view import VIEWS

    commands = {
        k: v for k, v in names.items() if k not in OMIT and not k.startswith(("import_", "export_"))
    }
    commands.update({"@" + k: k for k in VIEWS})
    return commands


def path():
    return profile_path().with_name("pointer-controls.json")


def validate(data, names):
    if not isinstance(data, dict) or set(data) != set(DEFAULTS):
        raise ValueError("Incomplete pointer settings")
    if data["click"] not in CLICK or data["control"] not in CLICK or data["pivot"] not in PIVOTS:
        raise ValueError("Unknown mouse button action")
    if any(type(data[k]) is not bool for k in ("reverse", "double_fit", "radial")):
        raise ValueError("Invalid navigation switch")
    for k, lo, hi, types in (
        ("step", 1, 100, (int,)),
        ("rotation", 0.1, 5, (int, float)),
        ("delay", 100, 1500, (int,)),
    ):
        if type(data[k]) not in types or not lo <= data[k] <= hi:
            raise ValueError("Navigation setting is outside the allowed range")
    banks = data["commands"]
    if not isinstance(banks, list) or len(banks) != len(BANKS):
        raise ValueError("Choose a command set for each mouse button")
    choices = available(names)
    for bank in banks:
        if (
            not isinstance(bank, list)
            or len(bank) != 8
            or any(not isinstance(k, str) or k not in choices for k in bank)
        ):
            raise ValueError("Assign eight available commands to each radial toolbar")
    return deepcopy(data)


def read(names, filename):
    if not filename.exists():
        return deepcopy(DEFAULTS)
    if filename.stat().st_size > 65536:
        raise ValueError("Unexpected pointer settings size")
    data = json.loads(filename.read_text(encoding="utf8"))
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError("Unknown pointer setting format")
    return validate(data.get("values"), names)


def save(data, names, filename):
    clean = validate(data, names)
    encoded = json.dumps(dict(version=1, values=clean), indent=2).encode()
    filename.parent.mkdir(parents=True, exist_ok=True)
    stream = QSaveFile(str(filename))
    if (
        not stream.open(QIODevice.OpenModeFlag.WriteOnly)
        or stream.write(encoded) != len(encoded)
        or not stream.commit()
    ):
        raise OSError("Cannot save input settings. " + stream.errorString())
    return clean


class Settings(QDialog):
    def __init__(self, owner):
        super().__init__(owner.window)
        self.owner = owner
        self.setWindowTitle("Mouse and radial tools")
        self.setMinimumWidth(490)
        layout = QVBoxLayout(self)
        pages = QTabWidget()
        layout.addWidget(pages)
        nav = QWidget()
        pages.addTab(nav, "Navigation")
        form = QFormLayout(nav)
        form.setVerticalSpacing(12)
        self.fields = {}
        for k, title, items in (
            ("click", "Middle click", CLICK),
            ("control", "Ctrl + middle click", CLICK),
            ("pivot", "Rotation center", PIVOTS),
        ):
            box = QComboBox()
            box.addItems(items)
            self.fields[k] = box
            form.addRow(title, box)
        for k, title, lo, hi, suffix in (
            ("delay", "Hold time", 100, 1500, " ms"),
            ("rotation", "Rotation speed", 0.1, 5, " ×"),
            ("step", "Wheel zoom", 1, 100, " %"),
        ):
            box = QDoubleSpinBox() if k == "rotation" else QSpinBox()
            box.setRange(lo, hi)
            if k == "rotation":
                box.setSingleStep(0.1)
            elif k == "delay":
                box.setSingleStep(50)
            box.setSuffix(suffix)
            self.fields[k] = box
            form.addRow(title, box)
        self.fields["pivot"].currentIndexChanged.connect(
            lambda i: self.fields["delay"].setEnabled(i == 0)
        )
        for k, title in (
            ("reverse", "Reverse zoom direction"),
            ("double_fit", "Double-click empty space to fit"),
            ("radial", "Enable Ctrl + Shift + mouse button"),
        ):
            self.fields[k] = QCheckBox(title)
            form.addRow(self.fields[k])
        help = QLabel(
            "Drag the middle button to rotate. Hold Shift to pan or Ctrl to zoom. "
            "Hold the middle button still over a face to set a temporary pivot. "
            "Ctrl + right click opens view and selection tools."
        )
        help.setWordWrap(True)
        form.addRow(help)
        tools = QWidget()
        pages.addTab(tools, "Radial tools")
        grid = QGridLayout(tools)
        self.bank = QComboBox()
        self.bank.addItems(
            [
                "Left button · Modeling",
                "Middle button · Assembly",
                "Right button · View",
                "Left button · In Sketch",
            ]
        )
        self.bank.currentIndexChanged.connect(self.show_bank)
        grid.addWidget(self.bank, 0, 0, 1, 2)
        self.slots = QListWidget()
        self.find = QLineEdit()
        self.find.setPlaceholderText("Find a command")
        self.find.setClearButtonEnabled(True)
        self.choices = QListWidget()
        self.commands = available(owner.names)
        for key, name in sorted(self.commands.items(), key=lambda item: item[1].lower()):
            item = QListWidgetItem(icon(key), name)
            item.setData(Qt.UserRole, key)
            self.choices.addItem(item)
        self.find.textChanged.connect(self.filter)
        self.choices.itemDoubleClicked.connect(self.assign)
        grid.addWidget(QLabel("Direction and shortcut"), 1, 0)
        grid.addWidget(self.slots, 2, 0)
        grid.addWidget(self.find, 1, 1)
        grid.addWidget(self.choices, 2, 1)
        assign = QPushButton("Assign command")
        assign.clicked.connect(self.assign)
        grid.addWidget(assign, 3, 1)
        favorites = QPushButton("Use favorites")
        favorites.clicked.connect(self.use_favorites)
        grid.addWidget(favorites, 3, 0)
        tip = QLabel(
            "Select a direction, then double-click a command. Use favorites replaces the first positions with up to eight eligible pinned commands."
        )
        tip.setWordWrap(True)
        grid.addWidget(tip, 4, 0, 1, 2)
        self.note = QLabel("")
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel | QDialogButtonBox.RestoreDefaults
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        buttons.button(QDialogButtonBox.RestoreDefaults).clicked.connect(
            lambda: self.restore(DEFAULTS)
        )
        layout.addWidget(buttons)
        self.restore(owner.data)

    def filter(self, text):
        for i in range(self.choices.count()):
            item = self.choices.item(i)
            item.setHidden(text.casefold() not in item.text().casefold())
            if item.isHidden():
                item.setSelected(False)

    def restore(self, data):
        for key, box in self.fields.items():
            if isinstance(box, QCheckBox):
                box.setChecked(data[key])
            elif isinstance(box, QComboBox):
                box.setCurrentText(data[key])
            else:
                box.setValue(data[key])
        self.banks = deepcopy(data["commands"])
        self.show_bank()
        self.note.clear()

    def show_bank(self, *_):
        pos = max(0, self.slots.currentRow())
        self.slots.clear()
        for direction, key in zip(SECTORS, self.banks[self.bank.currentIndex()]):
            self.slots.addItem(QListWidgetItem(icon(key), f"{direction}  ·  {self.commands[key]}"))
        self.slots.setCurrentRow(pos)

    def assign(self, *_):
        target = self.choices.currentItem()
        if target and not target.isHidden() and self.slots.currentRow() >= 0:
            self.banks[self.bank.currentIndex()][self.slots.currentRow()] = target.data(Qt.UserRole)
            self.show_bank()
            self.note.clear()
        else:
            self.note.setText("Choose a command first.")

    def use_favorites(self):
        keys = [k for k, _ in self.owner.window.favorites.rows if k in self.commands][:8]
        current = self.banks[self.bank.currentIndex()]
        current[:] = (keys + [k for k in current if k not in keys])[:8]
        self.show_bank()
        self.note.setText(f"{len(keys)} commands copied from Favorites.")

    def accept(self):
        data = dict(commands=self.banks)
        for k, field in self.fields.items():
            data[k] = (
                field.isChecked()
                if isinstance(field, QCheckBox)
                else field.currentText()
                if isinstance(field, QComboBox)
                else field.value()
            )
        try:
            self.owner.data = save(data, self.owner.names, self.owner.path)
        except (ValueError, OSError) as exc:
            self.note.setText(str(exc))
            return
        super().accept()
