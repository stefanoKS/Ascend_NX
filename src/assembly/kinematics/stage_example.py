"""A small lead screw stage to exercise shared definitions, datums, motion and hole editing."""

from core.frames import Frame, X, Y, Z
from core.model import Document
from core.organize import group, modify, rename
from direct.seeds import face_options
from assembly.actions import add_component, constrain, fix, mirror
from assembly.motion import drive


def _finish(d, name, items, rgb):
    d.commit(modify(d, items[-1], color=rgb))
    d.commit(group(d, name, items))
    d.make_work_part("")


def _foot(d):
    foot = d.commit(add_component(d, "Bed", new_name="Mounting plate", fixed=True))
    d.make_work_part(foot)
    blank = d.create("block", "Stock", x=-112, y=-46, z=0, length=224, width=92, height=10)
    drill = d.create(
        "hole",
        "Mounts",
        target=blank,
        plane=blank + ".Top",
        centers=[[x, y] for x in (-103, 103) for y in (-36, 36)],
        diameter="Fastener",
        style="Counterbore",
        head_diameter=12,
        head_depth=4,
    )
    _finish(d, "Drilled bed", [blank, drill], [0.21, 0.36, 0.51])


def _rider(d, moving):
    where = (0 if moving else -89, 0, 34)
    uid = d.commit(
        add_component(
            d,
            "Saddle" if moving else "Support L",
            new_name="Carriage" if moving else "Bearing block",
            frame=Frame(where),
            fixed=not moving,
        )
    )
    d.make_work_part(uid)
    half = 22 if moving else 8
    y = 39 if moving else 37
    bottom, top = (-16, 20) if moving else (-24, 15)
    # The horizontal direction of a YZ sketch is the work part's Y direction.
    shape = [dict(type="rectangle", x=-y, y=bottom, width=y * 2, height=top - bottom)]
    for x in (-25, 25):
        shape.append(
            dict(type="circle", x=x, y=0, diameter="RailDia + 0.35 mm" if moving else "RailDia")
        )
    shape.append(
        dict(type="circle", x=0, y=0, diameter="ScrewDia + 0.5 mm" if moving else "ScrewDia + 1 mm")
    )
    sk = d.create("sketch", "Bearing section", plane="ABS.YZ", elements=shape)
    pad = d.create("extrude", "Bored carrier", section=sk, start=-half, end=half)
    if moving:
        holes = d.create(
            "hole",
            "Tool pattern",
            target=pad,
            plane=pad + ".Top",
            centers=[[x, y] for x in (-14, 14) for y in (-25, 25)],
            diameter="Fastener",
            through=False,
            depth=8,
        )
        _finish(d, "Moving carrier", [sk, pad, holes], [0.04, 0.58, 0.57])
    else:
        holes = d.create(
            "hole",
            "Clamp seats",
            target=pad,
            plane=pad + ".Top",
            centers=[[0, -13], [0, 13]],
            diameter=6,
            through=False,
            depth=7,
        )
        _finish(d, "End clamp", [sk, pad, holes], [0.29, 0.49, 0.70])
    return uid


def _rods(d):
    shared = None
    for name, y in (("Front rail", -25), ("Rear rail", 25)):
        cid = d.commit(
            add_component(
                d,
                name,
                definition=shared,
                new_name="Guide rail",
                frame=Frame((0, y, 34), Y, Z, X),
                fixed=True,
            )
        )
        if not shared:
            d.make_work_part(cid)
            shared = d.target
            rail = d.create("cylinder", "Ground shaft", z=-99, diameter="RailDia", height=198)
            d.commit(modify(d, rail, color=[0.73, 0.80, 0.87]))
            d.make_work_part("")


def _screw(d):
    shaft = d.commit(
        add_component(d, "Drive", new_name="Lead screw", frame=Frame((0, 0, 34), Y, Z, X))
    )
    d.make_work_part(shaft)
    rod = d.create("cylinder", "Shaft", diameter="ScrewDia", z=-101, height=211)
    (wall,) = face_options(d.active.shapes[rod], "radial_dimension")
    helix = d.create(
        "thread",
        "Lead indication",
        face=wall[0],
        target=rod,
        representation="Symbolic",
        pitch="Pitch",
        start=21,
        length=160,
        thread_depth=1,
    )
    d.commit(modify(d, helix, color=[0.77, 0.57, 0.25]))
    profile = d.create(
        "sketch",
        "Handwheel section",
        plane="ABS.ZX",
        elements=[
            dict(
                type="polyline",
                closed=True,
                points=[
                    [110, 0],
                    [110, 10],
                    [112, 10],
                    [112, 20],
                    [114, 22],
                    [125, 22],
                    [127, 20],
                    [127, 0],
                ],
            )
        ],
    )
    grip = d.create("revolve", "Beveled wheel", section=profile, axis="ABS.Z")
    witness = d.create(
        "hole",
        "Turn indicator",
        target=grip,
        plane=grip + ".Top",
        x=15,
        y=0,
        diameter=6,
        through=False,
        depth=4,
    )
    d.commit(group(d, "Spindle", [rod, helix]))
    _finish(d, "Handwheel", [profile, grip, witness], [0.92, 0.47, 0.12])
    return shaft


def stage(turns=4.25):
    d = Document()
    try:
        d.commit(rename(d, "", "Linear stage"))
        d.parameter("Turns", "scalar", str(turns))
        for name, mm in (("Pitch", 6), ("RailDia", 12), ("ScrewDia", 10), ("Fastener", 6)):
            d.parameter(name, "length", f"{mm} mm")
        origin = d.add("csys", "Drive center", offset=[0, 0, 34])
        _foot(d)
        left = _rider(d, False)
        right = d.commit(mirror(d, left, "ABS.YZ", "Support R"))
        d.commit(fix(d, right))
        _rods(d)
        shaft = _screw(d)
        saddle = _rider(d, True)
        source = d.commit(
            constrain(d, "Hinge", shaft, local="ABS.Z", remote=origin + ".X", name="Handwheel")
        )
        slide = d.commit(
            constrain(d, "Slide", saddle, local="ABS.X", remote=origin + ".X", name="Saddle travel")
        )
        d.commit(drive(d, source, value="Turns * 360 deg"))
        d.commit(
            drive(
                d, slide, "Screw", source=source, pitch="Pitch", minimum="-58 mm", maximum="58 mm"
            )
        )
        d.host.clearUndos()
        d.saved = d.state()
        return d
    except Exception:
        d.close()
        raise
