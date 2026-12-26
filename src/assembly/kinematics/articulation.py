"""Disposable assembly articulation and expression studies in the current design."""

from dataclasses import dataclass
from math import atan2, radians, isclose
from types import SimpleNamespace

from core.design import index
from core.frames import dot, sub
from core.library_graph import _tokens
from core.rigid import compose, relative
from core.units import LITERAL, UNITS, checked, value_text
from assembly import motion
from assembly.solver import constraints


@dataclass(frozen=True)
class Input:
    key: str
    label: str
    name: str
    kind: str
    value: float
    formula: object
    joint: bool = False
    new_drive: bool = False

    @property
    def writable(self):
        return self.new_drive or LITERAL.fullmatch(str(self.formula)) is not None

    def show(self, value, units, *, full=False):
        if not full:
            return value_text((value, None if self.kind == "scalar" else self.kind), units)
        match = LITERAL.fullmatch(str(self.formula))
        unit = (match and match[2]) or {"angle": "deg", "length": units, "scalar": ""}[self.kind]
        factor = UNITS["deg" if unit == "°" else unit][0] if unit else 1
        return f"{checked(value) / factor:.15g} {unit}".strip()

    def proposal(self, doc, value):
        """Evaluate a single exact pose against the unchanged document.

        The caller may commit a literal only. Never turn an expression-driven
        joint into a constant just to preserve a preview.
        """
        current = isclose(value, self.value, rel_tol=1e-15, abs_tol=1e-15)
        text = (
            self.formula
            if current and not self.new_drive
            else self.show(value, doc.units, full=True)
        )
        if not self.joint:
            return doc.prepare_parameter(self.name, self.kind, text)
        part = doc.design[doc.target]
        joint = index(part["mates"])[self.name]
        ref = joint.get("motion", {})
        if ref.get("kind", "Driver") != "Driver":
            raise ValueError("Choose the source of this coupled joint")
        return motion.drive(
            doc, self.name, value=text, minimum=ref.get("minimum"), maximum=ref.get("maximum")
        )

    def span(self, doc):
        """Suggest a short study from the current position. Keep user limits."""
        a = self.value
        if self.kind == "angle":
            b = a + radians(60)
        elif self.kind == "length":
            b = a * 1.25 if a else 10.0
        else:
            b = -a if a else 1.0
        if self.joint:
            data = index(doc.design[doc.target]["mates"])[self.name].get("motion", {})
            q = doc.result.quantities
            if "maximum" in data:
                b = q.read(data["maximum"], self.kind)
            if isclose(b, a) and "minimum" in data:
                b = q.read(data["minimum"], self.kind)
        return tuple(self.show(x, doc.units, full=True) for x in (a, b))


def _free_value(doc, part, components, m):
    cid = m["moving"]
    (row,) = constraints(
        part, doc.active, doc.model.parts, doc.result.quantities, cid, components, [m]
    )
    kind, local, remote, *_ = row
    placed = compose(doc.active.poses[cid], local)
    if kind == "Hinge":
        return atan2(dot(placed.x, remote.y), dot(placed.x, remote.x))
    return dot(sub(placed.o, remote.o), remote.z)


class Study:
    """Gather live driver choices, their writable inputs and the selected Work Part."""

    def __init__(self, doc):
        self.doc = doc
        self.epoch = doc.owner, doc.revision, doc.work
        self.inputs = {}
        self.drivers = {}
        part = doc.design[doc.target]
        components = index(part["components"])
        self.mates = mates = index(part["mates"])
        variables = doc.meta["parameters"]
        constants = {
            n: Input("P/" + n, "Expression · " + n, n, k, doc.result.quantities.resolve(n)[0], f)
            for n, (k, f) in variables.items()
            if LITERAL.fullmatch(str(f))
        }

        def add_parents(formula, seen):
            for key in _tokens(formula):
                if key not in variables or key in seen:
                    continue
                seen.add(key)
                if key in constants:
                    yield constants[key]
                else:
                    yield from add_parents(variables[key][1], seen)

        free = []
        for mid, m in mates.items():
            mode = m.get("motion", {}).get("kind")
            kind = m["kind"]
            cid = m["moving"]
            if (
                kind not in motion.UNITS
                or m.get("suppressed")
                or cid not in doc.active.poses
                or (kind == "Hinge" and m.get("lock"))
                or mode not in ("Driver", None)
            ):
                continue
            label = components[cid]["name"] + " · " + m["name"]
            if mode is None:
                if doc.active.freedom.get(cid, 0) == 0:
                    continue
                now = _free_value(doc, part, components, m)
                option = Input(
                    "J/" + mid, label + " · Free", mid, motion.UNITS[kind], now, None, True, True
                )
                free.append(option)
                self.drivers[mid] = option.key
            else:
                formula = m["motion"]["value"]
                now = doc.active.motion_values[mid]
                option = Input("J/" + mid, label, mid, motion.UNITS[kind], now, formula, True)
                parents = list(add_parents(formula, set()))
                for item in parents + [option]:
                    self.inputs[item.key] = item
                self.drivers[mid] = parents[0].key if parents else option.key
        for opt in free + list(constants.values()):
            self.inputs[opt.key] = opt

    def selected(self, uid):
        path = uid.partition("@")[0]
        if self.doc.work and path.startswith(self.doc.work + "/"):
            path = path[len(self.doc.work) + 1 :]
        key = path.partition("/")[0]
        if key not in self.mates:
            candidates = [
                mid
                for mid, m in self.mates.items()
                if m["moving"] == key and not m.get("suppressed") and m["kind"] in motion.UNITS
            ]
            if len(candidates) != 1:
                return None
            key = candidates[0]
        seen = set()
        while key in self.mates and key not in seen:
            seen.add(key)
            if key in self.drivers:
                return self.drivers[key]
            key = self.mates[key].get("motion", {}).get("source")
        return None

    def validate(self):
        d = self.doc
        if self.epoch != (d.owner, d.revision, d.work):
            raise ValueError("The assembly changed. Reopen Play Motion.")

    def sample(self, key, start, end, steps, frame, *, check_overlap=False):
        self.validate()
        if key not in self.inputs:
            raise ValueError("Choose a hinge, a slide or a constant expression")
        if type(steps) is not int or steps < 1 or steps > 10000:
            raise ValueError("Use 1 to 10,000 intervals")
        if type(frame) is not int or not 0 <= frame <= steps:
            raise ValueError("Select a step within the study")
        src = self.inputs[key]
        q = self.doc.result.quantities
        a, b = q.read(start, src.kind), q.read(end, src.kind)
        value = a if frame == 0 else b if frame == steps else checked(a + (b - a) * (frame / steps))
        change = src.proposal(self.doc, value)
        if check_overlap:
            from core.inspect_design import interference

            for first, second, relation, _, volume in interference(
                SimpleNamespace(model=change.model)
            ):
                if relation == "Overlap":
                    raise ValueError(f"Overlap · {first} and {second} · {volume:.6g} mm³")
        return value, change

    def position(self, change, path, point):
        """An occurrence-local material point in the displayed Work Part frame."""
        self.validate()
        model = change.model
        if path not in model.world or not path:
            raise ValueError("Select a component to trace")
        if len(point) != 3:
            raise ValueError("Specify local X, Y and Z for the trace")
        frame = relative(
            model.world[self.doc.work], motion.display_frame(model, self.doc.work, path)
        )
        return frame.point(tuple(change.result.quantities.read(x, "length") for x in point))
