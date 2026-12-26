"""Prepare five small command outputs and check a separate AP214 return.

Neither step launches another CAD system. The report describes the supplied
files. The operator records independent importer provenance separately.
"""

import FreeCAD as App  # FreeCAD initializes the embedded main namespace on import.

import argparse
from hashlib import sha256
import json
from math import dist
from pathlib import Path
import unittest

import Part
from PySide6.QtWidgets import QApplication

from core.frames import Frame
from exchange.step import read_step, write_step
from .base_sources import SOURCES
from .base_trials import collect, fresh

COMMANDS = ("swept", "through_curves", "curve_mesh", "law_extension", "thicken")


def fixture():
    """Use successful native commits from exactly the B0 source tests."""
    wanted = {op: SOURCES[op] for op in COMMANDS}
    tests = unittest.defaultTestLoader.loadTestsFromNames(sorted(set(wanted.values())))
    records, result = collect(tests, wanted)
    if not result.wasSuccessful() or records.keys() != wanted.keys():
        raise ValueError("The five native source constructions must pass before export")
    root = dict(name="SurfaceSamples", children=[], bodies=[])
    graph = {"root": root}
    for i, op in enumerate(COMMANDS):
        record = records[op]
        doc = fresh(record)
        try:
            body = doc.active.shapes[record["uid"]].copy()
        finally:
            doc.close()
        graph[op] = dict(name=op, children=[], bodies=[
            dict(name=op, color=[.27, .57, .72], shape=body)
        ])
        root["children"].append(dict(name=op, definition=op, frame=Frame((i*80, 0, 0))))
    return root, graph


def placed(root, graph):
    """Identify each part by its unique placement, independently of its new name."""
    if len(graph) != 6 or len(root["children"]) != 5 or root["bodies"]:
        raise ValueError("Expected five individual parts and a separate assembly")
    result = {}
    used = set()
    for child in root["children"]:
        part = graph[child["definition"]]
        frame = child["frame"]
        i = round(frame.o[0]/80)
        if (not 0 <= i < 5 or i in used or dist(frame.o, (80*i, 0, 0)) > 1e-6
                or any(dist(getattr(frame, a), getattr(Frame(), a)) > 1e-9 for a in "xyz")):
            raise ValueError("A sample placement changed")
        if part["children"] or len(part["bodies"]) != 1:
            raise ValueError("A sample was split into multiple bodies or components")
        used.add(i)
        result[COMMANDS[i]] = part["bodies"][0]["shape"]
    return result


def compare(expected, actual):
    rows = {}
    for op in COMMANDS:
        a, b = expected[op], actual[op]
        solid = bool(a.Solids)
        if (not b.isValid() or len(a.Solids) != len(b.Solids)
                or len(a.Faces) != len(b.Faces)):
            raise ValueError(op+" body type or face count changed")
        area = abs(a.Area - b.Area)
        volume = abs(a.Volume - b.Volume) if solid else 0.
        center = dist(tuple(a.CenterOfMass), tuple(b.CenterOfMass))
        if area > 1e-5 or volume > 1e-5 or center > 1e-5:
            raise ValueError(f"{op} changed by {area} mm², {volume} mm³, {center} mm")
        rows[op] = dict(source_test=SOURCES[op], faces=len(a.Faces),
                        kind="solid" if solid else "sheet", area_mm2=a.Area,
                        volume_mm3=a.Volume if solid else None,
                        area_difference_mm2=area, volume_difference_mm3=volume if solid else None,
                        centroid_difference_mm=center)
    return rows


def examine(path, protocol, baseline):
    root, graph, report = read_step(path)
    if (report["schema"] != protocol or report["source_units"] != "mm"
            or report["solids"] != 2 or report["sheets"] != 3
            or report["failed_entities"] or report["repairs"]):
        raise ValueError("Expected an unrepaired "+protocol+" file in mm with two solids and three sheets")
    rows = compare(baseline, placed(graph[root], graph))
    return dict(sha256=sha256(path.read_bytes()).hexdigest(), schema=protocol,
                area_mm2=report["area_mm2"], warnings=report["warnings"], measurements=rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    app = QApplication.instance() or QApplication([])
    root, graph = fixture()
    sent = args.folder/"Guide.step"
    if args.prepare:
        args.folder.mkdir(parents=True, exist_ok=False)
        write_step(sent, "root", graph, schema="AP242", units="mm")
        print("Prepared", sent)
    else:
        baseline = placed(root, graph)
        result = dict(freecad=App.Version()[:4], occt=Part.OCC_VERSION,
                      sent=examine(sent, "AP242", baseline),
                      returned=examine(args.folder/"Returned.step", "AP214", baseline))
        output = args.folder/"measurements.json"
        with output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
            stream.write("\n")
        print("Five placements and measurements verified in", output)
    app.processEvents()


if __name__ == "__main__":
    main()
