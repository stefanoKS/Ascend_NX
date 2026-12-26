"""One ordered sweep, loft or mesh row from a stable single-owner curve chain."""

import json

import Part

from core.geometry_datums import edge_by_token
from modeling.sections import TOL
from .path_selection import tangent_limit
from .section_intent import resolve_intent, replay_intent, split_intents

PREFIX = "section-path/1:"
RULES = ("Connected", "Tangent", "Chain", "Loop")


def read(token):
    """Old strings remain ordinary edge witnesses, never reinterpreted as chains."""
    if not isinstance(token, str):
        raise ValueError("Choose one curve reference for this station")
    if not token.startswith(PREFIX):
        return None
    try:
        record = json.loads(token[len(PREFIX):])
        if (not isinstance(record, dict) or set(record) != {"row", "angle_deg"}
                or not isinstance(record["row"], dict) or record["row"].get("rule") not in RULES):
            raise ValueError
        tangent_limit(record["angle_deg"])
        split_intents({"section": "owner", "section_intents": [record["row"]]})
        return record
    except (ValueError, RecursionError, TypeError) as exc:
        raise ValueError("Invalid chain reference. Reselect its station") from exc


def _result(shape, record):
    data = {"section": "owner", "section_intents": [record["row"]]}
    return replay_intent(data, {"owner": shape}, record["angle_deg"])


def indices(shape, token):
    """Highlight all current source edges, including contributors to a trimmed span."""
    if record := read(token):
        result = _result(shape, record)
        return tuple(int(uid.partition(":Edge")[2]) for uid in result.members)
    chosen = edge_by_token(shape, token) if token else None
    return tuple(i for i, edge in enumerate(shape.Edges, 1)
                 if chosen is None or edge.isSame(chosen))


def _wire(result):
    parts = result.shape.Edges
    if not parts:
        raise ValueError("A station requires a nonempty chain")
    for a, b in zip(parts, parts[1:]):
        if (a.lastVertex(True).Point - b.firstVertex(True).Point).Length > TOL:
            raise ValueError("Station edges are disconnected or out of order")
    path = Part.Wire([edge.copy() for edge in parts])
    if len(path.OrderedEdges) != len(parts) or not path.isValid():
        raise ValueError("Choose a connected station without branches")
    path.check(True)
    return path


def station(shape, token):
    """Only chain tokens produce an ordered wire. Older single edges stay edges."""
    if record := read(token):
        return _wire(_result(shape, record))
    return edge_by_token(shape, token) if token else shape


def path_token(shapes, selection, rule, *, visible=(), tangent_angle=0.5, **options):
    """Station identity stays on one feature, including its exact intersection stops."""
    if rule not in RULES:
        raise ValueError("Choose a connected, tangent, bounded or loop station")
    if rule in ("Connected", "Tangent"):
        options["within_feature"] = True
    if not options.get("stop_at_intersection"):
        visible = ()
    result = resolve_intent(shapes, selection, rule, tangent_angle=tangent_angle,
                            visible=visible, **options)
    if result.args.get("sections"):
        raise ValueError("Use an intersection on the same station source or trim the curve first")
    _wire(result)
    record = {"row": result.args["section_intents"][0], "angle_deg": tangent_angle}
    key = PREFIX + json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return result.args["section"], key
