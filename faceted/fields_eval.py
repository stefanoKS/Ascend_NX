"""Vectorized scalar fields in a finite domain, with a small arithmetic grammar."""

import ast
from math import isfinite
import numpy as np

from core.units import UNITS
from .triangles import carrier


_OPS = {ast.Add: np.add, ast.Sub: np.subtract, ast.Mult: np.multiply, ast.Div: np.divide}
_FUNCTIONS = {
    "sqrt": (np.sqrt, 1),
    "abs": (np.abs, 1),
    "sin": (np.sin, 1),
    "cos": (np.cos, 1),
    "min": (np.minimum, 2),
    "max": (np.maximum, 2),
}


def _arithmetic(node, env):
    def compute(n):
        return _arithmetic(n, env)

    if isinstance(node, ast.Name) and node.id in env:
        return env[node.id]
    if (
        isinstance(node, ast.Constant)
        and type(node.value) in (int, float)
        and abs(node.value) < 1e12
        and isfinite(node.value)
    ):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        x = compute(node.operand)
        return -x if isinstance(node.op, ast.USub) else x
    if isinstance(node, ast.BinOp):
        if type(node.op) in _OPS:
            return _OPS[type(node.op)](compute(node.left), compute(node.right))
        if (
            isinstance(node.op, ast.Pow)
            and isinstance(node.right, ast.Constant)
            and type(node.right.value) is int
            and 1 <= node.right.value <= 8
        ):
            return np.power(compute(node.left), node.right.value)
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in _FUNCTIONS
        and not node.keywords
    ):
        function, count = _FUNCTIONS[node.func.id]
        if len(node.args) == count:
            return function(*(compute(arg) for arg in node.args))
    raise ValueError("Use arithmetic, named lengths, x, y, z, r, pi and supported field functions")


def _equation(v, radius):
    expression = v.raw.get("equation")
    if not isinstance(expression, str) or len(expression) > 256:
        raise ValueError("Use up to 256 characters in a field equation")
    try:
        root = ast.parse(expression.strip(), mode="eval").body
    except (SyntaxError, RecursionError) as exc:
        raise ValueError("Check the equation syntax") from exc
    if len(list(ast.walk(root))) > 100:
        raise ValueError("Simplify the field equation")
    scale = UNITS[v.q.units][0]
    params = {key: num / scale for key, (num, kind) in v.q.values.items() if kind == "length"}

    def evaluate(x, y, z):
        with np.errstate(all="ignore"):
            result = _arithmetic(
                root,
                dict(params, x=x / scale, y=y / scale, z=z / scale, r=radius / scale, pi=np.pi),
            )
            if not np.isfinite(result).all():
                raise ValueError("The equation is undefined within the chosen domain")
            return np.broadcast_to(
                result, np.broadcast_shapes(np.shape(x), np.shape(y), np.shape(z))
            )

    return evaluate, scale


def _field(v, r, extent):
    # Check known bounds even when the sample grid misses an axis or pole.
    def contain(limit):
        if limit >= extent:
            raise ValueError(
                "The primitive reaches the box boundary. Increase the domain half-width"
            )

    kind = v.raw["field"]
    if kind == "Sphere":
        contain(r)
        return lambda x, y, z: np.sqrt(x * x + y * y + z * z) - r
    other = v.positive("secondary")
    if kind == "Torus":
        if other >= r:
            raise ValueError("Use a secondary radius smaller than the torus major radius")
        contain(r + other)
        return lambda x, y, z: np.hypot(np.hypot(x, y) - r, z) - other
    if kind not in ("Union", "Intersection", "Difference"):
        raise ValueError("Choose a supported implicit operation")
    gap = v.number("separation")
    if kind == "Union":
        contain(max(r, abs(gap) + other))
    elif kind == "Difference":
        contain(r)
    elif abs(gap) >= r + other:
        raise ValueError("The spheres do not share an interior")
    else:
        # The lens between two coaxial spheres has its greatest radial
        # section at one center or on their circle of intersection.
        lower, upper = max(-r, gap - other), min(r, gap + other)
        x0 = (r * r - other * other + gap * gap) / (2 * gap) if gap else 0
        stations = np.clip([0, gap, x0], lower, upper)
        radial = np.minimum(r * r - stations**2, other * other - (stations - gap) ** 2)
        contain(max(abs(lower), abs(upper), np.sqrt(max(0, radial.max()))))

    def evaluate(x, y, z):
        a = np.sqrt(x * x + y * y + z * z) - r
        b = np.sqrt((x - gap) ** 2 + y * y + z * z) - other
        if kind == "Union":
            return np.minimum(a, b)
        return np.maximum(a, b if kind == "Intersection" else -b)

    return evaluate


def _march(values, extent):
    from vtkmodules.vtkCommonDataModel import vtkImageData
    from vtkmodules.vtkFiltersCore import vtkFlyingEdges3D
    from vtkmodules.util.numpy_support import numpy_to_vtk, vtk_to_numpy

    if min(np.min(np.take(values, [0, -1], axis=d)) for d in range(3)) <= 0:
        raise ValueError("The field reaches the box boundary. Increase the domain half-width")
    if values.min() >= 0:
        raise ValueError("No interior samples. Check the field or increase resolution")
    image = vtkImageData()
    image.SetDimensions(*values.shape)
    image.GetPointData().SetScalars(
        numpy_to_vtk(np.ascontiguousarray(values.ravel(order="F")), deep=True)
    )
    surface = vtkFlyingEdges3D()
    surface.SetInputData(image)
    surface.SetValue(0, 0.0)
    surface.ComputeNormalsOff()
    surface.Update()
    poly = surface.GetOutput()
    if poly.GetNumberOfPolys() == 0:
        raise ValueError("No bounded surface found")
    coords = np.asarray(vtk_to_numpy(poly.GetPoints().GetData()), dtype=float)
    triangles = vtk_to_numpy(poly.GetPolys().GetConnectivityArray()).reshape(-1, 3)
    # At exact zero grid stations, adjacent cells can use identical vertices.
    coords, index = np.unique(coords, axis=0, return_inverse=True)
    t = index.ravel()[triangles]
    t = t[np.all(np.diff(np.sort(t, axis=1), axis=1) > 0, axis=1)]
    p = (coords / (len(values) - 1) * 2 - 1) * extent
    # VTK contours point toward decreasing scalar values. Material is negative.
    return p, t[:, ::-1]


def build(op, v, frame):
    radius = v.positive("radius")
    extent = v.positive("extent")
    count = v.count("cells", 6, 48)
    equation = op == "facet_equation"
    field, scale = _equation(v, radius) if equation else (_field(v, radius, extent), 1.0)
    stations = np.linspace(-extent, extent, count + 1)
    values = field(*np.meshgrid(stations, stations, stations, indexing="ij"))
    if not np.isfinite(values).all():
        raise ValueError("Reduce the coordinate range")
    p, t = _march(values, extent)
    shape, report = carrier(p @ np.asarray([frame.x, frame.y, frame.z]) + frame.o, t)
    tri = p[t]
    samples = np.concatenate(
        (p, tri.mean(axis=1), ((tri + np.roll(tri, 1, axis=1)) / 2).reshape(-1, 3))
    )
    residual = np.abs(field(*samples.T))
    if equation:
        report["field_peak"] = float(residual.max())
        step = extent * 1e-5
        grad = np.asarray(
            [
                (field(*(samples + e).T) - field(*(samples - e).T)) / (2 * step)
                for e in np.eye(3) * step
            ]
        )
        norm = np.linalg.norm(grad, axis=0)
        if np.any(norm < 1e-12 / scale):
            raise ValueError("The field gradient vanishes on the surface. Use a regular zero level")
        residual = residual / norm
    report.update(
        maximum=float(residual.max()),
        rms=float(np.sqrt(np.mean(residual**2))),
        spacing=extent * 2 / count,
        sampled=len(samples),
    )
    return shape, report
