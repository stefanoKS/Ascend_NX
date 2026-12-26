"""Replay a section edge rule from persistent seeds on one current source."""

from core.geometry_datums import edge_by_token
from core.selection_rules import resolve


GROW = ("Tangent", "Connected")


def edge_names(shape, keys):
    edges = shape.Edges
    for key in keys:
        edge = edge_by_token(shape, key)
        name = next((f"Edge{i}" for i, e in enumerate(edges, 1) if e.isSame(edge)), None)
        if not name:
            raise ValueError("Reselect the unresolved section edge")
        yield name


def expand(shape, rule, seeds, angle=None):
    """Independent seeds can belong to different islands on the same source."""
    if rule not in GROW:
        raise ValueError("Choose Connected or Tangent for section edge growth")
    found = {}
    for name in seeds:
        if name not in found:
            found.update(dict.fromkeys(resolve(shape, rule, name, angle_rad=angle).edges))
        if len(found) > 512:
            raise ValueError("Limit the section to 512 edges")
    return tuple(found)


def grown_edges(shape, args, q):
    seeds = tuple(edge_names(shape, args["section_keys"]))
    if len(set(seeds)) != len(seeds):
        raise ValueError("An edge occurs twice in the section")
    angle = None
    if args["section_rule"] == "Tangent":
        if q is None:
            raise ValueError("Provide the section's angle units")
        angle = q.read(args.get("angle", "0.5 deg"), "angle")
    return [shape.getElement(name) for name in expand(shape, args["section_rule"], seeds, angle)]
