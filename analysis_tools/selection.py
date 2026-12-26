"""Resolve transient picks into private exact shapes at their displayed placement."""

from dataclasses import dataclass, field
import re

import Part

from core.model import placement


@dataclass
class Pick:
    uid: str
    label: str
    shape: object
    densities: list = field(default_factory=list)


def placed(shape, frame):
    result = shape.copy()
    result.Placement = placement(frame).multiply(result.Placement)
    return result


def density(doc, record):
    value = doc.result.quantities.read(record.get("density", 7.85), None)
    if value <= 0:
        raise ValueError("Assign a positive density in Properties.")
    return value


def occurrence(doc, path, solids_only=False):
    """Roll up leaves and local outputs once per unsuppressed occurrence, even when hidden."""
    model = doc.model
    if path not in model.world:
        raise ValueError("Choose an active component.")
    objects = []
    densities = []
    for key in model.paths(path):
        built = model.at(key)
        for fid, r in built.outputs.items():
            source = built.shapes[fid]
            if r.get("construction") or not (source.Solids if solids_only else source.Faces):
                continue
            obj = placed(source, model.world[key])
            objects.append(obj)
            densities.extend([density(doc, r)] * len(obj.Solids))
    if not objects:
        raise ValueError("No eligible geometry in this component.")
    shape = objects[0] if len(objects) == 1 else Part.makeCompound(objects)
    return Pick(path, model.label(path), shape, densities)


def resolve(doc, uid):
    """The viewport shortens active-work picks to fid. Root context uses @fid."""
    model = doc.model
    if not uid:
        raise ValueError("Select geometry.")
    if uid in model.occurrences:
        return occurrence(doc, uid)
    sid, colon, sub = uid.partition(":")
    path, sep, fid = sid.partition("@")
    if not sep:
        path, fid = doc.work, sid
    if path not in model.owners:
        raise ValueError("The selected occurrence is no longer active.")
    owner = model.owners[path]
    built = model.at(path)
    if fid not in built.shapes:
        raise ValueError("Select a body, face, edge, curve or occurrence.")
    record = built.outputs.get(fid)
    if record is None:
        # A consumed feature in the part tree is an explicit earlier revision.
        record = next(r for r in doc.design[owner]["features"] if r["id"] == fid)
    obj = placed(built.shapes[fid], model.world[path])
    name = model.label(path) + " / " + record["name"]
    if colon:
        match = re.fullmatch(r"(Face|Edge|Vertex)([1-9][0-9]{0,8})", sub)
        if not match:
            raise ValueError("Invalid geometry selection.")
        kind, number = match.groups()
        options = getattr(obj, {"Face": "Faces", "Edge": "Edges", "Vertex": "Vertexes"}[kind])
        if int(number) > len(options):
            raise ValueError("Reselect the missing " + kind.lower() + ".")
        obj = options[int(number) - 1]
        name += " / " + sub
    return Pick(uid, name, obj, [density(doc, record)] * len(obj.Solids))
