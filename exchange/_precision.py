"""Preserve exact, self-contained STEP geometry for unchanged imported solids.

The approved subset contains only the topology, surfaces, curves, placement
axes and points reachable from ONE solid. Names, styles, file headers, units,
product structure, attributes and occurrence transformations are always rebuilt.
The re-export must still pass both readers and the per-body measurements.
"""
import base64
from hashlib import sha256
import re
import zlib

from ._p21 import _STRING

_ROOTS = {"MANIFOLD_SOLID_BREP", "BREP_WITH_VOIDS"}
_TYPES = _ROOTS | set("""
CLOSED_SHELL ORIENTED_CLOSED_SHELL ADVANCED_FACE FACE_OUTER_BOUND FACE_BOUND
EDGE_LOOP ORIENTED_EDGE EDGE_CURVE VERTEX_POINT CARTESIAN_POINT DIRECTION VECTOR
AXIS2_PLACEMENT_3D AXIS1_PLACEMENT LINE CIRCLE ELLIPSE CONICAL_SURFACE
CYLINDRICAL_SURFACE TOROIDAL_SURFACE SPHERICAL_SURFACE PLANE
B_SPLINE_CURVE_WITH_KNOTS B_SPLINE_SURFACE_WITH_KNOTS
""".split())
_COMPLEX = set("""
GEOMETRIC_REPRESENTATION_ITEM REPRESENTATION_ITEM BOUNDED_SURFACE B_SPLINE_SURFACE
B_SPLINE_SURFACE_WITH_KNOTS RATIONAL_B_SPLINE_SURFACE SURFACE BOUNDED_CURVE
B_SPLINE_CURVE B_SPLINE_CURVE_WITH_KNOTS CURVE RATIONAL_B_SPLINE_CURVE
""".split())
_REF = re.compile(r"#(\d+)")
_FUNCTION = re.compile(r"\b([A-Z_][A-Z_0-9]*)\s*\(")
_SAFE = re.compile(r"[A-Z0-9._#()+*$,\-' ]+")
_TOL = re.compile(r"(UNCERTAINTY_MEASURE_WITH_UNIT\s*\(\s*LENGTH_MEASURE\s*\()([^)]*)", re.I)
_MAX_BYTES = 64*1024*1024
_MAX_ROWS = 750000


def _references(row):
    return _REF.findall(_STRING.sub("", row))[1:]


def _allowed(entity):
    if not entity or not _SAFE.fullmatch(entity) or "'" in entity.replace("''", ""):
        return False
    calls = _FUNCTION.findall(entity)
    if entity.startswith("("):
        return (bool(calls) and set(calls) <= _COMPLEX and
                ("RATIONAL_B_SPLINE_CURVE" in calls or "RATIONAL_B_SPLINE_SURFACE" in calls))
    return len(calls) == 1 and calls[0] in _TYPES


def _bundle(table, root):
    pending = [root]
    found = {}
    length = 0
    while pending:
        key = pending.pop()
        if key in found:
            continue
        row = table.rows.get(key)
        if not row or len(found) >= _MAX_ROWS:
            return None
        value = _STRING.sub("''", row.split("=", 1)[1].strip()[:-1].rstrip()).upper()
        value = " ".join(value.split())
        length += len(value)+1
        if length > _MAX_BYTES or not _allowed(value):
            return None
        found[key] = value
        pending.extend(_REF.findall(value))
    # Re-number locally so two parts can be copied, reordered or deleted independently.
    indices = {key: str(i) for i, key in enumerate(found)}
    raw = "\n".join(_REF.sub(lambda m: "#"+indices[m[1]], row)
                    for row in found.values()).encode("ascii")
    if len(raw) > _MAX_BYTES:
        return None
    return base64.b64encode(zlib.compress(raw)).decode("ascii")


def _measure(table, context, measures):
    """Use only the uncertainty assigned to this representation's context."""
    refs = set(_references(table.rows.get(context, ""))) & measures
    return refs.pop() if len(refs) == 1 else None


def capture(table, products):
    """Only attach a packet with known product precision and 1:1 ownership."""
    if table.units != "mm" or not (table.kinds["BREP_WITH_VOIDS"] or
                                     table.kinds["B_SPLINE_SURFACE_WITH_KNOTS"]):
        return
    measures = set(table.kinds["UNCERTAINTY_MEASURE_WITH_UNIT"])
    solids = set(table.kinds["BREP_WITH_VOIDS"]) | set(table.kinds["MANIFOLD_SOLID_BREP"])
    axes = set(table.kinds["AXIS2_PLACEMENT_3D"])
    for uid, refs in table.representations():
        if uid not in products or products[uid]["children"]:
            continue
        key = _measure(table, refs[-1], measures)
        match = _TOL.search(table.rows[key]) if key else None
        if not match:
            continue
        try:
            precision = float(match[2])
        except ValueError:
            continue
        if not 0 < precision <= .01:
            continue
        items = [k for k in refs[:-1] if k not in axes]
        bodies = products[uid]["bodies"]
        if len(items) != len(bodies) or not set(items) <= solids:
            continue
        for key, body in zip(items, bodies):
            if body["shape"].ShapeType != "Solid" or not body["shape"].Placement.isIdentity():
                continue
            payload = _bundle(table, key)
            if payload:
                body["step_solid"] = dict(precision=precision, payload=payload)
                body["_step_identity"] = _identity(body["shape"])


def _identity(shape):
    return (hash(shape), shape.Orientation, tuple(shape.Placement.toMatrix().A))


def retained(body):
    """A transient guard for callers replacing or moving a body before export."""
    if body.get("step_solid") and body.get("_step_identity") == _identity(body["shape"]):
        return body["step_solid"]
    return None


def bind(packet, brep):
    return dict(packet, brep_sha256=sha256(brep.encode("ascii")).hexdigest())


def attach_body(record, out):
    if record.get("op") == "imported":
        args = record["args"]
        data = args.get("step_solid")
        if isinstance(data, dict) and data.get("brep_sha256") == sha256(
                args["brep"].encode("ascii")).hexdigest():
            out["step_solid"] = data
            out["_step_identity"] = _identity(out["shape"])
    return out


def _check_links(rows):
    """All rows must belong to the same acyclic solid, starting at row zero."""
    active, done = set(), set()
    stack = [(0, False)]
    while stack:
        i, closing = stack.pop()
        if closing:
            active.remove(i)
            done.add(i)
            continue
        if i in done:
            continue
        if i in active or i >= len(rows):
            raise ValueError
        if i and rows[i].partition("(")[0].strip() in _ROOTS:
            raise ValueError
        active.add(i)
        stack.append((i, True))
        stack.extend((int(ref), False) for ref in _REF.findall(rows[i]))
    if len(done) != len(rows):
        raise ValueError


def _unpack(packet):
    """Read only a bounded set of self-contained numeric geometry statements."""
    try:
        precision = packet["precision"]
        if type(precision) not in (int,float) or not 0 < precision <= .01:
            raise ValueError
        src = packet["payload"]
        if not isinstance(src,str) or len(src) > 2*_MAX_BYTES:
            raise ValueError
        codec = zlib.decompressobj()
        raw = codec.decompress(base64.b64decode(src, validate=True), _MAX_BYTES)
        if not codec.eof or codec.unused_data or raw.count(b"\n") >= _MAX_ROWS:
            raise ValueError
        rows = raw.decode("ascii").split("\n")
        if rows[0].partition("(")[0].strip() not in _ROOTS:
            raise ValueError
        for row in rows:
            if not _allowed(row):
                raise ValueError
        _check_links(rows)
        return precision, rows
    except (ValueError, KeyError, TypeError, zlib.error) as exc:
        raise ValueError("Cannot validate the retained STEP solid geometry") from exc


def _closure(rows, starts):
    pending = list(starts)
    found = set()
    while pending:
        key = pending.pop()
        if key not in found:
            found.add(key)
            pending.extend(_references(rows[key]))
    return found


def restore(table, candidates, quote):
    """Replace only the geometry referenced by an unchanged mm solid root."""
    if not candidates or table.units != "mm":
        return 0
    roots = set(table.kinds["MANIFOLD_SOLID_BREP"]) | set(table.kinds["BREP_WITH_VOIDS"])
    measures = set(table.kinds["UNCERTAINTY_MEASURE_WITH_UNIT"])
    choices = {}
    valid = []
    for k, rec, context in candidates:
        if k not in roots or not retained(rec):
            continue
        uid = _measure(table, context, measures)
        if uid is None:
            continue
        value = rec["step_solid"].get("precision")
        if type(value) not in (int, float) or not 0 < value <= .01:
            raise ValueError("Cannot validate the retained STEP precision")
        choices.setdefault(uid, set()).add(value)
        valid.append((k, rec, uid))
    # Two source solids with conflicting uncertainty in the same target
    # context must use the ordinary writer. Leave unrelated products alone.
    accepted = [(k, rec) for k, rec, uid in valid if len(choices[uid]) == 1]
    if not accepted:
        return 0
    keep = {k for k,_ in accepted}
    to_remove = _closure(table.rows, keep) - keep
    # Protect shared axes, units, placement data and the other solid definitions.
    external = set()
    for k,row in table.rows.items():
        if k not in keep and k not in to_remove:
            external.update(set(_references(row)) & to_remove)
    to_remove.difference_update(_closure(table.rows, external))
    index = max(map(int, table.rows))
    for k in to_remove:
        del table.rows[k]
    for key, record in accepted:
        precision, rows = _unpack(record["step_solid"])
        def remap(ref):
            i = int(ref[1])
            return "#"+(str(index+i) if i else key)
        for i, line in enumerate(rows):
            uid = str(index+i) if i else key
            entry = _REF.sub(remap,line)
            if not i:
                entry = _STRING.sub(lambda _:quote(record["name"]),entry,count=1)
            table.rows[uid] = "#"+uid+" = "+entry+";"
        index += len(rows)-1
    for uid, values in choices.items():
        if len(values) == 1 and uid in table.rows:
            precision = next(iter(values))
            table.rows[uid] = _TOL.sub(lambda m:m[1]+f"{precision:.16E}", table.rows[uid])
    return len(accepted)
