"""Opt-in upgrades for native compact feature records. No vendor file parsing."""

from copy import deepcopy
from math import isclose, dist

from .design import index
from .organize import make_current


def upgrade(record):
    """Return explicit current inputs only for supported, older forms."""
    if record.get("suppressed"):
        return None
    op = record["op"]
    old = record["args"]
    args = deepcopy(old)
    if op == "sketch" and not ("relations" in old and "dimensions" in old):
        args.setdefault("relations", [])
        args.setdefault("dimensions", [])
        note = "Use the editable sketch solver. Existing coordinates and driving formulas stay in place."
    elif op in ("extrude", "revolve") and "start_limit" not in old:
        args.setdefault("start_limit", "Value")
        args.setdefault("limit", "Value")
        args.setdefault("reverse", False)
        args.setdefault("closure", "As drawn")
        args.setdefault("section_offset", 0)
        note = "Use independent start and end limits with explicit closure and section offset."
    elif op == "pattern_face" and (old.get("classic") or isinstance(old.get("face"), str)):
        args.pop("classic", None)
        if isinstance(args.get("face"), str):
            args["face"] = [args["face"]]
        args.setdefault("layout", "Linear")
        if args["layout"] != "Mirror":
            args.setdefault("spacing", "Pitch")
        note = "Use the full face pattern editor. Retain the layout, selected details and omitted members."
    elif op == "mirror_face" and isinstance(old.get("face"), str):
        args["face"] = [old["face"]]
        note = "Upgrade a single wall reference to an editable list of details."
    elif op in ("fillet", "chamfer") and (
        ("blend_type" if op == "fillet" else "chamfer_type") not in old
    ):
        if op == "fillet":
            args["blend_type"] = "Constant"
        else:
            args["chamfer_type"] = "Symmetric"
        args.setdefault("start_stop", 0)
        args.setdefault("end_stop", 0)
        note = "Make the edge treatment and end stops explicit. The selected edge references are retained."
    else:
        return None
    return args, note


def available(doc):
    rows = []
    for i, r in enumerate(doc.design[doc.target]["features"], 1):
        if r["id"] not in doc.active.shapes:
            continue
        update = upgrade(r)
        if update:
            args, note = update
            changed = {
                key for key in set(args) | set(r["args"]) if args.get(key) != r["args"].get(key)
            }
            rows.append(
                dict(
                    id=r["id"],
                    name=r["name"],
                    op=r["op"],
                    order=i,
                    description=note,
                    fields=sorted(changed),
                )
            )
    return rows


def compare(before, after):
    """Guard against shifted limits, changed topology and broken consumers."""

    def equal(a, b):
        return isclose(a, b, rel_tol=1e-9, abs_tol=1e-6)

    if not after.isValid():
        return False
    if before.isEqual(after):
        return True
    if any(
        len(getattr(before, k)) != len(getattr(after, k))
        for k in ("Solids", "Faces", "Edges", "Vertexes")
    ):
        return False
    old = before.optimalBoundingBox(False)
    new = after.optimalBoundingBox(False)
    if not all(
        equal(getattr(old, k), getattr(new, k))
        for k in ("XMin", "YMin", "ZMin", "XMax", "YMax", "ZMax")
    ):
        return False
    if not all(equal(getattr(before, k), getattr(after, k)) for k in ("Length", "Area", "Volume")):
        return False
    # Most regenerated edges have identical coordinates with reordered indices.
    # Only query the actual curves for samples without a close counterpart
    # (e.g. a parameter or seam has moved). Avoid all-pairs edge queries.
    import Part
    from scipy.spatial import cKDTree

    def samples(shape):
        points = [tuple(v.Point) for v in shape.Vertexes]
        for edge in shape.Edges:
            if edge.Length > 1e-10:
                points.extend(map(tuple, edge.discretize(Number=5)))
        return points

    a, b = samples(before), samples(after)
    if a != b:
        if not a or not b:
            return False
        for left, right, tgt in ((a, b, after), (b, a, before)):
            error = cKDTree(right).query(left)[0]
            boundary = None
            for point, gap in zip(left, error):
                if gap <= 1e-6:
                    continue
                if boundary is None:
                    boundary = Part.makeCompound(tgt.Edges + tgt.Vertexes)
                if Part.Vertex(*point).distToShape(boundary)[0] > 1e-6:
                    return False
    return True


def _check(doc, c):
    if doc.model.world.keys() != c.model.world.keys():
        raise ValueError("Renewal changes the product structure")
    for path, pose in doc.model.world.items():
        new = c.model.world[path]
        if dist(pose.o, new.o) > 1e-6 or any(
            dist(a, b) > 1e-8 for a, b in ((pose.x, new.x), (pose.y, new.y), (pose.z, new.z))
        ):
            raise ValueError("Renewal changes the position of " + doc.model.label(path))
    count = 0
    for pid, old in doc.model.parts.items():
        built = c.model.parts[pid]
        if old.shapes.keys() != built.shapes.keys():
            raise ValueError("Renewal changes active feature membership")
        for fid, shape in old.shapes.items():
            if built.shapes[fid] is shape:
                continue
            if not compare(shape, built.shapes[fid]):
                name = old.outputs.get(fid, {}).get("name", fid)
                raise ValueError(
                    "Renewal changes the geometry of " + name + ". Retain the current feature."
                )
            count += 1
    return count


def renew(doc, uid, current=False):
    """Validate fully before staging an optional change of timeline position."""
    design = doc.design
    part = design[doc.target]
    rec = index(part["features"]).get(uid)
    if not rec or uid not in doc.active.shapes or not (new := upgrade(rec)):
        raise ValueError("Select an active, renewable native feature")
    rec["args"] = new[0]
    full = doc.plan_design(design, uid)
    checked = _check(doc, full)
    if current:
        make_current(part, uid)
        return doc.plan_design(design, uid), checked
    return full, checked
