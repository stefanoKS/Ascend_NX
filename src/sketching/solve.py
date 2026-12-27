"""Solve raw sketch inputs without mutating the native record.

Relations and dimensions use type and refs, e.g. {"type":"coincident",
"refs":["1.end","2.start"]}. A dimension adds a value or reference=True.
Fixed targets are snapshots in mm/radians. Numeric element inputs are initial
coordinates. An expression containing a named parameter remains a driver.
"""

from copy import deepcopy
from math import degrees, inf
import re

from core.units import UNITS
from .geometry import ANGLES, SIZES, measure, point, refs, resolved
from .constraints import RELATIONS, DIMENSIONS, check_contact, equation, validate

TOL = 2e-8


class Variables:
    def __init__(self, elements, q):
        self.q = q
        self.values = []
        self.lower = []
        self.elements = []
        self.slots = []
        self.raw = elements
        for i, e in enumerate(elements, 1):
            try:
                local = resolved(e, q)
            except (ValueError, KeyError, TypeError) as exc:
                raise ValueError(f"Sketch element {i} · {exc}") from exc
            if "points" in local:
                local["points"] = [list(p) for p in local["points"]]
            self.elements.append(dict(type=e["type"], **local))
            if "link" in e:
                # Imported drivers are evaluated before solving. Their local
                # positions are constants even when used by a driving relation.
                continue
            for k, x in local.items():
                if k == "points":
                    for j, p in enumerate(x):
                        for axis in (0, 1):
                            self.add(i - 1, (k, j, axis), p[axis], e[k][j][axis])
                elif k not in ("closed", "sides", "weight"):
                    if k in SIZES and x <= 1e-7:
                        raise ValueError(f"Sketch element {i} · Enter a positive {k}")
                    self.add(i - 1, (k,), x, e.get(k, 0))

    def add(self, i, path, x, original):
        if isinstance(original, str) and any(
            key in self.q.values for key in re.findall(r"\b\w+\b", original)
        ):
            return
        self.slots.append((i, path))
        self.values.append(x)
        self.lower.append(1.0001e-7 if path[0] in SIZES else -inf)

    def at(self, x):
        for (i, path), v in zip(self.slots, x):
            p = self.elements[i]
            for k in path[:-1]:
                p = p[k]
            p[path[-1]] = float(v)
        return self.elements

    def output(self, x):
        result = deepcopy(self.raw)
        for i, r in enumerate(result):
            if "points" in r:
                r["points"] = [list(p) for p in r["points"]]
        for (i, path), v, original in zip(self.slots, x, self.values):
            if abs(v - original) < 1e-12:
                continue
            p = result[i]
            for k in path[:-1]:
                p = p[k]
            p[path[-1]] = float(degrees(v) if path[0] in ANGLES else v / UNITS[self.q.units][0])
        return result


def _optimize(space, rows, drag, align):
    import numpy as np
    from scipy.optimize import least_squares

    x = np.array(space.values, dtype=float)
    # If a line begins exactly normal to its requested axis, projection
    # collapses it. Start the solve at a quarter-turn about its first point.
    for k, (_, kind) in align.items():
        if "." in k:
            continue
        i = int(k) - 1
        v = space.elements[i]
        a, b = ("x", "y") if kind == "horizontal" else ("y", "x")
        if abs(v[a + "2"] - v[a]) <= 1e-8:
            for key, value in ((a, v[a] + v[b + "2"] - v[b]), (b, v[b])):
                slot = (i, (key + "2",))
                if slot in space.slots:
                    x[space.slots.index(slot)] = value

    def errors(x):
        v = space.at(x)
        return np.array([num for _, f in rows for num in f(v)])

    def fit(fn, guess):
        return least_squares(
            fn,
            guess,
            method="dogbox",
            bounds=(space.lower, inf),
            max_nfev=130,
            xtol=1e-13,
            ftol=1e-13,
            gtol=1e-13,
        ).x

    if len(x):
        if drag:
            # A soft cursor pull finds the nearest reachable position. Remove
            # the temporary pull, then polish the actual equations to tolerance.
            ref, (tx, ty) = drag

            def pull(x):
                residual = errors(x)
                px, py = point(space.elements, ref)
                return np.append(residual, [(px - tx) * 1e-4, (py - ty) * 1e-4])

            x = fit(pull, x)
        if rows and max(abs(errors(x))) > 1e-11:
            x = fit(errors, x)
    v = space.at(x)
    failures = [name for name, f in rows if any(abs(d) > TOL for d in f(v))]
    if failures:
        raise ValueError("Conflicting constraints · " + ", ".join(failures))
    if not rows:
        return x, len(x), [], set(range(len(x)))
    # A centred Jacobian also works when no iteration was needed. Build an
    # orthonormal row basis in input order to name each redundant constraint.
    sizes = [len(f(v)) for _, f in rows]
    j = np.zeros((sum(sizes), len(x)))
    for i, t in enumerate(x):
        h = 1e-6 * max(1, abs(t))
        plus, minus = x.copy(), x.copy()
        plus[i] += h
        minus[i] -= h
        j[:, i] = (errors(plus) - errors(minus)) / (2 * h)
    space.at(x)
    basis = []
    redundant = []
    offset = 0
    for (label, _), n in zip(rows, sizes):
        before = len(basis)
        for a in j[offset : offset + n]:
            size = np.linalg.norm(a)
            if size < 1e-12:
                continue
            a = a / size
            for _ in range(2):
                for b in basis:
                    a -= np.dot(a, b) * b
            norm = np.linalg.norm(a)
            if norm > 1e-7:
                basis.append(a / norm)
        if len(basis) - before < n:
            redundant.append(label)
        offset += n
    # A coordinate is fixed locally when its unit vector lies in the row
    # space of the Jacobian. The complementary projection also catches shared
    # motion, e.g. two points constrained to travel together.
    blocked = np.sum(np.square(basis), axis=0) if basis else np.zeros(len(x))
    movable = {i for i, norm in enumerate(blocked) if norm < 1 - 1e-10}
    return x, len(x) - len(basis), redundant, movable


def solve(args, q, *, drag=None):
    """Return solved element inputs and diagnostic fields for the evaluated part."""
    raw = args.get("elements")
    if not isinstance(raw, (list, tuple)):
        raise ValueError("Expected sketch elements")
    space = Variables(raw, q)
    roles = refs(space.elements)
    rows = []
    measures = {}
    contacts = []
    align = {}
    joins = []
    relations = args.get("relations", [])
    if isinstance(relations, list):
        joins = [
            frozenset(r["refs"])
            for r in relations
            if isinstance(r, dict)
            and r.get("type") in ("coincident", "point_on_curve")
            and not r.get("suppressed")
            and isinstance(r.get("refs"), (list, tuple))
            and all(isinstance(k, str) for k in r["refs"])
        ]
    for field, prefix, group in (("relations", "R", RELATIONS), ("dimensions", "D", DIMENSIONS)):
        records = args.get(field, [])
        if not isinstance(records, list):
            raise ValueError(f"Expected sketch {field}")
        for i, r in enumerate(records, 1):
            label = f"{prefix}{i}"
            try:
                kind, keys = validate(r, roles, group)
                if r.get("suppressed"):
                    continue
                if group is DIMENSIONS:
                    measures[label] = (kind, keys)
                if kind in ("horizontal", "vertical"):
                    if keys[0] in align and align[keys[0]][1] != kind:
                        previous = align[keys[0]][0]
                        raise ValueError(f"Conflicting constraints · {previous}, {label}")
                    align[keys[0]] = label, kind
                if not r.get("reference"):
                    rows.append((label, equation(r, space.elements, roles, group, q, joins)))
                    if kind in ("point_on_curve", "tangent"):
                        contacts.append((label, r))
            except ValueError as exc:
                raise ValueError(f"{label} · {exc}") from exc
    if drag and "point" not in roles.get(drag[0], ()):
        raise ValueError("Pick a sketch point to drag")
    if drag and drag[0] != "origin" and "link" in raw[int(drag[0].partition(".")[0]) - 1]:
        raise ValueError("Edit the source or detach the linked curve before dragging")
    if rows or drag:
        values, dof, redundant, mobile = _optimize(space, rows, drag, align)
    else:
        values, dof, redundant = space.values, len(space.values), []
        mobile = range(dof)
    for label, r in contacts:
        try:
            check_contact(r, space.elements, roles)
        except ValueError as exc:
            raise ValueError(f"{label} · {exc}") from exc
    measurements = {}
    for label, (kind, keys) in measures.items():
        value = measure(space.elements, kind, keys)
        measurements[label] = (
            degrees(value) if kind in ("angle", "sweep") else value / UNITS[q.units][0]
        )
    return space.output(values), dict(
        dof=dof,
        movable=sorted({space.slots[i][0] + 1 for i in mobile}),
        state="redundant" if redundant else "defined" if not dof else "free",
        redundant=redundant,
        measurements=measurements,
    )
