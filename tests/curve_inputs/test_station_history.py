"""A multi-owner station has ordinary parent references and editable slots."""
from unittest import TestCase

from core.history import consumed, referenced
from core.history_edits import references


class StationParents(TestCase):
    def test_callout_matches_guide_row_direction_before_percentage_trimming(self):
        from core.model import Document
        from modeling.curve.station_path import joined_token
        from ui.commands.surfaces.swept_tasks import dimension_guide
        d = Document()
        self.addCleanup(d.close)
        curves = [d.create("curve_line", "Leg", x=0, y=0, z=start, x2=0, y2=0, z2=12)
                  for start in (0, 20)]
        _, key, sources = joined_token(d.active.shapes, *curves)
        for flip in (False, True):
            for reverse in (False, True):
                inputs = dict(guides=curves[:1], guide_keys=[key], station_sources=list(sources),
                              guide_reverse_rows=[1] if flip else [], placement="On guide",
                              anchor="Start", reverse=reverse, path_start=0, path_end=25)
                with self.subTest(flip=flip, reverse=reverse):
                    guide = dimension_guide(d.active, inputs, d.result.quantities)
                    self.assertAlmostEqual(guide.Length, 5.)
                    self.assertAlmostEqual(guide.BoundBox.ZMin, 15 if flip != reverse else 0)

    def test_each_owner_has_a_real_reference_and_a_repair_slot(self):
        args = dict(sections=["bottom", "top"], station_sources=["end1", "end2"],
                    section_keys=["path1", "path2"])
        rec = {"op": "through_curves", "args": args}
        self.assertEqual(list(referenced(args)), ["bottom", "top", "end1", "end2"])
        self.assertEqual(references(rec), {"sections 1": "bottom", "sections 2": "top",
                                          "Station source 1": "end1", "Station source 2": "end2"})

    def test_consume_each_row_as_a_unit_including_keep_inputs_and_mesh_edges(self):
        args = dict(sections=["p", "q"], guides=["g", "h"],
                    section_keys=["p1", "q1"], guide_keys=["g1", "h1"],
                    station_sources=["p2", "q2", "g2", "h2"])
        parents = {"p", "q", "g", "h", "p2", "q2", "g2", "h2"}
        self.assertEqual(consumed("swept", args), parents)
        self.assertEqual(consumed("swept", dict(args, keep_inputs=True)), set())
        self.assertEqual(consumed("curve_mesh", args), set())
        single = dict(section="p", guide="g", station_sources=["p2", "g2"])
        self.assertEqual(consumed("sweep", single), {"p", "p2", "g", "g2"})
        self.assertEqual(consumed("sweep", dict(single, keep_inputs=True)), set())

    def test_malformed_source_containers_are_not_treated_as_parent_ids(self):
        for bad in ("curve", [("nested",)], [None], [""], ["a", "a"], 42):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                list(referenced(dict(station_sources=bad)))
