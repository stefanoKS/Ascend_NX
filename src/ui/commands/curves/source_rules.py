"""One ordered station per selected edge, feature or explicitly bounded path."""

from PySide6.QtWidgets import QLineEdit

from modeling.curve import path_token
from modeling.curve.path_selection import tangent_limit
from ui.selection.collectors import Collector, PICK_ERRORS
from .curve_context import path_input
from .curve_inputs import _pick_key


class PathInputs(Collector):
    """Point or curve inputs stay independent of the two ordered station lists."""
    choices = (("Single", "Single Curve"), ("Feature", "Feature Curves"))
    station_choices = choices + (
        ("Connected", "Connected Curves"), ("Tangent", "Tangent Curves"),
        ("Chain", "Chain Between"), ("Loop", "Edge Loop"),
    )

    def _init_paths(self, panel):
        self._pending = {}
        self.pick_generation = 0
        super().__init__(panel, "path_input")
        if panel.kind not in ("sweep", "swept", "through_curves", "curve_mesh"):
            return
        # The list's own move/remove controls bypass the viewport collector.
        for key in ("sections", "guides", "chain_section", "chain_guide"):
            if key in panel.fields:
                panel.fields[key].changed.connect(self._rows_changed)
        for key, row in getattr(panel, "swept_rows", {}).items():
            if key in ("section", "guide", "sections", "guides"):
                row.clear.clicked.connect(lambda _, k=key: self._discard(k))

    def __init__(self, panel):
        self._init_paths(panel)
        p = panel
        self.ordered = p.kind in ("swept", "through_curves", "curve_mesh")
        if self.ordered:
            self.choices = self.station_choices
            self.fields = ("sections", "guides") if "guides" in p.fields else ("sections",)
        else:
            self.fields = ("source", "second") if p.kind == "bridge" else ("source",)
        self.supports_review = self.ordered
        self.show_result = self.ordered
        self.rules = {}
        self.options_by_field = {key: {} for key in self.fields}
        self.manual = set()
        self.previous = ""
        self.names = {}
        for key in self.fields:
            value = p.value(key)
            if self.ordered:
                edge = any(row in p.network_edges for row in value)
            else:
                edge = bool(p.curve_supports.get(key, ("", ""))[1])
            self.rules[key] = "Single" if edge else "Feature"
            if self.ordered and value and value[-1] in p.network_edges:
                self._restore(key, p.network_edges[value[-1]][1])
        if p.kind == "bridge":
            for key, button in p.curve_buttons.items():
                button.clicked.connect(lambda _, k=key: self.arm_edge(k))
        if p.kind == "through_curves":
            p.pick_sections.clicked.connect(lambda: self.arm_edge("sections"))
        if p.kind == "curve_mesh":
            for family, button in p.edge_collectors.items():
                button.clicked.connect(lambda _, key=family+"s": self.arm_edge(key))
        if p.kind == "divide_curve":
            self.rows["source"] = p.source_step
        p.curve_context = lambda menu, pos: path_input(self, menu, pos)

    def _restore(self, key, token):
        if info := path_token.read(token):
            row = info["row"]
            self.rules[key] = row["rule"]
            self.options_by_field[key] = {
                k: row[k] for k in ("follow_fillet", "boundary_only", "reverse",
                                    "stop_at_intersection") if k in row
            }
            if row["rule"] in ("Tangent", "Connected") and row.get("end"):
                self.options_by_field[key]["chain_between"] = True
            if row["rule"] == "Tangent":
                self.options_by_field[key]["tangent_angle"] = info["angle_deg"]

    @property
    def field(self):
        p = self.panel
        if self.ordered:
            # A numerical edit may take keyboard focus between two viewport picks.
            if ((self.previous in self._pending or self.replacement) and
                    (p.active == "section_match" or isinstance(p.fields.get(p.active), QLineEdit))):
                return self.previous
            return p.active if p.active in self.fields else ""
        if p.kind == "bridge":
            choices = [key for key, mode in (("source", "start_type"), ("second", "end_type"))
                       if p.value(mode) == "Curve"]
            if p.active in ("start_ref", "end_ref", "axis", "axis2", "origin", "direction"):
                return ""
            if p.active in choices:
                return p.active
            return next((key for key in choices if not p.value(key)), choices[0] if choices else "")
        if p.active != "source" and p.value("method") in ("Object", "Plane", "Points"):
            return ""
        return "source"

    @property
    def rule(self):
        return self.rules.get(self.field, "Feature")

    @property
    def bounded(self):
        return self.rule == "Chain" or (self.rule in ("Connected", "Tangent")
            and self.options_by_field[self.field].get("chain_between", False))

    @property
    def first(self):
        return self._pending.get(self.field) if self._pending else None

    @first.setter
    def first(self, uid):
        if uid:
            self._pending[self.field] = uid
        elif self._pending:
            self._pending.pop(self.field, None)

    @property
    def replacement(self):
        return getattr(getattr(self.panel, "station_edit", None), "replacing", None)

    @property
    def pending_chain(self):
        return bool(self._pending or self.replacement)

    def _protect_rows(self):
        if self.replacement:
            self.w.prompt.setText("Finish or cancel the replacement before removing a station")
            return True
        return False

    def reset_pending(self):
        """End the current pick session without touching rows or refreshing the panel."""
        self._pending.clear()
        self.pick_generation += 1

    def _rows_changed(self):
        self.pick_generation += 1

    def _is_start(self, uid):
        """A single free curve can be picked by name and removed by edge or vice versa."""
        if not self.first:
            return False
        if self.first == uid:
            return True
        owner = self.first.partition(":")[0]
        return ({uid, self.first} == {owner, owner + ":Edge1"}
                and len(self.panel.d.active.shapes[owner].Edges) == 1)

    def _discard(self, key):
        self.pick_generation += 1
        if self.first and key == self.field:
            self.panel.active = key
        self._pending.pop(key, None)
        self.update()

    def _prompt(self):
        if self.w.intent.target is self:
            self.w.prompt.setText(self.w.intent.rule.toolTip())

    def selection_options(self, rule=None):
        rule = rule or self.rule
        if not self.ordered or rule not in path_token.RULES:
            return ()
        current = self.options_by_field.get(self.field, {})
        fields = []
        if rule == "Tangent":
            fields.append(("tangent_angle", "Tangent Angle (Degrees)", 0.5))
        if rule in ("Tangent", "Connected"):
            fields.extend((("boundary_only", "Boundary Edges Only", False),
                           ("follow_fillet", "Follow Fillet", False),
                           ("chain_between", "Chain Between", False),
                           ("stop_at_intersection", "Stop at Intersection", False)))
        fields.append(("reverse", "Reverse Direction", False))
        return tuple((key, label, current.get(key, default)) for key, label, default in fields)

    def set_selection_options(self, values):
        self.fresh()
        allowed = {key for key, _, _ in self.selection_options()}
        if not self.field or not isinstance(values, dict) or set(values) - allowed:
            raise ValueError("Choose settings for the active station")
        for key, value in values.items():
            if key == "tangent_angle":
                tangent_limit(value)
            elif type(value) is not bool:
                raise ValueError("Use true or false for chain switches")
        updated = {**self.options_by_field[self.field], **values}
        if updated.get("chain_between") and updated.get("stop_at_intersection"):
            raise ValueError("Choose either Chain Between or Stop at Intersection")
        if self.first and self.rule != "Chain" and not updated.get("chain_between"):
            raise ValueError("Finish the station or remove the first pick")
        self.pick_generation += 1
        self.options_by_field[self.field] = updated
        self.reversed = updated.get("reverse", False)
        self.update()

    def flip(self):
        if self.bounded:
            self.set_selection_options({"reverse": not self.reversed})

    def activate(self):
        if self.ordered and not self.panel.active:
            self.panel.active = "sections"
        self.update()

    def arm_list(self, key):
        if key in self.fields:
            self.panel.active = key
            self.choose_rule(self.rules[key], explicit=False)
        else:
            self.update()

    def arm_edge(self, key):
        self.panel.active = key
        self.choose_rule(self.rule if self.first else "Single")

    def choose_rule(self, rule, *, explicit=True):
        if not self.field or self.frozen or self.w.editor is not self.panel:
            return
        if rule not in dict(self.choices):
            return
        self.pick_generation += 1
        if self.first and rule != self.rule:
            self.update()
            self.w.prompt.setText("Finish the station or remove the first pick")
            return
        self.rules[self.field] = rule
        self.reversed = self.options_by_field[self.field].get("reverse", False)
        if explicit:
            self.manual.add(self.field)
        self.w.set_filter("all" if rule == "Feature" else "edge")
        self.show_result = False
        self.w.display()
        self.update()
        self._prompt()

    @property
    def sources(self):
        return getattr(self.panel, "station_sources", ())

    def _candidates(self, ids):
        """Stage extra owners until all paths and both network roles validate."""
        p = self.panel
        ids = tuple(ids)
        if self.bounded:
            if not self.first or len(ids) != 1:
                raise ValueError("Select one start and end for a station")
            start, end = self.first.partition(":")[0], ids[0].partition(":")[0]
            if start != end and self.rule == "Chain":
                from modeling.curve.station_path import joined_token

                shapes = p.d.active.shapes
                visible = [k for k in p.eligible if k in self.w.scene_ids and k in shapes
                           and self.w.scene_ids[k].get("pickable", True)
                           and not shapes[k].Faces and shapes[k].Edges]
                if start not in visible or end not in visible:
                    raise ValueError("Pick two visible free curves in the Work Part")
                owner, token, sources = joined_token(
                    shapes, self.first, ids[0], visible=visible,
                    reverse=self.reversed, station_sources=self.sources)
                return [(owner, token)], sources
        pairs = []
        for uid in ids:
            if (self.field in ("sections", "guides") and not self.first and
                    (uid in p.network_edges or
                     (self.rule == "Feature" and uid in p.fields[self.field].options))):
                pairs.append(self._named_pair(uid))
            else:
                pairs.append(self._reference(uid))
        return pairs, self.sources

    def _reference(self, uid):
        p = self.panel
        owner, _, detail = uid.partition(":")
        shape = p.d.active.shapes.get(owner)
        if owner not in p.eligible or shape is None or not shape.Edges:
            raise ValueError("Select an earlier curve or edge in the Work Part")
        if detail and not detail.startswith("Edge"):
            raise ValueError("Pick a curve or switch to an edge")
        if self.ordered and self.rule in path_token.RULES:
            options = {k: v for k, _, v in self.selection_options() if k != "chain_between"}
            start, end = (self.first, uid) if self.bounded else (uid, "")
            if not start:
                raise ValueError("Pick the start of this station first")
            if start.partition(":")[0] != owner:
                raise ValueError("Choose the end on the same feature, or use Composite Curve")
            if options.get("stop_at_intersection"):
                from ui.commands.extents.section_bar import edge_point

                pos = getattr(self.w.selection, "active_point", None)
                options["pick"] = edge_point(p, uid, pos)
                options["visible"] = [k for k in p.eligible if k in self.w.scene_ids
                                      and self.w.scene_ids[k].get("pickable", True)]
            return path_token.path_token(p.d.active.shapes, start, self.rule, end=end, **options)
        # Whole curve features remain whole even when the viewport's general
        # filter supplied a sub-edge. Explicit solid edge picks have no curve
        # feature equivalent and may arrive as preselection or via QuickPick.
        if detail and (self.rule == "Single" or shape.Faces and self.field not in self.manual):
            if shape.Faces or len(shape.Edges) > 1:
                return _pick_key(p, uid)
        if shape.Faces:
            raise ValueError("Choose Single Curve and pick an edge on the body")
        if self.rule == "Single" and len(shape.Edges) > 1:
            raise ValueError("Pick one edge or choose Feature Curves for the whole path")
        return owner, ""

    def take(self, uid):
        p = self.panel
        key = self.field
        if not key or not uid or uid.partition(":")[0] not in p.d.active.shapes:
            return False
        try:
            self.fresh()
            if self.ordered:
                if self.replacement and key != self.replacement[0]:
                    raise ValueError("Return to the station being replaced or cancel replacement")
                # Resume the collector after a numerical edit without moving keyboard focus.
                p.active = key
                if self.bounded and not self.first:
                    if ":" in uid and not uid.partition(":")[2].startswith("Edge"):
                        raise ValueError("Pick a curve or edge to start the station")
                    _pick_key(p, uid)
                    self.first = uid
                    self.pick_generation += 1
                    self.show_result = False
                    self.update()
                    self._prompt()
                    return True
                completing = self.first and not self.replacement
                self.pick_group((uid,), append=True, remove=False)
                if completing:
                    self._prompt()
            else:
                owner, token = self._reference(uid)
                if token:
                    self.rules[key] = "Single"
                ref = uid if token else owner
                if p.kind == "bridge":
                    from ui.commands.surfaces.bridge_tasks import take
                else:
                    from .curve_division import take
                take(p, ref)
                self.update()
        except PICK_ERRORS as exc:
            self.w.prompt.setText(str(exc))
        return True

    def _named_pair(self, row):
        """An options row can be a private edge/chain handle or a whole feature."""
        p = self.panel
        if not isinstance(row, str) or row not in p.fields[self.field].options:
            raise ValueError("Choose an available station row")
        owner, token = p.network_edges.get(row, (row, ""))
        if not token and p.nested and owner == p.nested["id"]:
            return owner, ""
        shape = p.d.active.shapes.get(owner)
        if owner not in p.eligible or shape is None or not shape.Edges or (not token and shape.Faces):
            raise ValueError("Choose an earlier curve or an available edge row")
        if token and not self._members(owner, token):
            raise ValueError("Reselect the missing station support")
        return owner, token

    def _validate_rows(self, wanted, sources=None):
        p, key = self.panel, self.field
        if len(set(wanted)) != len(wanted):
            raise ValueError("Select each station only once")
        if p.kind == "swept" and key == "guides" and len(wanted) > 3:
            raise ValueError("Swept accepts up to three guides")
        all_rows = list(wanted)
        if p.kind in ("curve_mesh", "swept"):
            other = "guides" if key == "sections" else "sections"
            used = [p.network_edges.get(row, (row, "")) for row in p.value(other)]
            if set(used).intersection(wanted):
                raise ValueError("This curve is already in the other network input")
            all_rows.extend(used)
        seen = set()
        for owner, token in all_rows:
            if not token and p.nested and owner == p.nested["id"]:
                continue
            edges = self._members(owner, token, sources)
            if seen.intersection(edges):
                raise ValueError("Two station rows share an edge. Choose distinct paths")
            seen.update(edges)

    def validate_order(self, ids):
        """Check the entire staged options list before changing the real rule or picks."""
        self.fresh()
        if not self.ordered or self.field not in ("sections", "guides"):
            raise ValueError("Choose a section or guide list")
        if self.replacement or self.first:
            raise ValueError("Finish the station or cancel its selection before reordering")
        wanted = [self._named_pair(uid) for uid in ids]
        self._validate_rows(wanted)
        return wanted

    def pick_group(self, ids, *, append, remove):
        from ui.commands.surfaces.sweep_tasks import _network_key

        self.fresh()
        p = self.panel
        key = self.field
        if not self.ordered or not key:
            raise ValueError("Choose a single path for this input")
        if remove:
            if self.replacement:
                raise ValueError("Finish or cancel the replacement before removing a station")
            self._remove_rows(ids)
            return
        ids = tuple(ids)
        pairs, sources = self._candidates(ids)
        old = p.value(key)
        original = [p.network_edges.get(row, (row, "")) for row in old]
        if self.replacement:
            previous = self.sources
            p.station_sources = sources
            try:
                return p.station_edit.replace(key, original, pairs)
            except PICK_ERRORS:
                p.station_sources = previous
                raise
        # A delayed endpoint still completes one new station, even when the
        # generic selection set would otherwise replace the entire list.
        wanted = list(dict.fromkeys((*(original if append or self.first else ()), *pairs)))
        self._validate_rows(wanted, sources)
        if original == wanted:
            raise ValueError("This selection already matches the current input")
        p.station_sources = sources
        values = [_network_key(p, key[:-1], owner, token) for owner, token in wanted]
        if self.rule not in path_token.RULES and any(
                token and uid not in p.network_edges for uid, (_, token) in zip(ids, pairs)):
            self.rules[key] = "Single"
        self.first = None
        self.pick_generation += 1
        self.show_result = True
        p.set_value(key, values)

    def clear(self, key=None):
        key = key or self.field
        if key not in self.fields or self._protect_rows():
            return
        self.panel.active = key
        self._discard(key)
        self.show_result = False
        self.panel.set_value(key, [] if self.ordered else "")
        self.w.view.selected = ""
        self.update()

    def remove_last(self):
        key = self.field
        if not key:
            return
        if self.first:
            self._discard(key)
            self._prompt()
            return
        if self._protect_rows():
            return
        if not self.ordered:
            self.clear(key)
        else:
            self.pick_generation += 1
            self.panel.set_value(key, self.panel.value(key)[:-1])

    def _members(self, owner, token, sources=None):
        sources = self.sources if sources is None else sources
        joined = token.startswith(path_token.JOINED_PREFIX)
        key = owner, token, tuple(sources) if joined else ()
        if key not in self.names:
            shape = self.panel.d.active.shapes[owner]
            if self.ordered and shape.Edges:
                from modeling.curve.station_path import members

                self.names[key] = members(self.panel.d.active.shapes, owner, token,
                                          station_sources=sources)
            else:
                self.names[key] = tuple(f"{owner}:Edge{i}" for i in path_token.indices(shape, token))
        return self.names[key]

    def _items(self):
        p = self.panel
        field = self.field
        if not field:
            return
        value = p.value(field)
        for row in value if self.ordered else ([value] if value else []):
            if self.ordered:
                owner, token = p.network_edges.get(row, (row, ""))
            else:
                owner, token = p.curve_supports.get(field, (row, ""))
                if owner != row:
                    owner, token = row, ""
            yield row, owner, self._members(owner, token)

    @staticmethod
    def _matches(uid, owner, members):
        if ":" in uid:
            return uid in members
        return uid == owner or any(edge.partition(":")[0] == uid for edge in members)

    def _remove_rows(self, ids):
        """Resolve the entire removal first, including picks on intermediate owners."""
        items = list(self._items())
        discard = set()
        for uid in ids:
            matches = [row for row, owner, edges in items
                       if row == uid or self._matches(uid, owner, edges)]
            if len(matches) != 1:
                raise ValueError("Choose one selected curve or remove its row")
            discard.add(matches[0])
        if not discard:
            raise ValueError("Choose a selected station")
        if self.ordered:
            self.panel.set_value(self.field, [row for row, _, _ in items if row not in discard])
        else:
            self.clear()

    def remove(self, uid):
        try:
            self.fresh()
            if self._is_start(uid):
                self.remove_last()
                return
            if self._protect_rows():
                return
            self._remove_rows((uid,))
        except PICK_ERRORS as exc:
            self.w.prompt.setText(str(exc))

    def update(self):
        p = self.panel
        if self.w.editor is not p or self.frozen or p.building:
            return
        field = self.field
        if field != self.previous:
            self.pick_generation += 1
            self.reversed = self.options_by_field.get(field, {}).get("reverse", False)
        if self.ordered:
            for button in (p.ok, p.apply):
                button.setEnabled(bool(p.change) and not self.pending_chain and not p.applied)
        if p.kind == "divide_curve":
            step = p.source_step
            step.update_step(bool(field), int(bool(p.value("source"))))
            p.show_field("source", step.details.isChecked())
        if p.applied or not field:
            self.w.intent.detach(p)
            if self.previous and self.w.filter.currentData() == "edge":
                self.w.set_filter(p.original_filter)
            self.previous = ""
            return
        self.frozen = True
        try:
            if self.previous != field and (self.previous or field in self.manual):
                self.w.set_filter("all" if self.rule == "Feature" else "edge")
            self.previous = field
            if not p.change or self.first:
                self.show_result = False
            hint = ("Pick an individual curve or edge." if self.rule == "Single"
                    else "Pick a complete curve feature or sketch.")
            if self.ordered:
                if self.bounded:
                    hint = ("Pick the last edge of this station. Reverse changes direction."
                            if self.first else "Pick the first edge, then the last edge of this station.")
                elif self.rule in path_token.RULES:
                    hint = "Pick one seed per station. Chain options apply to the next pick."
                if self._pending and not self.first:
                    hint += " Finish or remove the pending pick in " + next(iter(self._pending)) + "."
                elif p.kind == "sweep" and not self.bounded:
                    hint += " Use Chain to continue with other whole curves."
                elif not self.bounded:
                    hint += " Use Chain Between to join free curves."
            try:
                items = list(self._items())
            except PICK_ERRORS as exc:
                items = []
                hint = str(exc)
            self.chosen = tuple(row for row, _owner, _members in items)
            self.member_ids = tuple(dict.fromkeys(
                uid for row, owner, members in items
                for uid in ((owner,) if not members or (row == owner and self.rule == "Feature")
                            else members)))
            marks = []
            for _row, owner, members in items:
                by_owner = {}
                for uid in members:
                    source, _, index = uid.partition(":Edge")
                    by_owner.setdefault(source, []).append(int(index))
                if not members:
                    by_owner[owner] = []
                marks.extend((source, "seed", (), tuple(indices))
                             for source, indices in by_owner.items())
            if self.first:
                owner, _, edge = self.first.partition(":")
                marks.append((owner, "seed", (), (int(edge[4:]) if edge else 1,)))
            self.w.view.selection_marks = () if self.show_result else tuple(marks)
            self.w.view.update()
            count = len(items)
            can_remove = bool(self.first or (count and not self.replacement))
            self.w.intent.bind(self, "Curve Rule", self.choices, self.rule,
                               f"{count} input" + ("" if count == 1 else "s"), can_remove, hint)
            if hasattr(p, "input_rows"):
                p.input_rows.update()
        finally:
            self.frozen = False
