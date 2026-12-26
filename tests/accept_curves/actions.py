"""Run each T16 example as a native transaction and repeat its measurement after reopening."""

import json
import unittest

import Part
from FreeCAD import Vector

from core.cad_values import point
from core.design import packed_shape
from core.model import Document
from verification.actions import match, record, roundtrip, undo_redo


def distance(shape, xyz):
    return shape.distToShape(Part.Vertex(Vector(*xyz)))[0]


def ends(edge):
    return [tuple(point(v)) for v in (edge.firstVertex(True), edge.lastVertex(True))]


def tangents(edge):
    return [tuple(edge.tangentAt(u)) for u in edge.ParameterRange]


class NativeCase(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def shape(self, uid):
        return self.d.active.shapes[uid]

    def new(self, op, **fields):
        self.before = self.d.state()
        self.last = "create " + op
        return self.d.create(op, f"{op} {self.d.depth + 1}", **fields)

    def fixture(self, shape):
        return self.new("imported", brep=packed_shape(shape))

    def line(self, start, end):
        x, y, z = start
        a, b, c = end
        return self.new("curve_line", x=x, y=y, z=z, x2=a, y2=b, z2=c)

    def change(self, uid, **fields):
        self.before = self.d.state()
        self.last = "edit " + ", ".join(fields)
        edit = self.d.edit if uid in self.d.nodes else self.d.revise
        edit(uid, **fields)

    def proof(
        self,
        code,
        uid,
        action,
        expected,
        measure,
        bad,
        *,
        ref=None,
        atol=1e-6,
        limits="",
        reason=None,
    ):
        d = self.d

        def read(doc):
            result = doc.active.shapes[uid]
            self.assertTrue(result.isValid(), code)
            actual = measure(result, doc)
            match(json.loads(json.dumps(expected)), json.loads(json.dumps(actual)), atol, code)
            return actual

        actual = read(d)
        after, depth = d.state(), d.depth
        target = ref or uid
        edit = d.edit if target in d.nodes else d.revise
        with self.assertRaisesRegex(ValueError, reason or r"\S") as error:
            edit(target, **bad)
        self.assertEqual((d.state(), d.depth), (after, depth))
        read(d)
        undo_redo(d, self.before)
        read(d)
        roundtrip(d, read)
        record(
            code,
            action,
            expected,
            actual,
            "Rejected "
            + ", ".join(bad)
            + " edit without changing history or result. "
            + str(error.exception).splitlines()[0][:128],
            f"Undo {self.last}, compare prior state and redo measurement.",
            "FCStd reopen checked history, geometry and same measurement.",
            atol=atol,
            limits=limits,
        )
