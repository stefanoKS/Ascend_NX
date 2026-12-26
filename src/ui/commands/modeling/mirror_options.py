"""Options for a mirrored occurrence or a set of siblings in one transaction."""

from PySide6.QtWidgets import QListWidget

from assembly.components.mirrors import METHODS, GENERATED, mirror
from core.topology import display_name
from core.units import UNITS
from ui.editor import button, label, row
from ui.commands.applications.structure_tasks import _distinct


class Options:
    def __init__(self, p, chosen, definitions):
        self.panel = p
        item = p.cs.get(chosen, {})
        self.rule = item.get("mirror_rule", {})
        self.uid = chosen if self.rule else ""
        self.initial = self.rule
        self.extra = {}
        self.relevant = set()
        self.rows = {}
        if self.rule:
            p.set_value("moving", self.rule["source"])
            p.fields["moving"].setEnabled(False)
            p.form.addRow(
                label(
                    "Edit this mirror placement. Clear Follow source position to release it at the previewed pose."
                )
            )
        p.field("name", item["name"] if self.uid else "").setPlaceholderText(
            "Use source name + mirror"
        )
        p.field(
            "plane",
            self.rule.get("plane", "ABS.YZ"),
            p.window.frame_options("plane"),
            text="Mirror plane",
        )
        p.field("method", self.rule.get("method", "Reuse"), METHODS)
        p.field(
            "existing",
            self.rule.get("target_part", ""),
            [("", "Select opposite part"), *list(_distinct(definitions))],
            text="Use part",
        )
        p.field("source_frame", "", [], text="Source frame")
        p.field("target_frame", "", [], text="Opposite frame")
        p.field(
            "normal",
            self.rule.get("normal", "X"),
            [("X", "X · local YZ"), ("Y", "Y · local ZX"), ("Z", "Z · local XY")],
            text="Derive direction",
        )
        p.field("follow", bool(self.uid), text="Follow source position")
        p.field("copy_sets", True, text="Copy reference sets").setToolTip(
            "Keep assignments on reused components. Newly generated hands copy the current "
            "sets and assignments. Clear to show the full model. Existing hands keep their own sets."
        )
        self.hint = label("")
        p.form.addRow(self.hint)
        self.others = None
        if not self.uid and len(p.cs) > 1:
            self.others = QListWidget()
            self.others.setMaximumHeight(105)
            self.others.itemClicked.connect(self.inspect)
            self.tools = row(
                button("Add or update", self.add), button("Remove from set", self.drop)
            )
            self.extra = {cid: "Reuse" for cid in p.cs if cid in p.selected and cid != chosen}
            p.field("several", bool(self.extra), text="Include other components")
            p.field(
                "other",
                "",
                [
                    ("", "Select sibling"),
                    *list(_distinct([(k, c["name"]) for k, c in p.cs.items()])),
                ],
                text="Additional part",
            )
            p.field("other_method", "Reuse", METHODS[:3], text="Its method")
            p.form.addRow(self.tools)
            p.form.addRow(self.others)
            self.refresh()
        p.field("remap", False, text="Map constraints to new references")
        self.relations = label("")
        p.form.addRow(self.relations)

    def refresh(self):
        self.others.clear()
        for key, method in self.extra.items():
            self.others.addItem(self.panel.cs[key]["name"] + " · " + method)

    def inspect(self, item):
        k = list(self.extra)[self.others.row(item)]
        self.panel.set_value("other", k)
        self.panel.set_value("other_method", self.extra[k])

    def add(self):
        p = self.panel
        k = p.value("other")
        if not k or k == p.value("moving"):
            p.invalid(ValueError("Select a different sibling to add"))
            return
        self.extra[k] = p.value("other_method")
        self.refresh()
        self.others.setCurrentRow(list(self.extra).index(k))
        p.input_changed()

    def drop(self):
        number = self.others.currentRow()
        if number >= 0:
            del self.extra[list(self.extra)[number]]
            self.refresh()
        self.panel.input_changed()

    def target_choices(self, owner):
        p = self.panel
        names = {uid: r["name"] for uid, r in p.nodes.items()}
        names.update({f["id"]: f["name"] for f in p.graph[owner]["features"]})
        names.update(
            {r["key"].partition(".")[0]: r["name"] for r in p.graph[owner].get("hand_anchors", [])}
        )
        choices = []
        for key in p.d.model.parts[owner].frames:
            root, _, part = key.partition(".")
            text = names.get(root, root) + (" · " + display_name(part) if part else "")
            choices.append((key, text))
        return list(_distinct(choices))

    def controls(self):
        from ui.commands.assembly.assembly_tasks import anchor_filter, anchor_type

        p = self.panel
        v = p.value
        cid = v("moving")
        mode = v("method")
        match = mode not in GENERATED
        existing = mode == "Existing hand"
        p.show_field("existing", existing)
        p.show_field("source_frame", match)
        p.show_field("target_frame", match)
        p.show_field("normal", match)
        if cid and match:
            source = p.owner(cid)
            target = v("existing") if existing else source
            p.reset_options("source_frame", self.target_choices(source), "ABS", self.initial)
            p.reset_options(
                "target_frame",
                self.target_choices(target) if target else [("ABS", "ABS")],
                "ABS",
                self.initial,
            )
            self.initial = None
        self.hint.setText(
            "Align the opposite frame with the reflected source frame. Check the part's symmetry and direction in preview."
            if match
            else "Original bodies, nested placements and pattern membership stay linked. Follow source position also retains the outer placement."
            if mode == "Linked hand"
            else "Reflected bodies and internal mates are copied. Pattern members retain their current poses."
        )
        multi = self.others is not None and v("several")
        p.show_field("copy_sets", not self.uid and (not existing or multi))
        if self.others is not None:
            for key in ("other", "other_method"):
                p.show_field(key, multi)
            p.form.setRowVisible(self.tools, multi)
            p.form.setRowVisible(self.others, multi and bool(self.extra))
        selected = {cid, *(self.extra if multi else {})}
        self.relevant = {mid for key in selected for mid in p.moving_mates(key)}
        self.mapping = bool(self.relevant and not self.uid and not v("follow") and not existing)
        p.show_field("remap", self.mapping)
        mapped = self.mapping and v("remap")
        for mid, m in p.mates.items():
            visible = (
                mapped
                and mid in self.relevant
                and m["reference"] not in selected
                and m["kind"] != "Bond"
            )
            if visible and mid not in self.rows:
                self.rows[mid] = []
                choices = p.anchors(m["reference"], anchor_filter(m["kind"]))
                for suffix, key, title in (
                    ("", "remote", ""),
                    ("2", "remote2", " · other side"),
                    ("_about", "about", " · angle axis"),
                ):
                    if not m.get(key):
                        continue
                    field = "map_" + mid + suffix
                    original = m[key]
                    default = original if anchor_type(p.nodes, original) == "plane" else ""
                    options = p.anchors(m["reference"], "axis") if key == "about" else choices
                    p.field(
                        field, default, [("", "Choose reference")] + options, text=m["name"] + title
                    )
                    self.rows[mid].append(field)
            for field in self.rows.get(mid, []):
                p.show_field(field, visible)
        p.form.setRowVisible(self.relations, bool(self.relevant))
        names = ", ".join(m["name"] for mid, m in p.mates.items() if mid in self.relevant)
        self.relations.setText(
            (
                "Map these constraints · "
                if mapped
                else "Source constraints stay on the originals · "
            )
            + names
        )

    def plan(self, v):
        p = self.panel
        cid = v["moving"]
        mapping = None
        if self.mapping and v["remap"]:
            mapping = {
                k[4:]: v[k] for mid in self.relevant for k in self.rows.get(mid, ()) if v.get(k)
            }
        return mirror(
            p.d,
            cid,
            v["plane"],
            v["name"] or p.cs[cid]["name"][:93] + " mirror",
            v["method"],
            mapping=mapping,
            existing=v["existing"],
            source_frame=v["source_frame"],
            target_frame=v["target_frame"],
            normal=v["normal"],
            follow=v["follow"],
            uid=self.uid,
            additional=self.extra if v.get("several") else None,
            copy_sets=v["copy_sets"],
        )

    def summary(self, change):
        p = self.panel
        frame = change.model.parts[p.d.target].poses[change.uid]
        scale = UNITS[p.d.units][0]
        origin = ", ".join(f"{x / scale:.5g}" for x in frame.o)
        direction = ", ".join(f"{x:.4g}" for x in frame.z)
        count = 1 + (len(self.extra) if self.others is not None and p.value("several") else 0)
        return f"\n{count} selected · origin ({origin}) {p.d.units} · Z ({direction})"
