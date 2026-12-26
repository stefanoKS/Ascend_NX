"""Read-only history playback using the exact evaluated shapes at each feature."""

from copy import copy
from types import SimpleNamespace

from core.history import consumed


class Timeline:
    def __init__(self, doc):
        self.doc = doc
        self.epoch = doc.owner, doc.revision, doc.work
        self.target = doc.target
        self.steps = [
            rec
            for rec in doc.design[doc.target]["features"]
            if not rec.get("suppressed") and "before_rollback" not in rec
        ]

    def preview(self, count):
        d = self.doc
        if self.epoch != (d.owner, d.revision, d.work):
            raise ValueError("The history changed. Reopen Replay History.")
        if type(count) is not int or not 0 <= count <= len(self.steps):
            raise ValueError("Choose an available history position")
        # The solve, assembly placements, shape cache and undo stack stay intact.
        # Rebuild only the list of visible results, including delete-body effects.
        visible = {}
        hidden = set()
        for rec in self.steps[:count]:
            fid = rec["id"]
            if rec["op"] == "delete_body":
                hidden.add(rec["args"]["target"])
            elif fid in d.active.shapes:
                visible[fid] = rec
                hidden.update(consumed(rec["op"], rec["args"]))
        for key in hidden:
            visible.pop(key, None)

        def at_step(state):
            result = copy(state)
            result.outputs = dict(visible)
            return result

        model = copy(d.model)
        model.parts = d.model.parts.copy()
        model.parts[self.target] = at_step(d.active)
        for pid, state in d.model.parts.items():
            if not getattr(state, "installed", {}):
                continue
            affected = {
                c["id"] for c in d.design[pid]["components"] if c["definition"] == self.target
            }
            if affected.intersection(state.installed):
                parent = model.parts[pid] = copy(model.parts[pid])
                parent.installed = {
                    k: at_step(v) if k in affected else v for k, v in state.installed.items()
                }
        return SimpleNamespace(model=model, uid=self.steps[count - 1]["id"] if count else "")
