"""Local timing probe for M0. Hidden Qt window, complete software renders per sample."""

import FreeCAD  # noqa: F401  Initialise before the remaining imports.
import json
import math
from statistics import median
from time import perf_counter
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from core.example import example
from ui.window import Window


def measure(fn):
    samples = []
    for i in range(70):
        start = perf_counter()
        fn(i)
        elapsed = (perf_counter() - start) * 1000
        if i >= 10:
            samples.append(elapsed)
    return {
        "n": len(samples),
        "median_ms": round(median(samples), 3),
        "p95_ms": round(sorted(samples)[math.ceil(len(samples) * 0.95) - 1], 3),
    }


def main():
    app = QApplication([])
    w = Window(example())
    w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    w.resize(1920, 1080)
    w.show()
    app.processEvents()
    v = w.view
    a, plane, point, mirrored, line = w.doc.nodes
    w.select(a)
    v.fit()
    v.grab()

    def orbit(i):
        v.orbit(v.pivot(), 2 if i % 2 else -2, 1 if i % 2 else -1)
        v.grab()

    def hover(i):
        pos = v.project(w.doc.ref(point if i % 2 else mirrored).o)
        hits = v.candidates(pos)
        assert hits[0] == (point if i % 2 else mirrored)
        v.set_hover(hits[0])
        v.grab()

    print(
        json.dumps(
            {
                "fixture": "M0 example / mm",
                "platform": app.platformName(),
                "window": [w.width(), w.height()],
                "viewport": [v.width(), v.height()],
                "orbit": measure(orbit),
                "hover": measure(hover),
            }
        )
    )
    v.set_hover("")
    w.resize(1420, 890)
    w.items[a].setExpanded(True)
    w.command("edit")
    app.processEvents()
    v.fit()
    app.processEvents()
    path = Path(".runtime") / "datum-example.png"
    if not w.grab().save(str(path)):
        raise RuntimeError("Cannot capture the example")
    w.cancel()
    w.close()


if __name__ == "__main__":
    main()
