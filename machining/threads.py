"""Custom helical grooves on complete uninterrupted cylinders.

The profile is a truncated V defined by pitch and radial depth. It does not
encode a fit class or claim correspondence to a published fastener series.
"""

from dataclasses import dataclass
from math import ceil, isclose, pi

from FreeCAD import Vector
import Part

from core.frames import along
from detailing.solids import solid, volume
from direct.details import _wall
from direct.seeds import cylinder_kind, resolve
from modeling.kernel import _entry
from modeling.sections import TOL, placed
from .fields import CHOICES


def _pieces(path, *, radial):
    """Partition a continuous helical spine without fitting or sampling it."""
    if len(path.Edges) != 1:
        return path
    edge = path.Edges[0]
    curve = edge.Curve
    if not isinstance(curve, Part.BSplineCurve) or edge.Orientation != "Forward":
        return path
    a, b = edge.ParameterRange
    knots = [a] + [t for t in curve.getKnots() if a < t < b] + [b]
    if radial and len(knots) > 129:
        raise ValueError("Shorten the modeled radial thread or use Symbolic")
    if 2 < len(knots) <= (129 if radial else 128):
        return Part.Wire([curve.toShape(x, y) for x, y in zip(knots, knots[1:])])
    return path


@dataclass
class Thread:
    origin: Vector
    direction: Vector
    radius: float
    internal: bool
    pitch: float
    length: float
    depth: float
    left: bool
    runout: float
    starts: int = 1

    @property
    def lead(self):
        return self.pitch * self.starts

    def _phased(self, shape):
        if self.starts == 1:
            return self.orient(shape)
        tools = []
        for i in range(self.starts):
            item = shape.copy()
            item.rotate(Vector(), Vector(0, 0, 1), 360 * i / self.starts)
            tools.append(item)
        return self.orient(Part.makeCompound(tools))

    def orient(self, shape):
        # A quarter turn keeps the cutter lead away from the usual cylinder seam.
        shape.rotate(Vector(), Vector(0, 0, 1), 90)
        return placed(shape, along(tuple(self.origin), tuple(self.direction)))

    def curve(self):
        main = self.length - self.runout
        path = Part.makeHelix(self.lead, main, self.radius, 0, self.left)
        if self.runout > TOL:
            # Separate edges share the pitch and station at the start of runout.
            tail = Part.makeHelix(self.lead, self.runout, self.radius, 0, self.left)
            tail.rotate(Vector(), Vector(0, 0, 1), (-360 if self.left else 360) * main / self.lead)
            tail.translate(Vector(0, 0, main))
            path = Part.Wire([*path.Edges, *tail.Edges])
        return self._phased(path)

    def envelope(self):
        """The entire root annulus must fit in uninterrupted material."""
        r = self.radius
        inside, outside = (r, r + self.depth) if self.internal else (r - self.depth, r)

        def cylinder(radius):
            return Part.makeCylinder(radius, self.length, self.origin, self.direction)

        return cylinder(outside).cut(cylinder(inside))

    def _sweep(self, *, split_path=False):
        # One pitch of extra lead puts the pipe caps beyond both clipping
        # planes. OCCT occasionally emits C0 surfaces for particular spans.
        # Extend by further turns only until the temporary faces are smooth.
        sign = 1 if self.internal else -1
        inner = self.radius + sign * self.depth
        outer = self.radius - sign * min(0.35 * self.depth, 0.25 * self.radius)
        p = self.lead
        profile = [
            Vector(r, 0, self.pitch * z - p)
            for r, z in ((outer, -0.43), (inner, -0.065), (inner, 0.065), (outer, 0.43))
        ]
        section = Part.makePolygon(profile + profile[:1])

        def valid(tool):
            return (
                not tool.isNull()
                and tool.isValid()
                and all(f.Surface.Continuity != "C0" for f in tool.Faces)
            )

        for extra in range(8):
            turns = ceil(self.length / p + 1.5) + extra
            path = Part.makeHelix(p, p * turns, self.radius, 0, self.left)
            path.translate(Vector(0, 0, -p))
            if split_path:
                # Long helical faces against a curved pilot rim are costly to
                # check for self-intersection. Split the exact spine at its
                # existing knots so the checker can bound short spans instead.
                path = _pieces(path, radial=True)
            pipe = path.makePipeShell([section], True, True)
            if valid(pipe):
                return pipe
            # For high leads the global sweep can carry C0 supports even
            # when the helix itself is smooth. Split the exact B-spline at
            # its knots and retry piecewise, with a bounded face count.
            if not extra and not split_path and self.starts > 1:
                pieces = _pieces(path, radial=False)
                if pieces is not path:
                    pipe = pieces.makePipeShell([section], True, True)
                    if valid(pipe):
                        return pipe
        raise ValueError("Could not sweep a smooth thread. Adjust the pitch or modeled length.")

    def cutter(self, *, split_path=False):
        tool = self._sweep(split_path=split_path)
        # Use an axial clip even for a full-length thread, so the lead cannot
        # gouge a shoulder or blind floor beyond the end of this cylinder.
        span = self.radius + self.depth + 1
        tool = tool.common(Part.makeCylinder(span, self.length))
        if self.runout > TOL:
            height = self.length - self.runout
            root = self.radius + (1 if self.internal else -1) * self.depth
            # The envelope returns linearly from full radial depth to
            # the pilot radius. A small lead avoids coincident root faces.
            lead = min(self.runout * 0.02, height * 0.5)
            start = height - lead
            r0 = root + (root - self.radius) * lead / self.runout
            if r0 <= TOL:
                raise ValueError("Reduce thread depth for the requested runout")
            taper = Part.makeCone(r0, self.radius, self.runout + lead, Vector(0, 0, start))
            if self.internal:
                limit = Part.makeCylinder(r0, start).fuse(taper)
                tool = tool.common(limit)
            else:
                tool = tool.cut(taper)
        return self._phased(solid(tool))

    def machine(self, body, symbolic, *, radial=False):
        region = self.envelope()
        material = body.common(region)
        if not isclose(material.Volume, region.Volume, rel_tol=1e-7, abs_tol=1e-6):
            raise ValueError("The thread would cross an opening or break through a wall")
        if symbolic:
            return body
        cutter = self.cutter(split_path=radial and self.length / self.lead > 7)
        expected = self.removal()
        # A coincident end cap or cylinder seam can confuse a Boolean cut even
        # when its output passes isValid(). Retry that operation locally at a
        # small fraction of profile size and check the same analytic integral.
        for fuzzy in (0, min(1e-5, self.pitch * 1e-4, self.depth * 1e-4)):
            try:
                result = solid(body.cut(cutter, fuzzy))
                removed = body.Volume - result.Volume
                if not isclose(removed, expected, rel_tol=0.003, abs_tol=1e-7):
                    continue
                result.check(True)
                return result
            except (ValueError, Part.OCCError, RuntimeError):
                continue
        raise ValueError(
            "The helical cut did not pass the volume and topology checks. Adjust pitch, depth or length."
        )

    def removal(self):
        # At relative radial depth t, the fraction of a turn removed is
        # f - k*t. Integrate 2*pi*(r + sign*d*t)*d over the profile. The
        # tapered zone retains only the fraction 1-t of the full axial reach.
        d, r = self.depth, self.radius
        k = 0.73 * d / (d + min(0.35 * d, 0.25 * r))
        f = 0.13 + k
        signed = d if self.internal else -d
        full = r * (f - k / 2) + signed * (f / 2 - k / 3)
        tapered = r * (f / 2 - k / 6) + signed * (f / 6 - k / 12)
        return 2 * pi * d * (full * (self.length - self.runout) + tapered * self.runout)


def specification(v, entry, direction, radius, internal, wall_length):
    for k in CHOICES:
        if v.raw.get(k) not in CHOICES[k]:
            raise ValueError(f"Select a valid {k}")
    pitch = v.positive("pitch")
    length = v.positive("length")
    depth = v.positive("thread_depth")
    start = v.number("start")
    runout = v.number("runout")
    starts = v.number("starts", None) if "starts" in v.raw else 1
    if not 1 <= starts <= 4 or starts != int(starts):
        raise ValueError("Use 1 to 4 whole thread starts")
    if start < 0 or start + length > wall_length + TOL:
        raise ValueError("The thread start and length must fit the cylindrical wall")
    if not 0 <= runout < length - TOL:
        raise ValueError("Runout must be nonnegative and shorter than the thread")
    if not internal and depth >= radius - TOL:
        raise ValueError("External thread depth must be smaller than the shaft radius")
    if length / pitch > 1000:
        raise ValueError("Reduce the number of turns to 1,000 or fewer")
    return Thread(
        entry + direction * start,
        direction,
        radius,
        internal,
        pitch,
        length,
        depth,
        v.raw["hand"] == "Left",
        runout,
        int(starts),
    )


def on_wall(body, v):
    face = resolve(body, v.raw["face"])
    h, _ = _wall(face)
    kind = cylinder_kind(face)
    u0, u1, lo, hi = face.ParameterRange
    if kind not in ("Outer", "Bore") or abs(u1 - u0 - 2 * pi) > TOL:
        raise ValueError("Choose a full cylindrical shaft or bore wall")
    surface = face.Surface
    reverse = v.flag("reverse")
    entry = surface.Center + surface.Axis * (hi if reverse else lo)
    direction = -surface.Axis if reverse else surface.Axis
    return specification(v, entry, direction, surface.Radius, kind == "Bore", h)


def pilot(body, v, plane, *, display=False):
    """Compute the pilot position and actual uninterrupted entry-to-exit length."""
    clearance = v.number("clearance")
    if clearance < 0:
        raise ValueError("Enter a nonnegative radial clearance")
    r = v.positive("diameter") / 2 + clearance
    entry, direction, reach = _entry(body, v, plane)
    hits = body.section(Part.makeLine(entry - direction, entry + direction * reach))
    levels = sorted(
        direction.dot(vertex.Point - entry)
        for vertex in hits.Vertexes
        if direction.dot(vertex.Point - entry) > TOL
    )
    if not levels:
        raise ValueError("No exit face at the selected hole center")
    if v.flag("through"):
        if len(levels) != 1:
            raise ValueError("A through thread needs an uninterrupted thickness")
        h = levels[0]
    else:
        h = v.positive("depth")
        if h >= levels[0] - TOL:
            raise ValueError(
                "Blind pilot depth reaches the back wall. Choose Through or reduce depth."
            )
    spec = specification(v, entry, direction, r, True, h)
    if display:
        return body, spec
    drill = Part.makeCylinder(r, h, entry, direction)
    drilled = solid(volume(body.cut(drill), body.Volume - pi * r * r * h))
    walls = [
        f
        for f in drilled.Faces
        if isinstance(f.Surface, Part.Cylinder)
        and cylinder_kind(f) == "Bore"
        and abs(f.Surface.Radius - r) < TOL
        and f.Surface.Axis.cross(direction).Length < TOL
        and (f.Surface.Center - entry).cross(direction).Length < TOL
    ]
    if len(walls) != 1 or not isclose(_wall(walls[0])[0], h, abs_tol=TOL):
        raise ValueError("The pilot needs one complete bore normal to its end faces")
    return drilled, spec
