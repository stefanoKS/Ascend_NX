"""Additive picks, whole-set operations and a model-independent candidate preview."""

from fnmatch import fnmatchcase

from PySide6.QtCore import QSignalBlocker, Qt

from .area_pick import marks, targets


class PickSet:
    def __init__(self, window):
        self.w = window
        self.additive = True
        self.members = ()
        self.topology = None
        self.saved = ()
        self.previous = ()
        self.updating = False

    def epoch(self):
        d = self.w.doc
        return d.owner, d.work, d.revision

    def clear(self):
        if self.updating:
            return
        self.members = ()
        self.w.view.group_picks = ()
        self.w.view.group_marks = ()
        self.w.view.update()

    def current(self):
        w = self.w
        if w.editor:
            step = getattr(w.editor, "collector", None)
            if not step or getattr(w.editor, "applied", False):
                return ()
            # Resolve actual picked objects. Path keys may be private tokens,
            # and a section can contain edges on more than one owner.
            if step.family == "section":
                return (step.panel.edge_hover.member_ids
                        if step.field == "section_keys" and not step.another_input() else ())
            if step.family == "explicit":
                return step.members if step.panel.active == "edges" else ()
            if step.family in ("path_input", "composite"):
                return getattr(step, "member_ids", ()) if step.field else ()
            if "target" not in step.panel.fields:
                return ()
            names = step.stops if step.field == "boundary_faces" else step.chosen
            return tuple(step.panel.value("target")+":"+name for name in names)
        if self.members and self.topology == self.epoch() and w.view.selected in self.members:
            return self.members
        return (w.view.selected,) if w.view.selected else ()

    def normalize(self, ids):
        w = self.w
        component = w.view.pick_filter == "component"
        result = []
        for uid in ids:
            if component and uid in w.scene_ids and w.scene_ids[uid].get("path"):
                uid = w.scene_ids[uid]["path"]
            if uid:
                result.append(uid)
        return tuple(dict.fromkeys(result))

    def stamp(self):
        w = self.w
        if self.topology != self.epoch():
            self.clear()
        elif not w.editor and self.members and w.view.selected in self.members:
            self.highlight()

    def highlight(self):
        v = self.w.view
        v.group_picks = self.members if len(self.members)>1 else ()
        v.group_marks = self.group_marks()
        v.update()

    def apply(self, ids, *, append=None, remove=False):
        w = self.w
        incoming = self.normalize(ids)
        append = self.additive if append is None else append
        if w.editor:
            step = getattr(w.editor, "collector", None)
            if not step:
                w.prompt.setText("Use an individual pick for the current input")
                return False
            try:
                step.pick_group(incoming, append=append, remove=remove)
            except (ValueError, KeyError, IndexError, TypeError, RuntimeError) as exc:
                w.prompt.setText(str(exc))
                return False
            return True
        old = self.current()
        if remove:
            discarded = set(incoming)
            picked = tuple(uid for uid in old if uid not in discarded)
        elif append:
            # The last pick is the primary selection, even if it was already in the set.
            extra = set(incoming)
            picked = tuple(uid for uid in old if uid not in extra) + incoming
        else:
            picked = incoming
        self.previous = (self.epoch(), old)
        self.updating = True
        try:
            w.select(picked[-1] if picked else "")
            with QSignalBlocker(w.tree), QSignalBlocker(w.assembly):
                w.tree.clearSelection()
                w.assembly.clearSelection()
                for uid in picked:
                    key = uid.partition(":")[0]
                    item = w.items.get(key) or w.occ_items.get(key.partition("@")[0])
                    if item:
                        item.setSelected(True)
            self.topology = self.epoch()
            self.members = picked
            self.highlight()
            if len(picked)>1 or not picked:
                w.prompt.setText(f"{len(picked)} selected" if picked else "Select an object")
            else:
                w.prompt.setText(w.title_for(picked[-1]))
            return True
        finally:
            self.updating = False

    def visible(self):
        return self.normalize(t.uid for t in targets(self.w, include_features=True))

    def select_all(self):
        return self.apply(self.visible(), append=False)

    def invert(self):
        chosen = set(self.current())
        return self.apply([k for k in self.visible() if k not in chosen], append=False)

    def by_name(self, pattern):
        w = self.w
        query = pattern.strip().casefold()
        if not query:
            return ()
        if not any(c in query for c in "*?["):
            query = "*" + query + "*"
        result = []
        for uid in self.visible():
            key = uid.partition(":")[0]
            row = w.scene_ids.get(key, {})
            feature = row.get("feature", key)
            path = row.get("path", key if key in w.occ_items else "")
            owner = w.doc.model.at(path) if path in w.doc.model.owners else None
            record = owner.outputs.get(feature, {}) if owner else {}
            names = [w.title_for(uid), record.get("name","")]
            if path:
                names.append(w.doc.model.label(path))
            if any(fnmatchcase(title.casefold(),query) for title in names):
                result.append(uid)
        return tuple(result)

    def find(self):
        w = self.w
        items = self.current()
        if not items:
            w.prompt.setText("Select an object to locate it in the navigator")
            return
        key = items[-1].partition(":")[0]
        item = w.items.get(key)
        if not item:
            item = w.occ_items.get(key.partition("@")[0])
        if item:
            if w.full_screen:
                w.full_view.reveal(True)
            w.resources.show_page("part" if item.treeWidget() is w.tree else "assembly")
            item.treeWidget().scrollToItem(item)
            item.setSelected(True)

    def restore(self):
        if self.saved and self.saved[0] == self.epoch() and not self.w.editor:
            allowed = set(self.visible())
            candidates = [k for k in self.saved[1] if k in allowed]
            if candidates:
                self.apply(candidates, append=False)
                return
        self.w.prompt.setText("No previous selection is available for this model and filter")

    def show_candidates(self, ids):
        v = self.w.view
        v.group_preview = marks(self.w, self.normalize(ids),"candidate")
        v.update()

    def group_marks(self):
        return marks(self.w,self.w.view.group_picks)
