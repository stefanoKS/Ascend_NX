"""Versioned design graph. The graph is an input to evaluation, never a second document."""

import base64
from itertools import chain
from pathlib import Path
import re
import tempfile
import zlib
from dataclasses import dataclass, field
from uuid import uuid4

from .frames import ABS
from .rigid import compose, pose, relative, unpack

ROOT = "root"
DEFAULT_COLOR = (0.61,0.73,0.81)


def token(prefix):
    return prefix + uuid4().hex


def part(name):
    return dict(name=name,features=[],components=[],mates=[],groups=[],datums=[])


def empty():
    return {ROOT:part("Untitled")}


def feature(op,name,args,uid=None,**attributes):
    return dict(id=uid or token("F"),op=op,name=name,args=args,**attributes)


def component(definition,name,frame=ABS,**attributes):
    return dict(id=token("C"),name=name,definition=definition,pose=pose(frame),**attributes)


def valid_name(name):
    if not isinstance(name,str) or not name.strip() or len(name)>100 or any(ord(c)<32 for c in name):
        raise ValueError("Enter a name of 1 to 100 printable characters")
    return name


def index(records):
    return {r["id"]:r for r in records}


def work_datums(design, nodes, owner):
    if owner==ROOT:
        exclude={d for p in design.values() for d in p["datums"]}
        return {k:v for k,v in nodes.items() if k not in exclude}
    return {k:nodes[k] for k in design[owner]["datums"]}


_BINARY_HEADER = b"\nOpen CASCADE Topology V3 (c)\nLocations "


def packed_shape(shape, *, binary=False):
    """Embed exact geometry. Binary BREP retains tight trims on complex STEP solids."""
    if shape.isNull() or not shape.isValid():
        raise ValueError("Cannot store an invalid shape")
    if binary:
        # FreeCAD exposes binary BREP transfer by file, unlike the text API.
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"body.bin"
            shape.exportBinary(str(path))
            data=path.read_bytes()
        if not data.startswith(_BINARY_HEADER):
            raise ValueError("Unexpected binary BREP version")
    else:
        data=shape.exportBrepToString().encode("ascii")
    return base64.b64encode(zlib.compress(data)).decode("ascii")


class InvalidStoredShape(ValueError):
    """A complete shape decoded successfully but failed topology validation."""


def unpacked_shape(data):
    import Part
    codec=zlib.decompressobj()
    try:
        buf=codec.decompress(base64.b64decode(data,validate=True),256*1024*1024)
        if not codec.eof or codec.unused_data or b"CASCADE Topology" not in buf[:128]:
            raise ValueError("Incomplete, oversized or unrecognized shape")
        shape=Part.Shape()
        if buf.startswith(_BINARY_HEADER):
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/"body.bin"
                path.write_bytes(buf)
                shape.importBinary(str(path))
        else:
            shape.importBrepFromString(buf.decode("ascii"),False)
        if shape.isNull():
            raise ValueError("Null imported geometry")
        if not shape.isValid():
            raise InvalidStoredShape("Cannot read imported BRep geometry")
        return shape
    except InvalidStoredShape:
        raise
    except (RuntimeError, ValueError, OSError, zlib.error, Part.OCCError) as exc:
        raise ValueError("Cannot read imported BRep geometry") from exc


@dataclass
class Definition:
    frames:dict
    shapes:dict=field(default_factory=dict)
    sketches:dict=field(default_factory=dict)
    outputs:dict=field(default_factory=dict)
    parents:dict=field(default_factory=dict)
    anchors:dict=field(default_factory=dict)
    dimension_walls:dict=field(default_factory=dict)
    poses:dict=field(default_factory=dict)
    freedom:dict=field(default_factory=dict)
    diagnostics:dict=field(default_factory=dict)
    signatures:dict=field(default_factory=dict)
    versions:dict=field(default_factory=dict)
    supports:dict=field(default_factory=dict)
    decorations:dict=field(default_factory=dict)
    geometry_datums:dict=field(default_factory=dict)
    consumed:set=field(default_factory=set)
    facets:set=field(default_factory=set)
    facet_reports:dict=field(default_factory=dict)
    structures:dict=field(default_factory=dict)
    stock_plans:dict=field(default_factory=dict)
    laminates:dict=field(default_factory=dict)
    boards:dict=field(default_factory=dict)
    tooling:dict=field(default_factory=dict)


@dataclass
class Model:
    parts:dict=field(default_factory=dict)
    world:dict=field(default_factory=dict)
    owners:dict=field(default_factory=dict)
    occurrences:dict=field(default_factory=dict)
    unloaded:frozenset=field(default_factory=frozenset)

    def uses(self,key):
        return [p for p,k in self.owners.items() if k==key]

    def paths(self,root=""):
        return [p for p in self.world if not root or p==root or p.startswith(root+"/")]

    def label(self,path):
        return " / ".join(self.occurrences["/".join(path.split("/")[:n+1])]["name"]
                          for n,_ in enumerate(path.split("/"))) if path else "Displayed part"

    def at(self,path):
        """Return the installed state. The Work Part always retains its nominal inputs."""
        from assembly.components.deform import occurrence_state
        return occurrence_state(self,path)

    def scene(self, work="", preview="", include_hidden=False, *, include_sketches=False):
        from .display import apply_display
        from assembly.components.representation import apply_representation
        from assembly.motion import display_frame
        base=self.world[work]
        for path,owner in self.owners.items():
            if not include_hidden and path in self.unloaded:
                continue
            definition=self.at(path)
            shifted=display_frame(self,work,path) if not include_hidden else self.world[path]
            if not include_hidden and path and any(self.occurrences["/".join(path.split("/")[:i+1])].get("hidden") for i in range(path.count("/")+1)):
                continue
            records=definition.outputs.items()
            if include_sketches and not include_hidden:
                # This is a viewport opt-in. Never promote a parent to an
                # output for STEP, mass properties or manufacturing consumers.
                sources=self.shown_sketches.get(owner,{})
                records=chain(records,((key,entry) for key,entry in sources.items()
                              if key in definition.consumed and key in definition.shapes
                              and key not in definition.outputs))
            for fid,rec in records:
                if not include_hidden and rec.get("hidden") and fid!=preview:
                    continue
                frame=relative(base,shifted)
                sid=fid if path==work else path+"@"+fid
                item=dict(id=sid,shape=definition.shapes[fid],frame=frame,
                           color=rec.get("color",DEFAULT_COLOR),preview=bool(preview) and (fid==preview or path==preview),
                           context=path!=work and bool(work),path=path,feature=fid)
                if fid not in definition.outputs:
                    item["section_sketch"]=True
                    item["color"]=rec.get("color",(.025,.43,.55))
                if include_hidden or (apply_display(self,item,rec) and apply_representation(self,item,work)):
                    yield item
                    if not include_hidden and not item.get("representation") and fid in definition.decorations:
                        yield {**item,"id":sid+":Symbol","pickable":False,
                               "shape":definition.decorations[fid],"color":(.77,.37,.08)}

    def products(self,design,owner=ROOT,visible_only=False,selection=None,*,include_curves=False):
        """Definition-local exact geometry, once per product, regardless of WCS."""
        out={}
        def visit(pid):
            if pid in out:
                return
            p=design[pid]
            built=self.parts[pid]
            bodies=[]
            children=[]
            records=built.outputs
            if include_curves and selection and pid==owner:
                records={**records,**{r["id"]:r for r in p["features"] if r["id"] in selection and r["id"] in built.shapes and not built.shapes[r["id"]].Faces}}
            for fid,rec in records.items():
                shape=built.shapes[fid]
                if (selection is not None and pid==owner and fid not in selection
                    or rec.get("construction") or (not shape.Faces and not (include_curves and shape.Edges))
                    or visible_only and rec.get("hidden")):
                    continue
                from exchange._precision import attach_body
                bodies.append(attach_body(rec,dict(name=rec["name"],shape=shape,
                                                  color=list(rec.get("color",DEFAULT_COLOR)))))
            for c in p["components"]:
                cid=c["id"]
                if (cid not in built.poses or visible_only and c.get("hidden")
                    or selection is not None and pid==owner and cid not in selection):
                    continue
                visit(c["definition"])
                children.append(dict(name=c["name"],definition=c["definition"],frame=built.poses[cid],_cid=cid))
            if not (bodies or children):
                raise ValueError(p["name"]+(" · No exportable solids, sheets, curves or components" if include_curves else " · No exportable solids, sheets or components. Enable model curves for paths or sketches."))
            out[pid]=dict(name=p["name"],bodies=bodies,children=children)
        visit(owner)
        from assembly.components.deform import installed_products
        return installed_products(self,design,out,visible_only,include_curves=include_curves)


def validate(design,nodes,ev):
    if not isinstance(design,dict) or ROOT not in design or len(design)>20000:
        raise ValueError("Missing or oversized root definition")
    identities=set(nodes)
    owners={d:ROOT for d in nodes}
    for pid,p in design.items():
        if pid!=ROOT and not re.fullmatch("P[0-9a-f]{32}",pid):
            raise ValueError("Invalid definition identity")
        valid_name(p["name"])
        for key,prefix in (("features","F"),("components","C"),("mates","M"),("groups","G")):
            if not isinstance(p[key],list):
                raise ValueError("Invalid "+key)
            for rec in p[key]:
                uid=rec["id"]
                if not re.fullmatch(prefix+"[0-9a-f]{32}",uid) or uid in identities:
                    raise ValueError("Invalid or duplicate "+key+" identity")
                identities.add(uid)
                valid_name(rec["name"])
                if "color" in rec and (len(rec["color"])!=3 or any(type(v) not in (float,int) or not 0<=v<=1 for v in rec["color"])):
                    raise ValueError("Choose three color channels from 0 to 1")
        for r in p.get("cuts",[]):
            if r["id"] in identities or not re.fullmatch("A[0-9a-f]{32}",r["id"]):
                raise ValueError("Invalid assembly feature identity")
            identities.add(r["id"])
        for uid in p["datums"]:
            if pid==ROOT or owners.get(uid)!=ROOT:
                raise ValueError("Missing or duplicate local datum")
            owners[uid]=pid
        for c in p["components"]:
            if c["definition"] not in design:
                raise ValueError("Missing component definition for "+c["name"])
            unpack(c["pose"])
    for uid,refs in ev.parents.items():
        if any(owners[r]!=owners[uid] for r in refs):
            raise ValueError("A datum needs a reference in the same work part")
    for pid,p in design.items():
        available=set(index(p["features"]))|{d for d,v in owners.items() if v==pid}
        from .feature_groups import validate as validate_collections
        validate_collections(p,available)
    from .library import validate_metadata
    validate_metadata(design,ev.quantities)
    return owners


def evaluate(design,nodes,ev,previous=None):
    """Regenerate against the actual solved link transforms. Reject circular motion."""
    from assembly.configuration import prepare
    from assembly.components.loading import inherit
    from assembly.links import context_links,synchronize,check_publications
    from modules.graph import synchronize_modules,check_modules
    synchronize_modules(design,ev.quantities)
    prepare(design,ev.quantities)
    owners=validate(design,nodes,ev)
    links=context_links(design)
    synchronize(design,links)
    for _ in range(8):
        model=evaluate_once(design,ev,owners,previous)
        check_publications(design,model,ev.quantities)
        check_modules(design,model,ev.quantities)
        if not links:
            from assembly.operations import validate_cuts
            validate_cuts(design,model)
            return inherit(model,previous)
        for pid,p in design.items():
            state=model.parts[pid]
            for c in p["components"]:
                if c["id"] in state.poses:
                    c["pose"]=pose(state.poses[c["id"]])
        if not synchronize(design,links):
            from assembly.operations import validate_cuts
            validate_cuts(design,model)
            return inherit(model,previous)
        previous=model
    raise ValueError("Circular motion between assembly constraints and linked geometry")


def evaluate_once(design,ev,owners,previous=None):
    """Geometry dependency order is independent of the component tree."""
    model=Model()
    regenerating=set()
    def geometry(pid):
        if pid in regenerating:
            raise ValueError("Circular linked geometry in "+design[pid]["name"])
        if pid in model.parts:
            return model.parts[pid]
        regenerating.add(pid)
        p=design[pid]
        frames={r:f for r,f in ev.frames.items() if r.split(".")[0]=="ABS" or owners.get(r.split(".")[0])==pid}
        result=Definition(frames)
        from sheetmetal.kernel import configure
        configure(result,p,ev.quantities)
        if p.get("hand_anchors"):
            from assembly.kinematics.hands import update_anchors
            update_anchors(p,result,geometry)
        if p.get("hand_source"):
            from assembly.kinematics.hands import update_geometry
            update_geometry(p,geometry)
        if isinstance(p.get("promotion"),dict) and "follow_outputs" in p["promotion"]:
            from assembly.operations import update_promotion
            update_promotion(p,geometry,design)
        if p["features"]:
            from .history import regenerate
            old=previous.parts.get(pid) if previous else None
            try:
                regenerate(result,p["features"],ev.quantities,geometry,old)
            except ValueError as exc:
                uses=[c["name"] for parent in design.values() for c in parent["components"] if c["definition"]==pid]
                context=p["name"]+(" ("+", ".join(uses[:6])+")" if uses else "")
                raise ValueError(context+" · "+str(exc)) from exc
        from .history_edits import validate_groups
        validate_groups(p,result)
        from assembly.motion import prepare_views
        prepare_views(p,result,ev.quantities)
        model.parts[pid]=result
        regenerating.remove(pid)
        return result

    busy=set()
    solved=set()
    def build(pid):
        if pid in busy:
            raise ValueError("Circular component or linked placement in "+design[pid]["name"])
        if pid in solved:
            return model.parts[pid]
        busy.add(pid)
        p=design[pid]
        for c in p["components"]:
            build(c["definition"])
        result=geometry(pid)
        if p["components"]:
            from assembly.kinematics.hands import update_placements
            update_placements(p,build,design)
        if p.get("patterns"):
            from assembly.components.arrays import synchronize
            synchronize(p,result,model.parts,design,ev.quantities)
        if p["components"] or p["mates"]:
            from assembly.solver import solve
            from assembly.components.deform import prepare_occurrences
            prepare_occurrences(p,result,model.parts,design,ev.quantities,previous)
            if any(m.get("follow_edits") for m in p["mates"]):
                from assembly.constraints.seat_links import refresh
                refresh(p,pid,design,model.parts,previous)
            solve(p,result,model.parts,ev.quantities,previous.parts.get(pid) if previous else None)
        busy.remove(pid)
        solved.add(pid)
        return result
    for pid in design:
        build(pid)
    def walk(pid,path,world):
        if len(model.world)>=100000 or path.count("/")>60:
            raise ValueError("Assembly is too large or deeply nested")
        model.world[path]=world
        model.owners[path]=pid
        for c in design[pid]["components"]:
            cid=c["id"]
            if cid not in model.parts[pid].poses:
                continue
            p=path+"/"+cid if path else cid
            model.occurrences[p]=c
            walk(c["definition"],p,compose(world,model.parts[pid].poses[cid]))
    walk(ROOT,"",ABS)
    from .display import configure_display
    configure_display(model,design)
    from assembly.components.representation import configure_representations
    configure_representations(model,design)
    from annotations3d import evaluate as evaluate_annotations
    evaluate_annotations(model,design,ev.quantities)
    from additive.tray import evaluate as evaluate_trays
    evaluate_trays(design,model,ev.quantities)
    if any(p.get("studies2d") for p in design.values()):
        from studies2d.native import evaluate as check_studies
        check_studies(design,model,ev.quantities)
    return model


def from_products(root,products,*,binary=False):
    mapping={k:ROOT if k==root else token("P") for k in products}
    if root not in products:
        raise ValueError("Missing STEP root")
    graph={}
    for key,src in products.items():
        p=part(src["name"][:100])
        graph[mapping[key]]=p
        for body in src["bodies"]:
            shape=body["shape"]
            # Complex spline trims can fail validation after a decimal text round trip.
            record=feature("imported",body["name"][:100],
                           {"brep":packed_shape(shape,binary=binary or len(shape.Faces)>=300)})
            if body.get("step_solid"):
                from exchange._precision import bind, retained
                if packet:=retained(body):
                    record["args"]["step_solid"]=bind(packet,record["args"]["brep"])
            if body.get("color") is not None:
                record["color"]=list(body["color"])
            p["features"].append(record)
        for c in src["children"]:
            p["components"].append(component(mapping[c["definition"]],c["name"][:100],c["frame"]))
    return graph
