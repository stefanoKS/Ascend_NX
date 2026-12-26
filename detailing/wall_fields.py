"""Raw inputs for Draft Faces and Shell. Original single seeds remain valid."""

DEFAULTS = {
    "shell": dict(
        target="",
        face="Top",
        closed=False,
        thickness=2,
        outward=False,
        centered=False,
        join="Intersection",
        overrides=[],
    ),
    "draft": dict(
        target="",
        face="Right",
        all_walls=False,
        plane="ABS.XY",
        direction="",
        reference="Plane",
        edge_seed="",
        reverse=False,
        offset=0,
        angle=3,
        parting=False,
        symmetric=True,
        opposite_angle=3,
        overrides=[],
    ),
}
MAX_OVERRIDES = 64
