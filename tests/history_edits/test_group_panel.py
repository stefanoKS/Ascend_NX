"""Operator checks for selecting, grouping, numbering and hiding navigator rows."""

import unittest
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from core.design import index
from core import organize
from assembly.actions import add_component
from ui.window import Window


class GroupPanel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = w = Window()
        self.d = d = w.doc
        self.keys = [
            d.create("block", "Station " + str(i), x=16 * i, length=12, width=10, height=5)
            for i in range(4)
        ]
        w.sync()
        w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def select(self, *uids, assembly=False):
        w = self.w
        tree = w.assembly if assembly else w.tree
        items = w.occ_items if assembly else w.items
        tree.clearSelection()
        for i, uid in enumerate(uids):
            item = items[uid]
            tree.scrollToItem(item)
            p = tree.visualItemRect(item).center()
            QTest.mouseClick(
                tree.viewport(), Qt.LeftButton, Qt.ControlModifier if i else Qt.NoModifier, p
            )
        self.app.processEvents()
        self.assertEqual(set(w.selected_ids()), set(uids))

    def panel(self, command, **fields):
        self.w.command(command)
        p = self.w.editor
        self.assertIsNotNone(p, self.w.prompt.text())
        for k, v in fields.items():
            self.assertTrue(p.set_value(k, v))
        return p

    def ok(self, p):
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        uid = getattr(p.change, "uid", "")
        p.ok.click()
        self.app.processEvents()
        self.assertIsNone(self.w.editor, self.w.prompt.text())
        return uid

    def test_fitted_view_adapts_to_task_width_preserving_custom_zoom(self):
        w = self.w
        v = w.view
        self.select(self.keys[0], self.keys[2])
        v.fit()
        before = v.focus, v.camera, v.scale
        self.panel("rename")
        self.app.processEvents()
        for p in v.scene.points():
            r = v.project(p)
            self.assertTrue(0 <= r.x() <= v.width() and 0 <= r.y() <= v.height())
        w.cancel()
        self.app.processEvents()
        self.assertEqual((v.focus, v.camera, v.scale), before)
        v.zoom(1.5, v.project(v.focus))
        custom = v.scale
        self.panel("group")
        self.app.processEvents()
        self.assertEqual(v.scale, custom)
        w.cancel()
        self.app.processEvents()
        self.assertEqual(v.scale, custom)

    def test_multiselect_rename_sequence_replace_and_undo(self):
        w, d = self.w, self.d
        a, b, c, e = self.keys
        self.select(c, a, b)
        before = d.state(), d.depth
        p = self.panel(
            "rename",
            method="Number",
            prefix="Gear ",
            start="10",
            increment=2,
            digits=3,
            suffix=" R",
        )
        self.assertEqual(p.preview_names.item(1, 1).text(), "Gear 012 R")
        p.set_value("increment", 0)
        self.assertFalse(p.ok.isEnabled())
        p.set_value("increment", 2)
        self.assertEqual((d.state(), d.depth), before)
        self.ok(p)
        self.assertEqual(
            [w.names[k] for k in self.keys], ["Gear 010 R", "Gear 012 R", "Gear 014 R", "Station 3"]
        )
        self.assertEqual(d.depth, before[1] + 1)
        self.select(a, b, c)
        p = self.panel("rename", method="Replace", find="Gear", replacement="Bearing")
        self.assertEqual(p.preview_names.item(2, 1).text(), "Bearing 014 R")
        w.cancel()
        self.assertEqual(w.names[c], "Gear 014 R")
        w.command("undo")
        self.assertEqual(d.state(), before[0])
        self.select(e)
        self.ok(self.panel("rename", name="Datum carrier"))
        self.assertEqual(w.names[e], "Datum carrier")

    def test_shared_occurrences_prefix_leaves_part_and_transform(self):
        w, d = self.w, self.d
        x = d.commit(add_component(d, "Fixed", new_name="Support", fixed=True))
        y = d.commit(add_component(d, "Free", definition=d.model.owners[x]))
        old = d.model.world
        w.sync()
        self.app.processEvents()
        self.select(x, y, assembly=True)
        self.ok(self.panel("rename", method="Prefix and suffix", prefix="Jig ", suffix=" at table"))
        self.assertEqual(d.model.label(y), "Jig Free at table")
        self.assertEqual(d.design[d.model.owners[x]]["name"], "Support")
        self.assertEqual(old, d.model.world)

    def test_create_convert_and_edit_nested_group_and_subsets(self):
        w, d = self.w, self.d
        a, b, c, e = self.keys
        self.select(a, c)
        p = self.panel("group", name="Inner", organization="Timestamped")
        self.assertIn("positions change", p.feedback.text())
        p.set_value("filter", "Station 2")
        self.assertTrue(p.members.item(0).isHidden())
        self.assertFalse(p.members.item(2).isHidden())
        inner = self.ok(p)
        self.assertIs(w.items[a].parent(), w.items[inner])
        self.select(inner, e)
        outer = self.ok(self.panel("group", name="Assembly plan"))
        self.assertIs(w.items[inner].parent(), w.items[outer])
        w.items[inner].setExpanded(False)
        self.select(outer)
        p = self.panel("reference_sets", name="Tooling")
        self.assertEqual(p.rows_by_id[outer].checkState(), Qt.Checked)
        self.ok(p)
        self.assertEqual(d.model.subsets["root", "Tooling"], {a, c, e})
        p = self.panel("reference_sets")
        self.assertEqual(p.rows_by_id[outer].checkState(), Qt.Checked)
        self.assertEqual(p.rows_by_id[c].checkState(), Qt.Unchecked)
        w.cancel()
        self.assertFalse(w.items[inner].isExpanded())
        self.select(outer)
        p = self.panel("edit", name="Whole")
        p.take(b)
        self.ok(p)
        self.assertEqual(w.names[outer], "Whole")
        self.assertEqual(d.model.subsets["root", "Tooling"], set(self.keys))
        self.assertEqual(index(d.design["root"]["groups"])[inner]["name"], "Inner")
        w.command("ungroup")
        self.assertIn(inner, w.items)
        self.assertIsNone(w.items[inner].parent())

    def test_group_visibility_isolate_properties_suppress_resume(self):
        w, d = self.w, self.d
        a, b, c, e = self.keys
        g = d.commit(organize.group(d, "Support pads", [a, c]))
        w.sync()
        self.select(g)
        w.visibility("isolate")
        self.assertEqual(set(w.scene_ids), {a, c})
        w.visibility("restore")
        w.visibility("toggle")
        self.assertEqual(set(w.scene_ids), {b, e})
        w.visibility("toggle")
        self.assertEqual(set(w.scene_ids), set(self.keys))
        w.command("suppress")
        self.assertEqual(set(d.active.shapes), {b, e})
        w.command("suppress")
        self.assertEqual(set(d.active.shapes), set(self.keys))
        self.ok(self.panel("properties", name="Pair", hidden=True))
        self.assertEqual(w.names[g], "Pair")
        self.assertEqual(w.names[a], "Station 0")
        self.assertEqual(set(w.scene_ids), {b, e})
        w.command("undo")
        self.assertEqual(set(w.scene_ids), set(self.keys))

    def test_use_selected_group_for_body_and_feature_pattern(self):
        w, d = self.w, self.d
        a, b, c, e = self.keys
        g = d.commit(organize.group(d, "Pads", [a, c]))
        w.sync()
        self.select(g)
        p = self.panel("body_pattern", count=3, pitch=25, axis="ABS.Y")
        self.assertEqual(p.value("targets"), [a])
        self.assertEqual(p.value("target"), c)
        pid = self.ok(p)
        self.assertEqual(len(d.active.shapes[pid].Solids), 6)
        w.command("undo")
        h1 = d.create("hole", "First", target=a, x=2, y=2, diameter=1)
        h2 = d.create("hole", "Second", target=h1, x=4, y=2, diameter=1)
        g = d.commit(organize.group(d, "Pair", [h1, h2]))
        w.sync()
        self.select(g)
        p = self.panel("pattern", count=2, pitch=5, axis="ABS.Y")
        self.assertEqual(p.value("targets"), [h1])
        self.assertEqual(p.value("target"), h2)
        pid = self.ok(p)
        self.assertAlmostEqual(d.active.shapes[pid].Volume, 600 - 5 * 3.141592653589793)
