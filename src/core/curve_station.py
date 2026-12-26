"""Trim-aware datum stations on an exact, explicitly identified edge.

Stored distances are document quantities. The geometry kernel works in mm.
Station direction follows increasing curve parameter, independent of which
of two neighboring faces contributed the selected edge.
"""
from math import dist, hypot

from .frames import Frame, along, cross, dot, mul, sub, unit
from .cad_values import location as curve_location, axis as curve_axis

LOCATIONS = ("Distance", "Arc length %", "Through point", "Nearest point",
             "Parameter", "Parameter %", "Fraction")
DIRECTIONS = ("Tangent", "Normal", "Binormal")
PLANE_DIRECTIONS = ("Normal to vector","Parallel to vector","Through axis","Relative to object")
ON_CURVE = ("Along curve", "Curve tangent", "Normal to curve")


def _parameter_at_length(edge, distance):
    length = edge.Length
    if length < 1e-8:
        raise ValueError("Choose a nondegenerate edge")
    if distance < -1e-8 or distance > length+1e-8:
        raise ValueError(f"Use a distance within the edge length of {length:.7g} mm")
    if distance <= 0:
        return edge.FirstParameter
    if distance >= length:
        return edge.LastParameter
    return edge.getParameterByLength(distance)


def _point_parameter(edge, point, projected):
    """Resolve only an unambiguous location on the trimmed edge, including its ends."""
    import Part
    from FreeCAD import Vector
    if projected and isinstance(edge.Curve, Part.Circle):
        radius_vector = Vector(*point) - curve_location(edge.Curve)
        if radius_vector.cross(curve_axis(edge.Curve)).Length <= 1e-8:
            raise ValueError("Every point on this circle is equally near. Choose another point")
    distance, pairs, supports = edge.distToShape(Part.Vertex(Vector(*point)))
    if not projected and distance > 1e-6:
        raise ValueError("Choose a point on the selected curve or use Nearest point")
    if len(pairs) != 1 or len(supports) != 1:
        raise ValueError("The nearest position is ambiguous. Choose a point on the curve")
    first, last = edge.ParameterRange
    hit = tuple(pairs[0][0])
    if dist(hit,tuple(edge.valueAt(first))) <= 1e-7:
        return first
    if dist(hit,tuple(edge.valueAt(last))) <= 1e-7:
        return last
    kind, _, parameter, *_ = supports[0]
    if (kind != "Edge" or parameter is None or not first <= parameter <= last or
            dist(hit, tuple(edge.valueAt(parameter))) > 1e-6):
        raise ValueError("The point has no unique location on this edge")
    return parameter


def length_to(edge, parameter):
    """Distance along the trimmed interval, never the length of a display chord."""
    if parameter <= edge.FirstParameter:
        return 0.
    if parameter >= edge.LastParameter:
        return edge.Length
    return edge.Curve.length(edge.FirstParameter,parameter)


def position_value(edge, parameter, location, last, factor, point_at=None):
    """Inverse of station for a drag or a unit switch. Factor is mm per unit."""
    first, end = edge.ParameterRange
    if location == "Parameter":
        return "parameter",parameter
    if location == "Parameter %":
        return "percent",100*((end-parameter) if last else (parameter-first))/(end-first)
    distance = length_to(edge,parameter)
    if location in ("Through point","Nearest point"):
        if point_at is None:
            raise ValueError("Pick the reference point before moving its offset")
        return "point_offset",(distance-length_to(edge,point_at))/factor
    if last:
        distance = edge.Length-distance
    if location == "Distance":
        return "station",distance/factor
    if location == "Arc length %":
        return "percent",100*distance/edge.Length
    if location == "Fraction":
        return "fraction",distance/edge.Length
    raise ValueError("Choose a valid curve location method")


def station(edge, args, quantities, frames):
    mode = args.get("location", "Distance" if args.get("method") == "Along curve" else "Fraction")
    if mode not in LOCATIONS:
        raise ValueError("Choose a valid curve location method")
    first, last = edge.ParameterRange
    if mode == "Parameter":
        parameter = quantities.read(args.get("parameter", first), None)
        if not first <= parameter <= last:
            raise ValueError(f"Use a curve parameter from {first:.8g} to {last:.8g}")
        return parameter
    if mode in ("Through point", "Nearest point"):
        key = args.get("station_point")
        if not key or key not in frames:
            raise ValueError("Choose a point to locate the station on the curve")
        parameter = _point_parameter(edge,frames[key].o,mode == "Nearest point")
        offset = quantities.read(args.get("point_offset",0), "length")
        if not offset:
            return parameter
        here = length_to(edge,parameter)
        return _parameter_at_length(edge,here+offset)
    if mode == "Distance":
        step = quantities.read(args.get("station",0),"length")
    else:
        if mode == "Fraction":
            fraction = quantities.read(args.get("fraction",.5),None)
            if not 0 <= fraction <= 1:
                raise ValueError("Use a fraction between zero and one")
        else:
            fraction = quantities.read(args.get("percent",50),None) / 100
            if not 0 <= fraction <= 1:
                raise ValueError("Use a percentage from 0 to 100")
        if mode == "Parameter %":
            return first + (last-first) * (1-fraction if args.get("last") else fraction)
        step = edge.Length*fraction
    return _parameter_at_length(edge, edge.Length-step if args.get("last") else step)


def station_frame(edge, args, quantities, frames):
    t = station(edge,args,quantities,frames)
    p = tuple(edge.valueAt(t))
    if args["method"] == "Along curve":
        return Frame(p)
    direction = args.get("curve_direction","Tangent")
    if direction in PLANE_DIRECTIONS and args["method"]=="Normal to curve":
        support = "plane" if direction=="Relative to object" else "axis"
        ref = frames.get(args.get(support))
        if ref is None:
            raise ValueError("Choose a reference " + support + " for the plane orientation")
        if direction in ("Normal to vector","Relative to object"):
            return along(p,ref.z)
        if direction=="Through axis":
            normal = unit(cross(ref.z,sub(p,ref.o)), "The point must lie off the chosen axis")
        else:
            z = unit(tuple(edge.tangentAt(t)), "Curve tangent")
            normal = unit(sub(z,mul(ref.z,dot(ref.z,z))), "The chosen direction must not follow the tangent")
        return Frame(p,ref.z,cross(normal,ref.z),normal)
    if direction not in DIRECTIONS:
        raise ValueError("Choose Tangent, Normal or Binormal")
    tangent = unit(tuple(edge.tangentAt(t)), "Curve tangent")
    if direction == "Tangent" and not args.get("frenet"):
        return along(p,tangent)
    _, d1, d2 = edge.Curve.getD2(t)
    acceleration = tuple(d2)
    normal_component = sub(acceleration,mul(tangent,dot(acceleration,tangent)))
    if hypot(*normal_component) <= max(1e-12,1e-12*hypot(*tuple(d1))**2):
        raise ValueError("Normal and binormal require nonzero curvature. Choose Tangent or another station")
    normal = unit(normal_component, "Curve normal")
    binormal = unit(cross(tangent,normal),"Curve binormal")
    if direction == "Normal":
        return Frame(p,binormal,tangent,normal)
    if direction == "Binormal":
        return Frame(p,tangent,normal,binormal)
    return Frame(p,normal,binormal,tangent)
