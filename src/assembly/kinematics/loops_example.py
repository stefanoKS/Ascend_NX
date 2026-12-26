"""Editable four-bar demonstration with shared arms and four recessed pivot pins."""

from core.frames import ABS, Frame
from core.model import Document
from core.organize import modify, rename

from assembly.actions import add_component, constrain
from assembly.motion import drive


def _link(doc, name, pitch, frame, color, fixed=False):
    cid = doc.commit(add_component(doc, name, new_name=name, frame=frame, fixed=fixed))
    doc.make_work_part(cid)
    end = doc.add(
        "csys", "Far pivot", mode="directions", origin=(pitch, 0, 0), x=(1, 0, 0), xy=(0, 1, 0)
    )
    profile = doc.create(
        "sketch",
        "Rounded blank",
        plane="ABS.XY",
        elements=[
            dict(type="slot", x=0, y=0, x2=pitch, y2=0, width="LinkWidth"),
            dict(type="circle", x=0, y=0, diameter="PinDiameter + 0.2 mm"),
            dict(type="circle", x=pitch, y=0, diameter="PinDiameter + 0.2 mm"),
        ],
    )
    solid = doc.create("extrude", "Bored link", section=profile, end="Thickness")
    doc.commit(modify(doc, solid, color=color))
    doc.make_work_part("")
    return cid, end + ".Z"


def _pivot_pins(doc, locations):
    family = None
    for name, support, axis in locations:
        pin = doc.commit(add_component(doc, name, family, new_name="Pivot pin"))
        if not family:
            doc.make_work_part(pin)
            family = doc.target
            section = doc.create(
                "sketch",
                "Pin profile",
                plane="ABS.ZX",
                elements=[
                    dict(
                        type="polyline",
                        closed=True,
                        points=[
                            [0, 0],
                            [0, "0.42 * PinDiameter"],
                            ["0.1 * Thickness", "PinDiameter / 2"],
                            ["1.9 * Thickness", "PinDiameter / 2"],
                            ["2 * Thickness", "0.42 * PinDiameter"],
                            ["2 * Thickness", "PinDiameter / 5"],
                            ["1.8 * Thickness", "PinDiameter / 5"],
                            ["1.8 * Thickness", 0],
                        ],
                    )
                ],
            )
            solid = doc.create("revolve", "Turned pin", section=section, axis="ABS.Z")
            doc.commit(modify(doc, solid, color=[0.89, 0.78, 0.49]))
            doc.make_work_part("")
        doc.commit(constrain(doc, "Rigid", pin, support, "ABS.Z", axis, name="Locate " + name))


def four_bar(angle=40):
    """Return a clean native document. Edit InputAngle, or remove the drive to drag."""
    d = Document()
    try:
        d.commit(rename(d, "", "Four-bar linkage"))
        d.parameter("InputAngle", "angle", angle)
        for name, mm in (
            ("Span", 110),
            ("ArmLength", 60),
            ("LinkWidth", 22),
            ("Thickness", 5),
            ("PinDiameter", 10),
        ):
            d.parameter(name, "length", f"{mm} mm")
        read = d.result.quantities.read
        span, length, t = (read(key, "length") for key in ("Span", "ArmLength", "Thickness"))
        rotation = (0, 0, read("InputAngle", "angle"))
        arm = ABS.offset((0, 0, t), rotation)
        ground, right = _link(d, "Base", "Span", ABS, [0.24, 0.43, 0.65], fixed=True)
        crank, top = _link(d, "Crank", "ArmLength", arm, [0.91, 0.46, 0.20])
        rocker = d.commit(
            add_component(
                d, "Rocker", d.model.owners[crank], frame=ABS.offset((span, 0, t), rotation)
            )
        )
        bar, far = _link(d, "Coupler", "Span", Frame(arm.point((length, 0, t))), [0.10, 0.64, 0.61])
        _pivot_pins(
            d,
            [
                ("Left base pin", ground, "ABS.Z"),
                ("Right base pin", ground, right),
                ("Left upper pin", crank, top),
                ("Right upper pin", rocker, top),
            ],
        )
        first = d.commit(constrain(d, "Hinge", crank, ground, name="Input", distance="Thickness"))
        d.commit(
            constrain(d, "Hinge", bar, crank, "ABS.Z", top, name="Left pivot", distance="Thickness")
        )
        d.commit(
            constrain(d, "Hinge", rocker, bar, top, far, name="Right pivot", distance="-Thickness")
        )
        d.commit(
            constrain(
                d, "Hinge", ground, rocker, right, "ABS.Z", name="Closure", distance="-Thickness"
            )
        )
        d.commit(drive(d, first, value="InputAngle"))
        d.host.clearUndos()
        d.saved = d.state()
        return d
    except Exception:
        d.close()
        raise
