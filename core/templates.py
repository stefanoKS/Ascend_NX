"""Initial contents of native projects. Templates use the same document and feature graph."""

from .model import Document
from .organize import rename

TEMPLATES = ("Model","Assembly","Blank")


def new_project(template="Model",units="mm",name=""):
    if template not in TEMPLATES or units not in ("mm","in"):
        raise ValueError("Choose a template and a supported length unit")
    doc = Document(units)
    try:
        title = name.strip() or ("Assembly" if template=="Assembly" else "Untitled")
        if title!="Untitled":
            doc.commit(rename(doc,"",title))
        if template!="Blank":
            doc.add("csys","Datum CSYS",mode="offset",parent="ABS",
                    offset=[0,0,0],sequence="XYZ",angles=[0,0,0])
        doc.host.clearUndos()
        doc.saved = doc.state()
        return doc
    except Exception:
        doc.close()
        raise
