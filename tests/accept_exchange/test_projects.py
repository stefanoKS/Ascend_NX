"""Native regeneration, transportable parts, migration and an isolated process trial."""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from assembly.components import package, insert
from core.frames import Frame
from core.guide import guide
from core.model import Document
from tests.packaging.test_insert import linked_product
from tests.accept_modeling.checks import Trial
from verification.actions import record, roundtrip, reopened, undo_redo


class Projects(Trial):
    def setUp(self):
        super().setUp()
        tmp = TemporaryDirectory()
        self.folder = Path(tmp.name)
        self.addCleanup(tmp.cleanup)

    def test_reopen_and_change_mated_pin_spacing(self):
        g = guide()
        self.addCleanup(g.close)
        with reopened(g) as d:
            before = d.state()
            d.parameter("HalfSpacing", "length", "40 mm")
            accepted = d.state()
            with self.assertRaises(ValueError):
                d.parameter("HalfSpacing", "length", 70)
            self.assertEqual(d.state(), accepted)
            undo_redo(d, before)
            roundtrip(d)

            def measure(doc):
                m = doc.model
                design = doc.design
                paths = {m.label(k): k for k in m.world}
                plate = design[m.owners[paths["Plate-1"]]]
                return dict(
                    mates=len(design["root"]["mates"]),
                    plate_features=len(plate["features"]),
                    floating_groups=len(plate["groups"]),
                    axis_spacing=[m.world[paths[k]].o[0] for k in ("Pin-L", "Pin-R")],
                )

            with reopened(d) as other:
                record(
                    "F005",
                    "Reopen Guide natively, change HalfSpacing to 40 mm and measure both constrained pin origins after a second native save.",
                    dict(mates=4, plate_features=7, floating_groups=2, axis_spacing=[-40, 40]),
                    measure(other),
                    "An out-of-stock half spacing failed without moving the accepted pins.",
                    "Undo restored the loaded model and redo reinstated the edit.",
                    "Two verified native copies retained the feature timeline, groups and solved placements.",
                )

    def test_portable_project_relink_and_insert(self):
        d = self.d
        child = linked_product(d)
        pid = d.model.owners[child]
        initial = d.state()
        start = self.folder / "Outgoing"
        with self.assertRaises(ValueError):
            package.export(d, start, lambda i, n: i == 0)
        self.assertFalse(start.exists())
        package.export(d, start)
        path = self.folder / "Moved"
        start.rename(path)
        self.assertEqual(initial, d.state())
        with_file = Document.open(path / "Project.FCStd")
        self.addCleanup(with_file.close)
        self.assertEqual(initial, with_file.state())
        manifest = path / "manifest.json"
        loaded = package.load(manifest)
        self.assertEqual(loaded.issues, {})
        embedded = loaded.stage()
        host = Document()
        self.addCleanup(host.close)
        before = host.state()
        root = host.commit(insert.insert(host, embedded, "Moved", Frame((4, 6, 8))))
        undo_redo(host, before)
        with reopened(host) as check:
            m = check.model
            path2 = next(k for k in m.world if k.startswith(root + "/"))
            record(
                "F006",
                "Move an exported folder to a new location, open its complete project and place the embedded assembly at (4, 6, 8).",
                dict(issues=0, mates=1, die_position=[4, 6, 18]),
                dict(
                    issues=len(loaded.issues),
                    mates=len(check.design[m.owners[root]]["mates"]),
                    die_position=m.world[path2].o,
                ),
                "An interrupted package left no partial folder. The source remained unchanged.",
                "Undo removed the placed assembly, then redo restored it.",
                "Reopened both the portable native project and the document containing the moved part.",
            )
        old = path / "definitions" / (pid + ".json")
        spare = self.folder / "Confirmed copy.json"
        old.rename(spare)
        broken = package.load(manifest)
        self.assertIn(pid, broken.issues)
        with self.assertRaises(ValueError):
            broken.locate(pid, path / "definitions" / "root.json", confirm=True)
        with self.assertRaises(ValueError):
            broken.stage()
        broken.locate(pid, spare)
        self.assertIn(pid, broken.issues)
        broken.locate(pid, spare, confirm=True)
        fixed = broken.stage()
        before = host.state()
        root2 = host.commit(insert.insert(host, fixed, "Recovered", Frame((50, 0, 0))))
        undo_redo(host, before)
        with reopened(host) as check:
            record(
                "F007",
                "Relocate a missing definition outside the package. Confirm its exact identity and place the repaired assembly.",
                dict(issues=0, identical=True, position=(50, 0, 0), source_missing=True),
                dict(
                    issues=len(broken.issues),
                    identical=fixed["design"] == d.design,
                    position=check.model.world[root2].o,
                    source_missing=pid in package.load(manifest).issues,
                ),
                "Refused the wrong definition and the unconfirmed path. The original folder was left untouched.",
                "The inserted repaired assembly was undone and redone.",
                "After saving, a reopened native document contained the repaired definition without referring to the moved file.",
                limits="Definition files in a GPT_NX package. The separate assembly link manager handles associative updates.",
            )

    def test_interruption_schema_and_recovery(self):
        d = self.d
        datum = d.add("csys", "Fixture", offset=(4, 5, 6))
        source = self.folder / "Saved.FCStd"
        backup = self.folder / "Recovery.FCStd"
        d.save(source)
        old = source.read_bytes()
        before = d.state()
        d.edit(datum, offset=(12, 5, 6))
        undo_redo(d, before)
        d.save(backup, recovery=True)
        with patch("core.model.os.replace", side_effect=OSError("simulated interruption")):
            with self.assertRaises(OSError):
                d.save(source)
        self.assertEqual(source.read_bytes(), old)
        self.assertTrue(d.dirty)
        recovered = Document.open(backup)
        self.addCleanup(recovered.close)
        self.assertEqual(d.state(), recovered.state())
        with ZipFile(source) as archive:
            xml = ET.fromstring(archive.read("Document.xml"))
        file = self.folder / "Fixture.FCStd"
        for schema in ("GPT_NX/M0/999", "GPT_NX/M0/1"):
            for prop in xml.findall("./ObjectData/Object/Properties/Property"):
                if prop.get("name") == "DatumProject":
                    tag = prop.find("String")
                    data = json.loads(tag.get("value"))
                    data["schema"] = schema
                    tag.set("value", json.dumps(data))
                elif prop.get("name") == "DatumInputs":
                    tag = prop.find("String")
                    data = json.loads(tag.get("value"))
                    for key in ("grid", "scale", "sequence", "order"):
                        data.pop(key, None)
                    tag.set("value", json.dumps(data))
            with ZipFile(file, "w") as out:
                out.writestr("Document.xml", ET.tostring(xml))
            if schema.endswith("999"):
                with self.assertRaises(ValueError):
                    Document.open(file)
        legacy = file.read_bytes()
        migrated = Document.open(file)
        self.addCleanup(migrated.close)
        migrated.save(self.folder / "Upgraded.FCStd")
        roundtrip(migrated)
        record(
            "F008",
            "Interrupt replacement of a saved CSYS, recover a changed copy and migrate a version 1 datum fixture.",
            dict(recovered=(12, 5, 6), original=(4, 5, 6), legacy_intact=True),
            dict(
                recovered=recovered.ref(datum).o,
                original=migrated.ref(datum).o,
                legacy_intact=legacy == file.read_bytes(),
            ),
            "A future schema was rejected and the prior file remained byte-identical after interruption.",
            "Undo and redo of the changed offset ran before recovery.",
            "Recovered the unsaved movement from a native copy. The legacy source was preserved across Save As.",
        )

    def test_clean_process_profile(self):
        # Independent process and temporary settings, still the development host.
        from verification.snapshot import ROOT

        path = self.folder
        runtime = Path(sys.executable).parent
        env = {
            k: v
            for k, v in os.environ.items()
            if k.upper()
            in {
                "WINDIR",
                "SYSTEMROOT",
                "PATHEXT",
                "COMSPEC",
                "OS",
                "SYSTEMDRIVE",
                "NUMBER_OF_PROCESSORS",
                "PROCESSOR_ARCHITECTURE",
                "PROGRAMDATA",
                "QT_PLUGIN_PATH",
                "QT_QPA_PLATFORM_PLUGIN_PATH",
            }
        }
        env.update(
            QT_QPA_PLATFORM="offscreen",
            PATH=os.pathsep.join(map(str, [runtime, Path(os.environ["SystemRoot"]) / "System32"])),
            FREECAD_USER_HOME=str(path),
            APPDATA=str(path),
            LOCALAPPDATA=str(path),
            USERPROFILE=str(path),
            TEMP=str(path),
            TMP=str(path),
        )

        def launch(part):
            p = subprocess.run(
                [sys.executable, "-IB", "runtime/entry.py", "ui.main", "--smoke-test", str(part)],
                env=env,
                cwd=ROOT,
                timeout=75,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
            return (
                p.returncode == 0
                and b"Workspace ready" in p.stdout
                and b"Traceback" not in p.stdout
            )

        missing = launch(path / "NoSuch.FCStd")
        valid = launch(ROOT / "examples/Guide.step")
        before = self.d.state()
        self.d.add("csys", "Offline")
        undo_redo(self.d, before)
        native = path / "Local.FCStd"
        self.d.save(native)
        record(
            "F021",
            "Launch isolated Windows child processes with empty local settings and only runtime and system paths. Read the supplied STEP assembly and a new local project.",
            dict(missing=False, guide=True, native=True),
            dict(missing=missing, guide=valid, native=launch(native)),
            "Opening a nonexistent project did not produce a ready signal. A subsequent valid launch succeeded.",
            "A local CSYS creation was undone and redone before saving.",
            "A fresh process opened the newly saved native copy.",
            limits="Partial. Offscreen processes use the existing private runtime. Separate ZIP verification extracts it and uses the Windows platform plugin. A clean offline machine without preinstalled CAD remains untested.",
        )
