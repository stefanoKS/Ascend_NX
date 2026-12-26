"""Apply STEP scope to free members without removing the edges of a face or solid."""


def members(shape, include_curves):
    """Yield independent members and an optional omission reason, in definition space.

    OCCT childShapes composes the parent location and orientation. Descend only
    through compounds. A shell, solid or wire is already a geometric unit.
    """
    if shape.ShapeType == "Compound":
        for child in shape.childShapes():
            yield from members(child, include_curves)
    elif shape.ShapeType == "Vertex":
        yield shape, "Points in mixed outputs"
    elif not include_curves and shape.ShapeType in ("Wire", "Edge"):
        yield shape, "Curves in mixed outputs"
    else:
        yield shape, None


def filtered(products, include_curves, warnings):
    import Part

    reasons = set()
    for part in products.values():
        for record in part["bodies"]:
            original = record["shape"]
            if original.ShapeType != "Compound":
                continue
            pieces = list(members(original, include_curves))
            omitted = {reason for _, reason in pieces if reason}
            if not omitted:
                continue
            kept = [item for item, reason in pieces if not reason]
            if not kept:
                raise ValueError(
                    record["name"] + " · No geometric members in the chosen STEP scope"
                )
            record["shape"] = kept[0] if len(kept) == 1 else Part.makeCompound(kept)
            reasons.update(omitted)
    if "Points in mixed outputs" in reasons:
        warnings.append("Standalone points in mixed outputs were excluded from STEP.")
    if "Curves in mixed outputs" in reasons:
        warnings.append(
            "Free curves in mixed outputs were excluded. Enable model curves to include them."
        )
    return products
