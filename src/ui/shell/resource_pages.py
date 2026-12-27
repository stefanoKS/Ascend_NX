"""Contextual, offline command guidance and local native-project history."""

from html import escape
import json
import os
from pathlib import Path

from PySide6.QtCore import QIODevice,QSaveFile,Qt
from PySide6.QtWidgets import (
    QFrame,QHBoxLayout,QLineEdit,QListWidget,QListWidgetItem,QTextBrowser,QVBoxLayout,
)
from core.features import reference_type
from core.frames import ABS
from core.locations import ROOT
from ui.editor import button,label
from ui.style import icon

# Original task guidance. Neither commands nor help depend on an NX installation.
STEPS = {
    "extrude": ("Choose a section or make one with Sketch Section.",
                "Use Region Boundary Curves to pick inside a closed area. Choose Add or Remove Region to change the set.",
                "Choose solid or sheet output, then choose a Boolean operation for a solid."),
    "revolve": ("Select a section and a rotation axis. A datum axis works as a persistent reference.",
                "Set the start and end angles. Drag the dial to change a numeric angle.",
                "Check the preview for overlap before you confirm."),
    "sketch": ("Select a plane or a flat face. Draw in the model view.",
               "Add geometric relations and driving dimensions. Check the remaining freedom.",
               "Finish Sketch returns to the calling command. Cancel discards this sketch edit."),
    "sweep": ("Pick a cross section, then a connected guide.",
              "Check the start and direction, offsets and output in the preview."),
    "swept": ("Select each section in order. Middle-click to record a set and again to advance.",
              "Choose one to three ordered guides. Inspect the section arrows and alignment.",
              "Set orientation, scale and output. Check the surface along the entire path."),
    "through_curves": ("Select successive sections in the order the surface should pass through them.",
                       "Check their directions and start points. Add end support where continuity is needed.",
                       "Set the body type and inspect the rebuilt shape before accepting."),
    "curve_mesh": ("Collect the primary strings, then the crossing strings.",
                   "Each crossing should meet every primary once. Order both sets consistently.",
                   "Check continuity at the outer boundaries and inspect the measured gaps."),
    "law_extension": ("Select edges on a sheet, or a free curve with a vector or face reference.",
                      "Set length and angle laws. Click a dimension in the view to move the grip.",
                      "Check direction, extension side and corners. Lock ends to match the end values."),
    "thicken": ("Select sheets or individual faces. Both offsets use the same original face normal.",
                "Enter different signed offsets or choose a total symmetric thickness.",
                "Set custom regions or openings before choosing the receiving body."),
    "extract_geometry": ("Choose the source and selection rule. Shift-click removes a selection.",
                         "For Region of Faces, select the starting face followed by stopping faces.",
                         "For Region Boundary Faces, pick a face, its curves and a point between them.",
                         "Use Show Result to check the extent. Keep Associative to follow later edits."),
    "boolean": ("Choose the operation, then its target and tools.",
                "For individual pieces, define regions and click away from their boundaries.",
                "Review the retained material and whether the input bodies should remain."),
    "fillet": ("Select edges or use a connected or tangent rule. Check the selected count.",
               "Enter the radius. Reduce it if the result crosses an adjacent face."),
    "hole": ("Select the target body and locate the center on the support.",
             "Check the opening, diameter, axis and end condition before accepting."),
    "mirror": ("Select a feature, body or geometry to reflect.",
               "Pick the mirror plane and check which side contains the copy.",
               "Review the receiving body and whether to keep the copy associated."),
    "pattern": ("Choose the seed features and layout. Set the direction or axis.",
                "Choose the count and spacing. Check exclusions and the number of results."),
    "plane": ("Choose a construction method. Pick its reference geometry in the view or navigator.",
              "For an offset, set the distance and normal. For a rotation, choose the reference and axis."),
    "axis": ("Choose the construction method. Select the requested points, axis or supporting faces.",
             "Check direction in the preview and reverse it when needed."),
    "csys": ("Select a construction method. Use the origin and direction inputs to position the frame.",
             "Check the X and Y directions. The Z direction completes the right-handed coordinate system."),
    "constraint": ("Select a constraint type and one reference on each component.",
                   "Review the alignment and remaining freedom before applying it."),
    "tool_ik": ("Select a moving link in a chain of driven joints. Check the fixed base.",
                "Set the tip target. Choose whether to constrain orientation and verify the tool offset.",
                "Review joint limits and residual errors. These calculations do not control hardware."),
    "import_step": ("Choose a local STEP file. Check the units, assembly structure and import report.",
                    "Save a native project for subsequent edits. STEP does not contain the original history."),
    "export_step": ("Check the displayed assembly and intended export scope.",
                    "Read the exchange report and retain the native project for history and constraints."),
}
STEPS["body_pattern"] = STEPS["geometry_pattern"] = STEPS["pattern"]


def _section(title,lines,ordered=False):
    if not lines:
        return ""
    tag = "ol" if ordered else "ul"
    return (f"<h3>{escape(title)}</h3><{tag}>"+
            "".join("<li>"+escape(line)+"</li>" for line in lines)+f"</{tag}>")


class Help(QFrame):
    def __init__(self,w):
        super().__init__()
        self.w = w
        self.setFixedWidth(285)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6,6,6,6)
        self.page = QTextBrowser()
        self.page.setOpenExternalLinks(False)
        self.page.setAccessibleName("Command Help")
        layout.addWidget(self.page,1)
        layout.addWidget(button("Current Command",lambda:w.resources.help_for()))

    def describe(self,key):
        from ui.window import NAMES
        from ui.task import _Section
        w = self.w
        self.key = key
        p = w.editor
        current = p and p.kind==key
        route = ["  ›  ".join(path) for path in w.paths.get(key,())]
        heading = NAMES.get(key,key.replace("_"," ").title() if key else "Working in Ascend NX")
        steps = STEPS.get(key,())
        groups,labels,choices = [],[],[]
        if current:
            groups = [control.text() for control in p.findChildren(_Section)]
            for field in getattr(p,"fields",{}).values():
                if not hasattr(field,"accessibleName") or field.isHidden():
                    continue
                name = field.accessibleName()
                if name and name not in labels:
                    labels.append(name)
                if name and hasattr(field,"itemText") and 1<field.count()<=12:
                    items = [field.itemText(i) for i in range(field.count())]
                    if all(len(s)<50 for s in items):
                        choices.append(name+" · "+" / ".join(items))
        note = ""
        if current:
            cue = w.prompt.text()
            if cue:
                note = "<p style='background:#fff1cb;color:#764611'>"+escape(cue)+"</p>"
        use = (
            "Ctrl+Space finds commands. Right-click a search result to recover a hidden tool.",
            "Pick in the view or navigator. Right-click geometry and use Select from List for overlapping objects.",
            "Shift-click removes a pick. F fits the model. F8 aligns to the nearest standard view.",
            "F3 hides the command. Ctrl+F3 returns it to the view.",
        )
        if current:
            use += ("Type a number, unit or expression into an editable dimension. Tab moves to the next value.",
                    "Apply keeps the command open. OK finishes the edit. Cancel discards only the pending change.")
        self.page.setHtml(
            "<style>body{color:#193745}h2{color:#00647c}h3{color:#145b73;font-size:14px;margin-bottom:4px}"
            "ol,ul{margin-left:6px}li{margin-bottom:7px}</style>"
            f"<h2>{escape(heading)}</h2>"+note+_section("On the ribbon",route)+
            _section("Steps",steps,True)+_section("Command groups",groups)+
            _section("Available choices",choices)+_section("Inputs",labels)+
            _section("Working in the view",use))
        self.page.verticalScrollBar().setValue(0)


class History(QFrame):
    """Only successful native File operations enter this user's profile."""
    def __init__(self,w):
        super().__init__()
        self.w = w
        self.setFixedWidth(255)
        base = os.environ.get("FREECAD_USER_HOME",ROOT/".runtime/profile")
        self.path = Path(base)/"recent-designs.json"
        self.entries = []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data,list):
                self.entries = [s for s in data if self.valid(s)][:15]
        except (OSError,ValueError):
            pass
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6,6,6,6)
        layout.addWidget(label("History","heading"))
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter recent designs")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.refresh)
        layout.addWidget(self.search)
        self.list = QListWidget()
        self.list.setAccessibleName("Recent native designs")
        self.list.itemActivated.connect(self.open)
        layout.addWidget(self.list,1)
        self.hint = label("Double-click a design to open it.")
        layout.addWidget(self.hint)
        self.clear = button("Clear History",lambda:self.write([]))
        layout.addWidget(self.clear)
        self.refresh()

    @staticmethod
    def valid(s):
        return (isinstance(s,str) and s.isprintable() and len(s)<32768 and
                Path(s).is_absolute() and Path(s).suffix.casefold()==".fcstd")

    def refresh(self,*_):
        self.list.clear()
        query = self.search.text().strip().casefold()
        for path in self.entries:
            if query not in path.casefold():
                continue
            item = QListWidgetItem(icon("open"),Path(path).stem+"\n"+str(Path(path).parent))
            item.setToolTip(path)
            item.setData(Qt.UserRole,path)
            self.list.addItem(item)
        self.clear.setEnabled(bool(self.entries))
        self.hint.setText("Double-click a design to open it." if self.entries else "Open or save a native design to list it here.")

    def write(self,entries):
        data = json.dumps(entries,ensure_ascii=False).encode("utf-8")
        f = QSaveFile(str(self.path))
        if not f.open(QIODevice.WriteOnly) or f.write(data)!=len(data) or not f.commit():
            self.w.prompt.setText("Could not update History in this profile.")
            return
        self.entries = entries
        self.refresh()

    def remember(self,path):
        path = str(Path(path).absolute())
        if self.valid(path):
            self.write([path]+[s for s in self.entries if s.casefold()!=path.casefold()][:14])

    def open(self,item):
        from core.model import Document
        w = self.w
        path = item.data(Qt.UserRole)
        if w.editor:
            self.hint.setText("Finish or cancel the active command first.")
            return
        if not Path(path).is_file():
            self.hint.setText("This file has moved or is unavailable.")
            return
        if w.allow_replace():
            try:
                doc = Document.open(path)
            except (ValueError,RuntimeError,OSError) as exc:
                self.hint.setText(str(exc))
                return
            w.replace(doc)
            self.remember(path)
            w.resources.show_page("part")


class Visibility(QFrame):
    """Show or hide types in the displayed assembly without touching the feature tree."""
    GROUPS = (("solids","Solid Bodies"),("sheets","Sheet Bodies"),("sketches","Sketches"),
              ("curves","Curves"),("points","Points"),("planes","Datum Planes"),
              ("axes","Datum Axes"),("triad","Datum CSYS"),("wcs","WCS"))
    SUPPORTS = ("planes","axes","triad")

    def __init__(self,w):
        super().__init__()
        from PySide6.QtWidgets import QGridLayout
        self.w = w
        self.setFixedWidth(251)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5,5,5,5)
        layout.addWidget(label("Show and Hide","heading"))
        self.grid = QGridLayout()
        self.grid.setSpacing(4)
        self.grid.setColumnStretch(0,1)
        self.buttons,self.counts = {},{}
        for j,txt in enumerate(("Type","In view","Show","Hide")):
            self.grid.addWidget(label(txt),0,j)
        for i,(key,title) in enumerate(self.GROUPS,1):
            self.grid.addWidget(label(title),i,0)
            self.counts[key] = label("")
            self.grid.addWidget(self.counts[key],i,1)
            for j,on in enumerate((True,False),2):
                btn = button("+" if on else "−",lambda checked=False,k=key,a=on:self.change(k,a))
                btn.setFixedWidth(32)
                txt = ("Show " if on else "Hide ")+title
                btn.setToolTip(txt)
                btn.setAccessibleName(txt)
                self.buttons[key,on] = btn
                self.grid.addWidget(btn,i,j)
        layout.addLayout(self.grid)
        for key,title in (("datums","Datums"),("all","All")):
            row = QHBoxLayout()
            for on in (True,False):
                b = button(("Show " if on else "Hide ")+title,
                           lambda checked=False,k=key,a=on:self.change(k,a))
                row.addWidget(b)
                self.buttons[key,on] = b
            layout.addLayout(row)
        self.note = label("The current view changes. Hidden layers, suppressed features and unloaded components stay out of the list.")
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        layout.addStretch()
        layout.addWidget(button("Refresh",self.refresh))

    def inventory(self):
        d,v = self.w.doc,self.w.view
        groups = {k:[] for k,_ in self.GROUPS}
        for item in d.model.scene(d.work):
            path,uid = item["path"],item["feature"]
            root = self.w.display_root
            if root and path!=root and not path.startswith(root+"/"):
                continue
            if set(item.get("layers",())) & v.hidden_layers:
                continue
            shape = item["shape"]
            if d.model.at(path).outputs.get(uid,{}).get("op")=="sketch":
                k = "sketches"
            elif shape.Solids:
                k = "solids"
            elif shape.Faces:
                k = "sheets"
            else:
                k = "curves" if shape.Edges else "points"
            groups[k].append((path+"@"+uid,item["id"]))
        return groups

    def refresh(self):
        groups = self.inventory()
        v = self.w.view
        for key,count in self.counts.items():
            if key in v.flags:
                state = v.flags[key] and (v.supports_visible or key == "wcs" and v.wcs != ABS)
                count.setText("On" if state else "Off")
                if not state and key in self.SUPPORTS and v.shown_datums:
                    kind = {"axes":"axis", "planes":"plane", "triad":"csys"}[key]
                    refs = [uid for uid in v.result.frames if reference_type(v.nodes,uid)==kind]
                    shown = sum(v.displayed(uid,kind,persistent=True) for uid in refs)
                    if shown:
                        count.setText(f"{shown}/{len(refs)}")
            else:
                items = groups[key]
                count.setText(f"{sum(uid in self.w.scene_ids for _,uid in items)}/{len(items)}")
                for on in (True,False):
                    self.buttons[key,on].setEnabled(bool(items))

    def change(self,key,on):
        v = self.w.view
        groups = self.inventory()
        keys = list(groups) if key=="all" else self.SUPPORTS if key=="datums" else [key]
        if key=="all" and on:
            v.hidden.clear()
            v.isolation = None
        for name in keys:
            if name in v.flags:
                v.flags[name] = on
                if name in self.SUPPORTS and on:
                    v.show_supports = True
                continue
            for stable,uid in groups[name]:
                if on:
                    v.hidden.discard(stable)
                    v.hidden.discard(uid)
                else:
                    v.hidden.add(stable)
        if key in ("datums","all"):
            v.show_supports = on
            if not on:
                v.shown_datums.clear()
        self.w.visibility("refresh")
        self.refresh()

