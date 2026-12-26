"""Bend matched rational profiles along a guide in a rotation-minimizing frame."""

from math import cos, pi

import numpy as np
from FreeCAD import Rotation, Vector
from scipy.interpolate import make_interp_spline

from core.frames import along
from .sweep_profiles import _station


def limits(v):
    gap = v.positive("distance_tolerance")
    angle = v.number("angle_tolerance", "angle")
    if not 0 < angle < pi / 2:
        raise ValueError("Use a tangent tolerance between 0 and 90 degrees")
    return gap, angle


def breaks(path):
    return np.cumsum([e.Length for e in path.OrderedEdges])[:-1] / path.Length


class Transport:
    """Reuse the same frame field across all bands of a swept surface."""

    def __init__(self, path, v):
        self.gap, self.angle = limits(v)
        self.path = path
        self.junctions = breaks(path)
        self.fixed = v.raw["orientation_method"] == "Fixed" or v.raw["alignment"] == "Parallel"
        self.cache = {}
        self.seeds = []
        p, z = _station(path, 0.)
        x = Vector(*along(tuple(p), tuple(z)).x)
        self.seeds.append((x, z))
        for t in range(1, 129):
            normal = _station(path, path.Length * t / 128)[1]
            x = Rotation(z, normal).multVec(x)
            z = normal
            self.seeds.append((x, z))

    def frames(self, times):
        origins, axes = [], []
        for t in times:
            key = float(t)
            if key not in self.cache:
                p, z = _station(self.path, key * self.path.Length)
                if self.fixed:
                    matrix = np.eye(3)
                else:
                    x, prior = self.seeds[min(128, int(key * 128))]
                    y = z.cross(Rotation(prior, z).multVec(x)).normalize()
                    matrix = np.array([tuple(y.cross(z)), tuple(y), tuple(z)])
                self.cache[key] = tuple(p), matrix
            p, frame = self.cache[key]
            origins.append(p)
            axes.append(frame)
        return np.array(origins)[:, None, :], np.array(axes)

    def fit(self, data, fractions, mode):
        # The interpolation law acts in local coordinates. Interpolating the
        # world poles directly would replace a curved guide with a chord.
        origins, axes = self.frames(fractions)
        data[:, :, :3] = (data[:, :, :3] - origins * data[:, :, 3:]) @ axes.transpose(0, 2, 1)
        t0, t1 = fractions[0], fractions[-1]
        span = t1 - t0
        times = (np.asarray(fractions) - t0) / span
        degree = 1 if mode == "Linear" else min(len(data) - 1, 3)
        bc = None
        if mode == "Blend":
            degree = 3
            bc = tuple([(1, np.zeros_like(data[0]))] for _ in range(2))
        law = make_interp_spline(times, data, k=degree, bc_type=bc)

        def evaluate(u):
            points = law(u)
            origin, frame = self.frames(t0 + u * span)
            points[:, :, :3] = points[:, :, :3] @ frame + origin * points[:, :, 3:]
            return points

        def xyz(rows):
            if np.min(rows[:, :, 3]) <= 1e-8:
                raise ValueError("Invalid sweep weights. Try linear interpolation")
            return rows[:, :, :3] / rows[:, :, 3:]

        # Include every matched profile and every guide junction. Refine the
        # complete span together to keep adjacent curve bands compatible.
        grid = list(times)
        for t in (self.junctions - t0) / span:
            if 0 < t < 1 and min(abs(t - f) for f in grid) > 1e-8:
                grid.append(t)
        grid = np.array(sorted(grid))
        for _ in range(9):
            if len(grid) > 513 or len(grid) * data.shape[1] > 40000:
                break
            if len(grid) >= 5:
                fit = make_interp_spline(grid, evaluate(grid), k=3)
                checks = (grid[:-1, None] + np.diff(grid)[:, None] * (.25, .5, .75)).ravel()
                error = np.linalg.norm(xyz(fit(checks)) - xyz(evaluate(checks)), axis=2)
                if np.max(error) <= self.gap:
                    dt = np.minimum(1e-5, np.repeat(np.diff(grid), 3) * .02)
                    tangent = xyz(evaluate(checks + dt)) - xyz(evaluate(checks - dt))
                    approx = xyz(fit(checks + dt)) - xyz(fit(checks - dt))
                    size = np.linalg.norm(tangent, axis=2) * np.linalg.norm(approx, axis=2)
                    if np.all(np.sum(tangent * approx, axis=2) >= cos(self.angle) * size):
                        return fit
            grid = np.sort(np.concatenate((grid, (grid[:-1] + grid[1:]) * .5)))
        raise ValueError("Curved sweep exceeds the position or tangent tolerance. Simplify the guide.")
