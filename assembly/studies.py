"""Retained occurrence-pair studies using definition solids in displayed coordinates.

All edits return disposable design changes. Paths start at the displayed root,
including when the work part is inside a repeated subassembly. Distances and
points are in mm, common material volumes in mm³.
"""

import csv
from hashlib import sha256
from itertools import combinations
import json
from math import comb, isfinite
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from core.design import ROOT, token, valid_name
from core.model import placement
from core.rigid import pose
from core.units import UNITS
from modeling.sections import TOL


def records(doc):
    return doc.design[ROOT].get("studies", [])


def find(doc, uid):
    matches = [r for r in records(doc) if r["id"] == uid]
    if len(matches) != 1:
        raise ValueError("Select an existing clearance study")
    return matches[0]


def _solids(part):
    for fid, entry in part.outputs.items():
        if not entry.get("construction"):
            yield from part.shapes[fid].Solids


def options(doc):
    """Active solid-bearing occurrences, including hidden components."""
    model = doc.model
    owners = {key for key, part in model.parts.items() if next(_solids(part), None) is not None}
    return {p: model.label(p) for p, key in model.owners.items() if key in owners}


def _stamp(doc, study):
    # Native generation IDs change on reopen. Hash stable feature inputs and
    # solved frames instead. Study names, results, WCS and visibility are absent.
    def coordinates(frame):
        return [[round(x, 10) or 0.0 for x in vec] for vec in pose(frame)]

    scene = [
        (
            path,
            getattr(doc.model.at(path), "installed_key", doc.model.owners[path]),
            doc.model.label(path),
            coordinates(frame),
        )
        for path, frame in sorted(doc.model.world.items())
    ]
    features = {
        uid: [
            (
                rec["id"],
                rec["op"],
                rec["args"],
                rec.get("suppressed", False),
                rec.get("construction", False),
            )
            for rec in part["features"]
        ]
        for uid, part in doc.design.items()
    }
    datums = {k: coordinates(v) for k, v in doc.result.frames.items()}
    inputs = [
        doc.units,
        doc.result.quantities.values,
        scene,
        features,
        datums,
        study["paths"],
        study["excluded"],
        study["tolerance"],
    ]
    data = json.dumps(inputs, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(data.encode()).hexdigest()


def status(doc, study):
    result = study.get("result")
    if not result:
        return "Not run"
    return "Current" if result["stamp"] == _stamp(doc, study) else "Stale"


def _tolerance(doc, study):
    value = doc.result.quantities.read(study["tolerance"], "length")
    if value < 0:
        raise ValueError("Enter a nonnegative minimum clearance")
    return value


def _selection(doc, paths, excluded):
    choices = options(doc)
    if not isinstance(paths, (list, tuple)) or any(not isinstance(p, str) for p in paths):
        raise ValueError("Choose component paths from the displayed assembly")
    selected = set(paths)
    if len(paths) < 2 or len(selected) != len(paths):
        raise ValueError("Choose at least two distinct components")
    if selected - choices.keys():
        raise ValueError(
            "A chosen component is missing, suppressed or has no solid. Update the selection"
        )
    if not isinstance(excluded, (tuple, list)):
        raise ValueError("Choose a list of excluded pairs")
    rank = {p: i for i, p in enumerate(choices) if p in selected}
    pairs = []
    for pair in excluded:
        if (
            not isinstance(pair, (tuple, list))
            or len(pair) != 2
            or pair[0] == pair[1]
            or any(not isinstance(p, str) or p not in rank for p in pair)
        ):
            raise ValueError("Exclude a pair of distinct selected components")
        pairs.append(tuple(sorted(pair, key=rank.get)))
    if len(set(pairs)) != len(pairs):
        raise ValueError("The same pair was excluded twice")
    return list(rank), [list(pair) for pair in sorted(pairs)]


def draft(doc, name, paths, *, tolerance="0.1 mm", excluded=(), uid=None):
    """Prepare settings without measuring or modifying document history."""
    name = valid_name(name).strip()
    if any(r["id"] != uid and r["name"].casefold() == name.casefold() for r in records(doc)):
        raise ValueError("A study with this name already exists")
    record = find(doc, uid) if uid else {"id": token("S")}
    paths, pairs = _selection(doc, paths, excluded)
    record.update(name=name, paths=paths, excluded=pairs, tolerance=tolerance)
    _tolerance(doc, record)
    return record


def placed_body(model, path):
    """Combine overlapping solids once per occurrence, without double counting."""
    solids = [s.copy() for s in _solids(model.at(path))]
    transform = placement(model.world[path])
    body = solids[0].fuse(solids[1:]) if len(solids) > 1 else solids[0]
    if body.isNull() or not body.isValid() or not body.Solids:
        raise ValueError("Could not combine solid bodies")
    body.Placement = transform.multiply(body.Placement)
    return body


def _compare(first, second, threshold):
    gap, candidates, _ = first.distToShape(second)
    if not isfinite(gap) or gap < 0 or not candidates:
        raise ValueError("Could not establish a minimum distance")
    # A zero distance alone cannot distinguish boundary contact from a solid
    # wholly inside another. Use the intersection volume for that decision.
    volume = 0.0
    if gap <= TOL or first.BoundBox.intersect(second.BoundBox):
        common = first.common(second)
        if common.isNull() or not common.isValid():
            raise ValueError("Invalid common material")
        volume = sum(s.Volume for s in common.Solids)
        if not isfinite(volume) or volume < 0:
            raise ValueError("Invalid overlap volume")
    if volume > TOL**3:
        kind = "Penetration"
        # For containment in a compound OCCT can report surface-to-surface
        # distance. A vertex of the common solid belongs to both volumes.
        witness = common.Solids[0].Vertexes[0].Point
        candidates = [(witness, witness)]
        gap = 0.0
    elif gap <= TOL:
        kind = "Contact"
        gap = 0.0
    else:
        kind = "Clearance"
    # OCCT can include extra projection candidates at contact. Pick the
    # pair whose measured separation best matches the reported minimum.
    points = min(candidates, key=lambda p: abs((p[0] - p[1]).Length - gap))
    if abs((points[0] - points[1]).Length - gap) > TOL:
        raise ValueError("Could not locate the minimum-distance points")
    return dict(
        kind=kind,
        gap_mm=gap,
        volume_mm3=volume,
        points_mm=[list(p) for p in points],
        below=kind == "Clearance" and gap + TOL < threshold,
    )


def measure(doc, study, progress=None):
    """Compute a fresh record. A canceled or failed run returns no partial results."""
    import Part

    paths, pairs = _selection(doc, study["paths"], study["excluded"])
    threshold = _tolerance(doc, study)
    labels = {p: doc.model.label(p) for p in paths}
    skip = set(map(tuple, pairs))
    total = comb(len(paths), 2)
    bodies, rows = {}, []
    counts = dict(
        total=total,
        excluded=len(skip),
        tested=total - len(skip),
        penetration=0,
        contact=0,
        clearance=0,
        below=0,
    )
    epoch = doc.owner, doc.revision, doc.work
    for i, (a, b) in enumerate(combinations(paths, 2)):
        if progress is not None and progress(i, total) is False:
            raise ValueError("Study run canceled. Previous results retained")
        if epoch != (doc.owner, doc.revision, doc.work):
            raise ValueError("Assembly changed. Run the study again")
        if (a, b) in skip:
            rows.append(dict(a=a, b=b, kind="Excluded"))
            continue
        try:
            for path in (a, b):
                if path not in bodies:
                    bodies[path] = placed_body(doc.model, path)
            row = _compare(bodies[a], bodies[b], threshold)
        except (ValueError, RuntimeError, Part.OCCError) as exc:
            raise ValueError(f"{labels[a]} / {labels[b]} · {exc}") from exc
        rows.append(dict(a=a, b=b, **row))
        counts[row["kind"].lower()] += 1
        counts["below"] += int(row["below"])
    result = dict(
        stamp=_stamp(doc, study), labels=labels, tolerance_mm=threshold, counts=counts, rows=rows
    )
    updated = {**study, "result": result}
    if study.get("result", {}).get("stamp") != result["stamp"]:
        updated.pop("reviewed", None)
    return updated


def mark(doc, study, pair, reviewed=True):
    """Toggle one measured pair, preserving its measurements and camera bookmark."""
    if status(doc, study) != "Current":
        raise ValueError("Run the study before marking pairs")
    if not isinstance(pair, (list, tuple)) or len(pair) != 2:
        raise ValueError("Select a tested pair")
    match = next(
        (
            (r["a"], r["b"])
            for r in study["result"]["rows"]
            if r["kind"] != "Excluded" and (r["a"], r["b"]) in (tuple(pair), tuple(reversed(pair)))
        ),
        None,
    )
    if match is None:
        raise ValueError("Select a tested pair")
    flags = set(map(tuple, study.get("reviewed", [])))
    (flags.add if reviewed else flags.discard)(match)
    return {**study, "reviewed": [list(p) for p in sorted(flags)]} if flags else reset_flags(study)


def reset_flags(study):
    """Reset only manual review flags. Exclusions, results and bookmarks are independent."""
    return {k: v for k, v in study.items() if k != "reviewed"}


def plan(doc, study):
    """Stage a new or edited study as one undoable native design change."""
    design = doc.design
    items = design[ROOT].setdefault("studies", [])
    uid = study["id"]
    checked = draft(
        doc,
        study["name"],
        study["paths"],
        tolerance=study["tolerance"],
        excluded=study["excluded"],
        uid=uid if any(r["id"] == uid for r in items) else None,
    )
    checked["id"] = uid
    checked = reset_flags(checked)
    for key in ("result", "review", "reviewed"):
        if key in study:
            checked[key] = study[key]
    for i, item in enumerate(items):
        if item["id"] == uid:
            items[i] = checked
            break
    else:
        items.append(checked)
    return doc.plan_design(design, uid)


def run(doc, uid, progress=None):
    return plan(doc, measure(doc, find(doc, uid), progress))


def delete(doc, uid):
    design = doc.design
    root = design[ROOT]
    record = find(doc, uid)
    root["studies"].remove(record)
    if not root["studies"]:
        root.pop("studies")
    return doc.plan_design(design)


def _safe_text(value):
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


def export_csv(doc, study, destination):
    """Export every selected pair, including explicit exclusions, in display units."""
    if status(doc, study) != "Current":
        raise ValueError("Run this study before exporting results")
    target = Path(destination)
    if target.suffix.lower() != ".csv":
        target = target.with_suffix(".csv")
    units = doc.units
    scale = UNITS[units][0]
    result = study["result"]
    labels = result["labels"]
    reviewed = set(map(tuple, study.get("reviewed", [])))
    temp = None
    try:
        with NamedTemporaryFile(
            "w", encoding="utf-8-sig", newline="", dir=target.parent, delete=False
        ) as out:
            temp = Path(out.name)
            data = csv.writer(out)
            data.writerow(
                [
                    "Study",
                    "First path",
                    "Second path",
                    "First ID",
                    "Second ID",
                    "Status",
                    f"Minimum gap ({units})",
                    f"Overlap ({units}^3)",
                    f"Tolerance ({units})",
                    "Below tolerance",
                    "Reviewed",
                ]
            )
            for r in result["rows"]:
                a, b = r["a"], r["b"]
                tested = r["kind"] != "Excluded"
                data.writerow(
                    [
                        _safe_text(study["name"]),
                        _safe_text(labels[a]),
                        _safe_text(labels[b]),
                        a,
                        b,
                        r["kind"],
                        format(r["gap_mm"] / scale, ".15g") if tested else "",
                        format(r["volume_mm3"] / scale**3, ".15g") if tested else "",
                        format(result["tolerance_mm"] / scale, ".15g"),
                        ("Yes" if r["below"] else "No") if r["kind"] == "Clearance" else "",
                        ("Yes" if (a, b) in reviewed else "No") if tested else "",
                    ]
                )
        os.replace(temp, target)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    return target
