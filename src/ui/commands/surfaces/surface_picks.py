"""Selection Intent adapters for the original Thicken and Law Extension inputs.

The form values are authoritative. The in-view rule, shortcut menu and
Selection Options edit those same values. A collected region remains temporary
until the existing boundary tool validates and accepts it.
"""
from math import degrees
import re

from core.geometry_datums import face_token
from core.picks import midpoints
from core.units import UNITS
from modeling.curve.path_selection import DEFAULT_TANGENT_ANGLE, tangent_limit
from modeling.picks import side_token
from modeling.surface.thicken_selection import token_for
from ui.selection.intent_bar import SelectRow
from ui.selection.selection_art import decorate_rules
from ui.selection.pick_controls import current
from ui.selection.selections import ObjectList


def pick_row(panel, key, title, button, arm, *, values=None):
    """Retain the original buttons, including automation hooks and shortcuts."""
    row = SelectRow(panel, key, title, arm, button=button)
    # The source list/edge text remains visible in the existing form.
    row.details.hide()
    if values is not None:
        if isinstance(values, ObjectList):
            row.ordered_box = values
        else:
            row.box = values
    return row


def _choices(box):
    return tuple((box.itemData(i), box.itemText(i)) for i in range(box.count()))


class SurfacePicks:
    family = "surface"
    chosen = ()
    show_result = supports_review = False

    def __init__(self, panel):
        self.panel = p = panel
        self.w = p.window
        self.wall = p.kind == "thicken"
        self.edge_angle = DEFAULT_TANGENT_ANGLE
        self.edge_groups = []
        p.accepts_pick = self.accepts
        if self.wall:
            chains = p.wall_sets.chains
            self.rows = {"wall":p.wall_step, "tool":p.receiver_step, "chain":chains.step}
            self.rules = {"wall":p.fields["face_rule"], "chain":chains.method}
            p.wall_sources.list.currentRowChanged.connect(self.update)
        else:
            self.rows = {"target":p.law_curve_step, "supports":p.law_face_step}
            self.rules = {"target":p.edge_rule}
            p.fields["target"].currentIndexChanged.connect(self._target_changed)
            self.initial_target = p.value("target")
        for box in self.rules.values():
            decorate_rules(box, self.w.tabs.dark, family=self.family)
            box.currentIndexChanged.connect(self.update)

    def accepts(self, uid):
        """A coincident preview edge is never a candidate on the input body."""
        p = self.panel
        if not self.field or p.applied:
            return True
        owner, _, sub = uid.partition(":")
        if owner not in p.eligible:
            return False
        shape = p.d.active.shapes.get(owner)
        if shape is None:
            return False
        if self.field == "target":
            return sub.startswith("Edge") if sub else bool(shape.Edges and not shape.Faces)
        if self.field == "tool":
            return not sub and bool(shape.Solids)
        if self.field in ("wall","supports"):
            return sub.startswith("Face") if sub else bool(shape.Faces and not shape.Solids)
        return True

    @property
    def field(self):
        p = self.panel
        if self.wall:
            if p.wall_sets.chains.active:
                return "chain"
            key = {"source":"wall","face":"wall","receiver":"tool"}.get(p.wall_pick)
        else:
            if p.law_picking:
                return None
            key = "target" if p.active == "edges" else p.active
            if key == "supports" and (p.value("reference") != "Faces" or p.legacy_extension):
                return None
        return key if key in self.rows else None

    def selection_types(self, key):
        if key == "chain":
            mode = self.rules["chain"].currentData()
            if mode in ("edge","Loop"):
                return ("edge",)
            return ("curve",) if mode == "curve" else ("face",)
        return {"wall":("face","sheet"), "tool":("solid",), "target":("curve","edge"),
                "supports":("face","sheet")}.get(key)

    def fresh(self):
        p = self.panel
        if not current(p) or p.applied or p.epoch != (p.d.owner,p.d.revision,p.d.work):
            raise ValueError("Selection source changed. Reopen the command.")

    def activate(self):
        p = self.panel
        if self.wall:
            # Respect an initial face pick, a sheet preselection and an edit.
            if any(ref.partition(":")[2] for ref in p.wall_sources.value()) or not any(
                    not shape.Solids for shape in p.wall_shapes.values()):
                p.wall_pick = "face"
            self.w.set_filter("face" if p.wall_pick == "face" else "sheet")
        else:
            p.active = "target"
        self.update()

    def arm_edges(self):
        if self.wall:
            return
        self.panel.active = "edges"
        self.w.set_filter("edge")
        self.w.display()
        self.w.prompt.setText("Pick an edge away from its endpoints")
        self.update()

    def _target_changed(self):
        if self.initial_target != self.panel.value("target"):
            self.panel.fields["edges"].clear()
            self.edge_groups.clear()
            self.initial_target = self.panel.value("target")
        self.update()

    def choose_rule(self, rule):
        self.fresh()
        box = self.rules.get(self.field)
        if box is not None:
            index = box.findData(rule)
            if index < 0:
                raise ValueError("Choose a supported selection rule")
            box.setCurrentIndex(index)
        self.update()

    def selection_options(self, rule=None):
        key = self.field
        if key not in self.rules:
            return ()
        rule = rule or self.rules[key].currentData()
        if key == "target" and rule == "Tangent":
            angle = self.edge_angle
        elif key == "wall" and rule == "Tangent faces":
            from .thicken_tasks import tangent_angle
            try:
                angle = degrees(tangent_angle(self.panel))
            except ValueError:
                return ()  # Keep the invalid expression visible in the main input.
            if not 0 <= angle <= 90:
                return ()
        else:
            return ()
        return (("tangent_angle","Tangent Angle (Degrees)",angle),)

    def set_selection_options(self, changes):
        self.fresh()
        if set(changes) != {"tangent_angle"} or not self.selection_options():
            raise ValueError("Select a tangent rule before adjusting its angle.")
        angle = changes["tangent_angle"]
        tangent_limit(angle)
        if self.wall:
            # Do not replace a named dimension or expression with a literal.
            text = str(self.panel.value("angle"))
            if not re.fullmatch(r"\s*[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?\s*(?:deg|°)?\s*", text):
                raise ValueError("Edit the tangent angle expression in the command window.")
            self.panel.set_value("angle", f"{angle:.12g} deg")
        else:
            self.edge_angle = angle
        self.update()

    def _count(self, key):
        p = self.panel
        if key == "wall":
            return len(p.wall_sources.value())
        if key == "chain":
            return len(p.wall_sets.chains.members)
        if key == "supports":
            return len(p.value("supports"))
        if key == "target":
            if p.value("edges"):
                return len(p.value("edges"))
            source = p.d.active.shapes.get(p.value("target"))
            return int(source is not None and not source.Faces)
        return int(bool(p.value("tool")))

    def update(self, *_):
        p = self.panel
        if not current(p):
            return
        field = None if p.applied else self.field
        for key, row in self.rows.items():
            if self.wall:
                row.setEnabled(key == "chain" or not p.wall_sets.chains.active)
            if key == "wall":
                # A solid's first face needs a graphics pick, never an empty list.
                row.ordered_box = p.wall_sources if p.wall_sources.options else None
            row.update_step(key == field, self._count(key), required=key != "supports")
            if key == "target":
                # An owner can be chosen before its first boundary edge.
                row.clear.setEnabled(bool(p.value(key)))
        if not field:
            if self.w.intent.target is self:
                self.w.intent.detach(p)
            return
        box = self.rules.get(field)
        if box is not None:
            choices, current_rule = _choices(box), box.currentData()
        else:
            current_rule = "Body" if field == "tool" else "Faces"
            choices = ((current_rule,"Single Body" if field == "tool" else "Single Face"),)
        title, hint = {
            "wall": ("Face Rule", "Choose faces or whole sheets. The rule follows each selected seed face."),
            "chain": ("Boundary Rule", "Collect a closed boundary. Finish the chain to use it."),
            "target": ("Curve Rule", "Pick a free curve or edges on one body. Rules apply to new edge picks."),
            "supports": ("Face Rule", "Pick reference faces or supporting sheets."),
            "tool": ("Target", "Pick the solid for the Boolean operation."),
        }[field]
        count = self._count(field)
        self.w.intent.bind(self, title, choices, current_rule, str(count), bool(count), hint)

    def _edge_rows(self, owner, name):
        p = self.panel
        shape = p.d.active.shapes[owner]
        rule = p.edge_rule.currentData()
        if rule == "Single" and (token := side_token(shape,name)):
            return [token]
        kwargs = {"angle_rad":tangent_limit(self.edge_angle)} if rule == "Tangent" else {}
        return [", ".join(f"{a / UNITS[p.d.units][0]:.14g}" for a in point)
                for point in midpoints(shape,name,rule,**kwargs)]

    def take(self, uid):
        p = self.panel
        if self.field != "target":
            return False  # The native sheet, support and region handlers own the pick.
        owner, _, name = uid.partition(":")
        if not name.startswith("Edge"):
            return False
        try:
            self.fresh()
            if owner not in p.eligible or p.fields["target"].findData(owner) < 0:
                raise ValueError("Pick an edge on an eligible target")
            additions = self._edge_rows(owner,name)
            if p.value("target") != owner:
                p.set_value("target",owner)
            box = p.fields["edges"]
            before = box.toPlainText()
            if self.edge_groups and self.edge_groups[-1][3] != before:
                self.edge_groups.clear()
            rows = before.splitlines()
            rows.extend(text for text in additions if text not in rows)
            result = "\n".join(rows)
            if result != before:
                self.edge_groups.append((owner,name,before,result))
                box.setPlainText(result)
            self.update()
        except (ValueError, KeyError, IndexError, RuntimeError) as exc:
            self.w.prompt.setText(str(exc))
        return True

    def remove_last(self):
        self.fresh()
        p = self.panel
        key = self.field
        if not key or not self._count(key):
            return
        if key == "chain":
            p.wall_sets.chains.undo()
        elif key in ("wall", "supports"):
            box = p.wall_sources if key == "wall" else p.fields[key]
            box.set_value(box.value()[:-1])
        elif key == "target" and p.value("edges"):
            box = p.fields["edges"]
            text = box.toPlainText()
            if self.edge_groups and (self.edge_groups[-1][0],self.edge_groups[-1][3]) == (p.value("target"),text):
                box.setPlainText(self.edge_groups.pop()[2])
            else:
                self.edge_groups.clear()
                box.setPlainText("\n".join(text.splitlines()[:-1]))
        else:
            self.clear(key)
        self.update()

    def remove(self, uid):
        p = self.panel
        owner, _, sub = uid.partition(":")
        key = self.field
        try:
            self.fresh()
            if key in ("wall", "supports"):
                shape = p.d.active.shapes[owner]
                if key == "wall":
                    box = p.wall_sources
                    ref = owner + ":" + (token_for(shape,sub) if sub else "")
                else:
                    box = p.fields[key]
                    ref = owner + "|" + (face_token(shape,sub) if sub else "")
                values = box.value()
                if ref in values:
                    values.remove(ref)
                    box.set_value(values)
            elif key == "target" and sub.startswith("Edge") and owner == p.value("target"):
                box = p.fields["edges"]
                text = box.toPlainText()
                if self.edge_groups and self.edge_groups[-1][3] == text:
                    group = next((g for g in self.edge_groups if g[:2] == (owner,sub)),None)
                    if group is None:
                        self.w.prompt.setText("Remove the original pick or change its selection rule")
                        return
                    removed = set(group[3].splitlines()) - set(group[2].splitlines())
                else:
                    removed = set(self._edge_rows(owner,sub))
                box.setPlainText("\n".join(v for v in text.splitlines() if v not in removed))
                self.edge_groups.clear()
            elif key in ("tool","target") and p.value(key) == owner:
                self.clear(key)
            elif key == "chain":
                self.w.prompt.setText("Use Undo pick to remove the most recent boundary pick.")
            self.update()
        except (ValueError, KeyError, IndexError, RuntimeError) as exc:
            self.w.prompt.setText(str(exc))

    def clear(self, key=None):
        self.fresh()
        p = self.panel
        key = key or self.field
        if key == "chain":
            chain = p.wall_sets.chains
            chain.members.clear()
            chain.pick_starts.clear()
            chain.refresh()
            chain.mark()
        elif key == "wall":
            p.wall_sources.set_value([])
        elif key == "supports":
            p.fields[key].set_value([])
        elif key in ("tool","target"):
            if key == "target":
                p.fields["edges"].clear()
                self.edge_groups.clear()
            p.set_value(key,"")
        self.update()

    def advance(self):
        p = self.panel
        if self.field == "chain":
            p.wall_sets.chains.finish()
            return True
        if self.field == "target" and self._count("target") and p.value("reference") == "Faces" and not p.legacy_extension:
            p.law_face_button.click()
            return True
        if self.field == "wall" and self._count("wall") and p.value("boolean") != "New" and not p.value("tool"):
            p.pick_receiver.click()
            return True
        return False

    def pick_group(self, ids, *, append, remove):
        # The face, sheet and base string inputs take explicit picks and
        # ordered references. A selection-set command cannot pick across rows.
        raise ValueError("Use individual picks or Selection Options for this input.")
