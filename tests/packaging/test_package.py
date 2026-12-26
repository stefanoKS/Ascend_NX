"""F006/F007 portable packages, failure paths, recovery and transactional UI."""

import json
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from assembly import actions
from assembly.components import insert, package, parts_placement
from core.frames import Frame
from core.guide import guide
from core.model import Document
from ui.commands.assembly.package_tasks import ExportTask, ImportTask
from ui.window import Window
from .test_insert import linked_product


class Portable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.src = self.fixture(Document())
        self.child = linked_product(self.src)
        self.src.commit(
            actions.add_component(
                self.src, "Die", self.src.model.owners[self.child], frame=Frame((20, 0, 15))
            )
        )
        self.target = self.folder / "Linked parts"

    def fixture(self, d):
        self.addCleanup(d.close)
        return d

    def test_portable_folder_native_history_shared_mates_and_import_undo(self):
        d = self.src
        before = (d.state(), d.depth, d.path, d.dirty)
        package.export(d, self.target)
        self.assertEqual((d.state(), d.depth, d.path, d.dirty), before)
        other = self.folder / "Moved"
        self.target.rename(other)
        standalone = self.fixture(Document.open(other / "Project.FCStd"))
        self.assertEqual(standalone.state(), d.state())
        manifest = other / "manifest.json"
        self.assertNotIn(self.temp.name, manifest.read_text(encoding="utf-8"))
        bundle = package.load(manifest)
        self.assertEqual(bundle.issues, {})
        staged = bundle.stage()
        self.assertEqual(staged["design"], d.design)
        host = self.fixture(Document())
        host.parameter("StockThickness", "length", 3)
        before = host.state()
        plan = parts_placement.place(host, source=staged, quantity=2, pitch=80)
        self.assertEqual(host.state(), before)
        first = host.commit(plan)
        roots = host.model.uses(host.model.owners[first])
        self.assertEqual(len(roots), 2)
        a = next(k for k in host.model.world if k.startswith(first + "/"))
        self.assertEqual(len(host.model.uses(host.model.owners[a])), 4)
        self.assertEqual(host.model.world[a].o[2], 10)
        self.assertEqual(len(host.design[host.model.owners[first]]["mates"]), 1)
        host.undo()
        self.assertEqual(host.state(), before)
        host.redo()
        host.parameter("Web", "length", 9)
        host.save(self.folder / "Embedded.FCStd")
        moved = self.fixture(Document.open(self.folder / "Embedded.FCStd"))
        self.assertEqual(moved.model.world[roots[1]].o, (80, 0, 0))
        record = moved.design[moved.model.owners[a]]["features"][-1]
        self.assertAlmostEqual(moved.model.at(a).shapes[record["id"]].Volume, 972)

    def test_guide_preserves_hidden_features_datums_and_nested_hands(self):
        d = self.fixture(guide())
        bundle = package.load(package.export(d, self.target))
        self.assertEqual(bundle.stage()["design"], d.design)
        host = self.fixture(Document())
        host.parameter("HalfSpacing", "length", 10)
        root = host.commit(insert.insert(host, bundle.stage(), "Guide", Frame((20, 40, 10))))
        self.assertEqual(len(host.model.world), len(d.model.world) + 1)
        self.assertEqual(len(host.design[host.model.owners[root]]["mates"]), 4)
        self.assertEqual(host.result.quantities.read("HalfSpacing_2", "length"), 35)

    def test_confirmed_relocation_checks_identity_again_and_keeps_manifest_unchanged(self):
        manifest = package.export(self.src, self.target)
        uid = self.src.model.owners[self.child]
        record = self.target / "definitions" / (uid + ".json")
        alternate = self.folder / "replacement.json"
        record.rename(alternate)
        bundle = package.load(manifest)
        self.assertIn("Missing", bundle.issues[uid])
        with self.assertRaisesRegex(ValueError, "Resolve"):
            bundle.stage()
        with self.assertRaisesRegex(ValueError, "mismatch"):
            bundle.locate(uid, self.target / "definitions/root.json", confirm=True)
        bundle.locate(uid, alternate)
        self.assertIn(uid, bundle.issues)
        data = alternate.read_bytes()
        alternate.write_bytes(data[:-1] + b" ")
        with self.assertRaisesRegex(ValueError, "mismatch"):
            bundle.locate(uid, alternate, confirm=True)
        alternate.write_bytes(data)
        bundle.locate(uid, alternate, confirm=True)
        self.assertEqual(bundle.stage()["design"], self.src.design)
        self.assertFalse(record.exists())
        self.assertIn(uid, package.load(manifest).issues)

    def test_invalid_manifest_limits_reparse_and_atomic_cancellation(self):
        d = self.src
        before = d.state()
        with self.assertRaisesRegex(ValueError, "canceled"):
            package.export(d, self.target, lambda i, n: i == 0)
        self.assertFalse(self.target.exists())
        self.assertEqual(list(self.folder.iterdir()), [])
        manifest = package.export(d, self.target)
        with self.assertRaisesRegex(ValueError, "Existing"):
            package.export(d, self.target)
        with self.assertRaisesRegex(ValueError, "canceled"):
            package.load(manifest, lambda i, n: False)
        original = manifest.read_bytes()
        for field, value in (
            ("path", "../malformed.json"),
            ("size", package.MAX_MEMBER + 1),
            ("path", "C:/wrong.json"),
            ("sha256", "bad"),
        ):
            bad = json.loads(original)
            bad["definitions"][0][field] = value
            manifest.write_text(json.dumps(bad))
            with self.assertRaises(ValueError):
                package.load(manifest)
        bad = json.loads(original)
        bad["parameters"]["Web"][1] = 700
        manifest.write_text(json.dumps(bad))
        with self.assertRaisesRegex(ValueError, "revision"):
            package.load(manifest)
        bad = json.loads(original)
        bad["definitions"] *= 2
        manifest.write_text(json.dumps(bad))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            package.load(manifest)
        manifest.write_text('{"units":"mm","units":"in"}')
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            package.load(manifest)
        manifest.write_bytes(original)
        with patch.object(package, "MAX_DEFINITIONS", 1), self.assertRaises(ValueError):
            package.load(manifest)
        with patch.object(package, "MAX_TOTAL", 5), self.assertRaisesRegex(ValueError, "total"):
            package.load(manifest)
        with patch.object(package, "MAX_MANIFEST", 20), self.assertRaises(ValueError):
            package.load(manifest)
        attributes = SimpleNamespace(
            st_mode=stat.S_IFDIR, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT
        )
        with (
            patch.object(Path, "lstat", return_value=attributes),
            self.assertRaisesRegex(ValueError, "reparse"),
        ):
            package.load(manifest)
        self.assertEqual(d.state(), before)

    def test_ui_stages_only_after_confirmation_then_cancel_or_accept(self):
        d = self.src
        w = Window(d)

        def close():
            w.cancel()
            d.saved = d.state()
            w.close()
            self.app.processEvents()

        self.addCleanup(close)
        w.show()
        self.app.processEvents()
        w.command("package_project")
        self.assertIsInstance(w.editor, ExportTask, w.prompt.text())
        w.editor.set_value("destination", str(self.target))
        before = d.state(), d.depth
        w.editor.ok.click()
        self.assertIsNone(w.editor, w.prompt.text())
        self.assertEqual((d.state(), d.depth), before)
        uid = d.model.owners[self.child]
        original = self.target / "definitions" / (uid + ".json")
        replacement = self.folder / "other.json"
        original.rename(replacement)
        for accept in (False, True):
            w.command("import_package")
            self.app.processEvents()
            task = w.editor
            self.assertIsInstance(task, ImportTask, w.prompt.text())
            task.open_manifest(self.target / "manifest.json")
            self.assertFalse(task.ok.isEnabled())
            task.check_replacement(self.target / "definitions/root.json")
            self.assertFalse(task.confirm.isEnabled())
            task.check_replacement(replacement)
            self.assertTrue(task.confirm.isEnabled())
            self.assertFalse(task.ok.isEnabled())
            task.confirm.click()
            task.set_value("x", "70 mm")
            self.assertTrue(task.ok.isEnabled(), task.feedback.text())
            parent = task.change.uid
            self.assertEqual(task.change.model.world[parent].o, (70, 0, 0))
            self.assertEqual((d.state(), d.depth), before)
            (task.ok if accept else task.cancel).click()
            self.assertIsNone(w.editor)
            self.assertEqual(d.depth, before[1] + int(accept))
        d.undo()
        self.assertEqual((d.state(), d.depth), before)
