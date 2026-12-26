"""Measure the same closed-ring fixtures before and after changing origin or seam."""

# FreeCAD initializes the embedded interpreter namespace on first import.
import FreeCAD
import json
from math import pi
from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
from tests.sweep_options.test_mesh_origin_picks import MeshOriginPicks
from tests.sweep_options.test_swept_seam_picks import SweptSeamPicks
from verification.snapshot import fingerprint


def snapshot(test, panel, name, expected):
    shape = test.preview(panel)
    shape.check(True)
    test.assertTrue(shape.isValid())
    test.assertAlmostEqual(shape.Volume, expected, places=4)
    test.rows.append(dict(name=name, volume_mm3=round(shape.Volume, 5),
                          first_patch_center_mm=[round(float(v), 5)
                                                 for v in shape.Faces[0].CenterOfMass],
                          seams=panel.proposed.get("seams"),
                          reversed_rows=panel.proposed.get("guide_reverse_rows")))


class Mesh(MeshOriginPicks):
    def capture(self):
        rails = self.rails()
        north = self.line((0, 10, 20), (0, 10, 0))
        p = self.mesh(rails, auto_orient=False)
        self.tap((0, 10, 5), north + ":Edge1")
        self.assertFalse(p.ok.isEnabled())
        self.click(p.guide_order.flip)
        self.quadrant(p, -1, -1)
        snapshot(self, p, "mesh-01-default", 2000 * pi)
        self.click(p.pick_origin)
        self.assertTrue(self.bar.isHidden())
        self.tap((0, 10, 15), north + ":Edge1")
        self.quadrant(p, -1, 1)
        self.assertEqual(p.value("wrap_origin"), north + ":" + p.proposed["guide_keys"][3])
        snapshot(self, p, "mesh-02-north", 2000 * pi)
        uid = p.change.uid
        self.click(p.ok)
        saved = self.reopen(uid)
        self.assertEqual(saved["guide_reverse_rows"], [4])
        p = self.edit(uid)
        self.click(p.pick_origin)
        self.assertNotIn(uid, self.w.scene_ids)
        self.assertIn(rails[2], self.w.scene_ids)
        snapshot(self, p, "mesh-03-reopened-input", 2000 * pi)
        self.tap((10, 0, 6), rails[2] + ":Edge1")
        self.quadrant(p, 1, 1)
        snapshot(self, p, "mesh-04-east", 2000 * pi)
        self.click(p.cancel)


class Swept(SweptSeamPicks):
    def capture(self):
        p = self.swept(self.rings())
        snapshot(self, p, "swept-01-cylinder", 2000 * pi)
        self.seam(p, 1, 25)
        self.assertEqual(p.proposed["seams"], {"@section2": "25"})
        snapshot(self, p, "swept-02-quarter", 4000 * pi / 3)
        uid = p.change.uid
        self.click(p.ok)
        self.assertEqual(self.reopen(uid)["seams"], {"@section2": "25"})
        p = self.edit(uid)
        self.assertEqual(self.row(p, 1).text(), "25")
        self.click(p.fields["sections"].order_buttons[0])
        self.assertEqual(p.proposed["seams"], {"@section1": "25"})
        snapshot(self, p, "swept-03-reopen-move", 4000 * pi / 3)
        self.click(p.cancel)


if __name__ == "__main__":
    output = Path(sys.argv[1])
    output.mkdir(parents=True)
    source = fingerprint(ROOT)
    mesh, sweep = Mesh("capture"), Swept("capture")
    mesh.rows = sweep.rows = []
    if not unittest.TextTestRunner().run(unittest.TestSuite([mesh, sweep])).wasSuccessful():
        sys.exit(1)
    if source != fingerprint(ROOT):
        raise RuntimeError("Source changed during the surface check")
    results = dict(source_sha256=source, measurements=mesh.rows)
    (output / "measurements.json").write_text(json.dumps(results, indent=2), encoding="utf8")
