"""Station-law extensions of selected edges, connected curves and planar profiles."""

from math import cos, sin
import numpy as np
import Part
from FreeCAD import Vector
from modeling.curves import wire
from .extension_fit import fit
from .extension_law import law
from modeling.picks import boundaries
from modeling.sections import Inputs, TOL
from modeling.surfaces import _checked, _sew


OPTIONS = dict(
    reference="Faces", direction="ABS.Z", reverse=False, reverse_normal=False, reverse_base=False,
    distance=3, end_distance=8, length_law="Linear", angle_law="Constant",
    angle=0, end_angle=0, correction=0, side="One-sided", opposite_law="Constant",
    opposite=3, opposite_end=3, spine_method="None", path="", axis="ABS.Z",
    miter="None", project=False, merge_faces=True, lock_ends=False, join_source=False,
    tools=[], support_keys=[], edges=[], tolerance="0.01 mm", angle_tolerance="0.5 deg",
    fit_method="Auto Fit", min_degree=3, max_degree=7, degree=4,
    segments=4, max_segments=32,
)


def _unit(vector, label):
    if vector.Length <= 1e-10:
        raise ValueError(label)
    return vector/vector.Length


def _base(source, v):
    rows = v.raw["edges"]
    if "base_collections" in v.raw:
        from .law_base import resolve_base
        if rows:
            raise ValueError("Choose either base collections or explicit edge positions")
        edges = resolve_base(source, v.raw["base_collections"]).edges
    elif not rows:
        if source.Faces:
            raise ValueError("Pick an edge or connected edges on the source")
        edges = wire(source, "Law extension").OrderedEdges
    else:
        edges = boundaries(source, rows, v.q)
        if len(edges) > 1:
            edges = wire(Part.makeCompound(edges), "Base string").OrderedEdges
    if v.flag("reverse_base"):
        return [edge.reversed() for edge in reversed(edges)]
    return edges


def _support(point, tangent, faces, project, tolerance):
    if not faces:
        raise ValueError("Select a support face or use Vector for a free curve")
    options = []
    for face in faces:
        uv = face.Surface.parameter(point)
        near = face.valueAt(*uv)
        error = (near-point).Length
        if error > tolerance and not project:
            continue
        if not face.isInside(near, tolerance, True):
            continue
        normal = face.normalAt(*uv)
        # At a vertex an end cap can touch the station without supporting
        # any part of the edge passing through it.
        if tangent.cross(normal).Length < 1e-8:
            continue
        out = _unit(tangent.cross(normal), "The curve is normal to its reference face")
        # Use the geometric exterior, independent of incoming edge traversal.
        probe = max(1e-5, min(.01, face.BoundBox.DiagonalLength*1e-5))
        probe_uv = face.Surface.parameter(near + out*probe)
        if face.isInside(face.valueAt(*probe_uv), min(probe/20,1e-6), True):
            out = -out
        options.append((error, near, out, normal))
    if not options:
        raise ValueError("The base must lie on a support face. Check projection and tolerance.")
    options.sort(key=lambda row: row[0])
    a = options[0]
    if any(abs(a[0]-b[0]) < 1e-7 and abs(a[3].dot(b[3])) < 1-1e-6 for b in options[1:]):
        raise ValueError("Ambiguous support normal. Specify a single adjacent face.")
    return (a[1] if project else point), a[2], a[3]


def _axis(frames, name):
    if name not in frames:
        raise ValueError("Select a valid direction")
    return Vector(*frames[name].z)


def _control(v, frames, shapes):
    method = v.raw["spine_method"]
    if method == "None":
        return lambda t, direction: direction
    if method == "Vector":
        orient = _axis(frames, v.raw["axis"])
        return lambda t, direction: orient
    if method == "Curve":
        from curve_tools.kernel import along_path
        if v.raw["path"] not in shapes:
            raise ValueError("Select a spine curve")
        guide = wire(shapes[v.raw["path"]], "Spine")
        return lambda t, direction: along_path(guide, t*guide.Length)[1]
    raise ValueError("Choose a spine method")


def _curve(edge):
    nurbs = edge.toNurbs().Edges[0]
    c = nurbs.Curve
    c.segment(*nurbs.ParameterRange)
    if c.isPeriodic():
        c.setNotPeriodic()
    if edge.Orientation == "Reversed":
        c.reverse()
    return c


def _stations(curve, start, fraction, supports, v, frames, rulings):
    primary, opposite, pitch, spine = rulings
    by_faces = v.raw["reference"] == "Faces"
    vector = None if by_faces else _axis(frames, v.raw["direction"])
    correction = v.number("correction", "angle")
    project = v.flag("project")
    tolerance = v.positive("tolerance")
    lo, hi = curve.getKnots()[0], curve.getKnots()[-1]
    length = curve.length(lo,hi)
    reverse = -1 if v.flag("reverse") else 1
    normal_sign = -1 if v.flag("reverse_normal") else 1

    def station(u, axes=False):
        param = lo + (hi-lo)*u
        point = curve.value(param)
        tangent = curve.tangent(param)[0]
        t = start + fraction * (curve.length(lo,param)/length if u>0 else 0.)
        if by_faces:
            point, direction, second = _support(point, tangent, supports, project, tolerance)
            second = second*normal_sign
        else:
            direction = vector
            second = _unit(tangent.cross(vector), "Choose a vector not parallel to the curve")
        axis = spine(t, tangent)
        if v.raw["spine_method"] != "None":
            direction = _unit(direction-axis*direction.dot(axis), "Spine parallel to the extension")
            n = _unit(axis.cross(direction), "Choose a different spine")
            second = n if n.dot(second) >= 0 else -n
        theta = pitch(t) + correction
        along = (direction*cos(theta) + second*sin(theta))*reverse
        if along.cross(tangent).Length <= 1e-8:
            raise ValueError("An extension direction coincides with the base tangent")
        if axes:
            return point,along,direction*reverse,second*reverse
        ahead = point + along * primary(t)
        behind = point - along * opposite(t) if opposite else point
        return behind, ahead

    return station


def _arc_fraction(curve, fraction):
    if fraction<=0. or fraction>=1.:
        return fraction
    lo,hi = curve.getKnots()[0],curve.getKnots()[-1]
    length = curve.length(lo,hi)
    a, b = 0., 1.
    for _ in range(36):
        u = (a+b)/2
        if curve.length(lo,lo+(hi-lo)*u)/length < fraction:
            a = u
        else:
            b = u
    return (a+b)/2


def _span(curve, start, fraction, supports, v, frames, rulings):
    station = _stations(curve,start,fraction,supports,v,frames,rulings)
    primary,opposite,pitch,_ = rulings
    cuts = []
    for t in sorted({t for law_fn in (primary, opposite, pitch) if law_fn for t in law_fn.breaks}):
        if start + 1e-9 < t < start + fraction - 1e-9:
            cuts.append(_arc_fraction(curve, (t-start)/fraction))
    return fit(curve, station, cuts, v)


def _corner(first, last, mode, distance):
    """Meet outer tangents at a sharp miter or blend over a convex planar gap."""
    a, b = first.value(1,1), last.value(0,1)
    origin = first.value(1,0)
    if (a-b).Length <= TOL:
        return []
    if (origin-last.value(0,0)).Length > distance:
        raise ValueError("Use one side for corner miters on this base")
    ta = first.getDN(1,1,1,0).normalize()
    tb = last.getDN(0,1,1,0).normalize()
    basis = np.array((tuple(ta), tuple(tb)), dtype=float).T
    gap = np.asarray(tuple(b-a))
    lengths, _, rank, _ = np.linalg.lstsq(basis, gap, rcond=None)
    if rank < 2 or np.linalg.norm(basis @ lengths-gap) > distance:
        raise ValueError("Miter requires intersecting outer tangents")
    meeting = a + ta*float(lengths[0])
    if mode == "Sharp":
        first.setPole(first.NbUPoles, 2, meeting)
        last.setPole(1, 2, meeting)
        return []
    if min(lengths) <= TOL:
        raise ValueError("Use Sharp at an internal corner")
    curve = Part.BezierCurve()
    curve.setPoles([a, meeting, b])
    contour = Part.Wire([Part.makeLine(origin,a), curve.toShape(), Part.makeLine(b,origin)])
    try:
        return [Part.Face(contour)]
    except Part.OCCError as exc:
        raise ValueError("Use coplanar rulings for a blended corner") from exc


def _pieces(patch):
    # A linear transition or a rational circle may have a repeated knot.
    # Make the break a real topological edge for downstream Boolean operations.
    cuts = [k for k,m in zip(patch.getUKnots(),patch.getUMultiplicities())
            if m >= patch.UDegree]
    if len(cuts)==2:
        return [patch.toShape()]
    result = []
    for lo,hi in zip(cuts,cuts[1:]):
        span = patch.copy()
        span.segment(lo,hi,0.,1.)
        result.append(span.toShape())
    return result


def _setup(args, q, frames, shapes):
    v = Inputs(OPTIONS | args, q)
    raw = v.raw
    source = shapes.get(raw.get("target"))
    if source is None:
        raise ValueError("Select the base curve or sheet")
    if raw["reference"] not in ("Faces","Vector") or raw["miter"] not in ("None","Sharp","Blend"):
        raise ValueError("Choose a supported reference and miter method")
    if raw["side"] not in ("One-sided","Symmetric","Asymmetric"):
        raise ValueError("Select an extension side")
    owners = raw["tools"]
    keys = raw["support_keys"] or [""] * len(owners)
    if (len(keys) != len(owners) or len(set(zip(owners,keys))) != len(keys)
            or any(k not in shapes or not shapes[k].Faces for k in owners)):
        raise ValueError("Reselect the supporting faces")
    from core.geometry_datums import face_by_token
    supports = []
    for uid,key in zip(owners,keys):
        if key:
            supports.append(face_by_token(shapes[uid],key))
        else:
            supports.extend(shapes[uid].Faces)
    edges = _base(source, v)
    if not supports:
        # A loop or perimeter picked on one face also disambiguates the
        # reference normal at a shared solid edge. Explicit supports win.
        picked = {row["face"] for row in raw.get("base_collections", ()) if "face" in row}
        supports = [face_by_token(source, key) for key in sorted(picked)] or source.Faces
    primary = law(raw, q, shapes, "length")
    opposite = (primary if raw["side"]=="Symmetric" else
                law(raw, q, shapes, "opposite") if raw["side"]=="Asymmetric" else None)
    controls = primary, opposite, law(raw, q, shapes, "angle"), _control(v,frames,shapes)
    return v,source,edges,supports,controls


def base_edges(args, q, shapes):
    """The ordered string used for a position pick, before evaluating its laws."""
    v = Inputs(OPTIONS | args, q)
    source = shapes.get(args.get("target"))
    if source is None:
        raise ValueError("Select a base string before locating a station")
    return _base(source, v)


def station_axes(args, q, frames, shapes, position):
    """Resolve a normalized arc-length location on a multi-edge base string."""
    v,_,edges,supports,controls = _setup(args,q,frames,shapes)
    full = sum(edge.Length for edge in edges)
    left = 0.
    if not 0 <= position <= 1 or full <= TOL:
        raise ValueError("Pick a location on the base string")
    for edge in edges:
        span = edge.Length/full
        if position <= left+span+1e-12:
            curve = _curve(edge)
            u = _arc_fraction(curve, min(1.,max(0.,(position-left)/span)))
            return _stations(curve,left,span,supports,v,frames,controls)(u,axes=True)
        left += span
    raise ValueError("Choose a station on the base string")


def end_axes(args,q,frames,shapes):
    """Exact first and last rulings for dimensions, before fitting or joining."""
    v,_,edges,supports,controls = _setup(args,q,frames,shapes)
    full = sum(edge.Length for edge in edges)
    for edge,u in ((edges[0],0.),(edges[-1],1.)):
        fraction = edge.Length/full
        start = 1.-fraction if u else 0.
        station = _stations(_curve(edge),start,fraction,supports,v,frames,controls)
        yield station(u,axes=True)


def build(args, q, frames, shapes):
    v,source,edges,supports,controls = _setup(args,q,frames,shapes)
    raw = v.raw
    full = sum(edge.Length for edge in edges)
    previous = 0.
    patches = []
    for edge in edges:
        if edge.Length <= TOL:
            raise ValueError("Cannot extend a zero length edge")
        fraction = edge.Length/full
        patches.append(_span(_curve(edge), previous, fraction, supports, v, frames, controls))
        previous += fraction
    tol = v.positive("tolerance")
    corners = []
    if raw["miter"] != "None":
        for a, b in zip(patches, patches[1:]):
            corners.extend(_corner(a, b, raw["miter"], tol))
        if len(patches)>1 and (patches[-1].value(1,0)-patches[0].value(0,0)).Length <= TOL:
            corners.extend(_corner(patches[-1], patches[0], raw["miter"], tol))
    faces = [face for s in patches for face in _pieces(s)] + corners
    if v.flag("join_source"):
        if not source.Faces or source.Solids or controls[1] is not None:
            raise ValueError("Join to a sheet using a one-sided extension")
        return _sew([*source.Faces, *faces], tolerance=tol)
    if len(faces)==1:
        return _checked(faces[0])
    if v.flag("merge_faces") or raw["spine_method"]!="None":
        try:
            return _sew(faces, tolerance=tol).removeSplitter()
        except ValueError:
            if raw["miter"] != "None":
                raise
    # Adjacent extensions touch at the original vertex even without a miter.
    # Share coincident vertices and edges, but never split a crossing face.
    joined, groups = faces[0].generalFuse(faces[1:])
    if (len(joined.Faces)!=len(faces) or any(len(group)!=1 for group in groups)
            or abs(joined.Area-sum(f.Area for f in faces)) > max(TOL,TOL*joined.Area)):
        raise ValueError("The extended panels intersect. Reduce the length or choose a miter.")
    return _checked(joined)
