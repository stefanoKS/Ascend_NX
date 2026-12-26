"""Native Hinge transactions and independent DH pose checks, without CAD assets."""

import json
import os
from math import cos, dist, radians, sin
from pathlib import Path
from unittest import TestCase
from uuid import uuid4

import numpy as np

from assembly import actions, motion
from assembly.kinematics.tool_ik import inspect_chain, solve_tip
from core.frames import ABS, Frame
from core.model import Document
from core.rigid import compose, inverse, pose


# Nominal UR10e standard DH parameters (mm, degrees), a fixture only.
_A = (0, -612.7, -571.55, 0, 0, 0)
_D = (180.7, 0, 0, 174.15, 119.85, 116.55)
_ALPHA = (90, 0, 0, 90, -90, 0)
_HOME = (15, -65, 90, -55, 40, 20)
_LIMITS = tuple((-v, v) for v in (360, 360, 180, 360, 360, 360))
_TOOL = ABS.offset((25, -9, 85), (.2, -.3, .4))


def _link_poses(angles):
    # Direct product of DH matrices, independent of the mate and IK solvers.
    out = np.eye(4)
    for q, a, d, alpha in zip(angles, _A, _D, _ALPHA, strict=True):
        c, s = cos(radians(q)), sin(radians(q))
        ca, sa = cos(radians(alpha)), sin(radians(alpha))
        out = out @ ((c, -s * ca, s * sa, a * c),
                     (s, c * ca, -c * sa, a * s),
                     (0, sa, ca, d), (0, 0, 0, 1))
        dh = Frame(*(tuple(out[:3, i].tolist()) for i in (3, 0, 1, 2)))
        # The native link ABS sits on this joint. Its outgoing CSYS
        # supplies the final translation and twist in the DH matrix.
        yield dh.offset((-a, 0, 0), (-radians(alpha), 0, 0))


def _forward(angles, tool=ABS):
    return compose(tuple(_link_poses(angles))[-1], tool)


def _link(doc, parent, angle=0, limits=(-360, 360), **options):
    child = doc.commit(actions.add_component(doc, f"Link {len(doc.active.poses)}"))
    driver = dict(kind="Driver", value=angle, minimum=limits[0], maximum=limits[1])
    joint = doc.commit(actions.constrain(doc, "Hinge", child, parent, motion=driver, **options))
    return child, joint


def _axis(doc, cid, length, twist=0):
    work = doc.work
    doc.make_work_part(f"{work}/{cid}" if work else cid)
    try:
        return doc.add("csys", "Next axis", offset=(length, 0, 0), angles=(twist, 0, 0)) + ".Z"
    finally:
        doc.make_work_part(work)


def _arm(doc, angles=_HOME):
    tip = doc.commit(actions.add_component(doc, "Base", fixed=True))
    joints = []
    for i, angle in enumerate(angles):
        remote = "ABS.Z" if not i else _axis(doc, tip, _A[i - 1], _ALPHA[i - 1])
        tip, mid = _link(doc, tip, angle, _LIMITS[i], remote=remote, distance=_D[i])
        joints.append(mid)
    return tip, tuple(joints)


def _product_arm(doc, base, datum_tip):
    """Give each link an arbitrary product ABS, preserving the same DH chain."""
    parent = doc.commit(actions.add_component(doc, "Base", fixed=True, frame=base))
    remote = "ABS.Z"
    axes = {}
    for i, angle in enumerate(_HOME):
        child = doc.commit(actions.add_component(doc, f"Product {i + 1}"))
        doc.make_work_part(child)
        local, axes[child] = "ABS", ABS
        if i < 5 or datum_tip:
            offset = (42 + 13 * i, -87 + 5 * i, 19 - 93 * i)
            tilt = (31 - 12 * i, 18 + 16 * i, -110 + 47 * i)
            local = doc.add("csys", "Moving axis", offset=offset, angles=tilt)
            axes[child] = ABS.offset(offset, tuple(map(radians, tilt)))
        if i < 5:
            outgoing = doc.add("csys", "Next axis", parent=local,
                               offset=(_A[i], 0, 0), angles=(_ALPHA[i], 0, 0))
        doc.make_work_part("")
        low, high = _LIMITS[i]
        driver = dict(kind="Driver", value=angle, minimum=low, maximum=high)
        doc.commit(actions.constrain(doc, "Hinge", child, parent, local=local + ".Z",
                                     remote=remote, distance=_D[i], motion=driver))
        parent = child
        if i < 5:
            remote = outgoing + ".Z"
    return parent, axes


def _state(doc):
    return doc.state(), doc.depth, doc.revision, doc.work


class ToolIKTests(TestCase):
    def document(self, units="mm"):
        doc = Document(units)
        self.addCleanup(doc.close)
        return doc

    def reopen(self, doc):
        path = Path(os.environ["FREECAD_USER_HOME"]) / f"ik-{uuid4().hex}.FCStd"
        self.addCleanup(path.unlink, missing_ok=True)
        doc.host.saveCopy(str(path))
        doc.close()
        restored = Document.open(path)
        self.addCleanup(restored.close)
        return restored

    def assertPose(self, actual, expected):
        for attr in ("o", "x", "y", "z"):
            self.assertLess(dist(getattr(actual, attr), getattr(expected, attr)), 1e-7)

    def assertLinks(self, doc, model, angles):
        poses = model.parts[doc.target].poses
        for mate, expected in zip(doc.design[doc.target]["mates"], _link_poses(angles), strict=True):
            self.assertPose(poses[mate["moving"]], expected)

    def test_native_product_frames_with_abs_tip(self):
        self.check_product_frames(datum_tip=False, tool=ABS)

    def test_native_product_frames_with_datum_tip_and_offset_tool(self):
        self.check_product_frames(datum_tip=True, tool=_TOOL)

    def check_product_frames(self, datum_tip, tool):
        doc = self.document()
        base = ABS.offset((915, -231, 73), (-.47, .62, 1.15))
        tip, axes = _product_arm(doc, base, datum_tip)
        before = _state(doc)
        datums = doc.nodes
        work = doc.target
        tcp = compose(inverse(axes[tip]), tool)

        def goal(angles):
            return compose(base, _forward(angles, tcp))

        def check(model, angles):
            poses = model.parts[work].poses
            for (cid, axis), joint in zip(axes.items(), _link_poses(angles), strict=True):
                self.assertPose(compose(poses[cid], axis), compose(base, joint))

        check(doc.model, _HOME)
        chain = inspect_chain(doc, tip, tool)
        self.assertEqual(chain.angles, _HOME)
        self.assertPose(chain.current, goal(_HOME))
        target = goal((23, -78, 94, -41, 48, 10))
        point = solve_tip(doc, tip, Frame(target.o), tool=tool, position_only=True)
        self.assertLessEqual(dist(point.actual.o, target.o), .01)
        check(point.plan.model, point.angles)
        result = solve_tip(doc, tip, target, tool=tool)
        self.assertPose(result.actual, target)
        self.assertPose(result.actual, goal(result.angles))
        check(result.plan.model, result.angles)
        self.assertEqual(before, _state(doc))
        doc.commit(result.plan)
        self.assertEqual(doc.nodes, datums)
        check(doc.model, result.angles)
        self.assertPose(inspect_chain(doc, tip, tool).current, target)
        doc.undo()
        self.assertEqual(doc.state(), before[0])
        doc.redo()
        restored = self.reopen(doc)
        self.assertEqual(restored.nodes, datums)
        check(restored.model, result.angles)
        self.assertPose(inspect_chain(restored, tip, tool).current, target)
        self.assertPose(solve_tip(restored, tip, chain.current, tool=tool).actual, chain.current)

    def test_ur10e_preview_commit_undo_and_reopen(self):
        doc = self.document()
        tip, joints = _arm(doc)
        before = _state(doc)
        chain = inspect_chain(doc, tip, _TOOL)
        self.assertEqual((chain.joints, chain.angles, chain.bounds), (joints, _HOME, _LIMITS))
        self.assertPose(chain.current, _forward(_HOME, _TOOL))
        target = _forward((16, -66, 91, -54, 40, 19), _TOOL)
        result = solve_tip(doc, tip, target, tool=_TOOL)
        self.assertLessEqual(result.error_mm, .01)
        self.assertLessEqual(result.error_deg, .001)
        self.assertFalse(result.singular)
        self.assertLess(result.iterations, 12)
        self.assertPose(result.actual, _forward(result.angles, _TOOL))
        self.assertLinks(doc, result.plan.model, result.angles)
        expected = doc.design
        for mate, angle in zip(expected[doc.target]["mates"], result.angles, strict=True):
            mate["motion"]["value"] = angle
        # The native plan retains each solved pose for later mate removal.
        for c in expected[doc.target]["components"]:
            c["pose"] = pose(result.plan.model.parts[doc.target].poses[c["id"]])
        self.assertEqual(json.loads(result.plan.design), expected)
        self.assertEqual(before, _state(doc))
        self.assertEqual(tip, doc.commit(result.plan))
        self.assertEqual(doc.depth, before[1] + 1)
        self.assertPose(inspect_chain(doc, tip, _TOOL).current, result.actual)
        self.assertLinks(doc, doc.model, result.angles)
        doc.undo()
        self.assertEqual(doc.state(), before[0])
        with self.assertRaisesRegex(ValueError, "Stale"):
            doc.commit(result.plan)
        doc.redo()
        restored = self.reopen(doc)
        reopened = inspect_chain(restored, tip, _TOOL)
        self.assertEqual(reopened.joints, joints)
        self.assertEqual(reopened.angles, result.angles)
        self.assertEqual(reopened.bounds, _LIMITS)
        self.assertPose(reopened.current, result.actual)
        self.assertLinks(restored, restored.model, reopened.angles)
        self.assertPose(solve_tip(restored, tip, chain.current, tool=_TOOL).actual, chain.current)

    def test_ur10e_singular_start_wrist_and_alternate_poses(self):
        doc = self.document()
        tip, _ = _arm(doc, (0,) * 6)
        before = _state(doc)
        unchanged = solve_tip(doc, tip, _forward((0,) * 6))
        self.assertTrue(unchanged.singular)
        self.assertEqual(unchanged.iterations, 0)
        doc.commit(unchanged.plan)
        self.assertEqual(before, _state(doc))
        for angles in (_HOME, (165, -72, -23, 83, 0, 122), (-171, 65, 135, -90, 92, -90),
                       (120, -160, 88, -71, 176, 350), (27, -80, 5, 0, -60, 0)):
            with self.subTest(angles=angles):
                result = solve_tip(doc, tip, _forward(angles))
                self.assertLessEqual(result.error_mm, .01)
                self.assertLessEqual(result.error_deg, .001)
                self.assertPose(result.actual, _forward(result.angles))
                self.assertLinks(doc, result.plan.model, result.angles)
                for angle, (low, high) in zip(result.angles, _LIMITS):
                    self.assertLessEqual(low, angle)
                    self.assertLessEqual(angle, high)
        self.assertEqual(before, _state(doc))

    def test_ur10e_small_moves_keep_the_current_turn_and_folded_target_is_bounded(self):
        doc = self.document()
        initial = (-345, -65, 90, -55, -320, -340)
        tip, _ = _arm(doc, initial)
        for delta in np.random.default_rng(103).uniform(-2, 2, (5, 6)):
            target = _forward(_HOME + delta, _TOOL)
            result = solve_tip(doc, tip, target, tool=_TOOL)
            np.testing.assert_allclose(result.angles, initial + delta, rtol=0, atol=1e-6)
            self.assertPose(result.actual, target)
        folded = _forward((131, 45, 180, 80, 0, -126), _TOOL)
        result = solve_tip(doc, tip, folded, tool=_TOOL)
        self.assertLessEqual(result.error_mm, .01)
        self.assertLessEqual(result.error_deg, .001)
        self.assertLinks(doc, result.plan.model, result.angles)
        self.assertTrue(-180 <= result.angles[2] <= 180)

    def test_underactuated_position_only_needs_an_alternate_start(self):
        doc = self.document()
        base = doc.commit(actions.add_component(doc, "Base", fixed=True))
        arm, _ = _link(doc, base, limits=(-90, 90))
        tip, _ = _link(doc, arm, limits=(-135, 135), remote=_axis(doc, arm, 100))
        tool = Frame((100, 0, 0))
        # At full extension the X row of the differential is zero.
        goal = ABS.offset((150, 0, 0), (1, 0, 0))
        before = _state(doc)
        result = solve_tip(doc, tip, goal, tool=tool, position_only=True)
        self.assertLessEqual(result.error_mm, .01)
        self.assertGreater(result.error_deg, 50)
        self.assertFalse(result.singular)
        self.assertLess(dist(result.actual.o, goal.o), .01)
        with self.assertRaises(ValueError):
            solve_tip(doc, tip, goal, tool=tool)
        self.assertEqual(before, _state(doc))

    def test_reversed_joint_in_inch_subassembly_and_exact_limit(self):
        doc = self.document("in")
        work = doc.commit(actions.add_component(doc, "Cell", frame=Frame((1300, 90, 0))))
        doc.make_work_part(work)
        origin = ABS.offset((51, -32, 60), (.3, -.25, 1.4))
        base = doc.commit(actions.add_component(doc, "Base", fixed=True, frame=origin))
        tip, _ = _link(doc, base, -60, (-120, -30), reverse=True, distance=1.5)

        def at(angle):
            return compose(origin.reversed().offset((0, 0, 38.1), (0, 0, radians(angle))), _TOOL)

        self.assertPose(inspect_chain(doc, tip, _TOOL).current, at(-60))
        before = _state(doc)
        for angle in (-120, -30):
            result = solve_tip(doc, tip, at(angle), tool=_TOOL)
            self.assertAlmostEqual(result.angles[0], angle, places=6)
            self.assertTrue(-120 <= result.angles[0] <= -30)
            self.assertPose(result.actual, at(angle))
        with self.assertRaises(ValueError):
            solve_tip(doc, tip, at(15), tool=_TOOL)
        self.assertEqual(before, _state(doc))
        doc.commit(result.plan)
        self.assertEqual(doc.work, work)
        self.assertPose(inspect_chain(doc, tip, _TOOL).current, at(-30))

    def test_signed_turns_and_half_turn_orientation(self):
        doc = self.document()
        base = doc.commit(actions.add_component(doc, "Base", fixed=True))
        tip, mid = _link(doc, base)
        for start, goal, expected in ((350, -5, 355), (-350, 5, -355), (0, 180, 180)):
            doc.commit(motion.drive(doc, mid, value=start, minimum=-360, maximum=360))
            target = ABS.offset((0, 0, 0), (0, 0, radians(goal)))
            result = solve_tip(doc, tip, target)
            angle, = result.angles
            self.assertAlmostEqual(abs(angle) if not start else angle, expected, places=7)
            self.assertPose(result.actual, target)

    def test_invalid_or_unreachable_does_not_edit(self):
        doc = self.document()
        base = doc.commit(actions.add_component(doc, "Base", fixed=True))
        tip, _ = _link(doc, base)
        before = _state(doc)
        for uid, goal, kw in ((tip, Frame((1e6, 1e6, 0)), {}), (base, ABS, {}),
                              ("missing", ABS, {}), (tip, (1, 2, 3), {}),
                              (tip, ABS, {"tool": None}), (tip, ABS, {"position_only": 1})):
            with self.subTest(uid=uid, goal=goal, kw=kw), self.assertRaises(ValueError):
                solve_tip(doc, uid, goal, **kw)
        self.assertEqual(before, _state(doc))

    def test_protect_formulas_missing_limits_and_passive_joints(self):
        doc = self.document()
        base = doc.commit(actions.add_component(doc, "Base", fixed=True))
        tip, mid = _link(doc, base)
        doc.parameter("ArmAngle", "angle", "20 deg")
        for settings in (dict(value="ArmAngle", minimum=-60, maximum=45),
                         dict(value=5, minimum=0, maximum="ArmAngle"),
                         dict(value=5, minimum=-60), dict(value=5, minimum=5, maximum=5),
                         dict(remove=True)):
            doc.commit(motion.drive(doc, mid, **settings))
            before = _state(doc)
            with self.subTest(settings=settings):
                with self.assertRaises(ValueError):
                    inspect_chain(doc, tip)
                with self.assertRaises(ValueError):
                    solve_tip(doc, tip, ABS)
                self.assertEqual(before, _state(doc))

    def test_reject_unsupported_or_inactive_chain(self):
        doc = self.document()
        base = doc.commit(actions.add_component(doc, "Base"))
        arm, first = _link(doc, base)
        with self.assertRaises(ValueError):
            inspect_chain(doc, arm)
        doc.commit(actions.fix(doc, base))
        tip, last = _link(doc, arm)
        with self.assertRaises(ValueError):
            inspect_chain(doc, arm)  # Active downstream joint
        doc.commit(motion.drive(doc, last, "Gear", source=first))
        with self.assertRaises(ValueError):
            inspect_chain(doc, tip)
        design = doc.design
        design[doc.target]["mates"][-1]["suppressed"] = True
        doc.commit(doc.plan_design(design))
        with self.assertRaises(ValueError):
            inspect_chain(doc, tip)
        self.assertEqual(inspect_chain(doc, arm).joints, (first,))
        doc.set_loaded([base], False)
        with self.assertRaises(ValueError):
            inspect_chain(doc, arm)

    def test_position_only_at_six_axis_tool_and_unreachable_inside_radius(self):
        doc = self.document()
        tip, _ = _arm(doc)
        before = _state(doc)
        goal = Frame(_forward((20, -68, 110, -63, 45, 20), _TOOL).o)
        result = solve_tip(doc, tip, goal, tool=_TOOL, position_only=True)
        self.assertLessEqual(dist(result.actual.o, goal.o), .01)
        self.assertGreater(result.error_deg, 1)
        self.assertPose(result.actual, _forward(result.angles, _TOOL))
        # A flange oriented along vertical cannot be placed on the base axis.
        with self.assertRaisesRegex(ValueError, "No solution"):
            solve_tip(doc, tip, Frame((0, 0, _D[0])))
        self.assertEqual(before, _state(doc))

    def test_native_verification_rejects_a_different_solved_pose(self):
        from unittest.mock import patch

        doc = self.document()
        base = doc.commit(actions.add_component(doc, "Base", fixed=True))
        tip, _ = _link(doc, base)
        unchanged = doc.plan_design(doc.design, tip)
        before = _state(doc)
        with patch.object(doc, "plan_design", return_value=unchanged) as stage:
            with self.assertRaisesRegex(ValueError, "Native assembly"):
                solve_tip(doc, tip, ABS.offset((0, 0, 0), (0, 0, .5)))
            stage.assert_called_once()
        self.assertEqual(before, _state(doc))

    def test_reject_non_z_axes_followers_and_placement_dependencies(self):
        doc = self.document()
        base = doc.commit(actions.add_component(doc, "Base", fixed=True))
        for kw in ({"local": "ABS.X"}, {"remote": "ABS.Y"}):
            other, _ = _link(doc, base, **kw)
            with self.assertRaises(ValueError):
                inspect_chain(doc, other)
        tip, mid = _link(doc, base)
        _, follower = _link(doc, base)
        self.assertEqual(inspect_chain(doc, tip).joints, (mid,))
        doc.commit(motion.drive(doc, follower, "Gear", source=mid))
        with self.assertRaises(ValueError):
            inspect_chain(doc, tip)
        doc.undo()
        doc.commit(actions.pattern(doc, tip))
        with self.assertRaises(ValueError):
            inspect_chain(doc, tip)
