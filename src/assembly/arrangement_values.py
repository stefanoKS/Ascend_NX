"""Constraint-level capture policy for named assembly arrangements."""

from core.design import index
from core.rigid import unpack
from .kinematics.pose_review import difference
from .solver import KINDS
from .constraints.cylindrical import COORDINATES

SUPPRESSION = "Suppression"
VALUES = "Values"
SHARED = "Shared"
TYPES = set(KINDS) - {"Bond"}
OFFSETS = {
    "Align",
    "Distance",
    "Touch",
    "Planar",
    "Center",
    "Concentric",
    "Rigid",
    "Coincident",
    "Hinge",
    "Ball",
    "Auto Align",
}
ANGLES = {"Angle", "Rigid", "Lock rotation", "Slide", "Auto Align"}
DRIVES = {"Hinge": "angle", "Slide": "length"}


def modes(mate):
    if mate["kind"] in TYPES:
        return (SUPPRESSION, VALUES, SHARED)
    return (SUPPRESSION, SHARED)


def policies(part, record):
    """A shared constraint has no saved row and retains its current state."""
    rows = index(record["mates"]) if record is not None else {}
    return {
        m["id"]: (
            SUPPRESSION
            if record is None
            else SHARED
            if m["id"] not in rows
            else VALUES
            if "settings" in rows[m["id"]]
            else SUPPRESSION
        )
        for m in part["mates"]
    }


def fields(kind, lock):
    names = {"kind", "lock", "reverse"}
    if kind in OFFSETS:
        names.add("distance")
    if kind in ANGLES or lock:
        names.add("angle")
    if kind == "Angle":
        names.add("directed")
    return names


def settings(mate):
    """Copy expressions verbatim. Leave reference geometry and coupling rules live."""
    kind = mate["kind"]
    if kind not in TYPES:
        raise ValueError("Only suppression can be saved for " + mate["name"])
    out = dict(kind=kind, reverse=mate.get("reverse", False), lock=mate.get("lock", False))
    if kind == "Cylindrical":
        out.update({key: mate[key] for key in COORDINATES if key in mate})
    for key in fields(kind, out["lock"]) - out.keys():
        out[key] = (
            bool(mate.get("about"))
            if key == "directed"
            else mate.get(key, 90 if kind == "Perpendicular" and key == "angle" else 0)
        )
    if mate.get("motion", {}).get("kind") == "Driver":
        out["driver"] = mate["motion"]["value"]
    return out


def validate(data, q):
    if not isinstance(data, dict) or data.get("kind") not in TYPES:
        raise ValueError("Choose a supported constraint type")
    kind = data["kind"]
    names = fields(kind, data.get("lock"))
    if kind == "Cylindrical":
        if data.get("lock"):
            raise ValueError("Set the angle on the cylindrical joint")
        names.update(key for key in COORDINATES if key in data)
    if kind in DRIVES and "driver" in data:
        names.add("driver")
    if names != data.keys():
        raise ValueError("Unexpected saved constraint settings")
    for field in ("lock", "reverse", "directed"):
        if field in data and type(data[field]) is not bool:
            raise ValueError("Invalid saved constraint flag")
    if data.get("directed") and data["lock"]:
        raise ValueError("A directed angle cannot lock rotation")
    for field, units in (("distance", "length"), ("angle", "angle"), ("driver", DRIVES.get(kind))):
        if field in data:
            if type(data[field]) not in (int, float, str):
                raise ValueError("Invalid saved constraint expression")
            q.read(data[field], units)


def check(entry, mates, q):
    if len(index(entry["mates"])) != len(entry["mates"]):
        raise ValueError("Duplicate constraint in arrangement " + entry["name"])
    for item in entry["mates"]:
        if "settings" not in item:
            continue
        try:
            validate(item["settings"], q)
        except ValueError as exc:
            raise ValueError(
                entry["name"] + " · " + mates[item["id"]]["name"] + " · " + str(exc)
            ) from exc


def capture(part, prior, choices):
    current = policies(part, prior)
    if choices is not None:
        if not isinstance(choices, dict) or choices.keys() - current.keys():
            raise ValueError("Choose existing constraints in the work assembly")
        current.update(choices)
    rows = []
    for m in part["mates"]:
        mode = current[m["id"]]
        if mode not in modes(m):
            raise ValueError("Choose how to save " + m["name"])
        if mode == SHARED:
            continue
        item = dict(id=m["id"], suppressed=m.get("suppressed", False))
        if mode == VALUES:
            item["settings"] = settings(m)
        rows.append(item)
    return rows


def restore(mate, data):
    # A changed kind or missing driver needs a fresh decision. A restore never
    # replaces current geometry, drive limits or a downstream coupling.
    if mate["kind"] != data["kind"] or (
        "directed" in data and bool(mate.get("about")) != data["directed"]
    ):
        raise ValueError(
            mate["name"] + " changed type. Update the arrangement or skip saved values."
        )
    if mate["kind"] == "Cylindrical" and any(
        (key in mate) != (key in data) for key in COORDINATES
    ):
        raise ValueError(
            mate["name"] + " changed driving coordinates. Update the arrangement or skip saved values."
        )
    if "driver" in data and mate.get("motion", {}).get("kind") != "Driver":
        raise ValueError(
            mate["name"]
            + " needs its original driver. Update the arrangement or skip saved values."
        )
    for key in ("reverse", "lock", "distance", "angle"):
        if key in data:
            mate[key] = data[key]
    if "driver" in data:
        mate["motion"]["value"] = data["driver"]


def differences(record, solved):
    """Return the deviation of each changed active sibling from its saved pose."""
    out = {}
    for r in record["components"]:
        cid = r["id"]
        if cid in solved:
            delta = difference(unpack(r["pose"]), solved[cid])
            if delta:
                out[cid] = delta
    return out
