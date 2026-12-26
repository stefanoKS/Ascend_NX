"""Retarget unambiguous occurrence paths after an assembly hierarchy change."""

from core.design import ROOT
from assembly.links import context, locator, segments


def _replace(value, prefixes):
    path, sep, detail = value.partition("@")
    for old, new in prefixes.items():
        if path == old or path.startswith(old + "/"):
            return new + path[len(old) :] + sep + detail
    return value


def _paths(prefixes, rows):
    return [_replace(key, prefixes) for key in rows]


def _project_paths(root, prefixes):
    display = root.get("display", {})
    for key in ("appearance", "assignments"):
        if key in display:
            renamed = {_replace(k, prefixes): v for k, v in display[key].items()}
            if len(renamed) != len(display[key]):
                raise ValueError("Resolve the conflicting display settings before changing parent")
            display[key] = renamed
    for key in ("contexts", "representations"):
        for row in display.get(key, []):
            if "members" in row:
                row["members"] = _paths(prefixes, row["members"])
            if "state" in row:
                state = row["state"]
                state["hidden"] = _paths(prefixes, state["hidden"])
    for view in display.get("views", []):
        view["hidden"] = _paths(prefixes, view["hidden"])
    for row in root.get("annotations", {}).get("items", []):
        for key in ("target", "other"):
            if row.get(key):
                row[key] = _replace(row[key], prefixes)
    for study in root.get("studies", []):
        study["paths"] = _paths(prefixes, study["paths"])
        study["excluded"] = [_paths(prefixes, pair) for pair in study["excluded"]]
        # Retain the last measured result as a stale, historical snapshot.


def follow_paths(design, model, source, destination, ids, patterns):
    """Preserve exact occurrence references. Never infer a different shared branch."""
    prefixes = {
        "/".join(filter(None, (source, k))): "/".join(filter(None, (destination, k))) for k in ids
    }
    source_uses = model.uses(model.owners[source])

    def absolute(base, parts):
        return _replace("/".join(filter(None, [base, *parts])), prefixes)

    for owner, part in design.items():
        for rec in part["features"]:
            ctx = rec["args"].get("context")
            if not isinstance(ctx, dict) or not {"base", "origin", "destination"} <= ctx.keys():
                continue
            if not ids.intersection([*ctx["origin"], *ctx["destination"]]):
                continue
            uses = model.uses(ctx["base"])
            if len(uses) != 1 or len(source_uses) != 1:
                raise ValueError(
                    rec["name"] + " · Relink the shared association before changing parent"
                )
            a = absolute(uses[0], ctx["origin"])
            b = absolute(uses[0], ctx["destination"])
            first, second = segments(a), segments(b)
            n = 0
            while n < min(len(first), len(second)) and first[n] == second[n]:
                n += 1
            base, _ = locator(design, ROOT, first[:n])
            rec["args"]["context"] = context("/".join(first[n:]), "/".join(second[n:]), base)
        for rule in part.get("patterns", []):
            if rule["id"] in patterns or rule.get("layout") != "Reference":
                continue
            opts = rule["options"]
            if not ids.intersection(opts["carrier"]):
                continue
            bases = model.uses(owner)
            if len(bases) != 1 or len(source_uses) != 1:
                raise ValueError(rule["name"] + " · Resolve its shared reference path first")
            path = segments(absolute(bases[0], opts["carrier"]))
            prefix = segments(bases[0])
            if path[: len(prefix)] != prefix:
                raise ValueError(rule["name"] + " · Keep the reference within its assembly")
            opts["carrier"] = path[len(prefix) :]
    _project_paths(design[ROOT], prefixes)
