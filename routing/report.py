"""Per-occurrence parts, stock cuts and bend schedules from solved route definitions."""

import csv
from dataclasses import dataclass
from math import atan2, degrees
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from core.frames import cross, dot
from .commands import port_name
from .geometry import OPS, solve


@dataclass(frozen=True)
class Run:
    path: str
    label: str
    uid: str
    name: str
    start: str
    end: str
    route: object


def collect(doc):
    graph = doc.design
    for path, owner in doc.model.owners.items():
        state = doc.model.at(path)
        for item in graph[owner]["features"]:
            op, fid = item["op"], item["id"]
            if op not in OPS or fid not in state.shapes:
                continue
            r = solve(op, item["args"], doc.result.quantities, state.frames)
            yield Run(
                path,
                doc.model.label(path),
                fid,
                item["name"],
                port_name(doc, path, item, "start"),
                port_name(doc, path, item, "end"),
                r,
            )


def parts(route):
    if route.op == "tube_route":
        yield "Tube", route.diameter, route.bore, route.length
    else:
        for i, cut in enumerate(route.cuts, 1):
            yield f"Wire {i}", route.diameter, 0, cut
        if route.jacket:
            yield "Jacket", route.outside, route.outside - 2 * route.jacket, route.length
    for position, kind in zip(("Start", "End"), route.fittings):
        if kind != "None":
            yield position + " " + kind, route.fitting_diameter, route.outside, route.fitting_length


def bends(route):
    previous = None
    station = 0
    for span in route.path:
        angle = swing = radius = None
        if span.angle:
            angle = degrees(span.angle)
            radius = span.radius
            swing = (
                0
                if previous is None
                else degrees(
                    atan2(dot(cross(previous, span.axis), span.tangent), dot(previous, span.axis))
                )
            )
            previous = span.axis
        yield ("Bend" if angle else "Straight", station, span.length, radius, angle, swing)
        station += span.length


def _safe(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "-", "+", "@")):
        return "'" + value
    return value


def export_csv(runs, destination):
    if not runs:
        raise ValueError("Choose an installed route")
    target = Path(destination)
    if target.suffix.casefold() != ".csv":
        target = target.with_suffix(".csv")
    temporary = None
    try:
        with NamedTemporaryFile(
            "w", dir=target.parent, encoding="utf-8-sig", newline="", delete=False
        ) as f:
            temporary = Path(f.name)
            writer = csv.writer(f)
            writer.writerow(
                [
                    "Occurrence",
                    "Path ID",
                    "Run",
                    "Feature ID",
                    "Stock",
                    "Start port",
                    "End port",
                    "Section",
                    "Item",
                    "Outside (mm)",
                    "Bore (mm)",
                    "Length (mm)",
                    "Start (mm)",
                    "Radius (mm)",
                    "Turn (deg)",
                    "Roll (deg)",
                    "Reserve per wire (mm)",
                    "Overall diameter (mm)",
                    "Minimum allowed bend (mm)",
                    "Tightest bend (mm)",
                    "Run type",
                    "Centerline (mm)",
                ]
            )
            for run in runs:
                r = run.route
                prefix = [
                    _safe(x)
                    for x in (run.label, run.path, run.name, run.uid, r.stock, run.start, run.end)
                ]
                tail = [
                    r.reserve,
                    r.outside,
                    r.minimum,
                    r.tightest,
                    "Tube" if r.op == "tube_route" else "Harness",
                    r.length,
                ]
                for name, od, bore, length in parts(r):
                    writer.writerow(
                        [*prefix, "Stock", name, od, bore, length, None, None, None, None, *tail]
                    )
                for name, start, length, radius, angle, roll in bends(r):
                    writer.writerow(
                        [
                            *prefix,
                            "Path",
                            name,
                            None,
                            None,
                            length,
                            start,
                            radius,
                            angle,
                            roll,
                            *tail,
                        ]
                    )
        os.replace(temporary, target)
    finally:
        if temporary:
            temporary.unlink(missing_ok=True)
    return target
