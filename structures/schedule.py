"""One cut per path segment, grouped across repeated installed occurrences."""

from collections import Counter

from core.rigid import inverse
from modeling.sections import placed


def _stock(state, fid, final=None, treatments=()):
    report = state.structures.get(fid)
    if not report:
        return
    if report["kind"] == "spot":
        # Pocketed supports still need stock at their pre-weld sizes.
        for source in report["supports"]:
            yield from _stock(state, source)
    elif report["kind"] == "trim":
        shape = state.shapes[fid] if final is None else final
        yield from _stock(state, report["target"], shape, (report["treatment"], *treatments))
    elif report["kind"] == "member":
        for i, cut in enumerate(report["rows"], 1):
            row = dict(cut)
            if final is not None:
                local = placed(final.copy(), inverse(cut["frame"]))
                row.update(
                    length=local.optimalBoundingBox(False, False).ZLength, volume=local.Volume
                )
            yield dict(
                row,
                uid=fid,
                segment=i,
                section=report["section"],
                sizes=report["sizes"],
                mark=report["mark"],
                grade=report["grade"],
                treatments=treatments,
            )


def cuts(model, root=""):
    """Count installed members, including ones on hidden display layers."""
    groups = {}
    for path in model.paths(root):
        state = model.at(path)
        owner = model.owners[path]
        for fid, record in state.outputs.items():
            if record.get("construction") or fid not in state.structures:
                continue
            for row in _stock(state, fid):
                key = (
                    owner,
                    row["uid"],
                    row["segment"],
                    row["length"],
                    row["volume"],
                    row["treatments"],
                )
                if key not in groups:
                    groups[key] = dict(row, owner=owner, paths=[], quantity=0)
                item = groups[key]
                item["paths"].append(path)
                item["quantity"] += 1
    return list(groups.values())


def totals(rows):
    lengths = Counter()
    for row in rows:
        spec = (row["section"], tuple(row["sizes"].items()), row["grade"])
        lengths[spec] += row["length"] * row["quantity"]
    return dict(lengths)
