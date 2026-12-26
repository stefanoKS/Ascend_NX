"""Check local assembly geometry and shared children after a separate NX STEP transfer."""

import FreeCAD as App
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from math import dist
from pathlib import Path
import Part

from core.frames import ABS
from core.rigid import compose
from core.inspect_design import metrics
from exchange._p21 import Table
from exchange.step import read_step, write_step, _placement
from .protocols import require

SCHEMAS = ("AP203", "AP214", "AP242")


def product(name, *bodies):
    return dict(name=name, children=[], bodies=[dict(name=name, shape=b) for b in bodies])


def products(many=True, dupe=True, sub=True):
    body = Part.makeBox(24, 12, 2, App.Vector(-12, -6, 0))
    extra = (
        [Part.makeBox(2, 4, 8, App.Vector(8, 1, 2)), Part.makePlane(5, 5, App.Vector(0, -5, 3))]
        if many
        else []
    )
    hub = product("Housing", body, *extra)
    for i, b in enumerate(hub["bodies"]):
        b.update(name=("Floor", "Guide", "Rib sheet")[i], color=(0.25 * (i + 1), 0.4, 0.65))
    pin = product("Pin", Part.makeCylinder(1, 6))
    pin["bodies"][0].update(name="Dowel", color=(0.8, 0.65, 0.42))
    hub["children"] = [dict(name="Left", definition="pin", frame=ABS.offset((-6, 0, 2), (0, 0, 0)))]
    if dupe:
        hub["children"].append(
            dict(name="Right", definition="pin", frame=ABS.offset((6, 0, 2), (0, 0, 0.25)))
        )
    result = {"hub": hub, "pin": pin}
    if not sub:
        return "hub", result
    top = product("Bench", Part.makeBox(90, 25, 5))
    top["children"] = [
        dict(name="L", definition="hub", frame=ABS.offset((16, 12, 5), (0, 0, 0.15))),
        dict(name="R", definition="hub", frame=ABS.offset((65, 11, 5), (0, 0, 0.42))),
    ]
    return "top", dict(result, top=top)


def prepare(folder):
    for schema in SCHEMAS:
        trial = folder / (schema + "-in")
        trial.mkdir(parents=True, exist_ok=True)
        if any(trial.iterdir()):
            raise ValueError("Choose an empty trial directory")
        write_step(trial / "Guide.step", *products(), schema=schema, units="in")


def placed(shape, frame):
    result = shape.copy()
    result.Placement = _placement(frame).multiply(shape.Placement)
    return result


def measure(path, protocol):
    root, graph, report = read_step(path)
    wanted, expected = products()
    require(
        (report["schema"], report["source_units"]) == (protocol, "in"), "Protocol or unit mismatch"
    )
    require(
        (report["definitions"], report["occurrences"], report["solids"], report["sheets"])
        == (3, 6, 9, 2),
        "Changed body counts or structure",
    )
    matches = {}
    frames = []
    comparisons = []

    def compare(src, dst, f, g, label):
        require(
            matches.setdefault(src, dst) == dst and len(set(matches.values())) == len(matches),
            "Shared or distinct definition changed",
        )
        a = expected[src]
        b = graph[dst]
        require(
            len(a["bodies"]) == len(b["bodies"]) and len(a["children"]) == len(b["children"]),
            "Local items changed ownership",
        )
        targets = {r["name"].casefold(): r for r in b["bodies"]}
        for body in a["bodies"]:
            name = body["name"]
            dest = targets.get(name.casefold())
            require(dest is not None, "Changed body label in " + label)
            left = placed(body["shape"], f)
            right = placed(dest["shape"], g)
            ref = metrics(left)
            check = metrics(right)
            center_gap = dist(ref["center"], check["center"])
            area_gap = abs(ref["area"] - check["area"])
            require(
                check["valid"] and center_gap < 1e-5 and area_gap < 1e-4,
                "Body measurements do not agree for " + name,
            )
            record = dict(
                path=label + " / " + name,
                returned_name=dest["name"],
                center_error_mm=center_gap,
                area_error_mm2=area_gap,
            )
            if left.Solids:
                error = abs(right.cut(left, 1e-5).Volume) + abs(left.cut(right, 1e-5).Volume)
                require(
                    error < 1e-4 and abs(ref["volume"] - check["volume"]) < 1e-4,
                    "Different solid in " + label,
                )
                record["symmetric_difference_mm3"] = error
            else:
                # Exact planar rectangle in the expected orientation.
                gap = max(
                    v.distToShape(other)[0]
                    for one, other in ((left, right), (right, left))
                    for v in one.Vertexes
                )
                require(
                    gap < 1e-5
                    and not right.Solids
                    and left.Faces[0].normalAt(0, 0).dot(right.Faces[0].normalAt(0, 0)) > 0.999999,
                    "Plane changed",
                )
                record["max_vertex_gap_mm"] = gap
            if "color" in body and "color" in dest:
                record["rgb_max_channel_delta"] = max(
                    abs(x - y) for x, y in zip(body["color"], dest["color"])
                )
            comparisons.append(record)

        def key(r):
            return r["frame"].o[0]

        for local, remote in zip(sorted(a["children"], key=key), sorted(b["children"], key=key)):
            F = compose(f, local["frame"])
            G = compose(g, remote["frame"])
            gap = dist(F.o, G.o)
            variation = max(dist(u, v) for u, v in ((F.x, G.x), (F.y, G.y), (F.z, G.z)))
            require(gap < 1e-5 and variation < 1e-8, "A component pose has changed")
            sub = label + " / " + local["name"]
            frames.append(
                dict(
                    path=sub,
                    returned_label=remote["name"],
                    translation_error_mm=gap,
                    max_unit_axis_error=variation,
                )
            )
            compare(local["definition"], remote["definition"], F, G, sub)

    compare(wanted, root, ABS, ABS, "Bench")
    require(len(frames) == 6 and len(comparisons) == 11, "Partial assembly comparison")
    return dict(
        schema=protocol,
        units="in",
        definitions=len(matches),
        occurrences=len(frames),
        solids=report["solids"],
        sheets=report["sheets"],
        volume_mm3=report["volume_mm3"],
        transforms=frames,
        comparisons=comparisons,
        warnings=report["warnings"],
    )


def inspect(folder):
    result = []
    for schema in SCHEMAS:
        trial = folder / (schema + "-in")
        source = trial / "Guide.step"
        returned = trial / "Returned.step"
        native = list(trial.glob("*.prt"))
        require(
            len(native) == 3 and all(f.stat().st_size for f in native),
            "Expected precisely three non-empty native parts",
        )
        require(
            Table(source).own_profile and not Table(returned).own_profile,
            "Use an independent STEP return",
        )
        measure(source, schema)
        result.append(
            dict(
                schema=schema,
                units="in",
                input_sha256=sha256(source.read_bytes()).hexdigest(),
                native_files=len(native),
                return_sha256=sha256(returned.read_bytes()).hexdigest(),
                returned=measure(returned, "AP214"),
            )
        )
    return dict(
        date=datetime.now(timezone.utc).date().isoformat(),
        reference="NX 2406.1700",
        runtime=list(App.Version()[:4]),
        occt=Part.OCC_VERSION,
        method="Import nested mixed assembly into NX. Fully load and return as AP214 inches.",
        acceptance="Three distinct products, two repeated subassembly uses and four uses of one pin. Six poses within 1e-5 mm and unit axes within 1e-8. Nine solids within 1e-4 mm³ symmetric difference at 1e-5 mm Boolean tolerance. Two rectangular sheets retain area within 1e-4 mm², vertices within 1e-5 mm and normal direction. Body names compared without case.",
        notes="Occurrence labels, top-level names and exact colors can change in NX. No semantic PMI, native history or mates.",
        results=result,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--prepare", action="store_true")
    opts = parser.parse_args()
    if opts.prepare:
        prepare(opts.folder)
        print(
            "Prepared three nested assembly specimens. Use the NX return procedure in docs/EXCHANGE.md."
        )
    else:
        data = inspect(opts.folder)
        path = Path(__file__).resolve().parents[1] / "docs/evidence/nx2406-local.json"
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
        print("Checked three mixed assembly STEP returns.")


if __name__ == "__main__":
    main()
