"""Publish, consume and repair part inputs without leaving the displayed assembly."""

from PySide6.QtWidgets import QListWidget
from PySide6.QtCore import Qt
from assembly import links
from core.design import index
from core.topology import display_name
from ui.editor import button, label, row, combo
from ui.task import Task


def path_options(doc):
    return [
        (p, doc.model.label(p) if p else doc.design["root"]["name"] + " · Root")
        for p in doc.model.world
    ]


def items(doc, owner, *, expressions=False):
    p = doc.design[owner]
    state = doc.model.parts[owner]
    names = {uid: n["name"] for uid, n in doc.nodes.items()}
    names.update({r["id"]: r["name"] for r in p["features"]})
    for fid in state.shapes:
        yield fid, names[fid] + (" · Earlier" if fid not in state.outputs else "")
    for key in state.frames:
        who, _, child = key.partition(".")
        if who == "ABS" or who not in names:
            continue
        yield key, names[who] + (" · " + display_name(child) if child else "")
    if expressions:
        for name in doc.meta["parameters"]:
            yield "=" + name, "Expression · " + name


class PublishTask(Task):
    def __init__(self, w, uid):
        super().__init__(w, "product_interface", apply=False)
        self.interfaces = index(self.d.design[self.d.target].get("interfaces", []))
        self.field("action", "Publish", ["Publish", "Update", "Remove"])
        self.field(
            "publication",
            "",
            [("", "Select")] + [(k, r["name"]) for k, r in self.interfaces.items()],
        )
        self.field("name", "")
        opts = [("", "Select reference")] + list(items(self.d, self.d.target, expressions=True))
        self.field("item", uid if uid in dict(opts) else "", opts, text="Expose")
        self.last = None
        self.form.addRow(
            label(
                "Name a feature, datum or expression that other parts can use. Changes to a published reference update its users."
            )
        )

    def take(self, uid):
        self.set_value("item", uid.split(":")[0])

    def prepare(self):
        action = self.value("action")
        self.show_field("publication", action != "Publish")
        self.show_field("item", action != "Remove")
        self.show_field("name", action != "Remove")
        key = None if action == "Publish" else self.value("publication")
        if action != "Publish" and not key:
            raise ValueError("Choose a publication")
        if key != self.last and key:
            r = self.interfaces[key]
            self.building = True
            self.set_value("name", r["name"])
            self.set_value("item", r["item"])
            self.building = False
        self.last = key
        return links.publish(
            self.d, self.value("name"), self.value("item"), uid=key, remove=action == "Remove"
        )


class LinkTask(Task):
    def __init__(self, w, kind, uid=None):
        super().__init__(w, kind, apply=False)
        self.locally = {
            rec["id"]: rec
            for owner, rec in links.associations(self.d)
            if owner == self.d.target and rec["args"].get("context")
        }
        self.edit = kind == "relink"
        if self.edit:
            self.field(
                "link",
                uid if uid in self.locally else "",
                [("", "Choose association")] + [(k, r["name"]) for k, r in self.locally.items()],
            )
        self.field("name", "")
        self.field("published", kind == "interface_linker", text="Published inputs only")
        self.show_field("published", self.edit)
        options = [("!", "Choose part")] + [
            (p, t) for p, t in path_options(self.d) if self.d.model.owners[p] != self.d.target
        ]
        self.field("path", options[1][0] if len(options) > 1 else "!", options, text="Source part")
        self.field("item", "", [], text="Source")
        self.field("detail", "", [], text="Subelement")
        self.field("construction", True, text="Construction reference")
        self.field("snapshot", False, text="Independent geometry snapshot").setToolTip(
            "Capture an exact copy at its current position. This copy will not follow edits."
        )
        self.show_field("snapshot", False)
        self.field("verified", False, text="Use this replacement source")
        self.show_field("verified", self.edit)
        self.last_owner = None
        self.last_item = None
        self.last_link = None
        self.automatic_name = ""
        self.restore = None
        self.choice = None
        self.form.addRow(
            row(
                button("Pick a face", lambda: self.pick("face")),
                button("Pick an edge", lambda: self.pick("edge")),
            )
        )
        self.original_filter = w.filter.currentData()
        self.form.addRow(
            label(
                "Select geometry in the displayed part. Construction references drive features and are omitted from STEP."
            )
        )
        if not self.edit and "@" in w.view.selected:
            self.take(w.view.selected)

    def start(self):
        super().start()
        if not self.edit and "@" in self.window.view.selected:
            self.take(self.window.view.selected)

    def pick(self, kind):
        self.window.display()
        self.window.set_filter(kind)
        self.window.prompt.setText("Pick a " + kind + " in another occurrence")

    def take(self, uid):
        path, _, sub = uid.partition("@")
        if path not in self.d.model.world or self.d.model.owners[path] == self.d.target:
            return
        if not self.set_value("path", path) or self.value("published"):
            return
        feature, _, detail = sub.partition(":")
        if feature and self.set_value("item", feature):
            if detail and not self.set_value("detail", detail):
                self.invalid("Select an unambiguous face or edge")
            elif not detail:
                self.set_value("detail", "")

    def reset_fields(self):
        if self.edit:
            key = self.value("link")
            if key not in self.locally:
                raise ValueError("Choose a link in this work part")
            if key != self.last_link:
                rec = self.locally[key]
                args = rec["args"]
                pairs = links.occurrence_pairs(self.d.model, self.d.target, args)
                preferred = links.preferred_pair(pairs, self.d.work)
                path = preferred[0] if preferred else "!"
                self.last_link = key
                self.set_value("name", rec["name"])
                self.set_value("path", path)
                self.set_value("construction", bool(rec.get("construction")))
                self.set_value("published", bool(args.get("interface")))
                self.set_value("verified", False)
                self.restore = (args.get("interface", args["feature"]), args)
                self.last_owner = None
        path = self.value("path")
        if path not in self.d.model.owners:
            raise ValueError("Select a source in a different part")
        owner = self.d.model.owners[path]
        published = self.value("published")
        p = self.d.design[owner]
        if self.last_owner != (owner, published):
            self.last_owner = owner, published
            self.last_item = None
            opts = (
                [(r["id"], r["name"]) for r in p.get("interfaces", [])]
                if published
                else list(items(self.d, owner))
            )
            box = self.fields["item"]
            box.clear()
            box.addItem("Choose a publication" if published else "Select geometry", "")
            for k, v in opts:
                box.addItem(v, k)
            if self.restore:
                self.set_value("item", self.restore[0])
            elif len(opts) == 1:
                self.set_value("item", opts[0][0])
        key = self.value("item")
        entry = index(p.get("interfaces", [])).get(key) if published else None
        ref = entry["item"] if entry else key
        self.show_field("detail", False)
        self.show_field("construction", False)
        self.show_field("snapshot", False)
        if not ref:
            raise ValueError("Choose a published input" if published else "Select source geometry")
        kind = links.member_kind(self.d, owner, ref)
        shape = self.d.model.parts[owner].shapes.get(ref)
        self.show_field("detail", shape is not None and not published)
        self.show_field("construction", shape is not None)
        self.show_field("snapshot", not self.edit and shape is not None)
        if (owner, key) != self.last_item:
            self.last_item = owner, key
            title = self.fields["item"].currentText()
            if not self.value("name") or self.value("name") == self.automatic_name:
                self.automatic_name = (
                    ("Linked_" + ref[1:]) if kind == "expression" else title[:85] + " · Link"
                )
                self.set_value("name", self.automatic_name)
            box = self.fields["detail"]
            box.clear()
            box.addItem("Whole feature", "")
            if shape is not None and not published:
                # Creation of exact selectors is deferred to the actual pick.
                for prefix, count in (("Face", len(shape.Faces)), ("Edge", len(shape.Edges))):
                    for n in range(1, count + 1):
                        sub = prefix + str(n)
                        box.addItem(sub, sub)
                if self.restore:
                    from core.geometry_datums import face_by_token, edge_by_token

                    args = self.restore[1]
                    for prefix, fn, objects in (
                        ("Face", face_by_token, shape.Faces),
                        ("Edge", edge_by_token, shape.Edges),
                    ):
                        token = args.get(prefix.lower() + "_token")
                        if token:
                            selected = fn(shape, token)
                            for n, obj in enumerate(objects, 1):
                                if obj.isSame(selected):
                                    self.set_value("detail", prefix + str(n))
                                    break
            self.restore = None
        return path, key

    def prepare(self):
        self.building = True
        try:
            path, key = self.reset_fields()
        finally:
            self.building = False
        if self.edit:
            choice = (path, key, self.value("detail"), self.value("published"))
            if self.choice != choice:
                self.choice = choice
                self.building = True
                self.set_value("verified", False)
                self.building = False
            if not self.value("verified"):
                raise ValueError("Review the new source and confirm replacement")
        return links.link(
            self.d,
            self.value("name"),
            path,
            key,
            interface=key if self.value("published") else None,
            subname=self.value("detail") or "",
            uid=self.value("link") if self.edit else None,
            snapshot=self.form.isRowVisible(self.fields["snapshot"]) and self.value("snapshot"),
            construction=self.value("construction"),
        )

    def status(self, c):
        if not c.uid:
            return "Published expression will drive this part"
        state = c.model.parts[self.d.target]
        body = state.shapes.get(c.uid)
        if body is not None:
            mode = "Independent snapshot" if self.value("snapshot") else "Local geometry"
            return f"{mode} · {len(body.Solids)} solids · {len(body.Faces)} faces · {len(body.Edges)} edges"
        return "Linked reference · " + self.value("name")

    def dispose(self):
        self.window.set_filter(self.original_filter)


class AssociationTask(Task):
    def __init__(self, w):
        super().__init__(w, "associations", apply=False)
        self.list = QListWidget()
        self.form.addRow(self.list)
        self.info = label("")
        self.form.addRow(self.info)
        self.rows_data = list(links.associations(self.d))
        self.list.currentRowChanged.connect(self.describe)
        self.uses = combo([])
        self.form.addRow("Occurrence", self.uses)
        self.uses.currentIndexChanged.connect(self.show_path)
        self.pairs = []
        self.form.addRow(row(button("Relink", self.relink), button("Go to source", self.follow)))
        self.form.addRow(button("Synchronize all", self.sync))
        graph = self.d.design
        for owner, r in self.rows_data:
            src = graph.get(r["args"]["definition"], {})
            self.list.addItem(
                graph[owner]["name"] + " / " + r["name"] + "  ←  " + src.get("name", "Missing")
            )
        for owner, p in graph.items():
            for param in p.get("linked_parameters", []):
                publisher = graph[param["source"]]
                item = index(publisher.get("interfaces", []))[param["interface"]]["item"]
                args = dict(definition=param["source"], feature=item, entry_kind="expression")
                self.rows_data.append((owner, dict(name=param["name"], args=args)))
                self.list.addItem(p["name"] + " / " + param["name"] + " · expression")
        self.list.setCurrentRow(0)
        self.ok.hide()
        self.cancel.setText("Close")

    def refresh(self):
        self.feedback.setText(str(self.list.count()) + " associations in this project")
        self.describe(self.list.currentRow())

    def describe(self, n):
        self.pairs = []
        self.uses.clear()
        self.form.setRowVisible(self.uses, False)
        if n < 0 or n >= len(self.rows_data):
            self.info.setText(
                "Expressions update with the named parameters." if n >= 0 else "No linked geometry."
            )
            return
        owner, rec = self.rows_data[n]
        a = rec["args"]
        model = self.d.model
        src = model.parts.get(a["definition"])
        good = bool(src and (a["feature"] in src.shapes or a["feature"] in src.frames))
        status = "Suppressed" if rec.get("suppressed") else "Current" if good else "Missing source"
        self.state = (
            rec["name"] + " ← " + a["feature"][1:]
            if a.get("entry_kind") == "expression"
            else status
        )
        self.pairs = links.occurrence_pairs(model, owner, a)
        preferred = links.preferred_pair(self.pairs, self.d.work)
        self.uses.addItem("Choose an occurrence", -1)
        for i, (origin, target) in enumerate(self.pairs):
            name = model.label(origin)
            if target is not None:
                name += " → " + model.label(target)
            if len(self.pairs) > 1:
                name = f"{i + 1} · " + name
            self.uses.addItem(name, i)
            self.uses.setItemData(i + 1, origin + " → " + (target or ""), Qt.ToolTipRole)
        self.form.setRowVisible(self.uses, len(self.pairs) > 1)
        if preferred:
            self.uses.setCurrentIndex(self.pairs.index(preferred) + 1)
        self.show_path()

    def selected_pair(self):
        index = self.uses.currentData()
        return (
            self.pairs[index] if isinstance(index, int) and 0 <= index < len(self.pairs) else None
        )

    def show_path(self, *_):
        if not self.pairs:
            self.info.setText("Source occurrence unavailable")
            return
        pair = self.selected_pair()
        if not pair:
            self.info.setText(f"{self.state} · Select one of {len(self.pairs)} uses")
            return
        source, target = pair
        model = self.d.model
        where = model.label(source)
        if source in model.unloaded:
            where += " (unloaded)"
        if target is not None:
            where += " → " + model.label(target)
        self.info.setText(self.state + " · " + where)

    def switch(self, path):
        w = self.window
        if w.display_root and path != w.display_root and not path.startswith(w.display_root + "/"):
            self.feedback.setText("Return to Previous Display to reach this occurrence")
            return False
        w.cancel()
        w.switch_work(path)
        return self.d.work == path

    def relink(self):
        n = self.list.currentRow()
        if not 0 <= n < len(self.rows_data):
            return
        owner, r = self.rows_data[n]
        pair = self.selected_pair()
        if not pair or pair[1] is None:
            self.feedback.setText("Choose an in-context link and its destination occurrence")
            return
        w = self.window
        if not self.switch(pair[1]):
            return
        w.select(r["id"])
        w.command("relink")

    def follow(self):
        n = self.list.currentRow()
        if not 0 <= n < len(self.rows_data):
            return
        owner, r = self.rows_data[n]
        pair = self.selected_pair()
        if pair is None:
            self.feedback.setText("Choose a specific source occurrence")
            return
        w = self.window
        if self.switch(pair[0]):
            key = r["args"]["feature"]
            if key.startswith("="):
                w.prompt.setText("Published expression · " + key[1:])
            else:
                w.select(key)

    def sync(self):
        try:
            self.d.commit(self.d.plan_design(self.d.design))
            self.window.sync()
            self.feedback.setText("All associations were recomputed")
        except (ValueError, RuntimeError) as exc:
            self.invalid(exc)
