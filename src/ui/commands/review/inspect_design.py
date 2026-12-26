"""Nonmodal engineering reports, recomputed from exact BReps."""

from PySide6.QtWidgets import QDialog,QVBoxLayout,QTableWidget,QTableWidgetItem,QDialogButtonBox
from PySide6.QtCore import Qt
from core.inspect_design import bodies,quantities,interference,metrics
from core.units import UNITS
from ui.catalog import NAMES
from ui.editor import label


def report(doc,kind,uid=""):
    u=doc.units
    scale=UNITS[u][0]
    graph=doc.design
    if kind=="parts_list":
        counts=quantities(doc)
        return ["Definition","Type","Quantity"],[(r["name"],"Assembly" if r["components"] else "Part",r["quantity"]) for r in counts],f"{len(counts)} distinct component definitions"
    if kind=="clearance":
        rows=interference(doc)
        overlaps=[r for r in rows if r[2]=="Overlap"]
        return ["First","Second","Status","Overlap "+u+"³"],[(a,b,k,f"{v/scale**3:,.6g}") for a,b,k,g,v in rows],f"{len(overlaps)} overlaps   ·   {len(rows)-len(overlaps)} contacts"
    if kind=="freedom":
        rows=[]
        for path,c in doc.model.occurrences.items():
            cid=c["id"]
            pid=doc.model.owners[path.rpartition("/")[0]]
            state=doc.model.parts[pid]
            refs=[m["name"] for m in graph[pid]["mates"] if cid in (m["moving"],m["reference"]) and not m.get("suppressed")]
            rows.append((doc.model.label(path),state.freedom[cid],"Fixed" if c.get("fixed") else ", ".join(refs),", ".join(state.diagnostics[cid])))
        return ["Component","Free DOF","Active constraints","Notes"],rows,"Motion relative to each parent assembly"
    rows=[]
    volume=mass=0.0
    def fmt(v):
        return " × ".join(f"{x/scale:,.5g}" for x in v)
    for sid,title,shape,rec in bodies(doc):
        density=doc.result.quantities.read(rec.get("density",7.85),None)
        x=metrics(shape,density)
        volume+=x["volume"]
        mass+=x["mass"]
        rows.append((title,fmt(x["extents"]),f"{x['volume']/scale**3:,.6f}",f"{x['area']/scale**2:,.4f}",fmt(x["center"]),f"{x['mass']:,.5g}",f"{density:g}","Valid" if x["valid"] else "Check"))
    return ["Body","Size "+u,"Volume "+u+"³","Area "+u+"²","Centroid "+u,"Mass g","g/cm³","Status"],rows,f"Sum   {volume/scale**3:,.6f} {u}³    ·    {mass:,.4f} g    ·    Default density 7.85 g/cm³, editable in Properties"


def show_report(w,k,uid):
    headers,rows,summary=report(w.doc,k,uid)
    box=QDialog(w)
    box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    box.setWindowTitle(NAMES[k])
    form=QVBoxLayout(box)
    status=label(summary,"feedback")
    form.addWidget(status)
    table=QTableWidget(len(rows),len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    table.verticalHeader().hide()
    for i,r in enumerate(rows):
        for j,t in enumerate(r):
            table.setItem(i,j,QTableWidgetItem(str(t)))
    table.resizeColumnsToContents()
    table.horizontalHeader().setStretchLastSection(True)
    table.setAlternatingRowColors(True)
    form.addWidget(table,1)
    close=QDialogButtonBox(QDialogButtonBox.Close)
    close.rejected.connect(box.close)
    if k=="freedom":
        from ui.commands.assembly.constraint_browser import install_review_action
        install_review_action(w,box,status,table,close)
    form.addWidget(close)
    box.resize(min(w.width()-36,max(560,sum(table.columnWidth(j) for j in range(len(headers)))+88)),410)
    box.show()
    w.inspection=box
