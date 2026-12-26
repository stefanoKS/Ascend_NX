"""Keep Thicken source picks on the Work Part's original boundary representation."""

from modeling.surface.thicken import sources
from ui.selection.input_geometry import restore_inputs
from ui.selection.pick_controls import current
from . import thicken_feedback
from .surface_picks import SurfacePicks
from .thicken_tasks import _members


class ThickenPicks(SurfacePicks):
    show_result = True

    @property
    def supports_review(self):
        return self.field in ("wall", "tool")

    def restore_edit_inputs(self, entries):
        """Keep even a cleared original source available for a replacement pick."""
        p = self.panel
        entries.pop(p.uid, None)
        owners = {uid for uid, _ in sources(p.wall_args)}
        owners.update(p.wall_args.get("targets", ()))
        owners.add(p.wall_args.get("tool"))
        restore_inputs(p, entries, owners)

    def preview(self, enabled):
        p = self.panel
        if not current(p) or not self.supports_review:
            return
        thicken_feedback.reset_review(p)
        self.show_result = bool(enabled and p.change)
        if self.show_result:
            p.preview(p.change)
        else:
            self.w.display()
        self.update()

    def update(self, *_):
        super().update()
        p = self.panel
        if current(p) and (not p.change or self.supports_review and not self.show_result):
            # Offset callouts belong to the preview. Keep the input itself
            # available to the pointer without changing Show Dimensions.
            p.toggle_dimensions(False)
        self.refresh_count()

    def refresh_count(self):
        p = self.panel
        if not current(p) or self.field != "wall" or self.w.intent.target is not self:
            return
        count = sum(len(faces) for _, _, faces, _ in p.wall_marks)
        total = self.w.intent.total
        total.setText(f"{count} face" + ("" if count == 1 else "s"))
        total.setToolTip("Includes faces grown from each seed. Shift-click removes the whole pick.")
        self.w.intent.place()

    def clear(self, key=None):
        if (key or self.field) in ("wall", "tool") and current(self.panel):
            self.show_result = False
        super().clear(key)

    def remove(self, uid):
        """A grown face belongs to its seed. Never split or redirect a saved rule."""
        p = self.panel
        if not current(p):
            return
        if self.field == "chain":
            p.wall_sets.chains.remove_hit(uid)
            return
        owner, _, name = uid.partition(":")
        if self.field != "wall" or not name.startswith("Face") or not name[4:].isdecimal():
            return super().remove(uid)
        refs = p.wall_sources.value()
        matches = [ref for ref in refs if ref.partition(":")[0] == owner
                   and int(name[4:]) in _members(p, ref)]
        if len(matches) != 1:
            self.w.prompt.setText("Choose one selected face or remove the source in the list.")
            return
        refs.remove(matches[0])
        p.wall_sources.set_value(refs)
