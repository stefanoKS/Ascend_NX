"""Review constraints, display choices and solved placements during replacement."""

from collections import defaultdict
from PySide6.QtCore import QSignalBlocker
from assembly import actions
from assembly.constraints.constraint_refs import edge_kind, picked
from assembly.constraints.relations import category, labels, replacement, replacement_scope
from assembly.components.replacement import POLICIES, affected, impact, moved, overrides
from core.design import index
from core.topology import display_name, named_axis
from ui.editor import label
from ui.commands.applications.structure_tasks import _distinct


def describe(key, names):
    uid, _, role = key.partition(".")
    title = names.get(uid, uid)
    if edge_kind(key):
        role = edge_kind(key)
    return title + (" · " + display_name(role) if role else "")


def positions(records):
    return ", ".join(m["name"] for m in records)


class Transfer:
    def __init__(self, p):
        self.p = p
        self.keys = []
        self.notes = []
        self.kind = {}
        self.required = {}
        self.ids = set()
        self.mates = {}
        self.chosen = {}
        self.issues = []
        self.authorized = {}
        self.pick = None
        self.pending = []
        p.path_colors = {}
        p.field("keep_poses", False, text="Keep current positions").setToolTip(
            "Block this replacement if a placement in its parent assembly changes."
        )
        p.field("reference_set", "match", [("match", "Match existing by name")], text="Display set")
        p.field("update_arrangements", False, text="Update saved arrangements")
        p.field("disconnect", False, text="Disconnect dependent drives")
        self.effects = label("")
        p.form.addRow(self.effects)
        self.solved = label("")
        p.form.addRow(self.solved)

    def clear(self):
        p = self.p
        self.end_pick()
        self.pending.clear()
        if p.active in self.keys:
            p.active = ""
        for key in self.keys:
            p.form.removeRow(p.fields.pop(key))
            p.rows.pop(key, None)
            p.initial.pop(key, None)
        for note in self.notes:
            p.form.removeRow(note)
        self.notes.clear()
        self.keys.clear()
        self.kind.clear()
        self.required.clear()
        self.authorized.clear()
        self.effects.clear()
        p.form.setRowVisible(self.effects, False)
        p.show_field("update_arrangements", False)
        p.show_field("disconnect", False)
        self.ids = set()
        self.mates = {}
        p.mapping_keys = {}
        p.show_field("reference_set", False)
        p.replacement_note.setText("Select a component and a different replacement definition.")

    def note(self, text):
        widget = label(text)
        self.notes.append(widget)
        self.p.form.addRow(widget)

    def candidate(self):
        p = self.p
        if p.staged is not None and p.value("definition") == p.staged.definition:
            return p.staged

    def populate(self, cid, pid, matching):
        p = self.p
        self.clear()
        if not pid or not cid or pid == p.owner(cid):
            return
        source = self.candidate() or p.d
        nodes = source.nodes
        for owner in (p.owner(cid), pid):
            nodes.update(source.model.parts[owner].geometry_datums)
        uses = p.d.model.uses(p.parent_key)
        self.ids = replacement_scope(p.part, cid, matching)
        members = index(p.part["components"])
        self.mates = affected(p.part, self.ids)
        names_here = [c["name"] for k, c in members.items() if k in self.ids]
        message = [p.d.model.label(p.parent_path) + " · " + ", ".join(names_here[:10])]
        if len(uses) > 1:
            message.append("Shared by " + ", ".join(p.d.model.label(path) for path in uses[:8]))
            p.fields["shared"].setToolTip("\n".join(p.d.model.label(path) for path in uses))
        message.append(f"{len(names_here) * len(uses)} placements across {len(uses)} parent uses")
        assignments = overrides(p.graph, self.ids)
        choices = [("match", "Match existing by name"), ("full", "Full model")]
        sets = sorted(name for owner, name in source.model.subsets if owner == pid)
        choices.extend(("set:" + name, "Set · " + name) for name in sets)
        p.reset_options("reference_set", choices, "match", {"reference_set": "match"})
        p.show_field("reference_set", bool(assignments or sets))
        if assignments:
            message.append(
                "Existing display sets · "
                + ", ".join(sorted({r["name"] for r in assignments.values()}))
            )
        refs = defaultdict(list)
        for rec, ref, match_key in replacement(
            source, cid, pid, parent=p.parent_path, matching=matching
        ):
            refs[rec["id"]].append((rec, ref, match_key))
        if refs:
            message.append(
                "Choose a replacement role below or focus its field and pick a face or edge on the replacement."
            )
        if self.mates:
            message.append("Keep retains the current state. Release removes the constraint.")
        p.replacement_note.setText("\n".join(message))
        names = labels(source, pid)
        original = labels(p.d, p.owner(cid))
        state = source.model.parts[pid]
        frames = state.frames
        options = defaultdict(list)
        for key in frames:
            options[category(nodes, key)].append((key, describe(key, names)))
        for mid in dict.fromkeys([*self.mates, *refs]):
            if mid in self.mates:
                m = self.mates[mid]
                source = members[m["moving"]]["name"]
                target = members[m["reference"]]["name"] if m["reference"] else "Parent"
                state = " · suppressed" if m.get("suppressed") else ""
                self.note(f"{m['name']} · {m['kind']}{state}\n{source} ↔ {target}")
                key = "policy_" + mid
                self.keys.append(key)
                p.field(key, "Keep", POLICIES, text="Constraint")
            else:
                self.note(refs[mid][0][0]["name"] + " · Required pattern reference")
            for rec, ref, match_key in refs[mid]:
                key = mid + "_" + ref
                kind = category(nodes, rec[ref])
                choices = options[kind]
                if ref == "station":
                    choices = [pair for pair in choices if named_axis(pair[0].partition(".")[2])]
                if rec.get("kind") == "Fit":
                    from assembly.constraints.fit import walls

                    choices = [(role, wall.label) for role, wall in walls(state).items()]
                title = {
                    "local": "Moving",
                    "remote": "Reference",
                    "local2": "Moving 2",
                    "remote2": "Reference 2",
                    "about": "Angle axis",
                    "seat": "Seat",
                    "station": "Seed axis",
                }[ref]
                self.note(title + " was " + describe(rec[ref], original))
                self.keys.append(key)
                self.kind[key] = kind
                self.required[key] = rec["name"] + " · " + title
                box = p.field(
                    key, match_key, [("", "Match " + kind), *_distinct(choices)], text="Use " + kind
                )
                box.setToolTip(title + " · " + rec["name"] + "\n" + describe(rec[ref], original))
                p.mapping_keys[key] = (mid, ref)

    def refresh(self, cid):
        p = self.p
        self.issues = []
        p.path_colors = {}
        self.solved.clear()
        p.form.setRowVisible(self.solved, False)
        p.show_field("shared", len(p.d.model.uses(p.parent_key)) > 1)
        pair = (cid, p.value("definition"), p.value("matching"))
        if p.replacement_pair != pair:
            p.replacement_pair = None
            self.populate(*pair)
            p.replacement_pair = pair
        self.chosen = {mid: p.value("policy_" + mid) for mid in self.mates}
        self.pending = []
        for key, (mid, _) in p.mapping_keys.items():
            retained = self.chosen.get(mid) != "Release"
            if retained and not p.value(key):
                self.pending.append(key)
            p.show_field(key, retained)
        missing = [self.required[key] for key in self.pending]
        effects = [f"Match {len(missing)} references", *missing] if missing else []
        if len(missing) == 1:
            effects[0] = "Match this reference"
        arranged, drives = impact(p.part, self.chosen)
        for field, items, description in (
            ("update_arrangements", arranged, "Remove released constraints from"),
            ("disconnect", drives, "Disconnect drives on"),
        ):
            affected_ids = (
                tuple(item.get("id", item["name"]) for item in items),
                tuple(k for k, v in self.chosen.items() if v == "Release"),
            )
            if self.authorized.get(field) != affected_ids:
                with QSignalBlocker(p.fields[field]):
                    p.set_value(field, False)
                self.authorized[field] = affected_ids
            p.show_field(field, bool(items))
            if items:
                effects.append(description + " · " + positions(items))
        self.effects.setText("\n".join(effects))
        p.form.setRowVisible(self.effects, bool(effects))

    def plan(self, v):
        p = self.p
        mapping = {
            pair: v[k]
            for k, pair in p.mapping_keys.items()
            if self.chosen.get(pair[0]) != "Release"
        }
        choice = v["reference_set"]
        choice = {"match": None, "full": ""}.get(choice, choice.removeprefix("set:"))
        change = actions.replace(
            p.d,
            v["moving"],
            v["definition"],
            mapping,
            parent=p.parent_path,
            matching=v["matching"],
            shared=v["shared"],
            decisions=self.chosen,
            update_arrangements=v["update_arrangements"],
            disconnect=v["disconnect"],
            reference_set=choice,
            keep_poses=v["keep_poses"],
            candidate=self.candidate(),
        )
        self.end_pick()
        delta = list(moved(p.d, change, p.parent_key))
        changed = {k for k, _, _ in delta}
        for path in p.d.model.uses(p.parent_key):
            for k in self.ids | changed:
                full = "/".join(filter(None, (path, k)))
                p.path_colors[full] = (0.97, 0.53, 0.17) if k in changed else (0.08, 0.68, 0.61)
        details = ["Teal · replaced in place"]
        if delta:
            details.append("Orange · changed placement in parent")
            details.extend(
                f"{p.cs[k]['name']} · {shift:.6g} mm, {turn:.6g}°" for k, shift, turn in delta
            )
        for key, row in change.model.annotations.items():
            existing = p.d.model.annotations.get(key, {}).get("issues", ())
            self.issues.extend(
                row["name"] + " · " + msg for msg in row["issues"] if msg not in existing
            )
        if self.issues:
            details.extend(["Review affected 3D annotations", *self.issues])
        self.solved.setText("\n".join(details))
        p.form.setRowVisible(self.solved, True)
        return change

    def end_pick(self):
        if self.pick:
            p = self.p
            selected = p.window.view.selected.partition("@")[0]
            if self.pick.uid in selected.split("/"):
                p.window.view.selected = "/".join(filter(None, (p.parent_path, p.value("moving"))))
            self.pick = None

    def show_source(self):
        p = self.p
        source = self.candidate()
        cid = p.value("moving")
        if (
            not source
            or not self.pending
            or cid not in self.ids
            or p.epoch != (p.d.owner, p.d.revision, p.d.work)
            or self.ids.intersection(p.d.work.split("/"))
            or (not p.value("shared") and len(p.d.model.uses(p.parent_key)) > 1)
        ):
            self.end_pick()
            return
        if not source.model.parts[source.definition].outputs:
            self.end_pick()
            return
        try:
            if self.pick is None:
                self.pick = source.for_picking(p.d, p.parent_path, cid)
            if p.active not in self.pending:
                p.active = self.pending[0]
            p.window.display(self.pick)
            p.feedback.setText(
                p.feedback.text()
                + "\nPicking geometry only · original position\n"
                + self.required[p.active]
            )
        except (KeyError, ValueError, RuntimeError, ArithmeticError) as exc:
            self.end_pick()
            p.feedback.setText(p.feedback.text() + "\nUse the named roles. " + str(exc))

    def summary(self):
        counts = {s: sum(1 for x in self.chosen.values() if x == s) for s in POLICIES}
        text = (
            "\n" + " · ".join(f"{name} {counts[name]}" for name in POLICIES) if self.chosen else ""
        )
        if self.issues:
            text += "\nReview 3D annotation issues · " + str(len(self.issues))
        return text

    def take(self, path, item):
        p = self.p
        if p.active == "definition" and path in p.d.model.owners:
            if not p.set_value("definition", p.d.model.owners[path]):
                p.set_value("definition", "")
                p.invalid("Choose a definition outside the parent chain")
            return True
        key = p.active
        if key not in p.mapping_keys:
            return False
        mid, ref = p.mapping_keys[key]
        pid = p.value("definition")
        try:
            preview = p.change or self.pick
            visible = preview.model if preview else p.d.model
            if visible.owners.get(path) != pid:
                raise ValueError("Pick an occurrence of the replacement definition")
            target = visible.parts[pid]
            if visible.at(path) is not target:
                raise ValueError("Use the named role for an installed variant")
            fid, _, sub = item.partition(":")
            if self.mates.get(mid, {}).get("kind") == "Fit":
                from assembly.constraints.fit import picked_axis

                role = picked_axis(target, fid, sub)
            elif self.kind[key] in ("axis", "plane"):
                kind = self.mates.get(mid, {}).get("kind")
                pick_type = (
                    ("Concentric" if kind == "Concentric" else "Coaxial")
                    if self.kind[key] == "axis"
                    else "Align"
                )
                role = picked(target, fid, sub, pick_type)
            else:
                role = item
            box = p.fields[key]
            if edge_kind(role) and ref not in ("seat", "station") and box.findData(role) < 0:
                box.addItem(
                    describe(role, labels(self.candidate() or p.d, pid)) + " · " + sub, role
                )
            if not p.set_value(key, role):
                raise ValueError("Choose a compatible " + self.kind[key] + " on the replacement")
            p.refresh()
        except (KeyError, RuntimeError, ValueError) as exc:
            p.set_value(key, "")
            p.invalid(exc)
        return True
