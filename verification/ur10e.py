"""Second verification. All supplied STEP and native CAD files stay private.

Use run.cmd benchmark-ur10e source.zip [ready.FCStd] [report.json].
The JSON contains measurements only. There is no robot connection.
"""
import FreeCAD  # Import first when using the embedded interpreter.
from datetime import datetime, timezone
from hashlib import sha256
import json
from math import cos, degrees, dist, pi, radians, sin, atan2
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
import Part
from scipy.spatial.transform import Rotation
from assembly.ur10e import AS_SUPPLIED, NAMES, READY, LIMITS
from assembly.ur10e_step import COUNTS, flange_center, from_step
from assembly.kinematics.tool_ik import inspect_chain, solve_tip
from core.frames import ABS, Frame
from core.model import Document
from .snapshot import ROOT

TARGET = (-650., -320., 390.)
FREE = (-600., -350., 550.)
TCP = Frame((8., -5., 100.)).offset((0., 0., 0.), (radians(12), 0., radians(-9)))
TOL = 1e-5


def check(valid, message):
    if not valid:
        raise AssertionError(message)


def dh(angles, *, wrist=119.85, upper=612.7):
    """Independent standard DH transform, using UR's table in millimetres."""
    a = (0, -upper, -571.55, 0, 0, 0)
    d = (180.7, 0, 0, 174.15, wrist, 116.55)
    alpha = (pi/2, 0, 0, pi/2, -pi/2, 0)
    result = np.eye(4)
    for angle, length, offset, twist in zip(angles, a, d, alpha, strict=True):
        u, v = cos(radians(angle)), sin(radians(angle))
        c, s = cos(twist), sin(twist)
        result = result @ np.array(((u, -v*c, v*s, length*u),
                                    (v, u*c, -u*s, length*v),
                                    (0., s, c, offset),
                                    (0., 0., 0., 1.)))
    return result


def matrix(f):
    m = np.eye(4)
    m[:3, :3] = np.array((f.x, f.y, f.z)).T
    m[:3, 3] = f.o
    return m


def delta(a, b):
    angle = Rotation.from_matrix(a[:3, :3].T @ b[:3, :3]).magnitude()
    return dist(a[:3, 3], b[:3, 3]), degrees(angle)


def tip_id(doc):
    return doc.design[doc.target]["components"][-1]["id"]


def joints(doc):
    """Measure each assembly joint directly from the two placed definition CSYSs."""
    root = doc.design[doc.target]
    links = root["components"]
    check(tuple(c["name"] for c in links) == NAMES, "Lost one or more named links")
    check([bool(c.get("fixed")) for c in links] == [True] + [False]*6, "Base must be fixed")
    check(len(root["mates"]) == 6, "Expected six constraints")
    check(len(doc.active.poses) == 7, "Missing active component")
    check(len({c["definition"] for c in links}) == 7, "Lost a link definition")

    def absolute(c, key):
        part = doc.model.parts[c["definition"]]
        f = ABS if key == "ABS.Z" else part.frames[key.removesuffix(".Z")]
        return matrix(doc.active.poses[c["id"]]) @ matrix(f)

    results = []
    for i, (m, limit) in enumerate(zip(root["mates"], LIMITS, strict=True)):
        p, c = links[i:i+2]
        check(m["kind"] == "Hinge" and m["reference"] == p["id"] and m["moving"] == c["id"],
              f"Wrong parent or child at J{i+1}")
        drive = m["motion"]
        angle = drive["value"]
        check(drive["kind"] == "Driver" and (drive["minimum"], drive["maximum"]) == (-limit, limit)
              and -limit <= angle <= limit, "Joint travel exceeded")
        a, b = absolute(p, m["remote"]), absolute(c, m["local"])
        u = a[:3, :3].T @ b[:3, :3]
        actual = degrees(atan2(u[1, 0], u[0, 0]))
        phase = abs((angle-actual+180) % 360-180)
        gap, tilt = dist(a[:3, 3], b[:3, 3]), dist(a[:3, 2], b[:3, 2])
        check(max(gap, tilt, phase) < TOL, f"Axis or angle mismatch at J{i+1}")
        results.append(dict(joint=i+1, link=c["name"], degrees=angle, limit_deg=limit,
                            gap_mm=gap, axis_vector_error=tilt, phase_error_deg=phase))
    return results


def validate_pose(doc, offsets=None):
    rows = joints(doc)
    angles = [row["degrees"] for row in rows]
    f = matrix(doc.active.poses[tip_id(doc)])
    position, angle = delta(f, dh(angles, **(offsets or {})))
    nominal, _ = delta(f, dh(angles))
    check(position < TOL and angle < TOL and nominal < .01, "Independent DH mismatch")
    return dict(angles_deg=angles, flange_mm=f[:3, 3].tolist(),
                dh_error_mm=position, dh_error_deg=angle, nominal_error_mm=nominal,
                largest_gap_mm=max(row["gap_mm"] for row in rows),
                largest_angle_error_deg=max(row["phase_error_deg"] for row in rows))


def place(doc, angles):
    graph = doc.design
    for mate, value in zip(graph[doc.target]["mates"], angles, strict=True):
        mate["motion"]["value"] = value
    doc.commit(doc.plan_design(graph))


def request(doc, xyz, offsets=None, *, tool=ABS, free=False, rotate=False):
    tip = tip_id(doc)
    current = inspect_chain(doc, tip, tool).current
    target = Frame(xyz, current.x, current.y, current.z)
    if rotate:
        target = target.offset((0, 0, 0), (radians(3), radians(2), radians(-4)))
    previous, count = doc.state(), doc.depth
    solution = solve_tip(doc, tip, target, tool=tool, position_only=free)
    check(doc.state() == previous and doc.depth == count, "Preview mutated project")
    doc.commit(solution.plan)
    check(doc.depth == count+1, "Expected one undo record")
    pose = validate_pose(doc, offsets)
    actual = matrix(doc.active.poses[tip]) @ matrix(tool)
    distance, angle = delta(actual, matrix(target))
    check(distance < .01 and (free or angle < .001), "Tip missed target")
    after = doc.state()
    doc.undo()
    check(doc.state() == previous, "Undo did not restore the previous pose")
    doc.redo()
    check(doc.state() == after, "Redo did not restore the solved pose")
    return dict(pose, target_mm=list(xyz), tool=matrix(tool).tolist(),
                target_matrix=matrix(target).tolist(), position_only=free,
                solved_tcp_mm=actual[:3, 3].tolist(), error_mm=distance, error_deg=angle,
                evaluations=solution.iterations, singular=bool(solution.singular),
                preview_unchanged=True, undo_redo=True)


def exercise(doc, offsets=None):
    """Move every driver independently. Reject bad travel and unreachable points."""
    base = doc.state()
    home = validate_pose(doc, offsets)
    check(tuple(home["angles_deg"]) == READY, "Expected the benchmark start angles")
    result = dict(ready=home, joints=joints(doc), individual=[])
    for i in range(6):
        q = list(READY)
        q[i] += 7
        place(doc, q)
        pose = validate_pose(doc, offsets)
        check(pose["angles_deg"] == q, "Only the chosen joint should change")
        result["individual"].append(pose)
        doc.undo()
        check(doc.state() == base, "Driver undo changed a different link")
    tip = tip_id(doc)
    place(doc, AS_SUPPLIED)
    source = validate_pose(doc, offsets)
    chain = inspect_chain(doc, tip)
    source["singular"] = bool(solve_tip(doc, tip, chain.current).singular)
    check(source["singular"], "The straight wrist must report a singularity")
    result["source_pose"] = source
    doc.undo()
    for key, operation in (
        ("unreachable", lambda: solve_tip(doc, tip, Frame((5000, 0, 0)), position_only=True)),
        ("limit", lambda: place(doc, (12, -78, 181, -114, -87, 15))),
    ):
        count = doc.depth
        try:
            operation()
        except ValueError as error:
            result[key] = str(error)
        else:
            raise AssertionError("Accepted " + key)
        check(doc.state() == base and doc.depth == count, key+" changed the assembly")
    result["position_only"] = request(doc, FREE, offsets, free=True)
    doc.undo()
    result["offset_tcp"] = request(doc, (-660., -290., 370.), offsets, tool=TCP, rotate=True)
    doc.undo()
    check(doc.state() == base, "Did not return to start")
    result["fixed_orientation"] = request(doc, TARGET, offsets)
    return result


def geometry(doc, source, target=None):
    """Use the reloaded B-rep, including the manufactured rim, as the final witness."""
    links = doc.design[doc.target]["components"]
    shapes = [list(doc.model.parts[c["definition"]].shapes.values()) for c in links]
    counts = tuple(sum(len(s.Solids) for s in part) for part in shapes)
    check(counts == COUNTS, "Native save changed the link solids")
    volume = sum(s.Volume for part in shapes for s in part)
    ratio = abs(volume / source["volume_mm3"] - 1)
    check(ratio < 1e-6, "Native volume differs from STEP")
    rim = flange_center(shapes[-1][0])
    check(dist(rim, (0, 0, 0)) < TOL, "Flange origin changed")
    actual = doc.active.poses[links[-1]["id"]].point(rim)
    error = dist(actual, target) if target is not None else None
    check(error is None or error < .01, "Measured rim missed target after native reopen")
    return dict(solids=sum(counts), volume_mm3=volume, relative_volume_change=ratio,
                rim_mm=actual, rim_error_mm=error)


def implementation():
    """Include a source digest for the importer, solver, CAD core and benchmark."""
    files = [Path(__file__)]
    for folder in ("core", "exchange", "assembly"):
        files.extend(sorted((ROOT / "src" / folder).rglob("*.py")))
    h = sha256()
    for f in files:
        h.update(f.resolve().relative_to(ROOT).as_posix().encode()+b"\0")
        h.update(f.read_bytes().replace(b"\r\n", b"\n")+b"\0")
    return h.hexdigest()


def benchmark(source, ready, solved):
    tick = perf_counter()
    timings = {}

    def log(s):
        elapsed = round(perf_counter()-tick, 3)
        print(f"{elapsed:8.3f} s  {s}", flush=True)
        timings[s] = elapsed

    start = datetime.now(timezone.utc).isoformat(timespec="seconds")
    software = implementation()
    log("Inspecting source")
    doc, info = from_step(source, progress=log)
    try:
        raw = info["step"]
        offsets = dict(wrist=info["wrist_offset_mm"],
                       upper=info["axes"][2]["center_mm"][1]-info["axes"][1]["center_mm"][1])
        check(not raw["failed_entities"] and not raw["repairs"], "Unexpected STEP repair or loss")
        validate_pose(doc, offsets)
        log("Saving constrained assembly")
        doc.save(ready)
        before = doc.state()
    finally:
        doc.close()
    log("Reopening start pose")
    doc = Document.open(ready)
    try:
        check(doc.state() == before, "Native start pose differs")
        initial = geometry(doc, raw)
        log("Measuring six degrees of motion and three tip targets")
        result = exercise(doc, offsets)
        log("Saving solved assembly")
        doc.save(solved)
        after = doc.state()
    finally:
        doc.close()
    log("Reopening solved pose")
    doc = Document.open(solved)
    try:
        check(doc.state() == after, "Native target pose differs")
        final = geometry(doc, raw, TARGET)
        final["pose"] = validate_pose(doc, offsets)
    finally:
        doc.close()
    check(implementation() == software, "Source changed during verification")
    log("Verified")
    return dict(started_utc=start, elapsed_s=timings, modules_sha256=software,
                freecad=FreeCAD.Version()[:4], occt=Part.OCC_VERSION,
                source=info, start_reopened=initial, tests=result, target_reopened=final)


def destinations(ready, report):
    ready, report = Path(ready).resolve(), Path(report).resolve()
    if ready.suffix.lower() != ".fcstd" or report.suffix.lower() != ".json":
        raise ValueError("Choose a native .FCStd file and .json report")
    solved = ready.with_name(ready.stem+"-target.FCStd")
    for dest in (ready, solved, report):
        if dest.exists():
            raise FileExistsError(f"Choose a new output, {dest.name} already exists")
    return ready, solved, report


def main():
    import os
    import shutil
    import subprocess
    from .snapshot import sources, fingerprint
    frozen = len(sys.argv) == 5 and sys.argv[4] == "--snapshot"
    if not frozen and not 2 <= len(sys.argv) <= 4:
        raise ValueError("Use run.cmd benchmark-ur10e source.zip [ready.FCStd] [report.json]")
    source = Path(sys.argv[1]).resolve(strict=True)
    ready = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT/"local-models"/"UR10e.FCStd"
    report = Path(sys.argv[3]) if len(sys.argv) > 3 else ready.with_suffix(".json")
    ready, solved, report = destinations(ready, report)
    if not frozen:
        checks = ROOT/".runtime"/"checks"
        checks.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=checks, prefix="robot-") as snapshot:
            build = Path(snapshot)
            for file in sources(ROOT):
                (build/file).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT/file, build/file)
            source_id = fingerprint(build)
            if source_id != fingerprint(ROOT):
                raise RuntimeError("Source changed during snapshot. Retry verification.")
            result = subprocess.run([sys.executable, "-IB", "runtime/entry.py", "verification.ur10e",
                                     str(source), str(ready), str(report), "--snapshot"], cwd=build)
            if result.returncode == 0 and source_id != fingerprint(ROOT):
                print("Working tree changed. The report identifies the tested snapshot.")
            return result.returncode
    ready.parent.mkdir(parents=True, exist_ok=True)
    report.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=ready.parent, prefix=".verifying-") as scratch:
        a, b = Path(scratch)/"ready.FCStd", Path(scratch)/"solved.FCStd"
        result = benchmark(source, a, b)
        result["source_sha256"] = fingerprint(ROOT)
        payload = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False)+"\n"
        # Publish only complete, verified native files. A racing user save wins.
        os.link(a, ready)
        os.link(b, solved)
        with report.open("x", encoding="utf-8", newline="\n") as output:
            output.write(payload)
    print("Ready", ready, "\nSolved", solved, "\nReport", report)


if __name__ == "__main__":
    sys.exit(main())
