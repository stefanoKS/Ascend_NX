"""Editable plate, sheet and curve copies linked to two named dimensions."""

from core.model import Document


def index_set():
    d = Document()
    try:
        d.parameter("Station", "length", "90 mm")
        d.parameter("Twist", "angle", "35 deg")
        block = d.create("block", "Blank", x=-36, y=-16, z=0, length=72, width=32, height=8)
        plate = d.create(
            "hole",
            "Plate",
            target=block,
            plane=block + ".Top",
            centers=[[-23, 0], [23, 0]],
            diameter=10,
            through=True,
        )
        line = d.create("curve_line", "Edge", x=-32, y=28, z=0, x2=32, y2=28, z2=0)
        sheet = d.create(
            "extrude", "Fence", section=line, output="Sheet", direction="ABS.Z", end=18
        )
        arc = d.create("curve_arc", "Cam", plane="ABS.XY", x=48, y=0, radius=16, start=0, end=90)
        d.create(
            "move_body",
            "Index set",
            method="Distance and angle",
            target=plate,
            targets=[sheet, arc],
            copy=True,
            count=2,
            axis="ABS.X",
            distance="Station",
            angle="Twist",
        )
        d.host.clearUndos()
        d.saved = d.state()
        return d
    except Exception:
        d.close()
        raise
