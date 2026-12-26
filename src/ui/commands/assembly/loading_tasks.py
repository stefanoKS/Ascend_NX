"""Restore and release exact component data independently of suppression."""
from types import SimpleNamespace
from assembly.components.loading import planned,simulate,install,linked_sources
from ui.editor import label
from ui.task import Task


class LoadTask(Task):
    def __init__(self,w,kind):
        super().__init__(w,kind,apply=False)
        m=self.d.model
        self.paths=[]
        if kind=="load_links":
            self.paths=linked_sources(self.d)
            self.form.addRow(label("Upstream occurrences"))
            self.form.addRow(label("\n".join(m.label(p) for p in self.paths) or "No linked occurrence in the Work Part."))
        else:
            selected=w.view.selected.partition("@")[0]
            self.paths=[path for path in m.owners if path]
            entries=[(p,m.label(p)+(" · unloaded" if p in m.unloaded else "")) for p in self.paths]
            if kind=="load_component":
                entries=[("*","All unloaded components")]+entries
            self.field("path",selected if selected in self.paths else (entries[0][0] if entries else ""),entries,text="Occurrence")
        self.form.addRow(label("This changes the current session. Unloading a branch releases its display and unshared geometry. Other uses remain loaded."))
        self.form.addRow(label("Whole-assembly measurements, links and STEP can read exact geometry on demand. Visible-only transfer excludes unloaded branches."))

    def take(self,uid):
        if "path" in self.fields:
            self.set_value("path",uid.partition("@")[0])

    def prepare(self):
        if self.kind=="load_links":
            paths=self.paths
        else:
            path=self.value("path")
            paths=list(self.d.model.unloaded) if path=="*" else [path]
        state=planned(self.d,paths,self.kind!="unload_component")
        if state==self.d.model.unloaded:
            raise ValueError("No load change for this selection")
        return SimpleNamespace(model=simulate(self.d.model,state),uid="",absence=state)

    def preview(self,c):
        self.window.refresh_scene(c)

    def status(self,c):
        return f"{len(c.absence)} unloaded after this change. No feature or occurrence will be removed."

    def apply_now(self,close=False):
        if self.change is None:
            return
        if self.epoch!=(self.d.owner,self.d.revision,self.d.work):
            return self.invalid(ValueError("Reopen the load command after editing the assembly"))
        try:
            install(self.d.model,self.change.absence)
        except (ValueError,RuntimeError) as exc:
            return self.invalid(exc)
        self.window.cancel()
        self.window.sync()

    def dispose(self):
        self.window.refresh_scene()
