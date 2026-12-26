"""Explain the exact scope and geometry intentionally left out of STEP transfer."""

from collections import Counter
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory


def exclusions(
    doc,
    scope="displayed",
    visible_only=False,
    selection=None,
    *,
    display_root="",
    visible=None,
    include_curves=False,
):
    model, design = doc.model, doc.design
    begin = display_root if scope == "displayed" else doc.work
    if begin not in model.owners:
        raise ValueError("Choose a valid display root")
    totals = Counter()
    examples = []

    def exclude(path, name, reason):
        totals[reason] += 1
        if len(examples) < 100:
            examples.append(
                dict(
                    product=model.label(path) if path else design[model.owners[path]]["name"],
                    item=name,
                    reason=reason,
                )
            )

    def visit(node):
        part = design[model.owners[node]]
        built = model.at(node)
        subset = set(selection or ()) if scope == "selection" and node == begin else None
        for feature in part["features"]:
            fid = feature["id"]
            name = feature["name"]
            if subset is not None and fid not in subset:
                continue
            if feature.get("suppressed"):
                exclude(node, name, "Suppressed features")
            elif feature.get("construction"):
                exclude(node, name, "Construction features")
            elif fid in built.outputs:
                s = built.shapes[fid]
                if not s.Faces and not s.Edges:
                    exclude(node, name, "Point sets")
                elif not include_curves and not s.Faces:
                    exclude(node, name, "Standalone curves")
                elif visible_only and (
                    (node, fid) not in visible if visible is not None else feature.get("hidden")
                ):
                    exclude(node, name, "Hidden outputs")
                elif s.ShapeType == "Compound":
                    from .compound_scope import members

                    for reason in sorted({r for _, r in members(s, include_curves) if r}):
                        exclude(node, name, reason)
        for component in part["components"]:
            uid = component["id"]
            if subset is not None and uid not in subset:
                continue
            child = "/".join(filter(None, (node, uid)))
            if uid not in built.poses or child not in model.owners:
                exclude(node, component["name"], "Inactive components")
            elif visible_only and visible is None and component.get("hidden"):
                exclude(node, component["name"], "Hidden components")
            else:
                visit(child)

    visit(begin)
    return dict(
        scope=scope,
        visible_only=visible_only,
        include_curves=include_curves,
        occurrence_counts=dict(totals),
        examples=examples,
        truncated=sum(totals.values()) > len(examples),
    )


def exclusion_text(data):
    counts = data.get("occurrence_counts", {})
    if not counts:
        return ""
    return "Excluded per occurrence · " + ", ".join(
        f"{key.lower()} {value}" for key, value in counts.items()
    )


def save_report(path, data):
    """Write an optional independent report without damaging an existing sidecar on error."""
    path = Path(path)
    blob = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    with TemporaryDirectory(dir=path.parent, prefix=".step-report-") as folder:
        stage = Path(folder) / "report.json"
        stage.write_text(blob, encoding="utf-8")
        if json.loads(stage.read_text(encoding="utf-8")) != json.loads(blob):
            raise ValueError("Report readback failed")
        os.replace(stage, path)
