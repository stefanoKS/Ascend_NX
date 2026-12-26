"""Measured M010/M011 stops, taper, wall sense and tolerance on synthetic inputs."""

from math import tan, pi, radians, cos
import os
from pathlib import Path
import unittest
from uuid import uuid4

import Part

from core.cad_values import bounds
from core.model import Document
from core.topology import all_planes
from tests.extents.test_options import circle, rectangle, cone_volume


class LimitCases(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def make(self, operation, **args):
        return self.d.create(operation, f"{operation} {self.d.depth}", **args)

    def shape(self, uid):
        shape = self.d.active.shapes[uid]
        self.assertTrue(shape.isValid())
        shape.check(True)
        return shape

    def reject(self, uid, **changes):
        state = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.d.revise(uid, **changes)
        self.assertEqual(state, (self.d.state(), self.d.depth))

    def reopen(self):
        path = Path(os.environ["FREECAD_USER_HOME"]) / f"extent-{uuid4().hex}.FCStd"
        self.addCleanup(path.unlink, missing_ok=True)
        self.d.host.saveCopy(str(path))
        fresh = Document.open(path)
        self.addCleanup(fresh.close)
        return fresh

    def test_body_stops_and_offset_replay(self):
        lower = self.make("block", x=-5, y=-5, z=-9, length=10, width=10, height=3)
        upper = self.make("block", x=-5, y=-5, z=7, length=10, width=10, height=3)
        profile = self.make("sketch", elements=[circle(2)])
        out = self.make("extrude", section=profile, start_limit="Offset from Selected",
                        start_ref=lower, start_offset=1, limit="Offset from Selected",
                        end_plane=upper, limit_offset="-2 mm")
        self.assertAlmostEqual(self.shape(out).Volume, 40*pi)
        self.assertTrue({lower, upper, profile} <= set(self.d.active.parents[out]))
        self.assertTrue({lower, upper} <= set(self.d.active.outputs))
        self.reject(out, end_plane=lower)
        self.reject(out, limit="Until Extended")
        reopened = self.reopen()
        reopened.revise(upper, z=10)
        self.assertAlmostEqual(reopened.active.shapes[out].Volume, 52*pi)
        reopened.undo()
        self.assertAlmostEqual(reopened.active.shapes[out].Volume, 40*pi)

    def test_independent_limit_set_and_boolean_target(self):
        receiver = self.make("block", x=-6, y=-6, z=0, length=12, width=12, height=10)
        stop = self.make("block", x=-5, y=-5, z=4, length=10, width=10, height=2)
        c = self.make("curve_circle", radius=2)
        out = self.make("extrude", section=c, boolean="Subtract", target=receiver,
                        tools=[stop], limit="Until Next")
        self.assertAlmostEqual(self.shape(out).Volume, 1440-16*pi)
        self.assertIn(stop, self.d.active.outputs)
        self.assertNotIn(receiver, self.d.active.outputs)
        self.d.revise(stop, z=6)
        self.assertAlmostEqual(self.shape(out).Volume, 1440-24*pi)
        self.d.revise(out, limit="Through All", start_limit="Value", boolean="New")
        self.assertAlmostEqual(bounds(self.shape(out)).ZMax, 8.0001)
        self.reject(out, tools=[stop, stop])

    def test_inclined_whole_body_and_partial_obstruction(self):
        angle = self.d.add("plane", "Slope", mode="angle", plane="ABS.XY", axis="ABS.X", angle=30)
        path = self.make("sketch", plane=angle, elements=[rectangle(-8, -9, 16, 18)])
        slab = self.make("extrude", section=path, start=5, end=7)
        obstruction = self.make("block", x=0, y=-1, z=1, length=3, width=2, height=1)
        c = self.make("sketch", elements=[rectangle()])
        out = self.make("extrude", section=c, limit="Until Selected", end_plane=slab)
        self.assertAlmostEqual(self.shape(out).Volume, 24*5/cos(radians(30)))
        self.d.revise(out, limit="Until Next", tools=[slab], end_plane="")
        self.assertAlmostEqual(self.shape(out).Volume, 24*5/cos(radians(30)))
        self.reject(out, tools=[slab, obstruction])
        self.d.edit(angle, angle=20)
        self.assertAlmostEqual(self.shape(out).Volume, 24*5/cos(radians(20)))

    def test_bounded_radial_face_selects_far_half_plane_or_rejects(self):
        body = self.make("block", x=-2, y=-10, z=-1, length=2, width=9, height=6)
        ref = next(body+"."+tag for tag, f, _ in all_planes(self.shape(body)) if f.z[0] > .99)
        path = self.make("sketch", plane="ABS.ZX", elements=[rectangle(0, 3, 4, 2)])
        out = self.make("revolve", section=path, axis="ABS.Z", limit="Until Selected",
                        end_plane=ref, bounded_limits=True)
        self.assertAlmostEqual(self.shape(out).Volume, 48*pi)
        self.d.revise(out, reverse=True, end_plane=body)
        self.assertAlmostEqual(self.shape(out).Volume, 16*pi)
        self.d.revise(out, output="Sheet")
        self.assertAlmostEqual(self.shape(out).Area, 24*pi)
        self.reject(body, y=-4, width=2)
        self.d.revise(out, end_plane=ref, reverse=False, output="Solid", bounded_limits=False)
        self.assertAlmostEqual(self.shape(out).Volume, 16*pi)  # historical plane-only sense

    def test_axis_point_and_signed_offsets(self):
        point = self.d.add("point", "Pivot", xyz=(1, 0, 0))
        line = self.make("sketch", plane="ABS.ZX",
                         elements=[dict(type="line", x=0, y=5, x2=4, y2=5)])
        out = self.make("revolve", section=line, axis="ABS.Z", origin=point, end=180,
                        offset_mode="Two-Sided", first_offset=2, second_offset=0)
        self.assertAlmostEqual(self.shape(out).Volume, 40*pi)
        self.d.revise(out, reverse_section=True)
        self.assertAlmostEqual(self.shape(out).Volume, 24*pi)
        self.d.edit(point, xyz=(2, 0, 0))
        self.assertAlmostEqual(self.shape(out).Volume, 16*pi)
        self.reject(out, second_offset=2)
        self.reject(out, output="Sheet")

    def test_per_side_symmetric_and_signed_single_wall(self):
        c = self.make("curve_circle", radius=5)
        out = self.make("extrude", section=c, end=3, offset_mode="Single-Sided", second_offset=-1)
        self.assertAlmostEqual(self.shape(out).Volume, 27*pi)
        self.d.revise(out, reverse_section=True)
        self.assertAlmostEqual(self.shape(out).Volume, 33*pi)
        self.d.revise(out, offset_mode="Symmetric per side", second_offset=1)
        self.assertAlmostEqual(self.shape(out).Volume, 60*pi)
        self.d.revise(out, offset_mode="Symmetric", thickness=1)
        self.assertAlmostEqual(self.shape(out).Volume, 30*pi)
        self.reject(out, offset_mode="Single-Sided", second_offset=0)

    def test_per_chain_angles_draft_and_native_rebuild(self):
        self.d.parameter("Tilt", "angle", "10 deg")
        c = self.make("sketch", elements=[rectangle()])
        out = self.make("extrude", section=c, end=5, angle_option="Multiple",
                        draft_sense="Inward", chain_angles=[["Tilt"], [0], [0], [0]])
        shift = 5*tan(radians(10))
        self.assertAlmostEqual(self.shape(out).Volume, 30*(4-shift/2))
        top = next(f for f in self.shape(out).Faces if f.normalAt(0, 0).z > .999)
        self.assertAlmostEqual(bounds(top).XMax, 2-shift)
        self.assertAlmostEqual(bounds(top).XMin, -2)
        self.reject(out, chain_angles=[[5]])
        self.reject(out, draft_from="Start")
        self.reject(out, chain_angles=[[70], [0], [0], [0]])
        self.d.revise(out, start=-2, draft_from="Independent",
                      chain_angles=[["Tilt", 0], [0, 0], [0, 0], [0, 0]])
        self.assertAlmostEqual(self.shape(out).Volume, 48+30*(4-shift/2))
        fresh = self.reopen()
        fresh.parameter("Tilt", "angle", "0 deg")
        self.assertAlmostEqual(fresh.active.shapes[out].Volume, 168)

    def test_kernel_step_reimport_of_taper_and_signed_revolution(self):
        rect = self.make("sketch", elements=[rectangle()])
        taper = self.make("extrude", section=rect, end=4, angle_option="Multiple",
                          draft_sense="Inward", chain_angles=[[5], [0], [0], [0]])
        section = self.make("sketch", plane="ABS.ZX",
                            elements=[dict(type="line", x=0, y=5, x2=4, y2=5)])
        turn = self.make("revolve", section=section, axis="ABS.Z", end=-180,
                         offset_mode="Two-Sided", first_offset=2, second_offset=0)
        for uid, volume in ((taper, 24*(4-2*tan(radians(5)))), (turn, 48*pi)):
            path = Path(os.environ["FREECAD_USER_HOME"]) / f"extent-{uuid4().hex}.step"
            self.addCleanup(path.unlink, missing_ok=True)
            self.shape(uid).exportStep(str(path))
            result = Part.read(str(path))
            self.assertTrue(result.isValid())
            self.assertEqual(len(result.Solids), 1)
            self.assertAlmostEqual(result.Volume, volume, places=5)

    def test_inward_cone_and_old_sign(self):
        c = self.make("curve_circle", radius=5)
        out = self.make("extrude", section=c, end=4, draft_angle=10)
        delta = 4*tan(radians(10))
        self.assertAlmostEqual(self.shape(out).Volume, cone_volume(5, 5+delta, 4))
        self.d.revise(out, draft_sense="Inward")
        self.assertAlmostEqual(self.shape(out).Volume, cone_volume(5, 5-delta, 4))
        self.d.revise(out, start=-2, draft_from="Matched ends", match_reference="Start")
        self.assertAlmostEqual(self.shape(out).Volume, cone_volume(5, 5-delta/2, 6))
        self.d.revise(out, match_reference="Positive")
        self.assertAlmostEqual(self.shape(out).Volume, cone_volume(5, 5-delta, 6))

    def test_revolved_open_line_extends_to_target_on_either_side(self):
        stock = self.make("cylinder", diameter=16, height=10)
        line = self.make("sketch", plane="ABS.ZX",
                         elements=[dict(type="line", x=3, y=5, x2=6, y2=5)])
        out = self.make("revolve", section=line, target=stock, axis="ABS.Z",
                        closure="Inside radius", boolean="Subtract")
        self.assertAlmostEqual(self.shape(out).Volume, 390*pi)
        self.d.revise(out, closure="Outside radius")
        self.assertAlmostEqual(self.shape(out).Volume, 250*pi)
        self.d.revise(stock, height=12)
        self.assertAlmostEqual(self.shape(out).Volume, 300*pi)
        self.reject(out, boolean="New")

    def test_opt_in_distance_gap_and_boolean(self):
        receiver = self.make("block", x=0, y=0, z=0, length=10, width=10, height=6)
        c = self.make("sketch", elements=[dict(type="polyline", closed=False,
                      points=[[1, 1], [5, 1], [5, 4], [1, 4], [1, 1.005]])])
        out = self.make("extrude", section=c, tolerance=".01 mm", end=3)
        self.assertAlmostEqual(self.shape(out).Volume, 36)
        self.assertFalse(self.shape(c).Wires[0].isClosed())
        self.reject(out, tolerance=.001)
        self.reject(out, tolerance=0)
        self.reject(out, tolerance="2 deg")
        self.d.revise(out, boolean="Subtract", target=receiver)
        self.assertAlmostEqual(self.shape(out).Volume, 564)
        self.d.revise(out, boolean="Intersect")
        self.assertAlmostEqual(self.shape(out).Volume, 36)
