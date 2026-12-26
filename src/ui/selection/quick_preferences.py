"""User-local QuickPick options. No query, candidate or document data is serialized."""
import json

from PySide6.QtCore import QIODevice, QPoint, QSaveFile

from ui.shell.favorites import profile_path


DELAYS = (250, 550, 950)
DEFAULTS = {"search": True, "filter": True, "highlight": True, "delay": True,
            "pin": False, "see_thru": False}


class QuickPickPreferences:
    def __init__(self):
        self.path = profile_path().with_name("quickpick.json")
        self.flags = DEFAULTS.copy()
        self.delay_ms = 550
        self.position = None
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if type(data) is not dict or type(data.get("version")) is not int or data["version"] != 1:
            return
        for key in DEFAULTS:
            if type(data.get(key)) is bool:
                self.flags[key] = data[key]
        ms = data.get("delay_ms")
        if type(ms) is int and ms in DELAYS:
            self.delay_ms = ms
        pos = data.get("position")
        if (self.flags["pin"] and isinstance(pos, list) and len(pos)==2
                and all(type(v) is int and 0<=v<=65535 for v in pos)):
            self.position = QPoint(*pos)
        else:
            self.flags["pin"] = False

    def save(self, position):
        data = {key:self.flags[key] for key in DEFAULTS}
        data.update(version=1, delay_ms=self.delay_ms)
        self.position = position if self.flags["pin"] else None
        if self.position is not None:
            data["position"] = [position.x(), position.y()]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(data).encode("utf-8")
        output = QSaveFile(str(self.path))
        if not output.open(QIODevice.WriteOnly):
            raise OSError(output.errorString())
        if output.write(payload) != len(payload):
            output.cancelWriting()
            raise OSError(output.errorString())
        if not output.commit():
            raise OSError(output.errorString())
