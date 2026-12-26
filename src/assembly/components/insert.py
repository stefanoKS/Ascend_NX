"""Stage, re-key and embed an external design without retaining a fragile path."""

import re
from pathlib import Path
from core.design import ROOT, component, token
from core.model import Document
from assembly.actions import remap


def parameter_names(source, existing):
    """Reserve all imported identifiers before assigning noncolliding aliases."""
    used = set(existing) | set(source)
    names = {}
    for key in source:
        dest = key
        if key in existing:
            n = 2
            while f"{key}_{n}" in used:
                n += 1
            dest = f"{key}_{n}"
            used.add(dest)
        names[key] = dest
    return names


_REFERENCE = re.compile(r"^(?:ABS|WCS|self|[A-Z][0-9a-f]{32})(?:\.|$)")
_LITERALS = frozenset(
    (
        "name",
        "attributes",
        "material",
        "materials",
        "op",
        "kind",
        "type",
        "mode",
        "style",
        "id",
        "definition",
        "brep",
        "output",
        "color",
        "boolean",
        "inferred",
        "entry_kind",
        "text",
        "label",
        "description",
    )
)


def insertion_notes(source, *, replacement=False):
    root = source["design"][ROOT]
    if root.get("display") or root.get("studies"):
        yield "Project views, display overrides and clearance studies stay in the standalone file."
    if root.get("annotations", {}).get("items"):
        yield (
            (
                "3D annotations attach to the selected replacement occurrence. "
                if replacement
                else "3D annotations attach to the first inserted occurrence in the current Work Part. "
            )
            + "They use the destination views and formatting. Duplicate inspection labels receive a suffix."
        )


def summary(doc, source, *, replacement=False):
    """Describe the actual import policy before a selected file is embedded."""
    report = source["report"]
    unit = "STEP · " + report["source_units"] + " → mm" if report else "Native · " + source["units"]
    count = len(source["design"])
    lines = [
        f"{unit} · {count} definition" + ("s" if count != 1 else ""),
        "Embedded copy. No file link.",
    ]
    if report:
        lines.append(
            "STEP includes geometry and structure only. Original mates and history are unavailable."
        )
        lines.extend(str(item) for item in report.get("warnings", ()))
    aliases = parameter_names(source["parameters"], doc.meta["parameters"])
    renamed = [f"{src} → {dst}" for src, dst in aliases.items() if src != dst]
    if renamed:
        lines.append("Renamed expressions · " + ", ".join(renamed))
    lines.extend(insertion_notes(source, replacement=replacement))
    return "\n".join(lines)


def _annotations(host, imported, mapping, path):
    items = imported.pop("annotations", {}).get("items", [])
    if not items:
        return
    dest = host.setdefault("annotations", {}).setdefault("items", [])
    used = {r["label"] for r in dest if "label" in r}
    new_ids = {r["id"]: token("PMI") for r in items}
    for old in items:
        r = remap(old, new_ids)
        for key in ("target", "other"):
            if not r.get(key):
                continue
            local, sep, feature = r[key].partition("@")
            if not sep:
                raise ValueError("Repair the detached annotation target before inserting")
            refs = [mapping.get(k, k) for k in local.split("/") if k]
            r[key] = "/".join([path, *refs]) + "@" + mapping.get(feature, feature)
        if "label" in r:
            original = r["label"]
            i = 1
            while r["label"] in used:
                suffix = str(i)
                if len(suffix) > 3:
                    raise ValueError("Too many duplicate inspection labels")
                r["label"] = original[: 4 - len(suffix)] + suffix
                i += 1
            used.add(r["label"])
        r.pop("view", None)
        dest.append(r)


def stage(path):
    path = Path(path)
    if path.suffix.lower() in (".stp", ".step"):
        source, report = Document.from_step(path)
    else:
        source = Document.open(path)
        report = None
    try:
        name = source.design[ROOT]["name"]
        if name == "Untitled":
            name = path.stem
        return dict(
            name=name,
            design=source.design,
            units=source.units,
            nodes=source.nodes,
            parameters=source.meta["parameters"],
            report=report,
        )
    finally:
        source.close()


def embedded(doc, source):
    """Allocate the entire incoming graph once. No occurrence is placed here."""
    graph = doc.design
    nodes = doc.nodes
    params = doc.meta["parameters"]
    if doc.units != source["units"] and not source["report"]:
        raise ValueError(
            "The native part uses "
            + source["units"]
            + ". Open it in matching assembly units or use STEP for a converted base body."
        )
    mapping = {pid: token("P") for pid in source["design"]}
    mapping.update({key: token("D") for key in source["nodes"]})
    from assembly.configuration import extra_ids

    for part in source["design"].values():
        mapping.update(extra_ids(part))
        mapping.update({r["id"]: token("A") for r in part.get("cuts", [])})
        mapping.update({i["id"]: token("I") for i in part.get("interfaces", [])})
        mapping.update(
            {a["key"].partition(".")[0]: token("R") for a in part.get("hand_anchors", [])}
        )
        for kind in ("features", "components", "mates", "groups"):
            for rec in part[kind]:
                mapping[rec["id"]] = token(rec["id"][0])
    expressions = parameter_names(source["parameters"], params)

    def adjust(obj):
        if isinstance(obj, dict):
            if {"members", "seed", "retired"} <= obj.keys():
                from .arrays import copy_formulas

                return copy_formulas(obj, adjust)
            return {k: (v if k in _LITERALS else adjust(v)) for k, v in obj.items()}
        if isinstance(obj, list):
            return [adjust(x) for x in obj]
        if isinstance(obj, str):
            if _REFERENCE.match(obj):
                return obj
            return re.sub(r"\b[^\W\d]\w*\b", lambda m: expressions.get(m.group(), m.group()), obj)
        return obj

    for key, (kind, form) in source["parameters"].items():
        params[expressions[key]] = [kind, adjust(form)]
    for uid, datum in source["nodes"].items():
        nodes[mapping[uid]] = adjust(remap(datum, mapping))
    for pid, p in source["design"].items():
        imported = adjust(remap(p, mapping))
        for link in imported.get("linked_parameters", []):
            # The name of this record is an expression key, not a display label.
            link["name"] = expressions[link["name"]]
        if "promotion" in imported:
            anchors = imported["promotion"]["anchors"]
            imported["promotion"]["anchors"] = {remap(k, mapping): v for k, v in anchors.items()}
        graph[mapping[pid]] = imported
    owned = {v for part in source["design"].values() for v in part["datums"]}
    root = graph[mapping[ROOT]]
    root.pop("display", None)
    root.pop("studies", None)
    root["name"] = source["name"]
    root["datums"] = [mapping[k] for k in source["nodes"] if k not in owned]
    return graph, nodes, params, mapping


def insert(doc, source, name, frame, fixed=False):
    graph, nodes, params, mapping = embedded(doc, source)
    root = graph[mapping[ROOT]]
    c = component(mapping[ROOT], name or source["name"], frame, fixed=fixed)
    graph[doc.target]["components"].append(c)
    _annotations(graph[ROOT], root, mapping, "/".join(filter(None, (doc.work, c["id"]))))
    return doc.plan_design(graph, c["id"], nodes, params)
