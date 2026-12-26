"""Display a retained sketch without changing its consumers or product outputs."""

from PySide6.QtCore import QLineF, Qt
from PySide6.QtGui import QColor, QPen


def draw_section(view,item,pixels):
    """Use the same clipped segments for display, hover, highlights and picking."""
    _,colors,width = item.style(view.selected,view.hover,marks=getattr(view,"selection_marks",()))
    strokes = {}
    for (a,b),rgb in zip(item.mesh.segments,colors):
        x,y = pixels[a,:2]
        u,v = pixels[b,:2]
        strokes.setdefault(tuple(rgb),[]).append(QLineF(x,y,u,v))
    paint = view.p
    paint.save()
    paint.setOpacity(item.opacity)
    for rgb,lines in strokes.items():
        pen = QPen(QColor(*map(int,rgb)),width)
        pen.setCapStyle(Qt.RoundCap)
        paint.setPen(pen)
        paint.drawLines(lines)
    paint.restore()


def local_sketch(w,uid):
    record = w.records.get(uid,{})
    return record.get("op")=="sketch" and uid in w.doc.active.shapes


def displayed_record(model,path,uid):
    """Resolve hover and filter data in the occurrence's definition."""
    if path not in model.owners:
        return {}
    return (model.at(path).outputs.get(uid)
            or model.shown_sketches.get(model.owners[path],{}).get(uid,{}))


def blocked(w,uid):
    """A feature visibility change cannot override layers, isolation or the owner."""
    v,d = w.view,w.doc
    rec = w.records[uid]
    if "before_group_hide" in rec:
        return "Show the containing feature group first"
    if (v.isolation and v.isolation not in (uid,d.work)
            and not d.work.startswith(v.isolation+"/")
            and uid not in v.feature_groups.get(v.isolation,())):
        return "End isolation before showing this sketch"
    if rec.get("layer",1) in v.hidden_layers:
        return "Show the sketch layer first"
    parent = d.work
    while parent:
        component = d.model.occurrences[parent]
        if (parent in v.hidden or component.get("hidden")
                or component.get("layer",1) in v.hidden_layers):
            return "Show the parent component and its layer first"
        parent = parent.rpartition("/")[0]
    return ""


def hidden(w,uid):
    rec,v = w.records[uid],w.view
    return bool(rec.get("hidden") or rec.get("suppressed")
                or uid in w.doc.active.consumed and not rec.get("show_consumed")
                or uid in v.hidden or w.doc.work+"@"+uid in v.hidden or blocked(w,uid))


def sketch_parents(w,uid):
    """Direct, exact sketch references only. Never guess a parent by proximity."""
    return tuple(key for key in w.doc.active.parents.get(uid,()) if local_sketch(w,key))


def set_visibility(w,ids,show):
    """Batch one explicit navigator operation in a single native undo record."""
    if w.editor:
        w.prompt.setText("Finish the current command before changing sketch visibility")
        return False
    d = w.doc
    for uid in ids:
        reason = blocked(w,uid)
        if reason:
            w.prompt.setText(reason)
            return False
    design = d.design
    changed = False
    for rec in design[d.target]["features"]:
        uid = rec["id"]
        if uid not in ids:
            continue
        if show:
            rec.pop("hidden",None)
            if uid in d.active.consumed:
                rec["show_consumed"] = True
        elif uid in d.active.consumed:
            rec.pop("show_consumed",None)
        else:
            rec["hidden"] = True
        changed |= rec != w.records[uid]
    if changed:
        try:
            focus = w.view.selected.partition(":")[0]
            w.commit_change(d.plan_design(design,focus if focus in w.items else ids[0]))
        except (ValueError,RuntimeError) as exc:
            w.prompt.setText(str(exc))
            return False
    return True
