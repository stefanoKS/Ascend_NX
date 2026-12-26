"""Project edits, independent view state and read-only operations on repeated parts."""

from math import pi

from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QTableWidget

from assembly import actions
from assembly.components import loading
from core import display, library
from core.frames import ABS
from core.guide import guide
from core.inspect_design import bodies
from exchange.scope import products
from tests.mate_options.test_values import Panel
from ui.commands.review.inspect_design import report
from verification.actions import match, record, roundtrip, undo_redo
from .trial import Trial, volume


class Display(Trial, Panel):
    def test_definition_edits_and_camera(self):
        d = self.d
        left = self.stock("Jaw", (4, 2, 0))
        right = d.commit(
            actions.add_component(
                d, "Far jaw", d.model.owners[left], frame=ABS.offset((31, -10, 2), (0, 0, pi / 2))
            )
        )
        self.show(d)
        w = self.w
        v = w.view
        v.focus = (15, 4, 6)
        v.camera = ABS
        v.pan = QPointF(8, -12)
        v.scale = 2.5

        def pose():
            f = d.model.world[d.work]
            return [
                list(f.point(v.focus)),
                list(f.vector(v.camera.x)),
                list(f.vector(v.camera.y)),
                v.scale,
                v.pan.x(),
                v.pan.y(),
            ]

        camera = [[15, 4, 6], [1, 0, 0], [0, 1, 0], 2.5, 8, -12]
        initial = d.state(), d.depth
        w.select(right)
        w.command("work_part")
        self.assertEqual((d.work, w.display_root), (right, ""))
        self.assertEqual((d.state(), d.depth), initial)
        self.assertEqual({r["path"] for r in w.scene_ids.values()}, {left, right})
        match(camera, pose())
        self.reject(lambda: d.plan_feature("block", "Bad pad", dict(length=3, width=4, height=-1)))
        d.create("block", "Stop", length=3, width=4, height=7, z=11)
        w.sync()

        def totals(r):
            return [
                r.model.owners[left] == r.model.owners[right],
                volume(r, left),
                volume(r, right),
                len([rec for rec in r.model.scene() if rec["path"] in (left, right)]),
            ]

        current = totals(d)
        undo_redo(d, initial[0])
        w.sync()
        roundtrip(d, lambda r: self.assertEqual(totals(r), current))
        record(
            "A096",
            "Make Far jaw the Work Part and add an 84 mm³ stop to both shared jaws.",
            [True, 564, 564, 4],
            current,
            "A negative-height stop failed with both jaws still displayed.",
            "The target switch took no transaction. Undo and redo checked the shared edit.",
            "Reopened both original placements and measured both displayed uses.",
        )

        before = d.state(), d.depth
        w.select(right)
        w.command("make_displayed")
        self.assertEqual(w.display_root, right)
        subset = {r["path"] for r in w.scene_ids.values()}
        w.switch_work(left)
        self.assertEqual(d.work, right)
        self.assertIn("Previous Display", w.prompt.text())
        v.scale = 1.4
        w.command("display_back")
        backed = [
            subset == {right},
            w.display_root == "",
            d.work == right,
            len(w.scene_ids),
            pose(),
        ]
        self.assertEqual((d.state(), d.depth), before)
        with self.assertRaisesRegex(ValueError, "no earlier"):
            w.change_display(back=True)
        record(
            "A097",
            "Display just the far jaw, change zoom and return to the complete assembly.",
            [True, True, True, 4, camera],
            backed,
            "The other jaw was inaccessible during isolated display and a second Back was refused.",
            "Display changes left project data and undo depth unchanged.",
            "The display stack is temporary. Both full-project placements were checked on native reopen.",
        )
        p = self.panel("named_views", name="Transient")
        w.switch_work("")
        self.assertEqual(d.work, right)
        self.click(p.cancel)
        w.command("display_part")
        self.assertEqual((d.state(), d.depth), before)
        root = [d.work == "", d.target == "root", pose(), len(w.scene_ids)]
        roundtrip(d, lambda r: self.assertEqual(totals(r), current))
        record(
            "A042",
            "Return from the rotated jaw to Work Root while retaining the world camera.",
            [True, True, camera, 4],
            root,
            "The target switch was held until the open view task was canceled.",
            "The Work Root command left project data and undo depth unchanged.",
            "The work target is session state. The full assembly was remeasured after reopen.",
        )

    def test_representations(self):
        d = self.d
        left, right = self.pair()
        d.make_work_part(left)
        keeper = d.create("block", "Keeper", x=15, length=5, width=4, height=3)
        self.check(
            "A043",
            "Save Keeper only as a reference set on the two-use slide definition.",
            lambda: display.reference_set(d, "Keeper only", [keeper]),
            lambda r, k: [
                len(r.design),
                len(r.model.uses(r.target)),
                r.design[r.target]["reference_sets"][0]["members"] == [keeper],
                len(r.active.outputs),
            ],
            [2, 2, True, 2],
            lambda: display.reference_set(d, "Invalid", [right]),
            "Using a sibling occurrence as a local body was rejected.",
        )
        d.make_work_part("")

        def visible(r, k):
            entries = list(r.model.scene())
            return [
                [e["feature"] == keeper for e in entries if e["path"] == left],
                len([e for e in entries if e["path"] == right]),
                len(list(bodies(r))),
                volume(r, left),
                volume(r, right),
            ]

        self.check(
            "A046",
            "Display only Keeper on Left, keeping Right and both exact shapes complete.",
            lambda: display.assign_reference_set(d, left, "Keeper only"),
            visible,
            [[True], 2, 4, 540, 540],
            lambda: display.assign_reference_set(d, right, "Missing set"),
            "A missing reference set left both representations intact.",
        )

    def test_named_views(self):
        d = self.d
        left, right = self.pair()
        tail = self.add("Third", (37, 6, 7), d.model.owners[left])
        self.show(d)
        w = self.w
        self.click(self.panel("named_views", name="Front").ok)
        self.click(self.panel("named_views", action="Save", name="Service").ok)

        def views(r):
            return [
                len(display.saved_view(r, "Front")["hidden"]),
                display.saved_view(r, "Service")["hidden"] == [tail],
            ]

        before = d.state()
        self.click(self.panel("hide_in_view", tail, view_name="Service").ok)
        self.assertEqual(len(w.scene_ids), 3)
        undo_redo(d, before)
        w.sync()
        saved = views(d)
        self.reject(lambda: display.set_hidden(d, "Absent", tail, True), "saved view")
        roundtrip(d, lambda r: self.assertEqual(views(r), saved))
        record(
            "A048",
            "Hide Third in Service and leave Front and the current scene intact.",
            [0, True],
            saved,
            "An unavailable named view was rejected.",
            "Undo restored both named views and redo restored the Service override.",
            "Reopened both saved views and checked their independent visibility lists.",
        )

        self.click(self.panel("named_views", entry="Service").ok)

        def scene():
            return sorted(d.model.label(r["path"]) for r in w.scene_ids.values())

        baseline = d.state(), d.depth
        initial = scene()
        w.select(right)
        w.visibility("isolate")
        subset = scene()
        w.visibility("restore")
        restored = scene()
        self.assertEqual((d.state(), d.depth), baseline)
        record(
            "A045",
            "Isolate Right in Service and restore the prior two-slide scene.",
            [["Left", "Right"], ["Right"], ["Left", "Right"]],
            [initial, subset, restored],
            "End isolate restored Left while Third remained hidden.",
            "Temporary isolation left the native project and undo depth unchanged.",
            "Only the saved Service mask persists. It was checked on reopen.",
        )
        task = self.panel("show_in_view", tail)
        preview = scene()
        self.click(task.cancel)
        canceled = scene()
        self.click(self.panel("show_in_view", tail).ok)
        shown = scene()
        self.assertEqual((d.state(), d.depth), baseline)
        self.assertEqual(views(d), saved)
        roundtrip(d, lambda r: self.assertEqual(views(r), saved))
        record(
            "A049",
            "Show Third in the current view without overwriting the saved Service view.",
            [["Left", "Right", "Third"], ["Left", "Right"], ["Left", "Right", "Third"]],
            [preview, canceled, shown],
            "Cancel returned the preview to two visible slides.",
            "The current view override did not enter project history.",
            "Native reopen retained the saved Service mask and the unaltered Front view.",
        )

    def test_repeated_search(self):
        d = self.d
        a = self.add("North")
        d.make_work_part(a)
        key = self.stock("Insert")
        d.commit(library.attribute(d, key, "Finish", "Text", "Red"))
        d.make_work_part("")
        b = self.add("South", (10, 30, 0), d.model.owners[a])
        self.show(d)
        initial = d.state(), d.depth

        def search(r):
            return [
                sorted(h["label"] for h in display.find_components(r, text, field))
                for text, field in [
                    ("insert", "Name"),
                    ("Finish=RED", "Attribute"),
                    ("South/Insert", "Path"),
                ]
            ]

        found = search(d)
        e = self.panel("find_component", field="Attribute", query="Finish=green")
        self.assertEqual(e.results.count(), 0)
        self.assertTrue(e.set_value("query", "Finish=Red"))
        self.assertEqual(e.results.count(), 2)
        self.assertTrue(e.set_value("field", "Path"))
        self.assertTrue(e.set_value("query", "South/Insert"))
        self.assertEqual(e.results.count(), 1)
        QTest.mouseClick(
            e.results.viewport(),
            Qt.MouseButton.LeftButton,
            pos=e.results.visualItemRect(e.results.item(0)).center(),
        )
        self.assertEqual(self.w.view.selected, b + "/" + key)
        self.click(e.cancel)
        self.assertEqual((d.state(), d.depth), initial)
        roundtrip(d, lambda r: self.assertEqual(search(r), found))
        names = ["North / Insert", "South / Insert"]
        record(
            "A047",
            "Find repeated inserts by name and red finish, then pick South/Insert by path.",
            [names, names, ["South / Insert"]],
            found,
            "An empty result for green recovered by correcting the finish.",
            "Selecting a result and closing Find left state and history unchanged.",
            "All three searches were repeated after native reopen.",
        )

    def test_loading_and_quantity(self):
        self.d = d = guide()
        self.addCleanup(d.close)
        self.show(d)
        before = d.state(), d.depth
        w = self.w
        pins = {d.model.label(p): p for p in d.model.owners}
        left, right = pins["Pin-L"], pins["Pin-R"]
        owner = d.model.owners[left]
        d.set_loaded([left, right], False)
        w.sync()
        self.assertIsInstance(d.model.parts[owner].shapes, loading.PackedBodies)
        _, graph, notes = products(d, visible_only=True)
        partial = [
            owner not in graph,
            "unloaded" in " ".join(notes).lower(),
            len(w.scene_ids),
            len(list(bodies(d))),
        ]
        w.select(left)
        w.command("work_part")
        self.assertEqual(d.work, left)
        partial.extend([d.model.unloaded == {right}, len(w.scene_ids)])
        self.reject(lambda: d.set_loaded([left], False), "Work Part")
        self.assertEqual((d.state(), d.depth), before)

        def complete(r):
            self.assertFalse(r.model.unloaded)
            self.assertEqual(len(list(r.model.scene())), 5)

        roundtrip(d, complete)
        d.set_loaded([right], True)
        complete(d)
        self.assertEqual((d.state(), d.depth), before)
        record(
            "A105",
            "Unload both pins, query full solids, make one pin current and reload the other.",
            [True, True, 3, 5, True, 4],
            partial,
            "The current Work Part refused unloading.",
            "Load changes left the feature tree and undo depth intact.",
            "Native reopen resolved all five bodies despite the previous unload.",
            limits="Visible-only transfer flags the omission. Full analyses resolve packed bodies on demand.",
        )

        w.command("display_part")
        w.command("parts_list")
        table = w.inspection.findChild(QTableWidget)
        measured = {
            table.item(i, 0).text(): [table.item(i, 1).text(), int(table.item(i, 2).text())]
            for i in range(table.rowCount())
        }
        w.inspection.close()
        self.app.processEvents()
        self.assertEqual((d.state(), d.depth), before)

        def quantities(r):
            rows = report(r, "parts_list")[1]
            self.assertEqual({name: [kind, qty] for name, kind, qty in rows}, measured)

        roundtrip(d, quantities)
        record(
            "A106",
            "Read the full Guide parts list including both independent handed stops.",
            {
                "Plate": ["Part", 1],
                "Pin": ["Part", 2],
                "StopL": ["Part", 1],
                "StopR": ["Part", 1],
                "Stops": ["Assembly", 1],
            },
            measured,
            "Closed the parts list and repeated the query from the reopened model.",
            "Read-only report left project data and undo depth unchanged.",
            "Rebuilt and recounted the five definition rows on native reopen.",
        )
