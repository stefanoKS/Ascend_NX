"""Additional checkpoints on the live Guide window during the W0 to W6 trial."""

from math import pi
from unittest.mock import patch

from PySide6.QtWidgets import QFileDialog
from core.frames import ABS


def wcs(t, csys, plane):
    w, d = t.w, t.w.doc
    state, depth = d.state(), d.depth
    p = t.start("wcs")
    p.placement.begin("X")
    p.placement.edits[0].setText("15 mm")
    t.click(p.ok)
    t.assertEqual(d.wcs.o, (15, 0, 0))
    t.assertEqual(d.ref(csys), ABS)
    t.assertAlmostEqual(d.ref(plane).o[2], 10)
    w.command("reset")
    t.assertEqual(d.wcs, ABS)
    t.assertEqual((d.state(), d.depth), (state, depth))


def seated(t, pin, plate, axis, seat, top):
    w, d = t.w, t.w.doc
    w.select(axis)
    t.action("edit", lock=True)
    t.assertEqual(d.active.freedom[pin], 0)
    w.select(axis)
    t.action("edit", lock=False)
    t.assertEqual(d.active.freedom[pin], 1)

    before = d.state(), d.depth
    w.select(pin)
    blocked = t.start("move_component", x=4)
    t.assertFalse(blocked.ok.isEnabled())
    t.assertTrue(blocked.feedback.text())
    t.click(blocked.cancel)
    t.assertEqual((d.state(), d.depth), before)

    w.select(seat)
    w.command("suppress")
    t.assertEqual(d.active.freedom[pin], 2)
    w.select(pin)
    preview = t.start("move_component", z=3)
    t.assertEqual(preview.change.model.world[pin].o, (-35, 0, 13))
    t.click(preview.cancel)
    t.assertEqual(d.model.world[pin].o, (-35, 0, 10))
    w.select(pin)
    t.action("move_component", z=3)
    t.assertEqual(d.model.world[pin].o, (-35, 0, 13))
    w.select(seat)
    w.command("suppress")
    t.assertEqual(d.model.world[pin].o, (-35, 0, 10))
    before = d.state(), d.depth
    w.select(pin)
    clash = t.start("constraint", kind="Distance", reference=plate, remote=top, distance=3)
    t.assertFalse(clash.ok.isEnabled())
    t.assertIn("conflict", clash.feedback.text().lower())
    t.click(clash.cancel)
    t.assertEqual((d.state(), d.depth), before)


def shared_head(t, plate, pin, right):
    w, d = t.w, t.w.doc
    for unique in (False, True):
        w.switch_work("")
        if unique:
            w.select(right)
            t.action("make_unique", name="Second pin")
        t.assertEqual(d.model.owners[pin] != d.model.owners[right], unique)
        w.switch_work(right)
        sketch = next(f["id"] for f in d.design[d.target]["features"] if f["op"] == "sketch")
        w.select(sketch)
        section = t.start("edit")
        section.select(0)
        section.set_element(
            "polyline", points=[[-10, 0], [-10, 5], [0, 5], [0, 8], [5, 8], [5, 0]], closed=True
        )
        t.finish(section)
        for path in (pin, right):
            state = d.model.parts[d.model.owners[path]]
            (solid,) = state.outputs
            h = 4 if path == pin and unique else 5
            t.assertAlmostEqual(state.shapes[solid].Volume, (250 + 64 * h) * pi)
            t.assertAlmostEqual(d.model.world[path].o[2], 10)
        t.assertEqual(len(w.view.scene.items), 3)
        w.command("undo")
        w.switch_work("")
        if unique:
            w.command("undo")
        t.assertEqual(d.model.owners[right], d.model.owners[pin])
    w.switch_work(plate)


def native_edit(t, plate, pin, right):
    w, d = t.w, t.w.doc
    w.switch_work(plate)
    p = t.start("expressions")
    p.mode.setCurrentIndex(p.mode.findData("HalfSpacing"))
    p.fields["formula"].setText("38 mm")
    t.click(p.ok)
    t.assertEqual(d.model.world[pin].o, (-38, 0, 10))
    t.assertEqual(d.model.world[right].o, (38, 0, 10))
    w.command("undo")
    t.assertEqual(d.model.world[pin].o, (-35, 0, 10))


def negative_bore(shape):
    return next(
        i
        for i, f in enumerate(shape.Faces, 1)
        if getattr(f.Surface, "Radius", None) == 5 and f.CenterOfMass.x < 0
    )


def edit_return(t, output):
    w, d = t.w, t.w.doc
    part = next(p for p, k in d.model.owners.items() if d.design[k]["name"] == "Plate")
    w.switch_work(part)
    (original,) = d.active.outputs
    source = d.active.shapes[original]
    t.assertAlmostEqual(source.Volume, 72000 - 500 * pi, places=5)
    before = d.state(), d.depth
    w.select(original + ":Face" + str(negative_bore(source)))
    healed = t.action("delete_face")
    t.assertAlmostEqual(d.active.shapes[healed].Volume, 72000 - 250 * pi, places=5)
    w.command("undo")
    t.assertEqual((d.state(), d.depth), before)
    w.select(original)
    panel = t.start("move_face", target=original, face=["Top"], distance=-11)
    t.assertFalse(panel.ok.isEnabled())
    t.assertEqual((d.state(), d.depth), before)
    panel.set_value("distance", "2 mm")
    raised = t.finish(panel)
    t.assertAlmostEqual(d.active.shapes[raised].Volume, (7200 - 50 * pi) * 12, places=5)
    w.select(raised + ":Face" + str(negative_bore(d.active.shapes[raised])))
    resized = t.action("resize_hole", diameter="12 mm")
    t.assertAlmostEqual(d.active.shapes[resized].Volume, (7200 - 61 * pi) * 12, places=5)
    corner = next(
        i
        for i, e in enumerate(d.active.shapes[resized].Edges, 1)
        if abs(e.CenterOfMass.x + 60) < 1e-6 and abs(e.CenterOfMass.y + 30) < 1e-6
    )
    w.select(resized + ":Edge" + str(corner))
    rounded = t.action("fillet", radius="1 mm")
    area = 7200 - 61 * pi - (1 - pi / 4)
    t.assertAlmostEqual(d.active.shapes[rounded].Volume, area * 12, places=5)
    t.assertEqual(len(w.view.scene.items), 3)
    t.assertEqual(
        [f["op"] for f in d.design[d.target]["features"]],
        ["imported", "move_face", "resize_hole", "fillet"],
    )
    with patch.object(QFileDialog, "getSaveFileName", return_value=(str(output), "")):
        w.command("saveas")
    t.assertTrue(output.is_file())
    with patch.object(QFileDialog, "getOpenFileName", return_value=(str(output), "")):
        w.command("open")
    d = w.doc
    w.switch_work(part)
    w.select(raised)
    t.action("edit", distance="3 mm")
    t.assertAlmostEqual(d.active.shapes[rounded].Volume, area * 13, places=5)
    t.assertEqual(len(w.view.scene.items), 3)
    w.command("undo")
    t.assertAlmostEqual(d.active.shapes[rounded].Volume, area * 12, places=5)
    t.assertFalse(d.dirty)
