"""Bounded tool positioning for a native, serial chain of driven Hinge mates.

All public frames are in work assembly coordinates (mm), except the tool,
which is relative to the tip occurrence's ABS. Public angles and limits are
unwrapped degrees. No joint names or robot dimensions enter the solver.

inspect_chain(doc, tip, tool=ABS) -> Chain
solve_tip(doc, tip, target, *, tool=ABS, position_only=False) -> Solution

Only doc.commit(solution.plan) changes the project. This is a CAD pose
calculation. It does not check collisions or plan a path between placements.
"""

from dataclasses import dataclass
from math import degrees, dist, isfinite, radians, tau
from typing import TYPE_CHECKING

import numpy as np

from core.design import index
from core.frames import ABS, Frame
from core.rigid import compose, relative
from assembly.solver import constraints

if TYPE_CHECKING:
    from core.model import Change


_MM = .01
_DEG = .001
_MAX_STARTS = 16
_MAX_EVALS = 64


@dataclass(frozen=True)
class Chain:
    current: Frame
    joints: tuple[str, ...]
    angles: tuple[float, ...]
    bounds: tuple[tuple[float, float], ...]


@dataclass(frozen=True)
class Solution:
    plan: "Change"
    actual: Frame
    angles: tuple[float, ...]
    error_mm: float
    error_deg: float
    iterations: int
    singular: bool


def _frame(value, label):
    if not isinstance(value, Frame):
        raise ValueError(f"Choose a valid {label} frame")
    return value


def _matrix(frame):
    transform = np.eye(4)
    transform[:3, :3] = np.array((frame.x, frame.y, frame.z)).T
    transform[:3, 3] = frame.o
    return transform


def _driver(mate):
    motion = mate.get("motion")
    if mate["kind"] != "Hinge" or mate.get("lock") or not isinstance(motion, dict):
        raise ValueError("Each moving link requires an unlocked, driven Hinge")
    if motion.get("kind") != "Driver":
        raise ValueError("Use independent Hinge drivers instead of coupled joints")
    if not all(mate[key].endswith(".Z") for key in ("local", "remote")):
        raise ValueError("Use ABS.Z or a datum coordinate system Z axis on each link")
    angle, low, high = (motion.get(k) for k in ("value", "minimum", "maximum"))
    if any(type(v) not in (int, float) or not isfinite(v) for v in (angle, low, high)):
        raise ValueError(f"{mate['name']} requires numeric degree values and both limits. "
                         "Expressions cannot be overwritten.")
    if low >= high or not low <= angle <= high:
        raise ValueError(f"Check the signed travel limits on {mate['name']}")
    return float(angle), (float(low), float(high))


def _read(doc, design, tip, tool):
    _frame(tool, "tool")
    part = design[doc.target]
    components = index(part["components"])
    if not isinstance(tip, str) or tip not in components:
        raise ValueError("Choose an immediate tip component of the work assembly")
    active = doc.active
    incoming = {}
    for mate in part["mates"]:
        if not mate.get("suppressed") and mate["moving"] in active.poses:
            incoming.setdefault(mate["moving"], []).append(mate)

    rows = []
    moving = set()
    cid = tip
    while True:
        if cid in moving:
            raise ValueError("Closed constraint loops cannot be driven by this tool")
        c = components.get(cid)
        path = f"{doc.work}/{cid}" if doc.work else cid
        if (not c or c.get("suppressed") or cid not in active.poses
                or path in doc.model.unloaded):
            raise ValueError("Restore the full active Hinge chain and its fixed base")
        if (cid in active.placement_sources or cid in active.installed
                or any(c.get(key) for key in ("placement_rule", "hand_driver", "mirror_rule"))):
            raise ValueError("Choose a rigid link without a separate placement rule")
        mates = incoming.get(cid, ())
        if c.get("fixed"):
            if mates or not rows:
                raise ValueError("Choose a moving tip on a chain rooted at an independent fixed base")
            break
        if len(mates) != 1:
            raise ValueError("Each moving link needs exactly one active Hinge and a fixed base")
        mate = mates[0]
        angle, limits = _driver(mate)
        parent = mate["reference"]
        if not parent:
            raise ValueError("Root the Hinge chain on a fixed parent occurrence")
        # Ask the native solver for its local reference, including reversed
        # alignment and the document-unit distance along that signed axis.
        (row,) = constraints(part, active, doc.model.parts, doc.result.quantities,
                             cid, components, [mate], local_refs=(parent,))
        _, local, remote, _, offset, _ = row
        rows.append((mate["id"], angle, limits, local, remote, offset))
        moving.add(cid)
        cid = parent

    joints, angles, bounds, local_axes, remote_axes, offsets = zip(*reversed(rows))
    for owner, sources in active.placement_sources.items():
        if owner in active.poses and not moving.isdisjoint(sources):
            raise ValueError("A moving link also drives a patterned or mirrored component")
    for owner, records in incoming.items():
        if owner in moving:
            continue
        for mate in records:
            if (mate["reference"] in moving or
                    mate.get("motion", {}).get("source") in joints):
                raise ValueError("Choose an independent serial chain without branches or followers")
    # The native mate places the moving datum at remote * Tz(offset) * Rz(q).
    # Express each following remote in the preceding moving datum. The
    # Jacobian then uses the hinge origins even on offset product frames.
    frames = [compose(active.poses[cid], remote_axes[0])]
    frames.extend(relative(local, remote)
                  for local, remote in zip(local_axes[:-1], remote_axes[1:]))
    anchors = np.stack([_matrix(f) for f in frames])
    anchors[:, :3, 3] += np.asarray(offsets)[:, None] * anchors[:, :3, 2]
    joint_tool = relative(local_axes[-1], tool)
    current = compose(active.poses[tip], tool)
    return Chain(current, joints, angles, bounds), anchors, joint_tool


def inspect_chain(doc, tip, tool=ABS):
    """Inspect an immediate tip component of the work assembly.

    Return the current tool pose and writable joints in base-to-tip order.
    Either end of a Hinge can reference ABS.Z or a datum CSYS.Z. The tool
    stays relative to the tip component ABS. Every Hinge must have numeric
    driver, minimum and maximum values in degrees. Coupled, formula-driven
    or branched chains raise ValueError.
    """
    return _read(doc, doc.design, tip, tool)[0]


def _skew(v):
    x, y, z = v
    return np.array(((0., -z, y), (z, 0., -x), (-y, x, 0.)))


def _log_derivative(rotvec):
    # Inverse left Jacobian of SO(3). The half-angle form stays finite at pi.
    theta = np.linalg.norm(rotvec)
    k = _skew(rotvec)
    factor = (1 / 12 if theta < 1e-4
              else (1 - .5 * theta / np.tan(.5 * theta)) / theta**2)
    return np.eye(3) - .5 * k + factor * (k @ k)


class _Task:
    """Evaluate compact rigid transforms during iteration, never regenerating CAD."""

    def __init__(self, anchors, tool, target, position_only):
        self.anchors = anchors
        self.tool = _matrix(tool)
        self.goal = _matrix(target)
        self.position_only = position_only
        reach = np.linalg.norm(anchors[1:, :3, 3], axis=1).sum() + np.linalg.norm(tool.o)
        if dist(anchors[0, :3, 3], target.o) > reach + _MM:
            raise ValueError("Target is outside the reach of this Hinge chain")
        self.scale = max(1., reach / 3)
        self.last = None

    def evaluate(self, q):
        if self.last is not None and np.array_equal(q, self.last):
            return self.residual, self.jacobian
        # Each joint first reaches the parent's offset reference, then
        # rotates around its Z. A Z turn leaves its own origin and axis fixed.
        a = self.anchors
        links = a.copy()
        c, s = np.cos(q)[:, None], np.sin(q)[:, None]
        links[:, :3, 0] = c * a[:, :3, 0] + s * a[:, :3, 1]
        links[:, :3, 1] = c * a[:, :3, 1] - s * a[:, :3, 0]
        for i in range(1, len(links)):
            links[i] = links[i - 1] @ links[i]
        actual = links[-1] @ self.tool
        axes = links[:, :3, 2]
        arms = actual[:3, 3] - links[:, :3, 3]
        linear = np.cross(axes, arms).T / self.scale
        delta = (actual[:3, 3] - self.goal[:3, 3]) / self.scale
        if self.position_only:
            self.residual, self.jacobian = delta, linear
        else:
            from scipy.spatial.transform import Rotation

            turn = Rotation.from_matrix(actual[:3, :3] @ self.goal[:3, :3].T).as_rotvec()
            self.residual = np.concatenate((delta, turn))
            self.jacobian = np.vstack((linear, _log_derivative(turn) @ axes.T))
        self.last = q.copy()
        return self.residual, self.jacobian

    def matches(self, q):
        error, _ = self.evaluate(q)
        return (np.linalg.norm(error[:3]) * self.scale <= _MM
                and np.linalg.norm(error[3:]) <= radians(_DEG))

    def singular(self, q):
        # Test the requested task only. A position-only target does not
        # require independent rotation about the tool axis.
        _, jacobian = self.evaluate(q)
        values = np.linalg.svd(jacobian, compute_uv=False)
        return bool(values[-1] < 1e-5 * max(1., values[0]))


def _starts(start, lower, upper):
    """Try the current branch first, then bends on both sides of a straight arm."""
    yield start
    bend = np.where(np.arange(len(start)) % 2, -.65, .85)
    for sign in (1., -1.):
        yield np.clip(start + sign * bend, lower, upper)
    center = (lower + upper) * .5
    yield center
    # An interval wider than one turn repeats the same geometry. Explore
    # distinct poses deterministically, then recover the closest legal turns.
    extent = np.minimum((upper - lower) * .5, np.pi)
    rng = np.random.default_rng(410)
    for _ in range(_MAX_STARTS - 4):
        yield center + extent * rng.uniform(-1., 1., len(start))


def _nearest_turns(q, start, lower, upper):
    turns = np.rint((start - q) / tau)
    turns = np.clip(turns, np.ceil((lower - q) / tau - 1e-12),
                    np.floor((upper - q) / tau + 1e-12))
    return np.clip(q + tau * turns, lower, upper)


def _search(task, chain):
    from scipy.optimize import least_squares

    lower, upper = np.radians(chain.bounds).T
    start = np.radians(chain.angles)
    if np.linalg.norm(task.evaluate(start)[0]) < 1e-13 and task.matches(start):
        return start, 0
    evaluations = 0
    for i, seed in enumerate(_starts(start, lower, upper)):
        solution = least_squares(
            lambda q: task.evaluate(q)[0], seed,
            jac=lambda q: task.evaluate(q)[1].copy(),
            bounds=(lower, upper), method="dogbox" if i < 3 else "trf",
            max_nfev=_MAX_EVALS, gtol=1e-13, ftol=1e-12, xtol=1e-12,
        )
        evaluations += solution.nfev
        candidate = _nearest_turns(solution.x, start, lower, upper)
        if task.matches(candidate):
            return candidate, evaluations
    raise ValueError("No solution found within the joint limits and tool tolerances")


def _errors(actual, target):
    rotation = _matrix(actual)[:3, :3] @ _matrix(target)[:3, :3].T
    sine = np.linalg.norm(rotation - rotation.T) / np.sqrt(8)
    cosine = .5 * (np.trace(rotation) - 1.)
    return dist(actual.o, target.o), degrees(np.arctan2(sine, cosine))


def solve_tip(doc, tip, target, *, tool=ABS, position_only=False):
    """Stage a single native transaction and verify its actual tool frame.

    The reported angular error is measured even for position-only solves.
    Iterations count objective evaluations across bounded attempts. Singular
    flags poor rank of the scaled task Jacobian at the returned configuration.
    Invalid or unresolved requests raise ValueError without a partial edit.
    """
    _frame(target, "target")
    if type(position_only) is not bool:
        raise ValueError("Use a Boolean position-only option")
    design = doc.design
    chain, anchors, joint_tool = _read(doc, design, tip, tool)
    task = _Task(anchors, joint_tool, target, position_only)
    try:
        q, evaluations = _search(task, chain)
    except (ArithmeticError, np.linalg.LinAlgError) as exc:
        raise ValueError("Could not resolve the requested tool position") from exc

    # Preserve the existing degree representation for unmoved coordinates.
    # Only the independent driver scalars change on the detached design.
    mates = index(design[doc.target]["mates"])
    for uid, value, old, (low, high) in zip(chain.joints, q, chain.angles, chain.bounds):
        angle = max(low, min(high, degrees(value)))
        if abs(angle - old) > 1e-12:
            mates[uid]["motion"]["value"] = angle
    plan = doc.plan_design(design, tip)
    solved = plan.model.parts[doc.target]
    actual = compose(solved.poses[tip], tool)
    error_mm, error_deg = _errors(actual, target)
    if error_mm > _MM or (not position_only and error_deg > _DEG):
        raise ValueError(f"Native assembly missed the target by {error_mm:.6g} mm "
                         f"and {error_deg:.6g} degrees")
    # Read the staged degree values directly. A round trip through radians
    # can report a value just beyond an inclusive decimal travel limit.
    angles = tuple(float(mates[mid]["motion"]["value"]) for mid in chain.joints)
    return Solution(plan, actual, angles, error_mm, error_deg, evaluations,
                    task.singular(np.radians(angles)))
