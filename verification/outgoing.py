"""Compare six externally round-tripped assemblies to the independently rebuilt Guide."""

# isort: skip_file
import FreeCAD as App
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

import Part
from core.guide import guide
from exchange._p21 import Table
from .protocols import assembly, require


CASES = tuple((schema, units) for schema in ("AP203", "AP214", "AP242") for units in ("mm", "in"))


def generate(folder):
    """Create only fresh synthetic input files. The independent importer is operator-run."""
    folder.mkdir(parents=True, exist_ok=False)
    d = guide()
    try:
        for protocol, unit in CASES:
            trial = folder / f"{protocol}-{unit}"
            trial.mkdir()
            d.export_step(trial / "Guide.step", schema=protocol, units=unit)
    finally:
        d.close()


def inspect(folder):
    result = dict(
        date=datetime.now(timezone.utc).date().isoformat(),
        reference="NX 2406.1700",
        runtime=list(App.Version()[:4]),
        occt=Part.OCC_VERSION,
        method="Open each Guide.step with the corresponding NX importer into a separate native assembly. Load fully and export the displayed product as AP214 to Returned.step in the same units.",
        acceptance="6 definitions, 6 occurrences including 2 nested, one shared definition used twice, 5 valid solid placements. Per body, center error below 1e-5 mm and symmetric difference below 1e-4 mm^3.",
        excluded=[
            "semantic PMI",
            "constraints",
            "feature history",
            "preservation of names and appearance",
        ],
        results=[],
    )
    design = guide()
    try:
        for protocol, unit in CASES:
            trial = folder / f"{protocol}-{unit}"
            original = trial / "Guide.step"
            returned = trial / "Returned.step"
            require(
                original.is_file() and returned.is_file(),
                f"Missing source or return for {trial.name}",
            )
            src = Table(original)
            dst = Table(returned)
            require(src.own_profile and not dst.own_profile, "Expected an external STEP return")
            require(src.schema == protocol and dst.schema == "AP214", "Unexpected schema")
            require(src.units == unit == dst.units, "STEP unit changed in transmission")
            require(len(src.kinds["PRODUCT"]) == 6, "Source product graph is incorrect")
            require(
                len(src.kinds["NEXT_ASSEMBLY_USAGE_OCCURRENCE"]) == 6,
                "Source placements are incomplete",
            )
            require(len(src.kinds["MANIFOLD_SOLID_BREP"]) == 4, "Unexpected source bodies")
            native = list(trial.glob("*.prt"))
            require(len(native) == 6, "Expected six independently imported native NX files")
            require(all(p.stat().st_size > 0 for p in native), "A native file is empty")
            # Check both STEP files independently against the native parametric fixture.
            assembly(original, protocol, design, unit)
            measured = assembly(returned, "AP214", design, unit)
            result["results"].append(
                dict(
                    schema=protocol,
                    units=unit,
                    native_files=len(native),
                    input_sha256=sha256(original.read_bytes()).hexdigest(),
                    return_sha256=sha256(returned.read_bytes()).hexdigest(),
                    source_styled_items=len(src.kinds["STYLED_ITEM"]),
                    return_schema=dst.schema,
                    return_units=dst.units,
                    returned=measured,
                )
            )
    finally:
        design.close()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument(
        "--prepare", action="store_true", help="Generate six inputs under a new folder"
    )
    args = parser.parse_args()
    if args.prepare:
        generate(args.folder)
        print(
            f"Created {len(CASES)} Guide assemblies in {args.folder}. See docs/EXCHANGE.md for the independent return procedure."
        )
        return
    evidence = inspect(args.folder)
    out = Path(__file__).resolve().parents[1] / "docs/evidence/nx2406-output.json"
    out.write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    print(
        f"Compared {len(evidence['results'])} externally round-tripped assemblies to the native Guide."
    )


if __name__ == "__main__":
    main()
