"""View-only finishes shared by the VTK and software renderers."""
from dataclasses import dataclass
from math import cos, sin, radians, isfinite

# Tint, ambient, diffuse, specular and highlight exponent.
FINISHES={
    "Model colors":(None,.34,.75,.23,34),
    "Satin aluminum":((.74,.77,.80),.33,.63,.36,60),
    "Polished steel":((.48,.55,.61),.25,.56,.83,108),
    "Brass":((.86,.62,.26),.32,.66,.54,56),
    "Copper":((.83,.44,.30),.32,.60,.48,44),
    "Ivory polymer":((.87,.84,.76),.38,.71,.16,22),
    "Black rubber":((.12,.14,.16),.38,.55,.05,9),
    "Neutral clay":((.73,.71,.68),.35,.76,.01,8),
}


@dataclass(frozen=True)
class Lighting:
    finish: str="Model colors"
    direction: float=124
    elevation: float=48
    key: float=95
    fill: float=42

    def __post_init__(self):
        if self.finish not in FINISHES:
            raise ValueError("Choose a finish")
        for name,lo,hi in (("direction",-360,360),("elevation",0,90),("key",0,200),("fill",0,200)):
            value=getattr(self,name)
            if not isfinite(value) or not lo<=value<=hi:
                raise ValueError(f"Set {name} between {lo} and {hi}")

    @property
    def surface(self):
        return FINISHES[self.finish]

    def sources(self):
        a,b=radians(self.direction),radians(self.elevation)
        main=(cos(a)*cos(b),sin(a)*cos(b),sin(b))
        return ((main,self.key/100),((1,.35,.35),self.fill/100),((.45,-.92,.5),self.fill*(.37/42)))


DEFAULT=Lighting()


class StudioLighting(Lighting):
    """Softer key with a back light. Preserve user-set finish and light controls."""
    @property
    def surface(self):
        tint, ambient, diffuse, specular, power = super().surface
        return tint, ambient * .94, diffuse * .95, min(.96, specular * 1.25), power * .72

    def sources(self):
        main, _, _ = super().sources()
        return main, ((1, .2, .52), self.fill / 100), ((.12, -.9, -.55), self.fill / 64)


def for_view(view):
    settings = getattr(view, "lighting", DEFAULT)
    if getattr(view, "display_style", None) != "Studio":
        return settings
    return StudioLighting(settings.finish, settings.direction, settings.elevation,
                          settings.key, settings.fill)
