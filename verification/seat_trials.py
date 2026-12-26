"""Check two independent STEP transfers with new constraints and direct edits between them."""

# isort: skip_file
import FreeCAD as App
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from math import dist, pi
from pathlib import Path
import argparse
import json
import Part

from assembly import actions
from assembly.constraints import seating
from core.frames import Frame
from core.model import Document
from core.rigid import compose
from direct.seeds import face_options, resolve
from exchange._p21 import Table
from .protocols import assembly, require
from .outgoing import CASES
from .snapshot import ROOT


def inventory(d):
    require(len(d.design) == 6 and len(d.model.occurrences) == 6, "Guide structure changed")
    require(not d.design[d.target]["mates"], "Expected a featureless STEP assembly")
    counts = Counter(c["definition"] for c in d.model.occurrences.values())
    root = d.design[d.target]["components"]
    housing = next(c["id"] for c in root if d.design[c["definition"]]["components"])
    pins = [c["id"] for c in root if counts[c["definition"]] == 2]
    require(len(pins) == 2, "Missing shared pair of pins")
    (plate,) = [c["id"] for c in root if c["id"] not in pins + [housing]]
    return plate, pins, housing


def poses(d, pins, left, z):
    actual = sorted(d.model.world[p].o for p in pins)
    error = max(dist(a, b) for a, b in zip(actual, [(left, 0, z), (35, 0, z)], strict=True))
    require(error < 1e-5, "Shafts did not follow their seats")
    return actual


def rebuild(source, native):
    d, _ = Document.from_step(source)
    try:
        plate, pins, stops = inventory(d)
        before = poses(d, pins, -35, 10)
        scan = seating.scan(d, plate)
        require(
            len(scan.rows) == 2 and all(s.seated for s in scan.rows), "Expected two seated shafts"
        )
        change, stats = seating.plan(d, scan, scan.rows, fix_reference=True)
        require(
            all(abs(v - 39 * pi) < 1e-5 and n == 1 for v, n in stats),
            "Unexpected contact area or freedom",
        )
        d.commit(change)
        require(len(d.design[d.target]["mates"]) == 4, "Missing inferred mates")
        d.make_work_part(plate)
        (stock,) = d.active.outputs
        faces = sorted(
            (s for s, _ in face_options(d.active.shapes[stock], "resize_hole")),
            key=lambda s: resolve(d.active.shapes[stock], s).CenterOfMass.x,
        )
        a, b = faces
        d.parameter("Pitch", "length", "75 mm")
        d.parameter("Clearance", "length", "10.2 mm")
        m = d.create(
            "linear_dimension", "Bore spacing", target=stock, face=a, face2=b, distance="Pitch"
        )
        a, b = (s for s, _ in face_options(d.active.shapes[m], "resize_hole"))
        r = d.create(
            "radial_dimension",
            "Clearance holes",
            target=m,
            face=a,
            companions=[b],
            size_type="Diameter",
            diameter="Clearance",
        )
        lifted = d.create("move_face", "Top allowance", target=r, face=["Top"], distance="2 mm")
        positions = poses(d, pins, -40, 12)
        d.make_work_part("")
        d.commit(actions.move(d, stops, compose(Frame((0, 0, 2)), d.model.world[stops])))
        d.save(native)
    finally:
        d.close()
    opened = Document.open(native)
    try:
        require(len(opened.design["root"]["mates"]) == 4, "Native reopen lost inferred constraints")
        reopened = poses(opened, pins, -40, 12)
        opened.make_work_part(plate)
        opened.parameter("Pitch", "length", "78 mm")
        final = poses(opened, pins, -43, 12)
        area = 7200 - 2 * pi * 5.1**2
        actual = opened.active.shapes[lifted].Volume
        require(abs(actual - 12 * area) < 1e-4, "Edited plate volume changed")
        # The edit may not consume either pin or make the shared instances independent.
        require(opened.model.owners[pins[0]] == opened.model.owners[pins[1]], "Shared pin split")
        before_error = opened.state(), opened.depth
        try:
            opened.parameter("Pitch", "length", "4 mm")
        except ValueError:
            pass
        else:
            raise AssertionError("Overlapping bores were accepted")
        require((opened.state(), opened.depth) == before_error, "Failed edit changed the assembly")
        opened.make_work_part("")
        return opened, dict(
            original_positions_mm=before,
            contact_areas_mm2=[x for x, _ in stats],
            freedom_after_seating=[n for _, n in stats],
            new_constraints=4,
            moved_positions_mm=positions,
            reopened_positions_mm=reopened,
            final_positions_mm=final,
            volume_mm3=actual,
            rejected_pitch_mm=4,
        )
    except BaseException:
        opened.close()
        raise


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    parser.add_argument("--prepare", action="store_true")
    opt = parser.parse_args()
    if opt.prepare:
        opt.second.mkdir(parents=True, exist_ok=False)
    first = json.loads((ROOT / "docs/evidence/nx2406-output.json").read_text(encoding="utf8"))[
        "results"
    ]
    results = []
    for schema, unit in CASES:
        case = schema + "-" + unit
        origin = opt.first / case / "Returned.step"
        key = next(r for r in first if (r["schema"], r["units"]) == (schema, unit))
        require(
            not Table(origin).own_profile and digest(origin) == key["return_sha256"],
            "Use the recorded first-stage NX return",
        )
        folder = opt.second / case
        native = folder / "Edited.FCStd"
        active = folder / "Guide.step"
        returned = folder / "Returned.step"
        if opt.prepare:
            folder.mkdir()
            d, facts = rebuild(origin, native)
            try:
                d.export_step(active, schema=schema, units=unit)
                assembly(active, schema, d, unit)
                (folder / "facts.json").write_text(json.dumps(facts), encoding="utf8")
            finally:
                d.close()
            print("Prepared", case, flush=True)
            continue
        require(
            Table(active).own_profile and not Table(returned).own_profile,
            "Use an independent STEP translator",
        )
        files = list(folder.glob("*.prt"))
        require(
            len(files) == 6 and all(p.stat().st_size for p in files), "Expected six NX native files"
        )
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            d, facts = rebuild(origin, Path(tmp) / "Confirm.FCStd")
            try:
                sent = assembly(active, schema, d, unit)
                back = assembly(returned, "AP214", d, unit)
            finally:
                d.close()
        results.append(
            dict(
                schema=schema,
                units=unit,
                first_nx_sha256=digest(origin),
                input_sha256=digest(active),
                return_sha256=digest(returned),
                native_files=len(files),
                checks=facts,
                sent=sent,
                received=back,
            )
        )
        print("Verified", case, flush=True)
    if not opt.prepare:
        result = dict(
            date=datetime.now(timezone.utc).date().isoformat(),
            reference="NX 2406.1700",
            runtime=App.Version()[:4],
            occt=Part.OCC_VERSION,
            method="Read the six recorded Guide returns, add four new constraints, drive the plate, reseat pins, move stops, save, reopen, edit and test the assembly through NX a second time.",
            limits="Inferred constraints remain in the native design. STEP returns geometry only. Pin motion is checked independently before the second transfer.",
            results=results,
        )
        (ROOT / "docs/evidence/nx2406-seat.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
        )


if __name__ == "__main__":
    main()
