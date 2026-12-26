"""Check a rejected alternative and the committed, redone and reopened measurement."""

from json import dumps, loads
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from assembly import actions as a
from core.frames import Frame
from core.model import Document
from verification.actions import match, record, roundtrip, undo_redo


def volume(d, path=""):
    state = d.model.at(path)
    return sum(s.Volume for k in state.outputs for s in state.shapes[k].Solids)


def serial(value):
    return loads(dumps(value))


class Trial(TestCase):
    def setUp(self):
        self.d = self.new_doc()
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def new_doc(self):
        d = Document()
        self.addCleanup(d.close)
        return d

    def add(self, name, xyz=(0, 0, 0), shared=None, fixed=False):
        return self.d.commit(
            a.add_component(self.d, name, definition=shared, frame=Frame(xyz), fixed=fixed)
        )

    def stock(self, name="Shoe", xyz=(0, 0, 0), height=8):
        d = self.d
        path = d.work
        key = self.add(name, xyz)
        d.make_work_part("/".join(filter(None, (path, key))))
        d.create("block", "Pad", length=12, width=5, height=height)
        d.make_work_part(path)
        return key

    def pair(self):
        left = self.stock("Left", (3, 5, 2))
        right = self.add("Right", (23, 5, 2), self.d.model.owners[left])
        return left, right

    def reject(self, propose, error="."):
        d = self.d
        before = d.state(), d.depth, d.work
        with self.assertRaisesRegex(ValueError, error):
            propose()
        self.assertEqual((d.state(), d.depth, d.work), before)

    def check(
        self,
        code,
        action,
        commit,
        measure,
        expected,
        invalid,
        recovery,
        *,
        error=".",
        limits="",
        undo=None,
    ):
        """Exercise the actual command before recording its result."""
        d = self.d
        self.reject(invalid, error)
        before = d.state()
        key = d.commit(commit())

        def inspect(doc):
            value = serial(measure(doc, key))
            match(serial(expected), value, 1e-6, code)
            return value

        measured = inspect(d)
        undo_redo(d, before)
        inspect(d)
        roundtrip(d, inspect)
        record(
            code,
            action,
            expected,
            measured,
            recovery,
            undo or "Undo restored all preceding inputs. Redo reproduced the measurement.",
            "Reopened the native copy and repeated the measurement, topology and placement checks.",
            limits=limits,
        )
        return key
