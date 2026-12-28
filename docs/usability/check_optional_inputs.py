"""Probe conditional input dialogs after a matching check-picks run.

Launch from the project root with the pinned Python -IB, Qt offscreen and an
isolated FreeCAD profile. Pass startup.json output.json [optional command IDs].
An input's 'after' is the prefix length of the command's ordered 'steps'.
The recorded steps can include visits to earlier inputs. Test geometry separately.
"""
import FreeCAD  # Initialize pinned host before importing Qt.
import Part
from pathlib import Path
import argparse
import json
import sys

ROOT = next(folder for folder in (Path.cwd(), *Path(__file__).resolve().parents)
            if (folder / "verification" / "selection_checks.py").is_file())
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
from PySide6.QtCore import QCoreApplication, QEvent, qVersion
from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QLineEdit, QPushButton, QToolButton
from ui.task import _Section
from verification.selection_checks import _state, _step, FieldRow, SelectRow, ReferenceStep
from verification.base_trials import Window, fixture, close_window, flush
from verification.snapshot import fingerprint

HOLE = ("placement=Locations;placement=Feature;placement=Single;hole_direction=Along vector;"
        "hole_direction=Placement normal;advanced_hole=on;termination=Until selected;"
        "start_mode=Selected plane;style=Counterbore;head_limit=Until selected;series=Series")
PATTERN = ("orientation=CSYS to CSYS;spacing2=Pitch and Span;spacing=Points;"
           "boundary=Face;follow_face=on;projection=Vector;layout=Along Curve;layout=Reference")
SWEEP = ("boolean=Unite;placement=On guide;anchor=Datum;"
         "guide_spine=on;orientation_method=By vector direction;orientation_method=By face normals;"
         "orientation_method=By a point;orientation_method=By another curve;"
         "scaling_method=By a point;scaling_method=By another curve;orientation_method=Automatic;")
ARC = "method=Three points;method=Two tangents"
LOFT = "output=Solid;boolean=Unite;u_rebuild=Template;v_rebuild=Template"
EXTENT = "boolean=Unite;region=Datum point;start_limit=Until Selected;limit=Until Selected"
MODES = {
    "sketch": "origin_method=point",
    "threaded_hole":HOLE, "hole":HOLE, "extrude":"!Section Options;"+EXTENT+";limit=Until Next;vector_method=Two Points",
    "revolve":EXTENT, "block":"method=Diagonal points;boolean=Unite",
    **{k:"boolean=Unite" for k in ("sphere","cylinder","cone","tube","variational_sweep")},
    "boolean":"more_tools=on;boolean=Subtract;more_targets=on",
    "mirror":"method=Features;before_after=on;plane_method=Midplane;plane_method=Three points;"
             "plane_method=Point and normal;plane_method=Existing;method=Bodies;method=Geometry",
    **{k:PATTERN for k in ("pattern","body_pattern","geometry_pattern")},
    "draft":"target=Housing;reference=Stationary and Parting;reference=Edge;"
            "!Add stationary edge;@Housing:Edge2;reference=Parting Edge",
    "pocket":"pocket_type=Profile", "slot_cut":"slot_limit=To plane",
    "move_body":"!More objects;pivot=Point;method=Angle;method=Point to point;method=Align axes;"
                "method=CSYS to CSYS;method=Along curve",
    "extract_geometry":"extract=Region;extract=Edges;extract=Region boundary faces",
    "pull_face":"face_rule=Mirror;limit=Until Selected",
    "replace_blend":"inherit_radius=on",
    "linear_dimension":"orientation=Along axis", "angular_dimension":"angle_type=From reference",
    "radial_dimension":"face=Outer R6 at (43, 16, 9) mm;!Pick additional details", "replace_face":"replacement=Face",
    "copy_face":"face_rule=Mirror;motion=Along axis",
    "move_face":"face_rule=Mirror;motion=Along axis;motion=XYZ",
    "pattern_face":"count2=2;layout=Along Curve;layout=Mirror",
    **{k:"face_rule=Mirror" for k in ("offset_region","delete_face","resize_hole")},
    "resize_blend":"face_rule=Connected",
    "curve_line":"method=Along axis;method=Normal to plane;method=Common tangent;method=At angle;"
                 "end_limit=Until plane;start_limit=Until plane",
    "curve_arc":ARC, "curve_circle":ARC, "ellipse":"method=Axis points",
    "studio_spline":"start_condition=Direction;end_condition=Direction;start_condition=Tangent;end_condition=Tangent",
    "helix":"method=Spine",
    "point_set":"distribution=Projection points;distribution=UV grid;diagonal=on;distribution=Intersections;distribution=Plane crossings",
    "bridge":"start_type=Point;end_type=Point;shape_control=Through point;shape_control=Depth and skew",
    "divide_curve":"method=Points;method=Plane;method=Object",
    "sweep":"!Chain;!Chain;orientation=Fixed up;orientation=Spine;orientation=Transport;"+
            SWEEP.replace("anchor=Datum;", "anchor=Datum;section_alignment=Points;").rstrip(";"),
    "swept":"alignment=Fixed up;alignment=Spine;alignment=Transport;output=Solid;"+SWEEP+
            "+sections=Segment;+sections=Bore;section_alignment=Points",
    "through_curves":LOFT+";section_match=Angle;section_match=Spine curve;start_continuity=G1;flow=Vector",
    "curve_mesh":LOFT+";mesh_method=Fitted network",
    "thicken":"!Add selected reference;!Add chain;!Cancel chain;boolean=Unite",
    "law_extension":"length_law=By Law Curve;angle_law=By Law Curve;side=Asymmetric;"
                    "opposite_law=By Law Curve;reference=Faces;spine_method=Vector;spine_method=Curve",
    "trim_sheet":"projection=Along axis",
}


def available(w):
    return w is not None and w.isVisible() and w.isEnabled()


def caption(p, key, w):
    label = p.form.labelForField(w)
    title = label.text() if hasattr(label,"text") else ""
    if not title and isinstance(w, QCheckBox):
        title = w.text()
    return title.strip().rstrip(":") or key.replace("_"," ").capitalize()


def change(p, action):
    if action.startswith("@"):
        name, suffix = action[1:].split(":")
        assert p.fields["target"].currentText() == name, "Draft receiver changed"
        uid = p.value("target")
        if uid not in p.window.scene_ids or not p.window.scene_ids[uid].get("pickable", True):
            return
        p.window.selection.choose(uid+":"+suffix)
        return "Select "+name+" "+suffix
    if action.startswith("+"):
        key, title = action[1:].split("=",1)
        box = p.fields[key]
        index = box.menu.findText(title)
        if index < 0 or not available(box.menu) or box.menu.itemData(index) in box.value():
            return
        # Selecting an unused entry enables Add. The previously added item
        # correctly leaves its button disabled while it is still current.
        box.menu.setCurrentIndex(index)
        button = next((b for b in box.findChildren(QPushButton)
                       if available(b) and b.accessibleName() == "Add selected reference"), None)
        if not button:
            return
        button.click()
        return "Add "+title+" to "+key
    if action.startswith("!"):
        buttons = [b for typ in (QPushButton,QToolButton) for b in p.findChildren(typ)
                   if available(b) and (b.text() == action[1:] or b.accessibleName() == action[1:])
                   and not (b.isCheckable() and b.isChecked())]
        if buttons:
            b = buttons[0]
            name = b.accessibleName() or b.text()
            b.click()
            return "Click " + name
        return
    key, value = action.split("=", 1)
    # Placement choices exist only until OK. They are deliberately absent
    # from the feature parameters saved on Finish Sketch.
    w = p.setup.origin if p.kind == "sketch" and key == "origin_method" else p.fields.get(key)
    if not available(w):
        return
    title = caption(p,key,w)
    select = value
    if isinstance(w, QCheckBox):
        if w.isChecked() == (value == "on"):
            return
        w.click()
    elif isinstance(w, QComboBox):
        i = w.findData(value)
        if i < 0:
            i = w.findText(value)
        if i < 0 or w.currentIndex() == i or not w.model().item(i).isEnabled():
            return
        select = w.itemText(i)
        w.setCurrentIndex(i)
        w.activated.emit(i)
    elif isinstance(w, QLineEdit) and key == "count2":
        w.selectAll()
        w.insert(value)
        w.editingFinished.emit()
    else:
        return
    return title+" = "+select


def rule_titles(p, row, result):
    if not result["rules"]:
        return {}
    row.more.click()
    flush()
    dialog = row.options_dialog
    assert dialog and dialog.isVisible() and dialog.rule
    before = _state(p, row.key)
    try:
        titles = {dialog.rule.itemData(i): dialog.rule.itemText(i) for i in range(dialog.rule.count())}
        assert list(titles) == list(result["rules"]) and all(titles.values())
    finally:
        dialog.reject()
    flush()
    assert p.window.editor is p and _state(p,row.key)==before
    return titles


def run(startup, keys=None):
    source = fingerprint(ROOT)
    if source != startup["source_sha256"]:
        raise ValueError("Startup evidence does not match this checkout")
    hidden = {key:[r["input"] for r in rec["inputs"] if not r["opened"]]
              for key,rec in startup["commands"].items()}
    hidden = {key:ids for key,ids in hidden.items() if ids and (not keys or key in keys)}
    if not hidden or (keys and set(keys) != set(hidden)):
        raise ValueError("Choose commands with startup-hidden inputs")
    result = dict(source_sha256=source, startup=startup["summary"], freecad=FreeCAD.Version()[:4],
                  qt=qVersion(), occt=Part.OCC_VERSION, commands={}, subtypes={})
    app = QApplication.instance() or QApplication([])
    doc = fixture()
    window = Window(doc)
    window.resize(1480,860)
    window.show()
    window.view.fit()
    flush()
    before = doc.state(), doc.depth
    try:
        for key, ids in hidden.items():
            print("Checking",key,flush=True)
            window.select("")
            window.command(key)
            flush()
            p = window.editor
            assert p is not None and p.kind == key
            QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete)
            rows = [r for cls in (FieldRow,SelectRow,ReferenceStep) for r in p.findChildren(cls)]
            assert all(sum(r.key == item for r in rows) == 1 for item in ids)
            data = result["commands"][key] = dict(inputs=[], residual=ids.copy(), steps=[], actions=[])
            def collect():
                flush()
                assert window.editor is p and (doc.state(),doc.depth)==before, key
                for r in rows:
                    if r.key not in data["residual"] or not available(r.more):
                        continue
                    rec = _step(p,r,result["subtypes"])
                    if rec["opened"]:
                        rec.update(id=key+"."+r.key, after=len(data["steps"]),
                                   trigger=data["steps"][-1], titles=rule_titles(p,r,rec))
                        data["inputs"].append(rec)
                        data["residual"].remove(r.key)
            try:
                for fold in p.findChildren(_Section):
                    if available(fold) and not fold.isChecked():
                        fold.click()
                        data["steps"].append("Expand "+fold.text())
                        data["actions"].append("expand="+fold.text())
                        collect()
                for action in MODES[key].split(";"):
                    if not data["residual"]: break
                    done = change(p,action)
                    if not done:
                        continue
                    data["steps"].append(done)
                    data["actions"].append(action)
                    collect()
            finally:
                window.cancel()
                flush()
                assert not window.editor and (doc.state(),doc.depth)==before, key
                assert window.intent.isHidden() and window.intent.pointer.isHidden(), key
                data["cancelled"] = True
            print(len(data["inputs"]), "opened. Remaining", data["residual"], flush=True)
    finally:
        close_window(window)
    assert source == fingerprint(ROOT)
    opened = [r["id"] for c in result["commands"].values() for r in c["inputs"]]
    assert len(opened) == len(set(opened))
    total = sum(map(len,hidden.values()))
    result["remaining"] = [key+"."+step for key,c in result["commands"].items()
                           for step in c["residual"]]
    assert len(result["remaining"]) + len(opened) == total
    result["summary"] = dict(commands=len(hidden), conditional=total, opened=len(opened),
                             residual=total-len(opened), cancelled=len(result["commands"]))
    return result


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("startup",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("keys",nargs="*")
    options=parser.parse_args()
    if options.out.exists() or options.out.suffix.lower() != ".json":
        raise ValueError("Use a fresh JSON report path")
    report = run(json.loads(options.startup.read_text(encoding="utf-8")),options.keys)
    with options.out.open("x",encoding="utf-8",newline="\n") as stream:
        json.dump(report,stream,ensure_ascii=False,indent=2)
        stream.write("\n")
    print(report["summary"])
