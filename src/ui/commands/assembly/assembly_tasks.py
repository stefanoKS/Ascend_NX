"""Assembly commands operating on immediate occurrences of the work part."""


from PySide6.QtCore import QEvent, QSignalBlocker
from PySide6.QtWidgets import QCheckBox,QFileDialog,QMessageBox

from assembly import actions
from assembly.solver import KINDS
from assembly.constraints.relations import match
from core.design import index
from core.features import reference_type
from core.frames import ABS
from core.rigid import inverse
from core.topology import kind_of,display_name
from assembly.constraints.constraint_refs import picked as geometry_pick, edge_kind
from assembly.components.deform import component_state

from ui.editor import label,button
from ui.parameters.placement import PlacementControls
from ui.parameters.reference_steps import ReferenceStep
from ui.task import Task


_PICK_FIELDS = {
    "constraint": {
        "moving": "Moving part", "local": "Moving object", "local2": "Other side",
        "reference": "Reference", "remote": "Fixed object", "remote2": "Other boundary",
        "about": "Reference axis",
    },
    "move_component": {
        "moving": "Component", "origin_ref": "From", "destination_part": "Destination",
        "destination_ref": "To", "pivot": "Rotate about",
    },
    "mirror_component": {
        "moving": "Component", "plane": "Mirror plane", "existing": "Opposite part",
        "source_frame": "Source frame", "target_frame": "Opposite frame", "other": "Additional part",
    },
}


def anchor_type(nodes, key):
    if edge_kind(key):
        return "axis"
    datum = reference_type(nodes, key)
    if datum:
        return datum
    return kind_of(key)


def anchor_filter(relation):
    if relation in ("Coaxial", "Hinge", "Slide", "Concentric"):
        return "axis"
    if relation in ("Touch", "Distance", "Align", "Planar", "Center"):
        return "plane"
    return None


class AssemblyReferences:
    """Resolve an exact local anchor in the current Work Part and occurrence path."""

    def owner(self, cid):
        return self.cs[cid]["definition"] if cid else self.d.target

    def anchors(self, cid, required=None):
        owner = self.owner(cid)
        names = {uid: n["name"] for uid, n in self.nodes.items()}
        names.update({f["id"]: f["name"] for f in self.graph[owner]["features"]})
        names.update({r["key"].partition(".")[0]:r["name"] for r in self.graph[owner].get("hand_anchors",[])})
        out = []
        state=component_state(self.d.active,self.d.model.parts,self.cs[cid]) if cid in self.cs else self.d.active
        for key in state.frames:
            if required and anchor_type(self.nodes, key) != required:
                continue
            uid, sep, subname = key.partition(".")
            text = names.get(uid, uid) + (" · " + display_name(subname) if sep else "")
            out.append((key, text))
        if required in (None,"axis"):
            for key in sorted(self.picked_edges.get(cid,())):
                fid,_,suffix=key.partition(".")
                values=suffix.removeprefix(edge_kind(key)).strip().split(",")
                point=", ".join(f"{float(x):.5g}" for x in values[:3])
                out.append((key,names.get(fid,fid)+" · "+edge_kind(key)+f" at ({point})"))
        return out

    def component_at(self, path):
        if self.kind in _PICK_FIELDS:
            cid = path.rpartition("/")[2]
            full = self.parent_path + "/" + cid if self.parent_path else cid
            return cid if path == full and cid in self.cs else ""
        if path in self.cs:
            return path
        if self.kind == "replace_component":
            parent, _, cid = path.rpartition("/")
            return cid if parent == self.parent_path and cid in self.cs else ""
        if self.d.work:
            if not path.startswith(self.d.work + "/"):
                return ""
            path = path[len(self.d.work) + 1 :]
        first = path.split("/")[0]
        return first if first in self.cs else ""

    def _resolve_pick(self, uid):
        if (self.d.owner, self.d.revision, self.d.work) != self.epoch:
            raise ValueError("The Work Part or model changed. Reopen the command.")
        path, sep, item = uid.partition("@")
        cid = self.component_at(path)
        if sep:
            if not path or not item or (not cid and path != self.parent_path):
                raise ValueError("Choose geometry on an immediate component or the Work Part")
        elif not cid:
            item = uid
        state = component_state(self.d.active, self.d.model.parts, self.cs[cid]) if cid else self.d.active
        fid, suffix, sub = item.partition(":")
        if suffix:
            shape = state.shapes.get(fid)
            if shape is None or sub[:4] not in ("Face", "Edge") or not sub[4:].isdecimal():
                raise ValueError("Choose an existing face or edge")
            count = len(shape.Faces if sub.startswith("Face") else shape.Edges)
            if not 1 <= int(sub[4:]) <= count:
                raise ValueError("The selected face or edge no longer exists")
        elif item and item not in state.frames and item not in state.shapes:
            raise ValueError("Select an immediate component or a valid reference in the Work Part")
        if not cid and not item:
            raise ValueError("Select a component or reference")
        return cid, item, state


class AssemblyTask(AssemblyReferences, Task):
    def __init__(self, window, kind, uid=None):
        super().__init__(window, kind, uid if kind == "constraint" else None)
        self.steps = {}
        self.graph = self.d.design
        self.parent_path = self.d.work
        picked = window.view.selected.partition("@")[0].partition(":")[0]
        if kind=="replace_component" and picked in self.d.model.occurrences:
            self.parent_path=picked.rpartition("/")[0]
        self.parent_key=self.d.model.owners[self.parent_path]
        self.part = self.graph[self.parent_key]
        self.nodes = self.d.nodes
        for state in self.d.model.parts.values():
            self.nodes.update(state.geometry_datums)
        self.cs = {c["id"]: c for c in self.part["components"] if c["id"] in self.d.model.parts[self.parent_key].poses}
        self.mates = index(self.part["mates"])
        self.picked_edges={}
        self.values=None
        self.pair_controls = None
        self.placement = None
        self.members = {}
        self.source = ""
        self.selected = set(window.selected_ids())
        current = self.mates.get(self.uid, {})
        selected = uid if uid in self.cs else window.selected_id()
        if kind in _PICK_FIELDS and picked:
            selected = self.component_at(picked)
        if kind=="replace_component" and picked in self.d.model.occurrences:
            selected=picked.split("/")[-1]
        chosen = current.get("moving", selected)
        chosen = chosen if chosen in self.cs else ""
        components = [(k, c["name"]) for k, c in self.cs.items()]
        if kind=="replace_component" or kind in _PICK_FIELDS:
            from ui.commands.applications.structure_tasks import _distinct
            components=list(_distinct(components))
        # Exclude ancestors. A reused definition cannot contain itself.
        ancestors = {self.d.model.owners[""]}
        path = ""
        for segment in self.parent_path.split("/"):
            if segment:
                path = path + "/" + segment if path else segment
                ancestors.add(self.d.model.owners[path])
        definitions = [(k, p["name"]) for k, p in self.graph.items() if k not in ancestors]
        if kind == "constraint":
            route = (getattr(window, "_opening", None) or ("",))[0].partition("/")[2]
            kinds = tuple(k for k in KINDS if k != "Cylindrical")
            self.field("kind", current.get("kind", route if route in kinds else "Coaxial"), kinds)
            self.field("name", current.get("name", "")).setPlaceholderText("Use relation name")
        if kind not in ("add_component", "subassembly"):
            self.field("moving", chosen, [("", "Select component")] + components)
            self.active = "moving" if not chosen else "reference" if kind == "constraint" else ""

        if kind == "add_component":
            self.field("definition", "", [("", "Create a new part")] + definitions)
            self.file_controls()
            self.field("new_name", "Part " + str(len(self.graph)))
            self.field("name", "").setPlaceholderText("Use part name")
            self.field("fixed", False, text="Fix at this position")
            self.field("new_work", False)
        elif kind == "move_component":
            self.field("motion","Dynamic",["Dynamic","Point to Point","CSYS to CSYS","Orient","Radial Distance","Absolute Pose"])
            self.field("origin_ref","",[],text="From")
            self.field("destination_part","",[("","Work part")]+components,text="Destination")
            self.field("destination_ref","",[],text="To")
            self.field("radial_step",0,text="Radial distance").setToolTip(
                "Move the selected point away from the reference axis. Enter a negative length to move inward.")
            self.field("space", "Parent", ["Parent", "Local", "Absolute"])
            self.field("rigid_partners",False,text="Include rigid partners")
            self.field("copy", False, text="Copy components")
            from assembly.kinematics.group_motion import COPY_MODES
            self.field("copy_mode","Free",COPY_MODES,text="Copies")
            self.field("copy_sets",True,text="Copy reference sets").setToolTip(
                "Keep the display subsets assigned to the source occurrences, including nested members. "
                "Clear to show all copied bodies."
            )
            self.copy_note=label("Copies use the same parts. External mates and fixed placements remain on the originals.")
            self.form.addRow(self.copy_note)
            origins = [("", "Component origin")]
            origins.extend(self.anchors("", "point"))
            self.field("pivot", "", origins, text="Rotate about").setToolTip(
                "Use this fixed point for panel angles and the three rotation grips. "
                "Translation grips stay on the component."
            )
        elif kind == "constraint":
            self.field("local", "", [])
            self.field("local2","",[],text="Other moving side")
            self.field("reference", current.get("reference", ""), [("", "Work part")] + components)
            self.field("remote", "", [])
            self.field("remote2","",[],text="Other fixed side")
            self.field("reverse", current.get("reverse", False), text="Reverse reference direction")
            self.field("distance", current.get("distance", 0), text="Offset")
            self.field("angle", current.get("angle", 0))
            self.field("directed",bool(current.get("about")),text="Signed angle about an axis")
            self.field("about","",[],text="Reference axis")
            self.field("lock", current.get("lock", False))
            for field,role in (("local","moving"),("remote","reference"),("about","reference")):
                key=current.get(field,"")
                if edge_kind(key):
                    self.picked_edges.setdefault(current.get(role,""),set()).add(key)
            self.relation_options(current)
            self.field("delay_position", False, text="Delay Position Update")
            from .constraint_values import Values
            self.values=Values(self)
            if route == "Auto Align":
                self.form.addRow(label("Drag one object onto another or select two objects"))
            elif route not in ("Parallel","Perpendicular","Concentric","Coaxial","Coincident"):
                self.form.addRow(label(
                    "Pick faces, circular rims or straight edges. Drag the handle or edit the value in view. Formulas stay linked until edited."
                ))
        elif kind == "mirror_component":
            from ui.commands.modeling.mirror_options import Options
            self.mirror_options=Options(self,chosen,definitions)
        elif kind == "replace_component":
            self.field("definition", "", [("", "Choose replacement")] + list(_distinct(definitions)))
            self.file_controls()
            self.field("matching",False,text="Replace every matching sibling")
            self.field("shared",False,text="Apply to all uses of this parent")
            self.replacement_note=label("")
            self.form.addRow(self.replacement_note)
            self.replacement_pair=None
            self.mapping_keys={}
            from .replace_options import Transfer
            self.transfer=Transfer(self)
        elif kind == "make_unique":
            self.field("name", "").setPlaceholderText("New independent part name")
        elif kind == "subassembly":
            self.field("name", "Subassembly")
            self.form.addRow(label("Selecting a pattern seed also moves its driven members."))
            if self.part.get("arrangements"):
                self.field("arrangements",False,text="Transfer affected arrangement entries")
                self.form.addRow(label(", ".join(a["name"] for a in self.part["arrangements"])))
            if len(self.d.model.uses(self.d.target))>1:
                self.field("shared",False,text="Apply to all shared uses")
        if kind in ("add_component", "move_component", "subassembly"):
            self.form.addRow(
                label(
                    "Translation and rotation"
                    if kind == "move_component"
                    else "Placement in the work part",
                    "heading",
                )
            )
            for key in ("x", "y", "z", "rx", "ry", "rz"):
                self.field(key, 0)
        if kind == "move_component":
            self.placement = PlacementControls(self)
            self.form.addRow(self.placement)
            from ui.commands.review.review_tasks import MotionChecks
            self.checks=MotionChecks(self)
        if kind in ("subassembly", "move_component"):
            self.form.addRow(
                label("Components" if kind == "subassembly" else "Move together", "heading")
            )
            for cid, name in components:
                box = QCheckBox(name)
                box.setChecked(cid in self.selected and (kind == "subassembly" or cid != chosen))
                box.toggled.connect(self.input_changed)
                self.members[cid] = box
                self.form.addRow(box)
        for key, text in _PICK_FIELDS.get(kind, {}).items():
            if key not in self.fields:
                continue
            box = self.fields[key]
            row, _ = self.form.getWidgetPosition(box)
            visible = self.form.isRowVisible(box)
            old = self.form.takeRow(row)
            old.labelItem.widget().hide()
            old.labelItem.widget().deleteLater()
            clear = key in ("moving", "other", "existing", "local2", "remote2", "pivot")
            step = ReferenceStep(
                key, text, box, self.arm, self.clear_pick,
                required=key not in ("local2", "other", "pivot"),
                empty_valid=key in ("reference", "destination_part"),
                restore=not clear,
            )
            self.form.insertRow(row, step, box)
            self.form.setRowVisible(box, visible)
            self.steps[key] = step
            box.activated.connect(lambda _, key=key: self._picked(key))
        if kind == "constraint" and not self.uid:
            from .relation_collectors import PAIRED, RelationCollectors
            if route in PAIRED:
                self.pair_controls = RelationCollectors(self, route)
        self.assembly_selection = None
        if kind in ("constraint","move_component"):
            from .assembly_picks import AssemblySelection
            self.assembly_selection = AssemblySelection(self)
        if kind == "move_component":
            self.fields["motion"].currentIndexChanged.connect(lambda: self.arm(self.first_pick()))
        elif kind == "mirror_component" and "several" in self.fields:
            self.fields["several"].toggled.connect(
                lambda on: self.arm("other" if on and self.value("moving") else self.first_pick())
            )

    def start(self):
        ordered = getattr(self,"starting_picks",())
        if self.pair_controls and len(ordered)>1:
            # Do not preview the primary item against a default Work Part
            # reference when the operator supplied both sides explicitly.
            self.set_value("moving","")
            self.steps["reference"].empty_valid = False
            super().start()
            self.arm("moving")
            if len(ordered)!=2:
                self.invalid("Select one motion object and one stationary object")
            else:
                self.pair_controls.drag(ordered[:1],ordered[1:])
            return
        super().start()
        if not self.steps:
            return
        selected = self.window.view.selected
        if self.kind == "constraint" and not self.uid and self.value("moving") and (
            ":Face" in selected or ":Edge" in selected
        ):
            self.arm("local")
            self.take(selected)
        else:
            self.arm(self.active or self.first_pick())

    def first_pick(self):
        if not self.value("moving"):
            return "moving"
        if self.kind == "constraint":
            return "reference"
        if self.kind == "mirror_component":
            return "plane"
        return "moving" if self.value("motion") in ("Dynamic", "Absolute Pose") else "origin_ref"

    def eventFilter(self, obj, event):
        # Numeric entry and tab navigation must not reroute the next viewport hit.
        if event.type() == QEvent.Type.FocusIn and self.steps:
            return False
        return super().eventFilter(obj, event)

    def clear_pick(self, key):
        if self.pair_controls and key == "reference":
            return self.pair_controls.clear_reference()
        if self.kind=="move_component" and key=="moving":
            # Clearing the collection must not carry hidden members into a new move.
            for control in (*self.members.values(), self.collect_components):
                with QSignalBlocker(control):
                    control.setChecked(False)
        box = self.fields[key]
        default = ""
        if key in ("local", "remote"):
            default = "ABS.XY" if anchor_filter(self.value("kind")) == "plane" else "ABS.Z"
        elif key in ("origin_ref", "destination_ref"):
            default = "ABS.O" if box.findData("ABS.O") >= 0 else "ABS.Z" if box.findData("ABS.Z") >= 0 else "ABS"
        elif key in ("source_frame", "target_frame", "plane", "about"):
            default = {"plane": "ABS.YZ", "about": "ABS.Z"}.get(key, "ABS")
        self._select_value(key, default)
        self.arm(key)

    def _select_value(self, key, value):
        if self.value(key) != value:
            return self.set_value(key, value)
        # A rejected pick invalidates the preview but preserves the previous input.
        # Re-selecting it doesn't generate a combo box change signal.
        if self.change is None and not self.applied:
            self.input_changed()
        return True

    def _picked(self, key):
        if key in ("moving", "local", "local2") and self.kind == "constraint":
            key = "reference" if self.value("moving") else "moving"
        elif key in ("reference", "remote") and self.kind == "constraint":
            if self.pair_controls:
                self.pair_controls.confirm_reference()
            if self.pair_controls or self.value("kind") == "Bond":
                key = "reference"
            elif self.value("kind") == "Center" and not self.value("remote2"):
                key = "remote2"
            else:
                key = "remote"
        elif key in ("origin_ref", "destination_part"):
            key = "destination_ref"
        elif key == "source_frame":
            key = "target_frame"
        elif key == "moving":
            key = self.first_pick()
        self.arm(key)

    def advance_selection(self):
        if self.ok.isEnabled() or self.applied:
            return False
        for key, step in self.steps.items():
            if step.required and not step.complete and step.isEnabled() and self.form.isRowVisible(self.fields[key]):
                if key == self.active:
                    return False
                self.arm(key)
                self.scroll.ensureWidgetVisible(step)
                return True
        return False

    def refresh(self):
        super().refresh()
        if self.steps and not self.building:
            if self.kind=="move_component":
                self.assembly_selection.count()
            for step in self.steps.values():
                step.sync()
            if self.pair_controls:
                self.pair_controls.refresh()
            if self.active in self.steps and not self.form.isRowVisible(self.fields[self.active]):
                self.arm(self.first_pick())

    def file_controls(self):
        self.staged=None
        self.source_key=None
        self.browse=button("Browse native part or STEP…",self.browse_source)
        self.form.addRow(self.browse)
        self.source_notice=label("")
        self.form.addRow(self.source_notice)
        self.form.setRowVisible(self.source_notice,False)

    def browse_source(self):
        from pathlib import Path
        from assembly.components.insert import stage,summary
        from assembly.components.replacement_source import prepare
        from ui.transfer import show_report
        swap=self.kind=="replace_component"
        title="Choose a replacement" if swap else "Add saved component"
        path,_=QFileDialog.getOpenFileName(self,title,"","Parts and assemblies (*.FCStd *.step *.stp)")
        if not path:
            return
        try:
            data=stage(path)
            if data["report"] and not show_report(self.window,data["report"],accept=True):
                return
            source=prepare(self.d,data) if swap else data
            key=source.definition if swap else "external"
            notice=Path(path).name+"\n"+summary(self.d,data,replacement=swap)
        except (ValueError,OSError,RuntimeError,ArithmeticError) as exc:
            QMessageBox.warning(self,"Cannot load replacement" if swap else "Cannot add component",str(exc))
            return
        box=self.fields["definition"]
        with QSignalBlocker(box):
            n=box.findData(self.source_key) if self.source_key else -1
            if n>=0:
                box.removeItem(n)
            box.addItem("Embed "+data["name"],key)
            box.setCurrentIndex(box.count()-1)
        self.staged=source
        self.source_key=key
        self.source_notice.setText(notice)
        self.source_notice.setToolTip(str(path))
        self.input_changed()

    def reset_options(self,ref,options,default,initial=None):
        box=self.fields[ref]
        before=(initial or {}).get(ref,box.currentData())
        if before and before not in dict(options) and initial:
            options.insert(0,(before,"Missing · reselect"))
        selected=before if before in dict(options) else default
        if [(box.itemData(i),box.itemText(i)) for i in range(box.count())]==options and box.currentData()==selected:
            return
        box.blockSignals(True)
        box.clear()
        for key,text in options:
            box.addItem(text,key)
        box.setCurrentIndex(box.findData(selected))
        box.blockSignals(False)

    def relation_options(self,initial=None):
        kind=self.value("kind")
        category=anchor_filter(kind)
        options=self.anchors(self.value("reference"),"axis")
        self.reset_options("about",options,"ABS.Z",initial)
        default="ABS.XY" if category=="plane" else "ABS.Z"
        for member,ref in (("moving","local"),("reference","remote")):
            cid=self.value(member)
            options=self.anchors(cid,category)
            self.reset_options(ref,list(options),default,initial)
            self.show_field(ref,kind!="Bond")
            self.show_field(ref+"2",kind=="Center")
            if kind=="Center":
                hint="Use moving center plane" if ref=="local" else "Select second boundary"
                self.reset_options(ref+"2",[("",hint)]+options,"",initial)
        self.show_field("reverse",kind!="Bond")

    def controls(self):
        k = self.kind
        moving = self.value("moving") if "moving" in self.fields else ""
        if k in ("add_component","replace_component"):
            self.form.setRowVisible(self.source_notice,self.value("definition")==self.source_key)
        if k == "add_component":
            self.show_field("new_name", not self.value("definition"))
        elif k=="replace_component":
            self.transfer.refresh(moving)
        elif k == "move_component":
            motion=self.value("motion")
            self.show_field("copy_mode",self.value("copy"))
            self.show_field("copy_sets",self.value("copy"))
            self.form.setRowVisible(self.copy_note,self.value("copy"))
            radial=motion=="Radial Distance"
            matched=motion in ("Point to Point","CSYS to CSYS","Orient","Radial Distance")
            self.show_field("radial_step",radial)
            for field in ("origin_ref","destination_part","destination_ref"):
                self.show_field(field,matched)
            if matched:
                category,default=("point","ABS.O") if motion in ("Point to Point","Radial Distance") else ("csys","ABS")
                self.form.labelForField(self.fields["origin_ref"]).setText("Measure point" if radial else "From")
                self.form.labelForField(self.fields["destination_ref"]).setText("Axis" if radial else "To")
                self.reset_options("origin_ref",self.anchors(moving,category),default)
                if radial:
                    category,default="axis","ABS.Z"
                self.reset_options("destination_ref",self.anchors(self.value("destination_part"),category),default)
            for k in ("x","y","z","rx","ry","rz"):
                self.show_field(k,not matched)
            for k in ("space","pivot"):
                self.show_field(k,motion=="Dynamic")
            self.placement.setVisible(motion=="Dynamic")
            if moving != self.source:
                self.placement.clear()
                self.source = moving
            for cid, box in self.members.items():
                self.form.setRowVisible(box, cid != moving)
        elif k == "constraint":
            self.relation_options()
            kind = self.value("kind")
            self.values.controls(kind)
        elif k == "mirror_component":
            self.mirror_options.controls()

    def moving_mates(self, cid):
        return [
            mid for mid, m in self.mates.items() if m["moving"] == cid and not m.get("suppressed")
        ]

    def placement_frame(self, values, cid=""):
        q = self.d.result.quantities
        if values.get("motion") in ("Orient","Radial Distance"):
            from assembly.kinematics.travel import orient,radial
            selected=(self.d,cid,values["origin_ref"],values["destination_part"],values["destination_ref"])
            return orient(*selected) if values["motion"]=="Orient" else radial(*selected,values["radial_step"])
        if values.get("motion") in ("Point to Point","CSYS to CSYS"):
            return match(self.d,cid,values["origin_ref"],values["destination_part"],
                         values["destination_ref"],point=values["motion"]=="Point to Point")
        delta = tuple(q.read(values[k], "length") for k in "xyz")
        angles = tuple(q.read(values["r" + k], "angle") for k in "xyz")
        if not cid:
            return ABS.offset(delta, angles)
        if values.get("motion")=="Absolute Pose":
            from core.rigid import relative
            return relative(self.d.model.world[self.d.work],ABS.offset(delta,angles))
        initial = self.d.active.poses[cid]
        spaces = {
            "Parent": ABS,
            "Local": initial,
            "Absolute": inverse(self.d.model.world[self.d.work]),
        }
        pivot = self.d.active.frames[values["pivot"]].o if values["pivot"] else None
        numeric = actions.displacement(initial, delta, angles, spaces[values["space"]], pivot)
        from assembly.kinematics.group_motion import grip_steps
        return grip_steps(numeric,self.placement.motions(),q,self.d.active.frames,pivot)

    def prepare(self):
        if self.placement:
            self.checks.clear()
        self.controls()
        k, d, v = self.kind, self.d, self.inputs()
        members = [cid for cid, box in self.members.items() if box.isChecked()]
        if k == "add_component":
            key = v["definition"]
            if key=="external":
                from assembly.components.insert import insert
                return insert(d,self.staged,v["name"],self.placement_frame(v),v["fixed"])
            part_name = self.graph[key]["name"] if key else v["new_name"] or v["name"]
            return actions.add_component(
                d,
                v["name"] or part_name,
                key,
                new_name=part_name,
                frame=self.placement_frame(v),
                fixed=v["fixed"],
            )
        if k == "subassembly":
            return actions.regroup(d, members, v["name"], self.placement_frame(v),
                                   arrangements=v.get("arrangements",False),shared=v.get("shared",False))
        cid = v["moving"]
        if cid not in self.cs:
            raise ValueError("Select a component in the work part")
        if k == "move_component":
            change = self.checks.move(
                cid, self.placement_frame(v, cid), duplicate=v["copy"], more=members
            )
            if not v["copy"] and v["contact_rule"]=="Off":
                for member in members:
                    if member!=cid:
                        path = "/".join(filter(None,(self.parent_path,member)))
                        self.path_colors[path] = (.12,.72,.7)
            return change
        if k == "constraint":
            if self.pair_controls and not (v["reference"] or self.steps["reference"].empty_valid):
                raise ValueError("Select the stationary object")
            return actions.constrain(
                d,
                v["kind"],
                cid,
                v["reference"],
                v["local"],
                v["remote"],
                uid=self.uid,
                name=v["name"] or v["kind"],
                reverse=v["reverse"] and (not self.pair_controls or self.pair_controls.can_reverse()),
                distance=v["distance"] if self.form.isRowVisible(self.fields["distance"]) else 0,
                angle=v["angle"] if self.form.isRowVisible(self.fields["angle"]) else 0,
                lock=v["lock"] and v["kind"]!="Bond" and not self.values.signed,
                about=v["about"] if v["kind"]=="Angle" and v["directed"] else "",
                suppress_uid=v["suppress_uid"],
                local2=v["local2"] if v["kind"]=="Center" else "",
                remote2=v["remote2"] if v["kind"]=="Center" else "",
            )
        if k == "mirror_component":
            return self.mirror_options.plan(v)
        if k == "make_unique":
            return actions.make_unique(d, cid, v["name"] or self.cs[cid]["name"] + " independent")
        if k == "replace_component":
            if not v["definition"] or v["definition"] == self.owner(cid):
                raise ValueError("Choose a different definition")
            return self.transfer.plan(v)
        raise ValueError("Unknown assembly command")

    def preview(self, change):
        if self.values and self.value("delay_position"):
            self.window.display()
            self.values.drag = self.window.view.handle = None
            self.values.dimensions.locate({})
            return
        super().preview(change)
        if self.values:
            self.values.display(change)
        if self.placement:
            self.show_triad(change.model, change.uid)

    def adjust(self,value):
        if self.values:
            self.values.adjust(value)

    def invalid(self,exc):
        if self.pair_controls and str(exc) in ("Select a component in the work part", "Select the stationary object"):
            super().invalid(exc)
            if not self.value("moving"):
                self.feedback.setText("Select the moving component or its geometry")
            self.feedback.setStyleSheet("")
            return
        if self.placement and (self.d.owner,self.d.revision,self.d.work)!=self.epoch:
            self.checks.clear()
        if self.values:
            self.values.failed(exc)
        super().invalid(exc)
        if self.kind=="replace_component":
            self.transfer.show_source()

    def show_triad(self, model, uid):
        view = self.window.view
        view.triad = None
        if self.value("motion")=="Dynamic" and self.placement.automatic.isChecked():
            pole=self.value("pivot")
            point=self.d.active.frames[pole].o if pole else None
            self.placement.triad.bind(model.parts[self.d.target].poses[uid], uid,rotation_center=point)
            view.triad = self.placement.triad
        view.update()

    def status(self, change):
        built = change.model.parts[self.parent_key]
        cid = self.value("moving") if self.kind == "constraint" else change.uid
        free = built.freedom[cid]
        text = f"{free} remaining degrees of freedom"
        if free == 1:
            text = "1 remaining degree of freedom"
        if self.kind=="constraint" and self.value("kind")=="Auto Align":
            import json
            m=index(json.loads(change.design)[self.d.target]["mates"])[change.uid]
            inferred=m["inferred"]
            if inferred=="Align" and bool(m.get("opposed")) != bool(m.get("reverse")):
                inferred="Touch"
            text=inferred+" · "+text
        if self.kind=="constraint" and self.value("suppress_uid"):
            text+="\nWill suppress "+self.mates[self.value("suppress_uid")]["name"]
        if self.kind=="move_component" and self.checks.note:
            text+="\n"+self.checks.note
        if built.diagnostics[cid]:
            text += " · " + ", ".join(built.diagnostics[cid])
        if self.kind=="mirror_component":
            text+=self.mirror_options.summary(change)
        if self.kind=="replace_component":
            text+=self.transfer.summary()
        return text

    def arm(self, key):
        self.active = key
        if self.assembly_selection:
            self.assembly_selection.arm(key)
        if self.pair_controls:
            self.pair_controls.arm(key)
        if not self.steps:
            self.applied = False
            return
        for name, step in self.steps.items():
            step.active(name == key)
        if key in self.steps:
            prompt = "Select " + self.steps[key].text().lower()
            if key == "moving" and self.kind == "constraint":
                prompt = "Select the moving component or its geometry"
                if self.value("kind") == "Auto Align" and self.pair_controls:
                    prompt = "Drag one object onto another or select two objects"
            elif key == "reference":
                prompt = "Select geometry on another component or the Work Part"
            self.window.prompt.setText(prompt)

    def _pair(self, member, cid, ref, key, category):
        """Resolve the owner and local reference together before changing either input."""
        if self.fields[member].findData(cid) < 0:
            raise ValueError("Select an available component")
        if key:
            if edge_kind(key) and category in (None, "axis"):
                self.picked_edges.setdefault(cid, set()).add(key)
            choices = self.anchors(cid, category)
            if key not in dict(choices):
                raise ValueError("Select a compatible " + (category or "constraint") + " reference")
            # The normal refresh will restore any extra choices (e.g. Center).
            self.reset_options(ref, choices, key, {ref: key})
        with QSignalBlocker(self.fields[member]):
            self.set_value(member, cid)
        self.input_changed()
        self._picked(ref if key else member)

    def _constraint_pick(self, cid, item, state):
        active = self.active
        local = active in ("moving", "local", "local2")
        member = "moving" if local else "reference"
        if local and not cid:
            raise ValueError("Select the moving component in the Work Part")
        if not local and not self.value("moving"):
            raise ValueError("Select the moving component first")
        if cid == self.value("reference" if local else "moving"):
            raise ValueError("Choose a different component or the Work Part for the reference")
        if active in ("local", "local2", "remote", "remote2", "about") and cid != self.value(member):
            raise ValueError("Choose geometry on the same side of the constraint")
        ref = active if active in ("local2", "remote2", "about") else "local" if local else "remote"
        relation = self.value("kind")
        category = "axis" if ref == "about" else anchor_filter(relation)
        key = None
        if relation != "Bond" and item:
            fid, sep, sub = item.partition(":")
            if sep:
                pick_kind = self.pair_controls.pick_kind() if self.pair_controls else relation
                key = geometry_pick(state, fid, sub, pick_kind, about=ref == "about")
            elif item in state.frames:
                key = item
            elif active not in ("moving", "reference"):
                raise ValueError("Choose geometry for this constraint")
        if not key and active in ("local", "local2", "remote", "remote2", "about"):
            raise ValueError("Select a reference on this component")
        self._pair(member, cid, ref, key, category)

    def _move_pick(self, cid, item, state):
        key = self.active
        if key == "pivot":
            if ":" in item and not cid:
                fid,_,sub = item.partition(":")
                item = geometry_pick(state,fid,sub,"Coincident")
            if cid or not item or not self._select_value("pivot", item):
                raise ValueError("Select a rotation point in the Work Part")
        elif key=="destination_part":
            # This row identifies an occurrence only. Its body ID must not
            # be substituted for a specific point, axis or coordinate system.
            if cid==self.value("moving"):
                raise ValueError("Choose a different destination")
            self._select_value("destination_part",cid)
            self._picked(key)
        elif key in ("destination_ref", "origin_ref"):
            source = key == "origin_ref"
            if source and (not cid or cid != self.value("moving")):
                raise ValueError("Select the origin on the moving component")
            motion = self.value("motion")
            ref = "origin_ref" if source else "destination_ref"
            picked = item
            if ":" in item and motion in ("Point to Point","Radial Distance"):
                fid, _, sub = item.partition(":")
                route = "Coaxial" if motion=="Radial Distance" and not source else "Coincident"
                picked = geometry_pick(state, fid, sub, route)
            category = "point" if motion in ("Point to Point", "Radial Distance") else "csys"
            if motion == "Radial Distance" and not source:
                category = "axis"
            self._pair("moving" if source else "destination_part", cid, ref, picked, category)
        elif cid:
            if self.collect_components.isChecked() and self.value("moving"):
                if cid!=self.value("moving"):
                    self.members[cid].toggle()
                return
            self._select_value("moving", cid)
            if not self.collect_components.isChecked():
                self._picked("moving")
        else:
            raise ValueError("Select a component in the Work Part")

    def _mirror_pick(self, cid, item, state):
        active = self.active
        if active == "plane" and not cid:
            if ":" in item:
                fid, _, sub = item.partition(":")
                item = geometry_pick(state, fid, sub, "Touch")
            if not self._select_value("plane", item):
                raise ValueError("Select a mirror plane in the Work Part")
            self.arm("plane")
            return
        if not cid:
            raise ValueError("Select a component in the Work Part")
        if active == "existing" and self.value("method") == "Existing hand":
            if not self._select_value("existing", self.owner(cid)):
                raise ValueError("Select an available opposite part")
        elif active in ("source_frame", "target_frame"):
            source = self.value("moving")
            if not source:
                raise ValueError("Select the source first")
            opposite = active == "target_frame" and self.value("method") == "Existing hand"
            valid = self.owner(cid) == self.value("existing") if opposite else cid == source
            if not valid or not self._select_value(active, item):
                raise ValueError("Select a frame on the indicated component")
            self._picked(active)
        elif self.mirror_options.uid:
            raise ValueError("The source of this mirror is fixed")
        elif active == "other" and self.value("several"):
            if cid == self.value("moving"):
                raise ValueError("Select a different sibling")
            self._select_value("other", cid)
            self.arm("other")
        elif active == "moving":
            self._select_value("moving", cid)
            self._picked("moving")
        else:
            raise ValueError("Select a mirror plane or activate the component row")

    def take(self, uid):
        if not self.steps:
            path, _, item = uid.partition("@")
            if self.kind == "replace_component" and self.transfer.take(path, item):
                return
            cid = self.component_at(path)
            if not cid:
                return super().take(uid)
            if self.kind == "subassembly":
                self.members[cid].toggle()
            elif "moving" in self.fields:
                self.set_value("moving", cid)
            return
        try:
            cid, item, state = self._resolve_pick(uid)
            if self.kind == "constraint":
                self._constraint_pick(cid, item, state)
            elif self.kind == "move_component":
                self._move_pick(cid, item, state)
            else:
                self._mirror_pick(cid, item, state)
        except (ValueError, RuntimeError) as exc:
            if self.placement:
                self.checks.clear()
                self.window.view.triad = None
            self.invalid(exc)
            self.window.prompt.setText(str(exc))

    def after_commit(self, uid, close):
        if self.placement:
            self.checks.clear()
        switch = self.kind == "add_component" and self.value("new_work")
        if self.values and not close:
            self.mates=index(self.d.design[self.d.target]["mates"])
            self.values.clear_repair()
        if self.kind=="replace_component":
            prior=set(self.graph)
            self.graph=self.d.design
            self.part=self.graph[self.parent_key]
            self.cs={c["id"]:c for c in self.part["components"] if c["id"] in self.d.model.parts[self.parent_key].poses}
            self.mates=index(self.part["mates"])
            self.path_colors={}
            self.replacement_pair=None
            if not close:
                if self.staged:
                    from ui.commands.applications.structure_tasks import _distinct
                    existing=self.fields["definition"]
                    listed={existing.itemData(i) for i in range(existing.count())}
                    choices=[(pid,part["name"]) for pid,part in self.graph.items()
                             if pid in listed or pid not in prior]
                    self.reset_options("definition",[("","Choose replacement"),*_distinct(choices)],"")
                    self.staged=self.source_key=None
                    self.form.setRowVisible(self.source_notice,False)
                self.transfer.refresh(uid)
            uid="/".join(filter(None,(self.parent_path,uid)))
        if self.kind=="add_component" and not (close or switch):
            self.graph=self.d.design
            pid=index(self.graph[self.d.target]["components"])[uid]["definition"]
            box=self.fields["definition"]
            if box.findData(pid)<0:
                box.addItem(self.graph[pid]["name"],pid)
            self.building=True
            box.setCurrentIndex(box.findData(pid))
            self.building=False
            self.form.setRowVisible(self.source_notice,False)
        super().after_commit(uid, close or switch)
        if switch:
            self.window.switch_work("/".join(filter(None, (self.d.work, uid))))
        elif self.placement and not close:
            self.placement.clear()
            # Subsequent moves start at the accepted pose. An old increment
            # must not be applied a second time when a different axis changes.
            self.building = True
            for k in ("x", "y", "z", "rx", "ry", "rz","radial_step"):
                self.set_value(k, 0)
            self.building = False
            self.show_triad(self.d.model, self.value("moving"))

    def dispose(self):
        if self.kind=="replace_component":
            self.transfer.end_pick()
        if self.values:
            self.values.close()
        if self.placement:
            self.checks.clear()
            self.window.view.triad = None
