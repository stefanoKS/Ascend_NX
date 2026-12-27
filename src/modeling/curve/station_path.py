"""One bounded, open station through several independent work-part curves.

A row owns slot zero. Other slots are 1-based references into the feature's
flat station_sources pool. No feature IDs or transient EdgeN indices are
embedded in a saved path. Local and legacy absolute witnesses use mm. Travel is unitless.
"""

import json
from math import isfinite

import Part

from modeling.curves import parameter
from modeling.extents.limits_edges import SIDE, edge_names, section_token
from modeling.sections import TOL
from . import path_token
from .path_token import JOINED_PREFIX, _direction, _unit, _wire
from .section_intent import MAX_EDGES, resolve_intent

FAMILIES = ("section", "guide")


def _sources(values):
    if (not isinstance(values, (tuple, list))
            or not all(isinstance(k, str) and k.strip() and ":" not in k for k in values)
            or len(set(values)) != len(values)):
        raise ValueError("Choose distinct station source features")
    return tuple(values)


def _source(shapes, owner):
    if not isinstance(owner, str) or not owner or not getattr(shapes.get(owner), "Edges", None):
        raise ValueError("Reselect a missing station source")
    return shapes[owner]


def _encode(data):
    return JOINED_PREFIX + json.dumps(data, separators=(",", ":"), sort_keys=True, allow_nan=False)


def _witness(key):
    """Only free, open edge support keys may occur in a joined path."""
    if key.startswith(SIDE):
        _unit(json.loads(key[len(SIDE):]))
        return
    data = json.loads(key)
    if not isinstance(data, dict) or len(data) != 1:
        raise ValueError
    if data.get("single") is True:
        return
    if "local_edge_v1" in data:
        from sketching.references import read_witness

        read_witness(data)
        return
    point = data.get("point_mm")
    if (not isinstance(point, list) or len(point) != 3
            or any(type(n) not in (float, int) or not isfinite(n) for n in point)):
        raise ValueError


def _decode(token):
    """Validate even before the panel has a complete map of shapes."""
    try:
        data = json.loads(token[len(JOINED_PREFIX):])
        if (not isinstance(data, dict) or set(data) != {"edges", "reverse"}
                or type(data["reverse"]) is not bool or not isinstance(data["edges"], list)
                or not 2 <= len(data["edges"]) <= MAX_EDGES):
            raise ValueError
        seen = set()
        for item in data["edges"]:
            if not isinstance(item, list) or len(item) not in (4, 5):
                raise ValueError
            slot, key, kind, direction = item[:4]
            if (type(slot) is not int or slot < 0 or not isinstance(key, str) or not key
                    or not isinstance(kind, str) or not kind or (slot, key) in seen):
                raise ValueError
            _witness(key)
            _unit(direction)
            if len(item) == 5:
                _unit(item[4])
            seen.add((slot, key))
        if data["edges"][0][0] != 0 or data["edges"][-1][0] == 0:
            raise ValueError
        return data
    except (ValueError, TypeError, RecursionError, OverflowError) as exc:
        raise ValueError("Invalid joined station. Reselect the chain") from exc


def _owners(primary, sources, data):
    result = []
    for slot, *_ in data["edges"]:
        if slot > len(sources) or slot and sources[slot - 1] == primary:
            raise ValueError("Missing or repeated station source. Reselect the chain")
        result.append(sources[slot - 1] if slot else primary)
    return result


def _path(result):
    try:
        wire = _wire(result)
    except (Part.OCCError, ValueError) as exc:
        raise ValueError("Select an ordered chain without gaps, overlaps or crossings") from exc
    if wire.isClosed():
        raise ValueError("Choose an open chain between different curve features")
    # Do not let wire construction quietly change the entry end or segment order.
    for edge, current in zip(result.shape.Edges, wire.OrderedEdges):
        for end in ("firstVertex", "lastVertex"):
            if (getattr(edge, end)(True).Point - getattr(current, end)(True).Point).Length > TOL:
                raise ValueError("Check station order and direction")
    return wire


def _bend(edge, backwards):
    """A mirrored arc can have the same endpoints, type, length and travel.

    Use the side of the chord at mid-length, or a quarter station for an
    inflected curve. The witness is unitless so a change of radius can survive.
    """
    if isinstance(edge.Curve, Part.Line):
        return None
    start = edge.firstVertex(True).Point
    chord = _direction(edge)
    for fraction in (0.5, 0.25, 0.75):
        distance = edge.Length * (1 - fraction if backwards else fraction)
        delta = edge.valueAt(parameter(edge, distance)) - start
        side = delta - chord * delta.dot(chord)
        if side.Length > TOL:
            return side.normalize()
    return None


def joined_token(shapes, start, end, *, visible=(), reverse=False, station_sources=()):
    """Capture Chain Between across free owners. Return primary, key, working pool.

    Explicit endpoints are always in scope. Only visible curves may supply
    intermediate edges. Reverse selects the other departure from the start.
    Existing pool slots are retained until pack_stations is called.
    """
    pool = list(_sources(station_sources))
    if not isinstance(start, str) or not isinstance(end, str) or not end:
        raise ValueError("Pick a start and an end edge")
    owner, target = start.partition(":")[0], end.partition(":")[0]
    if owner == target or _source(shapes, owner).Faces or _source(shapes, target).Faces:
        raise ValueError("Pick two different free curve or sketch features")
    result = resolve_intent(shapes, start, "Chain", visible=(*visible, target),
                            end=end, reverse=reverse)
    _path(result)
    entries = []
    for pick, backwards in result.picks:
        uid, _, name = pick.partition(":")
        if uid != owner and uid not in pool:
            pool.append(uid)
        slot = 0 if uid == owner else pool.index(uid) + 1
        edge = shapes[uid].getElement(name)
        travel = _direction(edge) * (-1 if backwards else 1)
        entry = [slot, section_token(shapes[uid], name), edge.Curve.TypeId, list(travel)]
        bend = _bend(edge, backwards)
        if bend is not None:
            entry.append(list(bend))
        entries.append(entry)
    token = _encode({"reverse": reverse, "edges": entries})
    return owner, token, tuple(pool)


def resolve_joined(shapes, owner, token, sources):
    """Get the directed wire and members together for network collision checks."""
    data = _decode(token)
    ids = _owners(owner, _sources(sources), data)
    picks = []
    for uid, entry in zip(ids, data["edges"]):
        _, key, kind, travel = entry[:4]
        shape = _source(shapes, uid)
        if shape.Faces:
            raise ValueError("A station source is no longer a free curve")
        name, = edge_names(shape, [key])
        edge = shape.getElement(name)
        dot = _direction(edge).dot(_unit(travel))
        if edge.Curve.TypeId != kind or abs(dot) <= 1e-9:
            raise ValueError("Station edge or direction changed. Reselect the chain")
        bend = _bend(edge, dot < 0)
        if ((bend is None) != (len(entry) == 4)
                or bend is not None and bend.dot(_unit(entry[4])) <= 1e-9):
            raise ValueError("Station curve changed sides. Reselect the chain")
        picks.append((uid + ":" + name, dot < 0))
    # Recheck only the saved owners, never the current view. A unique walk
    # alone is insufficient if it now skips a segment or follows another leg.
    result = resolve_intent(shapes, picks[0][0], "Chain", visible=tuple(dict.fromkeys(ids)),
                            end=picks[-1][0], reverse=picks[0][1])
    if result.picks != tuple(picks):
        raise ValueError("The ordered station changed. Reselect its edges")
    return _path(result), result.members


def _whole(shape):
    """Use traversal order on wires, preserving all edges of multi-loop features."""
    edges = shape.Edges
    if len(edges) < 2 or shape.Faces:
        return range(1, len(edges) + 1)
    wires = shape.Wires
    if len(wires) == 1 and len(wires[0].Edges) == len(edges):
        ordered = wires[0].OrderedEdges
    else:
        ordered = [edge for group in Part.sortEdges(edges) for edge in group]
    lookup = {}
    for i, edge in enumerate(edges, 1):
        lookup.setdefault(edge.hashCode(), []).append((i, edge))
    result = []
    for edge in ordered:
        match = next((i for i, source in lookup.get(edge.hashCode(), ())
                      if source.isSame(edge)), None)
        if match is None:
            # sortEdges may construct a new reversed curve. Recover the original
            # identity with a unique point on that edge, never the row number.
            from sketching.references import local_witness, selected_edge

            for ratio in (0.5, 1/3, 2/3, 0.25, 0.75):
                try:
                    # The detached copy has no reliable placement. Use the
                    # original source frame to locate the reversed edge.
                    candidate = selected_edge(shape, local_witness(shape, edge, ratio))
                    match = next(i for i, source in enumerate(edges, 1) if source.isSame(candidate))
                    break
                except (ValueError, StopIteration):
                    continue
            if match is None:
                raise ValueError("Reselect a whole feature with distinct usable edges")
        result.append(match)
    if len(result) != len(edges) or len(set(result)) != len(edges):
        raise ValueError("Reselect a whole feature with distinct usable edges")
    return result


def members(shapes, owner, token, *, station_sources=()):
    """Current UID:EdgeN strings in traversal order for whole, plain, v1 or v2."""
    if isinstance(token, str) and token.startswith(JOINED_PREFIX):
        return resolve_joined(shapes, owner, token, station_sources)[1]
    shape = _source(shapes, owner)
    numbers = _whole(shape) if token == "" else path_token.indices(shape, token)
    return tuple(f"{owner}:Edge{i}" for i in numbers)


def station(shapes, owner, token, *, station_sources=()):
    """Resolve a station before any separate row flip. V2 returns an exact wire."""
    if isinstance(token, str) and token.startswith(JOINED_PREFIX):
        return resolve_joined(shapes, owner, token, station_sources)[0]
    return path_token.station(_source(shapes, owner), token)


def _rows(args):
    for family in FAMILIES:
        keys = args.get(family + "_keys", ())
        if not isinstance(keys, (list, tuple)):
            raise ValueError("Choose one edge reference per station")
        for i, key in enumerate(keys):
            if not isinstance(key, str):
                raise ValueError("Choose a valid station reference")
            if key.startswith(JOINED_PREFIX):
                yield family, i, key, _decode(key)


def pack_stations(args, station_sources):
    """Copy final arguments and compact the pool across both ordered families.

    The panel keeps its original tokens and working pool for further edits.
    """
    pool = _sources(station_sources)
    data = dict(args)
    data.pop("station_sources", None)
    slots = {}
    for family, i, key, row in _rows(args):
        name = family + "_keys"
        if data[name] is args[name]:
            data[name] = list(args[name])
        for item in row["edges"]:
            slot = item[0]
            if slot > len(pool):
                raise ValueError("Missing station source. Reselect the chain")
            if slot:
                item[0] = slots.setdefault(slot, len(slots) + 1)
        data[name][i] = _encode(row)
        origin = args.get("wrap_origin")
        if isinstance(origin, str) and origin.endswith(":" + key):
            data["wrap_origin"] = origin[:-len(key)] + data[name][i]
    if slots:
        data["station_sources"] = [pool[slot - 1] for slot in slots]
    return data


def validate_sources(op, raw, shapes):
    """A saved feature must account for every slot, including after a repair."""
    sources = _sources(raw.get("station_sources", ()))
    used = set()
    for family, i, _, row in _rows(raw):
        if op not in ("sweep", "swept", "curve_mesh", "through_curves") or (
                op == "through_curves" and family != "section"):
            raise ValueError("This input does not accept a joined station")
        if op == "sweep":
            if len(raw[family + "_keys"]) != 1 or raw.get(family + "s"):
                raise ValueError("Choose a joined station or whole-curve continuations")
            primary = raw[family]
        else:
            primary = raw[family + "s"][i]
        if family == "guide" and (raw.get("guide_edges") or raw.get("guide_refs")):
            raise ValueError("Choose a joined guide or body edge points")
        _owners(primary, sources, row)
        used.update(slot for slot, *_ in row["edges"] if slot)
    if len(used) != len(sources):
        raise ValueError("Remove unused station sources and reselect the chain")
    for uid in sources:
        if _source(shapes, uid).Faces:
            raise ValueError("Choose free curves for the joined station")
