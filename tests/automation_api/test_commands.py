import json
from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from automation_api import plan, run
from automation_api.batch import validate_folder
from automation_api.recipes import Recording, load, save, replay
from automation_api.timeline import Timeline
from assembly import actions
from core.model import App, Document
from core.organize import rollback


def plate(d):
    d.parameter("Span", "length", "80 mm")
    d.parameter("Width", "length", "Span / 2")
    plane = d.add("plane", "Seat", mode="offset", plane="ABS.XY", distance=5)
    sketch = d.create(
        "sketch",
        "Outline",
        plane=plane,
        elements=[dict(type="rectangle", x=0, y=0, width="Span", height="Width")],
    )
    return d.create("extrude", "Plate", section=sketch, end=7)


class CommandTests(TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def test_trusted_callback_preview_stale_commit_failure_and_atomic_undo(self):
        d = self.d
        old = d.state(), d.depth
        active = App.activeDocument().Name
        with self.assertRaises(TypeError):
            plan(d, "plate")

        def invalid(stage):
            plate(stage)
            stage.create("block", "Bad", height=-3)

        with self.assertRaises(ValueError):
            run(d, invalid)
        change = plan(d, plate)
        self.assertEqual((d.state(), d.depth), old)
        self.assertEqual(App.activeDocument().Name, active)
        d.commit(change)
        self.assertAlmostEqual(d.active.shapes[change.uid].Volume, 80 * 40 * 7)
        with self.assertRaisesRegex(ValueError, "Stale"):
            d.commit(change)
        d.undo()
        self.assertEqual(d.state(), old[0])

    def test_record_parameterized_sequence_replay_on_second_file_and_reopen(self):
        d = self.d
        recording = Recording(d)
        plate(d)
        recipe = recording.finish(d)
        with TemporaryDirectory() as tmp:
            commands = Path(tmp) / "plate.json"
            save(recipe, commands)
            replacement = Document()
            self.addCleanup(replacement.close)
            axis = replacement.add("csys", "Rotated", offset=(22, 0, 0), angles=(0, 90, 0))
            replacement.parameter("HostSpan", "length", "10 cm")
            replacement.parameter("Span", "length", 35)
            other = Path(tmp) / "receiver.FCStd"
            replacement.save(other)
            host = Document.open(other)
            self.addCleanup(host.close)
            old = host.state()
            change = replay(
                host,
                load(commands),
                references={"ABS.XY": axis + ".XY"},
                values={"Span": "HostSpan"},
            )
            self.assertEqual(host.state(), old)
            result = host.commit(change)
            body = host.active.shapes[result]
            self.assertAlmostEqual(body.Volume, 100 * 50 * 7)
            self.assertAlmostEqual(body.optimalBoundingBox(False).XMin, 27)
            self.assertEqual(host.meta["parameters"]["Span"], ["length", 35])
            host.undo()
            self.assertEqual(host.state(), old)
            host.redo()
            host.save(other)
            reopened = Document.open(other)
            self.addCleanup(reopened.close)
            reopened.parameter("HostSpan", "length", 60)
            self.assertAlmostEqual(reopened.active.shapes[result].Volume, 60 * 30 * 7)

    def test_external_body_and_face_roles_require_explicit_mapping_and_rebind_inside_work_part(
        self,
    ):
        d = self.d
        source = d.create("block", "Stock", length=40, width=30, height=12)
        recording = Recording(d)
        cut = d.create(
            "hole",
            "Hole",
            target=source,
            plane=source + ".Top",
            x=20,
            y=15,
            diameter=6,
            through=True,
        )
        data = recording.finish(d)
        child = d.commit(actions.add_component(d, "Receiving part"))
        d.make_work_part(child)
        block = d.create("block", "Other stock", length=50, width=32, height=10)
        old = d.state()
        with self.assertRaisesRegex(ValueError, "replacement"):
            replay(d, data)
        with self.assertRaises(ValueError):
            replay(d, data, references={source: block, source + ".Top": "ABS.Z"})
        refs = {source: block, source + ".Top": block + ".Top"}
        with self.assertRaises(ValueError):
            replay(d, data, references=refs, overrides={cut + ".diameter": "12 deg"})
        self.assertEqual(d.state(), old)
        result = d.commit(replay(d, data, references=refs, overrides={cut + ".diameter": 8}))
        self.assertAlmostEqual(d.active.shapes[result].Volume, (50 * 32 - pi * 16) * 10)
        self.assertEqual(d.work, child)
        d.undo()
        self.assertEqual(d.state(), old)

    def test_cross_unit_replay_converts_implicit_lengths_and_preserves_angle_expressions(self):
        d = self.d
        d.parameter("height", "length", "19 mm")
        recording = Recording(d)
        d.parameter("Width", "length", 20)
        d.parameter("Turn", "angle", 90)
        datum = d.add("csys", "Support", offset=(10, 0, 5), angles=(0, 0, "Turn"))
        d.create("block", "Width", plane=datum + ".XY", length="2*Width", width="Width", height=8)
        data = recording.finish(d)
        self.assertEqual(set(data["parameters"]), {"Width", "Turn"})
        host = Document("in")
        self.addCleanup(host.close)
        result = host.commit(replay(host, data))
        shape = host.active.shapes[result]
        self.assertAlmostEqual(shape.Volume, 40 * 20 * 8)
        self.assertAlmostEqual(shape.BoundBox.XMin, -10)
        self.assertAlmostEqual(shape.BoundBox.ZMin, 5)
        self.assertEqual(host.design[host.target]["features"][0]["name"], "Replay · Width")
        host.parameter("Replay_Width", "length", 1)
        self.assertAlmostEqual(host.active.shapes[result].Volume, 2 * 25.4**2 * 8)

    def test_branch_and_rollback(self):
        d = self.d
        recording = Recording(d)
        blank = d.create("block", "Blank", length=20, width=20, height=10)
        d.create("cylinder", "Undone", diameter=5, height=10)
        d.undo()
        cut = d.create(
            "hole",
            "New branch",
            target=blank,
            plane=blank + ".Top",
            x=10,
            y=10,
            diameter=6,
            through=True,
        )
        d.revise(cut, diameter=4)
        self.assertEqual(
            [r["name"] for r in recording.finish(d)["features"]], ["Blank", "New branch"]
        )
        old = d.state(), d.depth
        history = Timeline(d)
        self.assertEqual(history.preview(0).model.parts[d.target].outputs, {})
        self.assertEqual(list(history.preview(1).model.parts[d.target].outputs), [blank])
        self.assertEqual(list(history.preview(2).model.parts[d.target].outputs), [cut])
        self.assertEqual((d.state(), d.depth), old)
        d.commit(rollback(d, blank))
        self.assertEqual(len(Timeline(d).steps), 1)
        with self.assertRaises(ValueError):
            history.preview(1)
        with self.assertRaises(ValueError):
            recording.finish(d)
        with self.assertRaises(ValueError):
            Recording(d)
        d.undo()
        self.assertEqual(d.state(), old[0])

    def test_data_only_file_rejects_scripts_unknown_operations_and_invalid_expressions(self):
        d = self.d
        r = Recording(d)
        d.create("block", "Test", length=20, width=12, height=10)
        data = r.finish(d)
        before = d.state()
        with TemporaryDirectory() as tmp:
            file = Path(tmp) / "bad.json"
            for bad in [
                dict(data, script="bad"),
                dict(data, parameters={"x": ["length", "open('x')"]}),
                dict(data, features=[dict(data["features"][0], op="imported")]),
                dict(data, features=[dict(data["features"][0], args={"python": "invalid"})]),
            ]:
                file.write_text(json.dumps(bad), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load(file)
            file.write_bytes(b'{"format":0,"format":1}')
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                load(file)
        self.assertEqual(d.state(), before)

    def test_batch_mixed_folders_report_every_failure_and_restore_active_host(self):
        d = self.d
        d.create("block", "Part", length=30, width=25, height=5)
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            nested = folder / "source"
            nested.mkdir()
            d.save(folder / "ok.FCStd")
            d.export_step(nested / "good.step")
            (folder / "corrupt.FCStd").write_bytes(b"bad")
            (folder / "corrupt.stp").write_text("bad", encoding="utf-8")
            (folder / "ignored.txt").write_bytes(b"ignore")

            def snapshot():
                return {
                    p: (p.stat().st_mtime_ns, p.read_bytes())
                    for p in folder.rglob("*")
                    if p.is_file()
                }

            before = snapshot()
            active = App.activeDocument().Name
            rows = list(validate_folder(folder, recursive=True))
            self.assertEqual(len(rows), 4)
            self.assertEqual([r["status"] for r in rows], ["Failed", "Failed", "Passed", "Passed"])
            self.assertEqual(before, snapshot())
            self.assertEqual(App.activeDocument().Name, active)
