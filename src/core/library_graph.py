"""Read-only design dependency paths and model checks keyed by native identity."""

from collections import defaultdict, deque
import re

from .design import index, work_datums
from .history import FRAME_KEYS, referenced
from .library import validate_metadata
from .units import NUMBER_UNIT


def _tokens(data):
    if isinstance(data, dict):
        for key, value in data.items():
            if key not in (
                "brep",
                "id",
                "name",
                "mode",
                "kind",
                "op",
                "type",
                "style",
                "color",
                "attributes",
                "material",
            ):
                yield from _tokens(value)
    elif isinstance(data, (list, tuple)):
        for value in data:
            yield from _tokens(value)
    elif isinstance(data, str):
        yield from re.findall(r"\b[^\W\d]\w*\b", NUMBER_UNIT.sub("", data))


class DependencyGraph:
    """Edges run from inputs to consumers. A group also records its members."""

    def __init__(self, doc):
        self.labels = {}
        self.owners = {}
        self.upstream = defaultdict(dict)
        self.downstream = defaultdict(dict)
        self.missing = []
        design = doc.design
        nodes = doc.nodes
        parameters = doc.meta["parameters"]

        def add(uid, owner, label):
            self.labels[uid] = label
            self.owners[uid] = owner

        for name in parameters:
            add("=" + name, "", "Expression · " + name)
        for owner, p in design.items():
            add(owner, owner, "Part · " + p["name"])
            prefix = p["name"] + " / "
            for uid, datum in work_datums(design, nodes, owner).items():
                add(uid, owner, prefix + datum["name"])
            for key in ("features", "components", "mates", "groups", "patterns","cuts"):
                for item in p.get(key, []):
                    add(item["id"], owner, prefix + item["name"])

        def link(source, target, role):
            if not source or source == "ABS":
                return
            if source not in self.labels:
                self.missing.append((target, "Missing " + role + " · " + str(source)))
                return
            self.upstream[target][source] = role
            self.downstream[source][target] = role

        def expressions(data, uid):
            for name in dict.fromkeys(_tokens(data)):
                if name in parameters:
                    link("=" + name, uid, "Expression")

        for name, (_, formula) in parameters.items():
            expressions(formula, "=" + name)
        for uid, node in nodes.items():
            expressions(node, uid)
            for source in doc.result.parents.get(uid, []):
                link(source, uid, "Datum")
        for owner, p in design.items():
            components = index(p["components"])
            for f in p["features"]:
                uid = f["id"]
                args = f["args"]
                link(uid, owner, "Local feature")
                for parent in referenced(args):
                    link(parent.partition(".")[0], uid, "Geometry")
                if f.get("suppressed"):
                    # A missing published plane or axis can remain hidden
                    # until a feature resumes, even if its owner still exists.
                    for key in FRAME_KEYS:
                        ref = args.get(key)
                        if (
                            isinstance(ref, str)
                            and ref
                            and ref.partition(".")[0] in self.labels
                            and ref not in doc.model.parts[owner].frames
                        ):
                            self.missing.append((uid, "Missing " + key + " support · " + ref))
                if f["op"] in ("linked","linked_datum"):
                    original=args["feature"].split(".")[0]
                    link(original, uid, "Linked geometry")
                    if original!="ABS" and self.owners.get(original) != args["definition"]:
                        self.missing.append((uid, "Linked feature has the wrong source definition"))
                expressions(args, uid)
                expressions(f.get("density"), uid)
                expressions(f.get("suppression_rule"),uid)
            for cut in p.get("cuts",[]):
                link(cut["tool"],cut["id"],"Assembly tool")
                for row in cut["targets"]:
                    link(cut["id"],row["result"],"Occurrence cut")
            for g in p["groups"]:
                for member in g["members"]:
                    link(member, g["id"], "Group member")
            for c in components.values():
                link(c["definition"], c["id"], "Shared definition")
                link(c["id"], owner, "Component")
                link(c.get("pattern"), c["id"], "Driven instance")
                expressions(c.get("suppression_rule"), c["id"])
                expressions(c.get("placement_rule"), c["id"])
            for r in p.get("patterns", []):
                link(r["seed"], r["id"], "Pattern seed")
                link(r["axis"].partition(".")[0], r["id"], "Pattern axis")
                expressions((r["spacing"], r["count"]), r["id"])
            for m in p["mates"]:
                uid = m["id"]
                moving = m["moving"]
                if moving in components:
                    link(uid, moving, "Driving constraint")
                else:
                    self.missing.append((uid, "Missing moving occurrence"))
                link(m["reference"], uid, "Reference occurrence")
                for key in ("local", "remote"):
                    base = m[key].partition(".")[0]
                    link(base, uid, key.title() + " support")
                    if m.get("suppressed") and (base in self.labels or base == "ABS"):
                        cid = m["moving" if key == "local" else "reference"]
                        pid = components[cid]["definition"] if cid in components else owner
                        if m[key] not in doc.model.parts[pid].frames:
                            self.missing.append((uid, "Missing " + key + " support · " + m[key]))
                expressions((m.get("distance"), m.get("angle")), uid)
                expressions(m.get("motion"), uid)
                link(m.get("motion",{}).get("source"),uid,"Joint driver")

    def trace(self, uid, direction="Upstream", recursive=True):
        if uid not in self.labels:
            raise ValueError("Choose an object or expression")
        if direction not in ("Upstream", "Downstream"):
            raise ValueError("Choose Upstream or Downstream")
        graph = self.upstream if direction == "Upstream" else self.downstream
        seen = {uid}
        rows = []
        queue = deque([(uid, 0)])
        while queue:
            current, depth = queue.popleft()
            for other, role in graph[current].items():
                if other in seen:
                    continue
                seen.add(other)
                rows.append(
                    dict(id=other, name=self.labels[other], depth=depth + 1, role=role, via=current)
                )
                if recursive:
                    queue.append((other, depth + 1))
        return rows


def model_check(doc, *, geometry=True, names=True, references=True, selection=None):
    """Report faults without changing a shape, a record, or the undo stack."""
    import Part

    if not any((geometry, names, references)):
        raise ValueError("Enable at least one check")
    design = doc.design
    nodes = doc.nodes
    graph = DependencyGraph(doc)
    chosen = set(selection or [])
    issues = []

    def report(uid, category, message):
        if not chosen or uid in chosen or graph.owners.get(uid) in chosen:
            issues.append(
                dict(id=uid, name=graph.labels.get(uid, uid), category=category, message=message)
            )

    if references:
        from .display import display_issues
        for warning in display_issues(doc):
            report("root","Display",warning)
        for pid, msg in getattr(doc.model,"study_issues",[]):
            report(pid,"2D study",msg)
        for pid, tray in doc.model.trays.items():
            if tray.error:
                report(pid,"Build tray",tray.error)
        for uid, msg in graph.missing:
            report(uid, "Reference", msg)
    for owner, p in design.items():
        if names:
            local = work_datums(design, nodes, owner)
            for records in (
                list(local.values()) + p["features"] + p["groups"],
                p["components"],
                p["mates"],
            ):
                counts = defaultdict(list)
                for record in records:
                    counts[record["name"].strip().casefold()].append(record)
                for name, items in counts.items():
                    if not name or len(items) > 1:
                        for item in items:
                            uid = item.get("id")
                            if not uid:
                                uid = next(k for k, v in local.items() if v is item)
                            report(
                                uid,
                                "Name",
                                "Empty name" if not name else "Duplicate name in this part",
                            )
        if references:
            try:
                validate_metadata({owner: p}, doc.result.quantities)
            except (ValueError, TypeError, KeyError) as exc:
                report(owner, "Metadata", str(exc))
            for group in p.get("selection_sets", []):
                for uid in group["members"]:
                    if graph.owners.get(uid) != owner:
                        report(owner, "Selection", group["name"] + " · Missing member " + uid)
        if geometry:
            built = doc.model.parts[owner]
            for f in p["features"]:
                uid = f["id"]
                if f.get("suppressed") or chosen and owner not in chosen and uid not in chosen:
                    continue
                if uid in built.geometry_datums or f["op"]=="delete_body":
                    continue
                shape = built.shapes.get(uid)
                if shape is None or shape.isNull():
                    report(uid, "Geometry", "Missing shape")
                    continue
                try:
                    if not shape.isValid():
                        report(uid, "Geometry", "Invalid boundary representation")
                        continue
                    for body in shape.Solids:
                        if not body.isClosed() or body.Volume <= 0:
                            report(uid, "Geometry", "Expected a closed solid with positive volume")
                        else:
                            body.check(True)
                except (ValueError, RuntimeError, Part.OCCError) as exc:
                    report(uid, "Geometry", str(exc))
    return issues
