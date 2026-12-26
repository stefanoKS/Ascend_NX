"""M077. Three independent sheets from a bounded region, drilled cap and fillet."""

from math import dist, pi

import Part
from FreeCAD import Vector
from core.design import packed_shape
from core.model import Document
from .protocols import require

CASES = (
    ("AP242", "mm", "extract"),
    ("AP214", "in", "extract"),
    ("AP203", "mm", "extract"),
)


def fixture():
    d = Document()
    try:
        block = d.create("block", "Housing", length=30, width=20, height=10)
        d.create(
            "extract_geometry",
            "Side walls",
            extract="Region",
            target=block,
            face="Front",
            boundary_faces=["Top", "Bottom"],
            hide_original=True,
        )
        plate = Part.makeBox(30, 20, 10, Vector(50, 0, 0)).cut(
            Part.makeCylinder(3, 10, Vector(55, 5, 0))
        )
        plate_id = d.create("imported", "Drilled stock", brep=packed_shape(plate))
        d.create(
            "extract_geometry",
            "Cubic cap",
            extract="Faces",
            target=plate_id,
            face="Top",
            surface_type="Polynomial cubic",
            hide_original=True,
        )
        blank = Part.makeBox(30, 20, 10, Vector(100, 0, 0))
        blank = blank.makeFillet(
            2,
            [e for e in blank.Edges if e.CenterOfMass.x < 101 and e.CenterOfMass.z > 9],
        )
        rounded = d.create("imported", "Rounded stock", brep=packed_shape(blank))
        d.create(
            "extract_geometry",
            "Across a round",
            extract="Tangent faces",
            target=rounded,
            face="Top",
            angle_tolerance="0.1 deg",
            hide_original=True,
        )
        measure(d)
        return d
    except BaseException:
        d.close()
        raise


def measure(d):
    require(len(d.model.parts) == 1 and not d.model.occurrences, "One part required")
    faces = []
    for uid in d.active.outputs:
        shape = d.active.shapes[uid]
        require(
            not shape.Solids and shape.Faces and shape.isValid(),
            "Expected a valid sheet",
        )
        faces.extend(shape.Faces)
    require(len(faces) == 8, "Expected eight faces")
    cap = 600 - 9 * pi
    expected = [
        ("Front", (15, 0, 5), 300, 1),
        ("Back", (15, 20, 5), 300, 1),
        ("Left", (0, 10, 5), 200, 1),
        ("Right", (30, 10, 5), 200, 1),
        (
            "Drilled cap",
            ((65 * 600 - 55 * 9 * pi) / cap, (10 * 600 - 5 * 9 * pi) / cap, 10),
            cap,
            2,
        ),
        ("Upper", (116, 10, 10), 560, 1),
        ("Lower", (100, 10, 4), 160, 1),
        ("Fillet", (102 - 4 / pi, 10, 8 + 4 / pi), 20 * pi, 1),
    ]
    rows = []
    for name, center, area, loops in expected:
        error, i = min(
            (dist(center, tuple(f.CenterOfMass)), i) for i, f in enumerate(faces)
        )
        actual = faces.pop(i)
        require(
            error < 1e-5
            and abs(actual.Area - area) < 1e-4
            and len(actual.Wires) == loops,
            f"Unexpected transfer of {name}, center error {error:.6g} mm, area {actual.Area:.10g} mm2, loops {len(actual.Wires)}",
        )
        row = dict(
            face=name,
            center_error_mm=error,
            area_mm2=actual.Area,
            area_error_mm2=abs(actual.Area - area),
            loops=loops,
            surface=type(actual.Surface).__name__,
        )
        if name == "Drilled cap":
            (inner,) = [w for w in actual.Wires if not w.isSame(actual.OuterWire)]
            require(abs(inner.Length - 6 * pi) < 1e-5, "Hole circumference changed")
            row["hole_length_mm"] = inner.Length
        if name == "Fillet":
            require(
                isinstance(actual.Surface, Part.Cylinder)
                and abs(actual.Surface.Radius - 2) < 1e-6,
                "Missing R2 cylinder",
            )
            row["radius_mm"] = actual.Surface.Radius
        rows.append(row)
    return rows
