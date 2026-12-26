"""Plane, axis, signed angular and positional constraints measured at solved poses."""

from math import cos, pi, radians, sin
from assembly import actions as a
from assembly.constraints import relations
from assembly import review
from core.frames import ABS, Frame, dot
from core.organize import modify, remove
from verification.actions import record, roundtrip, undo_redo
from .trial import Trial


def pin_set(d):
    base = d.commit(a.add_component(d, "Carrier", fixed=True))
    d.make_work_part(base)
    stock = d.create("block", "Plate", x=-36, y=-12, length=72, width=24, height=8)
    port = d.create("hole", "Near", target=stock, x=-24, y=0, diameter=8)
    twin = d.create("mirror", "Far", target=port, base=stock, plane="ABS.YZ")
    d.make_work_part("")
    pin = d.commit(a.add_component(d, "Spindle", frame=Frame((-15, 3, 14))))
    d.make_work_part(pin)
    profile = d.create(
        "sketch",
        "Section",
        plane="ABS.ZX",
        elements=[
            dict(
                type="polyline",
                points=[[-8, 0], [-8, 4], [0, 4], [0, 6], [3, 6], [3, 0]],
                closed=True,
            )
        ],
    )
    d.create("revolve", "Shouldered spindle", axis="ABS.Z", section=profile)
    d.make_work_part("")
    return base, pin, port + ".Axis", twin + ".Axis", stock + ".Top"


class Mates(Trial):
    def test_unfixing(self):
        d = self.d
        plate = self.stock("Plate", (3, 5, 7))
        before = d.state()
        d.commit(a.fix(d, plate))
        locked = d.active.freedom[plate]
        undo_redo(d, before)
        self.check(
            "A006",
            "Fix a plate at (3, 5, 7) mm, then release its placement.",
            lambda: a.fix(d, plate, False),
            lambda r, k: [locked, r.active.freedom[plate], r.active.poses[plate].o],
            [0, 6, [3, 5, 7]],
            lambda: a.move(d, plate, ABS),
            "A translation of the grounded plate failed.",
            error="fixed",
        )

    def test_shoulder_location_lock_and_mirror(self):
        d = self.d
        plate, pin, left, right, top = pin_set(d)

        def axis(**settings):
            return a.constrain(
                d, "Coaxial", pin, plate, "ABS.Z", left, name="Centerline", **settings
            )

        def solved(r, k):
            return [r.active.poses[pin].o, r.active.freedom[pin]]

        align = self.check(
            "A012",
            "Locate the spindle axis in the bore at X = −24 mm while retaining axial travel and spin.",
            axis,
            solved,
            [[-24, 0, 14], 2],
            lambda: a.constrain(d, "Coaxial", pin, plate, remote="missing.Axis"),
            "An unavailable bore axis was rejected before solving.",
        )
        seat = self.check(
            "A008",
            "Seat the spindle shoulder on the 8 mm plate while retaining spin.",
            lambda: a.constrain(d, "Touch", pin, plate, "ABS.XY", top, name="Seat"),
            solved,
            [[-24, 0, 8], 1],
            lambda: a.move(d, pin, Frame((-12, 0, 8))),
            "A lateral move off the bore axis was rejected.",
            error="blocked",
        )
        before = d.state()
        d.commit(axis(uid=align, lock=True))
        locked = d.active.freedom[pin]
        undo_redo(d, before)
        self.check(
            "A013",
            "Lock the seated spindle rotation and unlock it again.",
            lambda: axis(uid=align, lock=False),
            lambda r, k: [locked, r.active.freedom[pin]],
            [0, 1],
            lambda: a.move(d, pin, ABS.offset((-24, 0, 8), (0, 0, pi / 2))),
            "The locked spindle refused a 90° turn.",
            error="blocked",
        )
        self.check(
            "A031",
            "Reuse the symmetric spindle across YZ, matching the opposite bore axis and original top face.",
            lambda: a.mirror(d, pin, "ABS.YZ", "Right", mapping={align: right, seat: top}),
            lambda r, k: [
                r.active.poses[k].o,
                r.active.freedom[k],
                len(r.model.uses(r.model.owners[pin])),
                r.model.owners[k] == r.model.owners[pin],
            ],
            [[24, 0, 8], 1, 2, True],
            lambda: a.mirror(d, pin, "ABS.YZ", "Incomplete", mapping={seat: top}),
            "The unresolved centerline blocked the mirror until a second bore was selected.",
            error="Centerline",
        )

    def test_orientation_and_reversal(self):
        d = self.d
        uid = self.stock(xyz=(3, 4, 5))

        def aligned(reverse=False, mid=None):
            return a.constrain(
                d, "Align", uid, local="ABS.XY", remote="ABS.XY", reverse=reverse, uid=mid
            )

        m = d.commit(aligned())
        z = d.active.poses[uid].z
        self.check(
            "A009",
            "Align the XY planes and reverse the reference orientation.",
            lambda: aligned(True, m),
            lambda r, k: [z, r.active.poses[uid].z, r.active.poses[uid].o],
            [[0, 0, 1], [0, 0, -1], [3, 4, 0]],
            lambda: aligned(True),
            "Adding the opposite orientation alongside the first constraint conflicted. Editing it succeeded.",
        )
        d.commit(remove(d, m))
        auto = self.check(
            "A007",
            "Infer a planar constraint from opposed normals and flip the proposal.",
            lambda: a.constrain(
                d, "Auto Align", uid, local="ABS.XY", remote="ABS.XY", reverse=True
            ),
            lambda r, k: [
                r.design["root"]["mates"][0]["inferred"],
                r.design["root"]["mates"][0]["opposed"],
                r.active.poses[uid].z,
            ],
            ["Align", True, [0, 0, 1]],
            lambda: a.constrain(d, "Auto Align", uid, local="ABS.XY", remote="ABS.Z"),
            "Mixing a plane and axis failed. Matching two planes offered reversible alignment.",
            error="Auto Align",
        )
        self.assertTrue(auto)

    def test_parallel_and_right_angle(self):
        d = self.d
        uid = self.stock(xyz=(3, 4, 5))
        parallel = d.commit(a.constrain(d, "Parallel", uid, local="ABS.Z", remote="ABS.X"))
        target = Frame(
            (21, 7, -9), *tuple(getattr(d.active.poses[uid], k) for k in ("x", "y", "z"))
        )
        self.check(
            "A010",
            "Keep a shoe normal parallel to X while translating it to (21, 7, −9) mm.",
            lambda: a.move(d, uid, target),
            lambda r, k: [r.active.poses[uid].z, r.active.poses[uid].o, r.active.freedom[uid]],
            [[1, 0, 0], [21, 7, -9], 4],
            lambda: a.move(d, uid, ABS),
            "Turning the normal back to Z was blocked by the parallel relation.",
            error="blocked",
        )
        self.check(
            "A011",
            "Change the parallel relation to 90° between the local Z and parent X axes.",
            lambda: a.constrain(
                d, "Perpendicular", uid, local="ABS.Z", remote="ABS.X", uid=parallel
            ),
            lambda r, k: [dot(r.active.poses[uid].z, (1, 0, 0)), r.active.freedom[uid]],
            [0, 5],
            lambda: a.constrain(d, "Perpendicular", uid, local="ABS.Z", remote="ABS.X"),
            "An additional right-angle constraint contradicted the existing parallel relation.",
        )

    def test_signed_dimensions_diagnostics_and_edits(self):
        d = self.d
        uid = self.stock()

        def spacing(value, name="Stop", key=None):
            return a.constrain(
                d,
                "Distance",
                uid,
                local="ABS.XY",
                remote="ABS.XY",
                distance=value,
                name=name,
                uid=key,
            )

        mid = d.commit(spacing(3))
        self.check(
            "A014",
            "Change an XY spacing from +3 to −7 mm.",
            lambda: spacing("-7 mm", key=mid),
            lambda r, k: [r.active.poses[uid].o[2], r.active.freedom[uid]],
            [-7, 3],
            lambda: spacing("-7 mm", "Contradiction"),
            "A second, contrary spacing failed without moving the shoe.",
            error="Contradiction",
        )
        other = self.check(
            "A100",
            "Diagnose a conflicting lift and identify a redundant duplicate of Stop.",
            lambda: spacing(-7, "Duplicate"),
            lambda r, k: [r.active.poses[uid].o[2], r.active.diagnostics[uid]],
            [-7, ["Redundant relation Duplicate"]],
            lambda: spacing(1, "Lift"),
            "The conflict named both Stop and Lift. The last solved height was retained.",
            error="Stop.*Lift",
        )
        d.commit(remove(d, other))
        self.reject(lambda: spacing("7 deg", key=mid))
        freedoms = []
        for cmd in (
            lambda: spacing(8, key=mid),
            lambda: modify(d, mid, suppressed=True),
            lambda: modify(d, mid, suppressed=False),
            lambda: remove(d, mid),
        ):
            before = d.state()
            d.commit(cmd())
            undo_redo(d, before)
            freedoms.append(d.active.freedom[uid])
        roundtrip(d, lambda r: self.assertEqual(r.active.freedom[uid], 6))
        record(
            "A021",
            "Edit the offset to 8 mm, suppress, resume and delete it.",
            [[3, 6, 3, 6], 8, 0],
            [freedoms, d.active.poses[uid].o[2], len(d.design["root"]["mates"])],
            "An angular input for a length was rejected before the edit.",
            "Undid and redid each of the four relation transactions.",
            "The unconstrained pose reopened with six free motions and no stale relation.",
        )

    def test_signed_quadrant(self):
        d = self.d
        uid = self.stock()

        def turn(value, mid=None, about="ABS.Z"):
            return a.constrain(
                d, "Angle", uid, local="ABS.X", remote="ABS.X", about=about, angle=value, uid=mid
            )

        mid = d.commit(turn(179))
        x = d.active.poses[uid].x
        self.check(
            "A015",
            "Rotate local X about Z through the 180° boundary, from 179° to 181°.",
            lambda: turn(181, mid),
            lambda r, k: [x, r.active.poses[uid].x],
            [[cos(radians(n)), sin(radians(n)), 0] for n in (179, 181)],
            lambda: turn(181, mid, "ABS.X"),
            "A reference parallel to the turn axis has no usable projection and was rejected.",
        )

    def test_center_and_remember(self):
        d = self.d
        rail = self.add("Rail", fixed=True)
        d.make_work_part(rail)
        rail_id = d.create("block", "Span", length=80, width=15, height=3)
        d.make_work_part("")
        left, right = self.pair()
        pad = d.design[d.model.owners[left]]["features"][0]["id"]

        def center(side):
            return a.constrain(
                d,
                "Center",
                left,
                rail,
                pad + ".Right",
                rail_id + ".Right",
                local2=pad + ".Left",
                remote2=rail_id + side,
            )

        self.reject(lambda: center(".Top"), "parallel")
        before = d.state()
        mid = d.commit(center(".Left"))
        undo_redo(d, before)
        x = d.active.poses[left].o[0]
        d.make_work_part(rail)
        before = d.state()
        d.revise(rail_id, length=100)
        undo_redo(d, before)
        d.make_work_part("")
        roundtrip(d, lambda r: self.assertAlmostEqual(r.active.poses[left].o[0], 44))
        record(
            "A017",
            "Center the 12 mm shoe in a span growing from 80 to 100 mm.",
            [34, 44],
            [x, d.active.poses[left].o[0]],
            "Nonparallel rail boundaries were rejected.",
            "Undid and redid the Center constraint and subsequent width change.",
            "The shoe origin reopened at 44 mm.",
        )
        self.check(
            "A027",
            "Reuse the two-sided centering relation on another instance of the shoe.",
            lambda: a.reuse_constraints(d, left, right, {mid: {}}),
            lambda r, k: [
                r.active.poses[right].o[0],
                len(r.design["root"]["mates"]),
                r.design["root"]["mates"][-1]["moving"] == right,
            ],
            [44, 2, True],
            lambda: a.reuse_constraints(d, left, right, {mid: dict(remote2="missing.Left")}),
            "A missing second rail face blocked reuse until the original matching pair was retained.",
        )

    def test_bond_and_group_copy(self):
        d = self.d
        left, right = self.pair()
        d.commit(a.constrain(d, "Bond", right, left))
        self.check(
            "A016",
            "Translate the bonded lead to (15, 0, 0) mm and rotate 90° about Z.",
            lambda: a.move(d, left, ABS.offset((15, 0, 0), (0, 0, pi / 2))),
            lambda r, k: [r.active.poses[right].o, r.active.poses[right].x],
            [[15, 20, 0], [0, 1, 0]],
            lambda: a.move(d, right, ABS),
            "The follower could not move independently.",
            error="blocked",
        )
        before = d.state()
        other = d.commit(
            review.move(
                d, left, Frame((0, 18, 0)), duplicate=True, rigid=True, copy_mode="Internal mates"
            )[0]
        )
        undo_redo(d, before)
        follower = d.design["root"]["mates"][-1]["moving"]
        first = d.active.poses[follower].o
        self.check(
            "A102",
            "Copy the bonded group to (0, 18, 0) mm and move the copied lead independently.",
            lambda: a.move(d, other, Frame((11, 18, 2))),
            lambda r, k: [
                first,
                r.active.poses[follower].o,
                r.active.poses[right].o,
                len(r.model.occurrences),
            ],
            [[20, 18, 0], [31, 18, 2], [15, 20, 0], 4],
            lambda: a.move(d, follower, ABS),
            "The copied follower remained constrained to its own lead.",
            error="blocked",
        )

    def test_csys_match_across_parent(self):
        d = self.d
        parent = d.commit(a.add_component(d, "Frame", frame=ABS.offset((25, 5, 2), (0, 0, pi / 2))))
        d.make_work_part(parent)
        dest = d.add("csys", "Mount", offset=(8, 5, -1), angles=(0, 0, 90))
        part = self.stock()
        path = parent + "/" + part
        d.make_work_part(path)
        handle = d.add("csys", "Origin", offset=(2, 1, 0))
        d.make_work_part(parent)
        self.check(
            "A101",
            "Match a local grip at (2, 1, 0) mm to a quarter-turn mounting frame inside a rotated parent.",
            lambda: a.move(d, part, relations.match(d, part, handle, "", dest)),
            lambda r, k: [
                r.model.at(path).frames[handle].o,
                r.active.poses[part].o,
                r.model.world[path].o,
                r.model.world[path].x,
            ],
            [[2, 1, 0], [9, 3, -1], [22, 14, 1], [-1, 0, 0]],
            lambda: relations.match(d, part, handle, part, handle),
            "Matching the part to itself was rejected.",
        )
