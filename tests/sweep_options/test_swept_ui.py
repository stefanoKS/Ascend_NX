"""Use the shared Swept/Sweep Along Guide task, fields, selection and undo."""
from unittest import TestCase

from PySide6.QtWidgets import QApplication, QToolButton

from core.design import index
from ui.window import Window


class SweptPanel(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.d = self.w.doc
        self.r = self.d.create("sketch", "Profile",
                               elements=[dict(type="rectangle", x=-3, y=-1, width=6, height=2)])
        self.g = self.d.create("curve_line", "Guide", z2=60)
        self.side = self.d.create("curve_line", "Side", x=3, x2=6, z2=60)
        self.top = self.d.create("curve_line", "Top rail", y=1, y2=3, z2=60)
        self.aim = self.d.add("point", "Aim", xyz=(0, 20, 40))
        self.w.sync()
        self.w.resize(1400, 850)
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def start(self, op, **fields):
        self.w.command(op)
        self.app.processEvents()
        panel = self.w.editor
        self.assertIsNotNone(panel, self.w.prompt.text())
        for key, value in fields.items():
            self.assertTrue(panel.set_value(key, value), key)
        return panel

    def test_three_guides_invalid_preview_edit_and_undo(self):
        before = self.d.state(), self.d.depth
        p = self.start("swept", sections=[self.r], guides=[self.g, self.side, self.top],
                       placement="On guide", output="Solid")
        self.assertTrue(p.change, p.feedback.text())
        uid = p.change.uid
        self.assertAlmostEqual(p.change.model.parts[self.d.target].shapes[uid].Volume,
                               720 * (1 + 1.5 + 2 / 3), delta=.01)
        sources = {self.r, self.g, self.side, self.top}
        self.assertFalse(sources.intersection(p.change.model.parts[self.d.target].outputs))
        self.assertTrue(p.set_value("keep_inputs", True))
        self.assertTrue(sources.issubset(p.change.model.parts[self.d.target].outputs))
        self.assertFalse(p.form.isRowVisible(p.fields["orientation_method"]))
        self.assertTrue(p.form.isRowVisible(p.fields["reverse_third"]))
        p.set_value("end_scale", -1)
        self.assertFalse(p.ok.isEnabled())
        self.assertEqual(before, (self.d.state(), self.d.depth))
        p.set_value("end_scale", 1)
        uid = p.change.uid
        p.ok.click()
        args = index(self.d.design[self.d.target]["features"])[uid]["args"]
        self.assertEqual(args["rail_scale"], "Independent")
        self.w.select(uid)
        p = self.start("edit")
        self.assertTrue(p.change, p.feedback.text())
        self.assertTrue(p.value("keep_inputs"))
        self.assertEqual(p.value("guides"), [self.g, self.side, self.top])
        p.cancel.click()
        self.d.undo()
        self.assertEqual(self.d.state(), before[0])

    def test_sweep_along_guide_reference_pick_folds_and_cancel(self):
        before = self.d.state(), self.d.depth
        p = self.start("sweep", section=self.r, guide=self.g, placement="On guide")
        self.assertTrue(p.change, p.feedback.text())
        folds = {b.text(): b for b in p.findChildren(QToolButton)}
        for name in ("Orientation and scaling", "Rebuild and tolerance"):
            self.assertFalse(folds[name].isChecked())
            folds[name].click()
        p.set_value("orientation_method", "By a point")
        self.assertFalse(p.ok.isEnabled())
        self.assertTrue(p.fields["start_ref"].isVisible())
        p.active = "start_ref"
        p.take(self.aim)
        self.assertEqual(p.value("start_ref"), self.aim)
        self.assertTrue(p.change, p.feedback.text())
        p.set_value("section_rebuild", "Manual")
        self.assertTrue(p.fields["section_segments"].isVisible())
        p.set_value("section_degree", 0)
        self.assertFalse(p.ok.isEnabled())
        p.set_value("section_rebuild", "None")
        self.assertTrue(p.change, p.feedback.text())
        self.assertNotIn("section_degree", p.proposed)
        p.cancel.click()
        self.assertEqual(before, (self.d.state(), self.d.depth))

    def test_face_normal_uses_saved_local_support(self):
        import Part

        body = self.d.create("cylinder", "Mandrel", x=0, y=-10, height=60, diameter=20)
        self.w.sync()
        p = self.start("sweep", section=self.r, guide=self.g, placement="On guide",
                       orientation_method="By face normals")
        i = next(i for i, face in enumerate(self.d.active.shapes[body].Faces, 1)
                 if isinstance(face.Surface, Part.Cylinder))
        p.active = "plane"
        p.take(f"{body}:Face{i}")
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.proposed["base"], body)
        self.assertEqual(p.proposed["normal_face"], "Unique Cylinder")
        uid = p.change.uid
        p.ok.click()
        self.assertAlmostEqual(self.d.active.shapes[uid].BoundBox.YLength, 6, delta=.001)
        self.d.revise(body, x=-10, y=0)
        self.assertAlmostEqual(self.d.active.shapes[uid].BoundBox.XLength, 6, delta=.001)
        self.w.sync()
        self.w.select(uid)
        p = self.start("edit")
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.proposed["base"], body)

    def test_section_guide_rows_and_nonassociative_swept_vector(self):
        axis = self.d.add("csys", "Orient", angles=(0, 0, 90))
        self.w.sync()
        p = self.start("swept", sections=[], guides=[], placement="On guide", output="Solid")
        p.swept_rows["sections"].select.click()
        self.w.select(self.r)
        self.assertEqual(p.swept_rows["sections"].count.text(), "(1)")
        p.swept_rows["guides"].select.click()
        self.assertTrue(p.swept_rows["guides"].property("collecting"))
        self.w.select(self.g)
        self.assertTrue(p.change, p.feedback.text())
        self.assertTrue(p.form.isRowVisible(p.fields["location_method"]))
        self.assertFalse(p.form.isRowVisible(p.fields["interpolation_method"]))
        p.set_value("orientation_method", "By vector direction")
        p.swept_rows["direction"].select.click()
        p.take(axis + ".X")
        self.assertTrue(p.change, p.feedback.text())
        self.assertNotIn("direction", p.proposed)
        self.assertAlmostEqual(p.proposed["vector_xyz"][1], 1)
        uid = p.change.uid
        p.ok.click()
        self.d.edit(axis, angles=(0, 0, 0))
        self.assertAlmostEqual(self.d.active.shapes[uid].BoundBox.YLength, 6, delta=.001)
        self.w.sync()
        self.w.select(uid)
        p = self.start("edit")
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.value("direction"), "@vector")
        p.swept_rows["guides"].clear.click()
        self.assertFalse(p.ok.isEnabled())
        self.assertEqual(p.value("guides"), [])

    def test_sweep_section_edge_pick_offsets_and_reedit(self):
        stock = self.d.create("block", "Stock", length=20, width=10, height=10)
        self.w.sync()
        edge = next(i for i, e in enumerate(self.d.active.shapes[stock].Edges, 1)
                    if abs(e.CenterOfMass.z) < 1e-7 and e.Length == 20)
        p = self.start("sweep", guide=self.g, placement="On guide", output="Sheet")
        p.swept_rows["section"].select.click()
        p.take(f"{stock}:Edge{edge}")
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(len(p.proposed["section_keys"]), 1)
        uid = p.change.uid
        self.assertAlmostEqual(p.change.model.parts[self.d.target].shapes[uid].Area, 1200)
        p.set_value("first_offset", "2 mm")
        self.assertFalse(p.ok.isEnabled())
        p.set_value("output", "Solid")
        p.set_value("second_offset", "-1 mm")
        self.assertTrue(p.change, p.feedback.text())
        uid = p.change.uid
        p.ok.click()
        self.assertIn(stock, self.d.active.outputs)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 3600)
        self.d.revise(stock, length=25)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 4500)
        self.w.sync()
        self.w.select(uid)
        p = self.start("edit")
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.value("section"), stock)
        self.assertEqual(p.swept_rows["section"].count.text(), "(1)")

    def test_swept_origin_curve_and_rebuild_availability(self):
        p = self.start("swept", sections=[self.r], guides=[self.g], placement="On guide",
                       output="Solid", anchor="Start", section_alignment="Parameter")
        self.assertTrue(p.change, p.feedback.text())
        self.assertFalse(p.form.isRowVisible(p.fields["section_rebuild"]))
        self.assertTrue(p.form.isRowVisible(p.fields["preserve_shape"]))
        origins = p.swept_origins["section"]
        origins.menu.setCurrentIndex(2)
        origins.change()
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.proposed["section_origins"], {self.r: 2})
        uid = p.change.uid
        self.assertAlmostEqual(p.change.model.parts[self.d.target].shapes[uid].BoundBox.XMin,
                               -6, delta=.001)
        p.set_value("section_alignment", "Arc length")
        self.assertFalse(p.form.isRowVisible(p.fields["preserve_shape"]))
        self.assertFalse(p.form.isRowVisible(p.fields["section_rebuild"]))
        p.set_value("guide_rebuild", "Auto fit")
        self.assertTrue(p.form.isRowVisible(p.fields["guide_segments"]))
        p.set_value("guide_rebuild", "Degree and tolerance")
        self.assertFalse(p.form.isRowVisible(p.fields["guide_segments"]))
        self.assertTrue(p.change, p.feedback.text())
        before = self.d.state()
        p.cancel.click()
        self.assertEqual(self.d.state(), before)

    def test_alignment_picks_follow_parent_and_advance(self):
        import Part
        from ui.commands.surfaces.swept_tasks import advance

        a = self.d.create("curve_line", "A", x2=10, z2=0)
        b = self.d.create("curve_line", "B", x2=20, z=60, z2=60)
        x = self.d.add("point", "Match A", xyz=(2, 0, 0))
        y = self.d.add("point", "Match B", xyz=(16, 0, 60))
        self.w.sync()
        p = self.start("swept", sections=[a, b], guides=[self.g], placement="On guide",
                       anchor="Start", section_alignment="Points", output="Sheet")
        p.swept_rows["sections"].select.click()
        self.assertTrue(advance(p))
        self.assertTrue(advance(p))
        self.assertTrue(p.swept_rows["guides"].property("collecting"))
        p.swept_rows["point_refs"].select.click()
        p.take(x)
        self.assertFalse(p.ok.isEnabled())
        p.take(y)
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.proposed["point_refs"], [x, y])
        uid = p.change.uid
        p.ok.click()

        def junction(position):
            point = Part.Vertex(position, 0, 30)
            return min(e.distToShape(point)[0] for e in self.d.active.shapes[uid].Edges)

        self.assertLess(junction(9), 1e-5)
        self.d.edit(y, xyz=(12, 0, 60))
        self.assertGreater(junction(9), 1)
        self.assertLess(junction(7), 1e-5)
        before = self.d.state()
        with self.assertRaises(ValueError):
            self.d.edit(y, xyz=(12, 1, 60))
        self.assertEqual(self.d.state(), before)

    def test_swept_edge_in_ordered_list_and_scaling_edge(self):
        body = self.d.create("block", "Stock", x=5, length=20, width=10, height=60)
        self.w.sync()
        edges = self.d.active.shapes[body].Edges
        along_x = next(i for i, e in enumerate(edges, 1)
                       if abs(e.CenterOfMass.z) < 1e-7 and e.Length == 20)
        along_z = next(i for i, e in enumerate(edges, 1)
                       if e.CenterOfMass.x == 5 and e.CenterOfMass.y == 0 and e.Length == 60)
        p = self.start("swept", sections=[], guides=[self.g], placement="On guide",
                       output="Sheet", scaling_method="By another curve")
        p.swept_rows["sections"].select.click()
        p.take(f"{body}:Edge{along_x}")
        p.swept_rows["profile"].select.click()
        p.take(f"{body}:Edge{along_z}")
        self.assertTrue(p.change, p.feedback.text())
        self.assertTrue(p.proposed["profile_key"])
        self.assertEqual(p.proposed["sections"], [body])
        uid = p.change.uid
        p.ok.click()
        self.assertIn(body, self.d.active.outputs)
        self.w.sync()
        self.w.select(uid)
        p = self.start("edit")
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.proposed["profile"], body)
        self.assertEqual(len(p.proposed["section_keys"]), 1)

    def test_sweep_multi_curve_chains_and_model_order(self):
        from ui.commands.surfaces.swept_tasks import dimension_guide

        a = self.d.create("curve_line", "First", x2=4, z2=0)
        b = self.d.create("curve_line", "Next", x=4, x2=8, z2=0)
        c = self.d.create("curve_line", "Second leg", z=60, z2=85)
        self.w.sync()
        p = self.start("sweep", section=a, guide=self.g, placement="In place", output="Sheet")
        form = p.form
        headings = [form.itemAt(i).widget().text() for i in range(form.count())
                    if isinstance(form.itemAt(i).widget(), QToolButton)]
        self.assertEqual(headings[:5], ["Section", "Guide", "Offsets", "Boolean", "Settings"])
        for key, uid in (("section", b), ("guide", c)):
            p.swept_chains[key].click()
            p.take(uid)
            self.assertEqual(p.value("chain_" + key), [uid])
        self.assertTrue(p.change, p.feedback.text())
        self.assertAlmostEqual(dimension_guide(self.d.active, p.proposed, self.d.result.quantities).Length, 85)
        uid = p.change.uid
        p.ok.click()
        self.assertAlmostEqual(self.d.active.shapes[uid].Area, 680)
        self.d.revise(c, z2=100)
        self.assertAlmostEqual(self.d.active.shapes[uid].Area, 800)
        self.w.sync()
        self.w.select(uid)
        p = self.start("edit")
        self.assertTrue(p.change, p.feedback.text())
        self.assertTrue(p.swept_chains["section"].isChecked())
        self.assertEqual(p.value("chain_guide"), [c])
        p.swept_chains["guide"].click()
        self.assertAlmostEqual(p.change.model.parts[self.d.target].shapes[uid].Area, 480)
        p.cancel.click()
        self.assertAlmostEqual(self.d.active.shapes[uid].Area, 800)

    def test_closed_section_seam_follows_row_after_edit(self):
        from math import pi

        a, b = [self.d.create("curve_circle", name, radius=10) for name in ("A", "B")]
        self.w.sync()
        p = self.start("swept", sections=[a, b], guides=[self.g], output="Solid",
                       placement="On guide", section_alignment="Arc length",
                       interpolation_method="Linear")
        row = p.section_order
        row.list.setCurrentRow(1)
        self.assertTrue(row.start.isVisible())
        row.start.setText("100")
        self.assertFalse(p.ok.isEnabled())
        row.start.setText("25")
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(p.proposed["seams"], {b: "25"})
        uid = p.change.uid
        p.ok.click()
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 4000 * pi, delta=.01)
        self.w.select(uid)
        p = self.start("edit")
        p.section_order.list.setCurrentRow(1)
        self.assertEqual(p.section_order.start.text(), "25")
        p.set_value("section_alignment", "Parameter")
        self.assertNotIn("seams", p.proposed)
        self.assertTrue(p.change, p.feedback.text())
        self.assertAlmostEqual(p.change.model.parts[self.d.target].shapes[uid].Volume,
                               6000 * pi, delta=.01)
