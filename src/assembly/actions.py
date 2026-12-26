"""Previewable edits for definition and occurrence operations."""

import copy
import re
from math import dist

from core.design import component,index,part,token
from core.frames import ABS,Frame,add,sub
from core.rigid import compose,pose,relative,unpack
from .components.mirrors import mirror as mirror
from .solver import mate
from .constraints.relations import arrange_mate,used_refs,replacement,replacement_scope
from .configuration import pattern as pattern


def occurrence(doc,design,cid):
    cs=index(design[doc.target]["components"])
    if cid not in cs:
        raise ValueError("Choose an immediate component of the current work part")
    return cs[cid]


def add_component(doc,name,definition=None,*,new_name=None,frame=ABS,fixed=False):
    design=doc.design
    if not definition:
        definition=token("P")
        design[definition]=part(new_name or name)
    c=component(definition,name,frame,fixed=fixed)
    from core.display import work_layer
    if work_layer(design)!=1:
        c["layer"]=work_layer(design)
    design[doc.target]["components"].append(c)
    return doc.plan_design(design,c["id"])


def constrain(doc,kind,moving,reference="",local="ABS.Z",remote="ABS.Z",*,uid=None,
              suppress_uid="",**settings):
    design=doc.design
    p=design[doc.target]
    if suppress_uid:
        previous=index(p["mates"]).get(suppress_uid)
        if not previous or previous["moving"]!=moving or suppress_uid==uid or previous.get("suppressed"):
            raise ValueError("Select an active conflicting relation on the moving component")
        previous["suppressed"]=True
    m=mate(kind,moving,reference,local,remote,**settings)
    if uid:
        m["id"]=uid
        refs=index(p["mates"])
        if uid not in refs:
            raise ValueError("Choose an existing relation")
        existing=refs[uid]
        arrange_mate(doc,m,existing)
        if kind=="Cylindrical" or existing["kind"]=="Cylindrical":
            from .constraints.cylindrical import FIELDS
            # An unchecked coordinate becomes free. Never leave the previous
            # driver or a limit behind when changing relation type.
            for field in (*FIELDS,"lock"):
                existing.pop(field,None)
        for field in ("local2","remote2","inferred","opposed","bond","about"):
            existing.pop(field,None)
        existing.update(m)
    else:
        arrange_mate(doc,m)
        p["mates"].append(m)
    return doc.plan_design(design,m["id"])


def fix(doc,cid,fixed=True):
    design=doc.design
    c=occurrence(doc,design,cid)
    if c.get("hand_driver"):
        raise ValueError("Edit the placement on the original side of this linked hand")
    c.update(fixed=bool(fixed),pose=pose(doc.active.poses[cid]))
    return doc.plan_design(design,cid)


def displacement(f,delta,angles,space=ABS,pivot=None):
    """Inputs are expressed in space. Rotation is about the specified parent-space point."""
    rel=relative(space,f)
    rotated=space.offset((0,0,0),angles)
    basis=compose(rotated,rel)
    point=add(f.o,space.vector(delta))
    if pivot is not None:
        point=add(add(pivot,rotated.vector(space.local_vector(sub(f.o,pivot)))),space.vector(delta))
    return Frame(point,basis.x,basis.y,basis.z)


def move(doc,cid,frame,*,duplicate=False,more=(),copy_mode="Free",copy_sets=True):
    if duplicate:
        from .kinematics.group_motion import duplicate as copy_group
        return copy_group(doc,cid,frame,more=more,mode=copy_mode,copy_sets=copy_sets)
    design=doc.design
    p=design[doc.target]
    result=cid
    initial=doc.active.poses[cid]
    asked={}
    for src in dict.fromkeys([cid,*more]):
        c=occurrence(doc,design,src)
        goal=frame if src==cid else compose(frame,relative(initial,doc.active.poses[src]))
        if c.get("mirror_rule"):
            raise ValueError("Edit Mirror Component or release the mirror placement of "+c["name"])
        if c.get("placement_rule"):
            raise ValueError("Edit the placement rule on "+c["name"])
        if c.get("fixed"):
            raise ValueError(c["name"]+" is fixed. Unfix before moving.")
        c["pose"]=pose(goal)
        asked[src]=goal
    plan=doc.plan_design(design,result)
    for src,goal in asked.items():
        actual=plan.model.parts[doc.target].poses[src]
        if any(dist(a,b)>1e-7 for a,b in zip(pose(actual),pose(goal))):
            for r in p.get("patterns", []):
                if src in r["members"] or (
                    src == r["seed"] and r.get("layout") == "Reference" and r["options"]["mount"]
                ):
                    raise ValueError("Motion blocked by " + r["name"] +
                                     ". Move the seed or reference component, or edit the pattern.")
            names=[m["name"] for m in p["mates"] if m["moving"]==src and not m.get("suppressed")]
            raise ValueError("Motion blocked by "+", ".join(names)+". Move along a free direction or suppress the relation.")
    return plan


def remap(obj,mapping):
    if isinstance(obj,str):
        uid,sep,sub=obj.partition(".")
        return mapping.get(uid,uid)+sep+sub
    if isinstance(obj,dict):
        return {mapping.get(k,k):remap(v,mapping) if k not in ("name","brep","attributes","material","materials") else v for k,v in obj.items()}
    if isinstance(obj,list):
        return [remap(v,mapping) for v in obj]
    return obj


def independent_parameters(doc,name,objects):
    """Detach only formulas reachable from the copied features, including dependencies."""
    params=doc.meta["parameters"]
    source=set(params)
    mapping={}
    prefix=re.sub(r"\W+","_",name.strip())
    if not prefix or not prefix[0].isalpha():
        prefix="Copy_"+prefix
    def replace_identifier(match):
        key=match.group()
        if key not in source:
            return key
        if key not in mapping:
            proposed=prefix+"_"+key
            n=2
            while proposed in params:
                proposed=prefix+str(n)+"_"+key
                n+=1
            mapping[key]=proposed
            kind,expr=params[key]
            params[proposed]=[kind,clone(expr)]
        return mapping[key]
    def clone(value):
        if isinstance(value,dict):
            if {"members","seed","retired"} <= value.keys():
                from .components.arrays import copy_formulas
                return copy_formulas(value,clone)
            return {k:(v if k in ("name","brep","attributes","material","materials","op","kind","type","style","mode","boolean","output","id","color") else clone(v))
                    for k,v in value.items()}
        if isinstance(value,list):
            return [clone(v) for v in value]
        if isinstance(value,str):
            return re.sub(r"\b[^\W\d]\w*\b",replace_identifier,value)
        return value
    return clone(objects),params


def make_unique(doc,cid,name):
    design=doc.design
    c=occurrence(doc,design,cid)
    if c.get("hand_driver"):
        raise ValueError("Make the member unique in the original assembly")
    original=design[c["definition"]]
    refs={rec["id"]:token(rec["id"][0]) for k in ("features","components","mates","groups") for rec in original[k]}
    refs.update({d:token("D") for d in original["datums"]})
    from .configuration import extra_ids
    refs.update(extra_ids(original))
    refs.update({r["id"]:token("A") for r in original.get("cuts",[])})
    refs.update({i["id"]:token("I") for i in original.get("interfaces",[])})
    refs.update({a["key"].partition(".")[0]:token("R") for a in original.get("hand_anchors",[])})
    new=remap(original,refs)
    new["name"]=name
    key=token("P")
    design[key]=new
    c["definition"]=key
    from .components.mirrors import rekey
    rekey(design,design[doc.target],cid,key,refs)
    if new.get("hand_source"):
        new["hand_source"]["series"]=key
        for member in new["components"]:
            if member.get("hand_driver"):
                member["hand_driver"]["definition"]=""
    if c.get("deformation"):
        c["deformation"]=remap(c["deformation"],refs)
    nodes=doc.nodes
    for d in original["datums"]:
        nodes[refs[d]]=remap(nodes[d],refs)
    for m in design[doc.target]["mates"]:
        for k in used_refs(m,cid):
            m[k]=remap(m[k],refs)
    detached,params=independent_parameters(doc,name,[new,{d:nodes[d] for d in new["datums"]}])
    design[key]=detached[0]
    from .components.arrays import rekey_target
    rekey_target(design,cid,refs)
    nodes.update(detached[1])
    return doc.plan_design(design,cid,nodes,params)


def replace(doc,cid,definition,mapping=None,*,parent=None,matching=False,shared=False,
            decisions=None,update_arrangements=False,disconnect=False,reference_set=None,
            keep_poses=False,candidate=None):
    """Stage a complete replacement, including explicit mate and display decisions."""
    from .components.replacement import apply_choices,assign,reference,moved
    data=doc
    if candidate is not None:
        candidate.check(doc,definition)
        data=candidate
    design=data.design
    parent=doc.work if parent is None else parent
    if parent not in doc.model.owners:
        raise ValueError("Select an active assembly")
    owner=doc.model.owners[parent]
    p=design[owner]
    ids=replacement_scope(p,cid,matching)
    if not shared and len(doc.model.uses(owner))>1:
        raise ValueError("Review all shared uses of this parent before replacement")
    if ids.intersection(doc.work.split("/")):
        raise ValueError("Make the parent the Work Part before replacing its active branch")
    if definition not in design:
        raise ValueError("Choose an existing definition")
    source=index(p["components"])[cid]["definition"]
    released=apply_choices(p,ids,dict(decisions or {}),
                           update_arrangements=update_arrangements,disconnect=disconnect)
    assign(data,design,owner,ids,source,definition,reference_set)
    mates=index(p["mates"])
    patterns=index(p.get("patterns",[]))
    choices=dict(mapping or {})
    nodes=data.nodes
    for k in (source,definition):
        nodes.update(data.model.parts[k].geometry_datums)
    for m,ref,key in replacement(data,cid,definition,parent=parent,matching=matching):
        if m["id"] in released:
            continue
        key=choices.pop((m["id"],ref),key)
        reference(nodes,data.model.parts[definition],m,ref,key)
        if ref=="seat":
            patterns[m["id"]]["options"]["local"]=key
        elif ref=="station":
            feature,_,origin=key.partition(".")
            patterns[m["id"]]["options"].update(feature=feature,origin=origin)
        else:
            mates[m["id"]][ref]=key
    if choices:
        raise ValueError("Review the replacement references again")
    for c in p["components"]:
        if c["id"] in ids and not c.get("pattern"):
            if c.get("hand_driver"):
                raise ValueError("Replace the component in the original assembly of this linked hand")
            c["definition"]=definition
    change=(candidate.plan(doc,design,parent,cid) if candidate is not None else
            doc.plan_design(design,cid))
    if keep_poses:
        entries=index(p["components"])
        changed=[entries[k]["name"] for k,_,_ in moved(doc,change,owner)]
        if changed:
            raise ValueError("Replacement moves "+", ".join(changed[:8])+
                ". Review the matched references or clear Keep current positions.")
    return change


def regroup(doc,ids,name,frame=ABS,*,arrangements=False,shared=False):
    design=doc.design
    p=design[doc.target]
    ids=set(ids)
    if not ids or not ids<=set(doc.active.poses):
        raise ValueError("Select active siblings in the work part")
    if len(doc.model.uses(doc.target))>1 and not shared:
        raise ValueError("Review all shared uses of this parent before grouping")
    from .configuration import regroup_patterns
    subassembly=part(name)
    ids=regroup_patterns(p,subassembly,ids,frame)
    for m in list(p["mates"]):
        if (m["moving"] in ids)!=(m["reference"] in ids):
            raise ValueError("Resolve the external constraint "+m["name"]+" before regrouping")
        if m["moving"] in ids:
            p["mates"].remove(m)
            subassembly["mates"].append(m)
    for c in list(p["components"]):
        if c["id"] in ids:
            if c.get("hand_driver") or c.get("placement_rule"):
                raise ValueError(c["name"] + " · Resolve the linked placement before grouping")
            c["pose"]=pose(relative(frame,doc.active.poses.get(c["id"]) or unpack(c["pose"])))
            p["components"].remove(c)
            subassembly["components"].append(c)
    pid=token("P")
    design[pid]=subassembly
    added=component(pid,name,frame)
    p["components"].append(added)
    from .components.structure import finish_group
    return finish_group(doc,design,subassembly,added,ids,frame,arrangements)

def reuse_constraints(doc,source,destination,overrides):
    """Recreate selected mates for another use. Allow explicit reference repair."""
    design=doc.design
    p=design[doc.target]
    a,b=occurrence(doc,design,source),occurrence(doc,design,destination)
    if source==destination or a["definition"]!=b["definition"]:
        raise ValueError("Choose a different occurrence of the same part")
    if not overrides:
        raise ValueError("Select at least one constraint to reuse")
    original=index(p["mates"])
    for key,settings in overrides.items():
        if key not in original or original[key]["moving"]!=source:
            raise ValueError("Choose a constraint on the source component")
        if set(settings)-{"reference","remote","remote2","reverse","about"}:
            raise ValueError("Use a valid reference mapping")
        if "about" in settings and (not original[key].get("about") or not settings["about"]):
            raise ValueError("Choose the reference axis for a signed angle")
        new=copy.deepcopy(original[key])
        new.update(id=token("M"),name=(b["name"]+" "+new["name"])[:100],moving=destination,suppressed=False)
        new.update(settings)
        if new["kind"]=="Auto Align":
            arrange_mate(doc,new)
        p["mates"].append(new)
    return doc.plan_design(design,destination)
