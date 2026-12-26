"""Fit selected walls or review nearby pairs before creating a relation."""

from math import degrees

from PySide6.QtCore import Qt

from assembly.constraints import fit, fit_search
from ui.editor import label
from ui.task import Task


def _options(box, items, selected):
    old = box.blockSignals(True)
    box.clear()
    for key, title in items:
        box.addItem(title, key)
        box.setItemData(box.count() - 1, title, Qt.ItemDataRole.ToolTipRole)
    box.setCurrentIndex(max(0, box.findData(selected)))
    box.blockSignals(old)


class FitTask(Task):
    def __init__(self, window, kind, uid=None):
        super().__init__(window, kind, uid, apply=False)
        self.searching = kind == "relation_settings"
        parent = self.d.design[self.d.target]
        current = [
            (c["id"], c["name"]) for c in parent["components"] if c["id"] in self.d.active.poses
        ]
        self.components = dict(current)
        self.fits = {m["id"]: m for m in parent["mates"] if m["kind"] == "Fit"}
        selected = window.selected_id()
        previous = self.fits.get(uid or selected, {})
        cid = selected if selected in self.components else ""
        self.seen = self.last_search = None
        self.subjects = {}
        self.matches = {}
        self.path_colors = {}
        if not self.searching:
            self.field(
                "relation",
                previous.get("id", ""),
                [("", "New fit")]
                + [
                    (k, m["name"] + " · " + self.components.get(m["moving"], "Inactive"))
                    for k, m in self.fits.items()
                ],
            )
            self.field("name", previous.get("name", "Fit"))
        self.field("moving", previous.get("moving", cid), [("", "Choose component"), *current])
        if not self.searching:
            self.field("local", "", [], text="Moving wall")
        self.field("reference", previous.get("reference", ""), [("", "Work Part"), *current])
        if not self.searching:
            self.field("remote", "", [], text="Fixed wall")
            self.field("match", False, text="Match installed diameter")
            self.field("reverse", False, text="Reverse the cylinder axis")
            self.field("lock", False, text="Lock rotation")
            self.form.addRow(
                label(
                    "Pick full cylinder or cone walls. Matching changes the installed diameter "
                    "of a simple pin or bore and preserves its nominal size."
                )
            )
            self.active = "local" if cid else "moving"
            settings = fit_search.DEFAULT
        else:
            settings = parent.get("relation_search", fit_search.DEFAULT)
            self.form.addRow(label("Look for", "heading"))
            for key in fit_search.TYPES:
                self.field("use_" + key, key in settings["kinds"], text=key)
            self.active = "reference" if cid else "moving"
        self.field(
            "linear", settings["linear"], text="Linear limit" if self.searching else "Radius limit"
        )
        self.field("angular", settings["angular"], text="Angle limit")
        if self.searching:
            self.field("pair", "", [("", "Settings only")], text="Add relation")
            self.form.addRow(
                label(
                    "Choose a suggestion to preview it. Settings only retains the filters and "
                    "tolerances for this Work Part."
                )
            )
        self.details = label("")
        self.form.addRow(self.details)
        if not self.searching:
            self._load_relation()
            if not previous and ":Face" in window.view.selected:
                self.take(window.view.selected)

    def _walls(self, key, cid, current=""):
        if self.subjects.get(key) == cid:
            return
        state = fit.state_for(self.d, cid) if cid or key == "remote" else None
        items = fit.walls(state) if state else {}
        _options(
            self.fields[key],
            [("", "Choose wall"), *((k, v.label) for k, v in items.items())],
            current,
        )
        self.subjects[key] = cid

    def _load_relation(self):
        uid = self.value("relation")
        if uid == self.seen:
            self._walls("local", self.value("moving"))
            self._walls("remote", self.value("reference"))
            return
        record = self.fits.get(uid, {})
        building = self.building
        self.building = True
        self.subjects.clear()
        try:
            if record or self.seen is not None:
                for key in ("moving", "reference"):
                    if not self.set_value(key, record.get(key, "")):
                        raise ValueError("Restore the inactive components before editing this fit")
                self.set_value("name", record.get("name", "Fit"))
                self.set_value("linear", record.get("radial_tolerance", "0.1 mm"))
                self.set_value("angular", record.get("angle_tolerance", "1 deg"))
                self.set_value("match", record.get("match_diameter", False))
                for key in ("lock", "reverse"):
                    self.set_value(key, record.get(key, False))
            self._walls("local", self.value("moving"), record.get("local", ""))
            self._walls("remote", self.value("reference"), record.get("remote", ""))
            self.seen = uid
        finally:
            self.building = building

    def take(self, uid):
        sid, _, sub = uid.partition(":")
        path, _, fid = sid.partition("@")
        if not fid and sid in self.d.active.shapes:
            path, fid = self.d.work, sid
        if path == self.d.work:
            cid = ""
        elif path.rpartition("/")[0] == self.d.work and path.rsplit("/", 1)[-1] in self.components:
            cid = path.rsplit("/", 1)[-1]
        else:
            return
        moving = bool(cid) and (self.active in ("moving", "local") or not self.value("moving"))
        key = "moving" if moving else "reference"
        self.set_value(key, cid)
        if not self.searching and sub:
            try:
                wall = fit.picked_axis(fit.state_for(self.d, cid), fid, sub)
            except ValueError as exc:
                self.invalid(exc)
                return
            self.set_value("local" if moving else "remote", wall)
        self.active = "reference" if moving else "moving"

    def _search(self):
        v = self.inputs()
        kinds = [key for key in fit_search.TYPES if v["use_" + key]]
        settings = dict(kinds=kinds, linear=v["linear"], angular=v["angular"])
        limits = fit.tolerance(self.d.result.quantities, v["linear"], v["angular"])
        signature = (v["moving"], v["reference"], settings)
        if self.last_search != signature:
            hits = (
                fit_search.search(self.d, v["moving"], v["reference"], settings)
                if v["moving"]
                else []
            )
            self.matches = {str(i): hit for i, hit in enumerate(hits, 1)}
            choices = [
                (key, key + " · " + h.description.replace("\n", " · "))
                for key, h in self.matches.items()
            ]
            _options(self.fields["pair"], [("", "Settings only"), *choices], "")
            self.last_search = signature
        selected = self.matches.get(self.value("pair"))
        self.details.setText(
            selected.description if selected else "Choose a pair to add a constraint."
        )
        self.summary = f"{len(self.matches)} pairs · {limits[0]:.6g} mm · {degrees(limits[1]):.6g}°"
        return fit_search.plan(
            self.d, settings, moving=v["moving"], reference=v["reference"], selected=selected
        )

    def prepare(self):
        self.details.clear()
        if self.searching:
            return self._search()
        self._load_relation()
        v = self.inputs()
        if not v["moving"] or not v["local"] or not v["remote"]:
            raise ValueError("Select two full walls with distinct, unambiguous axes")
        a = fit.wall(fit.state_for(self.d, v["moving"]), v["local"])
        b = fit.wall(fit.state_for(self.d, v["reference"]), v["remote"])
        self.details.setText(a.label + "\n" + b.label)
        change = fit.constrain(
            self.d,
            v["moving"],
            v["reference"],
            v["local"],
            v["remote"],
            uid=v["relation"],
            name=v["name"],
            linear=v["linear"],
            angular=v["angular"],
            match=v["match"],
            reverse=v["reverse"],
            lock=v["lock"],
        )
        state = change.model.parts[self.d.target]
        self.summary = f"Fit · {state.freedom[v['moving']]} degrees of freedom remaining"
        return change

    def status(self, change):
        return self.summary
