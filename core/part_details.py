"""Typed expressions for the Part Navigator. Cell edits use the native transaction path."""

from copy import deepcopy
from dataclasses import dataclass

from .design import index
from .dimension_inputs import assign,datum_kind,dimension_kind
from .units import value_text


@dataclass(frozen=True)
class Detail:
    path: tuple
    label: str
    kind: str
    text: str
    result: str
    linked: str = ""


def _sketch(args):
    from sketching.declarations import dimension
    from sketching.geometry import ELEMENTS
    from .feature_inputs import SKETCH_OFFSETS,SKETCH_ROTATIONS
    for key in (*SKETCH_OFFSETS,*SKETCH_ROTATIONS):
        if key in args:
            yield (key,),key,dimension(key),args[key]
    for i,item in enumerate(args.get("dimensions",[])):
        if "value" in item and not item.get("reference"):
            key = item["type"]
            yield ("dimensions",i,"value"),f"D{i+1} {key}",dimension(key),item["value"]
    if args.get("constraints") or args.get("dimensions"):
        return
    for i,item in enumerate(args.get("elements",[])):
        name = item["type"]
        for key in ELEMENTS.get(name,{}):
            if key in item and key not in ("closed","points"):
                yield ("elements",i,key),f"{name} {i+1} {key}",dimension(key),item[key]


def _fields(op,args):
    if op=="sketch":
        yield from _sketch(args)
        return
    if op in ("block","cone","cylinder","sphere") and "method" not in args:
        from modeling.fields import DEFAULTS
        args = DEFAULTS[op] | args
    for key,val in args.items():
        kind = dimension_kind(op,key)
        if kind:
            yield (key,),key,kind,val


def _datums(node):
    from .options import fields,key
    for field in fields(node["kind"],node["mode"]):
        name = key(field)
        kind = datum_kind(field)
        value = node.get(name)
        if not kind or value is None:
            continue
        if isinstance(value,list):
            for i,v in enumerate(value):
                axis = "XYZ"[i] if i<3 else str(i+1)
                yield (name,i),name+" "+axis,kind,v
        else:
            yield (name,),name,kind,value


def details(doc,uid):
    nodes = doc.local_nodes
    if uid in nodes:
        items = _datums(nodes[uid])
    else:
        rec = index(doc.design[doc.target]["features"]).get(uid)
        if not rec or rec.get("suppressed"):
            return []
        items = _fields(rec["op"],rec["args"])
    table = []
    q = doc.result.quantities
    for path,label,kind,value in items:
        if type(value) not in (int,float,str) or value=="":
            continue
        try:
            dim = None if kind=="scalar" else kind
            measured = value_text((q.read(value,dim),dim),doc.units)
        except (ValueError,ArithmeticError,TypeError):
            continue
        name = value if isinstance(value,str) and value in q.parameters else ""
        formula = q.parameters[name][1] if name else value
        label = label.replace("_"," ")
        table.append(Detail(path,label[:1].upper()+label[1:],kind,str(formula),measured,name))
    return table


def edit_detail(doc,uid,entry,text):
    """Stage a single rebuilt feature or a named expression shared by its consumers."""
    text = text.strip()
    if not text:
        raise ValueError("Enter a value or expression")
    if entry not in details(doc,uid):
        raise ValueError("The selected value changed. Reselect the feature.")
    if entry.linked:
        if "=" in text:
            raise ValueError("Enter the formula for "+entry.linked+" or edit the link in the command")
        kind = doc.meta["parameters"][entry.linked][0]
        return doc.prepare_parameter(entry.linked,kind,text)
    params = doc.meta["parameters"]
    value = assign(params,text,entry.kind)
    key = entry.path[0]
    def update(obj):
        for name in entry.path[:-1]:
            obj = obj[name]
        obj[entry.path[-1]] = value
    if uid in doc.local_nodes:
        n = deepcopy(doc.local_nodes[uid])
        update(n)
        return doc.prepare(n["kind"],n["name"],uid,parameters=params,**{key:n[key]})
    rec = index(doc.design[doc.target]["features"])[uid]
    args = deepcopy(rec["args"])
    update(args)
    return doc.plan_feature(rec["op"],rec["name"],args,uid,parameters=params)


def dependencies(doc):
    """Direct feature support links, including datum frames with named child axes."""
    parents = {k:set(ids) for k,ids in doc.active.parents.items()}
    nodes = doc.local_nodes
    for uid,rec in nodes.items():
        roots = (v.partition(".")[0] for k,v in rec.items() if isinstance(v,str) and k!="name")
        parents[uid] = {k for k in roots if k in nodes and k!=uid}
    children = {}
    for child,ids in parents.items():
        for uid in ids:
            children.setdefault(uid,set()).add(child)
    return parents,children


def result_owners(doc):
    """Map consumed solid features to their surviving bodies for display-only actions."""
    from .history import consumed
    shapes = doc.active.shapes
    out = {k:{k} for k in doc.active.outputs}
    for rec in reversed(doc.design[doc.target]["features"]):
        k = rec["id"]
        if k not in out or k not in shapes or not shapes[k].Solids:
            continue
        for parent in consumed(rec["op"],rec["args"]):
            if parent in shapes and shapes[parent].Solids:
                out.setdefault(parent,set()).update(out[k])
    return out
