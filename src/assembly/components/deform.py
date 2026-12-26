"""Occurrence-local dimensions. The nominal definition remains the Work Part.

Each parent caches regenerated members by component ID, outside the persistent
graph. Equal installations share one body and one STEP product. Different sizes
share the nominal part number in native projects but need distinct STEP BReps.
"""

from copy import deepcopy

from core.design import DEFAULT_COLOR, Definition
from core.frames import ABS, Frame


def occurrence_state(model, path):
    owner = model.owners[path]
    if path:
        parent, _, cid = path.rpartition("/")
        definition = model.parts[model.owners[parent]]
        return getattr(definition, "installed", {}).get(cid, model.parts[owner])
    return model.parts[owner]


def component_state(parent, parts, c):
    return getattr(parent, "installed", {}).get(c["id"], parts[c["definition"]])


def _spring_frames(part, state, length):
    key = part["spring"]["roles"]["result"]
    if key not in state.shapes:
        raise ValueError("Restore the spring seating feature")
    state.frames[key + ".LowerSeat"] = ABS.reversed()
    state.frames[key + ".UpperSeat"] = Frame((0, 0, length))
    state.frames[key + ".Axis"] = ABS


def prepare_occurrences(p, result, parts, design, q, previous):
    result.installed = {}
    cached = {}
    verified = set()
    for c in p["components"]:
        pid = c["definition"]
        if pid not in verified and design[pid].get("spring"):
            from .deform_parts import check_master

            check_master(design[pid], q)
            _spring_frames(
                design[pid], parts[pid], q.read(design[pid]["spring"]["forms"]["length"], "length")
            )
            verified.add(pid)

    def apply(c, spec):
        pid = c["definition"]
        try:
            value = q.read(spec["value"], "length")
            if value <= 0:
                raise ValueError("Enter a positive installed length")
            feature = spec["feature"]
            field = spec["field"]
            key = f"{pid}~{feature}~{field}~{value:.16g}"
            if key not in cached:
                old = None
                if previous:
                    old = next(
                        (
                            s
                            for parent in previous.parts.values()
                            for s in getattr(parent, "installed", {}).values()
                            if s.installed_key == key
                        ),
                        None,
                    )
                cached[key] = _regenerate(design[pid], parts[pid], q, spec, value, old)
                cached[key].installed_key = key
                cached[key].installed_length = value
            result.installed[c["id"]] = cached[key]
        except (ValueError, KeyError, TypeError) as exc:
            raise ValueError(c["name"] + " · Invalid installation · " + str(exc)) from exc

    for c in p["components"]:
        if c.get("deformation") and not c.get("suppressed"):
            apply(c, c["deformation"])
    if any(m["kind"] == "Fit" and m.get("match_diameter") for m in p["mates"]):
        from assembly.constraints.fit import drive_diameters

        drive_diameters(p, result, parts, design, apply)


def _regenerate(part, nominal, q, spec, value, old):
    from core.history import regenerate
    from .deform_parts import override

    if part["components"]:
        raise ValueError("Choose a leaf component to deform")
    records = deepcopy(part["features"])
    override(records, part, spec, value, q)
    frames = {k: v for k, v in nominal.frames.items() if not k.startswith("F")}
    state = Definition(frames)

    def reject_link(_):
        raise ValueError("Deform a self-contained part without interpart links")

    regenerate(state, records, q, reject_link, old)
    if part.get("spring"):
        _spring_frames(part, state, value)
    if set(nominal.outputs) != set(state.outputs) or not any(
        state.shapes[k].Solids for k in state.outputs
    ):
        raise ValueError("Installed geometry must keep the nominal solid outputs")
    return state


def installed_products(model, design, out, visible_only=False, *, include_curves=False):
    """Split sizes after normal scope filtering. Keep the existing product tree."""
    if not out:
        return out
    root = next(reversed(out))
    candidates = set()
    for pid, product in list(out.items()):
        variants = getattr(model.parts[pid], "installed", {})
        for child in product["children"]:
            cid = child.pop("_cid", None)
            if cid not in variants:
                continue
            state = variants[cid]
            nominal = child["definition"]
            candidates.add(nominal)
            child["definition"] = state.installed_key
            if state.installed_key in out:
                continue
            name = design[nominal]["name"]
            bodies = []
            for fid, rec in state.outputs.items():
                shape = state.shapes[fid]
                if (
                    rec.get("construction")
                    or (not shape.Faces and not (include_curves and shape.Edges))
                    or (visible_only and rec.get("hidden"))
                ):
                    continue
                bodies.append(
                    dict(name=rec["name"], shape=shape, color=list(rec.get("color", DEFAULT_COLOR)))
                )
            if not bodies:
                raise ValueError(name + " · No exportable installed bodies")
            suffix = f" ({state.installed_length:.8g} mm)"
            out[state.installed_key] = dict(
                name=name[: 100 - len(suffix)] + suffix, bodies=bodies, children=[]
            )
    referenced = {c["definition"] for parent in out.values() for c in parent["children"]}
    for pid in candidates - referenced - {root}:
        out.pop(pid, None)
    return out
