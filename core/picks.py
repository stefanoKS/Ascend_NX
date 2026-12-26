"""Compatibility adapters for callers that consume shapes and point rows."""

from .selection_rules import resolve


def edges(shape, seed, rule="Single", **options):
    """Return original edges in selection order. Never round-trip through points."""
    if rule == "Single" and not options:
        # Existing explicit picks can include a seam. Keep their old semantics,
        # without building an index of every edge for each edge in a long list.
        if not isinstance(seed, str) or not seed.startswith("Edge"):
            raise ValueError("Select an edge")
        try:
            edge = shape.getElement(seed)
        except (AttributeError, RuntimeError, IndexError) as exc:
            raise ValueError("Reselect the edge on the current source") from exc
        if edge is None or edge.ShapeType != "Edge":
            raise ValueError("Select an edge")
        return [edge]
    selected = resolve(shape, rule, (seed,), **options)
    if not selected.edges:
        raise ValueError("Choose an edge selection rule")
    return [shape.getElement(name) for name in selected.edges]


def midpoints(shape, seed, rule, **options):
    """Preserve the parameter midpoint convention and Work Part millimetres."""
    return [
        tuple(edge.valueAt(sum(edge.ParameterRange) / 2))
        for edge in edges(shape, seed, rule, **options)
    ]
