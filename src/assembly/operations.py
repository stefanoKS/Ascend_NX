"""Occurrence-local promotion and assembly-level subtract features."""
from copy import deepcopy

from core.design import index,part,token,feature,valid_name
from core.frames import ABS
from core.rigid import pose
from .links import member_kind,context
from .constraints.relations import used_refs


def _member(doc,design,cid):
    parent=design[doc.target]
    c=index(parent["components"]).get(cid)
    if not c or cid not in doc.active.poses:
        raise ValueError("Select an active component of the work part")
    if c.get("pattern") or c.get("hand_driver") or any(r["seed"]==cid for r in parent.get("patterns",[])):
        raise ValueError("Select an occurrence independent of a pattern or linked placement")
    if design[c["definition"]]["components"]:
        raise ValueError("Make the parent of the desired leaf part the work part")
    return c


def _promote(doc,design,cid,name="",*,follow_output=True):
    c=_member(doc,design,cid)
    key=c["definition"]
    original=design[key]
    parent=design[doc.target]
    state=doc.model.parts[key]
    if original.get("promotion") and len(doc.model.uses(key))==1:
        return key,{fid:fid for fid in state.outputs}
    if not any(s in state.outputs and shape.Solids for s,shape in state.shapes.items()):
        raise ValueError(c["name"]+" needs a solid output")
    pid=token("P")
    design[pid]=p=part(valid_name(name or (original["name"]+" promoted")[:100]))
    for field in ("materials","attributes"):
        if field in original:
            p[field]=deepcopy(original[field])
    linked={}
    for fid,rec in state.outputs.items():
        r=feature("linked",rec["name"],dict(definition=key,feature=fid))
        for field in ("construction","hidden","material","density","color","attributes","layer"):
            if field in rec:
                r[field]=deepcopy(rec[field])
        p["features"].append(r)
        linked[fid]=r["id"]
    mapped={}
    for m in parent["mates"]:
        for ref in used_refs(m,cid):
            old=m[ref]
            if old.startswith("ABS"):
                continue
            if old not in mapped:
                kind=member_kind(doc,key,old)
                title=m["name"]+" support"
                landmark=feature("linked_datum",title[:100],dict(definition=key,feature=old,
                                  entry_kind=kind,transform=pose(ABS)))
                p["features"].append(landmark)
                mapped[old]=landmark["id"]
            m[ref]=mapped[old]
    p["promotion"]=dict(source=key,outputs=linked,anchors=mapped)
    # Store the original output identities even as downstream machining consumes
    # them. Older promotions retain their explicit feature binding on reopen.
    if follow_output:
        solids=[k for k in linked if state.shapes[k].Solids and not state.outputs[k].get("construction")]
        if solids:
            p["promotion"]["follow_outputs"]=solids
    c["definition"]=pid
    return pid,linked


def update_promotion(part,geometry,design):
    """Follow a unique sequence of consumed solid outputs, with no topology guesses."""
    from core.history import consumed

    rule=part["promotion"]
    ids=rule["follow_outputs"]
    source=rule.get("source")
    outputs=rule.get("outputs")
    if (not isinstance(ids,list) or any(not isinstance(k,str) for k in ids)
            or not isinstance(outputs,dict) or not set(ids)<=outputs.keys()
            or any(not isinstance(outputs[key],str) for key in ids)
            or len(ids)!=len(set(ids)) or len({outputs[key] for key in ids})!=len(ids)
            or not isinstance(source,str) or source not in design):
        raise ValueError(part["name"]+" · Invalid promotion references")
    master=geometry(source)
    records=index(part["features"])
    roots=set(ids)
    lineage={}
    for record in design[source]["features"]:
        fid=record["id"]
        if fid not in master.shapes:
            continue
        if fid in roots:
            lineage[fid]={fid}
            continue
        args=record["args"]
        parents=consumed(record["op"],args)
        # A solid used solely as a cutting tool is not the resulting workpiece.
        if isinstance(args.get("tool"),str):
            parents.discard(args["tool"])
        if isinstance(args.get("tools"),list):
            parents.difference_update(key for key in args["tools"] if isinstance(key,str))
        chain=set().union(*(lineage[key] for key in parents if key in lineage))
        if chain:
            lineage[fid]=chain
    candidates={k:[] for k in ids}
    for fid,record in master.outputs.items():
        if fid not in lineage or record.get("construction") or not master.shapes[fid].Solids:
            continue
        for root in lineage[fid]:
            candidates[root].append(fid)
    for root,results in candidates.items():
        dest=records.get(outputs[root])
        if not dest or dest["op"]!="linked" or dest["args"].get("definition")!=source:
            raise ValueError(part["name"]+" · Restore the promoted body reference")
        if (len(results)!=1 or len(lineage[results[0]])!=1 or
                len(master.shapes[results[0]].Solids)!=len(master.shapes[root].Solids)):
            raise ValueError(part["name"]+" · "+dest["name"]+
                " needs one unambiguous solid successor. Restore the original or revise the source operation.")
        dest["args"]["feature"]=results[0]


def promote(doc,cid,name="",*,follow_output=True):
    design=doc.design
    c=_member(doc,design,cid)
    before=c["definition"]
    pid,_=_promote(doc,design,cid,name,follow_output=follow_output)
    if before==pid:
        raise ValueError("This component already has a promoted body")
    return doc.plan_design(design,cid)


def restore(doc,cid):
    design=doc.design
    parent=design[doc.target]
    c=_member(doc,design,cid)
    pid=c["definition"]
    promotion=design[pid].get("promotion")
    if not promotion:
        raise ValueError("Choose a promoted component")
    if any(row["component"]==cid for record in parent.get("cuts",[]) for row in record["targets"]):
        raise ValueError("Remove the assembly cuts on this member first")
    mapping={v:k for k,v in promotion["anchors"].items()}
    for m in parent["mates"]:
        for key in used_refs(m,cid):
            m[key]=mapping.get(m[key],m[key])
    c["definition"]=promotion["source"]
    return doc.plan_design(design,cid)


def target_body(doc,cid,chosen):
    c=index(doc.design[doc.target]["components"])[cid]
    state=doc.model.parts[c["definition"]]
    options=[uid for uid,f in state.outputs.items() if state.shapes[uid].Solids and not f.get("construction")]
    if chosen in options:
        return chosen
    if not chosen and len(options)==1:
        return options[0]
    raise ValueError("Select one output body for "+c["name"])


def _validate_removed(doc,result,record):
    for row in record["targets"]:
        built=result.model.parts[row["part"]]
        if not record.get("suppressed"):
            original=built.shapes[row["body"]]
            cut=built.shapes[row["result"]]
            if original.Volume-cut.Volume<=1e-7:
                raise ValueError("The tool misses "+index(doc.design[doc.target]["components"])[row["component"]]["name"])


def cut(doc,name,tool,targets,*,construction=True,uid=None,follow_output=True):
    """Each member gets a private derived part. Unselected uses stay on the master."""
    design=doc.design
    parent=design[doc.target]
    if tool not in doc.active.shapes or not doc.active.shapes[tool].Solids:
        raise ValueError("Select a solid tool in the work part")
    if not targets:
        raise ValueError("Choose at least one target occurrence")
    name=valid_name(name.strip())
    records=parent.setdefault("cuts",[])
    if uid:
        record=index(records).get(uid)
        if not record:
            raise ValueError("Choose an assembly cut to edit")
        if set(targets)!={r["component"] for r in record["targets"]}:
            raise ValueError("Keep the original targets during a tool edit")
        if record["tool"]!=tool:
            _release_tool(parent,record)
        for row in record["targets"]:
            features=index(design[row["part"]]["features"])
            features[row["link"]]["args"]["feature"]=tool
            features[row["result"]]["name"]=name
        record.update(name=name,tool=tool,suppressed=False)
        _set_state(design,record,False)
    else:
        record=dict(id=token("A"),name=name,tool=tool,targets=[])
        records.append(record)
        for cid,chosen in targets.items():
            original=target_body(doc,cid,chosen)
            key,linked=_promote(doc,design,cid,follow_output=follow_output)
            body=linked[original]
            p=design[key]
            args=dict(definition=doc.target,feature=tool,context=context("",cid,doc.target))
            link=feature("linked",(name+" cutter")[:100],args,hidden=True,construction=True)
            result=feature("boolean",name,dict(target=body,tool=link["id"],boolean="Subtract"))
            src=index(p["features"])[body]
            for field in ("color","density","material","attributes","layer"):
                if field in src:
                    result[field]=deepcopy(src[field])
            p["features"].extend([link,result])
            record["targets"].append(dict(component=cid,part=key,body=body,link=link["id"],result=result["id"]))
    tool_rec=index(parent["features"])[tool]
    if construction:
        if "prior" not in record:
            record["prior"]={k:tool_rec.get(k) for k in ("hidden","construction")}
        tool_rec.update(hidden=True,construction=True)
    elif "prior" in record:
        _release_tool(parent,record)
    change=doc.plan_design(design,record["id"])
    _validate_removed(doc,change,record)
    return change


def _release_tool(p,cut):
    prior=cut.pop("prior",None)
    if not prior:
        return
    for other in p["cuts"]:
        if other is not cut and other["tool"]==cut["tool"] and "prior" in other:
            other["prior"]=prior
            return
    record=index(p["features"])[cut["tool"]]
    for key,value in prior.items():
        if value is None:
            record.pop(key,None)
        else:
            record[key]=value


def _set_state(design,record,suppressed):
    record["suppressed"]=bool(suppressed)
    for row in record["targets"]:
        members=index(design[row["part"]]["features"])
        for key in ("result","link"):
            members[row[key]]["suppressed"]=bool(suppressed)


def edit_cut(doc,uid,*,delete=False,suppressed=False):
    design=doc.design
    p=design[doc.target]
    record=index(p.get("cuts",[])).get(uid)
    if not record:
        raise ValueError("Select an assembly cut")
    if delete:
        for row in record["targets"]:
            features=design[row["part"]]["features"]
            for key in ("result","link"):
                features.remove(index(features)[row[key]])
        _release_tool(p,record)
        p["cuts"].remove(record)
    else:
        _set_state(design,record,suppressed)
    return doc.plan_design(design,"" if delete else uid)


def validate_cuts(design,model):
    for key,p in design.items():
        for cut in p.get("cuts",[]):
            valid_name(cut["name"])
            uses=index(p["components"])
            if not cut["targets"] or cut["tool"] not in index(p["features"]):
                raise ValueError(cut["name"]+" needs its assembly tool and at least one target")
            for row in cut["targets"]:
                if row["component"] not in uses or uses[row["component"]]["definition"]!=row["part"]:
                    raise ValueError("Remove or repair the assembly cut "+cut["name"]+" before changing its target")
                fs=index(design[row["part"]]["features"])
                if any(row[k] not in fs for k in ("result","link","body")):
                    raise ValueError(cut["name"]+" · Assembly cut history is incomplete")
                if any(bool(fs[row[k]].get("suppressed"))!=bool(cut.get("suppressed")) for k in ("result","link")):
                    raise ValueError("Change suppression in the parent assembly for "+cut["name"])
                if fs[row["link"]]["args"].get("feature")!=cut["tool"]:
                    raise ValueError("Repair the tool for "+cut["name"])
                if not cut.get("suppressed"):
                    built=model.parts[row["part"]]
                    before=built.shapes[row["body"]]
                    after=built.shapes[row["result"]]
                    if before.Volume-after.Volume<=1e-7:
                        raise ValueError(cut["name"]+" · Cutter misses "+uses[row["component"]]["name"])
