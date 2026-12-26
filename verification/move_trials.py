"""M073. Positions of mixed solid, sheet and curve copies on an inclined screw motion."""

from math import cos, sin, radians, dist, pi
import FreeCAD as App
import Part

from detailing.index_example import index_set as fixture  # noqa: F401
from core.cad_values import center_of_mass, point
from exchange.compound_scope import members
from .protocols import require


MOVES = tuple(
    (schema, unit, case)
    for schema, unit in (("AP242", "mm"), ("AP214", "in"), ("AP203", "mm"))
    for case in ("withpaths", "parts")
)


def measure(doc, case):
    require(len(doc.model.parts) == 1 and not doc.model.occurrences, "Expected a single mixed part")
    entries = []
    for fid in doc.active.outputs:
        for item, reason in members(doc.active.shapes[fid], True):
            require(reason is None, "Unexpected member")
            if item.ShapeType == "Solid":
                entries.append(("Solid", item.Solids[0]))
            elif item.ShapeType in ("Shell", "Face"):
                entries.extend(("Surface", face) for face in item.Faces)
            elif item.ShapeType in ("Wire", "Edge"):
                entries.extend(("Arc", edge) for edge in item.Edges)
            else:
                raise ValueError("Unexpected translated type " + item.ShapeType)
    checked = []
    for i in range(3):
        a = radians(35 * i)

        def at(x, y, z):
            return x + 90 * i, y * cos(a) - z * sin(a), z * cos(a) + y * sin(a)

        for kind in ("Solid", "Surface", "Arc"):
            if kind == "Arc" and case != "withpaths":
                continue
            if kind == "Solid":
                center = at(0, 0, 4)
            elif kind == "Surface":
                center = at(0, 28, 9)
            else:
                center = at(48 + 32 / pi, 32 / pi, 0)
            candidates = [
                (dist(tuple(center_of_mass(s)), center), j)
                for j, (k, s) in enumerate(entries)
                if k == kind
            ]
            require(candidates, "Missing " + kind)
            gap, pos = min(candidates)
            _, actual = entries.pop(pos)
            require(gap < 1e-5 and actual.isValid(), f"{kind} {i} center or validity")
            row = dict(station=i, kind=kind, center_error_mm=gap)
            if kind == "Solid":
                ref = Part.makeBox(72, 32, 8, App.Vector(-36, -16, 0))
                for x in (-23, 23):
                    ref = ref.cut(Part.makeCylinder(5, 10, App.Vector(x, 0, -1)))
                ref.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), i * 35)
                ref.translate(App.Vector(90 * i, 0, 0))
                error = abs(ref.cut(actual, 1e-5).Volume) + abs(actual.cut(ref, 1e-5).Volume)
                row.update(volume_mm3=actual.Volume, symmetric_difference_mm3=error)
                require(
                    abs(actual.Volume - 8 * (72 * 32 - 50 * pi)) < 1e-4 and error < 1e-4,
                    "Drilled solid mismatch",
                )
            else:
                if kind == "Surface":
                    witnesses = [at(x, 28, z) for x in (-32, 32) for z in (0, 18)]
                    row.update(area_mm2=actual.Area)
                    require(abs(actual.Area - 64 * 18) < 1e-5, "Surface area mismatch")
                else:
                    witnesses = [at(64, 0, 0), at(48, 16, 0)]
                    row.update(length_mm=actual.Length)
                    require(abs(actual.Length - 8 * pi) < 1e-6, "Quarter circle length mismatch")
                vertices = [tuple(point(v)) for v in actual.Vertexes]
                error = max(min(dist(v, b) for v in vertices) for b in witnesses)
                row.update(max_vertex_error_mm=error)
                require(error < 1e-5, kind + " endpoints changed")
            checked.append(row)
    require(not entries, "Unaccounted geometry in exchange")
    return checked
