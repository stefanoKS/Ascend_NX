"""Choose a new parent, inspect cross-boundary mates and stage changes."""

from collections import Counter

from assembly.components.structure import reparent, targets, transfer_impact
from assembly.components.removal import MODES, removal_impact, remove_occurrences
from core.design import index
from ui.editor import label
from ui.task import Task


def _path_title(d, path):
    return d.model.label(path) if path else d.design["root"]["name"] + " · Root"


def _distinct(rows):
    totals = Counter(text for _, text in rows)
    seen = Counter()
    for cid, text in rows:
        seen[text] += 1
        yield cid, text if totals[text] == 1 else f"{text} ({seen[text]} of {totals[text]})"


def _selection(window, uid):
    """A picked nested occurrence belongs to its actual parent, even in root context."""
    d = window.doc
    raw = window.view.selected.partition("@")[0].partition(":")[0]
    if raw in d.model.occurrences:
        parent, _, cid = raw.rpartition("/")
        selected = {cid}
        if parent == d.work:
            selected.update(window.selected_ids())
        return parent, selected
    return d.work, set(window.selected_ids()) | {uid or window.selected_id()}


def _pair(entries, m):
    a = entries[m["moving"]]["name"]
    b = entries[m["reference"]]["name"] if m["reference"] else "Parent"
    return f"{m['name']} · {a} → {b}"


class RemoveTask(Task):
    def __init__(self, w, uid=None):
        super().__init__(w, "remove_component", title="Remove Component", apply=False)
        d = self.d
        self.graph = d.design
        parent, self.chosen = _selection(w, uid)
        choices = [
            (path, _path_title(d, path))
            for path, pid in d.model.owners.items()
            if self.graph[pid]["components"]
        ]
        self.field("parent", parent, list(_distinct(choices)) or [("", "No components")])
        self.field(
            "mode",
            "Remove",
            list(
                zip(
                    MODES,
                    (
                        "Remove occurrences",
                        "Suppress instead",
                        "Exclude from pattern",
                        "Remove seed and pattern",
                        "Remove seed, keep copies",
                    ),
                )
            ),
            text="Action",
        )
        self.note = label("")
        self.form.addRow(self.note)
        self.field("shared", False, text="Apply to all uses of this parent")
        self.field("update_arrangements", False, text="Update listed saved arrangements")
        self.field("update_views", False, text="Remove affected exploded steps")
        self.field("disconnect", False, text="Disconnect dependent joint drives")
        self.heading_row = label("Components", "heading")
        self.form.addRow(self.heading_row)
        self.current = None
        self.members = []
        self.decisions = []
        self.targets = None

    def _load(self, parent):
        if self.current == parent:
            return
        self.building = True
        try:
            for key in self.members + self.decisions:
                self.form.removeRow(self.fields.pop(key))
                self.rows.pop(key, None)
                self.initial.pop(key, None)
            self.code = self.d.model.owners[parent]
            part = self.graph[self.code]
            self.components = index(part["components"])
            self.members = list(self.components)
            self.decisions = []
            for cid, title in _distinct([(key, c["name"]) for key, c in self.components.items()]):
                name = title + (" · suppressed" if self.components[cid].get("suppressed") else "")
                self.field(cid, cid in self.chosen, text=name)
            for m in part["mates"]:
                self.decisions.append(m["id"])
                self.field(m["id"], False, text=_pair(self.components, m))
            self.current = parent
            self.chosen = set()
        finally:
            self.building = False

    def prepare(self):
        d = self.d
        parent = self.value("parent")
        self._load(parent)
        ids = {cid for cid in self.members if self.value(cid)}
        mode = self.value("mode")
        key = parent, frozenset(ids), mode
        if key != self.targets:
            self.targets = key
            self.building = True
            try:
                for field in [
                    "shared",
                    "update_arrangements",
                    "update_views",
                    "disconnect",
                    *self.decisions,
                ]:
                    self.set_value(field, False)
                    self.show_field(field, False)
            finally:
                self.building = False
        self.note.setText(
            "Select components under one parent. Part definitions remain available for reuse."
        )
        impact = removal_impact(d, ids, parent=parent, mode=mode, design=self.graph)
        names = [self.components[k]["name"] for k in self.members if k in impact.ids]
        detail = [f"{len(names)} affected here · " + ", ".join(names[:8])]
        if len(impact.uses) > 1:
            labels = [
                title for _, title in _distinct([(k, _path_title(d, k)) for k in impact.uses])
            ]
            detail.append(f"{len(labels)} shared uses · " + ", ".join(labels[:8]))
            self.fields["shared"].setToolTip("\n".join(labels))
        for rows, title in (
            (impact.patterns, "Patterns"),
            (impact.arrangements, "Arrangements"),
            (impact.views, "Exploded views"),
            (impact.drives, "Joint drives"),
        ):
            if rows:
                detail.append(title + " · " + ", ".join(r["name"] for r in rows))
        detail.extend(impact.warnings)
        self.show_field("shared", len(impact.uses) > 1)
        self.show_field("update_arrangements", bool(impact.arrangements))
        self.show_field("update_views", bool(impact.views))
        self.show_field("disconnect", bool(impact.drives))
        decisions = []
        for m in impact.mates:
            mid = m["id"]
            self.show_field(mid, True)
            action = "Suppress" if mode == "Suppress" else "Release"
            self.fields[mid].setText(action + " " + _pair(self.components, m))
            if self.value(mid):
                decisions.append(mid)
        self.note.setText("\n".join(detail))
        return remove_occurrences(
            d,
            ids,
            parent=parent,
            mode=mode,
            release=decisions,
            **{
                k: self.value(k)
                for k in ("shared", "update_arrangements", "update_views", "disconnect")
            },
        )

    def status(self, change):
        before = len(self.d.model.world) - 1
        after = len(change.model.world) - 1
        return f"Active occurrences {before} → {after} · definitions retained"

    def take(self, path):
        parent, _, cid = path.partition("@")[0].rpartition("/")
        if parent != self.current:
            self.set_value("parent", parent)
        if parent == self.current and cid in self.members:
            self.set_value(cid, not self.value(cid))


class ReparentTask(Task):
    def __init__(self, w):
        super().__init__(w, "reparent", apply=False)
        d = self.d
        self.source, chosen = _selection(w, None)
        self.graph = d.design
        self.p = self.graph[d.model.owners[self.source]]
        self.components = index(self.p["components"])
        self.form.addRow(label("From " + _path_title(d, self.source)))
        options = [("!", "Select assembly")]
        for path in targets(d, self.source):
            options.append((path, _path_title(d, path)))
        self.field("destination", "!", list(_distinct(options)), text="New parent")
        self.field("copy", False, text="Copy with internal constraints")
        self.field("shared", False, text="Apply to all shared uses")
        self.field("arrangements", False, text="Transfer saved arrangement entries")
        self.effects = label("")
        self.form.addRow(self.effects)
        self.members = []
        self.form.addRow(label("Components in the source assembly", "heading"))
        choices = [
            (c["id"], c["name"])
            for c in self.p["components"]
            if c["id"] in d.model.at(self.source).poses
        ]
        for cid, name in _distinct(choices):
            self.field(cid, cid in chosen, text=name)
            self.members.append(cid)
        self.resolve = label("")
        self.form.addRow(self.resolve)
        for m in self.p["mates"]:
            mid = m["id"]
            self.field(mid, False, text="Release " + _pair(self.components, m))
            self.field("peer_" + mid, "", [("", "Choose another occurrence")], text="New reference")
        self.last_selection = None
        self.info = None

    def _reset(self, key):
        if key == self.last_selection:
            return
        self.last_selection = key
        self.building = True
        try:
            self.effects.setText(
                "Select a parent and one or more source components. A pattern seed includes its driven members."
            )
            self.resolve.setText("")
            for field in ("shared", "arrangements"):
                self.set_value(field, False)
                self.show_field(field, False)
            for m in self.p["mates"]:
                mid = m["id"]
                self.set_value(mid, False)
                self.show_field(mid, False)
                self.show_field("peer_" + mid, False)
                self.fields["peer_" + mid].clear()
            self.info = None
            parent, ids, copy = key
            self.info = transfer_impact(
                self.d, ids, parent, source=self.source, copy=copy, design=self.graph
            )
            for m in self.info.external:
                mid = m["id"]
                options = self.info.options[mid]
                self.fields[mid].setText(
                    ("Omit " if copy else "Release ") + _pair(self.components, m)
                )
                self.show_field(mid, True)
                if options:
                    control = self.fields["peer_" + mid]
                    control.addItem("Choose matching occurrence", "")
                    for cid, name in _distinct(options):
                        control.addItem(name, cid)
        except ValueError:
            self.last_selection = None
            raise
        finally:
            self.building = False

    def prepare(self):
        parent = self.value("destination")
        ids = frozenset(k for k in self.members if self.value(k))
        copy = self.value("copy")
        self._reset((parent, ids, copy))
        plan = self.info
        self.show_field("shared", bool(plan.affected))
        self.show_field("arrangements", bool(plan.arrangements))
        effect = [
            f"{len(plan.ids)} components · {len(plan.internal)} internal or parent constraints"
        ]
        if plan.patterns:
            effect.append("Includes " + ", ".join(r["name"] for r in plan.patterns))
        if plan.affected:
            labels = [
                name for _, name in _distinct([(p, _path_title(self.d, p)) for p in plan.affected])
            ]
            effect.append(f"{len(labels)} shared uses · " + ", ".join(labels[:8]))
            self.fields["shared"].setToolTip("\n".join(labels))
        if plan.arrangements:
            effect.append(
                "Matching arrangement names merge · "
                + ", ".join(a["name"] for a in plan.arrangements)
            )
        self.effects.setText("\n".join(effect))
        self.resolve.setText(
            "Resolve each external pair. Choose an equivalent reference where available or explicitly release the constraint."
            if plan.external
            else ""
        )
        release = []
        mapping = {}
        for m in plan.external:
            mid = m["id"]
            omit = self.value(mid)
            opts = plan.options[mid]
            self.show_field("peer_" + mid, bool(opts) and not omit)
            if omit:
                release.append(mid)
            elif opts and self.value("peer_" + mid):
                mapping[mid] = self.value("peer_" + mid)
        return reparent(
            self.d,
            ids,
            parent,
            source=self.source,
            detach=release,
            mapping=mapping,
            shared=self.value("shared"),
            copy=copy,
            arrangements=self.value("arrangements"),
        )

    def take(self, path):
        path = path.split("@")[0]
        owner, _, cid = path.rpartition("/")
        if owner == self.source and cid in self.members and self.active != "destination":
            self.set_value(cid, not self.value(cid))
        else:
            self.set_value("destination", path)

    def status(self, c):
        action = "Copy" if self.value("copy") else "Move"
        return action + " ready · world poses match at the selected parent"
