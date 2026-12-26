"""Pattern locations and semantic pilot axes shared by standard and threaded holes."""

from math import dist
import Part
from core.cad_values import axis, center, location as curve_location, point as vertex_point
from core.frames import Frame, dot, sub, mul
from modeling.sections import Inputs
from .hole_options import profile


def bind_source(args, built):
    """Freeze the association order while allowing new sketch points to be appended."""
    if args.get("targets"):
        for fid in [args.get("target"), *args["targets"]]:
            item = built.outputs.get(fid)
            if (
                not item
                or fid in built.consumed
                or item.get("construction")
                or (item["op"] == "linked" and "context" in item["args"])
            ):
                raise ValueError("Choose active local solid outputs for the body stack")
    source = args.get("source")
    prior = args.pop("source_points", [])
    refs = args.get("point_refs", [])
    if not isinstance(refs, (tuple, list)) or not all(isinstance(key, str) for key in refs):
        raise ValueError("Choose a list of point references")
    if not source:
        return
    if not isinstance(source, str):
        raise ValueError("Choose a sketch or point set")
    prefix = source + ".Point"
    if not isinstance(prior, list) or not all(isinstance(k, str) for k in prior):
        raise ValueError("Invalid list of point identities")
    if prior and not prior[0].startswith(prefix):
        prior = []
    current = [key for key in built.frames if key.startswith(prefix)]
    if any(key not in current for key in prior) or len(prior) != len(set(prior)):
        raise ValueError(
            "A referenced hole point was deleted. Reselect the source or choose individual points."
        )
    if current:
        args["source_points"] = prior + [key for key in current if key not in prior]


def locations(raw, q, frames, shapes, *, spatial=False):
    v = Inputs(raw, q)
    plane = frames[raw["plane"]]

    def point(key):
        if key not in frames:
            raise ValueError("A selected hole position is missing")
        return plane.local_point(frames[key].o)[:3 if spatial else 2]

    source = raw["source"]
    refs = raw["point_refs"]
    if raw["hole_face"]:
        from core.geometry_datums import face_by_token
        from curve_tools.surface import parameter

        if (raw["hole_direction"] != "Normal to face" or raw["project_point"]
                or raw["hole_boolean"] != "Subtract" or source or refs or raw["centers"]
                or raw.get("position") or raw["x_plane"] or raw["y_plane"]):
            raise ValueError("Choose one point on a target face and use its inward normal")
        face = face_by_token(shapes[raw["target"]], raw["hole_face"])
        uv = parameter(face, v.number("u", None), v.number("v", None))
        return [plane.local_point(tuple(face.valueAt(*uv)))]
    if not isinstance(refs, (tuple, list)):
        raise ValueError("Choose a list of point references")
    centers = [(p.x, p.y, 0) if spatial else (p.x, p.y) for p in v.points("centers", 2)]
    centers.extend(point(key) for key in refs)
    if source:
        if centers:
            raise ValueError("Use a source feature or a list of locations, not both")
        if source not in shapes or shapes[source].Faces:
            raise ValueError("Choose a sketch or a point set")
        keys = raw.get("source_points") or [
            key for key in frames if key.startswith(source + ".Point")
        ]
        locations = [point(key) for key in keys]
        if not locations:
            locations = [
                plane.local_point(tuple(curve_location(edge.Curve)))[:3 if spatial else 2]
                for edge in shapes[source].Edges
                if isinstance(edge.Curve, Part.Circle) and edge.isClosed()
            ]
        if not locations:
            raise ValueError("Choose sketch points, full sketch circles or a point set")
        centers.extend(locations)
    if not centers:
        positions = raw.get("position")
        if not positions:
            xy = [v.number("x"), v.number("y")]
            for i, key in enumerate(("x_plane", "y_plane")):
                if raw.get(key):
                    from detailing.cut_options import plane_coordinate

                    if raw[key] not in frames:
                        raise ValueError("Choose an available placement plane")
                    xy[i] += plane_coordinate(plane, frames[raw[key]], key)
            return [(*xy, 0) if spatial else tuple(xy)]
        if raw.get("x_plane") or raw.get("y_plane"):
            raise ValueError("Choose a point or placement planes for a single location")
        return [point(positions)]
    if raw.get("x_plane") or raw.get("y_plane"):
        raise ValueError("Use coordinate placement for plane offsets")
    if raw.get("position"):
        raise ValueError("Use either a single point position or a list of locations")
    if len(centers) > 250:
        raise ValueError("Use up to 250 positions per feature")
    for i, c in enumerate(centers):
        if any(dist(c, p) < 1e-6 for p in centers[:i]):
            raise ValueError(f"Position {i + 1} repeats a previous hole centre")
    return centers


def anchors(built, fid, op, args, q, shape):
    raw = profile(op, args)
    plane = built.frames[raw["plane"]]
    directed = raw["hole_direction"] != "Placement normal"
    if directed or raw["hole_boolean"] == "None" or raw["style"] == "Tapered" or raw["targets"]:
        # A tapered hole has no cylinder. For a series the axis starts at
        # the first plate's pilot, regardless of the last pilot's size.
        from .hole_cut import plan

        stations = plan(op, args, q, built.frames, built.shapes, review=True)[0].stations
        for i, s in enumerate(stations, 1):
            key = fid + (".Axis" if i == 1 else f".Axis{i}")
            origin = tuple(s.entry + s.direction * s.seat)
            if directed:
                from core.frames import along

                built.anchors[key] = along(origin, tuple(-s.direction))
            else:
                built.anchors[key] = Frame(origin, plane.x, plane.y, plane.z)
        return
    centers = locations(raw, q, built.frames, built.shapes)
    v = Inputs(raw, q)
    radius = v.positive("diameter") / 2 + (v.number("clearance") if op == "threaded_hole" else 0)
    walls = [
        (f, tuple(center(f.Surface)))
        for f in shape.Faces
        if isinstance(f.Surface, Part.Cylinder)
        and abs(f.Surface.Radius - radius) < 1e-6
        and abs(dot(tuple(axis(f.Surface)), plane.z)) > 1 - 1e-8
    ]
    for i, (x, y) in enumerate(centers, 1):
        origin = plane.point((x, y, 0))
        z = []
        for face, location in walls:
            delta = sub(location, origin)
            if dist(delta, mul(plane.z, dot(delta, plane.z))) < 1e-6:
                z.extend(
                    plane.local_point(tuple(vertex_point(vertex)))[2] for vertex in face.Vertexes
                )
        if z:
            height = (min if raw.get("reverse") else max)(z)
            key = fid + (".Axis" if i == 1 else f".Axis{i}")
            built.anchors[key] = Frame(plane.point((x, y, height)), plane.x, plane.y, plane.z)
        elif len(centers) > 1:
            raise ValueError(f"Position {i} has no identifiable cylindrical wall")
