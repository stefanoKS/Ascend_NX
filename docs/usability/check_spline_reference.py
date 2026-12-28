"""Compare the actual Ascend through-point and pole curves with local NX 2406 measurements.

Use python -IB -X utf8 docs/usability/check_spline_reference.py on a prepared
checkout. Each run writes a fresh private report and requires no NX runtime.
"""
import sys

if __name__ == "__main__" and sys.argv[1:2] == ["--worker"]:
    # The host resets __main__ on initialization, before the remaining imports.
    import FreeCAD

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, mkdtemp


def points(family, n):
    from math import cos, sin

    if family in ("irregular", "poles"):
        return [
            [0, 0, 5], [6.00486019824, -7.99635254348, 5], [0, -20, 5],
            [8, -24, 5], [9, -36, 5], [-5, -41, 5], [1, -51, 5], [3, -54, 5],
            [-8, -59, 5], [-4, -66, 5], [4, -70, 5], [7, -71, 5],
        ][:n]
    result = []
    for i in range(n):
        t = i / (n - 1)
        if family == "spatial":
            pt = [23*cos(4.7*t), 17*sin(4.7*t), 28*t + 2*sin(9*t)]
        elif family == "wave":
            pt = [55*t, 6*sin(9*t) + 2*cos(17*t), 0]
        elif family == "zigzag":
            pt = [3*i + .65*sin(1.05*i), (1.1 + .4*cos(2.2*i))*(-1)**i, (i % 3)/5]
        elif family == "parabola":
            pt = [55*t**1.3, 42*(t - .4)**2, 9*t]
        elif family == "turn":
            pt = [45*t + 2*cos(12*t), 39*sin(2.69*t), 4*sin(5.5*t)]
        elif family == "diagonal":
            pt = [i*2.7, 2*sin(i*1.1), 5*cos(i*.84)]
        elif family.startswith("steps "):
            dx, height = map(float, family.split()[1].split(","))
            pt = [dx*i, height*(-1)**i, 0]
        elif family == "equal":
            pt = [3*i, (-1)**i, 0]
        else:
            raise ValueError(f"Unknown family {family}")
        result.append(pt)
    return result


def measure(family, count, reference):
    from core.model import Document
    from math import dist

    coords = points(family, count)
    poles = family == "poles"
    d = Document("mm")
    try:
        args = {"method": "By poles"} if poles else dict(
            method="Through points", spacing_rule="Chord", balanced_knots=True)
        uid = d.create("studio_spline", "Trial", degree=5, points=coords, **args)
        edge, = d.active.shapes[uid].Edges
        edge.check(True)
        curve = edge.Curve
        assert curve.Degree == 5 and curve.NbPoles == reference["poles"]
        assert not curve.isRational() and not curve.isPeriodic()
        assert curve.getMultiplicities() == [6] + [1] * (curve.NbPoles - 6) + [6]
        if poles:
            deviation = max(dist(site, pole) for site, pole in zip(coords, curve.getPoles(), strict=True))
        else:
            offsets = [0.]
            for first, second in zip(coords, coords[1:]):
                offsets.append(offsets[-1] + dist(first, second))
            deviation = max(dist(site, edge.valueAt(offset / offsets[-1]))
                            for site, offset in zip(coords, offsets, strict=True))
        assert deviation < 1.e-7, (family, count, deviation)
        interior = curve.getKnots()[1:-1]
        comparison = reference["interior_knots"]
        assert len(interior) == len(comparison)
        delta = max((abs(a-b) for a, b in zip(interior, comparison)), default=0.)
        gaps = [dist(pt, edge.valueAt(t)) for t, pt in reference["samples"]]
        return dict(count=count, degree=curve.Degree, poles=curve.NbPoles, length_mm=edge.Length,
                    nx_length_mm=reference["length_mm"], error_mm=edge.Length-reference["length_mm"],
                    max_site_error_mm=deviation, max_knot_difference=delta,
                    max_sample_gap_mm=max(gaps),
                    view_knots=interior,
                    view_poles_mm=[[round(c, 8) for c in p] for p in curve.getPoles()])
    finally:
        d.close()


def worker(base, output):
    from core.model import Document
    from verification.snapshot import fingerprint

    source = fingerprint(base)
    reference = base / "docs/usability/evidence/U21-nx2406.json"
    observed = json.loads(reference.read_text(encoding="utf8"))
    series = {}
    for family, records in observed["series"].items():
        series[family] = []
        for n, row in records.items():
            row["samples"] = list(zip(observed["sample_parameters"], row["xyz_mm"], strict=True))
            series[family].append(measure(family, int(n), row))
        print(family, len(series[family]), "curves", flush=True)
    for count in observed["by_poles_minimum"]["insufficient_counts"]:
        d = Document("mm")
        try:
            before = d.state(), d.depth
            try:
                d.create("studio_spline", "Too few poles", method="By poles", degree=5,
                         points=points("poles", count))
            except ValueError:
                assert (d.state(), d.depth) == before
            else:
                raise AssertionError("By Poles accepted too few inputs")
        finally:
            d.close()

    assert fingerprint(base) == source
    groups = {key: [key] for key in series}
    groups["all"] = list(series)
    groups["first"] = observed["initial_set"]
    groups["six_families"] = [key for key in groups["first"] if key not in ("equal", "irregular", "poles")]
    groups["held_back"] = observed["independent_set"]
    groups["tie_study"] = observed["tie_study"]
    groups["new_controls"] = observed["control_set"]
    assert sorted(groups["first"] + groups["tie_study"] + groups["new_controls"]) == sorted(series)
    summary = {}
    for title, names in groups.items():
        cases = [case for name in names for case in series[name]]
        errors = [abs(case["error_mm"]) for case in cases]
        summary[title] = dict(cases=len(cases), lengths_within_1um=sum(e <= .001 for e in errors),
                              max_length_error_mm=max(errors),
                              max_site_error_mm=max(case["max_site_error_mm"] for case in cases),
                              sampled_points=len(cases) * len(observed["sample_parameters"]),
                              max_sample_gap_mm=max(case["max_sample_gap_mm"] for case in cases),
                              knots_within_1e_10=sum(case["max_knot_difference"] <= 1.e-10 for case in cases))
    report = dict(source_sha256=source, reference=reference.name, summary=summary,
                  checks="Through points use chord stations. By poles uses the pole positions. "
                         "Each order, pole count, geometry and input position was checked. "
                         "Length, knot and five interior sample differences are reported separately. "
                         "Rounded poles are for the review illustration only.",
                  rejected_insufficient_pole_sets=4, series=series)
    with output.open("x", encoding="utf8", newline="\n") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print("Measured", summary["all"], flush=True)
    all_cases = summary["all"]
    assert all_cases["cases"] == all_cases["lengths_within_1um"] == all_cases["knots_within_1e_10"]
    assert all_cases["max_sample_gap_mm"] < 1.e-6


def main():
    base = Path(__file__).resolve().parents[2]
    if not __debug__:
        raise ValueError("Enable assertions for the reference check.")
    if sys.argv[1:] and sys.argv[1] == "--worker":
        sys.path[:0] = [str(base / "src"), str(base)]
        worker(base, Path(sys.argv[2]))
        return
    runtime = base / ".runtime/FreeCAD_26.3-Windows-x86_64"
    root = base / ".runtime/checks"
    root.mkdir(parents=True, exist_ok=True)
    output = Path(mkdtemp(prefix="spline-", dir=root)) / "measurements.json"
    print("Local results", output, flush=True)
    with TemporaryDirectory(dir=root) as home:
        env = dict(os.environ, FREECAD_USER_HOME=home, APPDATA=home, LOCALAPPDATA=home,
                   PATH=str(runtime / "bin") + os.pathsep + os.environ["PATH"])
        subprocess.run([str(runtime / "bin/python.exe"), "-IB", "-X", "utf8", str(Path(__file__).resolve()),
                        "--worker", str(output)], cwd=base, env=env, check=True)


if __name__ == "__main__":
    main()
