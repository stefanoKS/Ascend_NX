"""User-defined dimensions. No fastener series or material assumptions."""

CHOICES = {
    "hand": ("Right", "Left"),
    "representation": ("Modeled", "Symbolic"),
}
_THREAD = dict(
    start=0,
    length=6,
    pitch=1.5,
    thread_depth=0.55,
    hand="Right",
    runout=0,
    representation="Modeled",
)
DEFAULTS = {
    "thread": dict(target="", face="", reverse=False, **_THREAD),
    "threaded_hole": dict(
        target="",
        plane="ABS.XY",
        x=10,
        y=10,
        diameter=8,
        clearance=0,
        through=True,
        depth=10,
        reverse=False,
        **_THREAD,
    ),
    "face_blend": dict(target="", face=["Top", "Right"], radius=2),
    "draft_body": dict(target="", face=[], plane="ABS.XY", angle=3, opposite_angle=3),
}
