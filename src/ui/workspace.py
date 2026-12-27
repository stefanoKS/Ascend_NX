"""Work and displayed part coordination for one Modeling session."""
from collections import Counter
from PySide6.QtCore import Qt,QPointF
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QTreeWidget,QTreeWidgetItem,QAbstractItemView,QVBoxLayout,QFrame

from core.design import ROOT,index
from core.features import reference_type
from core.frames import Frame,ZERO
from core.history import face_reference
from core.topology import kind_of
from core.rigid import relative
from .catalog import LIGHTWEIGHT_COMMANDS,STOCK_COMMANDS,STUDY_COMMANDS,COMPOSITE_COMMANDS,ADDITIVE_COMMANDS,STRUCTURE_COMMANDS,ROUTING_COMMANDS,FACET_COMMANDS,ANNOTATION_COMMANDS,NEUTRAL_COMMANDS,AUTOMATION_COMMANDS,SHEET_COMMANDS,RECOGNITION_COMMANDS,REPRESENTATION_COMMANDS,MODULE_COMMANDS,ANALYSIS_COMMANDS,OPERATION_COMMANDS,MOTION_COMMANDS,LINK_COMMANDS,PARTS_COMMANDS,HISTORY_EDIT_COMMANDS,GEOMETRY_COMMANDS,LIBRARY_COMMANDS,DISPLAY_COMMANDS,ASSEMBLY_COMMANDS,HISTORY_COMMANDS,PART_COMMANDS
from .editor import label,button
from .style import icon


class Workspace:
    def init_design(self):
        self.caller=None
        self.display_root=""
        self.displays=[]
        self.datum_shows={}
        self.assembly_page=QFrame()
        self.assembly_page.setObjectName("nav")
        left=QVBoxLayout(self.assembly_page)
        left.setContentsMargins(4,4,4,6)
        left.setSpacing(3)
        self.assembly_label=label("Assembly Navigator","heading")
        left.addWidget(self.assembly_label)
        self.assembly=QTreeWidget()
        t=self.assembly
        from .shell.navigator_options import NavigatorColumns
        t.setAccessibleName("Assembly Navigator")
        self.assembly_columns=NavigatorColumns(self,t,"assembly_columns",(
            ("Component",0,True), ("Show",44,True), ("Work Part",64,True),
            ("Suppress",64,False), ("Definition",120,False), ("Position",89,False),
            ("Count",47,False), ("Constraints",78,False), ("Status",92,False),
        ), self.assembly_options)
        t.headerItem().setToolTip(2,"Make this occurrence the Work Part")
        t.headerItem().setToolTip(6,"Number of sibling occurrences sharing this definition")
        t.headerItem().setToolTip(7,"Show Constraints of Component")
        t.setIndentation(14)
        t.setMinimumHeight(95)
        t.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        t.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        t.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        t.itemClicked.connect(self.assembly_click)
        t.itemDoubleClicked.connect(lambda item,col:self.switch_work(item.data(0,Qt.UserRole)) if col==0 else None)
        t.customContextMenuRequested.connect(self.component_menu)
        left.addWidget(t,1)
        self.assembly_hint=label("")
        left.addWidget(self.assembly_hint)
        self.show_mates = button("Show Constraints of Component",self.component_constraints)
        self.show_mates.setIcon(icon("show_component_constraints"))
        left.addWidget(self.show_mates)
        left.addWidget(button("Add Component",lambda: self.command("add_component")))
        self.occ_items={}
        self.scene_ids={}
        self._work_pose=None

    def assembly_options(self,menu):
        menu.addAction("Expand All",self.assembly.expandAll)
        menu.addAction("Collapse All",self.assembly.collapseAll)

    def component_constraints(self,path=None):
        path = self.view.selected.partition("@")[0] if path is None else path
        if not path or path not in self.occ_items:
            self.prompt.setText("Select an assembly component first")
            return
        self.resources.constraints.show_component(path)

    def assembly_click(self,item,column):
        path = item.data(0,Qt.UserRole)
        if column==2:
            self.switch_work(path)
        elif column==7 and path:
            self.component_constraints(path)
        elif column in (1,3) and path:
            if column==1:
                if path in self.doc.model.world and path not in self.doc.model.unloaded:
                    self.view.selected=path
                    self.visibility("toggle")
            elif self.editor:
                self.prompt.setText("Finish the current command before changing suppression")
            elif path.rpartition("/")[0] != self.doc.work:
                self.prompt.setText("Make the parent assembly the Work Part first")
            else:
                self.select_occurrence(path)
                self.command("suppress")
        else:
            self.select_occurrence(path)

    def set_filter(self,key):
        i=self.filter.findData(key)
        self.filter.setCurrentIndex(max(i,0))

    def selected_id(self):
        sel=self.view.selected.partition(":")[0]
        if "@" in sel:
            sel=sel.split("@")[0]
        if sel in self.occ_items:
            if self.doc.work and sel.startswith(self.doc.work+"/"):
                sel=sel[len(self.doc.work)+1:]
            return sel.split("/")[0]
        return sel

    def selected_ids(self):
        features=[i.data(0,Qt.UserRole) for i in self.tree.selectedItems()]
        paths=[i.data(0,Qt.UserRole) for i in self.assembly.selectedItems()]
        components=[p.split("/")[-1] for p in paths if p and p.rpartition("/")[0]==self.doc.work]
        return list(dict.fromkeys([key for key in features+components if key]))

    def select_occurrence(self,path,*,consume=True):
        if path is None:
            return
        self.gestures.picks.clear()
        self.tree.clearSelection()
        self.view.selected=path
        if path and path in self.doc.model.world:
            self.info.setText(self.doc.model.label(path)+"\nDouble-click to make Work Part")
        if consume and self.editor and (path or self.editor.kind in LINK_COMMANDS) and (self.editor.kind in ASSEMBLY_COMMANDS or self.editor.kind in ROUTING_COMMANDS or self.editor.kind in STRUCTURE_COMMANDS or self.editor.kind in ANALYSIS_COMMANDS or self.editor.kind in LIBRARY_COMMANDS or self.editor.kind in DISPLAY_COMMANDS):
            self.editor.take(path)
        elif not self.editor:
            self.refresh_scene()
            self.inspect()
        self.view.update()

    def component_menu(self,pos):
        item=self.assembly.itemAt(pos)
        if not item or not item.data(0,Qt.UserRole):
            from PySide6.QtWidgets import QMenu
            menu=self.popup=QMenu(self.assembly)
            menu.addAction(icon("add_component"),"Add Component",lambda:self.command("add_component"))
            menu.addAction(icon("display_part"),"Work Root",lambda:self.command("display_part"))
            menu.addAction(icon("constraint"),"Constraint Navigator",self.resources.constraints.show_all)
            menu.popup(self.assembly.viewport().mapToGlobal(pos))
            return
        if item:
            if not item.isSelected():
                self.assembly.setCurrentItem(item)
            self.select_occurrence(item.data(0,Qt.UserRole),consume=False)
        self.context(self.assembly.viewport().mapToGlobal(pos),graphics=False)

    def change_display(self,back=False):
        v,d=self.view,self.doc
        if back:
            while self.displays:
                path,work,focus,cam,scale,hidden,isolated,pan,layers=self.displays.pop()
                if path in d.model.world and work in d.model.world:
                    self.display_root=path
                    self.switch_work(work)
                    v.focus,v.camera,v.scale=focus,cam,scale
                    v.hidden,v.isolation=hidden,isolated
                    v.pan,v.hidden_layers=pan,layers
                    self.sync()
                    v.changed.emit()
                    return
            raise ValueError("There is no earlier display to restore")
        path=v.selected.partition("@")[0]
        if path not in d.model.world or path==self.display_root:
            raise ValueError("Select a different component or assembly to display")
        self.displays.append((self.display_root,d.work,v.focus,v.camera,v.scale,set(v.hidden),v.isolation,QPointF(v.pan),set(v.hidden_layers)))
        self.display_root=path
        v.hidden=set()
        v.isolation=None
        self.switch_work(path)
        v.fit()

    def switch_work(self,path):
        if self.editor:
            self.prompt.setText("Finish or cancel before changing work part")
            return
        if path is None:
            return
        try:
            if self.display_root and path!=self.display_root and not path.startswith(self.display_root+"/"):
                raise ValueError("Return to Previous Display to work outside this subassembly")
            self.doc.make_work_part(path)
            self.view.selected=self.view.hover=""
            self.view.isolation=None
            self.sync()
            self.prompt.setText("Work part changed")
        except ValueError as exc:
            self.prompt.setText(str(exc))

    def maintain_camera(self):
        v=self.view
        now=self.doc.model.world[self.doc.work]
        if self._work_pose and now!=self._work_pose:
            t=relative(now,self._work_pose)
            v.focus=t.point(v.focus)
            v.rebase_clip(t)
            v.camera=Frame(ZERO,t.vector(v.camera.x),t.vector(v.camera.y),t.vector(v.camera.z))
        self._work_pose=now

    def sync_assembly(self):
        d=self.doc
        design=d.design
        root=design[ROOT]
        if self.display_root not in d.model.world:
            self.display_root=""
        collapsed={k for k,i in self.occ_items.items() if i.childCount() and not i.isExpanded()}
        self.assembly.clear()
        self.occ_items={}
        available=bool(root["components"])
        self.assembly.blockSignals(True)
        from .shell.navigator_options import suppression_cell
        from .commands.applications.structure_tasks import _distinct
        counts={}
        relations={}
        self.assembly_records={}
        self.occurrence_labels={owner:dict(_distinct([(c["id"],c["name"]) for c in design[owner]["components"]]))
                                for owner in set(d.model.owners.values())}
        def add(path,parent,title,work=False):
            item=QTreeWidgetItem(parent,[title])
            item.setData(0,Qt.UserRole,path)
            item.setIcon(0,icon("add_component"))
            if work:
                font=item.font(0)
                font.setBold(True)
                item.setFont(0,font)
                item.setText(2,"●")
                item.setToolTip(2,"Work Part")
            else:
                item.setText(2,"○")
                item.setToolTip(2,"Make Work Part")
            item.setTextAlignment(2,Qt.AlignCenter)
            item.setExpanded(path not in collapsed)
            self.occ_items[path]=item
            return item
        def details(item,path,c,owner,position):
            self.assembly_records[path]=c
            if owner not in counts:
                counts[owner]=Counter(r["definition"] for r in design[owner]["components"])
                relations[owner]=Counter(m[k] for m in design[owner]["mates"] for k in ("moving","reference"))
            state=suppression_cell(item,3,c)
            if path in d.model.unloaded:
                state="Unloaded"
            if state!="Active":
                item.setText(2,"")
                item.setToolTip(2,"Load or unsuppress the component first")
            item.setText(4,design[c["definition"]]["name"])
            item.setText(5,position)
            item.setText(6,str(counts[owner][c["definition"]]))
            item.setText(7,str(relations[owner][c["id"]]))
            item.setText(8,state)
            item.setToolTip(7,"Show Constraints of Component")
        root_item=add("",self.assembly,root["name"],not d.work)
        root_item.setText(4,root["name"])
        for path,c in d.model.occurrences.items():
            parent=path.rpartition("/")[0]
            pid=d.model.owners[parent]
            dof=d.model.parts[pid].freedom[c["id"]]
            position="Fixed" if c.get("fixed") else f"{dof} DOF"
            instance=self.occurrence_labels[pid][c["id"]]
            text=instance+"  ·  "+position
            if path in d.model.unloaded:
                text=instance+"  ·  Unloaded"
            installed=getattr(d.model.at(path),"installed_length",None)
            if installed is not None:
                text+=f"  ·  {installed:.6g} mm"
            item=add(path,self.occ_items[parent],text,path==d.work)
            details(item,path,c,pid,position)
            item.setToolTip(0,d.model.label(path)+"\nUses "+design[c["definition"]]["name"])
            if c.get("hidden") or path in d.model.unloaded:
                item.setForeground(0,QColor("#8499ae"))
        for parent,owner in d.model.owners.items():
            for c in design[owner]["components"]:
                if c.get("suppressed"):
                    path="/".join(filter(None,(parent,c["id"])))
                    item=add(path,self.occ_items[parent],self.occurrence_labels[owner][c["id"]]+"  ·  Suppressed")
                    details(item,path,c,owner,"")
        self.assembly.blockSignals(False)
        self.assembly_hint.setText("Double-click a component to make it the Work Part." if available
                                   else "This part has no components. Add a component to create an assembly.")
        self.update_work_caption(design)

    def update_work_caption(self, design=None):
        """Localize labels around the real occurrence and display names."""
        d, caption = self.doc, self.tabs.caption
        design = d.design if design is None else design
        root = design[ROOT]
        displayed = caption("Displayed")
        if root["components"] or root["name"] != "Untitled":
            uses = len(d.model.uses(d.target))
            target = d.model.label(d.work) if d.work else root["name"]
            if getattr(d.model.at(d.work), "installed_key", None):
                target = caption("Nominal") + " · " + target
            shared = "  ·  " + caption(f"{uses} shared uses") if uses > 1 else ""
            name = design[d.model.owners[self.display_root]]["name"]
            text = (f"{caption('Work')}   {target[:36]}{shared}"
                    f"     /     {displayed}   {name[:22]}    ·    {d.units}")
        else:
            name = self.part_name()[:24]
            text = f"{caption('Work part')}    {name}     /     {displayed}    {name}     ·     {d.units}"
        self.work.setText(text)
        self.work.setToolTip(text)

    def fill_history(self):
        d=self.doc
        p=d.design[d.target]
        self.records={}
        for k in ("features","groups","mates","cuts"):
            self.records.update(index(p.get(k,[])))
        for key,r in self.records.items():
            self.names[key]=r["name"]
        def add(rec,parent,kind):
            key=rec["id"]
            suffix="  ·  Rolled Back" if "before_rollback" in rec else "  ·  Suppressed" if rec.get("suppressed") else ""
            item=QTreeWidgetItem(parent,[rec["name"]+suffix])
            item.setIcon(0,icon(kind))
            self.items[key]=item
            if rec.get("suppressed") or rec.get("hidden"):
                item.setForeground(0,QColor("#85939c"))
            return item
        for rec in p["features"]:
            item=add(rec,self.tree,rec["op"])
            if rec["op"] in ("geometry_csys","print_csys") and rec["id"] in d.active.geometry_datums:
                from core.frames import SUBTYPES
                for sub,kind in SUBTYPES.items():
                    key=rec["id"]+"."+sub
                    child=QTreeWidgetItem(item,[self.title_for(key)])
                    child.setIcon(0,icon(kind))
                    self.items[key]=child
        from core.feature_groups import child_first,expand
        groups=index(p["groups"])
        self.view.feature_groups={k:set(expand(groups,[k])) for k in groups}
        for group in child_first(p["groups"]):
            members=[self.items[k] for k in group["members"] if k in self.items]
            if not members:
                continue
            members.sort(key=self.tree.indexOfTopLevelItem)
            insert=self.tree.indexOfTopLevelItem(members[0])
            item=add(group,self.tree,"group")
            if group.get("timestamped"):
                item.setText(0,item.text(0)+"  ·  Timestamped")
            self.tree.takeTopLevelItem(self.tree.indexOfTopLevelItem(item))
            self.tree.insertTopLevelItem(insert,item)
            for child in members:
                self.tree.takeTopLevelItem(self.tree.indexOfTopLevelItem(child))
                item.addChild(child)
            item.setExpanded(True)
        for cut in p.get("cuts",[]):
            add(cut,self.tree,"assembly_cut")
        if p["mates"]:
            folder=QTreeWidgetItem(self.tree,["Constraints"])
            folder.setIcon(0,icon("constraint"))
            folder.setExpanded(True)
            folder.setFlags(folder.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            self.constraint_folder=folder
            for m in p["mates"]:
                add(m,folder,"constraint")
        else:
            self.constraint_folder=None
        if d.model.annotations:
            folder=QTreeWidgetItem(self.tree,["3D Annotations"])
            folder.setIcon(0,icon("annotation_note"))
            folder.setExpanded(True)
            folder.setFlags(folder.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            for annotation in d.model.annotations.values():
                item=add(annotation,folder,annotation["kind"])
                warnings=annotation.get("issues",[])
                item.setToolTip(0,"\n".join([str(annotation.get("text",""))]+[str(note) for note in warnings]))
                if warnings:
                    suffix="Detached" if annotation.get("errors") else f"{len(warnings)} issue(s)"
                    item.setText(0,f"{annotation['name']}  ·  {suffix}")
                    item.setForeground(0,QColor("#a44112"))
        if self.view.selected and self.view.selected in self.occ_items:
            self.assembly.setCurrentItem(self.occ_items[self.view.selected])

    def frame_options(self,kind,exclude=None):
        d=self.doc
        available=d.active.frames
        eligible=[]
        for rec in d.design[d.target]["features"]:
            if rec["id"]==exclude:
                break
            eligible.append(rec["id"])
        out=[]
        nodes=d.reference_nodes
        for key in available:
            before,_,after=key.partition(".")
            if before==exclude:
                continue
            if before in eligible:
                if (reference_type(nodes,key) or kind_of(key))==kind:
                    out.append((key,self.title_for(key)))
            elif reference_type(nodes,key)==kind:
                out.append((key,self.title_for(key)))
        return out

    def face_support(self,uid):
        fid,_,sub=uid.partition(":")
        if fid not in self.doc.active.shapes:
            raise ValueError("Choose a face in the work part")
        return face_reference(fid,self.doc.active.shapes[fid],sub)

    def preselected_plane(self):
        uid=self.view.selected
        if ":Face" in uid:
            return self.face_support(uid)
        if reference_type(self.doc.reference_nodes,uid)=="plane":
            return uid
        return None

    def refresh_datum_eyes(self):
        """Match the Show column to the same persistent supports used by picking."""
        d, v = self.doc, self.view
        v.shown_datums = self.datum_shows.setdefault((self.display_root,d.work),set())
        if not v.result:
            return
        blocked = set()
        parent = d.work
        while parent:
            rec = d.model.occurrences[parent]
            if parent in v.hidden or rec.get("hidden") or rec.get("layer",1) in v.hidden_layers:
                blocked.update(v.nodes)
                blocked.add("ABS")
                break
            parent = parent.rpartition("/")[0]
        for owner in v.nodes:
            rec = self.records.get(owner,{})
            if rec.get("hidden") or rec.get("suppressed") or rec.get("layer",1) in v.hidden_layers:
                blocked.add(owner)
        v.blocked_datums = blocked
        for uid in v.result.frames:
            if uid in self.items and (kind := reference_type(v.nodes,uid)):
                off = not v.displayed(uid,kind,persistent=True)
                if self.items[uid].icon(1).isNull() != off:
                    self.part_nav.muted(uid,off)

    def refresh_scene(self,preview=None,highlight=True):
        d=self.doc
        v=self.view
        # Collect against the original body. Applying face/edge numbers from
        # the preview back to that body could silently move the selection.
        collector = getattr(self.editor, "collector", None)
        selecting = (collector and collector.supports_review and not collector.show_result
                     and not self.editor.applied)
        section = (getattr(collector, "family", None) == "section" and not self.editor.applied
                   and self.editor.active == "section_keys")
        section_preview = preview if section else None
        if selecting or section:
            preview = None
        rolled = getattr(self.editor,"rollback_preview",None)
        if rolled is not None:
            preview = rolled
        boolean = self.editor and self.editor.kind=="boolean" and hasattr(self.editor,"region_list")
        if boolean:
            from .commands.modeling import boolean_tasks
            if self.editor.show_operands or boolean_tasks.review(self.editor):
                preview = None
        model=preview.model if preview else d.model
        if d.work not in model.world:
            return
        uid=preview.uid if preview and highlight else ""
        entries=[]
        self.scene_ids={}
        group_selection=v.feature_groups.get(v.selected,())
        if preview and self.editor and self.editor.kind=="group":
            from core.feature_groups import expand
            import json
            group_selection=set(expand(index(json.loads(preview.design)[d.target]["groups"]),[uid]))
        from core.design import DEFAULT_COLOR
        local = model.parts[d.target].outputs
        for item in model.scene(d.work,uid,include_sketches=True):
            path,fid=item["path"],item["feature"]
            sid=item["id"]
            # Narrow sketch strokes need more contrast than a shaded body's fill.
            # Keep saved and overridden colours, and leave exchange geometry alone.
            if path == d.work and item["color"] == DEFAULT_COLOR:
                rec = local.get(fid, {})
                if rec.get("op") == "sketch" and "color" not in rec:
                    item["color"] = (.025, .38, .51)
            if rolled is not None and sid==rolled.uid:
                # The live sketch overlay already draws the pending geometry.
                continue
            item["filter_color"] = item["color"]
            if self.display_root and path!=self.display_root and not path.startswith(self.display_root+"/"):
                continue
            if not item["preview"] and set(item.get("layers",())).intersection(v.hidden_layers):
                continue
            if path and path.split("/")[-1]==uid:
                item["preview"]=True
            if not item["preview"]:
                if any(path==h or path.startswith(h+"/") for h in v.hidden if h in self.occ_items):
                    continue
                if sid in v.hidden or path+"@"+fid in v.hidden:
                    continue
                if v.isolation and v.isolation not in (path,fid,sid) and not path.startswith(v.isolation+"/") and not (path==d.work and fid in v.feature_groups.get(v.isolation,())):
                    continue
            if path==d.work and fid in group_selection and not (self.editor and self.editor.kind=="properties"):
                item["color"]=(.93,.61,.23)
            if path and (v.selected==path or path.startswith(v.selected+"/")):
                item["color"]=(.93,.61,.23)
            if self.editor and hasattr(self.editor,"path_colors"):
                for ancestor,color in self.editor.path_colors.items():
                    if path==ancestor or (ancestor and ancestor not in getattr(self.editor,"exact_color_paths",()) and path.startswith(ancestor+"/")):
                        item["color"]=color
            self.scene_ids[sid]=item
            entries.append(item)
        restore = getattr(collector, "restore_edit_inputs", None)
        if selecting and self.editor.uid and restore is not None:
            # A downstream feature may have consumed both the source and the
            # result. Only the collector knows which retained parents to show.
            restore(self.scene_ids)
            entries = list(self.scene_ids.values())
        elif selecting and self.editor.uid and "target" in self.editor.fields:
            # Editing a consuming feature may leave the input outside outputs.
            # Replace just that occurrence's result with its retained exact input.
            target = self.editor.value("target")
            if (target and target not in self.scene_ids and target in d.active.shapes
                    and target not in d.active.outputs and self.editor.uid in self.scene_ids):
                previous = self.scene_ids.pop(self.editor.uid)
                entries = [item for item in entries if item["id"] != self.editor.uid]
                source = {**previous, "feature": target, "id": target, "shape": d.active.shapes[target],
                          "preview": False, "pickable": True}
                self.scene_ids[target] = source
                entries.append(source)
        if selecting and self.editor.uid and getattr(collector,"family",None)=="composite":
            entries = collector.edit_sources(entries)
            self.scene_ids = {item["id"]:item for item in entries}
        if (selecting and self.editor.uid and getattr(collector, "family", None) == "path_input"
                and self.editor.kind in ("through_curves", "curve_mesh", "swept", "sweep")):
            from .selection.input_geometry import restore_paths
            restore_paths(self.editor, self.scene_ids)
            entries = list(self.scene_ids.values())
        if section:
            entries = collector.input_scene(self.scene_ids, section_preview)
        if boolean:
            entries = boolean_tasks.scene(self.editor,entries)
            self.scene_ids = {entry["id"]:entry for entry in entries}
        v.scene.set_items(entries)
        if not preview:
            self.refresh_datum_eyes()
        if self.studio:
            self.studio.from_view()
        from annotations3d.overlay import sync as sync_annotations
        sync_annotations(v,model,d.work,self.scene_ids,uid)
        v.update()

    def present_editor(self, panel):
        if panel.kind=="constraint" and "kind" in getattr(panel,"fields",{}):
            from .parameters.relation_art import decorate
            decorate(panel.fields["kind"],getattr(self.tabs,"dark",False))
        self.gestures.stop()
        picks = self.gestures.picks
        previous = picks.current()
        if previous:
            picks.saved = picks.epoch(), previous
        picks.clear()
        panel.starting_picks = previous
        self.editor = panel
        panel.launch_context = self._opening
        panel.starting_types = self._opening_types
        self.command_host.present(panel)
        self.command_host.bar.reset.setEnabled(
            panel.launch_context is not None and self.caller is None
        )

    def reset_command(self):
        """Discard only the pending edit. Reuse the original route and work part."""
        context = getattr(self.editor, "launch_context", None)
        if not context or self.caller is not None:
            return
        route, selection, owner, work, selected = context
        if (owner, work) != (self.doc.owner, self.doc.work):
            self.prompt.setText("The work part changed. Cancel and reopen the command.")
            return
        self.cancel()
        self.select("")
        if selection:
            self.select(selection)
        for uid in selected:
            item = self.items.get(uid) or self.occ_items.get(uid)
            if item is not None:
                item.setSelected(True)
        self.command(route)

    def install(self,panel):
        self.present_editor(panel)
        panel.start()
        collector = getattr(panel, "collector", None)
        inputs = panel.starting_picks
        if (collector and collector.field in ("face","edges") and len(inputs)>1
                and all(":Face" in key or ":Edge" in key for key in inputs)):
            self.gestures.picks.apply(inputs,append=False)
        return panel

    def begin_sketch(self,caller,plane):
        from .sketch import SketchTask
        self.caller=caller
        self.intent.detach(caller)
        self.command_host.suspend(caller)
        self.display()
        active_types = self.filters.snapshot()
        self.install(SketchTask(self,plane=plane,caller=caller))
        self.editor.starting_types = active_types

    def finish_sketch(self,record=None):
        self.dispose_editor()
        self.hide_sketch_tab()
        caller,self.caller=self.caller,None
        self.editor=caller
        self.command_host.resume(caller)
        self.command_host.bar.reset.setEnabled(caller.launch_context is not None)
        caller.accept_section(record)
        if getattr(caller, "collector", None):
            caller.collector.update()
        self.prompt.setText("Finish the feature or edit its section")

    def dispose_editor(self):
        self.navigation.abort()
        self.gestures.stop()
        self.view.placing=self.view.moving=None
        panel,self.editor=self.editor,None
        if panel:
            self.intent.detach(panel)
            panel.building=True
            placement=getattr(panel,"placement",None)
            if hasattr(placement,"dispose_entry"):
                placement.dispose_entry()
            if hasattr(panel,"dispose"):
                panel.dispose()
            self.filters.restore(getattr(panel, "starting_types", None))
            for box, (original, temporary) in getattr(panel, "pick_overrides", {}).items():
                # A later change from the main selection bar is a user preference.
                if box.currentData() == temporary and box.findData(original) >= 0:
                    box.setCurrentIndex(box.findData(original))
            self.command_host.detach(panel)
            panel.deleteLater()
            # Finish the viewport resize before the next command samples its camera.
            self.body.activate()
        self.display()
        if panel:
            # Wrapping status text can change the height as well as the width.
            self.centralWidget().layout().activate()

    def show_sketch_tab(self):
        self.tab_before=self.tabs.currentIndex()
        self.tabs.addTab("Sketch")
        self.tabs.setCurrentIndex(self.tabs.count()-1)

    def hide_sketch_tab(self):
        if self.tabs.key(self.tabs.count()-1)=="Sketch":
            self.tabs.setCurrentIndex(self.tab_before)
            self.tabs.removeTab(self.tabs.count()-1)

    def activation(self,uid):
        if self.editor:
            return
        if "@" in uid:
            return self.switch_work(uid.split("@")[0])
        self.select(uid)
        if ":" in uid and self.records.get(self.selected_id(),{}).get("op")=="imported":
            from .commands.assembly.drive_pick import activate
            if activate(self):
                return
        self.command("edit")
        if getattr(self.editor,"kind","")=="sketch":
            self.editor.enter_sketch()

    def commit_change(self,c):
        self.doc.commit(c)
        self.view.selected=c.uid
        self.sync()

    def design_command(self,k,route=""):
        d=self.doc
        uid=self.selected_id()
        rec=self.records.get(uid,{})
        if k=="edit" and route=="rollback" and rec.get("op")!="sketch":
            raise ValueError("Select a sketch to edit with rollback")
        if k=="dimension":
            selected=self.selected_ids()
            if len(selected)<=1 and rec.get("op")=="imported":
                from .commands.assembly.drive_pick import activate
                if activate(self):
                    return True
            if len(selected)>1 or "members" in rec or not uid or uid.partition(".")[0] in d.local_nodes:
                from .parameters.multi_dimensions import MultiDimensions
                scope=selected if len(selected)>1 else ([uid.partition(".")[0]] if uid else [])
                self.install(MultiDimensions(self,scope))
                return True
        if k in ("edit","dimension") and uid.partition(".")[0] in d.active.geometry_datums:
            rec=self.records[uid.partition(".")[0]]
        if k in ("edit","dimension") and rec:
            if rec.get("op") in ("linked","linked_datum") and "context" in rec.get("args",{}):
                k="relink"
            elif rec.get("op") in ("facet_mesh","convert_mesh"):
                k="convert_mesh"
            elif rec.get("op") in STOCK_COMMANDS or rec.get("op") in COMPOSITE_COMMANDS or rec.get("op") in ADDITIVE_COMMANDS or rec.get("op") in GEOMETRY_COMMANDS or rec.get("op") in FACET_COMMANDS or rec.get("op") in ROUTING_COMMANDS or rec.get("op") in STRUCTURE_COMMANDS:
                k=rec["op"]
            elif rec.get("op") in PART_COMMANDS or rec.get("op") in SHEET_COMMANDS:
                k=rec["op"]
            elif rec["id"].startswith("A"):
                k="assembly_cut"
            elif "moving" in rec:
                k="constraint"
            elif "members" in rec:
                k="body_group" if rec.get("body_group") else "group"
            else:
                k="rename"
        elif k in ("edit","dimension") and (self.view.selected in self.occ_items and self.view.selected or "@" in self.view.selected):
            k="work_part"
        else:
            rec={}
        if k in ANNOTATION_COMMANDS or (k=="edit" and uid in d.model.annotations):
            from .commands.applications.annotation_tasks import AnnotationTask
            self.install(AnnotationTask(self,k,uid))
        elif k=="project_revisions":
            from .commands.applications.revision_tasks import revision_action
            revision_action(self)
        elif k in ("package_project","import_package"):
            from .commands.assembly.package_tasks import package_action
            package_action(self,k)
        elif k in STRUCTURE_COMMANDS:
            from .commands.applications.fabrication_tasks import StructureTask
            self.install(StructureTask(self,k,uid=rec.get("id")))
        elif k in ROUTING_COMMANDS:
            from .commands.applications.routing_tasks import RouteTask
            self.install(RouteTask(self,k,uid=rec.get("id")))
        elif k in FACET_COMMANDS:
            from .commands.applications.faceted_tasks import FacetedTask
            self.install(FacetedTask(self,k,rec.get("id")))
        elif k in NEUTRAL_COMMANDS:
            from .commands.applications.neutral_tasks import NeutralTask
            self.install(NeutralTask(self,k))
        elif k=="immersive_review":
            from .commands.applications.immersive_tasks import ImmersiveTask
            self.install(ImmersiveTask(self,k))
        elif k in STOCK_COMMANDS:
            from .commands.applications.stock_tasks import StockTask
            self.install(StockTask(self,rec.get("id")))
        elif k in LIGHTWEIGHT_COMMANDS:
            from .commands.applications.lightweight_tasks import lightweight_action
            lightweight_action(self,k)
        elif k in STUDY_COMMANDS:
            from .commands.applications.study2d_tasks import StudyTask
            self.install(StudyTask(self,k))
        elif k in COMPOSITE_COMMANDS:
            from .commands.applications.composite_tasks import CompositeTask
            self.install(CompositeTask(self,k,uid=rec.get("id")))
        elif k=="pcb_layout":
            from .commands.applications.pcb_tasks import PCBTask
            self.install(PCBTask(self,rec.get("id")))
        elif k in ADDITIVE_COMMANDS:
            from .commands.applications.additive_tasks import AdditiveTask
            self.install(AdditiveTask(self,k,uid=rec.get("id")))
        elif k in GEOMETRY_COMMANDS:
            from .commands.modeling.geometry_tasks import GeometryTask
            self.install(GeometryTask(self,k,rec.get("id"),route=route))
        elif k=="sketch":
            from .sketch import SketchTask
            if route=="rollback":
                from core.organize import rollback
                staged = rollback(d,uid)
            try:
                support = self.preselected_plane()
            except ValueError:
                # An incompatible preselection is not a sketch attachment.
                support = None
            panel=SketchTask(self,uid=rec.get("id"),plane=support,direct=bool(route))
            if route=="rollback":
                panel.rollback_preview = staged
                panel.heading.setText("Edit Sketch with Rollback")
                route=""
            self.install(panel)
            if route:
                panel.tool(route)
        elif k in AUTOMATION_COMMANDS:
            from .commands.applications.automation_tasks import automation_action
            automation_action(self,k)
        elif k in ("load_component","unload_component","load_links"):
            from .commands.assembly.loading_tasks import LoadTask
            self.install(LoadTask(self,k))
        elif k in SHEET_COMMANDS:
            from .commands.applications.sheet_tasks import SheetTask
            self.install(SheetTask(self,k,rec.get("id")))
        elif k in RECOGNITION_COMMANDS:
            from .commands.modeling.direct_options import RecognitionTask
            self.install(RecognitionTask(self,k,uid))
        elif k in ("mold_split","strip_layout"):
            from .commands.applications.tooling_tasks import ToolingTask
            self.install(ToolingTask(self,k,uid=rec.get("id")))
        elif k=="classic_pattern_face":
            from .part import PartTask
            self.install(PartTask(self,"pattern_face",preset="Classic"))
        elif k in ("shell","draft"):
            from .commands.surfaces.wall_tasks import WallTask
            self.install(WallTask(self,k,rec.get("id")))
        elif k in PART_COMMANDS:
            from .part import PartTask
            self.install(PartTask(self,k,rec.get("id"),route))
        elif k=="work_part":
            path=self.view.selected.partition("@")[0]
            if path not in self.occ_items:
                raise ValueError("Select a component")
            self.switch_work(path)
        elif k in ("parent_part","display_part"):
            self.switch_work(d.work.rpartition("/")[0] if k=="parent_part" and d.work!=self.display_root else self.display_root)
        elif k in ("make_displayed","display_back"):
            self.change_display(k=="display_back")
        elif k=="remove_component":
            from .commands.applications.structure_tasks import RemoveTask
            self.install(RemoveTask(self,uid))
        elif k=="reparent":
            from .commands.applications.structure_tasks import ReparentTask
            self.install(ReparentTask(self))
        elif k=="lighting":
            from .commands.review.lighting_tasks import LightingTask
            self.install(LightingTask(self))
        elif k in DISPLAY_COMMANDS:
            from .commands.review.display_tasks import DisplayTask
            self.install(DisplayTask(self,k,uid=uid or None))
        elif k=="fix":
            from assembly.actions import fix,occurrence
            self.commit_change(fix(d,uid,not occurrence(d,d.design,uid).get("fixed")))
        elif k in ANALYSIS_COMMANDS:
            from .commands.review.analysis_tasks import AnalysisTask
            self.install(AnalysisTask(self,k))
        elif k=="component_labels":
            from .commands.review.review_tasks import ReviewTask
            self.install(ReviewTask(self,k))
        elif k=="clearance_studies":
            from .commands.applications.study_tasks import StudyTask
            self.install(StudyTask(self,k))
        elif k in MODULE_COMMANDS:
            from .commands.applications.module_tasks import ModuleTask
            self.install(ModuleTask(self,k))
        elif k=="constraint" and rec.get("kind")=="Fit" and rec.get("id"):
            from .commands.assembly.fit_tasks import FitTask
            self.install(FitTask(self,"fit_constraint",rec["id"]))
        elif k=="constraint" and (route=="Cylindrical" or rec.get("kind")=="Cylindrical"):
            from .commands.assembly.cylindrical_task import CylindricalTask
            self.install(CylindricalTask(self,uid=rec.get("id")))
        elif k=="deform_component":
            from .commands.assembly.deform_tasks import DeformTask
            self.install(DeformTask(self,k))
        elif k=="seat_components":
            from .commands.assembly.seat_tasks import SeatTask
            self.install(SeatTask(self))
        elif k in ("fit_constraint","relation_settings"):
            from .commands.assembly.fit_tasks import FitTask
            self.install(FitTask(self,k))
        elif k in REPRESENTATION_COMMANDS:
            from .commands.assembly.representation_tasks import RepresentationTask
            self.install(RepresentationTask(self,k,uid))
        elif k in LIBRARY_COMMANDS:
            from .commands.assembly.library_tasks import LibraryTask
            self.install(LibraryTask(self,k,uid=uid or None))
        elif k in ("related_constraints","reuse_constraints"):
            from .commands.history.relation_tasks import RelatedTask,ReuseTask
            self.install((RelatedTask if k=="related_constraints" else ReuseTask)(self,uid))
        elif k in ("parts_list","clearance","freedom","inspect_body"):
            from .commands.review.inspect_design import show_report
            show_report(self,k,uid)
        elif k in ("component_pattern","edit_pattern","arrangements","suppression_rule"):
            from .commands.assembly.config_tasks import ConfigTask
            self.install(ConfigTask(self,k,uid=uid or None))
        elif k in OPERATION_COMMANDS:
            from .commands.modeling.operation_tasks import OperationTask
            self.install(OperationTask(self,k,rec.get("id")))
        elif k=="inverse_kinematics":
            from .commands.assembly.ik_task import InverseKinematics
            self.install(InverseKinematics(self,uid))
        elif k=="play_motion":
            from .commands.assembly.articulation import PlayMotion
            self.install(PlayMotion(self,uid))
        elif k in MOTION_COMMANDS:
            from .commands.assembly.motion_tasks import MotionTask
            self.install(MotionTask(self,k,uid))
        elif k in PARTS_COMMANDS:
            from .commands.assembly.parts_tasks import PartsTask
            self.install(PartsTask(self,k))
        elif k in LINK_COMMANDS:
            from .commands.assembly.link_tasks import AssociationTask,PublishTask,LinkTask
            if k=="synchronize":
                self.commit_change(d.plan_design(d.design))
                self.prompt.setText("All geometry links are current")
            elif k=="product_interface":
                self.install(PublishTask(self,uid))
            elif k=="associations":
                self.install(AssociationTask(self))
            else:
                self.install(LinkTask(self,k,uid))
        elif k=="constraint" and route in ("Align","Align/Lock") and not rec.get("id"):
            from .commands.assembly.align_task import Align
            self.install(Align(self,lock=route=="Align/Lock"))
        elif k in ASSEMBLY_COMMANDS:
            from .commands.assembly.assembly_tasks import AssemblyTask
            panel=AssemblyTask(self,k,uid=rec.get("id"))
            self.install(panel)
            if route:
                panel.set_value("kind",route)
        elif k=="renew_feature":
            from .commands.modeling.renew_tasks import RenewTask
            self.install(RenewTask(self,uid))
        elif k in HISTORY_EDIT_COMMANDS:
            from .commands.history.history_edits import history_edit_action
            history_edit_action(self,k,uid)
        elif k in HISTORY_COMMANDS:
            from .commands.history.history_tasks import history_action
            history_action(self,k,uid,rec)
        else:
            return False
        return True
