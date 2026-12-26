"""Sheet settings, history replay and display markers on developed three-dimensional stock."""

from dataclasses import dataclass
from math import pi, isclose

from .fields import SETTINGS, DEFAULTS


OPS = set(DEFAULTS)


@dataclass(frozen=True)
class Rules:
    thickness: float
    radius: float
    factor: float
    table: tuple

    def development(self, angle, radius=None):
        r = self.radius if radius is None else radius
        angle = abs(angle)
        for t, b, a, allowance in self.table:
            if all(
                isclose(x, y, abs_tol=1e-9) for x, y in zip((t, b, a), (self.thickness, r, angle))
            ):
                return allowance, "Table"
        return angle * (r + self.factor * self.thickness), f"K {self.factor:g}"

    def allowance(self, angle, radius=None):
        return self.development(angle, radius)[0]


def rules(raw, q):
    if not isinstance(raw, dict) or raw.keys() - SETTINGS.keys():
        raise ValueError("Invalid sheet preferences")
    if not raw:
        return Rules(1.5, 2, 0.5, ())
    s = {**SETTINGS, **raw}
    thickness, radius = (q.read(s[k], "length") for k in ("thickness", "radius"))
    factor = q.read(s["factor"], None)
    if min(radius, thickness) <= 1e-6 or not 0 <= factor <= 1:
        raise ValueError("Use positive thickness and radius and a neutral factor from 0 to 1")
    table = s["table"]
    if not isinstance(table, list) or len(table) > 500:
        raise ValueError("Use a bend allowance table with at most 500 rows")
    entries = []
    for i, row in enumerate(table, 1):
        if not isinstance(row, list) or len(row) != 4:
            raise ValueError(
                f"Row {i} · Enter thickness, inside radius, bend angle and developed arc length"
            )
        t, r, a, ba = (q.read(v, k) for v, k in zip(row, ("length", "length", "angle", "length")))
        if min(t, r) <= 1e-6 or not 0 < a <= pi or not a * r - 1e-7 <= ba <= a * (r + t) + 1e-7:
            raise ValueError(
                f"Row {i} · Check the angle and allowance between inside and outside arc lengths"
            )
        if any(
            all(isclose(x, y, abs_tol=1e-9) for x, y in zip((t, r, a), prior)) for prior in entries
        ):
            raise ValueError(f"Row {i} · Duplicate bend allowance")
        entries.append((t, r, a, ba))
    return Rules(thickness, radius, factor, tuple(entries))


def configure(result, part, q):
    result.sheet_rules = rules(part.get("sheet_settings", {}), q)
    result.sheets = {}


def preferences(doc, **updates):
    design = doc.design
    part = design[doc.target]
    part["sheet_settings"] = {**SETTINGS, **part.get("sheet_settings", {}), **updates}
    return doc.plan_design(design)


def build_sheet(built, fid, op, args, q):
    import Part
    from .stock import evaluate

    try:
        sheet, shape, lines = evaluate(built, op, {**DEFAULTS[op], **args}, q)
        built.sheets[fid] = sheet
        if lines is not None:
            built.decorations[fid] = lines
        return shape
    except (Part.OCCError, RuntimeError, ArithmeticError, KeyError, TypeError, IndexError) as exc:
        raise ValueError(
            "Sheet construction failed. Check supports, bend clearances and stock dimensions"
        ) from exc
