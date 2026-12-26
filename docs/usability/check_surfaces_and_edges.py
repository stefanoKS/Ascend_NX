"""Recreate the U15 selection comparison in a new directory, offscreen."""
import FreeCAD  # Initialize before defining names in the main module.
from pathlib import Path
from math import pi
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_sections import (ABS, Document, QMenu, Qt, QTest, capture, choose,
                            commit, flush, index, measure, point, preview, run, workspace)
import Part
from FreeCAD import Vector
from PySide6.QtWidgets import QDialogButtonBox
from core.design import packed_shape


def click(button):
    assert button.isEnabled() and button.isVisible(), button
    QTest.mouseClick(button, Qt.LeftButton)
    flush()


def hit(w, xyz, uid):
    point(w, xyz)
    popup = getattr(w, "popup", None)
    if popup and popup.isVisible():
        option = next(item for item in popup.actions() if item.data() == uid)
        QTest.mouseClick(popup, Qt.LeftButton, pos=popup.actionGeometry(option).center())
        flush()


def pitched(w):
    w.view.orient(ABS.offset((0, 0, 0), (.72, -.21, -.32)))
    w.view.fit()
    flush()


def wall(out, folder):
    d = Document()
    raw = Part.makeCompound([Part.makePlane(5, 10), Part.makePlane(5, 10, Vector(5, 0, 0)),
                            Part.makePlane(10, 5, Vector(10, 0, 0), Vector(1, 0, 0), Vector(0, 1, 0))])
    raw.sewShape(1e-7)
    sheet = d.create("imported", "Folded sheet", brep=packed_shape(raw.Shells[0]))
    d.create("imported", "Stop", brep=packed_shape(Part.makeBox(10, 10, 10, Vector(20, 0, 0))))
    before = d.state(), d.depth
    with workspace(d, "thicken") as (w, p):
        assert not p.wall_sources.value() and not p.change
        choose(w, "Tangent faces")
        hit(w, (2.5, 5, 0), sheet + ":Face1")
        assert w.intent.total.text() == "2 faces"
        measure(preview(w), "Volume", 200)
        original = p.change
        hit(w, (7.5, 5, 0), sheet + ":Face2")
        assert p.change is original and "already selected" in w.prompt.text()
        pitched(w)
        capture(w, out, "U15-thicken")
        capture(w.command_host, out, "U15-wall")
        return dict(seed=1, tangent=2, duplicate_rejected=True, **commit(w, before, folder, "Volume", 200))


def law(out, folder, rule):
    d = Document()
    stock = Part.makeBox(20, 10, 5).cut(Part.makeCylinder(2, 5, Vector(10, 5, 0)))
    owner = d.create("imported", "Bored block", brep=packed_shape(stock))
    before = d.state(), d.depth
    with workspace(d, "law_extension", selected=owner, reference="Vector", length_law="Constant") as (w, p):
        click(p.law_curve_step.more)
        dialog = p.law_curve_step.options_dialog
        row = dialog.rule.findData(rule)
        assert row >= 0 and not dialog.rule.itemIcon(row).isNull()
        dialog.rule.setCurrentIndex(row)
        flush()
        if rule == "Loop":
            capture(dialog, out, "U15-options")
        click(dialog.actions.button(QDialogButtonBox.Ok))
        assert w.intent.rule.currentData() == rule
        hit(w, (6, 5, 5), owner + ":Face3")
        if rule == "Loop":
            hit(w, (12, 5, 5), owner + ":Edge14")
            assert p.collector.pending_chain and not p.ok.isEnabled()
            hit(w, (12, 5, 5), owner + ":Edge10")
            assert p.proposed["base_collections"][0]["face"] == "Top"
            expected = 12*pi
        else:
            assert set(p.collector.chosen) == {"Edge2", "Edge7", "Edge8", "Edge9"}
            expected = 180
        if p.collector.supports_review and not p.collector.show_result:
            click(w.intent.result)
        pitched(w)
        capture(w, out, "U15-" + rule.lower())
        if rule == "Loop":
            capture(w.command_host, out, "U15-base")
        return dict(selection=rule, **commit(w, before, folder, "Area", expected))


def inner(out, folder):
    return law(out, folder, "Loop")


def outer(out, folder):
    return law(out, folder, "Perimeter")


def detail(out, folder):
    def inspect(other, uid, result):
        args = index(other.design[other.target]["features"])[uid]["args"]
        assert args["edge_intents"] == ["Tangent", "Single"]
        other.revise(rounded, edges=[[0, 0, 5], [30, 0, 5]])
        result["two_rounded_corners"] = measure(other.active.shapes[uid], "Volume", two)
        old = other.state(), other.depth
        try:
            other.revise(bore, x=16)
        except ValueError:
            assert (other.state(), other.depth) == old
        else:
            raise AssertionError("The bore changed without reconfirmation")
        result.update(rules=args["edge_intents"], moved_bore_rejected=True)

    d = Document()
    stock = d.create("block", "Stock", length=30, width=20, height=10)
    bore = d.create("hole", "Bore", target=stock, x=15, y=10, diameter=6)
    rounded = d.create("fillet", "Corner", target=bore, edges=[[0, 0, 5]], radius=3)
    before = d.state(), d.depth
    with workspace(d, "chamfer", selected=rounded, distance=1) as (w, p):
        click(p.edge_step.select)
        choose(w, "Tangent")
        w.view.fit()
        flush()
        for at in [(15, 0, 10), (15, 13, 10)]:
            edge = next(i for i, e in enumerate(d.active.shapes[rounded].Edges, 1)
                        if e.distToShape(Part.Vertex(*at))[0] < 1e-7)
            hit(w, at, f"{rounded}:Edge{edge}")
        assert len(p.collector.result) == 4
        point(w, (15, 13, 10), button=Qt.RightButton)
        menu = w.popup
        sub = next(s for s in menu.findChildren(QMenu, "edge_member") if f"Edge{edge} (2)" in s.title())
        action = next(a for a in sub.actions() if a.objectName() == "replace_Single")
        QTest.mouseMove(menu, menu.actionGeometry(sub.menuAction()).center())
        QTest.keyClick(menu, Qt.Key_Right)
        flush()
        sub.setActiveAction(action)
        capture(sub, out, "U15-edge")
        QTest.mouseClick(sub, Qt.LeftButton, pos=sub.actionGeometry(action).center())
        flush()
        assert p.proposed["edge_intents"] == ["Tangent", "Single"]
        one = 6000 - 90*pi - 90*(1-pi/4) - (22 + 4*pi)
        two = 6000 - 90*pi - 180*(1-pi/4) - (29 + 14*pi/3)
        pitched(w)
        capture(w, out, "U15-rim")
        capture(w.command_host, out, "U15-detail")
        return commit(w, before, folder, "Volume", one, inspect)


def extend(out, folder):
    from modeling.surfaces import _sew
    d = Document()
    shape = _sew([Part.makePlane(10, 10), Part.makePlane(10, 10, Vector(10, 0, 0))])
    sheet = d.create("imported", "Joined plates", brep=packed_shape(shape))
    before = d.state(), d.depth
    with workspace(d, "extend_sheet", selected=sheet) as (w, p):
        assert p.active == "edges" and p.edge_step.count.text() == "(6)"
        measure(preview(w), "Area", 500)
        capture(w, out, "U15-extend")
        capture(w.command_host, out, "U15-rim-row")
        point(w, (0, 5, 0))
        one = measure(preview(w), "Area", 250)
        valid = p.change
        point(w, (10, 5, 0))
        assert p.change is valid and "free boundary" in w.prompt.text()
        click(p.edge_step.clear)
        assert not p.ok.isEnabled()
        point(w, (0, 5, 0))
        click(w.active_selection.buttons["Connected"])
        assert set(p.collector.chosen) == {"Edge1", "Edge2", "Edge4", "Edge5", "Edge6", "Edge7"}
        return dict(free_sides=6, single_side=one, seam_rejected=True,
                    **commit(w, before, folder, "Area", 500))


def extract(out, folder):
    from core.frames import Frame
    d = Document()
    stock = d.create("block", "Stock", length=30, width=20, height=10)
    owner = d.create("hole", "Bore", target=stock, x=15, y=10, diameter=6)
    shape = d.active.shapes[owner]
    before = d.state(), d.depth
    cap = 600 - 9*pi
    top = (4, 5, 10)
    bottom = (4, 5, 0)
    def face(at):
        return next(f"Face{i}" for i, f in enumerate(shape.Faces, 1)
                    if f.distToShape(Part.Vertex(*at))[0] < 1e-7)
    with workspace(d, "extract_geometry/Connected faces", selected=owner) as (w, p):
        hit(w, top, owner + ":" + face(top))
        connected = measure(preview(w), "Area", 2*cap + 1000 + 60*pi)
        assert len(preview(w).Faces) == 7
        w.view.orient(Frame(y=(0, -1, 0), z=(0, 0, -1)))
        w.view.fit()
        flush()
        point(w, bottom, button=Qt.RightButton)
        menu = w.popup
        assert menu.findChild(QMenu, "extract_geometry_rules") is None
        sub = next(m for m in menu.findChildren(QMenu, "extract_member") if face(bottom) in m.title())
        action = next(a for a in sub.actions() if a.objectName() == "replace_Faces")
        for _ in menu.actions():
            if menu.activeAction() is sub.menuAction():
                break
            QTest.keyClick(menu, Qt.Key_Down)
        QTest.keyClick(menu, Qt.Key_Right)
        flush()
        sub.setActiveAction(action)
        capture(sub, out, "U15-extract")
        QTest.mouseClick(sub, Qt.LeftButton, pos=sub.actionGeometry(action).center())
        flush()
        assert p.value("face") == ["Bottom"] and abs(preview(w).CenterOfMass.z) < 1e-7
        return dict(connected=connected, chosen="Bottom", **commit(w, before, folder, "Area", cap))


if __name__ == "__main__":
    run(Path(sys.argv[1]), (wall, inner, outer, detail, extend, extract))
