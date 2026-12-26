"""Exact Boolean partitions and persistent region witnesses in definition space."""

from dataclasses import dataclass
from math import isfinite

from FreeCAD import Vector
import Part

from core.cad_values import bounds, center_of_mass
from .sections import Inputs, TOL
from .surfaces import _checked, _sew


def operands(raw,shapes):
    targets = ([raw["target"]] if raw.get("target") else []) + list(raw.get("targets",[]))
    tools = ([raw["tool"]] if raw.get("tool") else []) + list(raw.get("tools",[]))
    mode = raw.get("boolean","Unite")
    if mode not in ("Unite","Subtract","Intersect"):
        raise ValueError("Choose a Boolean operation")
    if not targets and (mode!="Unite" or len(tools)<2):
        raise ValueError("Select a target body")
    if not tools:
        raise ValueError("Select a tool body")
    if mode=="Unite" and len(targets)>1:
        raise ValueError("Choose one target and put the other bodies in Tool")
    if mode=="Intersect" and len(tools)!=1:
        raise ValueError("Choose one tool for Intersect")
    ids = targets+tools
    if len(ids)!=len(set(ids)):
        raise ValueError("Select each body once, as a target or as a tool")
    if any(uid not in shapes or not shapes[uid].Faces for uid in ids):
        raise ValueError("Select existing solid or sheet bodies")
    for i,k in enumerate(targets):
        for other in targets[:i]:
            a,b = shapes[k],shapes[other]
            if a.distToShape(b)[0]<=TOL or (a.Solids and b.Solids and a.common(b).Solids):
                raise ValueError("Target bodies must be separate and must not touch")
    return mode,targets,tools


def _inside(shape):
    """Find a point strictly inside a cell. A centroid can lie in a hole."""
    center = center_of_mass(shape)
    if shape.isInside(center,TOL,False):
        return center
    size = bounds(shape).DiagonalLength
    for face in sorted(shape.Faces,key=lambda f:-f.Area):
        u0,u1,v0,v1 = face.ParameterRange
        for u,v in ((.5,.5),(.25,.25),(.25,.75),(.75,.25),(.75,.75),(.1,.5),(.5,.1)):
            uv = u0+(u1-u0)*u,v0+(v1-v0)*v
            p = face.valueAt(*uv)
            if not face.isInside(p,TOL,True):
                continue
            normal = face.normalAt(*uv)
            for fraction in (.05,.01,.001,.0001,.00001,.000001):
                q = p-normal*max(4*TOL,size*fraction)
                if shape.isInside(q,TOL,False):
                    return q
    raise ValueError("The selected region is too narrow for a stable selection")


@dataclass(frozen=True)
class Region:
    solid: object
    members: tuple
    role: str

    def witness(self):
        return {"members": list(self.members), "point_mm": list(_inside(self.solid))}


def _partition(ids,shapes):
    if any(not shapes[uid].Solids for uid in ids):
        raise ValueError("Select solid bodies to define regions")
    united,groups = shapes[ids[0]].generalFuse([shapes[k] for k in ids[1:]])
    # Nested compounds produce a group of children, possibly still wrapped.
    groups = [[s for item in group for s in item.Solids] for group in groups]
    for solid in united.Solids:
        members = tuple(sorted(uid for uid,group in zip(ids,groups)
                               if any(solid.isSame(s) for s in group)))
        if not members:
            raise ValueError("A region could not be traced to its source. Change the inputs.")
        yield solid,members


def partition(raw,shapes):
    mode,targets,tools = operands(raw,shapes)
    if mode!="Unite":
        raise ValueError("Define Regions is available for Unite")
    regions = []
    for solid,members in _partition(targets+tools,shapes):
        a,b = bool(set(targets).intersection(members)),bool(set(tools).intersection(members))
        role = "Shared" if a and b else "Target" if a else "Tool"
        regions.append(Region(solid,members,role))
    if not regions:
        raise ValueError("Choose solid bodies with a nonzero volume")
    return sorted(regions,key=lambda r:(("Target","Shared","Tool").index(r.role),
                                       tuple(center_of_mass(r.solid))))


def resolve(regions,refs):
    chosen = set()
    for ref in refs:
        if not isinstance(ref,dict) or not isinstance(ref.get("members"),list):
            raise ValueError("Reselect the Boolean region")
        coords = ref.get("point_mm")
        if not isinstance(coords,(list,tuple)) or len(coords)!=3 or not all(isfinite(x) for x in coords):
            raise ValueError("Invalid region witness")
        p = Vector(*coords)
        hits = [i for i,r in enumerate(regions) if r.members==tuple(ref["members"])
                and r.solid.isInside(p,TOL,False)]
        if len(hits)!=1 or hits[0] in chosen:
            raise ValueError("A selected region changed or disappeared. Reselect the affected region.")
        chosen.add(hits[0])
    return chosen


def retained(regions,raw,chosen):
    for i,r in enumerate(regions):
        key = r.role.lower()+"_mode" if raw.get("separate_regions") else "region_mode"
        mode = raw.get(key,"Remove")
        if mode not in ("Keep","Remove"):
            raise ValueError("Choose Keep or Remove for the selected regions")
        if (i in chosen)==(mode=="Keep"):
            yield i


def _join(parts,label):
    from .kernel import _solid
    if not parts:
        raise ValueError("No solid remains. Choose at least one region to keep.")
    out = parts[0] if len(parts)==1 else parts[0].fuse(tuple(parts[1:]))
    result = _solid(out.removeSplitter(),label)
    result.check(True)
    return result


def _slice(body,sheet,reverse):
    """Keep the side opposed to the oriented tool normal, or reverse it."""
    parts,groups = body.generalFuse([sheet])
    if len(parts.Solids)<=len(body.Solids):
        raise ValueError("The sheet must pass completely through the target")
    cuts = [f for fragment in groups[1] for f in fragment.Faces]
    keep = []
    for piece in parts.Solids:
        pairs = [(f,base) for f in piece.Faces for base in cuts if f.isSame(base)]
        if not pairs:
            keep.append(piece)
            continue
        votes = {f.Orientation==base.Orientation for f,base in pairs}
        if len(votes)!=1:
            raise ValueError("Select a sheet with consistent normals across the cut")
        if votes.pop()!=reverse:
            keep.append(piece)
    return _join(keep,"Sheet subtraction")


def build(raw,q,shapes):
    mode,targets,tools = operands(raw,shapes)
    ids = targets+tools
    if raw.get("convert_sew"):
        if any(shapes[k].Solids for k in ids):
            raise ValueError("For Convert to Sew, select the replacement sheet bodies")
        return _sew([face for k in ids for face in shapes[k].Faces],
                    tolerance=Inputs(raw,q).positive("tolerance"))
    if raw.get("define_regions"):
        regions = partition(raw,shapes)
        picked = resolve(regions,raw.get("regions",[]))
        return _join([regions[i].solid for i in retained(regions,raw,picked)],mode)
    if mode=="Unite":
        if not all(shapes[k].Solids for k in ids):
            raise ValueError("Unite requires solids. Use Sew for sheet bodies.")
        result = _join([shapes[k] for k in ids],mode)
        if (not raw.get("separate_groups") and len(result.Solids)>=sum(len(shapes[k].Solids) for k in ids)):
            raise ValueError("Choose bodies that join or enable separate groups")
        return result
    if mode=="Intersect" and any(not shapes[k].Solids for k in targets):
        if any(shapes[k].Solids for k in targets):
            raise ValueError("Use all sheet targets or all solid targets")
        patches = [f for k in targets for f in shapes[k].common(shapes[tools[0]]).Faces]
        if not patches:
            raise ValueError("The tool does not overlap an area of the target sheet")
        return _checked(Part.makeCompound(patches) if len(patches)>1 else patches[0])
    if not all(shapes[k].Solids for k in targets):
        raise ValueError("Select solid target bodies")
    sheets = [k for k in tools if not shapes[k].Solids]
    if sheets:
        if mode!="Subtract":
            raise ValueError("A solid target needs a solid intersection tool")
        work = []
        for k in targets:
            body = shapes[k]
            for uid in tools:
                if uid in sheets:
                    body = _slice(body,shapes[uid],bool(raw.get("reverse_cut")))
                else:
                    body = body.cut(shapes[uid])
            work.extend(body.Solids)
        return _join(work,mode)
    result = []
    overlap = False
    for solid,members in _partition(ids,shapes):
        if set(members).isdisjoint(targets):
            continue
        taken = not set(members).isdisjoint(tools)
        overlap |= taken
        if taken==(mode=="Intersect"):
            result.append(solid)
    if not overlap:
        raise ValueError("The tool bodies do not overlap a target volume")
    return _join(result,mode)
