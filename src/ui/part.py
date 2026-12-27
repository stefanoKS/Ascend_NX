"""Editable shape features, including the nested sketch handoff."""
from math import degrees
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QCheckBox,QComboBox
from core.design import index
from core.frames import ABS, Frame
from core.units import UNITS
from modeling.fields import DEFAULTS as BASE,CHOICES
from tooling.fields import DEFAULTS as TOOLING
from pcb.fields import DEFAULTS as PCB_LAYOUT
from machining.fields import DEFAULTS as MACHINING,CHOICES as MACHINING_CHOICES
from direct.fields import DEFAULTS as DIRECT, MULTI_FACE as DIRECT_MULTI,DUAL_FACE as DIRECT_DUAL
from detailing.fields import DEFAULTS as DETAILS,CHOICES as DETAIL_CHOICES,NOTES as DETAIL_NOTES
from direct.seeds import face_seed,face_options
from core.picks import midpoints
from forming.fields import DEFAULTS as FORMS,CHOICES as FORM_CHOICES,NOTES as FORM_NOTES
from curve_tools.fields import DEFAULTS as EXTRA_CURVES,CHOICES as CURVE_CHOICES,SURFACE as SUPPORT_CURVES,NOTES as CURVE_NOTES
from core.geometry_datums import choices as geometry_choices,face_token
from core.feature_inputs import LIMITS,section_center,section_plane,section_source
from .commands.modeling import primitive_tasks as primitives
from .commands.curves import point_set_tasks as pointsets, curve_inputs
from .commands.modeling import detail_inputs
from .commands.holes import hole_tasks as holes
from .commands.extents import extent_tasks as extents
from .commands.modeling import patterns_tasks as patterns, edge_tasks
from .commands.surfaces import sweep_tasks, surface_tasks
from .commands.modeling import face_tasks
from .selection.selections import ObjectList
from .catalog import PART_COMMANDS,caption
from .parameters.dimensions import Dimensions
from .parameters import dimension_inputs
from core.dimension_inputs import declare, dimension_kind
from .parameters.feature_dimensions import additional,caption_for
from .editor import button,row,label,combo
from .viewport.manipulator import Handle
from .task import Task
from .commands.surfaces import bridge_tasks
from .commands.curves import path_tasks
from .commands.assembly import part_mirror
from .commands.modeling import move_object
from .commands.assembly import drive_tasks, drive_pick
from .commands.modeling import extract_tasks

DEFAULTS={**BASE,**TOOLING,"pcb_layout":PCB_LAYOUT,**DIRECT,**DETAILS,**MACHINING,**EXTRA_CURVES,**FORMS,"isolate_geometry":dict(targets=[],keep_original=True)}
DUAL_FACE=DIRECT_DUAL|{"mid_surface","bisector_surface"}
MULTI_FACE=DIRECT_MULTI|{"face_blend","draft_body","offset_region","sheet_faces","extract_edge","extract_geometry"}
FACE_OPS=(set(DIRECT)-{"move_edge","offset_edge","optimize_face"})|{"mid_surface","bisector_surface","variable_offset_face","aerospace_flange","aerospace_rib","aerospace_shelf","aerospace_step","blended_pocket"}|SUPPORT_CURVES|MULTI_FACE|{"thread","divide_face","shell","draft","iso_curve","project_curve"}
ANY_FACE=SUPPORT_CURVES|{"replace_face","mid_surface","bisector_surface","shadow_curve","extract_edge","iso_curve","section_curve","sheet_faces","extract_geometry","unsew"}
ORDERED=("sections","tools","guides","targets")
SHEETS=("styled_sweep","trim_sheet","offset_surface","reverse_surface","thicken","unsew","extend_sheet","untrim","delete_edge","surface_pole","change_uv","patch_openings","bridge_surface","extend_surface","trim_extend","match_edge","heal_surface","surface_flange","law_extension","change_degree","split_patches","variable_offset_surface","refit_face","regularize_poles","change_stiffness","enlarge_surface","untrim_extend",*(set(FORMS)-{"quilt"}))
SUPPORT_PAIR=("bridge_surface","match_edge","trim_extend","studio_surface","advanced_face_blend","styled_blend")



def _option_panel(kind):
    """Additional controls share the existing command, preview and selection lifecycle."""
    if kind in ("sweep","swept"):
        from .commands.surfaces import swept_tasks
        return swept_tasks
    if kind in ("through_curves","curve_mesh"):
        from .commands.surfaces import through_tasks
        return through_tasks
    if kind=="thicken":
        from .commands.surfaces import thicken_tasks
        return thicken_tasks
    if kind=="law_extension":
        from .commands.surfaces import law_tasks
        return law_tasks
    if kind=="boolean":
        from .commands.modeling import boolean_tasks
        return boolean_tasks
    if kind=="replace_blend":
        from .commands.modeling import replace_blend
        return replace_blend


def _initial_support(window,kind,uid,preset):
    """Resolve the selection for its actual collector, before constructing the form."""
    if uid or kind not in ("hole","threaded_hole","extrude","revolve","mirror","edge_symmetry"):
        return None,None
    if kind=="mirror" and preset=="Geometry":
        # The face itself is the object to mirror, not the reflection plane.
        return None,None
    if kind in ("hole","threaded_hole") and ":Face" in window.view.selected:
        from core.geometry_datums import face_token
        import Part
        body,_,sub=window.view.selected.partition(":")
        shape=window.doc.active.shapes.get(body)
        if shape is not None and shape.Solids and sub[4:].isdigit() and 0<int(sub[4:])<=len(shape.Faces):
            if isinstance(shape.getElement(sub).Surface,(Part.Cylinder,Part.Sphere)):
                return None,(body,face_token(shape,sub))
    return window.preselected_plane(),None


class PartTask(Task):
    def __init__(self,window,kind,uid=None,preset=""):
        super().__init__(window,kind,uid)
        self.entries=index(self.d.design[self.d.target]["features"])
        self.original=self.entries.get(uid,{})
        self.nested=None
        self.inferred_sketch_plane=None
        plane,on_face=_initial_support(window,kind,uid,preset)
        self.support=plane or ("ABS.ZX" if kind=="revolve" else "ABS.XY")
        self.dimensions=None
        from .parameters.linked_values import LinkedValues
        self.linked_values=LinkedValues(self)
        self.picking_center=False
        self.curve_station=None
        self.pick_trim=False
        self.changing=False
        self.choices={}
        self.name=self.field("name",self.original.get("name",self.new_name()))
        self.eligible=list(self.entries)
        if uid:
            self.eligible=self.eligible[:self.eligible.index(uid)]
        self.args=dict(DEFAULTS[kind])
        if kind=="isolate_geometry":
            divide=preset=="Separate"
            self.args.update(separate=divide,group_result=divide,keep_original=not divide)
            if divide:
                self.name.setText("Separated objects")
                self.heading.setText("Separate Bodies")
        if kind=="extrude":
            # Use the part's own units for a fresh command. Saved edits with
            # an omitted value keep the historical ten-unit fallback.
            travel = DEFAULTS[kind]["end"] if uid else (1 if self.d.units == "in" else 25)
            self.args=dict(section="",plane="ABS.XY",direction="",output="Inferred",boolean="New",target="",
                           limit="Value",start=0,end=travel,end_plane="",limit_offset=0)
        if kind in ("hole","threaded_hole"):
            self.args={"position":"",**self.args}
            self.args.setdefault("reverse",False)
        if kind=="project_curve":
            self.args["face"]=""
        if kind=="boolean":
            self.args["retain_tool"]=False
        if kind not in ("hole","threaded_hole"):
            self.args.update(self.original.get("args",{}))
        if "plane" in self.args and kind not in ("mirror","edge_symmetry","revolve_outline"):
            self.args["plane"]=self.support
        if "plane" in self.args and kind in ("mirror","edge_symmetry") and plane:
            self.args["plane"]=plane
        selected=window.selected_id()
        if not uid:
            for key in list(self.args):
                opts=self.options(key)
                if opts is None:
                    continue
                if key in ORDERED:
                    self.args[key]=[k for k in window.selected_ids() if k in dict(opts)]
                    continue
                available=[v for v,_ in opts if v]
                if self.kind=="studio_surface" and key in ("target","tool") and len(available)<2:
                    continue
                if key=="section" and ":Face" in window.view.selected and self.support in available:
                    if kind == "extrude" and not preset:
                        self.inferred_sketch_plane = self.support
                    else:
                        self.args[key]=self.support
                elif selected in available and key in ("target","section","axis","guide","path","source","position"):
                    self.args[key]=selected
                elif kind=="extrude" and key=="section":
                    # A suggested profile is not a pick. Wait for a section or an internal sketch.
                    continue
                elif key in ("target","section","guide","source","second") and available and not (key=="section" and (window.view.selected in self.d.active.frames or all("." in v for v in available))):
                    exclude={self.args.get(k) for k in ("section","guide","source") if k!=key}
                    self.args[key]=next((v for v in available if v not in exclude),"")
                elif key=="tool" and self.kind not in ("project_curve","split","trim_curve"):
                    other=[i for i in available if i!=self.args.get("target")]
                    if other:
                        self.args[key]=other[0]
            if preset in ("Unite","Subtract","Intersect"):
                self.args["boolean"]=preset
            if preset=="Sheet":
                self.args["output"]=preset
            if kind in ("pattern","mirror"):
                ref=self.entries.get(self.args.get("target"),{})
                if ref.get("op")=="hole":
                    self.args["base"]=ref["args"].get("target","")
        self.args.update(self.original.get("args",{}))
        if kind in ("through_curves", "swept", "sweep", "curve_mesh"):
            # Slots in the editable lists need stable indices throughout a
            # command, even when the user temporarily removes an earlier row.
            self.station_sources = tuple(self.args.pop("station_sources", ()))
        self.options_panel=_option_panel(kind)
        if self.options_panel:
            self.options_panel.split(self)
        if kind in primitives.METHODS:
            primitives.split(self)
        if kind=="point_set":
            pointsets.split(self)
        if kind in ("hole","threaded_hole"):
            holes.split(self)
            if on_face:
                self.args["target"],self.hole_options["hole_face"]=on_face
        if kind in ("extrude","revolve"):
            extents.split(self)
        if kind=="move_body":
            move_object.split(self,preset)
        if kind=="mirror":
            part_mirror.split(self,preset)
        elif kind in patterns.OPERATIONS:
            patterns.split(self,preset)
        if kind in edge_tasks.OPERATIONS:
            edge_tasks.split(self)
        if kind in sweep_tasks.OPERATIONS:
            sweep_tasks.split(self)
        if kind in face_tasks.OPERATIONS:
            face_tasks.split(self)
        if kind in surface_tasks.OPERATIONS:
            surface_tasks.split(self)
        if kind in detail_inputs.OPERATIONS:
            detail_inputs.split(self)
        if kind in curve_inputs.OPERATIONS:
            curve_inputs.split(self)
        if kind=="bridge":
            bridge_tasks.split(self)
        if kind in path_tasks.MODULES:
            path_tasks.split(self)
        if self.kind in FACE_OPS and not uid and ":Face" in window.view.selected and selected in self.d.active.shapes:
            self.args["face"]=(face_token if self.kind in SUPPORT_CURVES or self.kind=='extract_geometry' else face_seed)(self.d.active.shapes[selected],window.view.selected.partition(":")[2])
        if kind in MULTI_FACE:
            seed=self.args.get("face")
            if isinstance(seed,str):
                self.args["face"]=[seed] if seed else []
        if kind=="extract_geometry":
            extract_tasks.defaults(self,preset)
        if kind in drive_tasks.OPERATIONS:
            drive_tasks.split(self,preset)
        self.owner_key="tool" if kind=="project_curve" else "target"
        if kind=="project_curve" and not uid and self.args["face"]:
            self.args["tool"]=selected
        self.face_owner=self.args.get(self.owner_key)
        self.other_owner=self.args.get("base") or self.face_owner
        self.begin_section=None
        for key,value in self.args.items():
            opts=self.options(key)
            if uid and key in ("face","face2") and kind not in SUPPORT_CURVES:
                from direct.seeds import saved_choice
                owner=self.face_owner if key=="face" else self.other_owner
                value=saved_choice(self.d.active.shapes.get(owner),value,opts)
            if key in ORDERED or key=="face" and isinstance(value,list):
                widget=ObjectList(opts,value)
                box=self.field(key,value,widget=widget)
                if key!="face" and kind!="composite":
                    pick = button("Pick "+caption(key).lower(),lambda key=key:self.arm_list(key))
                    from .selection.selection_art import filter_icon, rule_icon
                    if key in ("sections", "guides"):
                        pick.setIcon(rule_icon("Feature", window.tabs.dark))
                    else:
                        pick.setIcon(filter_icon("body", window.tabs.dark))
                    self.form.addRow(pick)
                if not self.active:
                    self.active=key
            else:
                text={"base":"Reference body","face2":"Reference face"}.get(key) if kind in DUAL_FACE else None
                if key=="output" and kind=="extrude":
                    text="Body type"
                    opts=[("Inferred","Inferred"), *opts]
                if kind=="point_set":
                    text=pointsets.LABELS.get(key)
                if kind in primitives.METHODS:
                    text="Center" if key=="position" and kind!="block" else primitives.LABELS.get(key)
                box=self.field(key,value,opts,text=text)
            if key=="section":
                self.begin_section=button("Sketch Section…",self.start_section)
                self.form.addRow(self.begin_section)
            if key=="end" and self.kind in ("extrude","revolve"):
                self.form.addRow(row(button("Reverse",self.flip),button("Symmetric",self.symmetric)))
            if key=="edges":
                self.edge_rule=combo([(k,k) for k in ("Single","Tangent","Connected","Feature")])
                from .selection.selection_art import decorate_rules
                decorate_rules(self.edge_rule, self.window.tabs.dark, family="edge")
                self.form.addRow("Curve Rule",self.edge_rule)
                if kind not in ("law_extension", "extract_geometry"):
                    from .selection.intent_bar import SelectRow
                    self.edge_step=SelectRow(self, key, "Pick edges", self.arm_edges)
                    self.form.insertRow(self.form.getWidgetPosition(box)[0],self.edge_step)
                else:
                    self.form.addRow(row(button("Pick edges",self.arm_edges),button("Clear edges",box.clear)))
        if kind in primitives.METHODS:
            primitives.mount(self)
        if kind=="point_set":
            pointsets.mount(self)
        if kind=="move_body":
            move_object.mount(self)
        if kind=="mirror":
            part_mirror.mount(self)
        elif kind in patterns.OPERATIONS:
            patterns.mount(self)
        if kind in edge_tasks.OPERATIONS:
            edge_tasks.mount(self)
        if kind in sweep_tasks.OPERATIONS:
            sweep_tasks.mount(self)
        if self.options_panel:
            self.options_panel.mount(self)
        if kind in face_tasks.OPERATIONS:
            face_tasks.mount(self)
        if kind in surface_tasks.OPERATIONS:
            surface_tasks.mount(self)
        if kind in detail_inputs.OPERATIONS:
            detail_inputs.mount(self)
        if kind in curve_inputs.OPERATIONS:
            curve_inputs.mount(self)
        if kind=="bridge":
            bridge_tasks.mount(self)
        if kind in path_tasks.MODULES:
            path_tasks.mount(self)
        if kind in CURVE_NOTES:
            self.form.addRow(label(CURVE_NOTES[kind]))
        if kind in FORM_NOTES:
            self.form.addRow(label(FORM_NOTES[kind]))
        if kind in DETAIL_NOTES:
            self.form.addRow(label(DETAIL_NOTES[kind]))
        if kind=="isolate_geometry":
            self.fields["separate"].setText("Separate objects in a compound")
            self.fields["group_result"].setText("Create feature group")
            self.fields["keep_original"].setText("Keep originals visible")
            self.form.addRow(label("Each copy is independent. Changes to the source will leave it unchanged. Use Separate objects to edit individual solids, sheets and curves."))
        if kind in DIRECT and not getattr(self,"legacy_bevel",False):
            from .commands.modeling.direct_options import direct_note
            if direct_note(kind):
                self.form.addRow(label(direct_note(kind)))
        if kind=="curve_on_surface":
            self.form.insertRow(4,row(button("Pick start / center",lambda:self.pick_station("start")),button("Pick end",lambda:self.pick_station("end"))))
            self.form.addRow(label("Pick locations directly on a face or edit U and V as percentages. Projection follows the face normals. Geodesic uses a sampled shortest path for freeform faces."))
        if kind=="trim_curve" and "keep_point" in self.fields:
            self.trim_button=button("Pick branch to keep",self.arm_trim)
            self.form.addRow(self.trim_button)
        if kind=="law_curve":
            self.form.addRow(label("Use t and part expressions. Trigonometry uses degrees. Example: 12 mm * cos(360*t). The tolerance is checked at sampled points."))
        if kind=="text_curve":
            self.form.addRow(label("Text creates closed outlines using osifont. The plane sets the text normal. Pick a path for curved lettering."))
        if kind=="combined_projection":
            self.form.addRow(label("Pick two profiles and a separate projection axis for each."))
        if kind in ("extrude","revolve"):
            extents.mount(self)
            self.form.addRow(label("Pick a section or create one here. The inner sketch and feature share one undo step."))
        if kind in ("hole","threaded_hole"):
            self.center_button=button("Pick center on a face",self.arm_center)
            self.form.insertRow(3,self.center_button)
            holes.mount(self)
        if kind=="extract_geometry":
            extract_tasks.mount(self)
        elif kind in FACE_OPS and (kind!="replace_blend" or self.legacy_bevel):
            self.form.insertRow(2,button("Pick face in view",self.arm_face))
            if kind in DUAL_FACE:
                self.drive_reference=button("Pick reference face",self.arm_reference)
                self.form.insertRow(3,self.drive_reference)
        if kind in drive_tasks.OPERATIONS:
            drive_tasks.mount(self)
        if kind in ("hole","fillet","chamfer"):
            self.form.addRow(label("Select the target in the navigator or in the view. Choose the Face or Edge selection filter for details."))
        self.show_dims=QCheckBox("Edit dimensions in view")
        self.show_dims.setChecked(True)
        self.show_dims.toggled.connect(self.toggle_dimensions)
        self.form.addRow(self.show_dims)
        self.original_filter=window.filter.currentData()
        if kind in ("hole","threaded_hole") or kind in FACE_OPS:
            window.set_filter("face")
        if ("edges" in self.args or (kind=="extract_geometry" and not uid and self.value("extract")=="Edges")) and kind not in SUPPORT_PAIR and ":Edge" in window.view.selected:
            self.take(window.view.selected)
        if kind=="interactive_form":
            from .commands.applications.forming_tasks import mount
            mount(self)

        dimension_inputs.setup(self)
        from .selection.collectors import mount
        self.collector = mount(self)
        if kind in ("through_curves", "swept", "curve_mesh"):
            from .commands.surfaces.station_edit import StationEdit
            self.station_edit = StationEdit(self)
        if "edges" in self.args and self.kind not in ("fillet","chamfer","law_extension","extract_geometry"):
            from .selection.explicit_edges import ExplicitEdges
            self.face_inputs = self.collector
            if kind == "extend_sheet":
                from .commands.surfaces.extend_sheet_picks import ExtendSheetPicks
                self.explicit_edges = ExtendSheetPicks(self)
            else:
                self.explicit_edges = ExplicitEdges(self, self.kind in SUPPORT_PAIR)
            self.collector = self.face_inputs or self.explicit_edges

    def group_inputs(self):
        super().group_inputs()
        if not hasattr(self, "input_rows"):
            from .selection.field_rows import FieldRows
            self.input_rows = FieldRows(self)
            # Leave room beside the two selection controls for icon-bearing
            # choices such as Tangent Curves. The host remains resizable.
            if self.input_rows.rows and self.minimumWidth() == 344:
                self.setFixedWidth(376)

    def start(self):
        super().start()
        if self.collector:
            self.collector.activate()
        if self.kind in drive_tasks.OPERATIONS:
            drive_pick.ready(self)
        if self.inferred_sketch_plane:
            self.start_section(support=self.inferred_sketch_plane)

    def toggle_dimensions(self,enabled):
        if self.dimensions is not None and not enabled:
            self.dimensions.locate({})
            if hasattr(self,"surface_grip"):
                self.surface_grip.reset()
        elif enabled and self.change:
            self.bind_display(self.change)

    def new_name(self):
        label_text=PART_COMMANDS[self.kind]
        used={r["name"] for r in self.entries.values()}
        i=1
        while f"{label_text} {i}" in used:
            i+=1
        return f"{label_text} {i}"

    def options(self,key):
        if self.kind=="point_set" and (opts:=pointsets.options(self,key)) is not None:
            return opts
        if self.kind in primitives.METHODS and key=="method":
            return [(m,primitives.NAMES.get(m,m)) for m in primitives.METHODS[self.kind]]
        if self.kind=="block" and key=="end_ref":
            return [("","Coordinates")]+self.window.frame_options("point",self.uid)
        if key in FORM_CHOICES:
            return [(v,v) for v in FORM_CHOICES[key]]
        if key in CURVE_CHOICES:
            return [(v,v) for v in CURVE_CHOICES[key]]
        if key in MACHINING_CHOICES:
            return [(v,v) for v in MACHINING_CHOICES[key]]
        if key in DETAIL_CHOICES:
            return [(v,v) for v in DETAIL_CHOICES[key]]
        if key in CHOICES:
            opts=CHOICES[key]
            if self.kind=="boolean" and key=="boolean":
                opts=opts[1:]
            return [(v,v) for v in opts]
        if key=="limit":
            return [(t,t) for t in LIMITS]
        if key=="position":
            return [("","Coordinates")]+self.window.frame_options("point",self.uid)
        if key=="end_plane":
            return [("","Select end plane")]+self.window.frame_options("plane",self.uid)
        if key=="face2":
            owner=self.args.get("base") or self.args.get("target")
            shape=self.d.active.shapes.get(owner)
            return [("","Select reference")]+face_options(shape,self.kind,reference=True)
        if key=="face":
            target=self.args.get("tool" if self.kind=="project_curve" else "target")
            shape=self.d.active.shapes.get(target)
            if self.kind in SUPPORT_CURVES:
                return [("","Select a face")]+(geometry_choices(shape) if shape is not None else [])
            hint="All faces" if self.kind in ("project_curve","iso_curve") else "Select a face"
            opts=[] if self.kind in MULTI_FACE else [("",hint)]
            operation={"thread":"radial_dimension","face_blend":"extract_geometry"}.get(self.kind,self.kind)
            return opts+(face_options(shape,operation) if shape is not None else [])
        if key in ("axis","plane","axis2","frame","direction","start_ref","end_ref","destination"):
            kind={"axis2":"axis","direction":"axis","frame":"csys","destination":"csys","start_ref":"point","end_ref":"point"}.get(key,key)
            opts=self.window.frame_options(kind,self.uid)
            if key in ("direction","start_ref","end_ref") or self.kind=="studio_spline":
                opts.insert(0,("","Automatic"))
            return opts
        if key not in ("target","section","base","tool","guide","path","second","source","profile",*ORDERED):
            return None
        hint=("Same body" if self.kind in DUAL_FACE else "Whole body") if key=="base" else "Select "+caption(key).lower()
        if key=="profile" and self.kind in ("pocket","blended_pocket"):
            hint="Rectangular dimensions"
        if key=="path" and self.kind=="text_curve":
            hint="Straight baseline"
        opts=[] if key in ORDERED else [("",hint)]
        current=self.d.active
        allowed=[k for k in reversed(self.eligible) if k in current.shapes]
        allowed.sort(key=lambda k:k not in current.outputs)
        for fid in allowed:
            shape=current.shapes[fid]
            if self.kind=="intersection_curve" and key in ("source","second"):
                if not shape.Faces:
                    continue
            elif key in ("section","guide","path","profile","second","source","sections","guides") and (shape.Faces or not shape.Edges):
                continue
            if key in ("target","base"):
                if self.kind in ANY_FACE:
                    if not shape.Faces:
                        continue
                elif self.kind=="law_extension":
                    if not shape.Edges:
                        continue
                elif self.kind in SHEETS:
                    if shape.Solids or not shape.Faces:
                        continue
                elif not shape.Solids:
                    continue
            if key=="targets" and self.kind=="tooling_box" and not shape.Solids:
                continue
            if key=="tools" and (shape.Solids or (not shape.Faces and self.kind!="trim_sheet")):
                continue
            if key=="tool":
                if self.kind=="trim_sheet" and shape.Solids:
                    continue
                if self.kind=="boolean" and not shape.Solids:
                    continue
                if self.kind in ("trim","split",*SUPPORT_PAIR) and (not shape.Faces or shape.Solids):
                    continue
                if self.kind=="project_curve" and not shape.Faces:
                    continue
            opts.append((fid,self.entries[fid]["name"]))
        if key=="section" and self.kind in ("extrude","revolve"):
            opts.extend((v,"Boundary · "+name) for v,name in self.window.frame_options("plane",self.uid) if v.partition(".")[0] in self.entries)
        return opts

    def arm_list(self,key):
        self.active=key
        self.window.prompt.setText("Select "+caption(key).lower()+" in order")
        self.window.set_filter("all")
        if getattr(self, "collector", None) and hasattr(self.collector, "arm_list"):
            self.collector.arm_list(key)

    def arm_center(self):
        self.adding_centers=False
        self.picking_center=True
        self.arm_face()
        self.window.prompt.setText("Pick the hole center on a planar face")

    def arm_face(self):
        if getattr(self, "face_inputs", None):
            self.collector = self.face_inputs
            self.edge_step.update_step(False, len(self.value("edges")), False)
        self.window.set_filter("face")
        self.window.display()
        self.window.prompt.setText("Pick a face on the original target")
        self.active="face"

    def arm_reference(self):
        self.arm_face()
        self.active="face2"
        self.window.prompt.setText("Pick the stationary reference face")

    def arm_trim(self):
        self.pick_trim=True
        self.window.prompt.setText("Pick a point on the portion of the source curve to keep")

    def pick_station(self,end):
        self.curve_station=end
        self.window.set_filter("face")
        self.window.display()
        self.window.prompt.setText("Pick the "+end+" point on the supporting face")

    def place_from_view(self,pos):
        if self.kind=="law_extension" and self.options_panel.place(self,pos):
            return True
        if self.kind=="extract_geometry" and self.active=="face_inside":
            from .selection.face_region_pick import place
            return place(self,pos)
        if self.kind in ("extrude","revolve") and extents.place(self,pos):
            return True
        if self.kind in primitives.METHODS and primitives.place(self,pos):
            return True
        if self.kind in surface_tasks.OPERATIONS and surface_tasks.place(self,pos):
            return True
        if self.kind in detail_inputs.OPERATIONS and detail_inputs.place(self,pos):
            return True
        if self.kind in curve_inputs.OPERATIONS and curve_inputs.place(self,pos):
            return True
        if self.kind=="divide_curve" and path_tasks.curve_division.place(self,pos):
            return True
        if getattr(self,"adding_centers",False):
            return holes.place(self,pos)
        if getattr(self,"pick_form",False):
            from .commands.applications.forming_tasks import place
            return place(self,pos)
        if self.pick_trim:
            from modeling.curve.curve_limits import nearest_on_view
            try:
                source=self.d.active.shapes[self.value("source")]
                p=nearest_on_view(source,self.window.view.project,pos)
                self.set_value("keep_point",[f"{x/UNITS[self.d.units][0]:.12g}" for x in p])
                self.pick_trim=False
                self.window.prompt.setText("Review the retained branch")
            except (KeyError,RuntimeError,ValueError) as exc:
                self.window.prompt.setText(str(exc))
            return True
        if self.curve_station:
            from .commands.surfaces.surface_pick import locate
            try:
                body,seed,u,v=locate(self.window,pos)
                end=self.curve_station
                if end=="end" and self.value("face") and (body!=self.value("target") or seed!=self.value("face")):
                    raise ValueError("Choose the same support face as the starting point")
                if not self.set_value("target",body) or not self.set_value("face",seed):
                    raise ValueError("Choose an earlier body in the work part")
                self.building=True
                try:
                    self.set_value("u_"+end,f"{u:.10g}")
                    self.set_value("v_"+end,f"{v:.10g}")
                finally:
                    self.building=False
                self.curve_station=None
                self.input_changed()
                self.window.prompt.setText("Adjust the surface coordinates or pick another point")
            except (ValueError,RuntimeError,KeyError,AttributeError) as exc:
                self.window.prompt.setText(str(exc))
            return True
        if not self.picking_center:
            return False
        v=self.window.view
        hit=v.scene.hits(v,QPointF(pos),"Face")
        try:
            if not hit:
                raise ValueError("Pick inside a visible planar face")
            body=hit[0].split(":")[0]
            ref=self.window.face_support(hit[0])
            plane=self.d.active.frames[ref]
            point=primitives.plane_point(v,pos,plane)
            self.building=True
            try:
                if not self.set_value("target",body) or not self.set_value("plane",ref):
                    raise ValueError("Choose a face on an earlier body in the work part")
                for k,n in zip(("x","y"),point):
                    self.set_value(k,f"{n/UNITS[self.d.units][0]:.7g}")
                if "position" in self.fields:
                    self.set_value("position","")
            finally:
                self.building=False
            self.picking_center=False
            self.window.prompt.setText("Adjust the center or diameter")
            self.input_changed()
        except (ValueError,RuntimeError) as exc:
            self.window.prompt.setText(str(exc))
        return True

    def arm_edges(self):
        if hasattr(self, "explicit_edges"):
            return self.explicit_edges.arm_edges()
        if getattr(self,"collector",None):
            return self.collector.arm_edges()
        self.window.set_filter("edge")
        self.window.display()
        self.window.prompt.setText("Pick an edge away from its endpoints")
        self.active="edges"

    def arm(self,key):
        self.active=key
        self.applied=False

    def take(self,uid):
        if getattr(self, "input_rows", None) and self.input_rows.take(uid):
            return
        if getattr(self,"collector",None) and self.collector.take(uid):
            return
        if self.kind=="extract_geometry" and extract_tasks.take(self,uid):
            return
        if self.kind=="move_body":
            return move_object.take(self,uid)
        if self.kind=="mirror":
            return part_mirror.take(self,uid)
        if self.kind in path_tasks.MODULES and path_tasks.MODULES[self.kind].take(self,uid):
            return True
        if self.kind=="bridge":
            return bridge_tasks.take(self,uid)
        if self.kind=="point_set":
            return pointsets.take(self,uid)
        if self.kind in primitives.METHODS and primitives.take(self,uid):
            return
        if self.kind in patterns.OPERATIONS and patterns.take(self,uid):
            return
        if self.kind in edge_tasks.OPERATIONS and edge_tasks.take(self,uid):
            return
        if self.options_panel and self.options_panel.take(self,uid):
            return
        if self.kind in sweep_tasks.OPERATIONS and sweep_tasks.take(self,uid):
            return
        if self.kind in drive_tasks.OPERATIONS and drive_tasks.take(self,uid):
            return
        if self.kind in face_tasks.OPERATIONS and face_tasks.take(self,uid):
            return
        if self.kind in surface_tasks.OPERATIONS and surface_tasks.take(self,uid):
            return
        if self.kind in detail_inputs.OPERATIONS and detail_inputs.take(self,uid):
            return
        if self.kind in curve_inputs.OPERATIONS and curve_inputs.take(self,uid):
            return
        if self.kind in ("extrude","revolve") and extents.take(self,uid):
            return
        if self.kind in ("hole","threaded_hole") and holes.take(self,uid):
            return
        body,_,detail=uid.partition(":")
        if self.active in self.fields and isinstance(self.fields[self.active],ObjectList):
            if self.fields[self.active].add(body):
                return
        if detail.startswith("Face") and self.kind in FACE_OPS and body in self.d.active.shapes:
            try:
                if self.active in ("face2","base") and self.kind in DUAL_FACE:
                    if not self.set_value("base","" if body==self.value("target") else body):
                        raise ValueError("Choose an eligible reference body")
                    if not self.set_value("face2",face_seed(self.d.active.shapes[body],detail)):
                        raise ValueError("Choose a compatible reference face")
                    if self.kind in drive_tasks.OPERATIONS:
                        drive_pick.picked(self)
                    return
                if not self.set_value(self.owner_key,body):
                    raise ValueError("Pick a face on a valid input body")
                seed=(face_token if self.kind in SUPPORT_CURVES or self.kind=='extract_geometry' else face_seed)(self.d.active.shapes[body],detail)
                if self.kind in MULTI_FACE:
                    box=self.fields["face"]
                    if seed in box.value():
                        return
                    accepted=box.add(seed)
                else:
                    accepted=self.set_value("face",seed)
                if not accepted:
                    raise ValueError("Select a face appropriate for this command")
            except ValueError as exc:
                self.window.prompt.setText(str(exc))
            return
        if detail.startswith("Face") and self.active in ("section","end_plane") and self.active in self.fields:
            try:
                if self.set_value(self.active,self.window.face_support(uid)):
                    return
            except ValueError as exc:
                self.window.prompt.setText(str(exc))
                return
        if detail.startswith("Face") and "plane" in self.fields:
            try:
                ref=self.window.face_support(uid)
                if self.set_value("plane",ref):
                    self.support=ref
            except ValueError as exc:
                self.window.prompt.setText(str(exc))
                return
        if detail.startswith("Edge") and "edges" in self.fields and body in self.d.active.shapes:
            if self.kind in SUPPORT_PAIR:
                count=len(self.value("edges"))
                if count>1:
                    self.fields["edges"].clear()
                    count=0
                if not self.set_value("tool" if count else "target",body):
                    self.window.prompt.setText("Select a boundary of a sheet")
                    return
            elif self.value("target")!=body:
                if not self.set_value("target",body):
                    self.window.prompt.setText("Pick an edge on an eligible target")
                    return
                self.fields["edges"].clear()
            shape=self.d.active.shapes[body]
            box=self.fields["edges"]
            values=box.toPlainText().splitlines()
            paired = self.kind in SUPPORT_PAIR
            if self.kind in (*SUPPORT_PAIR,"edit_boundary","change_edge","extend_surface","surface_flange","law_extension","extend_sheet","styled_sweep") and self.edge_rule.currentData() == "Single":
                from modeling.picks import side_token
                token=side_token(shape,detail)
                if token:
                    if paired or token not in values:
                        values.append(token)
                    box.setPlainText("\n".join(values))
                    return
            for point in midpoints(shape,detail,self.edge_rule.currentData()):
                text=", ".join(f"{a/UNITS[self.d.units][0]:.14g}" for a in point)
                if paired or text not in values:
                    values.append(text)
            box.setPlainText("\n".join(values))
            return
        for key in dict.fromkeys((self.active,"section","plane","axis","position","target","tool","guide","path","base","source","second","frame","start_ref","end_ref")):
            if key in self.fields and isinstance(self.fields[key],QComboBox) and self.set_value(key,body):
                if key=="plane":
                    self.support=body
                return

    def flip(self):
        self.set_value("reverse",not self.value("reverse"))

    def symmetric(self):
        self.set_value("limit","Symmetric")

    def start_section(self, *, support=None):
        self.linked_values.close()
        if self.dimensions:
            self.dimensions.close()
            self.dimensions=None
        self.window.begin_sketch(self, support or self.support)

    def accept_section(self,rec):
        if self.kind in sweep_tasks.OPERATIONS and sweep_tasks.accept(self,rec):
            return
        self.building=True
        if rec is not None:
            if self.kind in ("extrude", "revolve"):
                from .commands.extents.extent_sections import reset, internal_id
                if self.extent_owner == internal_id(self) == rec["id"] and self.value("section_keys"):
                    # Keep exact witnesses on re-edit. A changed or lost seed
                    # must fail replay, never turn into the whole sketch.
                    self.active = "section_keys"
                    self.edge_hover.pending = self.edge_hover.awaiting = ""
                else:
                    reset(self)
                    self.active = "section"
            self.nested=rec
            self.support=rec["args"]["plane"]
            self.begin_section.setText("Edit Sketch Section…")
            combo=self.fields["section"]
            if combo.findData(rec["id"])<0:
                combo.insertItem(0,rec["name"]+"  ·  internal",rec["id"])
            elif self.kind == "extrude" and not self.uid:
                combo.setItemText(combo.findData(rec["id"]), rec["name"]+"  ·  internal")
            self.set_value("section",rec["id"])
            if "plane" in self.fields:
                self.set_value("plane",self.support)
        self.building=False
        self.input_changed()

    def arguments(self):
        if self.kind=="extract_geometry":
            return extract_tasks.arguments(self)
        if self.kind=="move_body":
            return move_object.arguments(self)
        if self.kind=="mirror":
            return part_mirror.arguments(self)
        if self.kind in path_tasks.MODULES:
            return path_tasks.arguments(self)
        if self.kind=="bridge":
            return bridge_tasks.arguments(self)
        if self.kind in FACE_OPS and self.value(self.owner_key)!=self.face_owner:
            self.args[self.owner_key]=self.face_owner=self.value(self.owner_key)
            box=self.fields["face"]
            box.blockSignals(True)
            if isinstance(box,ObjectList):
                box.replace_options(self.options("face"))
            else:
                box.clear()
                for v,t in self.options("face"):
                    box.addItem(t,v)
            box.blockSignals(False)
        if self.kind in DUAL_FACE:
            self.args["base"]=self.value("base")
            other=self.args["base"] or self.value("target")
            if other!=self.other_owner:
                box=self.fields["face2"]
                self.other_owner=other
                box.blockSignals(True)
                box.clear()
                for v,t in self.options("face2"):
                    box.addItem(t,v)
                box.blockSignals(False)
        args={k:self.value(k) for k in self.args}
        if self.kind in primitives.METHODS:
            return primitives.arguments(self,args)
        if self.kind=="point_set":
            return pointsets.arguments(self,args)
        if self.kind in ("extrude","revolve"):
            return extents.arguments(self,args)
        if self.kind in patterns.OPERATIONS:
            return patterns.arguments(self,args)
        if self.kind in edge_tasks.OPERATIONS:
            return edge_tasks.arguments(self,args)
        if self.kind in sweep_tasks.OPERATIONS:
            args=sweep_tasks.arguments(self,args)
            if self.options_panel:
                args = self.options_panel.arguments(self, args)
            if getattr(self, "station_sources", ()):
                from modeling.curve.station_path import pack_stations
                return pack_stations(args, self.station_sources)
            return args
        if self.options_panel:
            return self.options_panel.arguments(self,args)
        if self.kind in face_tasks.OPERATIONS:
            return face_tasks.arguments(self,args)
        if self.kind in drive_tasks.OPERATIONS:
            return drive_tasks.arguments(self,args)
        if self.kind in surface_tasks.OPERATIONS:
            return surface_tasks.arguments(self,args)
        if self.kind in detail_inputs.OPERATIONS:
            return detail_inputs.arguments(self,args)
        if self.kind in curve_inputs.OPERATIONS:
            return curve_inputs.arguments(self,args)
        if self.kind=="isocline_curve":
            for key in ("end_angle","interval"):
                self.show_field(key,args["range_angles"])
        if self.kind=="flatten_form":
            for key in ("radius","reverse","isoparameter"):
                self.show_field(key,args["form_action"]=="Roll")
        if self.kind=="trim_curve" and "keep_point" in self.fields:
            for key in ("start","end"):
                self.show_field(key,not args["tool"])
            self.show_field("keep_point",bool(args["tool"]))
            self.trim_button.setVisible(bool(args["tool"]))
        if self.kind in ("pocket","blended_pocket") and "profile" in self.fields:
            for dim in ("length","width","corner_radius"):
                if dim in self.fields:
                    self.show_field(dim,not bool(args["profile"]))
        if self.kind=="mid_surface":
            self.show_field("thickness",args["override_thickness"])
        if self.kind=="curve_on_surface":
            arc=args["curve_type"] in ("Arc","Circle")
            for name in ("u_end","v_end","short_seam"):
                self.show_field(name,not arc)
            self.show_field("waypoints",args["curve_type"]=="Spline")
            self.show_field("radius",arc)
            self.show_field("start_angle",args["curve_type"]=="Arc")
            self.show_field("end_angle",args["curve_type"]=="Arc")
        through=args.get("limit")=="Through All"
        if args.get("boolean")=="New" and not through:
            args["target"]=""
        if self.kind=="offset_3d" and "along_path" in args:
            for k in "xyz":
                self.show_field(k,not args["along_path"])
            self.show_field("distance",args["along_path"])
        if self.kind=="threaded_hole":
            self.show_field("depth",not args["through"])
        if self.kind=="hole":
            self.show_field("x",not args["position"])
            self.show_field("y",not args["position"])
            self.show_field("depth",not args["through"])
            self.show_field("head_diameter",args["style"]!="Simple")
            self.show_field("angle",args["style"]=="Countersink")
            self.show_field("head_depth",args["style"]=="Counterbore")
        if self.kind in ("sweep","tube"):
            self.show_field("target",through or args.get("boolean")!="New")
            self.show_field("plane",False)
        if self.kind in ("hole","threaded_hole"):
            return holes.arguments(self,args)
        return args

    def dimension_parameters(self, *, for_sketch=False):
        """Expression table for a nested sketch, without committing the parent."""
        params = self.linked_values.parameters()
        if self.kind in ("extrude", "revolve") and (for_sketch or self.window.caller is self):
            # The new sketch replaces the section only on Finish. Reading the
            # full feature now would validate unfinished picks on the suspended
            # parent. Keep its active dimension declarations, excluding the
            # previous section's tangent tolerance. Collapsed groups still count.
            inputs = {key: self.value(key) for key, field in self.fields.items()
                      if key != "angle" and dimension_kind(self.kind, key)
                      and self.form.isRowVisible(field)}
        else:
            inputs = self.arguments()
        _, created, _ = declare(params, self.kind, inputs)
        return created if created is not None else params

    def invalid(self,exc):
        super().invalid(exc)
        if hasattr(self,"surface_grip"):
            self.surface_grip.reset()
        if self.kind=="move_body":
            move_object.invalid(self)
        if hasattr(self,"translation"):
            self.translation.bind()

    def prepare(self):
        if hasattr(self, "explicit_edges"):
            self.explicit_edges.sync_owners()
        picks = getattr(self, "collector", None)
        if (getattr(picks, "family", None) in ("explicit", "edge", "extract")
                and picks.pending_chain):
            raise ValueError("Complete or clear the pending edge selection")
        args=self.arguments()
        if self.kind=="isolate_geometry":
            self.proposed=args
            from detailing.isolation import plan_isolation
            return plan_isolation(self.d,self.name.text(),args["targets"],args["keep_original"],separate=args["separate"],group_result=args["group_result"])
        nested=self.nested if self.nested and args.get("section")==self.nested["id"] else None
        if self.kind in sweep_tasks.OPERATIONS:
            nested=sweep_tasks.nested(self,args)
        if "section" in args and not args["section"]:
            raise ValueError("Choose a curve or use Sketch Section.")
        params=self.linked_values.parameters()
        self.proposed,parameters,self.assigned=declare(params,self.kind,args)
        if parameters is None and self.linked_values.pending:
            parameters=params
        if self.kind=="mirror":
            return part_mirror.plan(self,parameters)
        if nested:
            from sketching.declarations import normalize
            if parameters is None:
                parameters=params
            nested={**nested,"args":normalize(nested["args"],parameters)}
        change = self.d.plan_feature(self.kind, self.name.text().strip(), self.proposed, self.uid,
                                     nested=nested, parameters=parameters)
        if self.kind == "extrude" and not self.uid and self.collector.rule == "Infer":
            extents.validate_inferred_section(self, change)
        return change

    def refresh(self):
        super().refresh()
        if getattr(self,"collector",None):
            self.collector.update()
        if hasattr(self, "station_edit"):
            self.station_edit.update()
        if getattr(self, "input_rows", None):
            self.input_rows.update()

    def advance_selection(self):
        if hasattr(self, "station_edit") and self.station_edit.advance():
            return True
        if self.kind in ("sweep","swept"):
            from .commands.surfaces.swept_tasks import advance
            return advance(self)
        if self.kind=="mirror":
            return part_mirror.advance_selection(self)
        return self.collector is not None and self.collector.advance()

    def preview(self,c):
        super().preview(c)
        self.bind_display(c)

    def bind_display(self,c):
        v=self.window.view
        q=c.result.quantities
        args=dict(self.proposed)
        model=c.model.parts[self.d.target]
        if self.kind in ("hole","threaded_hole"):
            holes.display_inputs(self,args,model,q,c.uid)
        def val(k):
            return q.read(args.get(k,0),"length")
        plane=model.frames.get(args.get("plane"),ABS)
        dims={}
        v.handle=None
        if self.kind in ("extrude","revolve"):
            if self.kind=="extrude":
                if args["output"] == "Inferred":
                    resolved = "Solid" if model.shapes[c.uid].Solids else "Sheet"
                    self.proposed["output"] = args["output"] = resolved
                    self.form.setRowVisible(self.infer_boolean, resolved == "Solid" and args["boolean"]=="New")
                records=dict(self.entries)
                if self.nested:
                    records[self.nested["id"]]=self.nested
                origin=section_center(section_source(args["section"],model.shapes))
                base=model.frames[args["direction"]] if args.get("direction") else section_plane(args,records,model.frames,q)
                axis=Frame(origin,base.x,base.y,base.z)
                if args.get("limit")=="Symmetric":
                    half=val("end")/2
                    dims["end"]=(axis.point((0,0,-half)),axis.point((0,0,half)),96,0)
                elif args.get("limit")=="Value":
                    v.handle=Handle("translate",axis,val("end"))
                    dims["end"]=(axis.o,axis.point((0,0,val("end"))),96,0)
            else:
                axis=model.frames[args["axis"]]
                v.handle=Handle("rotate",axis,q.read(args["end"],"angle"))
                dims["end"]=(axis.o,axis.o,95,-72)
        elif self.kind in primitives.METHODS:
            primitives.dimensions(self,args,model,dims,q)
        elif self.kind=="point_set":
            pointsets.dimensions(self,args,dims,model,c.uid)
        elif self.kind=="hole":
            x,y,z=val("x"),val("y"),val("z")
            r=val("diameter")/2
            dims["diameter"]=(plane.point((x-r,y,z)),plane.point((x+r,y,z)),0,-57)
        if self.show_dims.isChecked():
            additional(self,model,c.uid,args,dims,q)
            if self.kind in ("extrude","revolve"):
                extents.dimensions(self,args,dims,v,model,c.uid,q)
            if self.kind=="mirror":
                part_mirror.dimensions(self,args,dims,model,q)
            elif self.kind in patterns.OPERATIONS:
                patterns.dimensions(self,args,dims,v,model,c.uid)
            if self.kind in edge_tasks.OPERATIONS:
                edge_tasks.dimensions(self,args,dims,v,model,c.uid)
            if self.kind in sweep_tasks.OPERATIONS:
                sweep_tasks.dimensions(self,args,dims,v,model,c.uid,q)
            if self.kind in face_tasks.OPERATIONS:
                face_tasks.dimensions(self,args,dims,v,model,c.uid,q)
            if self.kind in surface_tasks.OPERATIONS:
                surface_tasks.dimensions(self,args,dims,v,model,c.uid,q)
            if self.kind in detail_inputs.OPERATIONS:
                detail_inputs.dimensions(self,args,dims,v,model,c.uid,q)
            if self.kind in curve_inputs.OPERATIONS:
                curve_inputs.dimensions(self,args,dims,v,model,c.uid,q)
            if self.kind=="bridge":
                bridge_tasks.dimensions(self,args,dims,model,c.uid)
            if self.kind in path_tasks.MODULES:
                path_tasks.dimensions(self,args,model,dims,c.uid)
            if self.kind in ("hole","threaded_hole"):
                holes.dimensions(self,dims)
        else:
            dims={}
        if self.kind in drive_tasks.OPERATIONS:
            drive_tasks.dimensions(self,args,model,dims if self.show_dims.isChecked() else {},v,q)
        if hasattr(self,"translation"):
            self.translation.bind(c)
        if self.kind=="move_body":
            move_object.bind(self,args,model,dims,v,c,q)
        if self.dimensions is None:
            self.dimensions=Dimensions(v,lambda:dimension_inputs.quantities(self),panel=self)
        if self.kind in ("thicken","law_extension") and self.show_dims.isChecked():
            from .commands.surfaces.surface_handles import SurfaceGrip
            if not hasattr(self,"surface_grip"):
                self.surface_grip=SurfaceGrip(self)
            self.surface_grip.bind(args,model,dims,q)
        for key in dims:
            if key not in self.dimensions.boxes:
                caption=caption_for(key)
                if hasattr(self,"surface_grip"):
                    caption=self.surface_grip.title(key,caption)
                self.dimensions.attach(key,caption,self.fields[key])
        self.dimensions.locate(dims,quantities=q)
        if hasattr(self,"surface_grip") and self.show_dims.isChecked():
            self.surface_grip.connect_fields()
        if self.kind=="interactive_form":
            from .commands.applications.forming_tasks import bind
            bind(self,c)

    def status(self,c):
        if self.kind=="extract_geometry":
            return extract_tasks.status(self,c)
        if self.kind=="isolate_geometry":
            import json
            records=json.loads(c.design)[self.d.target]["features"]
            n=len(records)-len(self.entries)
            group="   ·   "+self.name.text().strip() if self.value("group_result") else ""
            return f"{n} independent object{'s' if n!=1 else ''}"+group
        if self.kind=="move_body":
            return move_object.status(self)
        if self.kind=="mirror":
            return part_mirror.status(self,c)
        if self.kind in path_tasks.MODULES:
            return path_tasks.status(self,c)
        if self.kind=="bridge":
            return bridge_tasks.status(self,c)
        if self.kind=="point_set":
            return pointsets.status(self,c)
        if self.kind in sweep_tasks.OPERATIONS:
            return sweep_tasks.status(self,c)
        if self.kind in face_tasks.OPERATIONS:
            return face_tasks.status(self,c)
        if self.kind in drive_tasks.OPERATIONS:
            return self.drive_text
        if self.kind in surface_tasks.OPERATIONS:
            return surface_tasks.status(self,c)
        if self.kind in detail_inputs.OPERATIONS:
            return detail_inputs.status(self,c)
        if self.kind in curve_inputs.OPERATIONS:
            return curve_inputs.status(self,c)
        if self.kind in ("hole","threaded_hole"):
            return holes.status(self,c)
        s=c.model.parts[self.d.target].shapes[c.uid]
        if self.kind in ("shape_template","optimize_curve"):
            from curve_tools.optimize import report
            return report(c.model.parts[self.d.target].shapes[self.value("source")],s)
        if self.kind=="isocline_curve":
            from curve_tools.isocline import error,levels
            from core.geometry_datums import face_by_token
            from modeling.sections import Inputs
            from FreeCAD import Vector
            built=c.model.parts[self.d.target]
            face=face_by_token(built.shapes[self.value("target")],self.value("face"))
            axis=Vector(*built.frames[self.value("axis")].z)
            angles=levels(Inputs(self.proposed,c.result.quantities))
            dev=degrees(error(face,axis,s.Edges,angles))
            return f"{len(s.Edges)} segments · {len(angles)} levels · sampled slope error {dev:.4g}°"
        if self.kind in FORMS:
            from forming.kernel import report
            built=c.model.parts[self.d.target]
            return report(self.kind,self.proposed,c.result.quantities,built.frames,built.shapes,s)
        if self.kind=="adaptive_shell":
            from .commands.modeling.direct_options import shell_status
            return shell_status(self)
        if self.kind=="fit_surface":
            from modeling.surface.surface_fit import fit_report
            return fit_report(self.proposed,c.result.quantities,c.model.parts[self.d.target].frames,s)
        if self.kind in ("smooth_chain","smooth_spline","rebuild_spline","heal_surface","change_degree","refit_face","regularize_poles"):
            from modeling.refine import report
            key="target" if self.kind in ("heal_surface","change_degree","refit_face","regularize_poles") else "source"
            return report(self.kind,c.model.parts[self.d.target].shapes[self.value(key)],s)
        u=self.d.units
        scale=UNITS[u][0]
        if s.Solids:
            return f"{len(s.Solids)} solid{'s' if len(s.Solids)>1 else ''}   ·   {sum(x.Volume for x in s.Solids)/scale**3:,.5f} {u}³"
        if s.Faces:
            return f"Sheet   ·   {s.Area/scale**2:,.5f} {u}²"
        if not s.Edges:
            return f"{len(s.Vertexes)} points"
        return f"Length   ·   {s.Length/scale:.5g} {u}"

    def adjust(self,n):
        if hasattr(self,"surface_grip"):
            return self.surface_grip.adjust(n)
        if self.kind=="move_body":
            return move_object.adjust(self,n)
        if self.kind in face_tasks.OPERATIONS:
            return face_tasks.adjust(self,n)
        if self.kind in drive_tasks.OPERATIONS:
            return drive_tasks.adjust(self,n)
        key="height" if self.kind=="interactive_form" or self.kind in primitives.METHODS else "end"
        if key in self.fields:
            value=degrees(n) if self.kind=="revolve" else n/UNITS[self.d.units][0]
            from .parameters.dimension_inputs import set_number
            set_number(self,key,value)

    def after_commit(self,uid,close):
        if self.collector:
            self.window.intent.detach(self)
        self.linked_values.committed()
        if self.kind=="move_body" and not close:
            w=self.window
            w.cancel()
            w.sync()
            w.select(uid)
            w.install(PartTask(w,"move_body",self.uid))
            return
        if not close:
            self.building=True
            self.entries=index(self.d.design[self.d.target]["features"])
            for key,name in getattr(self,"assigned",{}).items():
                if key in self.fields:
                    self.set_value(key,name)
            self.nested=None
            if not self.uid:
                self.name.setText(self.new_name())
            if self.begin_section:
                self.begin_section.setText("Sketch Guide…" if self.kind in ("tube","variational_sweep") else "Sketch Section…")
            self.building=False
        super().after_commit(uid,close)

    def dispose(self):
        if self.kind == "extrude" and self.nested:
            owner = self.nested["id"]
            v = self.window.view
            if owner not in self.d.active.shapes:
                self.window.names.pop(owner, None)
                if v.selected.partition(":")[0] == owner:
                    context = self.launch_context
                    epoch = (self.d.owner, self.d.revision, self.d.work)
                    v.selected = context[1] if context and self.epoch == epoch else ""
            if v.hover.partition(":")[0] == owner:
                v.hover = ""
        if self.kind=="boolean":
            v = self.window.view
            if v.selected.partition(":")[0] in self.region_list.ids:
                v.selected = self.uid or self.value("target")
            if v.hover.partition(":")[0] in self.region_list.ids:
                v.hover = ""
        if self.kind=="move_body":
            move_object.dispose(self)
        if self.kind in path_tasks.MODULES:
            self.path_markers.dispose()
        if self.kind=="bridge":
            self.handles.dispose()
        if self.kind=="studio_spline":
            from .commands.curves.studio_spline import dispose
            dispose(self)
        self.linked_values.close()
        if self.dimensions:
            self.dimensions.close()
        self.window.set_filter(self.original_filter)
