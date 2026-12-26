"""Preserve the authored face coordinate frame when a module changes support.

Principal face names are absolute directions. An axial end called Top at the
publisher may face right or tilt in the receiver. Capture the face axes relative
to the primitive's base and require one plane with that normal at regeneration.
"""

from math import dist

from core.frames import Frame, add, sub, mul, dot, cross
from core.history import FRAME_KEYS, PLANES
from core.rigid import compose, relative, pose, unpack
from .schema import arguments


def capture_planes(state, entries, members):
    roles = {}
    for fid in members:
        args = arguments(entries[fid])
        for field in FRAME_KEYS:
            ref = args.get(field)
            if not isinstance(ref, str):
                continue
            parent, _, suffix = ref.partition(".")
            if (
                parent not in members
                or entries[parent]["op"] not in ("cylinder", "cone", "block")
                or not (suffix in PLANES or suffix.startswith(("Plane ", "ModulePlane")))
            ):
                continue
            if ref not in roles:
                frame = state.frames[arguments(entries[parent])["plane"]]
                local = relative(frame, state.frames[ref])
                roles[ref] = dict(
                    feature=parent,
                    ref=ref,
                    basis=pose(local),
                    suffix="ModulePlane" + str(len(roles) + 1),
                    targets=[],
                )
            roles[ref]["targets"].append(dict(feature=fid, field=field))
    return list(roles.values())


def check_planes(state, entries, pub):
    for spec in pub["planes"]:
        ref = spec["ref"]
        base = state.frames[arguments(entries[spec["feature"]])["plane"]]
        if ref not in state.frames or any(
            arguments(entries[p["feature"]]).get(p["field"]) != ref for p in spec["targets"]
        ):
            raise ValueError("Restore the original face reference of " + pub["name"])
        expected = unpack(spec["basis"])
        actual = relative(base, state.frames[ref])
        if (
            dist(expected.x, actual.x) > 1e-8
            or dist(expected.z, actual.z) > 1e-8
            or dist(cross(sub(actual.o, expected.o), expected.z), (0, 0, 0)) > 1e-6
        ):
            raise ValueError(
                pub["name"] + " · The published support changed orientation or alignment"
            )


def add_planes(built, rec, shape):
    import Part

    base = built.frames[rec["args"].get("plane", "ABS.XY")]
    for spec in rec["module_planes"]:
        f = compose(base, unpack(spec["basis"]))
        faces = [
            face
            for face in shape.Faces
            if isinstance(face.Surface, Part.Plane)
            and dot(tuple(face.normalAt(0, 0)), f.z) > 1 - 1e-12
        ]
        if len(faces) != 1:
            raise ValueError("Module support is missing or ambiguous. Repair the primitive.")
        distance = dot(sub(tuple(faces[0].CenterOfMass), f.o), f.z)
        key = rec["id"] + "." + spec["suffix"]
        built.frames[key] = Frame(add(f.o, mul(f.z, distance)), f.x, f.y, f.z)
