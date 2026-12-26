"""Validate an ordered laminate from tool side to free side."""

from dataclasses import dataclass
from math import degrees, radians
from core.design import valid_name
from modeling.sections import Inputs

EPS = 1e-7
DEFAULTS = dict(
    target="",
    face="",
    profile="",
    axis="",
    reverse=False,
    keep_original=False,
    rotation=0,
    start_angle=0,
    sweep_angle=360,
    sector=False,
    count=1,
    mirror=False,
    check_balance=False,
    check_symmetry=False,
    height=0,
)
PLY = dict(material="Carbon UD", thickness="0.25 mm", angle=0, offset=0)


def starter():
    return [dict(PLY, angle=v) for v in (0, 45, -45, 90)]


@dataclass(frozen=True)
class Ply:
    material: str
    thickness: float
    angle: float
    offset: float
    row: int


def angle_key(a):
    # A unidirectional fiber has no preferred end.
    result = round(degrees(a) % 180, 7) % 180
    return result - 180 if result > 90 else result


def _same(a, b):
    return (
        a.material == b.material
        and abs(a.thickness - b.thickness) <= EPS
        and abs(a.offset - b.offset) <= EPS
        and angle_key(a.angle) == angle_key(b.angle)
    )


def _balanced(plies):
    signed = {}
    for p in plies:
        angle = angle_key(p.angle)
        if angle not in (0, 90):
            key = (p.material, abs(angle), round(p.offset, 7))
            signed[key] = signed.get(key, 0) + (p.thickness if angle > 0 else -p.thickness)
    return all(abs(delta) < EPS for delta in signed.values())


def sequence(inputs):
    raw = inputs.raw
    rows = raw.get("plies")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 64:
        raise ValueError("Define 1 to 64 plies")
    count = inputs.count("count", 1, 64)
    mirror = inputs.flag("mirror")
    if count * len(rows) * (2 if mirror else 1) > 64:
        raise ValueError("Limit the finished stack to 64 plies")
    base = []
    for i, item in enumerate(rows):
        if (
            not isinstance(item, dict)
            or set(item) - set(PLY)
            or not {"material", "thickness", "angle"} <= item.keys()
        ):
            raise ValueError(f"Ply {i + 1} needs a material, thickness and fiber angle")
        try:
            row = Inputs({**PLY, **item}, inputs.q)
            material = valid_name(item["material"]).strip()
            thickness = row.positive("thickness")
            trim = row.number("offset")
            angle = radians(angle_key(row.number("angle", "angle")))
            if trim < 0:
                raise ValueError("Trim must be nonnegative")
            base.append(Ply(material, thickness, angle, trim, i))
        except ValueError as exc:
            raise ValueError(f"Ply {i + 1} · {exc}") from exc
    plies = base * count
    if mirror:
        plies += plies[::-1]
    for i, (a, b) in enumerate(zip(plies, plies[1:]), 2):
        if b.offset + EPS < a.offset:
            raise ValueError(
                f"Ply {i} extends beyond its backing. Keep end trims equal or increasing"
            )
    symmetric = all(_same(a, b) for a, b in zip(plies, reversed(plies)))
    balanced = _balanced(plies)
    if inputs.flag("check_balance") and not balanced:
        raise ValueError(
            "Unbalanced layup. Pair positive and negative angles by material, coverage and total gauge"
        )
    if inputs.flag("check_symmetry") and not symmetric:
        raise ValueError("Asymmetric layup. Mirror the sequence or edit the rows")
    thickness = sum(p.thickness for p in plies)
    limit = inputs.number("height")
    if limit < 0 or (limit and thickness > limit + EPS):
        raise ValueError("Check the maximum stack thickness. Use zero to disable the limit")
    return plies, dict(balanced=balanced, symmetric=symmetric, thickness=thickness)
