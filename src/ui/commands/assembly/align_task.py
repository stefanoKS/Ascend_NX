"""Two-pick Align. Preview and storage use the existing exact assembly solver."""
from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QToolButton, QVBoxLayout, QWidget,
)

from assembly import actions
from assembly.constraints.constraint_refs import edge_kind, picked
from ui.commands.applications.structure_tasks import _distinct
from ui.parameters.reference_steps import ReferenceStep
from ui.selection.pick_controls import control
from ui.task import Task, _Section
from .assembly_tasks import AssemblyReferences, anchor_type


class Align(AssemblyReferences, Task):
    compact_window = True
    allow_quick_delay = True
    window_key = "constraint/Align"

    def __init__(self, window, *, lock=False):
        self.window_key = "constraint/Align/Lock" if lock else "constraint/Align"
        super().__init__(window, "constraint", title="Align / Lock" if lock else "Align")
        self.setFixedWidth(302)
        self.graph = self.d.design
        self.parent_path, self.parent_key = self.d.work, self.d.target
        self.nodes = self.d.nodes
        for state in self.d.model.parts.values():
            self.nodes.update(state.geometry_datums)
        part = self.graph[self.parent_key]
        self.cs = {c["id"]: c for c in part["components"] if c["id"] in self.d.active.poses}
        self.labels = dict(_distinct([(k, c["name"]) for k,c in self.cs.items()]))
        self.labels[""] = "Work Part"
        self.picked_edges = {}
        self.steps = {}
        self.selected = {}
        self.pick_eligibility = {}
        self.active = "moving"
        self.target.setVisible(len(self.d.model.uses(self.parent_key)) > 1)
        self.scroll.hide()
        self.layout_main.setContentsMargins(6, 3, 6, 6)
        self.layout_main.setSpacing(3)
        self.contents = QWidget()
        rows = QVBoxLayout(self.contents)
        rows.setContentsMargins(2, 0, 1, 0)
        rows.setSpacing(3)
        self.section = _Section("Geometry to Constrain", self.contents, True)
        self.section.setStyleSheet(
            "QToolButton {text-align:left; color:#16647e; padding:2px; font-weight:600;}"
            "QToolButton:hover{background:#e6f2f6;}"
        )
        self.layout_main.insertWidget(2, self.section)
        self.layout_main.insertWidget(3,self.contents)
        for key,title in (("moving", "Select Motion Object"), ("reference", "Select Stationary Object")):
            box = QComboBox(self)
            box.hide()
            self.fields[key] = box
            step = ReferenceStep(key,title,box,self.arm,self.clear_pick,compact=True)
            self.steps[key] = step
            step.pick.setContextMenuPolicy(Qt.CustomContextMenu)
            step.pick.customContextMenuRequested.connect(lambda _, k=key: self.clear_pick(k))
            step.box.activated.connect(lambda i, k=key: self.choose(k,i))
            rows.addWidget(step)
        self.prefer = QCheckBox("Prefer Center/Axis Over Object")
        self.prefer.setChecked(True)
        self.prefer.setVisible(not lock)
        self.prefer.setToolTip("Use the center or axis of a cylinder, cone, sphere or circular rim. "
                               "Turn off to require plane geometry or a directly selected datum.")
        self.prefer.toggled.connect(self.preference)
        rows.addWidget(self.prefer)
        reverse = QHBoxLayout()
        reverse.addWidget(QLabel("Reverse Direction"),1)
        self.reverse = control("reverse", "Reverse Direction", self)
        self.reverse.setEnabled(False)
        self.reverse.setCheckable(True)
        self.reverse.toggled.connect(self.input_changed)
        self.reverse.setStyleSheet(self.reverse.styleSheet()+
            "QToolButton:checked {background:#ffda59; border:1px solid #b28219;}")
        reverse.addWidget(self.reverse)
        rows.addLayout(reverse)
        self.advanced = QWidget()
        extra = QFormLayout(self.advanced)
        extra.setContentsMargins(3,0,3,1)
        extra.setVerticalSpacing(3)
        self.name = QLineEdit("Align / Lock" if lock else "Align")
        self.name.textChanged.connect(self.input_changed)
        extra.addRow("Name", self.name)
        self.offset = QLineEdit("0")
        self.offset.textChanged.connect(self.input_changed)
        extra.addRow("Offset", self.offset)
        self.lock = QCheckBox("Lock rotation")
        self.lock.setChecked(lock)
        self.lock.setVisible(not lock)
        self.lock.toggled.connect(self.lock_changed)
        extra.addRow(self.lock)
        self.delay = QCheckBox("Delay Position Update")
        self.delay.setToolTip("Keep the committed position on screen until OK or Apply.")
        self.delay.toggled.connect(self.input_changed)
        extra.addRow(self.delay)
        for key, title in (("moving","Motion Object"),("reference","Stationary Object")):
            box = self.fields[key]
            extra.addRow(title,box)
            box.show()
        self.fold = QToolButton()
        self.alignment_fold = self.fold
        self.fold.setObjectName("alignmentDetails")
        self.fold.setAutoRaise(True)
        self.fold.setAccessibleName("More Options")
        self.fold.setToolTip("More Options · references, name, offset and rotation")
        self.fold.setCheckable(True)
        self.fold.setArrowType(Qt.UpArrow)
        self.fold.setFixedSize(42,15)
        self.fold.toggled.connect(self.expand)
        self.advanced.hide()
        self.layout_main.insertWidget(4,self.advanced)
        self.layout_main.insertWidget(5,self.fold,0,Qt.AlignHCenter)
        self.layout_main.insertStretch(6,1)
        self.feedback.setWordWrap(True)
        self.feedback.hide()
        self.layout_main.setSizeConstraint(self.layout_main.SizeConstraint.SetMinimumSize)
        for button in (self.ok,self.apply,self.cancel):
            button.setMinimumWidth(59)

    def start(self):
        self.building = False
        w=self.window
        if w.filter.currentData() not in (*self.selection_types("moving"),"all","mixed"):
            w.set_filter("all")
        self.arm("moving")
        candidates = tuple(getattr(self,"starting_picks",())) or (self.window.view.selected,)
        if len(candidates)>2:
            self.invalid("Select one motion object and one stationary object")
            return
        for selected in candidates:
            if selected and ("@" in selected or self.selected) and (
                    ":Face" in selected or ":Edge" in selected or "." in selected):
                self.take(selected)

    def expand(self, visible):
        self.fold.setArrowType(Qt.DownArrow if visible else Qt.UpArrow)
        if visible:
            for key in self.steps:
                self.load_references(key)
        self.advanced.setVisible(visible)
        self.resize_panel()

    def resize_panel(self):
        host = self.window.command_host
        if host.panel is self and host.isFloating() and not host.is_collapsed():
            self.layout_main.activate()
            host.layout().activate()
            host.resize(host.width(), max(178, self.sizeHint().height()+host.bar.height()+3))

    def arm(self, key):
        self.active = key
        for field, step in self.steps.items():
            step.active(field == key)
        self.window.prompt.setText(self.steps[key].text())

    def advance_selection(self):
        for key in self.steps:
            if key not in self.selected:
                if key == self.active:
                    return False
                self.arm(key)
                return True
        return False

    def selection_types(self, key):
        kinds = ("face","edge","axis","plane") if self.prefer.isChecked() else ("face","axis","plane")
        return kinds if self.lock.isChecked() else (*kinds,"point")

    def lock_changed(self, locked):
        # A point pair has no direction to lock. Discard any options drafted
        # for the previous mode before refreshing the named choices.
        for dialog in self.findChildren(QDialog,"selectionOptions"):
            if dialog.isVisible():
                dialog.reject()
        if locked and self.window.filter.currentData()=="point":
            self.window.set_filter("all")
        if self.advanced.isVisible():
            for key in self.steps:
                self.load_references(key)
        self.input_changed()

    def graphics_candidates(self, candidates, pos):
        view = self.window.view
        if view.pick_filter not in ("all","face"):
            return candidates
        faces=view.scene.hits(view,pos,"face",front_only=True)
        if view.pick_filter=="face":
            return faces
        # A click through a component should not require the operator to turn
        # on Face Filter first. Select from List still offers deeper objects.
        datum=[uid for uid in candidates if uid in view.result.frames]
        edges=view.scene.hits(view,pos,"edge",front_only=True) if self.prefer.isChecked() else []
        return list(dict.fromkeys(faces+edges+datum))

    def accepts_pick(self, uid):
        if self.epoch != (self.d.owner,self.d.revision,self.d.work):
            return False
        # Cache the exact geometry, never the answer for a previous active row.
        key=uid,self.prefer.isChecked()
        if key not in self.pick_eligibility:
            try:
                cid,item,state=self._resolve_pick(uid)
                fid,sep,suffix=item.partition(":")
                if sep:
                    ref=picked(state,fid,suffix,"Auto Align" if key[1] else "Align")
                elif item in state.frames:
                    ref=item
                else:
                    return False
                self.pick_eligibility[key]=cid,anchor_type(self.nodes,ref)
            except (KeyError,ValueError,RuntimeError,ArithmeticError):
                self.pick_eligibility[key]=None
        hit=self.pick_eligibility[key]
        return bool(hit and self.compatible(self.active,*hit))

    def compatible(self,key,cid,family):
        if key=="moving" and not cid:
            return False
        if family not in ("plane","axis","point") or family=="point" and self.lock.isChecked():
            return False
        other=self.selected.get("reference" if key=="moving" else "moving")
        return not other or (cid!=other[0] and family==anchor_type(self.nodes,other[1]))

    def load_references(self, key):
        box = self.fields[key]
        previous = self.selected.get(key)
        with QSignalBlocker(box):
            box.clear()
            box.addItem("Clear selection", "")
            for cid, label in self.labels.items():
                if key == "moving" and not cid:
                    continue
                if key == "reference" and cid == self.selected.get("moving",(None,))[0]:
                    continue
                for ref, name in self.anchors(cid):
                    if not self.compatible(key,cid,anchor_type(self.nodes,ref)):
                        continue
                    box.addItem(label + " · " + name, cid + "@" + ref)
            box.setCurrentIndex(box.findData("@".join(previous[:2])) if previous else 0)
        self.steps[key].sync()

    def choose(self, key, index):
        if not self.fields[key].itemData(index):
            self.clear_pick(key)
            return
        cid,_,ref = self.fields[key].itemData(index).partition("@")
        self.assign(key,cid,ref,False)

    def clear_pick(self, key):
        self.selected.pop(key,None)
        self.fields[key].setCurrentIndex(0 if self.fields[key].itemData(0)=="" else -1)
        self.steps[key].sync()
        if self.advanced.isVisible():
            self.load_references("reference" if key=="moving" else "moving")
        self.arm(key)
        self.input_changed()

    def preference(self, enabled):
        # Never reinterpret a round face as a planar support. A datum axis
        # selected explicitly remains an axis in either preference.
        if not enabled:
            for key, (_,_,inferred) in tuple(self.selected.items()):
                if inferred:
                    self.clear_pick(key)
        self.input_changed()

    def take(self, uid):
        try:
            cid, item, state = self._resolve_pick(uid)
            fid, sep, suffix = item.partition(":")
            ref = picked(state, fid, suffix, "Auto Align" if self.prefer.isChecked() else "Align") if sep else item
            if not ref or not sep and ref not in state.frames:
                raise ValueError("Pick a plane, axis or supporting face on the component")
            self.assign(self.active,cid,ref,bool(sep and anchor_type(self.nodes,ref) in ("axis","point")))
        except (KeyError, ValueError, RuntimeError, ArithmeticError) as exc:
            self.invalid(exc)

    def assign(self, key, cid, ref, inferred):
        other = self.selected.get("reference" if key == "moving" else "moving")
        if key == "moving" and not cid:
            self.load_references(key)
            self.invalid("Choose geometry on a moving component")
            return
        if other and other[0] == cid:
            self.load_references(key)
            self.invalid("Choose different components for the two objects")
            return
        family = anchor_type(self.nodes,ref)
        if family == "point" and self.lock.isChecked():
            self.load_references(key)
            self.invalid("Choose two planes or two axes to lock rotation")
            return
        if family not in ("plane","axis","point") or other and family != anchor_type(self.nodes, other[1]):
            self.load_references(key)
            self.invalid("Select two planes, two axes or two points")
            return
        if edge_kind(ref):
            self.picked_edges.setdefault(cid,set()).add(ref)
        self.selected[key] = (cid, ref, inferred)
        box = self.fields[key]
        tag = cid+"@"+ref
        if box.findData(tag) < 0:
            box.addItem(self.labels[cid]+" · "+ref, tag)
        box.setCurrentIndex(box.findData(tag))
        self.steps[key].sync()
        if self.advanced.isVisible():
            self.load_references("reference" if key=="moving" else "moving")
        self.arm("reference" if key=="moving" or "moving" in self.selected else "moving")
        self.input_changed()

    def refresh(self):
        families={anchor_type(self.nodes,ref) for _,ref,_ in self.selected.values()}
        self.offset.setEnabled(not families or families=={"plane"})
        self.reverse.setEnabled(len(self.selected)==2 and families in ({"plane"},{"axis"}))
        self.lock.setEnabled("point" not in families)
        if len(self.selected) < 2:
            self.change = None
            self.ok.setEnabled(False)
            self.apply.setEnabled(False)
            self.feedback.hide()
            self.window.display()
        else:
            super().refresh()
            if self.change is not None:
                self.feedback.hide()
                self.window.prompt.setText(self.status(self.change))
        self.resize_panel()

    def prepare(self):
        moving,local,_ = self.selected["moving"]
        reference,remote,_ = self.selected["reference"]
        relation = {"axis":"Coaxial","point":"Coincident","plane":"Align"}[anchor_type(self.nodes,local)]
        return actions.constrain(self.d,relation,moving,reference,local,remote,
            name=self.name.text().strip() or "Align",reverse=self.reverse.isEnabled() and self.reverse.isChecked(),
            lock=self.lock.isEnabled() and self.lock.isChecked(),distance=self.offset.text() if relation=="Align" else 0,angle=0)

    def preview(self, change):
        self.window.display(None if self.delay.isChecked() else change)

    def status(self, change):
        remaining = change.model.parts[self.parent_key].freedom[self.selected["moving"][0]]
        return f"Align · {remaining} remaining degrees of freedom"

    def invalid(self, exc):
        super().invalid(exc)
        self.feedback.show()
        self.resize_panel()

    def after_commit(self, uid, close):
        super().after_commit(uid,close)
        if not close:
            self.selected.clear()
            self.pick_eligibility.clear()
            for key, step in self.steps.items():
                step.box.clear()
                step.sync()
                if self.fold.isChecked():
                    self.load_references(key)
            self.applied = False
            self.arm("moving")
            self.refresh()
