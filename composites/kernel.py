"""One checked solid per ply, with an attached schedule in definition space."""

from math import degrees
import Part
from core.geometry_datums import face_by_token
from modeling.sections import Inputs
from .layup import DEFAULTS, EPS, sequence
from .regions import Cylindrical, Planar


def build(op, args, q, frames, shapes):
    if op != "laminate" or not isinstance(args, dict):
        raise ValueError("Choose Laminate")
    v = Inputs({**DEFAULTS, **args}, q)
    tool = shapes.get(v.raw["target"])
    if tool is None or not tool.Faces:
        raise ValueError("Select a solid or sheet as the layup tool")
    v.flag("keep_original")
    face = face_by_token(tool, v.raw["face"])
    if isinstance(face.Surface, Part.Plane):
        region = Planar(face, v, frames, shapes)
    elif isinstance(face.Surface, Part.Cylinder):
        region = Cylindrical(face, v, frames, shapes)
    else:
        raise ValueError("Choose a planar or cylindrical tool face")
    specs, report = sequence(v)
    level = 0
    plies = []
    for i, spec in enumerate(specs, 1):
        try:
            data = region.ply(spec, level)
            shape = data["shape"]
            vol = data["area"] * spec.thickness
            if (
                shape.isNull()
                or len(shape.Solids) != 1
                or not shape.isValid()
                or abs(shape.Volume - vol) > max(EPS, 1e-6 * vol)
            ):
                raise ValueError("Could not preserve the ply area and thickness")
            shape.check(True)
            level += spec.thickness
            data.update(
                number=i,
                material=spec.material,
                angle=degrees(spec.angle),
                trim=spec.offset,
                row=spec.row,
                thickness=spec.thickness,
                level=level,
            )
            plies.append(data)
        except (Part.OCCError, RuntimeError, ValueError) as exc:
            raise ValueError(f"Ply {i} · {exc}") from exc
    result = Part.makeCompound([p["shape"] for p in plies])
    if tool.Solids:
        # A stack inside its own former or an adjacent rib is not a valid layup.
        shared = tool.common(result)
        if not shared.isNull() and any(s.Volume > EPS for s in shared.Solids):
            raise ValueError(
                "Layup intersects the tool solid. Change the boundary or reverse direction"
            )
    report.update(
        kind=region.kind,
        plies=plies,
        rotation=degrees(region.rotation),
        volume=result.Volume,
        area=sum(p["area"] for p in plies),
    )
    return result, report
