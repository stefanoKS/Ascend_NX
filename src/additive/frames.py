"""Choose the +Z build direction in part coordinates and publish a reusable frame."""

from math import cos, pi
import Part

from core.cad_values import center_of_mass
from core.frames import Frame, ZERO, X, Y, Z, children, dot, mul, along
from core.rigid import inverse
from direct.seeds import resolve
from modeling.sections import Inputs, placed


METHODS = ("User defined", "Bed face", "Minimum height", "Minimum overhang")
DEFAULTS = dict(method="User defined", frame="ABS", angle=45, rotation=0, reverse=False)
EPS = 1e-6


def threshold(v):
    a = v.number("angle", "angle")
    if not 0 < a < pi / 2:
        raise ValueError("Enter a downward-normal limit between 0 and 90 degrees")
    return cos(a)


def downward(face, cosine):
    return isinstance(face.Surface, Part.Plane) and face.normalAt(0, 0).z <= -cosine + 1e-10


def boundary(body):
    return body.optimalBoundingBox(False)


def oriented(shape, f):
    return placed(shape.copy(), inverse(f))


def origin_at_base(f, box):
    point = f.point(((box.XMin + box.XMax) * 0.5, (box.YMin + box.YMax) * 0.5, box.ZMin))
    return Frame(point, f.x, f.y, f.z)


def best(shape, minimum_height, cosine):
    # Always include the six principal directions. Distinct tilted planar
    # contacts are also candidates, bounded to keep regeneration predictable.
    directions = [Z, mul(Z, -1), X, mul(X, -1), Y, mul(Y, -1)]
    for face in shape.Faces:
        if isinstance(face.Surface, Part.Plane):
            direction = tuple(-face.normalAt(0, 0))
            if all(dot(direction, other) < 1 - 1e-10 for other in directions):
                directions.append(direction)
                if len(directions) > 64:
                    raise ValueError("More than 64 build directions. Select a bed face or frame.")

    def score(z):
        trial = oriented(shape, along(ZERO, z))
        box = boundary(trial)
        area = sum(
            f.Area * -f.normalAt(0, 0).z
            for f in trial.Faces
            if downward(f, cosine) and boundary(f).ZMax > box.ZMin + EPS
        )
        h = round(box.ZLength, 7)
        overhang = round(area, 7)
        return (h, overhang) if minimum_height else (overhang, h)

    return along(ZERO, min(directions, key=score))


def derive(built, rec, args, q):
    vals = Inputs({**DEFAULTS, **args}, q)
    data = vals.raw
    method = data["method"]
    if method not in METHODS:
        raise ValueError("Choose an orientation method")
    shape = built.shapes.get(data.get("source"))
    if method == "User defined":
        frame = built.frames.get(data["frame"])
        if frame is None:
            raise ValueError("Select a coordinate system")
    else:
        if shape is None or not shape.Solids:
            raise ValueError("Choose an earlier solid")
        if method == "Bed face":
            face = resolve(shape, data.get("face", ""))
            if not isinstance(face.Surface, Part.Plane):
                raise ValueError("Select a planar contact face")
            frame = along(ZERO, tuple(-face.normalAt(0, 0)))
            if (
                abs(
                    frame.local_point(tuple(center_of_mass(face)))[2]
                    - boundary(oriented(shape, frame)).ZMin
                )
                > EPS
            ):
                raise ValueError("This face cannot rest on the bed. Another face extends below it.")
        else:
            frame = best(shape, method == "Minimum height", threshold(vals))
    if vals.flag("reverse"):
        frame = frame.reversed()
    frame = frame.offset(ZERO, (0, 0, vals.number("rotation", "angle")))
    if method != "User defined":
        frame = origin_at_base(frame, boundary(oriented(shape, frame)))
    fid = rec["id"]
    built.frames[fid] = frame
    built.frames.update({fid + "." + key: f for key, f in children(frame).items()})
    built.geometry_datums[fid] = dict(kind="csys", name=rec["name"])
    built.versions[fid] = frame
