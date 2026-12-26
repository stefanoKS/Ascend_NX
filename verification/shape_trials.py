"""F014. Compare independent STEP returns of mechanical parts, sweeps, and curves."""

import FreeCAD as App
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from math import cos, sin, pi, dist
import argparse
import json

import Part
from exchange._p21 import Table
from .protocols import require
from pathlib import Path
from assembly.kinematics.loops_example import four_bar
from core.model import Document
from core.inspect_design import bodies, metrics
from core.organize import rename


def curves(mixed=False):
    d = Document()
    d.commit(rename(d, "", "Wire study"))
    d.create("curve_line", "Rail", x=0, y=0, z=0, x2=40, y2=30, z2=0)
    d.create("curve_circle", "Profile", x=10, y=20, z=15, radius=6)
    d.create("curve_arc", "Turn", x=10, y=-10, z=4, radius=10, start=0, end=90)
    d.create(
        "sketch",
        "Loop",
        plane="ABS.XY",
        elements=[dict(type="rectangle", x=60, y=40, width=20, height=10)],
    )
    if mixed:
        d.create("block", "Base", length=20, width=10, height=2, z=-3)
    return d


def measure_curves(doc, source, report):
    def paths(d):
        return [
            (uid, d.active.shapes[uid])
            for uid in d.active.outputs
            if not d.active.shapes[uid].Faces
        ]

    def deviation(a, b):
        return max(
            Part.Vertex(pos).distToShape(b)[0] for e in a.Edges for pos in e.discretize(Number=17)
        )

    actual = paths(doc)
    expected = paths(source)
    require(
        report["curve_edges"] == 7 and len(actual) == len(expected) == 4,
        "Expected seven free edges in four independent paths",
    )
    errors = []
    contour = None
    for _, ref in expected:
        uid, shape = min(actual, key=lambda row: abs(row[1].Length - ref.Length))
        actual.remove((uid, shape))
        require(len(shape.Edges) == len(ref.Edges), "Curve segmentation changed")
        require(abs(shape.Length - ref.Length) < 1.0e-5, "Curve length changed")
        gap = max(deviation(ref, shape), deviation(shape, ref))
        errors.append(gap)
        if len(shape.Edges) == 4:
            contour = uid
    require(max(errors) < 1.0e-5, "Curve point samples did not match")
    uid = doc.create("extrude", "Test section", section=contour, end="5 mm")
    volume = doc.active.shapes[uid].Volume
    require(abs(volume - 1000) < 1.0e-4, "Imported closed section is unusable")
    doc.undo()
    return dict(
        free_edges=report["curve_edges"],
        paths=len(expected),
        length_mm=report["curve_length_mm"],
        sample_count=2 * 17 * report["curve_edges"],
        max_error_mm=max(errors),
        extrusion_mm3=volume,
    )


def specimen(kind):
    if kind in ("paths", "paths_and_stock"):
        return curves(kind == "paths_and_stock")
    if kind == "linkage":
        return four_bar(53)
    d = Document()
    try:
        d.commit(
            rename(
                d,
                "",
                {"vane": "Twist strip", "rotor": "Twisted shaft", "mixed": "Assembly blank"}[kind],
            )
        )
        g = d.create("curve_line", "Centerline", z2=80)
        if kind != "rotor":
            r = d.create("curve_line", "Width", x=-5, x2=5, z2=0)
            d.create(
                "sweep", "Vane", section=r, guide=g, placement="On guide", twist=90, output="Sheet"
            )
        else:
            r = d.create(
                "sketch",
                "Bar section",
                elements=[dict(type="rectangle", x=-5, y=-2, width=10, height=4)],
            )
            d.create("sweep", "Rotor", section=r, guide=g, placement="On guide", twist=90)
        if kind == "mixed":
            d.create("block", "Base", length=25, width=10, height=5, x=-10, y=-5, z=-6)
            d.create("cylinder", "Pin", diameter=8, height=60, x=20)
        return d
    except Exception:
        d.close()
        raise


CASES = (
    ("AP242", "mm", "linkage"),
    ("AP214", "mm", "rotor"),
    ("AP242", "in", "vane"),
    ("AP242", "mm", "mixed"),
    ("AP214", "in", "paths"),
    ("AP242", "mm", "paths_and_stock"),
    ("AP203", "mm", "paths_and_stock"),
)


def directory(folder, protocol, unit, kind):
    label = "blank" if kind == "mixed" else kind
    return folder / f"{protocol}-{unit}-{label}"


def generate(folder):
    folder.mkdir(parents=True, exist_ok=False)
    for protocol, unit, kind in CASES:
        target = directory(folder, protocol, unit, kind)
        target.mkdir()
        source = specimen(kind)
        try:
            source.export_step(
                target / "Guide.step",
                schema=protocol,
                units=unit,
                include_curves=kind.startswith("paths"),
            )
        finally:
            source.close()


def pin_error(shape, center):
    """Independently check both tapers, shoulder, bore wall, floor and end faces."""
    x, y, z = center
    z = 5 if z > 7 else 0
    section = (
        (0, 0),
        (2, 0),
        (4.2, 0),
        (4.6, 0.25),
        (5, 0.5),
        (5, 5),
        (5, 9.5),
        (4.6, 9.75),
        (4.2, 10),
        (3, 10),
        (2, 10),
        (2, 9.5),
        (2, 9),
        (1, 9),
        (0, 9),
    )
    skin = Part.makeCompound(shape.Faces)
    gaps = []
    for i in range(8):
        a = 2 * pi * i / 8
        for r, h in section:
            point = App.Vector(x + r * cos(a), y + r * sin(a), z + h)
            gaps.append(Part.Vertex(point).distToShape(skin)[0])
    require(max(gaps) < 1e-5, "Pin section moved away from its designed boundary")
    return dict(probes=len(gaps), max_error_mm=max(gaps))


def twist_error(shape, solid):
    """Distance to theoretical straight sections, including the middle of each edge."""
    surface = Part.makeCompound(shape.Faces)
    points = (
        [(x, y) for x in (-5, 0, 5) for y in (-2, 0, 2) if (x, y) != (0, 0)]
        if solid
        else [(x, 0) for x in (-5, -2.5, 0, 2.5, 5)]
    )
    gaps = []
    for i in range(17):
        a = pi * i / 32
        for x, y in points:
            v = Part.Vertex(App.Vector(x * cos(a) - y * sin(a), x * sin(a) + y * cos(a), 5 * i))
            gaps.append(v.distToShape(surface)[0])
    error = max(gaps)
    require(error < 0.001, f"Sweep departs from expected sections by {error:.7g} mm")
    return dict(probes=len(gaps), max_error_mm=error)


def measure(path, protocol, unit, kind, source):
    d, report = Document.from_step(path)
    try:
        require(
            (report["schema"], report["source_units"]) == (protocol, unit),
            "Protocol or unit mismatch",
        )
        groups = sorted(Counter(c["definition"] for c in d.model.occurrences.values()).values())
        require(
            groups == ([1, 1, 2, 4] if kind == "linkage" else []),
            "Changed assembly structure or sharing",
        )
        n = 5 if kind == "linkage" else 1
        require(len(d.model.parts) == n, "Missing or extra definitions")
        targets = [
            (reference["name"], shape, metrics(shape)) for _, _, shape, reference in bodies(d)
        ]
        originals = [(name, shape) for _, name, shape, _ in bodies(source)]
        require(len(targets) == len(originals), "Lost an independent body")
        comparisons = []
        for name, ref in originals:
            m = metrics(ref)
            row = min(targets, key=lambda r: dist(r[2]["center"], m["center"]))
            targets.remove(row)
            label, shape, test = row
            require(
                test["valid"] and m["solid_count"] == test["solid_count"],
                "Solid or sheet type changed",
            )
            gap = dist(test["center"], m["center"])
            da = abs(m["area"] - test["area"])
            dv = abs(m["volume"] - test["volume"])
            require(gap < 1e-5 and dv < 1e-4 and da < 1e-4, "Change in placed geometry of " + name)
            fields = dict(body=name, center_error_mm=gap, area_error_mm2=da, volume_error_mm3=dv)
            if kind == "rotor" or not m["solid_count"]:
                fields.update(twist_error(shape, bool(m["solid_count"])))
            else:
                # Returned conical pin faces have a 1e-5 mm model tolerance. With
                # a tighter fuzzy value OCCT can report an entire coincident pin
                # in A-B while returning empty B-A and full common volume.
                fuzz = 1e-5
                err = abs(shape.cut(ref, fuzz).Volume) + abs(ref.cut(shape, fuzz).Volume)
                fields["boolean_fuzzy_mm"] = fuzz
                if name.endswith("Turned pin"):
                    fields.update(pin_error(shape, m["center"]))
                require(err < 1e-4, "Solid symmetric difference exceeds tolerance")
                fields["symmetric_difference_mm3"] = err
            if kind == "mixed":
                require(label == name.split(" / ")[-1], "Mixed part lost a body label")
            comparisons.append(fields)
        return dict(
            schema=protocol,
            units=unit,
            definitions=n,
            occurrences=len(d.model.occurrences),
            uses=groups,
            solids=report["solids"],
            sheets=report["sheets"],
            volume_mm3=report["volume_mm3"],
            area_mm2=report["area_mm2"],
            comparisons=comparisons,
            transfer_notes=report["warnings"],
            **(dict(curves=measure_curves(d, source, report)) if kind.startswith("paths") else {}),
        )
    finally:
        d.close()


def inspect(folder):
    results = []
    for protocol, unit, kind in CASES:
        trial = directory(folder, protocol, unit, kind)
        original = trial / "Guide.step"
        returned = trial / "Returned.step"
        src, dst = Table(original), Table(returned)
        require(src.own_profile and not dst.own_profile, "Expected an independent STEP return")
        native = list(trial.glob("*.prt"))
        require(
            len(native) == (5 if kind == "linkage" else 1)
            and all(f.stat().st_size for f in native),
            "Unexpected native part count",
        )
        source = specimen(kind)
        try:
            measure(original, protocol, unit, kind, source)
            data = measure(returned, "AP214", unit, kind, source)
        finally:
            source.close()
        results.append(
            dict(
                case=kind,
                input_schema=protocol,
                input_units=unit,
                native_files=len(native),
                input_sha256=sha256(original.read_bytes()).hexdigest(),
                return_sha256=sha256(returned.read_bytes()).hexdigest(),
                returned=data,
            )
        )
    return dict(
        date=datetime.now(timezone.utc).date().isoformat(),
        reference="NX 2406.1700",
        runtime=list(App.Version()[:4]),
        occt=Part.OCC_VERSION,
        method="Import each specimen as one product structure in NX. Fully load and re-export the displayed model as AP214 in the same units.",
        scope="Local synthetic geometry and hierarchy. Measures do not assess native feature or constraint transfer, per-face appearance, PMI or other translators.",
        acceptance="Preserve body and product counts, sharing and all three mixed-part labels. Center errors <1e-5 mm. Area and volume errors <1e-4 in mm squared and cubed. Analytic solid symmetric differences <1e-4 cubic mm at 1e-5 mm Boolean tolerance. Pin surface probes <1e-5 mm. Twisted section surface probes <0.001 mm at 17 stations. Curve samples and length errors <1e-5 mm, imported rectangular path extrudes to 1000 cubic mm.",
        results=results,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    if args.prepare:
        generate(args.folder)
        print(
            "Prepared seven specimens. See docs/EXCHANGE.md for the independent return procedure."
        )
        return
    data = inspect(args.folder)
    dest = Path(__file__).resolve().parents[1] / "docs/evidence/nx2406-shapes.json"
    dest.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    print("Checked seven external shape returns against freshly generated native designs.")


if __name__ == "__main__":
    main()
