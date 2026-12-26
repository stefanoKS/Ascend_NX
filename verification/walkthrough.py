"""Measure repeatable, validated W0 to W6 command sequences in one Qt window per run."""

# isort: skip_file
import FreeCAD as App
import gc
import json
import platform
from datetime import datetime, timezone
from statistics import median
import sys
from time import perf_counter

import Part
from PySide6.QtCore import QCoreApplication, QEvent, qVersion
from PySide6.QtWidgets import QApplication

from tests.integration import test_continuous
from .endurance import memory
from .snapshot import ROOT, fingerprint


PHASES = {
    "W0": "Assembly and Plate Work Part, expression, CSYS, offset, WCS move and reset",
    "W1": "Preserve plane selection across tabs, sketch inside Extrude, verify blank",
    "W2": "Section-first sheet, trim, construction, mirrored hole, new pin and revolve",
    "W3": "Move, constrain, lock, blocked drag, release seat, cancel, resume and conflict",
    "W4": "Mirror pin, edit linked spacing, undo, compare shared and unique head edits",
    "W5": "Save, reopen, edit spacing, undo, export STEP, import STEP in the same application",
    "W6": "Heal and undo, reject invalid offset, raise, enlarge, blend, reopen and revise offset",
}


class Walk(test_continuous.Continuous):
    def mark(self, stage):
        super().mark(stage)
        now = perf_counter()
        if stage != "Start":
            self.timings[stage] = round(1000 * (now - self.last), 3)
        self.last = now


def run():
    walk = Walk("test_continuous_guide")
    walk.timings = {}
    walk.setUp()
    try:
        walk.test_continuous_guide()
        if list(walk.timings) != list(PHASES):
            raise AssertionError("Missing workflow checkpoint")
        return walk.timings
    finally:
        walk.tearDown()
        walk.doCleanups()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        QApplication.processEvents()
        gc.collect()


def main():
    brief = sys.argv[1:] == ["--short"]
    app = QApplication.instance() or QApplication([])
    Walk.setUpClass()
    record = dict(
        date_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        command=r".\run.cmd walkthrough" + (" --short" if brief else ""),
        source_sha256=fingerprint(ROOT),
        qt_platform=app.platformName(),
        system=platform.system() + " " + platform.release(),
        machine=platform.machine(),
        processor=platform.processor(),
        python=platform.python_version(),
        freecad=App.Version()[:4],
        occt=Part.OCC_VERSION,
        qt=qVersion(),
        stages=PHASES,
        limits=(
            "Scripted Qt command timings with geometry assertions and a viewport capture at each checkpoint. "
            "File chooser and transfer confirmations automated. Includes real STEP and native file I/O. "
            "One hidden window per sequence, warm process. Excludes application startup and operator time. "
            "Asymmetric stop and independent NX tests run separately."
        ),
        start=memory(),
    )
    record["warmup_ms"] = run()
    record["after_warmup"] = memory()
    attempts = 1 if brief else 5
    trials = []
    for i in range(attempts):
        times = run()
        sample = memory()
        if sample["documents"] != record["start"]["documents"]:
            raise AssertionError("Leaked document after walkthrough")
        total = round(sum(times.values()), 3)
        trials.append(dict(stages_ms=times, total_ms=total, after=sample))
        print(f"Passed {i + 1} of {attempts} in {total:.1f} ms", flush=True)
    record["trials"] = trials
    record["medians_ms"] = {k: median(r["stages_ms"][k] for r in trials) for k in PHASES}
    record["median_total_ms"] = median(r["total_ms"] for r in trials)
    print("Median time in ms", record["medians_ms"], "total", record["median_total_ms"], flush=True)
    if record["source_sha256"] != fingerprint(ROOT):
        raise RuntimeError("Source changed during measurement. Repeat with stable sources.")
    if not brief:
        (ROOT / "docs/evidence/walkthrough.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf8"
        )


if __name__ == "__main__":
    main()
