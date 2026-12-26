"""Compliance minimization by filtered element densities on one verified load case."""

from dataclasses import dataclass
import numpy as np
from modeling.sections import Inputs
from .mechanics import protected_mask

DEFAULTS = dict(fraction=0.5, filter_radius=1.6, iterations=30, protected=[], threshold=0.35)
MIN_RHO = 0.001
FLOOR = 1e-6
PENALTY = 3


@dataclass
class Options:
    fraction: float
    radius: float
    iterations: int
    protected: np.ndarray
    threshold: float


@dataclass
class Layout:
    densities: np.ndarray
    solution: object
    history: list
    converged: bool
    best_step: int


def settings(case, args, q):
    raw = {**DEFAULTS, **args}
    v = Inputs(raw, q)
    fraction = v.number("fraction", None)
    radius = v.number("filter_radius", None)
    threshold = v.number("threshold", None)
    count = v.count("iterations", 1, 80)
    n = case.nx * case.ny
    if n > 2400:
        raise ValueError("Use at most 2400 cells for a material layout")
    if not 1 < radius <= 6:
        raise ValueError("Use a filter radius above 1 and at most 6 grid spacings")
    if not 0 < threshold < 1:
        raise ValueError("Set the display cutoff strictly between 0 and 1")
    fixed = protected_mask(case)
    if (
        raw["protected"]
        and raw.get("protected_grid")
        and raw["protected_grid"] != f"{case.nx}x{case.ny}"
    ):
        raise ValueError("Clear added cells before changing the mesh")
    for x, y in raw["protected"]:
        if not (0 <= x < case.nx and 0 <= y < case.ny):
            raise ValueError(
                "A protected cell is outside the mesh. Clear protected cells or restore the mesh"
            )
        fixed[x + case.nx * y] = True
    minimum = (fixed.sum() + MIN_RHO * (~fixed).sum()) / n
    if not minimum < fraction < 1:
        raise ValueError(
            f"Choose a fraction greater than {minimum:.5g} and below 1. Protected cells count toward the target"
        )
    return Options(fraction, radius, count, fixed, threshold)


def _filter(mesh, spec):
    from scipy.spatial import cKDTree
    from scipy.sparse import diags

    # Work only on the variable region. Preserved cells always have physical
    # density 1 and never receive filtered updates.
    ids = np.flatnonzero(~spec.protected)
    points = np.column_stack((ids % mesh.case.nx, ids // mesh.case.nx))
    tree = cKDTree(points)
    weights = tree.sparse_distance_matrix(tree, spec.radius, output_type="coo_matrix")
    weights.data = spec.radius - weights.data
    weights = weights.tocsr()
    return (diags(1 / weights.sum(axis=1).A1) @ weights).tocsr()


def _oc_step(x, gradient, volume_weights, target):
    # A single Lagrange multiplier enforces the exact filtered volume. Restrict
    # the design move and solve for its scale on a logarithmic interval.
    lo, hi = np.maximum(MIN_RHO, x - 0.2), np.minimum(1.0, x + 0.2)
    importance = np.maximum(-gradient / volume_weights, 1e-30)
    base = x * np.sqrt(importance / importance.max())
    left, right = np.log(np.min(lo / base)) - 1, np.log(np.max(hi / base)) + 1
    for _ in range(65):
        mid = (left + right) / 2
        new = np.clip(base * np.exp(mid), lo, hi)
        volume = new @ volume_weights
        if abs(volume - target) < 1e-10:
            return new
        if volume > target:
            right = mid
        else:
            left = mid
    if abs(volume - target) > 1e-6:
        raise ValueError("Failed to enforce the requested material fraction")
    return new


def optimize(mesh, spec):
    n = len(mesh.cells)
    free = ~spec.protected
    target = spec.fraction * n - spec.protected.sum()
    x = np.full(int(free.sum()), target / free.sum())
    rho = np.ones(n)
    averaging = _filter(mesh, spec)
    weights = averaging.sum(axis=0).A1
    history = []
    best = None
    converged = False
    for step in range(spec.iterations + 1):
        rho[free] = averaging @ x
        if abs(rho.mean() - spec.fraction) > 1e-7:
            raise ValueError("Material fraction drifted during optimization")
        scale = FLOOR + (1 - FLOOR) * np.clip(rho, 0, 1) ** PENALTY
        solution = mesh.solve(scale)
        history.append(solution.compliance)
        if best is None or solution.compliance < best.solution.compliance:
            best = Layout(rho.copy(), solution, history, False, step)
        if step == spec.iterations or converged:
            break
        derivative = (
            -PENALTY * (1 - FLOOR) * rho[free] ** (PENALTY - 1) * solution.energy_density_term[free]
        )
        updated = _oc_step(x, averaging.T @ derivative, weights, target)
        converged = bool(np.max(abs(updated - x)) < 0.005)
        x = updated
    best.converged = converged
    return best
