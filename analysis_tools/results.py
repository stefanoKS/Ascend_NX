"""Measurements use mm, degrees and grams. Graphics share the same root frame."""

from dataclasses import dataclass, field
from core.units import UNITS

BLUE = "#0b689f"
TEAL = "#007b69"
PINK = "#bd3d65"
AMBER = "#c36200"
VIOLET = "#7749b2"


@dataclass
class Result:
    values: dict = field(default_factory=dict)
    units: dict = field(default_factory=dict)
    paths: list = field(default_factory=list)
    markers: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    reflection: tuple | None = None

    def put(self, key, value, unit=""):
        self.values[key] = value
        self.units[key] = unit

    def line(self, points, color=TEAL):
        self.paths.append(([tuple(map(float, p)) for p in points], color))

    def mark(self, point, name, color=TEAL):
        self.markers.append((tuple(map(float, point)), name, color))

    def trace(self, shape, color=TEAL):
        # These disposable polylines are for highlighting only.
        for edge in shape.Edges:
            if len(self.paths) >= 2500:
                self.notes.append("Display limited to the first 2,500 edges.")
                break
            if edge.Length > 1e-9:
                self.line(
                    edge.discretize(Number=72 if edge.Curve.TypeId != "Part::GeomLine" else 2),
                    color,
                )

    def rows(self, units="mm"):
        factor = UNITS[units][0]
        for key, v in self.values.items():
            native = self.units[key]
            scale = {
                "mm": factor,
                "mm²": factor**2,
                "mm³": factor**3,
                "g·mm²": factor**2,
                "1/mm": 1 / factor,
            }.get(native, 1)
            suffix = native.replace("mm", units)

            def fmt(x):
                if isinstance(x, str):
                    return x
                return f"{0 if abs(x / scale) < 1e-12 else x / scale:,.9g}"

            text = "  ·  ".join(map(fmt, v)) if isinstance(v, (tuple, list)) else fmt(v)
            yield key, text + (" " + suffix if suffix else "")
