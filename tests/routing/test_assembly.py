"""Associative ports across occurrences, shared edits, native and STEP."""

from math import dist, pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from assembly import actions
from core.frames import ABS, Frame
from core.model import Document
from core.organize import remove
from routing import commands, report


class AssemblyRouting(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def test_rotated_shared_port_follows_parameter_without_double_transform(self):
        d = self.d
        d.parameter("Reach", "length", 120)
        assembly = d.commit(
            actions.add_component(d, "Module", frame=ABS.offset((100, 30, 8), (0, 0, pi / 2)))
        )
        d.make_work_part(assembly)
        socket = d.commit(actions.add_component(d, "Outlet", frame=Frame((8, 0, 0))))
        src = assembly + "/" + socket
        d.make_work_part(src)
        center = d.add(
            "csys", "Port", mode="directions", origin=("Reach", 0, 0), x=(1, 0, 0), xy=(0, 1, 0)
        )
        d.create("cylinder", "Socket", x="Reach", y=0, z=-5, diameter=20, height=5)
        d.make_work_part(assembly)
        tube = d.commit(actions.add_component(d, "Line", frame=Frame((5, 0, 0))))
        receiver = assembly + "/" + tube
        d.make_work_part(receiver)
        ref = commands.external(d, src, center)
        self.assertAlmostEqual(commands.frame_at(d, ref).o[0], 123)
        uid = d.commit(commands.plan(d, "tube_route", "Feed", dict(end_ref=ref)))
        self.assertAlmostEqual(d.active.shapes[uid].BoundBox.XLength, 123)
        helper = d.design[d.target]["features"][0]
        self.assertEqual(helper["args"]["context"]["base"], d.model.owners[assembly])
        d.make_work_part("")
        second = d.commit(
            actions.add_component(d, "Module", d.model.owners[assembly], frame=Frame((30, 0, 7)))
        )
        d.parameter("Reach", "length", 145)
        runs = list(report.collect(d))
        self.assertEqual(len(runs), 2)
        self.assertEqual(set(r.path for r in runs), {receiver, second + "/" + tube})
        self.assertTrue(all("Outlet" in r.end and "Port" in r.end for r in runs))
        self.assertEqual([r.route.length for r in runs], [148, 148])
        for run in runs:
            endpoint = d.model.world[run.path].point(run.route.path[-1].end)
            other = run.path.rpartition("/")[0] + "/" + socket
            self.assertLess(dist(endpoint, d.model.world[other].point((145, 0, 0))), 1e-7)
        with TemporaryDirectory() as folder:
            native = Path(folder, "Assembly.FCStd")
            d.save(native)
            fresh = Document.open(native)
            self.addCleanup(fresh.close)
            fresh.make_work_part(second + "/" + tube)
            self.assertEqual(
                commands.edit_args(fresh, fresh.design[fresh.target]["features"][-1])["end_ref"],
                second + "/" + socket + "@" + center,
            )
            step = native.with_suffix(".step")
            fresh.export_step(step)
            imported, _ = Document.from_step(step)
            self.addCleanup(imported.close)
            items = [i for i in imported.model.scene() if i["shape"].Solids]
            self.assertEqual(len(items), 4)
            self.assertAlmostEqual(
                sum(i["shape"].Volume for i in items),
                2 * pi * ((6**2 - 4.5**2) * 148 + 500),
                places=3,
            )

    def test_automatic_port_cleanup_and_user_of_generated_anchor(self):
        d = self.d
        a = d.commit(actions.add_component(d, "Connector", frame=Frame((85, 0, 0))))
        uid = d.commit(commands.plan(d, "tube_route", "Line", dict(end_ref=a + "@ABS")))
        old = d.state()
        helper = d.active.parents[uid][0]
        d.commit(remove(d, uid))
        self.assertNotIn(helper, d.active.frames)
        self.assertFalse(d.design[d.target]["features"])
        d.undo()
        self.assertEqual(d.state(), old)
        second = d.commit(
            commands.plan(d, "tube_route", "Other", dict(end_ref=helper, start=[85, 80, 0]))
        )
        d.commit(remove(d, uid))
        self.assertIn(helper, d.active.frames)
        self.assertNotIn("route_owner", d.design[d.target]["features"][0])
        self.assertEqual(d.active.parents[second], [helper])
        d.commit(actions.move(d, a, Frame((85, 0, 12))))
        self.assertAlmostEqual(next(report.collect(d)).route.length, dist((85, 80, 0), (85, 0, 12)))

    def test_waypoint_reference_lead_and_invalid_change_preserve_shape(self):
        d = self.d
        waypoint = d.add("point", "Corner", xyz=(60, 0, 40))
        args = dict(start=[0, 0, 0], lead_in=40, via=[waypoint], end=[60, 60, 40], radius=10)
        key = d.commit(commands.plan(d, "tube_route", "Service", args))
        self.assertIn(waypoint, d.active.parents[key])
        run = next(report.collect(d)).route
        self.assertEqual(run.path[0].tangent, (0, 0, 1))
        self.assertAlmostEqual(run.path[0].length, 30)
        self.assertAlmostEqual(run.length, 120 + 10 * pi)
        self.assertEqual([round(abs(r[-1])) for r in report.bends(run) if r[0] == "Bend"], [0, 90])
        old = d.state(), d.depth
        with self.assertRaises(ValueError):
            d.edit(waypoint, xyz=(1, 0, 40))
        self.assertEqual((d.state(), d.depth), old)
        d.edit(waypoint, xyz=(65, 0, 40))
        self.assertNotAlmostEqual(run.length, next(report.collect(d)).route.length)
