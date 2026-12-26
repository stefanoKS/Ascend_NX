"""Primary Sweep Along Guide paths share the ordered curve rules with Swept."""

from modeling.curve import path_token
from ui.selection.collectors import PICK_ERRORS
from ui.commands.surfaces import swept_rows
from .curve_context import path_input
from .source_rules import PathInputs


class SweepInputs(PathInputs):
    """One primary source per role, plus the existing whole-curve continuations."""
    ordered = True
    fields = ("section", "guide")
    choices = PathInputs.station_choices

    def __init__(self, panel):
        self._init_paths(panel)
        self.rows = {key: panel.swept_rows[key] for key in self.fields}
        self.supports_review = self.show_result = True
        self.rules = {}
        self.options_by_field = {key: {} for key in self.fields}
        self.manual = set()
        self.previous = ""
        self.names = {}
        for key in self.fields:
            tokens = self._keys(key)
            self.rules[key] = "Single" if tokens else "Feature"
            if tokens:
                self._restore(key, tokens[-1])
        panel.curve_context = lambda menu, pos: path_input(self, menu, pos)

    def activate(self):
        if not self.panel.active:
            self.panel.active = "section"
        self.update()

    def _keys(self, key):
        p = self.panel
        return p.swept_keys if key == "section" else p.swept_guide_keys

    def _extras(self, key):
        p = self.panel
        return p.value("chain_" + key) if p.swept_chains[key].isChecked() else []

    def _items(self):
        p, key = self.panel, self.field
        if not key:
            return
        owner = p.value(key)
        if owner and owner in p.d.active.shapes:
            if key == "guide" and p.value("guide_edges"):
                # Point-table guides have their own body-edge picker.
                yield owner, owner, ()
            else:
                for token in self._keys(key) or [""]:
                    yield token or owner, owner, self._members(owner, token)
        for uid in self._extras(key):
            yield uid, uid, self._members(uid, "")

    def take(self, uid):
        p, key = self.panel, self.field
        if not key or not uid:
            return False
        owner = uid.partition(":")[0]
        if (p.swept_chains[key].isChecked() and p.value(key) and owner != p.value(key)
                and not self.first and owner in p.d.active.shapes and not p.d.active.shapes[owner].Faces):
            # Chain appends complete curves in the existing ordered continuation list.
            if self._joined(key):
                self.w.prompt.setText("Turn off Chain before replacing a joined station")
                return True
            return False
        if key not in self.manual and not self._keys(key) and not self.bounded:
            # Preserve preselection, body edge points and ordinary curve picks.
            return False
        return super().take(uid)

    def _joined(self, key):
        return any(token.startswith(path_token.JOINED_PREFIX) for token in self._keys(key))

    def _set_primary(self, owner, tokens, sources):
        p, key = self.panel, self.field
        old = p.building
        p.building = True
        try:
            if key == "section":
                swept_rows._outline_item(p, owner)
                p.swept_outline = owner
            else:
                if not p.set_value("guide", owner):
                    raise ValueError("Choose an eligible guide curve or body")
                p.guide_owner = p.swept_guide_owner = owner
                p.set_value("guide_edges", [])
                p.sweep_opts.pop("guide_refs", None)
            self._keys(key)[:] = tokens
            if sources is not None:
                p.station_sources = sources
        finally:
            p.building = old

    def _write(self, owner, tokens, sources=None):
        p, key = self.panel, self.field
        # A connected replacement path can still fail the sweep itself. Preserve the
        # previous valid chain and let the operator retry the end of the new path.
        prior = None
        if self.first and self._keys(key) and p.change:
            prior = p.value(key), tuple(self._keys(key)), self.sources, self.first
        self._set_primary(owner, tokens, sources)
        self.first = None
        self.pick_generation += 1
        self.show_result = True
        p.input_changed()
        if prior and not p.change:
            error = p.feedback.text()
            old_owner, old_keys, old_sources, start = prior
            self._set_primary(old_owner, old_keys, old_sources)
            self.first = start
            self.show_result = False
            p.input_changed()
            raise ValueError(error)

    def pick_group(self, ids, *, append, remove):
        self.fresh()
        key = self.field
        if not key or not ids:
            raise ValueError("Select a primary section or guide")
        if remove:
            if self.first:
                raise ValueError("Finish the station or remove the first pick")
            self._remove(ids)
            return
        pairs, sources = self._candidates(ids)
        pairs = list(dict.fromkeys(pairs))
        owner = pairs[0][0]
        if any(uid != owner for uid, _ in pairs):
            raise ValueError("Choose one source. Use Chain to add other whole curves")
        tokens = [token for _, token in pairs if token]
        current = self._keys(key)
        if (append and owner == self.panel.value(key) and self.rule == "Single" and tokens
                and not any(path_token.read(token) for token in current)):
            tokens = list(dict.fromkeys((*current, *tokens)))
        used = set()
        for token in tokens:
            if token.startswith(path_token.JOINED_PREFIX) and (self._extras(key)
                    or (key == "guide" and self.panel.value("guide_edges"))):
                raise ValueError("Clear the continuation or body guide points before joining curves")
            edges = self._members(owner, token, sources)
            if used.intersection(edges):
                raise ValueError("Two paths share an edge. Select one connected path")
            used.update(edges)
        self._write(owner, tokens, sources)

    def clear(self, key=None):
        key = key or self.field
        if key not in self.fields:
            return
        self._discard(key)
        self.show_result = False
        self.w.view.selected = ""
        swept_rows._clear(self.panel, key)

    def remove_last(self):
        if self.first:
            self._discard(self.field)
            self._prompt()
            return
        p, key = self.panel, self.field
        if not key:
            return
        if extra := self._extras(key):
            self.pick_generation += 1
            p.set_value("chain_" + key, extra[:-1])
        elif len(self._keys(key)) > 1:
            self._write(p.value(key), self._keys(key)[:-1])
        else:
            self.clear(key)

    def _remove(self, ids):
        p, key = self.panel, self.field
        owner = p.value(key)
        extra = self._extras(key)
        tokens = self._keys(key)
        discard = set()
        for uid in ids:
            source, _, sub = uid.partition(":")
            if source in extra:
                discard.add(source)
                continue
            if source == owner and (not sub or not tokens):
                discard.add(owner)
                continue
            hits = [token for token in tokens if self._matches(uid, owner, self._members(owner, token))]
            if len(hits) != 1:
                raise ValueError("Choose an edge on one selected path")
            discard.add(hits[0])
        if owner in discard or tokens and all(token in discard for token in tokens):
            self.clear(key)
            return
        kept = [uid for uid in extra if uid not in discard]
        if len(kept) != len(extra):
            self.pick_generation += 1
            p.set_value("chain_" + key, kept)
        if discard.intersection(tokens):
            self._write(owner, [token for token in tokens if token not in discard])

    def remove(self, uid):
        try:
            self.fresh()
            if self._is_start(uid):
                self.remove_last()
            else:
                self.pick_group((uid,), append=False, remove=True)
        except PICK_ERRORS as exc:
            self.w.prompt.setText(str(exc))
