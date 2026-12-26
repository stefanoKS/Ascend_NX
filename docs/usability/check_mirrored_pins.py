"""Reproduce the U17 Guide assembly review using the pinned offscreen runtime.

Run this script with a new output directory. The public Guide starts with the
left pin and plate only. The second pin and both pairs of mates are built here.
"""
import FreeCAD
import Part
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT), str(Path(__file__).parent)]
from check_sections import capture
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from core.guide import guide
from core.model import Document
from ui.window import Window
from verification.base_trials import close_window, flush
from verification.snapshot import fingerprint


def panel(w, command, uid, **fields):
    w.select(uid)
    w.command(command)
    flush()
    p = w.editor
    assert p is not None, w.prompt.text()
    for key, value in fields.items():
        assert p.set_value(key, value), key
    flush()
    return p


def press(p, button):
    assert button.isEnabled(), p.feedback.text()
    QTest.mouseClick(button, Qt.LeftButton)
    flush()


def exercise(w, plate, left, out):
    d = w.doc
    data = d.design[d.model.owners[plate]]
    ids = {f["name"]: f["id"] for f in data["features"]}
    top = next(k for k, n in d.nodes.items() if n["name"] == "Plate top")
    final = ids["Right bore"]
    shape = d.model.at(plate).shapes[final]
    bore, = [i for i, f in enumerate(shape.Faces, 1)
             if isinstance(f.Surface, Part.Cylinder) and f.Surface.Center.x < 0]
    w.view.fit()
    moved = panel(w, "move_component", left, x=7, y=6, z=8)
    press(moved, moved.ok)
    origin = d.model.world[left].o
    assert origin == (-28, 6, 18)
    match = panel(w, "constraint", left)
    w.select(f"{plate}@{final}:Face{bore}")
    flush()
    assert match.value("reference") == plate
    assert match.value("remote") == ids["Left bore"] + ".Axis"
    w.command_host.resize(480, 520)
    capture(w.command_host, out, "U17-axis")
    press(match, match.ok)
    axis = d.design[d.target]["mates"][-1]["id"]
    assert d.model.world[left].o == (-35, 0, 18)
    freedoms = [d.active.freedom[left]]
    seat = panel(w, "constraint", left, kind="Touch", reference=plate, remote=top)
    press(seat, seat.ok)
    assert d.model.world[left].o == (-35, 0, 10)
    freedoms.append(d.active.freedom[left])
    for setting in (True, False):
        edit = panel(w, "edit", axis, lock=setting)
        press(edit, edit.ok)
        freedoms.append(d.active.freedom[left])
    assert freedoms == [2, 1, 0, 1], freedoms
    before = d.state(), d.depth
    blocked = panel(w, "move_component", left, x=4)
    assert not blocked.ok.isEnabled()
    w.command_host.resize(455, 660)
    capture(w.command_host, out, "U17-blocked")
    press(blocked, blocked.cancel)
    assert before == (d.state(), d.depth)
    mirror = panel(w, "mirror_component", left, name="Pin-R", remap=True)
    assert not mirror.ok.isEnabled()
    assert mirror.set_value("map_" + axis, ids["Right bore"] + ".Axis")
    flush()
    right = mirror.change.uid
    assert right not in d.active.poses and mirror.change.model.world[right].o == (35, 0, 10)
    w.command_host.resize(480, 620)
    capture(w.command_host, out, "U17-mirror")
    press(mirror, mirror.ok)
    w.resources.show_page("constraints")
    flush()
    nav = w.resources.constraints
    mates = d.design[d.target]["mates"]
    assert len(mates) == len(nav.rows) == 4
    assert {m["id"] for m in mates} == set(nav.rows)
    w.view.fit()
    capture(w, out, "U17-constraints")

    def stations(doc, offset):
        assert doc.model.owners[left] == doc.model.owners[right]
        assert doc.model.world[left].o == (-offset, 0, 10)
        assert doc.model.world[right].o == (offset, 0, 10)
        assert [doc.model.at("").freedom[key] for key in (left, right)] == [1, 1]
        return [list(doc.model.world[k].o) for k in (left, right)]

    seated = stations(d, 35)
    before = d.state(), d.depth
    w.select(plate)
    w.command("work_part")
    flush()
    assert (d.work, w.display_root) == (plate, "")
    assert before == (d.state(), d.depth)
    assert {r["path"] for r in w.scene_ids.values()} >= {plate, left, right}
    d.parameter("HalfSpacing", "length", 40)
    w.sync()
    flush()
    changed = stations(d, 40)
    w.command("undo")
    flush()
    assert stations(d, 35) == seated
    w.command("redo")
    flush()
    assert stations(d, 40) == changed
    w.resources.show_page("assembly")
    capture(w, out, "U17-work")
    w.switch_work("")
    flush()
    with TemporaryDirectory() as home:
        path = Path(home) / "Guide-mirrored.FCStd"
        d.save(path)
        other = Document.open(path)
        try:
            reopened = stations(other, 40)
            assert other.design[other.target]["mates"] == mates
            assert reopened == changed
        finally:
            other.close()
    return dict(moved_xyz_mm=list(origin), freedoms_after_each_edit=freedoms,
                blocked_offset_mm=4, cancelled_cleanly=True, navigator_mates=4,
                missing_mapping_blocked=True, shared_definition=True, uses=2,
                displayed_instances_during_work_part_change=3, seated_mm=seated,
                after_spacing_edit_mm=changed, undo_mm=seated, redo_mm=changed,
                reopened_mm=reopened)


def run(out):
    app = QApplication.instance() or QApplication([])
    source = fingerprint(ROOT)
    out.mkdir(parents=True, exist_ok=False)
    d = guide(False)
    graph = d.design
    plate, left, _ = [c["id"] for c in graph[d.target]["components"]]
    graph[d.target]["components"].pop()
    graph[d.target]["mates"] = []
    d.commit(d.plan_design(graph))
    w = Window(d)
    try:
        w.resize(1490, 938)
        w.show()
        flush()
        data = exercise(w, plate, left, out)
    finally:
        close_window(w)
    assert source == fingerprint(ROOT)
    result = dict(source_sha256=source, checks=data, platform=app.platformName(),
                  scope="Synthetic Guide. Qt command panels, programmatic occurrence and face "
                        "selections, widened command windows, Qt button clicks and native reopen. "
                        "No physical pointer or interactive NX comparison.")
    with (out / "measurements.json").open("x", encoding="utf8", newline="\n") as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write("\n")
    print("Verified the constrained and mirrored pair on", source)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
