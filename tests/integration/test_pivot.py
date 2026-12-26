"""Revolve must give downstream features the actual axis through the chosen pivot."""
from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from core.model import Document


class RotationalAxis(TestCase):
    def test_dependent_sheet_tracks_pivot_move_undo_and_reopen(self):
        d = Document()
        self.addCleanup(d.close)
        pivot = d.add("point", "Pivot", xyz=(1, 0, 0))
        line = d.create("sketch", "Line", plane="ABS.ZX",
                        elements=[dict(type="line", x=0, y=5, x2=4, y2=5)])
        hub = d.create("revolve", "Hub", section=line, axis="ABS.Z", origin=pivot,
                       end=180, offset_mode="Two-Sided", first_offset=2, second_offset=0)
        sheet = d.create("revolve", "Sheet", section=line, axis=hub+".Axis",
                         end=180, output="Sheet")

        def check(doc, x):
            for uid in (hub, sheet):
                self.assertEqual(doc.active.anchors[uid+".Axis"].o, (x, 0, 0))
            self.assertAlmostEqual(doc.active.shapes[sheet].Area, 4*pi*(5-x))

        check(d, 1)
        d.edit(pivot, xyz=(2, 0, 0))
        check(d, 2)
        d.undo()
        check(d, 1)
        d.redo()
        check(d, 2)
        with TemporaryDirectory() as folder:
            path = Path(folder)/"offset.FCStd"
            d.save(path)
            saved = Document.open(path)
            try:
                check(saved, 2)
            finally:
                saved.close()
