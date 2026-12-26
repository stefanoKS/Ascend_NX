"""Placement by selected references and preservation of named mates."""
from math import dist
from core.design import index
from core.features import reference_type
from core.frames import ABS,Frame,add,sub,dot,mul,cross,ZERO
from core.rigid import relative,compose,pose
from core.topology import kind_of
from assembly.components.deform import component_state
from .constraint_refs import edge_kind, resolve


def category(nodes,key):
    if edge_kind(key):
        return "axis"
    return reference_type(nodes,key) or kind_of(key)


def in_parent(doc,cid,key):
    if not cid:
        return resolve(doc.active,key)
    cs=index(doc.design[doc.target]["components"])
    frame=resolve(component_state(doc.active,doc.model.parts,cs[cid]),key)
    return compose(doc.active.poses[cid],frame)


def match(doc,cid,local,destination,remote,*,point=False):
    """Map a local datum to the parent or another sibling, keeping pose rigid."""
    if not cid or cid not in doc.active.poses:
        raise ValueError("Choose a component to move")
    if cid==destination:
        raise ValueError("Choose a different destination")
    try:
        initial=doc.active.poses[cid]
        source=in_parent(doc,cid,local)
        target=in_parent(doc,destination,remote)
    except KeyError as exc:
        raise ValueError("Select an active source and destination reference") from exc
    if point:
        return Frame(add(initial.o,sub(target.o,source.o)),initial.x,initial.y,initial.z)
    return compose(target,relative(source,initial))


def arrange_mate(doc,m,old=None):
    """Freeze Bond's relative transformation at creation and remember Auto Align's sense."""
    origin=m["moving"]
    dest=m["reference"]
    kind=m["kind"]
    if kind not in ("Auto Align","Bond"):
        return
    if origin not in doc.active.poses or (dest and dest not in doc.active.poses):
        raise ValueError("Choose active components")
    if kind=="Bond":
        if old and old.get("kind")==kind and origin==old["moving"] and dest==old["reference"]:
            m["bond"]=old["bond"]
        else:
            m["bond"]=pose(relative(doc.active.poses[dest] if dest else ABS,doc.active.poses[origin]))
        m.update(local="ABS",remote="ABS",lock=False,reverse=False)
        return
    local,remote=m["local"],m["remote"]
    nodes=doc.nodes
    for state in doc.model.parts.values():
        nodes.update(state.geometry_datums)
    kind=category(nodes,local)
    if kind!=category(nodes,remote):
        raise ValueError("Auto Align needs two planes, two axes, two points or two coordinate systems")
    m["inferred"]={"plane":"Align","axis":"Coaxial","point":"Coincident","csys":"Rigid"}[kind]
    if old and all(m[k]==old[k] for k in ("kind","moving","reference","local","remote")):
        m["opposed"]=old.get("opposed",False)
    else:
        try:
            a,b=in_parent(doc,origin,local),in_parent(doc,dest,remote)
        except KeyError as exc:
            raise ValueError("Select two valid references for alignment") from exc
        m["opposed"]=bool(kind in ("plane","axis") and dot(a.z,b.z)<0)


def middle(a,b):
    if dist(cross(a.z,b.z),ZERO)>1e-7:
        raise ValueError("Choose two parallel boundaries for centering")
    distance=dot(sub(b.o,a.o),a.z)
    if abs(distance)<1e-8:
        raise ValueError("The two boundaries must be separated")
    return Frame(add(a.o,mul(a.z,distance/2)),a.x,a.y,a.z)


def used_refs(m,cid):
    if m["kind"]=="Bond":
        return []
    fields=[]
    for member,ref in (("moving","local"),("reference","remote")):
        if m[member]==cid:
            fields.append(ref)
            if m.get(ref+"2"):
                fields.append(ref+"2")
            if member=="reference" and m.get("about"):
                fields.append("about")
    return fields


def labels(doc,owner):
    p=doc.design[owner]
    keys={k:v["name"] for k,v in doc.nodes.items()}
    keys.update({k:v["name"] for k,v in doc.model.parts[owner].geometry_datums.items()})
    keys.update({r["id"]:r["name"] for r in p["features"]})
    return keys


def replacement_scope(p,cid,matching=False):
    """Include all generated descendants of every selected pattern seed."""
    source=index(p["components"]).get(cid)
    if not source:
        raise ValueError("Select an occurrence of the source assembly")
    if source.get("pattern"):
        raise ValueError("Pattern members share a definition. Select their seed for replacement")
    ids={cid}
    if matching:
        ids.update(c["id"] for c in p["components"] if c["definition"]==source["definition"])
    while True:
        before=len(ids)
        for r in p.get("patterns",[]):
            if r["seed"] in ids:
                ids.update(r["members"])
        if before==len(ids):
            return ids


def replacement(doc,cid,definition,*,parent=None,matching=False):
    """Map same-name datum and feature roles. Never guess across duplicate names."""
    p=doc.design[doc.model.owners[doc.work if parent is None else parent]]
    ids=replacement_scope(p,cid,matching)
    src=index(p["components"])[cid]["definition"]
    old=labels(doc,src)
    new=labels(doc,definition)
    target=doc.model.parts[definition]
    nodes=doc.nodes
    for owner in (src,definition):
        nodes.update(doc.model.parts[owner].geometry_datums)
    by_role={}
    for other in target.frames:
        peer,_,child=other.partition(".")
        if new.get(peer):
            by_role.setdefault((new[peer],child,category(nodes,other)),[]).append(other)
    def match_key(key):
        owner,_,sub=key.partition(".")
        if key in target.frames:
            return key
        candidates=by_role.get((old.get(owner),sub,category(nodes,key)),())
        return candidates[0] if len(candidates)==1 else ""
    for m in p["mates"]:
        for member in (m["moving"],m["reference"]):
            if member in ids:
                for ref in used_refs(m,member):
                    yield m,ref,match_key(m[ref])
    for r in p.get("patterns",[]):
        if r.get("layout")!="Reference":
            continue
        opts=r["options"]
        if r["seed"] in ids and opts["mount"]:
            yield dict(r,seat=opts["local"]),"seat",match_key(opts["local"])
        if len(opts["carrier"])==1 and opts["carrier"][0] in ids:
            key=opts["feature"]+"."+opts["origin"]
            yield dict(r,station=key),"station",match_key(key)
