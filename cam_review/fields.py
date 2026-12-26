"""Stock coordinates, dimensions and finite review limits."""

MARGINS = ("xmin", "xmax", "ymin", "ymax", "zmin", "zmax")
SIDES = ("+Z", "-Z", "+X", "-X", "+Y", "-Y")
MODES = ("Slices", "Volumes", "Compare")
MAX_STAGES = 12
MAX_FIXTURES = 8
DEFAULTS = dict(
    source="",
    frame="ABS",
    turn=0,
    stock="Box",
    tool="",
    strategy="Slices",
    side="+Z",
    count=4,
    tools=[],
    targets=[],
    stop=-1,
    **{k: "2 mm" for k in MARGINS},
)
KINDS = {**{k: "length" for k in MARGINS}, "turn": "angle", "count": "scalar"}
