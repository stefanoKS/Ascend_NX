"""Stable feature inputs. Percent shrinkage and scale are dimensionless."""

CORE_OUTPUTS = (
    "Pair",
    "Core",
    "Cavity",
    "Parting surface",
    "Parting lines",
    "Shutoffs",
    "Compensated part",
)
STRIP_OUTPUTS = (
    "Progressive strip",
    "Skeleton",
    "Blanks",
    "Stock",
    "Die block",
    "Punches",
    "Strip and tools",
)
DIE_OUTPUTS = ("Die block", "Punches", "Strip and tools")
DEFAULTS = {
    "mold_split": dict(
        target="",
        plane="ABS.XY",
        reverse=False,
        keep_original=False,
        output="Pair",
        compensation="Shrinkage",
        shrinkage=0,
        factor=1,
        origin="",
        centered=True,
        offset=0,
        end_margin="10 mm",
        side_margin="10 mm",
        core_stock="10 mm",
        cavity_stock="10 mm",
        opening="8 mm",
        pins="Split",
    ),
    "strip_layout": dict(
        target="",
        plane="ABS.XY",
        reverse=False,
        keep_original=False,
        output="Progressive strip",
        thickness="1.5 mm",
        angle=0,
        rows=1,
        stations=4,
        automatic_pitch=True,
        pitch="50 mm",
        web="2 mm",
        carrier="5 mm",
        alternate=False,
        pierce=1,
        blank_last=True,
        blank=4,
        pilots="None",
        pilot_diameter="2 mm",
        clearance="0.05 mm",
        depth="12 mm",
        height="14 mm",
        opening="6 mm",
    ),
}
SCALARS = {"shrinkage", "factor", "stations", "rows", "pierce", "blank"}
FIELDS = {
    field: ("scalar" if field in SCALARS else "angle" if field == "angle" else "length")
    for field in (
        *SCALARS,
        "offset",
        "end_margin",
        "side_margin",
        "core_stock",
        "cavity_stock",
        "opening",
        "thickness",
        "angle",
        "pitch",
        "web",
        "carrier",
        "pilot_diameter",
        "clearance",
        "depth",
        "height",
    )
}
