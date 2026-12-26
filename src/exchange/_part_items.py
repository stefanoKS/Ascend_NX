"""Map native output records to multiple STEP items within one part.

Only the shape items carry geometry. The optional product description restores
which items belonged to each feature output and their order on native read-back.
It has no authority over product identities, occurrences, or transforms.
"""

from collections import defaultdict


PREFIX = "GPT_NX body groups 1 "
KINDS = {"Solid": 0, "Shell": 1, "Face": 2, "Wire": 3, "Edge": 4}


def _pieces(shape):
    if shape.ShapeType in ("Compound", "CompSolid"):
        for child in shape.childShapes():
            yield from _pieces(child)
    else:
        yield shape


def pack(records):
    """One XDE shape prevents the writer making each solid into a sub-part."""
    import Part

    pieces = []
    for index, body in enumerate(records):
        for piece in _pieces(body["shape"]):
            if piece.ShapeType not in KINDS:
                raise ValueError("Unsupported type in a multi-body STEP part")
            pieces.append((KINDS[piece.ShapeType], index, piece))
    # OCCT writes a set of solids, followed by shells, loose faces and wires.
    # Preserve input order within each category. Staging checks each result.
    pieces.sort(key=lambda row: row[0])
    if not pieces:
        raise ValueError("Empty STEP part")
    order = [index for _, index, _ in pieces]
    shape = Part.makeCompound([item.copy() for _, _, item in pieces])
    return shape, dict(items=records, owners=order)


def description(body):
    if body and "owners" in body:
        return PREFIX + ",".join(str(i) for i in body["owners"])
    return ""


def owners(text):
    if not text.startswith(PREFIX):
        return None
    fields = text[len(PREFIX) :].split(",")
    if (
        not fields
        or len(fields) > 100000
        or any(not i.isascii() or not i.isdigit() or len(i) > 6 for i in fields)
    ):
        raise ValueError("Invalid body group in STEP part")
    indexes = list(map(int, fields))
    if max(indexes) >= len(fields) or len(set(indexes)) != max(indexes) + 1:
        raise ValueError("Invalid body index in STEP part")
    return indexes


def unpack(table, uid, shape, palette, warnings):
    """Return distinct bodies if the product maps cleanly to the XDE items."""
    import Part

    records = table.item_data.get(uid)
    order = table.item_order.get(uid)
    if not records or len(records) < 2:
        if order is not None:
            raise ValueError("Missing STEP body group items")
        return None
    if shape.ShapeType != "Compound" or len(parts := shape.childShapes()) != len(records):
        if order is not None:
            raise ValueError("STEP body group does not match the transferred items")
        warnings.append("Kept a compound together because STEP representation items are ambiguous.")
        return None
    if order is None:
        if table.own_profile:
            return None
        order = list(range(len(parts)))
    if len(order) != len(parts):
        raise ValueError("STEP body group size mismatch")
    names = {}
    grouped = defaultdict(list)
    shades = defaultdict(list)
    cursor = 0
    nfaces = sum(len(s.Faces) for s in parts)
    for n, (item, (name, styled)) in enumerate(zip(parts, records)):
        k = order[n]
        if not name.strip():
            name = table.products[uid][0] + " " + str(k + 1)
        if names.setdefault(k, name) != name:
            raise ValueError("Ambiguous body names in one STEP group")
        grouped[k].append(item)
        count = len(item.Faces)
        if count and styled:
            if len(palette) == 1:
                shades[k].append(tuple(palette[0][:3]))
            elif len(palette) == nfaces:
                shades[k].extend(tuple(c[:3]) for c in palette[cursor : cursor + count])
        cursor += count
    result = []
    for k in sorted(grouped):
        items = grouped[k]
        body = dict(name=names[k], shape=items[0] if len(items) == 1 else Part.makeCompound(items))
        if len(set(shades[k])) == 1:
            body["color"] = list(shades[k][0])
        elif shades[k]:
            warnings.append("Per-face colors cannot be represented as a single body color")
        result.append(body)
    return result


def local_shapes(table, uid, elements, colors, warnings):
    """Recover local XDE products split by representation type, without flattening links."""
    import Part

    sets = table.local_sets.get(uid)
    if not sets or len(sets) != len(elements) or any(o.TypeId != "Part::Feature" for o in elements):
        raise ValueError("Unresolved STEP component or unsupported local representation")
    pieces = []
    palette = []
    for keys, obj in zip(sets, elements):
        shape = obj.Shape.copy()
        group = [shape] if len(keys) == 1 else shape.childShapes()
        if len(group) != len(keys):
            raise ValueError("STEP representation body count changed during transfer")
        for key, s in zip(keys, group):
            if key in table.kinds["MANIFOLD_SOLID_BREP"] and len(s.Solids) != 1:
                raise ValueError("STEP solid geometry did not match its representation")
            if key in table.kinds["SHELL_BASED_SURFACE_MODEL"] and (s.Solids or not s.Faces):
                raise ValueError("STEP sheet geometry did not match its representation")
        pieces.extend(group)
        rgb = colors.get(obj.Name, [])
        if len(rgb) == 1:
            rgb = rgb * len(shape.Faces)
        palette.extend(rgb)
    if len(pieces) == 1:
        name = table.body_names.get(uid, table.products[uid][0])
        result = dict(name=name, shape=pieces[0])
        if palette and len(set(map(tuple, palette))) == 1 and uid in table.styled_bodies():
            result["color"] = list(palette[0][:3])
        return [result]
    records = unpack(table, uid, Part.makeCompound(pieces), palette, warnings)
    if records is None:
        # Single named feature with multiple disjoint bodies.
        if not table.own_profile or uid in table.item_order:
            raise ValueError("Cannot resolve the STEP part's local representation items")
        record = dict(
            name=table.body_names.get(uid, table.products[uid][0]), shape=Part.makeCompound(pieces)
        )
        return [record]
    return records
