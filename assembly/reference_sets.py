"""Copy display subsets by persistent IDs, independently of exact body transfer."""

from core.design import ROOT, index
from core.feature_groups import expand


def opposite_sets(source, target, identities):
    """A generated hand keeps the source's set memberships as an editable snapshot."""
    groups = index(source["groups"])
    for subset in source.get("reference_sets", ()):
        members = expand(groups, subset["members"])
        if not members or any(k not in identities for k in members):
            raise ValueError(
                source["name"]
                + " · "
                + subset["name"]
                + " includes an unavailable member. Update the set or clear Copy reference sets."
            )
        target.setdefault("reference_sets", []).append(
            dict(name=subset["name"], members=[identities[k] for k in members])
        )


def assignments(doc, design, components, *, owners=None, descendants=None):
    """Transfer assignments beneath every active use of each copied or mirrored sibling."""
    if not components:
        return
    table = design[ROOT].get("display", {}).get("assignments", {})
    updates = {}
    # Component IDs are project-wide unique. The prefixes still distinguish
    # display overrides on separate instances of a shared parent definition.
    for path, entry in table.items():
        owner = entry["owner"]
        if doc.model.owners.get(path) != owner:
            continue
        steps = path.split("/")
        for i, source in enumerate(steps):
            if source not in components:
                continue
            target = owner
            suffix = steps[i + 1 :]
            if owners is not None:
                target = owners.get(owner)
                if not target or any(step not in descendants for step in suffix):
                    raise ValueError(
                        "Resolve the mirrored component path or clear Copy reference sets."
                    )
                suffix = [descendants[step] for step in suffix]
            if not any(
                s["name"] == entry["name"] for s in design[target].get("reference_sets", ())
            ):
                raise ValueError(
                    entry["name"] + " · Update the missing set or clear Copy reference sets."
                )
            new = "/".join([*steps[:i], components[source], *suffix])
            updates[new] = dict(owner=target, name=entry["name"])
            break
    table.update(updates)
