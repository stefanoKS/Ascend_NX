"""T00 model checks. Set M0_EVIDENCE=1 for a JSON line of observations per test.

Coordinates below come from the fixture, without using any implementation
helpers. With A at (a,20,5), its quarter turn maps (x,y,z) to (a-y,20+x,5+z).
Tab, camera, selection and visibility checks belong to the Qt integration suite.
"""

import copy
import itertools
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from core.model import Document


O = (0, 0, 0)  # noqa: E741  Origin in the fixture's coordinate notation.
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
NX, NY, NZ = (-1, 0, 0), (0, -1, 0), (0, 0, -1)
A_ORIGIN = (100, 20, 5)
A_BASIS = (Y, NX, Z)
POS_TOL = 1e-6   # mm, Euclidean
DIR_TOL = 1e-9   # per component and determinant


class DatumAcceptance(unittest.TestCase):
    def setUp(self):
        self.start = time.perf_counter()
        self.doc = Document("mm")
        self.addCleanup(self.doc.close)
        self.observations = {}

    def tearDown(self):
        if os.environ.get("M0_EVIDENCE") == "1":
            print(json.dumps(dict(test=self._testMethodName, depth=self.doc.depth,
                                  elapsed_ms=round((time.perf_counter() - self.start) * 1000, 3),
                                  measurements=self.observations)), flush=True)

    def point(self, label, actual, expected):
        self.observations[label] = dict(expected=expected, actual=actual)
        self.assertLessEqual(math.dist(actual, expected), POS_TOL, label)

    def direction(self, label, actual, expected):
        self.observations[label] = dict(expected=expected, actual=actual)
        self.assertEqual(len(actual), 3)
        for value, target in zip(actual, expected):
            self.assertAlmostEqual(value, target, delta=DIR_TOL, msg=label)

    def right_handed(self, label, frame):
        basis = frame.x, frame.y, frame.z
        for axis in basis:
            self.assertAlmostEqual(math.hypot(*axis), 1, delta=DIR_TOL, msg=label)
        for p, q in itertools.combinations(basis, 2):
            self.assertAlmostEqual(sum(u*v for u, v in zip(p, q)), 0, delta=DIR_TOL, msg=label)
        (a, b, c), (d, e, f), (g, h, i) = basis
        det = a*(e*i - f*h) - b*(d*i - f*g) + c*(d*h - e*g)
        self.observations[label + ".det"] = det
        self.assertAlmostEqual(det, 1, delta=DIR_TOL, msg=label)

    def frame(self, label, frame, origin, basis):
        self.point(label + ".O", frame.o, origin)
        for key, expected in zip("xyz", basis):
            self.direction(label + "." + key, getattr(frame, key), expected)
        self.right_handed(label, frame)

    def make_a(self):
        uid = self.doc.add("csys", "A", mode="offset", parent="ABS",
                           offset=A_ORIGIN, angles=(0, 0, 90))
        self.observations["A"] = uid
        return uid

    def fixture(self):
        d = self.doc
        a = self.make_a()
        s = d.add("plane", "Support", mode="offset", plane=a + ".XY", distance=12)
        p = d.add("point", "P", parent=a, xyz=(10, 4, 12))
        m = d.add("point", "Mirror", mode="mirror", source=p, plane=a + ".YZ")
        self.observations.update(support=s, point=p, mirror=m)
        self.assertEqual(len({a, s, p, m}), 4)
        return a, s, p, m

    def test_01_absolute_and_named_subreferences(self):
        d = self.doc
        self.frame("ABS", d.ref("ABS"), O, (X, Y, Z))
        a = self.make_a()
        self.frame(a, d.ref(a), A_ORIGIN, A_BASIS)
        self.point("origin", d.ref(a + ".O").o, A_ORIGIN)
        for suffix, axis in zip((".X", ".Y", ".Z"), A_BASIS):
            self.direction(a + suffix, d.ref(a + suffix).z, axis)
        for suffix, basis in [(".XY", A_BASIS), (".YZ", (NX, Z, Y)), (".ZX", (Z, Y, NX))]:
            self.frame(a + suffix, d.ref(a + suffix), A_ORIGIN, basis)

    def test_02_points_and_vectors_both_ways(self):
        a = self.doc.ref(self.make_a())
        self.point("absolute", a.point((10, 4, 2)), (96, 30, 7))
        self.point("local", a.local_point((96, 30, 7)), (10, 4, 2))
        self.direction("absolute vector", a.vector(X), Y)
        self.direction("local vector", a.local_vector(Y), X)
        self.direction("scaled vector", a.vector((10, 4, 2)), (-4, 10, 2))
        self.direction("inverse vector", a.local_vector((-4, 10, 2)), (10, 4, 2))

    def test_02_parent_relative_fixed_xyz_order(self):
        # Fixed X, then Y, then Z rotate the axes into -Z, -Y, -X in A.
        b = self.doc.add("csys", "B", mode="offset", parent=self.make_a(),
                         offset=(1, 2, 3), angles=(90, 90, -90))
        self.frame(b, self.doc.ref(b), (98, 21, 8), (NZ, X, NY))
        self.point("nested", self.doc.ref(b).point((3, 4, 5)), (102, 16, 5))

    def test_03_plane_and_reflection(self):
        a, s, p, m = self.fixture()
        d = self.doc
        self.frame(s, d.ref(s), (100, 20, 17), A_BASIS)
        self.point(p, d.ref(p).o, (96, 30, 17))
        self.point(m, d.ref(m).o, (96, 10, 17))
        self.direction("mirror normal", d.ref(a + ".YZ").z, Y)

    def test_04_wcs_and_snapshot(self):
        a, s, p, m = self.fixture()
        d = self.doc
        d.align(a)
        copy = d.add("csys", "Snapshot", mode="snapshot")
        self.frame("aligned", d.wcs, A_ORIGIN, A_BASIS)
        self.point("aligned readout", d.coords(p, "WCS"), (10, 4, 12))
        d.move_wcs((3, 4, 5), (90, 0, 0))
        self.frame("moved", d.wcs, (96, 23, 10), (Y, Z, X))
        self.point("moved readout", d.coords(p, "WCS"), (7, 7, 0))
        self.point("datum readout", d.coords(p, a), (10, 4, 12))
        self.point("absolute readout", d.coords(p, "ABS"), (96, 30, 17))
        for state in ("moved", "reset"):
            if state == "reset":
                d.reset_wcs()
                self.frame("reset", d.wcs, O, (X, Y, Z))
                self.point("reset readout", d.coords(p, "WCS"), (96, 30, 17))
            self.frame(state + " ABS", d.ref("ABS"), O, (X, Y, Z))
            self.frame(state + a, d.ref(a), A_ORIGIN, A_BASIS)
            self.frame(state + copy, d.ref(copy), A_ORIGIN, A_BASIS)
            self.frame(state + s, d.ref(s), (100, 20, 17), A_BASIS)
            self.point(state + p, d.ref(p).o, (96, 30, 17))
            self.point(state + m, d.ref(m).o, (96, 10, 17))

    def test_05_associative_edit_undo_redo(self):
        a, s, p, m = self.fixture()
        d = self.doc
        d.align(a)
        copy = d.add("csys", "Snapshot", mode="snapshot")
        depth = d.depth
        self.observations["depths"] = [depth]
        d.edit(a, offset=(125, 20, 5))
        for step, x, expected in [("edit", 125, depth+1), ("undo", 100, depth), ("redo", 125, depth+1)]:
            if step == "undo":
                d.undo()
            elif step == "redo":
                d.redo()
            self.observations["depths"].append(d.depth)
            self.assertEqual(d.depth, expected)
            self.point(step + p, d.ref(p).o, (x-4, 30, 17))
            self.point(step + m, d.ref(m).o, (x-4, 10, 17))
            self.point(step + s, d.ref(s).o, (x, 20, 17))
            self.point(step + ".O", d.ref(a + ".O").o, (x, 20, 5))
            self.direction(step + ".X", d.ref(a + ".X").z, Y)
            self.frame(step + copy, d.ref(copy), A_ORIGIN, A_BASIS)

    def test_06_oblique_constructions(self):
        d = self.doc
        p = d.add("point", "P", parent="ABS", xyz=(1, 2, 3))
        q = d.add("point", "Q", parent="ABS", xyz=(4, 6, 3))
        r = d.add("point", "R", parent="ABS", xyz=(4, 6, 8))
        line = d.add("axis", "Line", mode="two", first=p, second=q)
        direct = d.add("axis", "Direct", mode="direction", first=p, direction=(3, 4, 0))
        s = d.add("plane", "Plane", mode="three", first=p, second=q, third=r)
        a = d.add("csys", "From points", mode="three", origin=p, x=q, xy=r)
        b = d.add("csys", "From vectors", mode="directions", origin=(1, 2, 3),
                  x=(3, 4, 0), xy=(3, 4, 5))
        # P to Q is the 3-4-5 triangle. Q to R is vertical.
        basis = ((0.6, 0.8, 0), Z, (0.8, -0.6, 0))
        for uid in (line, direct):
            self.point(uid + ".o", d.ref(uid).o, (1, 2, 3))
            self.direction(uid + ".z", d.ref(uid).z, basis[0])
        for uid in (s, a, b):
            self.frame(uid, d.ref(uid), (1, 2, 3), basis)
        self.reject("dependent collapse", "point|coincid|axis|direction|length",
                    d.edit, q, xyz=(1, 2, 3))
        self.frame("last good", d.ref(a), (1, 2, 3), basis)

    def reject(self, label, pattern, operation, *args, **fields):
        d = self.doc
        before = d.state()
        depth = d.depth
        with self.assertRaisesRegex(ValueError, "(?i)" + pattern, msg=label) as error:
            operation(*args, **fields)
        self.observations[label] = str(error.exception)
        self.assertEqual(d.depth, depth, label)
        self.assertEqual(d.state(), before, label)

    def test_06_rejected_geometry_and_references(self):
        d = self.doc
        a = self.make_a()
        b = d.add("csys", "B", mode="offset", parent=a, offset=X, angles=O)
        p = d.add("point", "P", parent="ABS", xyz=O)
        q = d.add("point", "Q", parent="ABS", xyz=X)
        r = d.add("point", "R", parent="ABS", xyz=(2, 0, 0))
        twin = d.add("point", "Twin", parent="ABS", xyz=O)
        self.reject("equal points", "point|coincid|direction|length",
                    d.add, "axis", "Bad axis", mode="two", first=p, second=twin)
        self.reject("collinear plane", "collinear|parallel|point|direction",
                    d.add, "plane", "Bad plane", mode="three", first=p, second=q, third=r)
        self.reject("collinear csys", "collinear|parallel|point|direction",
                    d.add, "csys", "Bad CSYS", mode="three", origin=p, x=q, xy=r)
        self.reject("cycle", "cycl|circular|parent|depend", d.edit, a, parent=b)
        self.reject("dangling", "missing|unknown|parent|reference|exist", d.edit, a, parent="absent")
        self.reject("wrong type", "plane|reference|expected", d.add, "plane", "Bad support",
                    mode="offset", plane=a + ".X", distance=12)
        self.reject("invalid unit", "unit|furlong|length|unknown", d.edit, q, xyz=("1 furlong", 0, 0))
        self.frame("preserved", d.ref(a), A_ORIGIN, A_BASIS)
        self.point("child", d.ref(b).o, (100, 21, 5))

    def test_06_scale_aware_direction_validation(self):
        d = self.doc
        a = d.add("csys", "A", mode="directions", origin=O, x=X, xy=Y)
        self.reject("zero", "zero|direction|vector|length|short", d.edit, a, x=O)
        self.reject("nonfinite", "finite|number|numeric|nan", d.edit, a, xy=(0, math.nan, 0))
        self.reject("anti-parallel", "parallel|collinear|direction", d.edit, a, xy=NX)
        for scale in (1e-3, 1, 1e6):
            with self.subTest(scale=scale):
                self.reject(f"near parallel {scale}", "parallel|collinear|direction",
                            d.edit, a, x=(scale, 0, 0), xy=(scale, 5e-10*scale, 0))
                self.frame(f"last good {scale}", d.ref(a), O, (X, Y, Z))
                valid = d.preview(a, x=(scale, 0, 0), xy=(scale, 2e-8*scale, 0))
                self.frame(f"valid {scale}", valid[a], O, (X, Y, Z))

    def test_06_absolute_and_relative_point_tolerances(self):
        d = self.doc
        for i, (start, limit) in enumerate([(0, 1e-9), (1e8, 1e-4)]):
            p = d.add("point", f"P{i}", parent="ABS", xyz=(start, 0, 0))
            q = d.add("point", f"Q{i}", parent="ABS", xyz=(start + 2*limit, 0, 0))
            line = d.add("axis", f"Line{i}", mode="two", first=p, second=q)
            self.reject(f"close points at {start}", "point|coincid|direction|length",
                        d.edit, q, xyz=(start + limit/2, 0, 0))
            self.direction(line, d.ref(line).z, X)

    def test_06_principal_mid_angled_reversed_planes(self):
        d = self.doc
        a = self.make_a()
        base = d.add("plane", "Base", mode="principal", parent=a, which="XY")
        top = d.add("plane", "Top", mode="offset", plane=base, distance=12)
        middle = d.add("plane", "Middle", mode="mid", plane=base, other=top)
        side = d.add("plane", "Side", mode="angle", plane=base, axis=a + ".X", angle=90)
        self.frame("base", d.ref(base), A_ORIGIN, A_BASIS)
        self.point("mid", d.ref(middle).o, (100, 20, 11))
        self.direction("angle", d.ref(side).z, X)
        self.reject("nonparallel midplane", "parallel|plane", d.edit, middle, other=side)
        self.reject("zero width", "width|size", d.edit, top, width=0)
        self.reject("negative spacing", "grid|spacing", d.edit, top, grid=-1)
        d.edit(middle, reverse=True)
        self.direction("flipped", d.ref(middle).z, NZ)
        self.right_handed("reversed", d.ref(middle))
        for ref, expected in [(top, (12, 0)), (middle, (6, 180)), (side, (0, 90))]:
            actual = d.measure(base, ref)
            self.observations[ref] = dict(actual=actual, expected=expected)
            self.assertAlmostEqual(actual[0], expected[0], delta=POS_TOL)
            self.assertAlmostEqual(actual[1], expected[1], delta=1e-7)

    def test_07_disposable_preview_and_process_restart(self):
        a, s, p, m = self.fixture()
        d = self.doc
        line = d.add("axis", "P to Mirror", mode="two", first=p, second=m)
        d.align(a)
        snapshot = d.add("csys", "Snapshot", mode="snapshot")
        depth = d.depth
        before = copy.deepcopy(d.nodes)
        preview = d.preview(a, offset=(125, 20, 5))
        self.point("preview", preview[p].o, (121, 30, 17))
        del preview
        self.point("cancel", d.ref(p).o, (96, 30, 17))
        self.assertEqual((d.depth, d.nodes), (depth, before))
        d.edit(a, offset=(125, 20, 5))
        self.assertEqual(d.depth, depth+1)
        self.point("second preview", d.preview(a, offset=(130, 20, 5))[p].o, (126, 30, 17))
        self.point("second cancel", d.ref(p).o, (121, 30, 17))
        self.assertEqual(d.depth, depth+1)
        d.undo()
        self.assertEqual((d.depth, d.nodes), (depth, before))
        self.reject("invalid preview", "reference|missing|parent|unknown|exist",
                    d.preview, a, parent="missing")
        d.redo()
        self.assertEqual(d.depth, depth+1)
        self.point("redo", d.ref(p).o, (121, 30, 17))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "datum.FCStd")
            d.save(path)
            profile = Path(folder, "clean")
            profile.mkdir()
            env = dict(os.environ, FREECAD_USER_HOME=str(profile), APPDATA=str(profile),
                       LOCALAPPDATA=str(profile))
            # FreeCAD initializes the interpreter's __main__ namespace on import.
            # Keep the reader in a regular module so its imports remain intact.
            reader = ("import sys; sys.path.insert(0, 'src'); from tests.independent.test_t00 import inspect_native; "
                      "import sys; inspect_native(*sys.argv[1:])")
            result = subprocess.run(
                [sys.executable, "-EsB", "-c", reader, str(path), a, s, p, m, snapshot, line],
                cwd=Path(__file__).resolve().parents[2], env=env, capture_output=True, timeout=60,
            )
            self.assertEqual(result.returncode, 0, (result.stderr, result.stdout))
            values = json.loads(Path(folder, "observed.json").read_text(encoding="utf-8"))
        self.assertEqual(values["nodes"], d.nodes)
        self.observations["reopened IDs"] = list(values["nodes"])
        for state, expected in [("reopen", 125), ("edit", 90)]:
            actual = values[state]
            self.point(state + p, actual["point"], (expected-4, 30, 17))
            self.point(state + m, actual["mirror"], (expected-4, 10, 17))
            self.point(state + s, actual["plane"], (expected, 20, 17))
            self.point(state + snapshot, actual["snapshot"], A_ORIGIN)
            self.direction(state + ".YZ", actual["normal"], Y)
            self.point(state + line + ".O", actual["axis_origin"], (expected-4, 30, 17))
            self.direction(state + line + ".Z", actual["axis"], NY)

    def test_07_wrong_owner_and_stale_preview(self):
        d = self.doc
        other = Document("mm")
        self.addCleanup(other.close)
        foreign = other.prepare("point", "Other", xyz=(7, 8, 9))
        self.reject("wrong owner", "owner|document|stale", d.commit, foreign)
        pending = d.prepare("point", "Pending", xyz=(7, 8, 9))
        a = self.make_a()
        self.reject("stale", "revision|stale", d.commit, pending)
        d.undo()
        self.reject("stale after undo", "revision|stale", d.commit, pending)
        d.redo()
        self.frame("restored", d.ref(a), A_ORIGIN, A_BASIS)

    def test_08_equivalent_offsets_and_resize(self):
        for units, distance in [("mm", 25.4), ("in", 1), ("in", "25.4 mm")]:
            with self.subTest(units=units, distance=distance):
                d = Document(units)
                self.addCleanup(d.close)
                self.frame(units + " ABS", d.ref("ABS"), O, (X, Y, Z))
                s = d.add("plane", "Support", mode="offset", plane="ABS.XY", distance=distance)
                self.frame(s, d.ref(s), (0, 0, 25.4), (X, Y, Z))
                d.edit(s, width=7, height=3, grid=0.25)
                self.frame(s + " resized", d.ref(s), (0, 0, 25.4), (X, Y, Z))

    def test_08_named_quantities_and_cycles(self):
        d = self.doc
        d.parameter("Pitch", "length", "1 in")
        d.parameter("Half", "length", "Pitch / 2")
        d.parameter("Turn", "angle", "90 deg")
        a = d.add("csys", "Driven", mode="offset", parent="ABS",
                  offset=("Half", 0, 0), angles=(0, 0, "Turn"))
        p = d.add("point", "P", parent=a, xyz=(1, 0, 0))
        self.point("half inch", d.ref(p).o, (12.7, 1, 0))
        d.parameter("Pitch", "length", "40 mm")
        self.point("changed length", d.ref(p).o, (20, 1, 0))
        d.parameter("Turn", "angle", "180 deg")
        self.point("changed angle", d.ref(p).o, (19, 0, 0))
        self.reject("expression cycle", "cycl|circular", d.parameter, "Pitch", "length", "Half")
        self.reject("angle as length", "length|angle|dimension|unit",
                    d.parameter, "Pitch", "length", "Turn")
        self.reject("mixed sum", "length|angle|dimension|unit",
                    d.parameter, "Pitch", "length", "10 mm + 5 deg")
        self.point("intact", d.ref(p).o, (19, 0, 0))
        d.undo()
        self.point("undo angle", d.ref(p).o, (20, 1, 0))

    def test_save_as_preserves_first_file(self):
        with tempfile.TemporaryDirectory() as folder:
            d = self.doc
            a = self.make_a()
            original = Path(folder, "original.FCStd")
            second = Path(folder, "copy.FCStd")
            d.save(original)
            previous = original.read_bytes()
            d.edit(a, offset=(125, 20, 5))
            d.save(Path(folder, "recovery.FCStd"), recovery=True)
            self.assertTrue(d.dirty)
            self.assertEqual(d.path, original)
            d.save(second)
            self.assertFalse(d.dirty)
            self.assertEqual(d.path, second)
            self.assertTrue(previous == original.read_bytes(), "Save As changed the original file")
            for path, origin in [(original, A_ORIGIN), (second, (125, 20, 5))]:
                reopened = Document.open(path)
                try:
                    self.frame(path.name, reopened.ref(a), origin, A_BASIS)
                finally:
                    reopened.close()

    @unittest.skipUnless(os.name == "nt", "Windows file sharing semantics")
    def test_locked_destination_preserves_complete_document(self):
        with tempfile.TemporaryDirectory() as folder:
            d = self.doc
            a = self.make_a()
            path = Path(folder, "locked.FCStd")
            d.save(path)
            d.edit(a, offset=(125, 20, 5))
            # Windows denies replacement while this handle is open.
            with path.open("rb") as handle:
                previous = handle.read()
                with self.assertRaises((OSError, RuntimeError, ValueError)) as failure:
                    d.save(path)
                self.observations["locked save"] = str(failure.exception)
            self.assertTrue(path.read_bytes() == previous, "Previous native document changed")
            self.point("pending", d.ref(a).o, (125, 20, 5))
            reopened = Document.open(path)
            try:
                self.point("on disk", reopened.ref(a).o, A_ORIGIN)
            finally:
                reopened.close()


def inspect_native(path, a, s, p, m, snapshot, line):
    """Run only inside the isolated reader. Rebuild by editing the saved parent."""
    d = Document.open(path)
    try:
        values = {"nodes": copy.deepcopy(d.nodes)}
        for state in ("reopen", "edit"):
            if state == "edit":
                d.edit(a, offset=(90, 20, 5))
            values[state] = dict(point=d.ref(p).o, mirror=d.ref(m).o, plane=d.ref(s).o,
                                 axis=d.ref(line).z, axis_origin=d.ref(line).o,
                                 normal=d.ref(a + ".YZ").z, snapshot=d.ref(snapshot).o)
        Path(path).with_name("observed.json").write_text(json.dumps(values), encoding="utf-8")
    finally:
        d.close()
