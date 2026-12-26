"""Identity-aware assembly differences. Compare actual installed shapes in part coordinates."""

from collections import Counter, defaultdict
import csv
from dataclasses import dataclass
from io import StringIO
from math import acos, degrees, dist

from core.design import index
from core.frames import dot
from .storage import _path


def n(number):
    return f"{number:.10g}"


def xyz(point):
    return "(" + ", ".join(n(x) for x in point) + ")"


@dataclass(frozen=True)
class Row:
    kind: str
    name: str
    before: str
    after: str
    detail: str = ""
    path: str = ""
    added: float = 0
    removed: float = 0


@dataclass(frozen=True)
class Totals:
    occurrences: int
    parts: int
    solids: int
    volume: float
    sheets: float
    curves: float


@dataclass(frozen=True)
class Report:
    left: str
    right: str
    rows: tuple
    before: Totals
    after: Totals

    def summary(self):
        a, b = self.before, self.after
        return (
            f"{self.left} → {self.right}   ·   {len(self.rows)} differences\n"
            f"{a.occurrences} → {b.occurrences} occurrences   ·   {a.parts} → {b.parts} active definitions\n"
            f"{a.solids} → {b.solids} solids   ·   {n(a.volume)} → {n(b.volume)} mm³   ·   Δ {n(b.volume - a.volume)} mm³"
        )


def _cell(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def export(report, path):
    destination = _path(path, absent=True)
    if destination.suffix.lower() != ".csv":
        raise ValueError("Use a new CSV file for the revision report")
    data = StringIO(newline="")
    writer = csv.writer(data)
    writer.writerow(
        [
            "Baseline",
            "Compared",
            "Category",
            "Item",
            "Before",
            "After",
            "Details",
            "Path or ID",
            "Added mm3",
            "Removed mm3",
        ]
    )

    def send(*values):
        writer.writerow([_cell(x) for x in (report.left, report.right, *values)])

    for key, title in (
        ("occurrences", "Occurrences"),
        ("parts", "Active definitions"),
        ("solids", "Solids"),
        ("volume", "Volume mm3"),
        ("sheets", "Sheet area mm2"),
        ("curves", "Curve length mm"),
    ):
        send(
            "Total", title, getattr(report.before, key), getattr(report.after, key), "", "", "", ""
        )
    for r in report.rows:
        send(r.kind, r.name, r.before, r.after, r.detail, r.path, r.added, r.removed)
    with destination.open("x", encoding="utf-8-sig", newline="") as stream:
        stream.write(data.getvalue())


def _pairs(left, right):
    # Path preserves distinct repeated uses. Only pair a changed path when
    # the underlying occurrence is unique across both complete assemblies.
    same = set(left.world) & set(right.world)
    ids = []
    for model in (left, right):
        table = defaultdict(list)
        for path, rec in model.occurrences.items():
            table[rec["id"]].append(path)
        ids.append(table)
    result = {key: key for key in same}
    for uid, paths in ids[0].items():
        others = ids[1].get(uid, ())
        if len(paths) == len(others) == 1 and paths[0] not in same and others[0] not in same:
            result[paths[0]] = others[0]
    return result


def _sets(state):
    solids, sheets, curves = [], [], []
    facets = 0
    for key, r in state.outputs.items():
        if r.get("construction"):
            continue
        if key in state.facets:
            facets += 1
            continue
        shape = state.shapes[key]
        if shape.Solids:
            solids.extend(shape.Solids)
        elif shape.Faces:
            sheets.append(shape)
        elif shape.Edges:
            curves.append(shape)
    return solids, sheets, curves, facets


def _measure(groups):
    return (
        sum(s.Volume for s in groups[0]),
        sum(s.Area for s in groups[1]),
        sum(s.Length for s in groups[2]),
    )


class Inventory:
    def __init__(self, doc):
        self.model = model = doc.model
        self.design = doc.design
        self.counts = Counter(pid for path, pid in model.owners.items() if path)
        self.data = {}
        self.labels = {}
        self.units = doc.units
        total = area = length = 0
        count = 0
        cache = {}
        for path in model.world:
            key = id(model.at(path))
            if key not in cache:
                group = _sets(model.at(path))
                cache[key] = (group, _measure(group))
            self.data[path] = cache[key]
            self.labels[path] = model.label(path) if path else self.design["root"]["name"]
            groups, (vol, sheet, curve) = cache[key]
            count += len(groups[0])
            total += vol
            area += sheet
            length += curve
        self.totals = Totals(
            len(model.occurrences), len(set(model.owners.values())), count, total, area, length
        )


def _cut(first, second, category):
    import Part

    def compound(group):
        return group[0] if len(group) == 1 else Part.makeCompound(group)

    result = compound(first).cut(compound(second))
    if result.isNull() or not result.isValid():
        raise ValueError("Invalid Boolean result")
    if category == 0:
        return sum(s.Volume for s in result.Solids)
    return result.Area if category == 1 else result.Length


def _geometry(old, new):
    rows = []
    for number, (title, unit) in enumerate(
        (("Geometry", "mm³"), ("Sheet", "mm²"), ("Curve", "mm"))
    ):
        a, b = old[0][number], new[0][number]
        x, y = old[1][number], new[1][number]
        if len(a) == len(b) and all(sa.isEqual(sb) for sa, sb in zip(a, b)):
            continue
        add, remove = y, x
        if a and b:
            try:
                remove = _cut(a, b, number)
                add = _cut(b, a, number)
                if abs((y - x) - (add - remove)) > max(1e-6, max(x, y) * 1e-8):
                    raise ValueError("Overlapping bodies or inconsistent difference")
            except (RuntimeError, ArithmeticError, ValueError) as exc:
                rows.append(
                    (
                        "Review",
                        n(x) + " " + unit,
                        n(y) + " " + unit,
                        title + " difference unavailable · " + str(exc),
                        0,
                        0,
                    )
                )
                continue
        if abs(add) > 1e-7 or abs(remove) > 1e-7 or len(a) != len(b):
            detail = f"Added {n(add)} {unit} · removed {n(remove)} {unit}"
            if len(a) != len(b):
                detail += f" · {len(a)} → {len(b)} bodies"
            rows.append(
                (
                    title,
                    n(x) + " " + unit,
                    n(y) + " " + unit,
                    detail,
                    add if number == 0 else 0,
                    remove if number == 0 else 0,
                )
            )
    if old[0][3] or new[0][3]:
        rows.append(
            (
                "Review",
                str(old[0][3]),
                str(new[0][3]),
                "Facet data excluded from exact comparisons",
                0,
                0,
            )
        )
    return rows


def _parameters(rows, a, b):
    for key in sorted(a.keys() | b.keys()):
        if a.get(key) == b.get(key):
            continue

        def text(item):
            return f"{item[1]} · {item[0] or 'number'}" if item else ""

        rows.append(Row("Expression", key, text(a.get(key)), text(b.get(key))))


def _detail(before, after):
    """Report edited scalar settings without including embedded shapes or large tables."""
    fields = []
    for a, b in ((before, after), (before.get("args", {}), after.get("args", {}))):
        for key in sorted(a.keys() | b.keys()):
            if key in ("name", "id", "brep", "args", "suppressed") or a.get(key) == b.get(key):
                continue
            x, y = a.get(key, "—"), b.get(key, "—")
            if any(isinstance(value, (list, dict)) or len(str(value)) > 96 for value in (x, y)):
                fields.append(key + " changed")
            else:
                fields.append(f"{key} {x} → {y}")
    return " · ".join(fields[:8]) + (" · …" if len(fields) > 8 else "")


def _history(rows, left, right):
    for uid in sorted(left.design.keys() | right.design.keys()):
        a, b = left.design.get(uid, {}), right.design.get(uid, {})
        name = b.get("name") or a["name"]
        if a.get("name") != b.get("name"):
            rows.append(Row("Definition", name, a.get("name", ""), b.get("name", ""), path=uid))
        x, y = left.counts.get(uid, 0), right.counts.get(uid, 0)
        if x != y:
            rows.append(Row("BOM", name, str(x), str(y), f"{y - x:+d} active uses", uid))
        if not a or not b:
            continue
        previous, latest = index(a["components"]), index(b["components"])
        for cid in sorted(previous.keys() & latest.keys()):
            for key, kind in (
                ("suppressed", "Suppression"),
                ("fixed", "Fixed"),
                ("hidden", "Hidden"),
            ):
                x, y = bool(previous[cid].get(key)), bool(latest[cid].get(key))
                if x != y:
                    rows.append(
                        Row(kind, name + " / " + latest[cid]["name"], str(x), str(y), path=cid)
                    )
        for field, group in (
            ("features", "Feature"),
            ("mates", "Constraint"),
            ("patterns", "Pattern"),
        ):
            before, after = index(a.get(field, [])), index(b.get(field, []))
            for key in sorted(before.keys() | after.keys()):
                original, current = before.get(key), after.get(key)
                if original == current:
                    continue

                def text(item):
                    if not item:
                        return ""
                    return item["name"] + (" · suppressed" if item.get("suppressed") else "")

                change = "Added" if not original else "Removed" if not current else "Changed"
                description = current or original
                detail = description.get(
                    "op", description.get("kind", description.get("layout", ""))
                )
                if original and current:
                    fields = _detail(original, current)
                    if fields:
                        detail += " · " + fields
                rows.append(
                    Row(group, name, text(original), text(current), change + " " + detail, key)
                )


def compare(baseline, current, left_name="Baseline", right_name="Working project"):
    """Compare solved native products. Assembly placement never affects local material deltas."""
    a, b = Inventory(baseline), Inventory(current)
    rows = []
    if a.units != b.units:
        rows.append(Row("Units", "Project", a.units, b.units, "All measured values use mm"))
    _parameters(rows, baseline.meta["parameters"], current.meta["parameters"])
    _history(rows, a, b)
    nodes = baseline.nodes, current.nodes
    for key in sorted(nodes[0].keys() | nodes[1].keys()):
        first, last = nodes[0].get(key, {}), nodes[1].get(key, {})
        if first != last:
            rows.append(
                Row(
                    "Datum",
                    (last or first)["name"],
                    first.get("kind", ""),
                    last.get("kind", ""),
                    _detail(first, last),
                    key,
                )
            )
    pairs = _pairs(a.model, b.model)
    missing = set(a.model.world) - pairs.keys()
    added = set(b.model.world) - set(pairs.values())
    for inventory, paths, kind in ((a, missing, "Removed"), (b, added, "Added")):
        for path in sorted(paths):
            name = inventory.labels[path]
            volume = inventory.data[path][1][0]
            rows.append(
                Row(
                    kind,
                    name,
                    name if kind == "Removed" else "",
                    name if kind == "Added" else "",
                    n(volume) + " mm³ at " + xyz(inventory.model.world[path].o) + " mm",
                    path,
                    volume if kind == "Added" else 0,
                    volume if kind == "Removed" else 0,
                )
            )
    cache = {}
    for left, right in sorted(pairs.items()):
        label = b.labels[right]
        if left != right:
            rows.append(
                Row("Reparented", label, a.labels[left], label, left + " → " + right, right)
            )
        elif left and a.model.occurrences[left]["name"] != b.model.occurrences[right]["name"]:
            rows.append(Row("Renamed", label, a.labels[left], label, path=right))
        k1, k2 = a.model.owners[left], b.model.owners[right]
        if k1 != k2:
            rows.append(
                Row(
                    "Replacement",
                    label,
                    a.design[k1]["name"],
                    b.design[k2]["name"],
                    k1 + " → " + k2,
                    right,
                )
            )
        old, new = a.model.world[left], b.model.world[right]
        if any(
            dist(u, v) > 1e-7
            for u, v in zip((old.x, old.y, old.z, old.o), (new.x, new.y, new.z, new.o))
        ):
            cosine = (dot(old.x, new.x) + dot(old.y, new.y) + dot(old.z, new.z) - 1) / 2
            angle = degrees(acos(min(1, max(-1, cosine))))
            detail = f"World shift {n(dist(old.o, new.o))} mm · rotation {n(angle)}°"
            rows.append(
                Row("Placement", label, xyz(old.o) + " mm", xyz(new.o) + " mm", detail, right)
            )
        direct = a.data[left], b.data[right]
        pair = tuple(id(item) for item in direct)
        if pair not in cache:
            cache[pair] = _geometry(*direct)
        for kind, x, y, detail, plus, minus in cache[pair]:
            rows.append(Row(kind, label, x, y, detail, right, plus, minus))
    return Report(left_name, right_name, tuple(rows), a.totals, b.totals)
