"""Shared checks for measured, undoable native sketch edits."""

import json
import unittest

from core.model import Document
from verification.actions import match, record, roundtrip, undo_redo


def line(x, y, u, v, **kw):
    return dict(type="line", x=x, y=y, x2=u, y2=v, **kw)


def circle(x, y, d):
    return dict(type="circle", x=x, y=y, diameter=d)


def rule(kind, *refs, **kw):
    return dict(type=kind, refs=list(refs), **kw)


def dim(kind, value, *refs):
    return rule(kind, *refs, value=value)


def detail(doc, key):
    return doc.active.sketches[key]


def solved(doc, key):
    return detail(doc, key)["elements"]


def evidence(d, before, code, action, expected, measure, recovery, *, limits=""):
    undo_redo(d, before)
    output = measure(d)

    def verify(doc):
        match(expected, json.loads(json.dumps(measure(doc))))

    roundtrip(d, verify)
    record(
        code,
        action,
        expected,
        output,
        recovery,
        "Undid and redid the accepted change.",
        "Remeasured regenerated geometry or constraints after native reopen.",
        limits=limits,
    )


class SketchCase(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def sketch(self, elements, **kw):
        return self.d.create(
            "sketch",
            f"Section {self.d.depth + 1}",
            elements=elements,
            **{"relations": [], "dimensions": [], **kw},
        )

    def invalid(self, action, pattern=".+"):
        saved = self.d.state(), self.d.depth
        with self.assertRaisesRegex(ValueError, pattern) as result:
            action()
        self.assertEqual((self.d.state(), self.d.depth), saved)
        return str(result.exception)
