"""Read the actual freedom table and exercise constrained placement and overlays."""

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QTableWidget

from assembly import actions
from core.frames import ABS
from tests.mate_options.test_values import Panel
from ui.commands.review.inspect_design import report
from verification.actions import match, record, roundtrip, undo_redo

from .trial import Trial
from .test_mates import pin_set


class Control(Trial, Panel):
    def test_drag_translate_and_turn(self):
        d = self.d
        slider = self.stock("Follower", (4, 6, 0))
        pole = d.add("point", "Pole", xyz=(8, 4, 0))
        d.commit(actions.constrain(d, "Touch", slider, "", "ABS.XY", "ABS.XY", name="Track"))
        self.show(d)
        view = self.w.view
        view.orient(ABS)
        view.scale = 8
        before = d.state(), d.depth
        e = self.panel("move_component", slider)
        e.placement.snap.setChecked(False)
        self.app.processEvents()
        start = view.triad.grips["origin"].toPoint()
        end = start + QPoint(40, -16)
        QTest.mousePress(view, Qt.LeftButton, pos=start)
        QTest.mouseMove(view, end)
        QTest.mouseRelease(view, Qt.LeftButton, pos=end)
        self.app.processEvents()
        self.assertTrue(e.change, e.feedback.text())
        preview = e.change.model.world[slider].o
        self.assertEqual(d.model.world[slider].o, (4, 6, 0))
        self.click(e.cancel)
        e = self.panel("move_component", slider, z="2 mm")
        self.assertFalse(e.ok.isEnabled())
        self.assertIn("Track", e.feedback.text())
        self.click(e.cancel)
        self.assertEqual((d.state(), d.depth), before)
        self.click(self.panel("move_component", slider, x="8 mm", y="-2 mm").ok)
        translation = d.model.world[slider].o
        undo_redo(d, before[0])
        self.w.sync()
        initial = d.state()
        self.click(self.panel("move_component", slider, pivot=pole, rz="90 deg").ok)

        def pose(r):
            f = r.model.world[slider]
            return [list(f.o), list(f.x), r.active.freedom[slider]]

        turned = pose(d)
        undo_redo(d, initial)
        roundtrip(d, lambda r: match(turned, pose(r)))
        record(
            "A019",
            "Drag 40 × 16 pixels at 8 px/mm, cancel, move (8, −2, 0) mm and pivot 90° around (8, 4, 0).",
            [[9, 8, 0], [12, 4, 0], [[8, 8, 0], [0, 1, 0], 3]],
            [preview, translation, turned],
            "Cancel discarded the drag. Track blocked a 2 mm normal translation.",
            "Undid and redid both the vector and the offset pivot rotation.",
            "Reopened and rechecked the final origin, X direction and three planar freedoms.",
        )

    def test_pin_freedom_and_references(self):
        d = self.d
        base, pin, bore, _, top = pin_set(d)
        other = self.stock("Spare", (80, 0, 0))
        d.commit(actions.constrain(d, "Touch", other, "", "ABS.XY", "ABS.XY", name="Rack"))
        self.show(d)
        w = self.w

        def freedom():
            before = d.state(), d.depth
            w.sync()
            w.command("freedom")
            table = w.inspection.findChild(QTableWidget)
            entry = next(i for i in range(table.rowCount()) if table.item(i, 0).text() == "Spindle")
            count = int(table.item(entry, 1).text())
            w.inspection.close()
            self.app.processEvents()
            self.assertEqual((d.state(), d.depth), before)
            return count

        values = [freedom()]

        def center(**options):
            return actions.constrain(
                d, "Coaxial", pin, base, "ABS.Z", bore, name="Concentric", **options
            )

        before = d.state()
        align = d.commit(center())
        undo_redo(d, before)
        values.append(freedom())
        before = d.state()
        d.commit(actions.constrain(d, "Touch", pin, base, "ABS.XY", top, name="Seat"))
        undo_redo(d, before)
        values.append(freedom())
        before = d.state()
        d.commit(center(uid=align, lock=True))
        values.append(freedom())
        self.reject(lambda: actions.move(d, pin, ABS), "blocked")
        undo_redo(d, before)
        w.sync()

        def complete(r):
            rows = {name: (n, refs) for name, n, refs, _ in report(r, "freedom")[1]}
            self.assertEqual(rows["Spindle"], (0, "Concentric, Seat"))
            self.assertEqual(rows["Spare"], (3, "Rack"))

        roundtrip(d, complete)
        record(
            "A025",
            "Read Spindle in the DOF dialog before constraints, after coaxial, seated and locked.",
            [6, 2, 1, 0],
            values,
            "An attempted move of the locked pin was rejected.",
            "Each constraint was undone and redone. The dialog left history untouched.",
            "The reopened report confirmed zero spindle freedoms and both named constraints.",
        )

        initial = d.state(), d.depth
        p = self.panel("related_constraints", pin)

        def references():
            self.assertEqual(set(p.path_colors), {base, pin})
            self.assertEqual(len(set(p.path_colors.values())), 2)
            self.assertIs(w.view.overlay, p)
            return [[title, list(f.o[:2])] for f, rgb, title in p.markers]

        names = [m["name"] for m in p.refs]
        axes = references()
        p.where.setCurrentRow(1)
        self.assertEqual({title for f, rgb, title in p.markers}, {"Carrier", "Spindle"})
        self.assertIn("Plate", p.detail.text())
        self.assertTrue(p.set_value("member", other))
        self.assertEqual([m["name"] for m in p.refs], ["Rack"])
        self.assertTrue(p.set_value("member", pin))
        self.assertEqual(axes, references())
        self.click(p.cancel)
        self.assertIsNone(w.view.overlay)
        self.assertEqual((d.state(), d.depth), initial)
        roundtrip(d, complete)
        record(
            "A026",
            "Filter Related Constraints to Spindle and inspect both bore and shoulder markers.",
            [["Concentric", "Seat"], [["Spindle", [-24, 0]], ["Carrier", [-24, 0]]]],
            [names, axes],
            "The Spare filter showed only Rack. Returning to Spindle restored both colored references.",
            "Closing the overlay cleared markers without a transaction.",
            "Native reopen confirmed the same related names for Spindle and Spare.",
        )
