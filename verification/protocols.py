"""F014. Independently authored AP203 and AP242 inputs. No vendor runtime is needed.

Run with the block and assembly directories described in docs/EXCHANGE.md.
"""
import FreeCAD as App
from collections import Counter
from datetime import datetime,timezone
import json
import math
from pathlib import Path
import sys

import Part
from core.model import Document
from core.inspect_design import bodies
from core.guide import guide


def require(check,message):
    if not check:
        raise ValueError(message)


def block(path,units,expected,protocol):
    d,r=Document.from_step(path)
    try:
        actual=[s for _,_,s,_ in bodies(d)]
        require(len(actual)==1 and len(actual[0].Solids)==1,"Expected one solid")
        s=actual[0]
        box=s.optimalBoundingBox(False)
        spans=box.XLength,box.YLength,box.ZLength
        require(r["source_units"]==units and r["schema"]==protocol,"Wrong schema or source units")
        require(math.dist(expected,spans)<1.e-5 and abs(math.prod(expected)-s.Volume)<1.e-4,"Block dimensions changed")
        return dict(file=path.name,units=units,dimensions_mm=spans,volume_mm3=s.Volume)
    finally:
        d.close()


def assembly(path,protocol,design,units="mm"):
    d,r=Document.from_step(path)
    try:
        require(r["schema"]==protocol and r["source_units"]==units,"Wrong schema or source units")
        occ=d.model.occurrences
        groups=Counter(c["definition"] for c in occ.values())
        require(len(occ)==6 and len(d.model.parts)==6 and sorted(groups.values())==[1,1,1,1,2],"Structure or sharing changed")
        require(sum("/" in path for path in occ)==2,"Nested subassembly lost")
        solids=[s for _,_,s,_ in bodies(d)]
        require(len(solids)==5 and all(s.isValid() for s in solids),"Missing or invalid solids")
        total=sum(s.Volume for s in solids)
        differences=[]
        for _,name,shape,_ in bodies(design):
            target=min(solids,key=lambda s:math.dist(s.CenterOfMass,shape.CenterOfMass))
            gap=math.dist(target.CenterOfMass,shape.CenterOfMass)
            require(gap<1.e-5,"Body has moved")
            err=abs(target.cut(shape).Volume)+abs(shape.cut(target).Volume)
            require(err<1.e-4,"Geometry mismatch for "+name)
            differences.append(dict(source=name,center_error_mm=gap,symmetric_difference_mm3=err))
            solids.remove(target)
        return dict(file=path.name,definitions=len(d.model.parts),occurrences=len(occ),solids=5,
                    repeated_product_uses=max(groups.values()),volume_mm3=total,geometry=differences,transfer_notes=r["warnings"])
    finally:
        d.close()


def inspect(blocks,products):
    result=dict(date=datetime.now(timezone.utc).date().isoformat(),reference="NX 2406.1700",
        runtime=list(App.Version()[:4]),occt=Part.OCC_VERSION,
        input_scope="STEP 203 edition 2 and STEP 242 editions 1 and 2. Precise geometry only.",
        output_scope="AP214 mm",
        excluded=["PMI and validation metadata","constraints","feature history","color and label fidelity"],
        results=[])
    design=guide()
    try:
        for suffix,block_suffix,protocol in (("Ap203","203","AP203"),("Ap242","Precise-Ap242","AP242"),("Ap242ED2","Precise-Ap242ED2","AP242")):
            result["results"].append(dict(schema=protocol,
                metric=block(blocks/f"MmBlock-{block_suffix}.step","mm",(120,60,10),protocol),
                inch=block(blocks/f"InchBlock-{block_suffix}.step","in",(25.4,50.8,76.2),protocol),
                assembly=assembly(products/f"Guide-NX-Precise-{suffix}.step",protocol,design)))
    finally:
        design.close()
    return result


if __name__=="__main__":
    evidence=inspect(Path(sys.argv[1]),Path(sys.argv[2]))
    out=Path(__file__).resolve().parents[1]/"docs/evidence/nx2406-schemas.json"
    out.write_text(json.dumps(evidence,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print(f"Checked {3*len(evidence['results'])} inputs")
