"""NX returns for a three-solid stack, linear stage and mixed-object copies."""

import FreeCAD as App
from datetime import datetime, timezone
from hashlib import sha256
import argparse
import json
from math import pi, dist
from pathlib import Path

import Part
from core.model import Document
from core.inspect_design import bodies, metrics
from exchange._p21 import Table
from .protocols import require
from . import move_trials as moves
from . import extract_trials as extraction


def three_plates():
    """Two M6 pilot positions with separate counterbores and an intermediate clearance."""
    d = Document()
    try:
        a = d.create("block", "Top", length=60, width=40, height=8, z=20)
        b = d.create("block", "Spacer", length=60, width=40, height=6, z=14)
        c = d.create("block", "Base", length=60, width=40, height=12, z=0)
        d.create(
            "threaded_hole",
            "Series",
            target=a,
            targets=[b, c],
            series="Series",
            plane=a + ".Top",
            centers=[[14, 18], [42, 18]],
            style="Counterbore",
            head_diameter=12,
            head_depth=2,
            entry_diameter=8,
            middle_diameter=7,
            fastener="M6",
            through=False,
            depth=9,
            thread_span="1 \u00d7 diameter",
            start=1,
            representation="Symbolic",
        )
        return d
    except Exception:
        d.close()
        raise


SERIES = (
    ("AP242", "mm", "series"),
    ("AP214", "in", "series"),
    ("AP203", "mm", "series"),
)


def analytical_stack():
    """Independent constructive reference for holes of depth 9, 6 and 8 millimetres."""
    for name, z, h, bore, depth in (
        ("Base", 0, 12, 5, 9),
        ("Spacer", 14, 6, 7, 6),
        ("Top", 20, 8, 8, 8),
    ):
        shape = Part.makeBox(60, 40, h, App.Vector(0, 0, z))
        vol = 60 * 40 * h - 2 * pi * (bore / 2) ** 2 * depth
        for x in (14, 42):
            tool = Part.makeCylinder(
                bore / 2, depth + 1, App.Vector(x, 18, z + h - depth)
            )
            shape = shape.cut(tool)
            if name == "Top":
                shape = shape.cut(Part.makeCylinder(6, 3, App.Vector(x, 18, 26)))
                vol -= pi * (6**2 - 4**2) * 2
        require(abs(shape.Volume - vol) < 1e-5, "Analytical stack check failed")
        yield name, shape, vol


def measure_stack(doc):
    remaining = [solid for _, _, result, _ in bodies(doc) for solid in result.Solids]
    require(
        len(remaining) == 3 and len(doc.model.parts) == 1,
        "The three solids must share a single definition",
    )
    checks = []
    for name, ref, expected in analytical_stack():
        source = metrics(ref)
        actual = min(
            remaining, key=lambda s: dist(metrics(s)["center"], source["center"])
        )
        remaining.remove(actual)
        values = metrics(actual)
        gap = dist(values["center"], source["center"])
        dv = abs(expected - values["volume"])
        deviation = abs(actual.cut(ref, 1e-5).Volume) + abs(
            ref.cut(actual, 1e-5).Volume
        )
        require(
            values["valid"] and gap < 1e-5 and dv < 1e-4 and deviation < 1e-4,
            "Incorrect hole geometry in " + name,
        )
        checks.append(
            dict(
                body=name,
                expected_mm3=expected,
                observed_mm3=values["volume"],
                center_error_mm=gap,
                symmetric_difference_mm3=deviation,
            )
        )
    return checks


STAGE = (("AP242", "in", "stage"), ("AP214", "mm", "stage"), ("AP203", "mm", "stage"))


def measure_stage(doc, source):
    from collections import Counter

    model = doc.model
    require(
        len(model.parts) == 6 and len(model.occurrences) == 7,
        "Assembly structure changed",
    )
    require(
        sorted(Counter(v["definition"] for v in model.occurrences.values()).values())
        == [1, 1, 1, 2, 2],
        "Shared support or rail split",
    )
    frames = {k: f for k, f in model.world.items() if k}
    mapping = {}
    translation = rotation = 0
    for k, ref in source.model.world.items():
        if not k:
            continue
        path = min(frames, key=lambda p: dist(frames[p].o, ref.o))
        f = frames.pop(path)
        mapping[k] = path
        translation = max(translation, dist(f.o, ref.o))
        rotation = max(rotation, dist(f.x, ref.x), dist(f.y, ref.y), dist(f.z, ref.z))
    require(translation < 1e-5 and rotation < 1e-7, "Component placement error")
    for k, key in mapping.items():
        for other, path in mapping.items():
            require(
                (source.model.owners[k] == source.model.owners[other])
                == (model.owners[key] == model.owners[path]),
                "Definition reused on wrong component",
            )
    remaining = [(uid, s, metrics(s)) for uid, _, s, _ in bodies(doc)]
    require(len(remaining) == 8, "Missing or extra body")
    checked = []
    for uid, name, ref, _ in bodies(source):
        expected = metrics(ref)
        row = min(remaining, key=lambda r: dist(r[2]["center"], expected["center"]))
        remaining.remove(row)
        actual, solid, values = row
        require(
            actual.partition("@")[0] == mapping[uid.partition("@")[0]],
            "Solid belongs to wrong occurrence",
        )
        center = dist(values["center"], expected["center"])
        volume = abs(values["volume"] - expected["volume"])
        err = abs(solid.cut(ref, 1e-5).Volume) + abs(ref.cut(solid, 1e-5).Volume)
        require(
            values["valid"]
            and values["solid_count"] == 1
            and err < 1e-4
            and volume < 1e-4
            and center < 1e-5,
            "Geometry error in " + name,
        )
        checked.append(
            dict(
                body=name,
                volume_error_mm3=volume,
                center_error_mm=center,
                symmetric_difference_mm3=err,
            )
        )
    return dict(
        max_translation_error_mm=translation,
        max_axis_vector_error=rotation,
        solids=checked,
    )


def build(case):
    if case == "extract":
        return extraction.fixture()
    if case in ("withpaths", "parts"):
        return moves.fixture()
    if case == "series":
        return three_plates()
    if case == "stage":
        from assembly.kinematics.stage_example import stage

        return stage()
    raise ValueError("Unknown test case")


def check(path, protocol, units, case, source):
    d, report = Document.from_step(path)
    try:
        require(
            (report["schema"], report["source_units"]) == (protocol, units),
            "Unexpected schema or units",
        )
        return dict(
            schema=protocol,
            units=units,
            definitions=len(d.model.parts),
            occurrences=len(d.model.occurrences),
            solids=report["solids"],
            items=sum(len(v.outputs) for v in d.model.parts.values()),
            volume_mm3=report["volume_mm3"],
            **(
                {
                    "trim_recovery": [
                        w
                        for w in report["warnings"]
                        if w.startswith("Rebuilt missing parameter curves")
                    ]
                }
                if case == "extract"
                else {}
            ),
            comparisons=measure_stack(d)
            if case == "series"
            else measure_stage(d, source)
            if case == "stage"
            else extraction.measure(d)
            if case == "extract"
            else moves.measure(d, case),
        )
    finally:
        d.close()


def compare(folder, cases):
    results = []
    for protocol, units, kind in cases:
        trial = folder / f"{protocol}-{units}-{kind}"
        original = trial / "Guide.step"
        returned = trial / "Returned.step"
        require(
            Table(original).own_profile and not Table(returned).own_profile,
            "Use an independent STEP translator",
        )
        native = list(trial.glob("*.prt"))
        require(
            len(native) == (6 if kind == "stage" else 1)
            and all(f.stat().st_size for f in native),
            "Unexpected native file count",
        )
        source = build(kind)
        try:
            if kind == "series":
                measure_stack(source)
            sent = check(original, protocol, units, kind, source)
            received = check(returned, "AP214", units, kind, source)
        finally:
            source.close()
        results.append(
            dict(
                case=kind,
                native_files=len(native),
                input_sha256=sha256(original.read_bytes()).hexdigest(),
                return_sha256=sha256(returned.read_bytes()).hexdigest(),
                sent=sent,
                received=received,
            )
        )
    return dict(
        date=datetime.now(timezone.utc).date().isoformat(),
        reference="NX 2406.1700",
        runtime=list(App.Version()[:4]),
        occt=Part.OCC_VERSION,
        boolean_fuzzy_mm=1.0e-5,
        method="STEP in, NX native part, full load, AP214 out and independent face measurements."
        if cases == extraction.CASES
        else "STEP in, NX native parts, full load, AP214 out and independent solid comparison.",
        limits="Surface area, trim loops, center of mass, hole circumference and fillet radius. Labels and surface parameterization may change."
        if cases == extraction.CASES
        else "Rigid copies. Mixed output labels can change. Free paths are exported only on request. No feature history on return."
        if cases == moves.MOVES
        else "STEP represents the solved pose. Names or colors can change. No motion history, mates or symbolic thread transfer."
        if cases == STAGE
        else "The pilots are geometric. The symbolic thread is not transferred. NX split the one three-solid history output into three items in one part. No edit history, constraint or label fidelity claim.",
        results=results,
    )


def prepare(folder, cases):
    folder.mkdir(exist_ok=False, parents=True)
    for protocol, units, kind in cases:
        trial = folder / f"{protocol}-{units}-{kind}"
        trial.mkdir()
        d = build(kind)
        try:
            d.export_step(
                trial / "Guide.step",
                schema=protocol,
                units=units,
                include_curves=kind == "withpaths",
            )
        finally:
            d.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--prepare", action="store_true")
    study = parser.add_mutually_exclusive_group()
    study.add_argument("--stage", action="store_true")
    study.add_argument("--moves", action="store_true")
    study.add_argument("--extract", action="store_true")
    args = parser.parse_args()
    cases = (
        extraction.CASES
        if args.extract
        else moves.MOVES
        if args.moves
        else STAGE
        if args.stage
        else SERIES
    )
    if args.prepare:
        prepare(args.folder, cases)
        return
    report = compare(args.folder, cases)
    suffix = (
        "extract"
        if args.extract
        else "moves"
        if args.moves
        else "stage"
        if args.stage
        else "series"
    )
    target = Path(__file__).resolve().parents[1] / f"docs/evidence/nx2406-{suffix}.json"
    target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print("Validated", len(report["results"]), "independent returns")


if __name__ == "__main__":
    main()
