"""Associative face growth and closed region strings for Thicken."""

from math import isclose
import json

import Part
from FreeCAD import Vector

from core.cad_values import center_of_mass
from core.geometry_datums import edge_by_token, face_by_token, face_token
from core.selection_rules import resolve
from modeling.curves import wire
from modeling.sections import TOL


RULES = ("Faces", "Adjacent faces", "Tangent faces", "Connected faces")


def support(shape, token):
    """Use a checked geometric witness when several patches share one support."""
    if not token.startswith("Patch "):
        return face_by_token(shape, token)
    try:
        name, area, center = json.loads(token[6:])
        if (not isinstance(name, str) or type(area) not in (float, int)
                or not isinstance(center, list) or len(center) != 3
                or not all(type(c) in (float, int) for c in center)):
            raise ValueError
    except (ValueError, TypeError) as exc:
        raise ValueError("Invalid patch reference. Reselect the face") from exc
    center = Vector(*center)
    matches = [f for f in shape.Faces if type(f.Surface).__name__ == name
               and isclose(f.Area, area, abs_tol=TOL, rel_tol=1e-10)
               and (center_of_mass(f) - center).Length <= TOL]
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous sheet patch. Reselect the face")
    return matches[0]


def token_for(shape, name):
    if (not isinstance(name, str) or not name.startswith("Face") or not name[4:].isdecimal()
            or not 1 <= int(name[4:]) <= len(shape.Faces)):
        raise ValueError("Pick a current face")
    try:
        return face_token(shape, name)
    except ValueError:
        face = shape.Faces[int(name[4:]) - 1]
        data = [type(face.Surface).__name__, face.Area, tuple(center_of_mass(face))]
        token = "Patch " + json.dumps(data, separators=(",", ":"))
        if not support(shape, token).isSame(face):
            raise ValueError("Select an unambiguous face")
        return token


def expand(shape, token, rule, angle=None):
    if rule not in RULES:
        raise ValueError("Choose a Thicken face rule")
    if not token:
        if rule != "Faces":
            raise ValueError("Choose a face seed before growing a selection")
        if shape.Solids:
            raise ValueError("Select individual faces on a solid, or choose a sheet")
        return list(range(1, len(shape.Faces) + 1))
    seed = support(shape, token)
    numbers = [i for i, face in enumerate(shape.Faces, 1) if face.isSame(seed)]
    if len(numbers) != 1:
        raise ValueError("Reselect a unique source face")
    if rule == "Faces":
        return numbers
    names = resolve(shape, rule, f"Face{numbers[0]}",
                    angle_rad=angle if rule == "Tangent faces" else None).faces
    return [int(name[4:]) for name in names]


def selection(args, q, shapes):
    """Return (slot, owner, face number for display, face), recalculated on every rebuild."""
    from .thicken import sources

    refs = sources(args)
    rules = args.get("face_rules", ["Faces"] * len(refs))
    if not isinstance(rules, (list, tuple)) or len(rules) != len(refs):
        raise ValueError("Match each source with one face rule")
    angle = q.read(args.get("angle", "0.5 deg"), "angle") if "Tangent faces" in rules else None
    found, seen = [], set()
    for i, ((uid, token), rule) in enumerate(zip(refs, rules)):
        shape = shapes.get(uid)
        if not shape or not shape.Faces or not isinstance(token, str):
            raise ValueError("Select a sheet or a supported face")
        faces = shape.Faces
        for number in expand(shape, token, rule, angle):
            if (uid, number) in seen:
                raise ValueError("A source face was selected more than once")
            seen.add((uid, number))
            found.append((i, uid, number, faces[number-1]))
    return found


def chain_shape(items, shapes):
    """One closed, unbranched loop, built solely from current exact edges."""
    if not isinstance(items, (list, tuple)) or not 1 <= len(items) <= 256:
        raise ValueError("Choose one to 256 members for a region chain")
    edges = []
    for item in items:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            raise ValueError("Reselect the members of the region chain")
        uid, key = item
        shape = shapes.get(uid)
        if not shape or not shape.Edges or not isinstance(key, str):
            raise ValueError("Missing region chain member")
        if not key and shape.Faces:
            raise ValueError("Pick an explicit boundary edge on the body")
        for edge in [edge_by_token(shape, key)] if key else shape.Edges:
            if len(edges) >= 512:
                raise ValueError("Limit a region chain to 512 edges")
            if any(edge.isSame(prior) for prior in edges):
                raise ValueError("A boundary edge occurs twice")
            edges.append(edge)
    loop = wire(Part.makeCompound(edges), "Region boundary")
    if not loop.isClosed() or len(loop.Edges) != len(edges):
        raise ValueError("Close the region boundary without branches or repeated edges")
    loop.check(True)
    return loop


def encode_chains(strings):
    """Use the same owner slots for a staged boundary edit and its saved result."""
    owners, chains = [], []
    for members in strings:
        chain = []
        for owner, token in members:
            if owner not in owners:
                owners.append(owner)
            chain.append([owners.index(owner), token])
        chains.append(chain)
    return owners, chains


def boundary_refs(args):
    """Expand owner slots, preserving the historical one-feature-per-loop encoding."""
    owners = args.get("targets", [])
    if (not isinstance(owners, (list, tuple)) or not all(isinstance(k, str) for k in owners)
            or len(set(owners)) != len(owners)):
        raise ValueError("Assign each boundary source once")
    if "boundary_chains" not in args:
        return [((uid, ""),) for uid in owners]
    rows = args["boundary_chains"]
    if not isinstance(rows, (tuple, list)) or not 1 <= len(rows) <= 128:
        raise ValueError("Select one to 128 boundaries")
    chains, seen = [], set()
    for row in rows:
        if not isinstance(row, (tuple, list)) or not 1 <= len(row) <= 256:
            raise ValueError("Missing region chain members")
        members = []
        for item in row:
            if not isinstance(item, (tuple, list)) or len(item) != 2:
                raise ValueError("Missing region boundary reference")
            slot, token = item
            if type(slot) is not int or not 0 <= slot < len(owners) or not isinstance(token, str):
                raise ValueError("Missing region boundary source")
            if (slot, token) in seen:
                raise ValueError("Each boundary member can have only one treatment")
            seen.add((slot, token))
            members.append((owners[slot], token))
        chains.append(tuple(members))
    if {i for i, _ in seen} != set(range(len(owners))):
        raise ValueError("Remove unused region boundary sources")
    return chains
