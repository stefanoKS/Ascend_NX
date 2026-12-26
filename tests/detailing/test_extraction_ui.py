"""Selection by view or list, changes of method, atomic acceptance and cancellation."""

from core.model import Document
from core.design import index
from core.geometry_datums import face_by_token
from tests.mate_options.test_values import Panel


class ExtractPanel(Panel):
    def setUp(self):
        d = Document()
        self.addCleanup(d.close)
        self.first = d.create("block", "Housing", length=30, width=20, height=10)
        self.second = d.create("block", "Other", x=70, length=14, width=8, height=5)
        self.show(d)
        self.w.view.fit()
        self.app.processEvents()

    def item(self, face):
        body = self.d.active.shapes[self.first]
        selected = face_by_token(body, face)
        n = next(i for i, f in enumerate(body.Faces, 1) if f.isSame(selected))
        return self.first + ":Face" + str(n)

    def test_region_with_view_selections_review_edit_and_cancel(self):
        d, w = self.d, self.w
        before = d.state(), d.depth
        w.select(self.first)
        w.search("extract region")
        self.app.processEvents()
        p = w.editor
        self.assertEqual(p.value("extract"), "Region")
        p.take(self.item("Right"))
        self.click(p.stop_button)
        p.take(self.item("Top"))
        p.take(self.item("Bottom"))
        self.assertEqual(p.value("boundary_faces"), ["Top", "Bottom"])
        self.assertEqual(p.value("face"), ["Right"])
        self.assertIn("4 faces", p.feedback.text())
        self.assertIn("1000 mm", p.feedback.text())
        p.set_value("hide_original", True)
        self.assertEqual((d.state(), d.depth), before)
        uid = p.change.uid
        self.click(p.ok)
        self.assertEqual(set(d.active.outputs), {uid, self.second})
        p = self.panel("edit", uid)
        self.assertFalse(p.fields["associative"].isEnabled())
        self.assertEqual(p.value("boundary_faces"), ["Top", "Bottom"])
        p.set_value("boundary_faces", ["Right"])
        self.assertFalse(p.ok.isEnabled())
        self.click(p.cancel)
        self.assertAlmostEqual(d.active.shapes[uid].Area, 1000)
        d.undo()
        self.assertEqual(d.state(), before[0])

    def test_switch_source_clears_stale_faces_and_independent_snapshot(self):
        d = self.d
        p = self.panel("extract_geometry/Faces", self.first, face=["Top"])
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        p.set_value("target", self.second)
        self.assertEqual(p.value("face"), [])
        self.assertFalse(p.ok.isEnabled())
        p.set_value("face", ["Top"])
        p.set_value("associative", False)
        p.set_value("reverse_faces", True)
        p.set_value("surface_type", "Polynomial cubic")
        self.assertIn("Independent", p.feedback.text())
        uid = p.change.uid
        self.click(p.ok)
        self.assertEqual(index(d.design[d.target]["features"])[uid]["op"], "imported")
        d.revise(self.second, height=7)
        result = d.active.shapes[uid]
        self.assertAlmostEqual(result.Area, 112)
        self.assertAlmostEqual(result.Faces[0].CenterOfMass.z, 5)
        self.assertAlmostEqual(result.Faces[0].normalAt(0, 0).z, -1)

    def test_edges_to_face_chain_and_reuse_existing_picks(self):
        d = self.d
        p = self.panel("extract_geometry", self.first, extract="Edges")
        self.assertFalse(p.ok.isEnabled())
        p.take(self.first + ":Edge1")
        self.assertIn("1 edge", p.feedback.text())
        p.set_value("extract", "Face chain")
        p.take(self.item("Top"))
        p.take(self.item("Bottom"))
        self.assertFalse(p.ok.isEnabled())
        p.set_value("face", ["Top", "Right", "Bottom"])
        self.assertIn("3 faces", p.feedback.text())
        p.set_value("extract", "All faces")
        self.assertIn("6 faces", p.feedback.text())
        p.set_value("extract", "Edges")
        self.assertIn("1 edge", p.feedback.text())
        self.click(p.cancel)
        self.assertEqual(set(d.active.outputs), {self.first, self.second})

    def test_angle_declaration_preview_apply_and_cancel(self):
        d = self.d
        p = self.panel("extract_geometry/Tangent faces", self.first, face=["Top"])
        p.set_value("angle_tolerance", "Smooth = 0.1 deg")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertNotIn("Smooth", d.meta["parameters"])
        uid = p.change.uid
        self.click(p.apply)
        self.assertIn("Smooth", d.meta["parameters"])
        self.assertEqual(len(d.active.shapes[uid].Faces), 1)
        self.click(p.cancel)
        d.undo()
        self.assertNotIn("Smooth", d.meta["parameters"])
