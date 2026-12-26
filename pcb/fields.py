"""Native board inputs. Imported point lists are local millimetres and degrees."""

DEFAULTS = dict(
    plane="ABS.XY",
    mode="Rectangle",
    section="",
    length="80 mm",
    width="50 mm",
    thickness="1.6 mm",
    x=0,
    y=0,
    offset=0,
    angle=0,
    owner="UNOWNED",
    outline=[],
    holes=[],
    components=[],
    keepouts=[],
    clearance=0,
    strict=True,
)
ROWS = {
    "holes": dict(
        x="5 mm", y="5 mm", diameter="3 mm", plating="NPTH", ref="BOARD", use="MTG", owner="UNOWNED"
    ),
    "components": dict(
        ref="U1",
        package="BOX",
        part="10x8",
        side="TOP",
        x="20 mm",
        y="20 mm",
        angle=0,
        offset=0,
        length="10 mm",
        width="8 mm",
        height="3 mm",
        status="PLACED",
    ),
    "keepouts": dict(
        side="BOTH",
        x="40 mm",
        y="20 mm",
        length="12 mm",
        width="8 mm",
        angle=0,
        height=0,
        owner="UNOWNED",
    ),
}
OWNERS = ("ECAD", "MCAD", "UNOWNED")
LENGTHS = {"length", "width", "thickness", "x", "y", "offset", "diameter", "height", "clearance"}
LIMITS = {"holes": 500, "components": 300, "keepouts": 64}
