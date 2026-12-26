"""Structured Q4 plane-stress elements, full integration and consistent edge loads.

The local rectangle spans (0, 0) to (w, h). Lengths use mm, forces use N,
Young's modulus and stress use MPa (N/mm²). Arrays are in row-major order,
with the lower-left node or cell first. No geometric or material nonlinearity.
"""

from dataclasses import dataclass, replace
from math import hypot, isfinite, sqrt
import warnings

import numpy as np

SIDES = ("Left", "Right", "Bottom", "Top")
FIXTURES = ("Clamp", "Guided", "Pin and roller")


@dataclass(frozen=True)
class Case:
    w: float
    h: float
    thickness: float
    nx: int = 24
    ny: int = 8
    young: float = 70000
    poisson: float = 0.30
    fixed: str = "Left"
    fixture: str = "Clamp"
    loaded: str = "Right"
    start: float = 0
    end: float = 1
    fx: float = 0
    fy: float = -100

    def check(self):
        if any(not isfinite(v) or v <= 1e-7 for v in (self.w, self.h, self.thickness, self.young)):
            raise ValueError("Enter positive dimensions and Young's modulus")
        if not -1 < self.poisson < 0.5:
            raise ValueError("Poisson ratio must be between −1 and 0.5")
        if (
            self.fixed not in SIDES
            or self.loaded not in SIDES
            or self.fixed == self.loaded
            or self.fixture not in FIXTURES
        ):
            raise ValueError("Choose a fixture and distinct support and load edges")
        if not 0 <= self.start < self.end <= 1 or self.end - self.start < 1e-6:
            raise ValueError("Enter an increasing load interval within 0 to 1")
        if not isfinite(hypot(self.fx, self.fy)) or hypot(self.fx, self.fy) < 1e-9:
            raise ValueError("Enter a nonzero in-plane resultant force")
        if (
            not all(type(n) is int and 2 <= n <= 256 for n in (self.nx, self.ny))
            or self.nx * self.ny > 8192
        ):
            raise ValueError("Use 2 to 256 elements per axis and at most 8192 cells")
        ratio = self.w * self.ny / (self.h * self.nx)
        if not 0.05 <= ratio <= 20:
            raise ValueError("Change rows or columns to keep element aspect ratios within 20:1")


def strain_matrix(xi, eta, dx, dy):
    # Engineering shear gamma_xy = du/dy + dv/dx.
    gx = np.array((eta - 1, 1 - eta, 1 + eta, -1 - eta)) / (2 * dx)
    gy = np.array((xi - 1, -1 - xi, 1 + xi, 1 - xi)) / (2 * dy)
    b = np.zeros((3, 8))
    b[0, ::2] = b[2, 1::2] = gx
    b[1, 1::2] = b[2, ::2] = gy
    return b


def _edge_weights(n, start, end):
    left = np.arange(n - 1)
    a = np.clip(start * (n - 1) - left, 0, 1)
    b = np.clip(end * (n - 1) - left, 0, 1)
    segment = (b - a) / ((end - start) * (n - 1))
    t = (a + b) / 2
    weights = np.zeros(n)
    weights[:-1] += segment * (1 - t)
    weights[1:] += segment * t
    return weights, segment > 0


def _line(grid, name):
    return {"Left": grid[:, 0], "Right": grid[:, -1], "Bottom": grid[0], "Top": grid[-1]}[name]


def _moment(points, forces):
    return float(points[:, 0] @ forces[:, 1] - points[:, 1] @ forces[:, 0])


def protected_mask(c):
    """Keep the support edge and all cells touched by the load interval."""
    indices = np.arange(c.ny * c.nx).reshape(c.ny, c.nx)
    active = np.zeros(indices.size, dtype=bool)
    active[_line(indices, c.fixed)] = True
    border = _line(indices, c.loaded)
    _, loaded = _edge_weights(len(border) + 1, c.start, c.end)
    active[border[loaded]] = True
    return active


@dataclass
class Result:
    u: np.ndarray
    reaction: np.ndarray
    force_residual: np.ndarray
    moment_residual: float
    compliance: float
    strain: np.ndarray
    stress: np.ndarray
    equivalent: np.ndarray
    loaded_u: np.ndarray
    energy_density_term: np.ndarray

    @property
    def maximum(self):
        return float(np.linalg.norm(self.u, axis=1).max())

    @property
    def small_strain_warning(self):
        return bool(np.abs(self.strain).max() > 0.01)


class Mesh:
    def __init__(self, case):
        case.check()
        self.case = c = case
        self.dx, self.dy = dx, dy = c.w / c.nx, c.h / c.ny
        x, y = np.meshgrid(np.linspace(0, c.w, c.nx + 1), np.linspace(0, c.h, c.ny + 1))
        self.points = np.column_stack((x.ravel(), y.ravel()))
        grid = np.arange(len(self.points)).reshape(c.ny + 1, c.nx + 1)
        self.cells = grid[:-1, :-1].reshape(-1, 1) + np.array([0, 1, c.nx + 2, c.nx + 1])
        self.dofs = (2 * self.cells[:, :, None] + np.arange(2)).reshape(-1, 8)
        self.ii = np.repeat(self.dofs, 8, axis=1).ravel()
        self.jj = np.tile(self.dofs, (1, 8)).ravel()
        self.support = _line(grid, c.fixed)
        self.loaded = _line(grid, c.loaded)
        fixed = np.zeros_like(self.points, dtype=bool)
        normal = int(c.fixed in ("Bottom", "Top"))
        if c.fixture == "Clamp":
            fixed[self.support] = True
        elif c.fixture == "Guided":
            fixed[self.support, normal] = True
            fixed[self.support[0], 1 - normal] = True
        else:
            fixed[self.support[0]] = True
            fixed[self.support[-1], normal] = True
        self.fixed = fixed
        self.free = np.flatnonzero(~fixed.ravel())
        self.weights, _ = _edge_weights(len(self.loaded), c.start, c.end)
        self.forces = np.zeros_like(self.points)
        self.forces[self.loaded] = self.weights[:, None] * np.array([c.fx, c.fy])
        self.protected = protected_mask(c)
        v = c.poisson
        self.D = c.young / (1 - v * v) * np.array([[1, v, 0], [v, 1, 0], [0, 0, (1 - v) / 2]])
        self.B = strain_matrix(0, 0, dx, dy)
        self.ke = np.zeros((8, 8))
        for xi in (-1 / sqrt(3), 1 / sqrt(3)):
            for eta in (-1 / sqrt(3), 1 / sqrt(3)):
                b = strain_matrix(xi, eta, dx, dy)
                self.ke += b.T @ self.D @ b * dx * dy * c.thickness / 4

    def solve(self, scale=None, *, retained=None):
        from scipy.sparse import coo_matrix
        from scipy.sparse.linalg import MatrixRankWarning, spsolve

        if scale is None:
            scale = np.ones(len(self.cells))
        scale = np.asarray(scale, float)
        if scale.shape != (len(self.cells),) or not np.all((scale > 0) & (scale <= 1)):
            raise ValueError("Specify a positive stiffness factor up to one per element")
        free_dofs = self.free
        if retained is not None:
            mask = np.asarray(retained, dtype=bool)
            if mask.shape != scale.shape or not np.all(mask[self.protected]):
                raise ValueError("Preserve all support and loaded cells")
            scale = scale * mask
            touched = np.zeros(self.fixed.size, dtype=bool)
            touched[self.dofs[mask].ravel()] = True
            free_dofs = self.free[touched[self.free]]
        rhs = self.forces.ravel()
        data = scale[:, None] * self.ke.reshape(1, -1)
        k = coo_matrix((data.ravel(), (self.ii, self.jj)), shape=(rhs.size, rhs.size)).tocsc()
        u = np.zeros_like(rhs)
        with warnings.catch_warnings():
            warnings.simplefilter("error", MatrixRankWarning)
            try:
                free = k[free_dofs, :][:, free_dofs]
                u[free_dofs] = spsolve(free, rhs[free_dofs])
            except (RuntimeError, MatrixRankWarning) as exc:
                raise ValueError(
                    "Cannot factor this stiffness matrix. Check supports and material"
                ) from exc
        residual = (k @ u - rhs).reshape(-1, 2)
        reaction = np.where(self.fixed, residual, 0.0)
        force = (reaction + self.forces).sum(axis=0)
        moment = _moment(self.points, reaction + self.forces)
        c = self.case
        tol = 1e-6 * hypot(c.fx, c.fy)
        if not (
            np.isfinite(u).all()
            and np.linalg.norm(residual[~self.fixed]) <= tol
            and np.linalg.norm(force) <= tol
            and abs(moment) <= tol * max(c.w, c.h)
        ):
            raise ValueError("Force or moment equilibrium failed. Check units, mesh and restraints")
        local = u[self.dofs]
        strain = local @ self.B.T
        stress = (strain @ self.D.T) * scale[:, None]
        a, b, t = stress.T
        eq = np.sqrt(a * a - a * b + b * b + 3 * t * t)
        term = np.einsum("ij,ij->i", local @ self.ke, local)
        compliance = float(rhs @ u)
        if not 0 < compliance or abs(scale @ term - compliance) > compliance * 1e-6:
            raise ValueError("No usable displacement or inconsistent strain energy")
        u = u.reshape(-1, 2)
        return Result(
            u,
            reaction,
            force,
            moment,
            compliance,
            strain,
            stress,
            eq,
            self.weights @ u[self.loaded],
            term,
        )

    def refined(self):
        return Mesh(replace(self.case, nx=2 * self.case.nx, ny=2 * self.case.ny))
