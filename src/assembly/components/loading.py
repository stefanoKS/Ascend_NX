"""Session load state. Preserve a compact, exact local BRep for on-demand references."""
from collections.abc import Mapping
from copy import copy
from core.design import packed_shape,unpacked_shape


class PackedBodies(Mapping):
    """Drop OCCT shapes after their final displayed use. Exact reads fault in one body."""

    def __init__(self,shapes):
        self.payload={k:packed_shape(v) for k,v in shapes.items()}

    def __getitem__(self,key):
        return unpacked_shape(self.payload[key])

    def __contains__(self,key):
        return key in self.payload

    def __len__(self):
        return len(self.payload)

    def __iter__(self):
        return iter(self.payload)


def install(model,unloaded):
    """Prepare all transfers first so a failed pack or read cannot half-load a branch."""
    unloaded=frozenset(unloaded)
    changes=[]
    residency={}
    for path,owner in model.owners.items():
        for state in (model.parts[owner],model.at(path)):
            uses=residency.setdefault(id(state),(state,[]))[1]
            uses.append(path)
    for state,paths in residency.values():
        release=all(path in unloaded for path in paths)
        for key in ("shapes","decorations"):
            values=getattr(state,key)
            if not values or release==isinstance(values,PackedBodies):
                continue
            result=PackedBodies(values) if release else dict(values)
            changes.append((state,key,result))
    for state,key,value in changes:
        setattr(state,key,value)
    model.unloaded=unloaded


def inherit(model,previous):
    if previous and previous.unloaded:
        skipped={key for key in previous.unloaded if model.owners.get(key)==previous.owners[key]}
        for path in tuple(skipped):
            skipped.update(model.paths(path))
        install(model,skipped)
    return model


def planned(doc,paths,load):
    model=doc.model
    next_state=set(model.unloaded)
    for path in paths:
        if not path or path not in model.owners:
            raise ValueError("Choose an active component from Assembly Navigator")
        branch=model.paths(path)
        if load:
            next_state.difference_update(branch)
            while path:
                path=path.rpartition("/")[0]
                next_state.discard(path)
        else:
            if doc.work in branch:
                raise ValueError("First make a part outside this branch the Work Part")
            next_state.update(branch)
    return frozenset(next_state)


def simulate(model,absence):
    result=copy(model)
    result.unloaded=absence
    return result


def linked_sources(doc):
    """Locate linked providers in their actual occurrence context, including embedded products."""
    design=doc.design
    model=doc.model
    seen=set()
    found=set()
    def upstream(path):
        if path in seen:
            return
        seen.add(path)
        owner=model.owners[path]
        for row in design[owner]["features"]:
            if row["op"] not in ("linked","linked_datum") or row.get("suppressed"):
                continue
            fields=row["args"]
            ctx=fields.get("context")
            source=fields["definition"]
            if ctx:
                origins=[]
                for base in model.uses(ctx["base"]):
                    destination="/".join(filter(None,(base,*ctx["destination"])))
                    if destination==path:
                        origins.append("/".join(filter(None,(base,*ctx["origin"]))))
                if not origins:
                    # The destination can itself be shared. Its link still points to
                    # the provider in the context of the original definition.
                    origins=["/".join(filter(None,(base,*ctx["origin"]))) for base in model.uses(ctx["base"])]
            else:
                origins=model.uses(source)
            for origin in origins:
                if model.owners.get(origin)!=source:
                    raise ValueError("A linked source is missing. Inspect Association Manager")
                if origin:
                    found.add(origin)
                upstream(origin)
    upstream(doc.work)
    return sorted(found)


def notice(model):
    if not model.unloaded:
        return ""
    return f"{len(model.unloaded)} unloaded · Whole-model checks resolve hidden geometry"
