"""Plan library and product placements in the active work part's local coordinates."""

import json
from math import dist

from core.design import component, index, valid_name
from core.display import work_layer
from core.frames import ABS, Frame, along
from core.rigid import compose, pose, relative

from assembly import actions
from . import insert
from .parts_library import member, sizes


def anchor(doc, key):
    """Resolve a named work reference or a picked point, round rim or flat face."""
    if key in doc.active.frames:
        return doc.active.frames[key]
    if key in doc.model.world:
        return relative(doc.model.world[doc.work], doc.model.world[key])
    sid, _, sub = key.partition(":")
    path, sep, fid = sid.rpartition("@")
    if not sep:
        path = doc.work
    if path not in doc.model.owners:
        raise ValueError("Choose an active occurrence")
    placed = relative(doc.model.world[doc.work], doc.model.world[path])
    state = doc.model.parts[doc.model.owners[path]]
    if fid in state.frames and not sub:
        return compose(placed, state.frames[fid])
    shape = state.shapes.get(fid)
    if shape is not None:
        import Part

        for label, items in (
            ("Face", shape.Faces),
            ("Vertex", shape.Vertexes),
            ("Edge", shape.Edges),
        ):
            number = sub.removeprefix(label)
            if number == sub or not number.isdecimal() or not 1 <= int(number) <= len(items):
                continue
            item = items[int(number) - 1]
            if label == "Vertex":
                return compose(placed, Frame(tuple(item.Point)))
            if label == "Face" and isinstance(item.Surface, Part.Plane):
                return compose(placed, along(tuple(item.CenterOfMass), tuple(item.normalAt(0, 0))))
            if label == "Edge" and isinstance(item.Curve, Part.Circle):
                return compose(placed, along(tuple(item.Curve.Location), tuple(item.Curve.Axis)))
    raise ValueError("Choose a CSYS, datum, component, flat face, circular edge or vertex")


def locate(doc, key="ABS", offsets=(0, 0, 0), angles=(0, 0, 0), flip=False):
    q = doc.result.quantities
    frame = anchor(doc, key)
    if flip:
        frame = frame.reversed()
    return frame.offset(
        tuple(q.read(v, "length") for v in offsets), tuple(q.read(v, "angle") for v in angles)
    )


def positions(doc, frame=ABS, quantity=1, pitch="40 mm", axis="X"):
    q = doc.result.quantities
    count = q.read(quantity, None)
    if not count.is_integer() or not 1 <= count <= 1000:
        raise ValueError("Enter a whole quantity from 1 to 1000")
    if axis not in ("X", "Y", "Z"):
        raise ValueError("Choose a local row direction")
    step = q.read(pitch, "length") if count > 1 else 0
    if count > 1 and abs(step) < 1e-6:
        raise ValueError("Choose a non-zero pitch for multiple placements")
    if not isinstance(frame, Frame):
        raise ValueError("Select an insertion frame")
    return [
        frame.offset(tuple(i * step if a == axis else 0 for a in "XYZ"), (0, 0, 0))
        for i in range(int(count))
    ]


def _place(doc, graph, pid, frames, name, fixed, source_change=None):
    label = valid_name(name.strip() or graph[pid]["name"])
    siblings = graph[doc.target]["components"]
    staged = index(siblings)[source_change.uid] if source_change else None
    used = {c["name"] for c in siblings if c is not staged}
    layer = work_layer(graph)
    ids = []
    n = 1
    for frame in frames:
        while True:
            suffix = "" if n == 1 else f" ({n})"
            candidate = label[: 100 - len(suffix)] + suffix
            n += 1
            if candidate not in used:
                break
        used.add(candidate)
        if staged is not None and not ids:
            c = staged
            c["name"] = candidate
        else:
            c = component(pid, candidate, frame, fixed=fixed)
            siblings.append(c)
        if layer != 1:
            c["layer"] = layer
        ids.append(c["id"])
    if source_change:
        return doc.plan_design(
            graph, ids[0], json.loads(source_change.data), json.loads(source_change.parameters)
        )
    return doc.plan_design(graph, ids[0])


def place(doc, *, kind="", forms=None, definition="", source=None, name="", fixed=False, **layout):
    """Insert a sized part, reuse an existing definition or embed one staged product.

    A whole row is a single preview and undo transaction. Repeated root occurrences
    reuse the complete product graph, including any repeated descendants.
    """
    if sum((bool(kind), bool(definition), source is not None)) != 1:
        raise ValueError("Choose one part, family or saved product")
    frames = positions(doc, **layout)
    graph = doc.design
    staged = None
    if source is not None:
        staged = insert.insert(doc, source, name, frames[0], fixed)
        graph = json.loads(staged.design)
        definition = index(graph[doc.target]["components"])[staged.uid]["definition"]
    elif kind:
        definition = member(graph, kind, sizes(doc.result.quantities, kind, forms))
    elif definition not in graph:
        raise ValueError("Choose an existing project part")
    return _place(doc, graph, definition, frames, name, fixed, staged)


def substitute(doc, cid, definition):
    """Replace one provisional occurrence without permitting a solver-induced move."""
    graph = doc.design
    original = actions.occurrence(doc, graph, cid)
    if not graph[original["definition"]].get("family", {}).get("provisional"):
        raise ValueError("Choose a placeholder in the active work part")
    if definition not in graph or graph[definition].get("family", {}).get("provisional"):
        raise ValueError("Choose a finished project part")
    if cid not in doc.active.poses:
        raise ValueError("Unsuppress the placeholder before replacing it")
    planned = actions.replace(doc, cid, definition)
    before = doc.active.poses[cid]
    after = planned.model.parts[doc.target].poses[cid]
    if any(dist(a, b) > 1e-7 for a, b in zip(pose(before), pose(after))):
        raise ValueError(
            "The new references move the part. Use Replace Component to review its constraints."
        )
    return planned
