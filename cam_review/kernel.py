"""Work Part solid comparisons. All evaluated shapes are in definition coordinates."""

from math import isclose, isfinite

import Part
from FreeCAD import Vector

from core.frames import ABS
from core.rigid import inverse
from detailing.solids import solid
from modeling.sections import Inputs, placed

from .fields import DEFAULTS, MARGINS, MAX_FIXTURES, MAX_STAGES, MODES, SIDES


def _material(shape):
    """Boolean operations returning a touching edge or face have no material volume."""
    if shape is None or shape.isNull() or not shape.Solids:
        return None
    solids = shape.Solids
    if len(solids) > 128:
        raise ValueError("The comparison produced more than 128 separate solids")
    for s in solids:
        if not s.isClosed() or not s.isValid() or s.Volume <= 0 or not isfinite(s.Volume):
            raise ValueError("Invalid solid in the comparison. Check coincident and sliver faces")
    return solids[0] if len(solids) == 1 else Part.makeCompound(solids)


def _volume(shape):
    return shape.Volume if shape is not None else 0.0


def _common(a, b):
    if a is None or b is None or not a.BoundBox.intersect(b.BoundBox):
        return None
    return _material(a.common(b))


def _cut(a, b):
    if a is None or b is None or not a.BoundBox.intersect(b.BoundBox):
        return a
    return _material(a.cut(b))


def _check(total, *terms):
    if not isclose(total, sum(terms), rel_tol=1e-8, abs_tol=1e-6):
        raise ValueError("Volume check failed. Check part, blank and comparison boundaries")


def _partition(a, b):
    """Return their overlap and both one-sided differences with independent volume checks."""
    shared, excess, missing = _common(a, b), _cut(a, b), _cut(b, a)
    _check(_volume(a), _volume(shared), _volume(excess))
    _check(_volume(b), _volume(shared), _volume(missing))
    return shared, excess, missing


def _body(shapes, ref, label):
    if not isinstance(ref, str) or ref not in shapes:
        raise ValueError("Select " + label)
    try:
        return solid(shapes[ref].copy())
    except ValueError as exc:
        raise ValueError(label.capitalize() + " needs one exact closed solid") from exc


def _list(raw, name, maximum):
    entries = raw[name]
    if (
        not isinstance(entries, list)
        or len(entries) > maximum
        or not all(isinstance(item, str) and item for item in entries)
    ):
        raise ValueError(f"Choose up to {maximum} earlier bodies for {name}")
    return entries


def _bounds(body, frame):
    bb = placed(body.copy(), inverse(frame)).optimalBoundingBox(False, False)
    return (bb.XMin, bb.YMin, bb.ZMin), (bb.XMax, bb.YMax, bb.ZMax)


def _block(low, high, frame):
    return solid(placed(Part.makeBox(*(b - a for a, b in zip(low, high)), Vector(*low)), frame))


def _blank(v, frame, part, shapes):
    args = v.raw
    if args["stock"] == "Body":
        blank = _body(shapes, args["tool"], "a stock body")
        return blank, _bounds(blank, frame), {}
    if args["stock"] != "Box":
        raise ValueError("Choose a box or an existing body as the stock")
    low, high = _bounds(part, frame)
    margins = [v.number(k) for k in MARGINS]
    if any(m < 0 or m > 1e6 for m in margins):
        raise ValueError("Use nonnegative box margins up to 1000000 mm")
    lo = tuple(a - m for a, m in zip(low, margins[::2]))
    hi = tuple(b + m for b, m in zip(high, margins[1::2]))
    dimensions = {}
    for i, key in enumerate(MARGINS):
        axis = i // 2
        start = list(low if i % 2 == 0 else high)
        end = start.copy()
        end[axis] = (lo if i % 2 == 0 else hi)[axis]
        dimensions[key] = (frame.point(start), frame.point(end))
    return _block(lo, hi, frame), (lo, hi), dimensions


def _layers(bounds, frame, side, count, excess):
    axis = "XYZ".index(side[1])
    low, high = bounds
    start, end = (high[axis], low[axis]) if side[0] == "+" else (low[axis], high[axis])
    for i in range(count):
        a = start + (end - start) * i / count
        b = start + (end - start) * (i + 1) / count
        lo = list(low)
        hi = list(high)
        lo[axis], hi[axis] = sorted((a, b))
        band = _block(lo, hi, frame)
        yield "", (a, b), _common(excess, band)


def _hits(shape, fixtures):
    hits = {}
    for uid, fixture in fixtures.items():
        intersection = _common(shape, fixture)
        if intersection is not None:
            hits[uid] = intersection
    return hits


def _state(
    stock,
    intended,
    remaining,
    fixtures,
    previous=None,
    *,
    removed=None,
    action=None,
    uid="",
    levels=None,
    initial=None,
):
    if previous is None:
        kept, residual, gouge = intended, initial, None
    elif levels is not None:
        # Slices are taken only from the original excess. Check the entire desired
        # material survived even for narrow, tangent or disconnected sections.
        kept, residual, gouge = intended, _cut(remaining, intended), None
        _check(remaining.Volume, intended.Volume, _volume(residual))
    else:
        kept, residual, gouge = _partition(remaining, intended)
    delta = _volume(removed)
    total = stock.Volume - remaining.Volume
    if abs(total) < 1e-8:
        total = 0.0
    _check(total, (previous["removed"] if previous else 0), delta)
    _check(intended.Volume, _volume(kept), _volume(gouge))
    _check(stock.Volume, _volume(residual), _volume(kept), total)
    new_loss = _volume(gouge) - (previous["gouge"] if previous else 0)
    if new_loss < -1e-6 or new_loss > delta + 1e-6:
        raise ValueError("Inconsistent material comparison at this stage")
    fixture_hits = _hits(remaining, fixtures)
    change_hits = _hits(action, fixtures)
    return dict(
        remaining=remaining.Volume,
        removed=total,
        delta=delta,
        kept=_volume(kept),
        residual=_volume(residual),
        gouge=_volume(gouge),
        new_gouge=max(new_loss, 0),
        fixture_overlap={k: s.Volume for k, s in fixture_hits.items()},
        removal_overlap={k: s.Volume for k, s in change_hits.items()},
        pieces=len(remaining.Solids),
        uid=uid,
        levels=levels,
        shapes=dict(
            remaining=remaining,
            residual=residual,
            kept=kept,
            gouge=gouge,
            removed=removed,
            stock_hits=fixture_hits,
            change_hits=change_hits,
        ),
    )


def _review(raw, q, frames, shapes):
    v = Inputs(raw, q)
    setup = frames.get(raw["frame"], ABS if raw["frame"] == "ABS" else None)
    if setup is None:
        raise ValueError("Select a valid setup CSYS")
    frame = setup.offset((0, 0, 0), (0, 0, v.number("turn", "angle")))
    strategy = raw["strategy"]
    if strategy not in MODES:
        raise ValueError("Choose a geometric comparison method")
    tools = _list(raw, "tools", MAX_STAGES)
    targets = _list(raw, "targets", MAX_FIXTURES)
    if tools and strategy != "Volumes":
        raise ValueError("Use Volumes to compare selected removals")
    if strategy == "Volumes" and not tools:
        raise ValueError("Add one or more removal bodies in review order")
    refs = [raw["source"], *targets, *tools]
    if raw["stock"] == "Body":
        refs.append(raw["tool"])
    if len(refs) != len(set(refs)):
        raise ValueError("Use a different body for each part, stock, removal and fixture")
    part = _body(shapes, raw["source"], "a part")
    blank, bounds, dimensions = _blank(v, frame, part, shapes)
    fixtures = {ref: _body(shapes, ref, "a fixture") for ref in targets}
    if strategy == "Slices":
        count = v.count("count", 1, MAX_STAGES)
        if raw["side"] not in SIDES:
            raise ValueError("Choose a setup axis and starting side")
    else:
        count = len(tools)
    try:
        stop = v.count("stop", -1, count)
    except ValueError as exc:
        raise ValueError(f"Choose All stages or a stopping stage from 0 to {count}") from exc
    if stop == -1:
        stop = count
    intended, excess, shortage = _partition(blank, part)
    if intended is None:
        raise ValueError("The stock misses the entire intended part")
    remaining = blank
    stages = [_state(blank, intended, blank, fixtures, initial=excess)]
    actions = (
        _layers(bounds, frame, raw["side"], count, excess)
        if strategy == "Slices"
        else ((ref, None, _body(shapes, ref, "a removal volume")) for ref in tools)
    )
    for i in range(1, stop + 1):
        uid, levels, action = next(actions)
        removed = action if levels is not None else _common(remaining, action)
        if removed is not None:
            remaining = _cut(remaining, action)
        if remaining is None:
            raise ValueError(
                f"Stage {i} removes all material. Stop at an earlier stage or change the removal"
            )
        step = _state(
            blank,
            intended,
            remaining,
            fixtures,
            stages[-1],
            removed=removed,
            action=action,
            uid=uid,
            levels=levels,
        )
        stages.append(step)
    last = stages[-1]
    if strategy == "Slices":
        if stop == count:
            _check(last["residual"], 0)
            _check(_volume(_cut(intended, remaining)), 0)
            # Full recovery of the intended shape also removes artificial slice seams.
            remaining = intended
            last["shapes"]["remaining"] = remaining
    problems = []
    if shortage is not None:
        problems.append("Stock is missing part material")
    if stages[0]["fixture_overlap"]:
        problems.append("Stock overlaps a fixture")
    for i, s in enumerate(stages[1:], 1):
        if s["new_gouge"] > 1e-7:
            problems.append(f"Stage {i} removes part material")
        if s["removal_overlap"]:
            problems.append(f"Stage {i} overlaps a fixture")
        if s["pieces"] > 1:
            problems.append(f"Stage {i} leaves {s['pieces']} separate solids")
        if strategy == "Volumes" and s["delta"] == 0:
            problems.append(f"Stage {i} removes no stock")
    return remaining, dict(
        frame=frame,
        bounds=bounds,
        dimensions=dimensions,
        count=count,
        stop=stop,
        stages=stages,
        issues=problems,
        part=part.Volume,
        stock=blank.Volume,
        intended=intended.Volume,
        shortage=_volume(shortage),
        planned=_volume(excess),
        shortage_shape=shortage,
        fixtures=fixtures,
    )


def build(op, args, q, frames, shapes):
    if op != "stock_plan" or not isinstance(args, dict):
        raise ValueError("Choose a stock review")
    try:
        return _review({**DEFAULTS, **args}, q, frames, shapes)
    except (
        Part.OCCError,
        RuntimeError,
        KeyError,
        IndexError,
        TypeError,
        ArithmeticError,
        AttributeError,
    ) as exc:
        raise ValueError("Check the setup and solid boundaries for the stock review") from exc
