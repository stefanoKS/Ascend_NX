"""Thread-independent progressive CPU ray tracing of a detached display snapshot.

Construct Scene in the render worker, then accumulate successive render() results
in the caller. One call returns one display-ready RGB pass. There is no shared
random state, CAD object, OpenGL context or image history. Construction raises
InterruptedError on cancellation. A cancelled render returns None.
"""

from math import cos, isfinite, pi, sin, sqrt
from numbers import Integral, Real

import numpy as np

from .lighting import Lighting


# Bound the snapshot and final image independently. Intermediate intersection
# packets never grow with pixels times triangles.
_MAX_TRIANGLES = 1_000_000
_MAX_POINTS = 4_000_000
_MAX_PIXELS = 4096 * 2304
_BATCH = 8192
_PACKET = 32768
_QUALITY = ("Interactive", "Quality", "Studio")


def _check(cancelled):
    if cancelled():
        raise InterruptedError("Render cancelled")


def _number(value):
    if isinstance(value, bool) or not isinstance(value, Real) or not isfinite(value):
        raise ValueError("Supply finite numeric settings")
    return float(value)


def _array(value, shape, name):
    a = np.asarray(value)
    if a.shape != shape or a.dtype.kind not in "fiu" or not np.isfinite(a).all():
        raise ValueError(f"Invalid {name}")
    return a.astype(np.float64, copy=True)


def _dot(a, b):
    return np.einsum("...i,...i->...", a, b)


def _unit(a):
    return a / np.maximum(np.sqrt(_dot(a, a))[..., None], 1e-30)


def _camera(camera):
    axes = _array(camera["axes"], (3, 3), "camera axes")
    if not np.allclose(axes @ axes.T, np.eye(3), rtol=0, atol=1e-6) or np.linalg.det(axes) < 0:
        raise ValueError("Use a right-handed orthonormal camera")
    focus = _array(camera["focus"], (3,), "camera focus")
    center = _array(camera["center"], (2,), "camera center")
    span = _number(camera["span"])
    eye = None if camera["eye"] is None else _number(camera["eye"])
    if span <= 0 or (eye is not None and eye <= 0):
        raise ValueError("Camera span and perspective eye distance must be positive")
    return axes, focus, center, span, eye


def _inputs(items, tint, cancelled):
    total = count = 0
    batches = []
    for item in items:
        _check(cancelled)
        p, t, n = (np.asarray(item[k]) for k in ("points", "triangles", "normals"))
        if p.ndim != 2 or p.shape[1] != 3 or p.dtype.kind not in "iuf":
            raise ValueError("Supply XYZ mesh points")
        if n.shape != p.shape or n.dtype.kind not in "iuf":
            raise ValueError("Supply one normal per mesh point")
        if t.ndim != 2 or t.shape[1] != 3 or t.dtype.kind not in "iu":
            raise ValueError("Supply integer triangle index triples")
        total += len(t)
        count += len(p)
        if total > _MAX_TRIANGLES or count > _MAX_POINTS:
            raise ValueError("Reduce the view to at most 1,000,000 triangles and 4,000,000 points")
        for start in range(0, len(p), _PACKET):
            _check(cancelled)
            part = slice(start, start + _PACKET)
            if not np.isfinite(p[part]).all() or not np.isfinite(n[part]).all():
                raise ValueError("Mesh positions and normals must be finite")
        if len(t) and (t.min() < 0 or t.max() >= len(p)):
            raise ValueError("A triangle references a missing point")
        rgb = _array(item["color"], (3,), "model color")
        alpha = _number(item["opacity"])
        if np.any((rgb < 0) | (rgb > 1)) or not 0 <= alpha <= 1:
            raise ValueError("Set model colors and opacity between 0 and 1")
        if len(t) and alpha > 0:
            # The viewport supplies display RGB. Light and composite in linear space.
            color = rgb if tint is None else np.asarray(tint)
            batches.append((p, t, n, color ** 2.2, alpha))
    return batches


def _spread(bits):
    """Place ten bits in every third position of a spatial sorting key."""
    bits = (bits | (bits << 16)) & 0x030000FF
    bits = (bits | (bits << 8)) & 0x0300F00F
    bits = (bits | (bits << 4)) & 0x030C30C3
    return (bits | (bits << 2)) & 0x09249249


def _hierarchy(lo, hi, cancelled):
    # Morton order keeps nearby triangles in the same subtree. Pair adjacent
    # boxes bottom up. A final unpaired box has only a left child.
    _check(cancelled)
    center = (lo + hi) * 0.5
    center -= center.min(axis=0)
    center *= 1023 / np.maximum(center.max(axis=0), 1e-30)
    x, y, z = center.astype(np.uint32).T
    _check(cancelled)
    order = np.argsort(_spread(x) | (_spread(y) << 1) | (_spread(z) << 2),
                       kind="stable").astype(np.int32)
    del center, x, y, z
    _check(cancelled)
    levels = [(lo[order], hi[order])]
    while len(levels[-1][0]) > 1:
        _check(cancelled)
        a, b = levels[-1]
        first = np.arange(0, len(a), 2)
        levels.append((np.minimum.reduceat(a, first, axis=0),
                       np.maximum.reduceat(b, first, axis=0)))
    return order, levels


class _Mesh:
    """Camera-relative triangle planes, barycentric gradients and a binary BVH."""

    def __init__(self, batches, axes, focus, cancelled):
        count = sum(len(t) for _, t, *_ in batches)
        if not count:
            raise ValueError("Show at least one visible face to render")
        self.vertex, self.normal, self.du, self.dv = np.empty((4, count, 3))
        self.smooth = np.empty((count, 3, 3), dtype=np.float32)
        self.material = np.empty(count, dtype=np.int32)
        self.colors = np.array([item[3] for item in batches])
        self.opacity = np.array([item[4] for item in batches])
        lo, hi = np.empty((2, count, 3))
        self.up = axes[:, 2].copy()
        self.floor = np.inf
        end = 0
        for material, (points, triangles, normals, _, _) in enumerate(batches):
            for start in range(0, len(triangles), _BATCH):
                _check(cancelled)
                indices = triangles[start:start + _BATCH]
                world = points[indices] - focus
                a, b, c = np.einsum("nvi,ki->vnk", world, axes)
                e, f = b - a, c - a
                g = np.cross(e, f)
                area = np.sqrt(_dot(g, g))
                # Clipping can leave a zero-area sliver on the section plane.
                valid = area > 1e-14 * np.sqrt(_dot(e, e) * _dot(f, f))
                if not valid.any():
                    continue
                part = slice(end, end + int(valid.sum()))
                end = part.stop
                a, b, c, e, f = (v[valid] for v in (a, b, c, e, f))
                inv_area = 1 / area[valid, None]
                normal = g[valid] * inv_area
                self.vertex[part] = a
                self.normal[part] = normal
                self.du[part] = np.cross(f, normal) * inv_area
                self.dv[part] = np.cross(normal, e) * inv_area
                ns = np.einsum("nvi,ki->nvk", normals[indices[valid]], axes)
                self.smooth[part] = _unit(ns)
                self.material[part] = material
                lo[part] = np.minimum(np.minimum(a, b), c)
                hi[part] = np.maximum(np.maximum(a, b), c)
                self.floor = min(self.floor, world[valid, :, 2].min())
        if not end:
            raise ValueError("Show at least one non-degenerate face")
        lo, hi = lo[:end], hi[:end]
        self.low, self.high = lo.min(axis=0), hi.max(axis=0)
        self.size = np.linalg.norm(self.high - self.low)
        self.eps = max(1e-9 * self.size, 1e-14 * np.max(np.abs((self.low, self.high))))
        self.floor -= 8 * self.eps
        lo -= self.eps
        hi += self.eps
        self.order, self.levels = _hierarchy(lo, hi, cancelled)
        _check(cancelled)

    def trace(self, origins, directions, cancelled, limit=np.inf):
        """Find the nearest positive, two-sided hit for each ray in a packet."""
        n = len(origins)
        distance = np.full(n, limit, dtype=np.float64)
        face = np.full(n, -1, dtype=np.int32)
        inverse = np.divide(1., directions, out=np.full_like(directions, 1e60),
                            where=np.abs(directions) > 1e-30)
        stack = [(len(self.levels) - 1, np.arange(n, dtype=np.int32),
                  np.zeros(n, dtype=np.int32))]
        while stack:
            _check(cancelled)
            level, rays, nodes = stack.pop()
            lo, hi = self.levels[level]
            near = np.full(len(rays), self.eps)
            far = distance[rays]
            for axis in range(3):
                x = origins[rays, axis]
                inv = inverse[rays, axis]
                a = (lo[nodes, axis] - x) * inv
                b = (hi[nodes, axis] - x) * inv
                np.maximum(near, np.minimum(a, b), out=near)
                np.minimum(far, np.maximum(a, b), out=far)
            keep = near <= far
            if not keep.any():
                continue
            rays, nodes = rays[keep], nodes[keep]
            if level == 0:
                self._triangles(origins, directions, rays, self.order[nodes], distance, face)
                continue
            # Limit temporary arrays even for fully overlapping subtrees.
            count = len(self.levels[level - 1][0])
            for i in range(0, len(rays), _PACKET // 2):
                block = slice(i, i + _PACKET // 2)
                child = np.repeat(2 * nodes[block], 2)
                child[1::2] += 1
                paired = np.repeat(rays[block], 2)
                if count % 2:
                    exists = child < count
                    paired, child = paired[exists], child[exists]
                stack.append((level - 1, paired, child))
        return face, distance

    def _triangles(self, origins, directions, rays, tris, distance, face):
        g = self.normal[tris]
        d = directions[rays]
        offset = origins[rays] - self.vertex[tris]
        denom = _dot(d, g)
        t = np.divide(-_dot(offset, g), denom, out=np.zeros_like(denom),
                      where=np.abs(denom) > 1e-14)
        hit = offset + d * t[:, None]
        u, v = _dot(hit, self.du[tris]), _dot(hit, self.dv[tris])
        inside = ((t > self.eps) & (t <= distance[rays]) &
                  (u >= -1e-10) & (v >= -1e-10) & (u + v <= 1 + 1e-10))
        rays, tris, t = rays[inside], tris[inside], t[inside]
        # At shared edges and coincident faces, consistently prefer the
        # earliest submitted triangle regardless of BVH packet ordering.
        nearer = (t < distance[rays]) | (face[rays] < 0)
        face[rays[nearer]] = len(self.vertex)
        np.minimum.at(distance, rays, t)
        nearest = t == distance[rays]
        np.minimum.at(face, rays[nearest], tris[nearest])

    def normals(self, points, faces, incident):
        delta = points - self.vertex[faces]
        u, v = _dot(delta, self.du[faces]), _dot(delta, self.dv[faces])
        weights = np.stack((1 - u - v, u, v), axis=1)
        smooth = _unit(np.einsum("ni,nij->nj", weights, self.smooth[faces]))
        geometric = self.normal[faces]
        geometric[_dot(geometric, incident) > 0] *= -1
        smooth[_dot(smooth, geometric) < 0] *= -1
        fallback = (_dot(smooth, smooth) < .5) | (_dot(smooth, incident) >= 0)
        smooth[fallback] = geometric[fallback]
        return smooth, geometric

def _basis(direction):
    tangent = _unit(np.cross(direction, (0., 1., 0.) if abs(direction[1]) < .9 else (1., 0., 0.)))
    return tangent, np.cross(direction, tangent)


def _sequence(pixels, sample):
    """Scramble the starting phase per pixel, then advance by the same sequence."""
    h = (pixels.astype(np.uint32) + 1) * np.uint32(0x9E3779B9)
    h ^= h >> 16
    h *= np.uint32(0x85EBCA6B)
    h ^= h >> 13
    u = ((h & 65535) / 65536 + sample * .75487766625) % 1
    v = ((h >> 16) / 65536 + sample * .569840291) % 1
    return u, 2 * pi * v


def _disk(direction, sample, radius):
    """A repeatable low-discrepancy sequence across a circular light source."""
    if not sample:
        return direction
    tangent, bitangent = _basis(direction)
    angle = 2 * pi * ((sample * .7548776662466927) % 1)
    r = radius * sqrt((sample * .5698402909980532) % 1)
    offset = cos(angle) * tangent + sin(angle) * bitangent
    return _unit(direction + r * offset)


def _environment(direction):
    # Reflected studio ceiling, dark horizon and two broad rectangular softboxes.
    x, y, _ = direction.T
    sky = np.clip(.5 + .5 * y, 0., 1.)
    color = .07 + .56 * sky**2 + .17 * np.maximum(-y, 0)
    color += .97 * np.exp(-((y - .65) / .17)**4 - ((x + .25) / .76)**4)
    color += .68 * np.exp(-((x - .89) / .08)**4 - (y / .6)**4)
    return color[:, None] * np.array((.94, .975, 1.))


def _display(rgb):
    # Soft highlight shoulder leaves most of the swatch range unchanged.
    np.maximum(rgb, 0., out=rgb)
    bright = rgb > .77
    rgb[bright] = 1 - .23 * np.exp((.77 - rgb[bright]) / .23)
    return np.power(rgb, 1 / 2.2)


class _Pass:
    """All per-pass shading state is local to the worker calling render."""

    def __init__(self, scene, quality, sample, cancelled):
        self.mesh = scene.mesh
        self.cancelled = cancelled
        self.level = _QUALITY.index(quality)
        self.sample = sample
        _, self.ambient, self.diffuse, self.specular, self.power = scene.surface
        self.lights = []
        for i, (direction, intensity) in enumerate(scene.lights):
            if intensity <= 0:
                continue
            direction = _unit(np.asarray(direction, dtype=float))
            count = 3 if self.level == 2 and i == 0 else 1
            # Leave a darker side on planar parts, even with both fill
            # sources enabled. The key retains its full relative intensity.
            strength = intensity * (1., .50, .26)[i] / count
            for j in range(count):
                source = _disk(direction, count * sample + j, .145 if i == 0 else .22)
                self.lights.append((source, strength, i, count * sample + j))

    def _visibility(self, points, source, pixels, phase):
        """Trace to a distant area light, attenuating through transparent layers."""
        mesh = self.mesh
        result = np.ones(len(points))
        active = np.arange(len(points))
        if self.level or self.sample:
            # Distribute penumbra samples within each patch of the light.
            # Per-pixel variation avoids a stack of hard-edged silhouettes.
            u, phi = _sequence(pixels, phase)
            radius = (.085 if self.level == 2 else .055) * np.sqrt(u)
            tangent, bitangent = _basis(source)
            rays = _unit(source + (radius * np.cos(phi))[:, None] * tangent
                         + (radius * np.sin(phi))[:, None] * bitangent)
        else:
            rays = np.broadcast_to(source, points.shape)
        for _ in range(4):
            faces, distance = mesh.trace(points, rays, self.cancelled)
            hit = faces >= 0
            if not hit.any():
                break
            active = active[hit]
            result[active] *= 1 - mesh.opacity[mesh.material[faces[hit]]]
            keep = result[active] > .002
            if not keep.any():
                break
            active = active[keep]
            rows = np.flatnonzero(hit)[keep]
            rays = rays[rows]
            points = points[rows] + (distance[rows, None] + mesh.eps * 5) * rays
        return result

    def _occlusion(self, points, normals, pixels):
        """One cosine-weighted short ray per shaded point in Studio mode."""
        u, phi = _sequence(pixels, self.sample + 29)
        ref = np.zeros_like(points)
        ref[:, 2] = 1
        ref[np.abs(normals[:, 2]) > .9] = (1., 0., 0.)
        tangent = _unit(np.cross(normals, ref))
        rays = (np.sqrt(1 - u)[:, None] * normals +
                (np.sqrt(u) * np.cos(phi))[:, None] * tangent +
                (np.sqrt(u) * np.sin(phi))[:, None] * np.cross(normals, tangent))
        limit = .18 * self.mesh.size
        faces, distance = self.mesh.trace(points, rays, self.cancelled, limit)
        weight = 1 - distance / limit
        hit = faces >= 0
        weight[hit] *= self.mesh.opacity[self.mesh.material[faces[hit]]]
        return weight

    def _reflected(self, origins, directions, floor=None):
        """A single specular bounce, terminating in the studio environment."""
        mesh = self.mesh
        env = _environment(directions) if floor is None else floor.copy()
        faces, distance = mesh.trace(origins, directions, self.cancelled)
        hit = faces >= 0
        if hit.any():
            points = origins[hit] + distance[hit, None] * directions[hit]
            rgb = self._surface(points, faces[hit], directions[hit], None)
            alpha = mesh.opacity[mesh.material[faces[hit]], None]
            if floor is not None:
                alpha *= .16 * np.exp(-3.5 * distance[hit, None] / mesh.size)
            env[hit] += alpha * (rgb - env[hit])
        return env

    def _surface(self, points, faces, incident, pixels):
        mesh = self.mesh
        normal, outward = mesh.normals(points, faces, incident)
        start = points + outward * (5 * mesh.eps)
        base = mesh.colors[mesh.material[faces]]
        cosine = np.clip(-_dot(incident, normal), 0., 1.)
        light = self.ambient * (.76 + .24 * _dot(normal, mesh.up))
        shine = np.zeros(len(points))
        for source, strength, index, phase in self.lights:
            lambert = _dot(normal, source).clip(0., 1.)
            if pixels is not None and index <= self.level:
                lit = (lambert > 0) & (_dot(outward, source) > 0)
                if lit.any():
                    lambert[lit] *= self._visibility(start[lit], source, pixels[lit], phase)
            light += self.diffuse * strength * lambert
            half = _unit(source - incident)
            gloss = _dot(normal, half).clip(0., 1.) ** self.power
            shine += strength * gloss * np.minimum(1., lambert * 4)
        rgb = base * light[:, None]
        rgb += self.specular * shine[:, None] * (.84 + .16 * base)
        if pixels is None:
            return rgb
        if self.level == 2:
            ao = self._occlusion(start, outward, pixels)
            rgb *= (1 - .27 * ao)[:, None]
        if self.specular > .02:
            reflected = incident + 2 * cosine[:, None] * normal
            weight = self.specular * (.05 + .26 * self.specular + .39 * (1 - cosine)**4)
            if self.level:
                bounce = self._reflected(start, reflected)
            else:
                bounce = _environment(reflected)
            rgb += weight[:, None] * (bounce - rgb)
        return rgb

    def _background(self, origins, directions, pixels, width, height):
        # The ground is a shadow catcher on a continuous photographic sweep.
        mesh = self.mesh
        x = (pixels % width + .5) / width - .5
        y = (pixels // width + .5) / height
        gradient = (.48 + .31 * y + .11 * np.exp(-6 * (x*x + (y - .50)**2)) - .19 * x*x)
        bg = gradient[:, None] * np.array((.92, .964, 1.))
        denom = _dot(directions, mesh.up)
        floor = np.divide(mesh.floor - _dot(origins, mesh.up), denom,
                          out=np.zeros_like(denom), where=denom < -1e-5)
        mask = floor > mesh.eps
        if not mask.any():
            return bg
        points = origins[mask] + floor[mask, None] * directions[mask]
        shade = np.zeros(len(points))
        for source, strength, index, phase in self.lights:
            height_cos = source @ mesh.up
            if index > self.level or height_cos <= 0:
                continue
            visibility = self._visibility(points, source, pixels[mask], phase)
            shade += strength * sqrt(height_cos) * (1 - visibility) * (.64 if index == 0 else .28)
        if self.level == 2:
            up = np.broadcast_to(mesh.up, points.shape)
            shade += .27 * self._occlusion(points, up, pixels[mask])
            reflected = directions[mask] - 2 * denom[mask, None] * mesh.up
            bg[mask] = self._reflected(points, reflected, floor=bg[mask])
        bg[mask] *= np.exp(-shade[:, None])
        return bg

    def integrate(self, origins, directions, pixels, width, height):
        mesh = self.mesh
        result = np.zeros_like(origins)
        active = np.arange(len(pixels))
        transmission = np.ones(len(pixels))
        for _ in range((4, 6, 8)[self.level]):
            faces, distance = mesh.trace(origins, directions, self.cancelled)
            missed = faces < 0
            if missed.any():
                target = active[missed]
                bg = self._background(origins[missed], directions[missed], pixels[target],
                                      width, height)
                result[target] += transmission[target, None] * bg
            hit = ~missed
            if not hit.any():
                break
            active = active[hit]
            faces = faces[hit]
            directions = directions[hit]
            points = origins[hit] + distance[hit, None] * directions
            color = self._surface(points, faces, directions, pixels[active])
            opacity = mesh.opacity[mesh.material[faces]]
            result[active] += (transmission[active] * opacity)[:, None] * color
            transmission[active] *= 1 - opacity
            keep = transmission[active] > .002
            if not keep.any():
                break
            active = active[keep]
            directions = directions[keep]
            origins = points[keep] + (5 * mesh.eps) * directions
        else:
            bg = self._background(origins, directions, pixels[active], width, height)
            result[active] += transmission[active, None] * bg
        return _display(result)


class Scene:
    """Copy a detached triangle snapshot and build its acceleration structure once.

    Points are in work millimetres. Camera axes are right, up and toward the
    viewer. Center is the projected focus measured from the top left in
    fractions of the viewport size. A None eye selects parallel projection.
    """

    def __init__(self, items, camera, lighting, *, cancelled=lambda: False):
        _check(cancelled)
        if not isinstance(lighting, Lighting):
            raise ValueError("Supply view lighting")
        try:
            with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
                axes, focus, self.center, self.span, self.eye = _camera(camera)
                self.surface = lighting.surface
                self.lights = lighting.sources()
                batches = _inputs(items, self.surface[0], cancelled)
                self.mesh = _Mesh(batches, axes, focus, cancelled)
        except (TypeError, KeyError, ArithmeticError, IndexError) as exc:
            raise ValueError("Invalid camera or triangle snapshot") from exc

    def render(self, width, height, *, sample=0, quality="Interactive", cancelled=lambda: False):
        """Return a contiguous float32 (height, width, 3) RGB pass in [0, 1].

        Use consecutive nonnegative sample numbers for progressive antialiasing
        and soft shadows. Quality adds a specular bounce. Studio also samples
        contact occlusion, floor reflections and a broader set of shadow rays.
        Up to 4096 x 2304 pixels total. Cancelled passes never return partial data.
        """
        if cancelled():
            return None
        if any(isinstance(v, bool) or not isinstance(v, Integral) for v in (width, height, sample)):
            raise ValueError("Use integer image dimensions and a pass number")
        width, height, sample = int(width), int(height), int(sample)
        if not (0 < width <= 16384 and 0 < height <= 16384 and width * height <= _MAX_PIXELS):
            raise ValueError("Choose a smaller, positive image size")
        if not 0 <= sample <= 2**31 - 1 or quality not in _QUALITY:
            raise ValueError("Choose a valid sample number and render quality")
        render_pass = _Pass(self, quality, sample, cancelled)
        result = np.empty((width * height, 3), dtype=np.float32)
        dx = (.5 + sample * .7548776662466927) % 1
        dy = (.5 + sample * .5698402909980532) % 1
        step = self.span / height
        try:
            with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
                for start in range(0, len(result), _BATCH):
                    _check(cancelled)
                    rows = slice(start, min(start + _BATCH, len(result)))
                    pixels = np.arange(rows.start, rows.stop)
                    x = (pixels % width + dx - self.center[0] * width) * step
                    y = (self.center[1] * height - pixels // width - dy) * step
                    origins = np.empty((len(pixels), 3))
                    directions = np.empty_like(origins)
                    if self.eye is None:
                        origins[:, 0], origins[:, 1] = x, y
                        origins[:, 2] = self.mesh.high[2] + self.mesh.size
                        directions[:] = (0., 0., -1.)
                    else:
                        origins[:] = (0., 0., self.eye)
                        directions[:, 0], directions[:, 1], directions[:, 2] = x, y, -self.eye
                        directions = _unit(directions)
                    result[rows] = render_pass.integrate(origins, directions, pixels, width, height)
            _check(cancelled)
        except InterruptedError:
            return None
        except ArithmeticError as exc:
            raise ValueError("Camera or model outside the rendering range") from exc
        return result.reshape(height, width, 3)
