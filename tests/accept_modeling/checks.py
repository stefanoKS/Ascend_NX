"""Reusable model assertions for one independently measured operation."""

import unittest
from core.model import Document
from verification.actions import match, record, roundtrip, undo_redo


class Trial(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def reject(self, call, *args, **kwargs):
        d = self.d
        before = d.state(), d.depth, d.revision
        with self.assertRaises(ValueError) as why:
            call(*args, **kwargs)
        self.assertEqual(before, (d.state(), d.depth, d.revision))
        return str(why.exception)

    def check(
        self, code, description, before, expected, measure, recovery, *, limits="", atol=1e-6
    ):
        d = self.d
        actual = measure(d)
        match(expected, actual, atol)
        undo_redo(d, before)
        match(expected, measure(d), atol)
        roundtrip(d, lambda other: match(expected, measure(other), atol))
        record(
            code,
            description,
            expected,
            actual,
            recovery,
            "One undo restored the saved input state. Redo repeated the measurement.",
            "Reopened a native copy and checked regenerated shapes, placements and the recorded values.",
            limits=limits,
            atol=atol,
        )

    def feature(
        self, code, op, args, bad, expected, inspect, description, recovery, *, limits="", atol=1e-6
    ):
        d = self.d
        before = d.state()
        uid = d.create(op, code, **args)
        self.reject(d.revise, uid, **bad)
        self.check(
            code,
            description,
            before,
            expected,
            lambda doc: inspect(doc.active.shapes[uid]),
            recovery,
            limits=limits,
            atol=atol,
        )
        return uid
