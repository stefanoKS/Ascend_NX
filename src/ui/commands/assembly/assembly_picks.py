"""Resolve assembly candidates against the current role before highlighting them."""

from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import QPushButton

from assembly.constraints.constraint_refs import picked
from .assembly_tasks import anchor_filter, anchor_type


class AssemblySelection:
    """Use the same immediate occurrences and exact supports as the committed relation."""

    def __init__(self,panel):
        self.p = p = panel
        self.supports = {}
        self.epoch = p.epoch
        p.allow_quick_delay = True
        p.accepts_pick = self.accepts
        p.selection_types = self.types
        p.graphics_candidates = self.graphics
        if p.kind=="move_component":
            button = p.collect_components = QPushButton()
            button.setAccessibleName("Select Components")
            button.setCheckable(True)
            button.setToolTip("Select additional components in the graphics window. Pick again to remove.")
            row = p.form.getWidgetPosition(p.fields["moving"])[0]
            p.form.insertRow(row+1,button)
            button.toggled.connect(self.collect)
            self.count()

    def count(self):
        p = self.p
        first = p.value("moving")
        n = int(bool(first))+sum(box.isChecked() for cid,box in p.members.items() if cid!=first)
        p.collect_components.setText(f"Select Components ({n})")

    def collect(self,on):
        p = self.p
        p.arm("moving" if on else p.first_pick())
        if on:
            p.window.prompt.setText(p.collect_components.toolTip())

    def arm(self,key):
        p = self.p
        if p.kind=="move_component" and key!="moving":
            with QSignalBlocker(p.collect_components):
                p.collect_components.setChecked(False)

    def types(self,key):
        p = self.p
        if p.kind=="move_component":
            if key in ("moving","destination_part"):
                return ("component","face","edge")
            if key=="pivot":
                return ("point","face")
            motion = p.value("motion")
            if motion=="Radial Distance" and key=="destination_ref":
                return ("axis","face","edge")
            return ("point","face") if motion in ("Point to Point","Radial Distance") else ("csys",)
        if key=="about":
            return ("face","edge","axis")
        if p.pair_controls:
            return p.pair_controls.selection_types(key)
        kind = p.value("kind")
        if kind=="Bond":
            return ("component","face","edge")
        required = anchor_filter(kind)
        if required=="axis":
            return ("face","edge","axis","component")
        if required=="plane":
            return ("face","plane","component")
        return ("face","edge","axis","plane","point","csys","component")

    def graphics(self,candidates,pos):
        p = self.p
        view = p.window.view
        key = p.active
        if view.pick_filter not in ("all","face","edge"):
            return candidates
        component = (key in ("moving","destination_part") if p.kind=="move_component"
                     else p.value("kind")=="Bond")
        if component:
            if view.pick_filter=="all":
                return view.scene.hits(view,pos,"body",front_only=True)
            return view.scene.hits(view,pos,view.pick_filter,front_only=True)
        if view.pick_filter!="all":
            return view.scene.hits(view,pos,view.pick_filter,front_only=True)
        types = self.types(key)
        datum = [uid for uid in candidates if uid in view.result.frames]
        faces = view.scene.hits(view,pos,"face",front_only=True) if "face" in types else []
        edges = view.scene.hits(view,pos,"edge",front_only=True) if "edge" in types else []
        # Prefer the rim when the operator is on the boundary of an axial support.
        axial = ("axis" in types and "plane" not in types)
        return list(dict.fromkeys((edges+faces if axial else faces+edges)+datum))

    def support(self,uid,kind,about=False):
        # Cache the geometry calculation only. The active side and its owner
        # can change without changing the underlying document.
        p = self.p
        key = uid,kind,about
        if key not in self.supports:
            cid,item,state = p._resolve_pick(uid)
            fid,sep,sub = item.partition(":")
            ref = picked(state,fid,sub,kind,about=about) if sep else item
            if not sep and item and item not in state.frames:
                return None
            self.supports[key] = cid,ref,anchor_type(p.nodes,ref) if ref else ""
        return self.supports[key]

    def accepts(self,uid):
        p = self.p
        if p.epoch != (p.d.owner,p.d.revision,p.d.work):
            return False
        if self.epoch != p.epoch:
            self.supports.clear()
            self.epoch = p.epoch
        try:
            return self.move(uid) if p.kind=="move_component" else self.relation(uid)
        except (KeyError,ValueError,RuntimeError,ArithmeticError):
            return False

    def move(self,uid):
        p = self.p
        key = p.active
        moving = p.value("moving")
        if key in ("moving","destination_part"):
            cid,_,_ = p._resolve_pick(uid)
            return bool(cid and (key=="moving" or cid!=moving))
        if not moving and key!="pivot":
            return False
        radial = key=="destination_ref" and p.value("motion")=="Radial Distance"
        hit = self.support(uid,"Coaxial" if radial else "Coincident")
        if not hit:
            return False
        cid,ref,family = hit
        if key=="pivot":
            return bool(not cid and ref and family=="point" and p.fields[key].findData(ref)>=0)
        return bool(ref and (cid==moving)==(key=="origin_ref") and family in self.types(key))

    def relation(self,uid):
        p = self.p
        key = p.active
        kind = p.value("kind")
        member = "moving" if key in ("moving","local","local2") else "reference"
        if kind=="Bond" or (key in ("moving","reference") and p.window.view.pick_filter=="component"):
            cid,_,_ = p._resolve_pick(uid)
            if member=="moving":
                return bool(cid and cid!=p.value("reference"))
            return bool(cid and p.value("moving") and cid!=p.value("moving"))
        route = p.pair_controls.pick_kind() if p.pair_controls else kind
        hit = self.support(uid,route,key=="about")
        if not hit:
            return False
        cid,ref,family = hit
        if kind=="Auto Align" and p.pair_controls:
            # The drag gesture independently validates both ends. The cursor
            # is still on the first row while the second end is sampled.
            return bool(ref and family in ("axis","plane","point","csys"))
        if member=="moving" and (not cid or cid==p.value("reference")):
            return False
        if member=="reference" and (not p.value("moving") or cid==p.value("moving")):
            return False
        if key not in ("moving","reference") and cid!=p.value(member):
            return False
        if not ref:
            return key in ("moving","reference")
        if key in ("local2","remote2") and ref==p.value(key[:-1]):
            return False
        required = "axis" if key=="about" else anchor_filter(kind)
        return family==required if required else family in self.types(key)
