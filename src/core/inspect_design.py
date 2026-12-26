"""Exact physical properties and interference checks on unsuppressed occurrences."""

from collections import Counter
from itertools import combinations

from .cad_values import bounds, center_of_mass, pose as read_pose
from .model import placement


def quantities(doc):
    counts=Counter(owner for path,owner in doc.model.owners.items() if path)
    graph=doc.design
    return [dict(id=k,name=graph[k]["name"],quantity=n,
                 components=len(graph[k]["components"])) for k,n in counts.items()]


def bodies(doc):
    for item in doc.model.scene("",include_hidden=True):
        state=doc.model.at(item["path"])
        record=state.outputs[item["feature"]]
        shape=item["shape"]
        if record.get("construction") or not shape.Faces:
            continue
        world=shape.copy()
        world.Placement=placement(item["frame"]).multiply(read_pose(world))
        path=doc.model.label(item["path"])
        yield item["id"],path+" / "+record["name"],world,record


def metrics(shape,density=7.85):
    solids=shape.Solids
    volume=sum(s.Volume for s in solids)
    b=shape.optimalBoundingBox(False)
    if volume>1e-12:
        center=tuple(sum(s.Volume*tuple(center_of_mass(s))[i] for s in solids)/volume for i in range(3))
    else:
        center=tuple(center_of_mass(shape))
    return dict(volume=volume,area=shape.Area,length=shape.Length,center=center,mass=volume*density/1000,
                extents=(b.XLength,b.YLength,b.ZLength),solid_count=len(solids),faces=len(shape.Faces),
                valid=shape.isValid())


def interference(doc,clearance=0):
    results=[]
    import Part
    for (_,a,sa,_),(_,b,sb,_) in combinations(bodies(doc),2):
        if not sa.Solids or not sb.Solids:
            continue
        try:
            gap=sa.distToShape(sb)[0]
            # OCCT may measure a compound's inner boundary to another boundary
            # even when one entire solid lies inside the other.
            volume=0
            if gap<1e-7 or bounds(sa).intersect(bounds(sb)):
                common=sa.common(sb)
                if common.isNull() or not common.isValid():
                    raise ValueError("Failed to intersect "+a+" and "+b)
                volume=sum(s.Volume for s in common.Solids)
            if volume>1e-7:
                gap=0
            elif gap>max(clearance,1e-7):
                continue
            kind="Overlap" if volume>1e-7 else "Contact" if gap<1e-7 else "Clearance"
            results.append((a,b,kind,gap,volume))
        except Part.OCCError as exc:
            raise ValueError(f"Could not compare {a} and {b}") from exc
    return results
