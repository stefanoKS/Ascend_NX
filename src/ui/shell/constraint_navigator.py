"""Inspect component relations in their owning assembly, without changing the work target."""

from collections import defaultdict

from PySide6.QtCore import Qt, QSignalBlocker, QPointF, QTimer
from PySide6.QtGui import QPen, QColor
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLineEdit, QVBoxLayout, QTreeWidget, QTreeWidgetItem, QMenu,
)

from assembly.constraints.constraint_refs import resolve
from assembly.constraints.constraint_review import Network, FILTERS, plan
from assembly.motion import display_frame
from core.rigid import compose, relative
from core.units import value_text
from ui.editor import button, combo, label
from ui.style import icon
from .navigator_options import NavigatorColumns, suppression_cell


GROUPS = (
    "Group by Constraints", "Group by Constraint Status", "Group by Inherited",
    "Group by Components", "Group by Component Status", "Group by Component Level",
)
COLUMNS = (
    ("Name",0,True), ("Status",82,True), ("Suppress",65,True),
    ("Type",80,False), ("Moving Component",125,False), ("Reference Component",131,False),
    ("Direction to Fixed",153,False), ("Loaded",69,False), ("Layer",52,False),
    ("Alerts",135,False), ("Value",91,False), ("Second Value",98,False),
    ("Driven",68,False), ("Lower Limit",94,False), ("Second Lower Limit",130,False),
    ("Upper Limit",94,False), ("Second Upper Limit",130,False), ("User Defined Name",136,False),
)
TITLES = tuple(name for name, *_ in COLUMNS)
STATUS_GROUPS = ("Error", "Warning", "Info", "OK")
STATUS = {
    "Inactive": "Warning", "Redundant": "Warning", "Suppressed": "Info",
}


def _members(row):
    return tuple(key for key in (row["moving"], row["reference"]) if key)


def _measurements(doc, graph, row):
    """Read the solved dimensions. A driver is an input, only a follower is driven."""
    kind = row["kind"]
    q = doc.result.quantities
    values = {}

    def read(column, fields, key, unit):
        if key not in fields:
            return
        try:
            values[column] = value_text((q.read(fields[key], unit), unit), doc.units)
        except (ValueError, ArithmeticError):
            # A suppressed relation may retain an expression that no longer resolves.
            pass

    if kind in ("Distance", "Angle"):
        read("Value", row, kind.lower(), "length" if kind=="Distance" else "angle")
    elif kind == "Cylindrical":
        second = False
        for coordinate, unit in (("distance", "length"), ("angle", "angle")):
            if not any(coordinate+suffix in row for suffix in ("", "_minimum", "_maximum")):
                continue
            prefix = "Second " if second else ""
            read(prefix+"Value", row, coordinate, unit)
            read(prefix+"Lower Limit", row, coordinate+"_minimum", unit)
            read(prefix+"Upper Limit", row, coordinate+"_maximum", unit)
            second = True
    elif kind in ("Hinge", "Slide") and row.get("motion"):
        drive = row["motion"]
        unit = "angle" if kind=="Hinge" else "length"
        motion = graph.built.motion_values
        if row["id"] in motion:
            values["Value"] = value_text((motion[row["id"]], unit), doc.units)
        if drive.get("source"):
            values["Driven"] = "Angle" if kind=="Hinge" else "Distance"
        read("Lower Limit", drive, "minimum", unit)
        read("Upper Limit", drive, "maximum", unit)
    return values


def _component_status(graph, cid, attached, unloaded):
    component = graph.cs[cid]
    if cid not in graph.built.poses:
        return "Suppressed Component"
    if unloaded:
        return "Unloaded Geometry"
    if component.get("fixed"):
        return "Fixed"
    if attached and all(row.get("suppressed") for row in attached):
        return "Constraints Suppressed"
    remaining = graph.built.freedom.get(cid)
    if remaining is None:
        return ""
    if remaining == 0:
        return "Fully Constrained"
    return "Unconstrained" if remaining==6 else "Partially Constrained"


def _direction(graph, row, cid):
    if not cid:
        return ""
    state = graph.status(row)
    if state in ("Suppressed", "Inactive"):
        return state
    other = row["reference"] if row["moving"]==cid else row["moving"]
    here, there = len(graph.path(cid)), len(graph.path(other))
    if not here and not there:
        return "No Fixed Geometry"
    if here == there:
        # Two equally short support paths give no unambiguous direction.
        return ""
    return "Toward Fixed Geometry" if here > there else "Away from Fixed Geometry"


def toggle_constraint(w, uid):
    """Use the same arrangement and driven-mate checks as Related Constraints."""
    record = w.records.get(uid,{})
    if "moving" not in record or w.editor:
        return
    try:
        target = "Active" if record.get("suppressed") else "Suppressed"
        change = plan(w.doc,{uid:{"state":target}})
        w.doc.commit(change)
        w.view.selected = uid
        w.sync()
    except (ValueError,RuntimeError,ArithmeticError) as exc:
        w.prompt.setText(str(exc)+" · Review in Related Constraints")


def references(doc, parent, mate):
    """Resolve both installed references in current view coordinates. Never infer a missing pick."""
    model = doc.model
    for field, tag in (("moving","local"),("reference","remote")):
        path = "/".join(filter(None,(parent,mate[field])))
        if path not in model.world or path in model.unloaded:
            continue
        geometry = model.at(path)
        transform = relative(model.world[doc.work],display_frame(model,doc.work,path))
        for key in (tag,tag+"2","about" if tag=="remote" else ""):
            if not mate.get(key):
                continue
            try:
                yield compose(transform,resolve(geometry,mate[key]))
            except (KeyError,ValueError):
                continue


class ConstraintNavigator(QFrame):
    def __init__(self,w):
        super().__init__()
        self.setObjectName("nav")
        self.w = w
        self.context = None
        self.component = ""
        self.rows = {}
        self.markers = {}
        self.selected = ""
        self.members = {}
        self.nodes = {}
        self.sorting = None
        mode = w.nav_settings.get("constraint_grouping", GROUPS[0])
        self.mode = mode if mode in GROUPS else GROUPS[0]
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4,4,4,6)
        layout.setSpacing(4)
        layout.addWidget(label("Constraint Navigator","heading"))
        self.subtitle = label("")
        layout.addWidget(self.subtitle)
        self.all = button("Show All Constraints",self.show_all)
        layout.addWidget(self.all)
        self.filter = combo([(s,s) for s in FILTERS if s!="Changed"])
        self.filter.setAccessibleName("Constraint Status")
        self.filter.currentIndexChanged.connect(self.reload)
        self.types = combo([("", "All Types")])
        self.types.setAccessibleName("Constraint Type")
        self.types.currentIndexChanged.connect(self.reload)
        filters = QHBoxLayout()
        for field in (self.filter,self.types):
            field.setMinimumWidth(0)
            filters.addWidget(field,1)
        layout.addLayout(filters)
        self.query = QLineEdit()
        self.query.setPlaceholderText("Filter constraints or components")
        self.query.setAccessibleName(self.query.placeholderText())
        self.query.setClearButtonEnabled(True)
        self.query.textChanged.connect(self.reload)
        layout.addWidget(self.query)
        tree = self.tree = QTreeWidget()
        tree.setAccessibleName("Constraint Navigator")
        tree.setIndentation(14)
        tree.setHorizontalScrollMode(tree.ScrollMode.ScrollPerPixel)
        self.columns = NavigatorColumns(w,tree,"constraint_columns",COLUMNS,self.options)
        self.language = w.tabs.language
        tree.model().headerDataChanged.connect(self.language_changed)
        tree.header().setSectionsClickable(True)
        tree.header().sectionClicked.connect(self.sort)
        tree.itemClicked.connect(self.click)
        tree.itemDoubleClicked.connect(self.double)
        tree.setContextMenuPolicy(Qt.CustomContextMenu)
        tree.customContextMenuRequested.connect(self.menu)
        layout.addWidget(tree,1)
        self.detail = label("")
        layout.addWidget(self.detail)
        self.make_work = button("Make Parent Work Part",self.use_parent)
        layout.addWidget(self.make_work)
        self.review = button("Related Constraints",lambda:self.action("related_constraints"))
        self.review.setIcon(icon("related_constraints"))
        layout.addWidget(self.review)
        self.create = button("Assembly Constraints",lambda:w.command("constraint"))
        self.create.setIcon(icon("constraint"))
        layout.addWidget(self.create)
        w.view.constraint_painter = self

    def show_component(self, path):
        self.component = path
        if not self.w.editor:
            self.w.select(path)
        with QSignalBlocker(self.filter), QSignalBlocker(self.types), QSignalBlocker(self.query):
            self.filter.setCurrentIndex(0)
            self.types.setCurrentIndex(0)
            self.query.clear()
        self.w.resources.show_page("constraints")

    def show_all(self):
        self.show_component("")

    def use_parent(self):
        path = self.component
        self.w.switch_work(self.parent_path)
        if self.w.doc.work==path.rpartition("/")[0]:
            self.show_component(path)

    def language_changed(self):
        # The shared appearance controller translates tree headers. Rebuild
        # enumerated cells after it finishes, preserving all document names.
        if self.language != self.w.tabs.language:
            self.language = self.w.tabs.language
            QTimer.singleShot(0,self,self.reload)

    def caption(self, value):
        if self.language == "ja":
            from .language import japanese
            return japanese(value)
        return value

    def cells(self, data):
        cells = [data.get(title,"") for title in TITLES]
        for column in ("Status", "Type", "Direction to Fixed", "Loaded", "Alerts", "Driven"):
            index = TITLES.index(column)
            cells[index] = self.caption(cells[index])
        return cells

    def options(self, menu):
        for mode in GROUPS:
            action = menu.addAction(mode)
            action.setCheckable(True)
            action.setChecked(self.mode == mode)
            action.triggered.connect(lambda checked=False, key=mode: self.group_by(key))
        menu.addSeparator()
        menu.addAction("Expand All", self.tree.expandAll)
        menu.addAction("Collapse All", self.tree.collapseAll)

    def group_by(self, mode):
        if mode not in GROUPS or mode==self.mode:
            return
        self.mode = mode
        self.w.nav_settings.put("constraint_grouping", mode)
        self.reload()

    def sort(self, column):
        if self.sorting == (column,True):
            self.sorting = None
        else:
            self.sorting = (column, self.sorting == (column,False))
        header = self.tree.header()
        if self.sorting:
            header.setSortIndicator(column,Qt.DescendingOrder if self.sorting[1] else Qt.AscendingOrder)
        header.setSortIndicatorShown(bool(self.sorting))
        self.reload()

    def ordered(self, keys, values, cid=""):
        if not self.sorting:
            return keys
        index, reverse = self.sorting
        title = TITLES[index]
        def key(uid):
            if title=="Direction to Fixed" and cid:
                return _direction(self.graph,self.graph.by_id[uid],cid)
            text = values[uid].get(title,"")
            if title in ("Layer", "Value", "Second Value") or title.endswith("Limit"):
                number, _, unit = text.partition(" ")
                return (unit, float(number)) if number else ("", 0.0)
            return text.casefold()
        return sorted(keys,key=key,reverse=reverse)

    def path(self, cid):
        return "/".join(filter(None,(self.parent_path,cid)))

    def component_data(self, cid, attached):
        unloaded = self.path(cid) in self.w.doc.model.unloaded
        state = _component_status(self.graph,cid,attached,unloaded)
        data = {"Name":self.names[cid], "Status":state,
                "Layer":str(self.graph.cs[cid].get("layer",1))}
        if unloaded:
            data["Alerts"] = "Unloaded Geometry"
        return data

    def relation_data(self, row, part):
        state = self.graph.status(row)
        moving = self.names[row["moving"]]
        reference = self.names[row["reference"]] if row["reference"] else part["name"]
        data = {"Name":row["name"], "Status":state, "Type":row["kind"],
                "Moving Component":moving, "Reference Component":reference,
                "Suppress":"Suppressed" if row.get("suppressed") else "Active"}
        if row["name"] != row["kind"]:
            data["User Defined Name"] = row["name"]
        if state in ("Inactive","Redundant"):
            data["Alerts"] = state
        model = self.w.doc.model
        paths = [self.path(cid) for cid in _members(row)]
        if any(path in model.unloaded for path in paths):
            data["Loaded"] = "No"
            data["Alerts"] = "Unloaded Geometry"
        elif all(path in model.world for path in paths):
            data["Loaded"] = "Yes"
        data.update(_measurements(self.w.doc,self.graph,row))
        return data

    def folder(self, key, count, tooltip=""):
        title = " = ".join(self.caption(word) for word in key.split(" = "))
        item = QTreeWidgetItem(self.tree,[f"{title} ({count})"])
        item.setIcon(0,icon("constraint"))
        item.setFirstColumnSpanned(True)
        item.setToolTip(0,tooltip or title)
        item.setFlags(item.flags() & ~Qt.ItemIsSelectable)
        self.nodes[("folder",key)] = item
        return item

    def add_component(self, parent, cid, primary=False):
        path = self.path(cid)
        data = self.component_values[cid]
        item = QTreeWidgetItem(parent,self.cells(data))
        item.setData(0,Qt.UserRole,path)
        item.setIcon(0,icon("add_component"))
        info = data["Name"]+" · "+self.caption(data["Status"])
        free = self.graph.built.freedom.get(cid)
        if free is not None:
            info += f"\n{free} DOF"
        item.setToolTip(0,info)
        item.setToolTip(1,info)
        if primary:
            self.nodes[("member",path)] = item
            self.members[path] = item
        else:
            self.members.setdefault(path,item)
        return item

    def add_relation(self, parent, mid, cid=""):
        from ..parameters.relation_art import artwork
        row = self.graph.by_id[mid]
        data = self.relation_values[mid]
        cells = self.cells(data)
        cells[2] = ""  # Native suppression checkbox, never an editable text flag.
        cells[TITLES.index("Direction to Fixed")] = self.caption(_direction(self.graph,row,cid))
        item = QTreeWidgetItem(parent,cells)
        image = artwork(row["kind"],getattr(self.w.tabs,"dark",False))
        item.setIcon(0,image)
        item.setIcon(3,image)
        item.setData(0,Qt.UserRole,mid)
        moving, reference, state = data["Moving Component"],data["Reference Component"],data["Status"]
        info = f"{self.caption(row['kind'])} · {moving} ↔ {reference}\n{self.caption(state)}"
        item.setToolTip(0,info)
        item.setToolTip(1,self.caption(data.get("Alerts",state)))
        if self.local:
            suppression_cell(item,2,row)
        else:
            item.setToolTip(2,"Make the parent assembly the Work Part first")
        self.nodes[("mate",cid,mid)] = item
        self.rows.setdefault(mid,item)
        for member in self.ordered(_members(row),self.component_values):
            self.add_component(item,member)
        return item

    def build_tree(self, member):
        visible = self.relation_values
        ordered = self.ordered(visible,self.relation_values)
        if self.mode == GROUPS[0]:
            for mid in ordered:
                self.add_relation(self.tree,mid)
        elif self.mode == GROUPS[1]:
            buckets = defaultdict(list)
            for mid in ordered:
                data = visible[mid]
                status = STATUS.get(data["Status"], "OK")
                if status=="OK" and data.get("Loaded")=="No":
                    status = "Info"
                buckets[status].append(mid)
            for status in STATUS_GROUPS:
                mids = buckets[status]
                folder = self.folder("Status = "+status,len(mids))
                for mid in mids:
                    self.add_relation(folder,mid)
        elif self.mode == GROUPS[2]:
            # Ascend has no positioning overrides. A nested parent is a scope,
            # never evidence of an inherited assembly constraint.
            folder = self.folder("Work Part" if self.local else "Owning Assembly",len(ordered))
            for mid in ordered:
                self.add_relation(folder,mid)
        else:
            attached = defaultdict(list)
            for mid in ordered:
                for cid in _members(self.graph.by_id[mid]):
                    attached[cid].append(mid)
            members = [member] if member else self.component_values
            groups = defaultdict(list)
            for cid in self.ordered(members,self.component_values):
                values = self.component_values[cid]
                if not attached[cid] and (self.types.currentData() or self.filter.currentIndex()
                                          or not self.matches(values)):
                    continue
                key = ""
                if self.mode==GROUPS[4]:
                    key = "Status = "+values["Status"]
                elif self.mode==GROUPS[5]:
                    key = "Immediate Children"
                groups[key].append(cid)
            for key,components in groups.items():
                parent = self.folder(key,len(components)) if key else self.tree
                for cid in components:
                    item = self.add_component(parent,cid,True)
                    for mid in self.ordered(attached[cid],visible,cid):
                        self.add_relation(item,mid,cid)

    def matches(self, data):
        if not self.words:
            return True
        text = " ".join(data.values()).casefold()
        if self.language == "ja":
            text += " " + " ".join(self.cells(data)).casefold()
        return all(term in text for term in self.words)

    def reload(self):
        w,d = self.w,self.w.doc
        # A queued language refresh can arrive after the native document has
        # closed but before Qt destroys the resource pane.
        if d.host is None:
            return
        if self.context!=(d.owner,d.work):
            self.component = ""
            self.context = d.owner,d.work
        if self.component not in w.assembly_records:
            self.component = ""
        if self.component:
            self.parent_path,_,member = self.component.rpartition("/")
        else:
            self.parent_path,member = d.work,""
        owner = d.model.owners[self.parent_path]
        part = d.design[owner]
        self.names = w.occurrence_labels[owner]
        self.graph = Network(part,d.model.parts[owner])
        self.local = self.parent_path==d.work
        self.epoch = d.owner,d.work,d.revision
        self.make_work.setVisible(not self.local)
        self.review.setEnabled(self.local and not w.editor)
        self.create.setEnabled(self.local and not w.editor)
        kinds = sorted({row["kind"] for row in self.graph.mates})
        if kinds != [self.types.itemData(i) for i in range(1,self.types.count())]:
            with QSignalBlocker(self.types):
                previous = self.types.currentData()
                while self.types.count()>1:
                    self.types.removeItem(1)
                for kind in kinds:
                    self.types.addItem(kind,kind)
                self.types.setCurrentIndex(max(0,self.types.findData(previous)))
        wanted = self.types.currentData()
        self.words = self.query.text().casefold().split()
        self.all.setEnabled(bool(self.component or self.filter.currentIndex() or wanted or self.query.text()))
        self.relation_values = {}
        attached = defaultdict(list)
        for row in self.graph.mates:
            for cid in _members(row):
                attached[cid].append(row)
            if self.local and row["id"] in w.items:
                w.items[row["id"]].setText(6,self.graph.status(row))
        self.component_values = {cid:self.component_data(cid,attached[cid]) for cid in self.graph.cs}
        which = self.filter.currentData()
        for row in self.graph.rows(member,"Direct",which,{}):
            if wanted and row["kind"]!=wanted:
                continue
            data = self.relation_data(row,part)
            if which=="Driven" and not data.get("Driven"):
                continue
            if self.matches(data):
                self.relation_values[row["id"]] = data

        previous = {key:item.isExpanded() for key,item in self.nodes.items()}
        self.rows, self.members, self.nodes, self.markers = {}, {}, {}, {}
        self.tree.clear()
        self.build_tree(member)
        for key,item in self.nodes.items():
            item.setExpanded(previous.get(key,key[0]=="folder" or bool(self.words)))
        scope = self.names[member] if member else part["name"]
        suffix = "件の拘束" if self.language=="ja" else " constraints"
        self.subtitle.setText(f"{scope}   ·   {len(self.rows)} / {len(part['mates'])}{suffix}")
        self.subtitle.setToolTip(self.caption(self.mode))
        self.focus(w.view.selected)
        w.view.update()

    def focus(self, uid):
        self.selected = uid if uid in self.rows else ""
        self.locate()
        item = self.rows.get(self.selected)
        # A mate can occur under both participants. Keep the branch the user
        # clicked, even when the other endpoint is listed first.
        current = self.tree.currentItem()
        if uid and current and current.data(0,Qt.UserRole)==uid:
            item = current
        elif uid in self.members and self.mode in GROUPS[3:]:
            item = self.members[uid]
        self.tree.setCurrentItem(item)
        if item:
            parent = item.parent()
            while parent:
                parent.setExpanded(True)
                parent = parent.parent()
            self.detail.setText(item.toolTip(0))
        elif self.rows or self.members:
            self.detail.setText("Select a constraint to locate its references.")
        else:
            self.detail.setText("No constraints match this selection.")

    def valid(self):
        d = self.w.doc
        if (d.owner,d.work,d.revision)!=self.epoch:
            self.w.prompt.setText("The assembly changed. Select a constraint again.")
            self.reload()
            return False
        return True

    def click(self,item,column):
        uid = item.data(0,Qt.UserRole)
        if not uid or not self.valid():
            return
        if uid in self.members:
            if not self.w.editor:
                self.w.select(uid)
                self.tree.setCurrentItem(item)
                self.focus(uid)
        elif self.local and column==2:
            self.action("suppress",uid)
        elif self.local:
            self.w.select(uid)
            self.focus(uid)
        else:
            self.focus(uid)
            self.w.view.update()

    def double(self,item,column):
        uid = item.data(0,Qt.UserRole)
        if not uid:
            item.setExpanded(not item.isExpanded())
        elif self.valid() and column!=2:
            if uid in self.members:
                self.w.switch_work(uid)
            else:
                self.action("edit",uid)

    def action(self,key,uid=""):
        w = self.w
        if not self.valid() or w.editor:
            return
        if not self.local:
            w.prompt.setText("Make the parent assembly the Work Part first")
            return
        uid = uid or self.selected or self.component
        w.select(uid)
        if key=="suppress":
            toggle_constraint(w,uid)
        else:
            w.command(key)

    def menu(self,pos):
        item = self.tree.itemAt(pos)
        if not item or not self.valid():
            return
        uid = item.data(0,Qt.UserRole)
        if not uid:
            return
        if self.local:
            if not self.w.editor:
                self.w.select(uid)
            self.w.context(self.tree.viewport().mapToGlobal(pos),graphics=False)
        else:
            menu = self.w.popup = QMenu(self)
            menu.addAction("Make Parent Work Part",self.use_parent)
            menu.popup(self.tree.viewport().mapToGlobal(pos))

    def showEvent(self,event):
        super().showEvent(event)
        self.locate()
        self.w.view.update()

    def locate(self):
        if self.w.editor or not self.rows:
            return
        d = self.w.doc
        if self.epoch!=(d.owner,d.work,d.revision):
            return
        for mid in ([self.selected] if self.selected else self.rows if self.isVisible() else ()):
            if mid not in self.markers:
                row = self.graph.by_id[mid]
                if self.graph.status(row) not in ("Suppressed","Inactive"):
                    self.markers[mid] = tuple(references(self.w.doc,self.parent_path,row))

    def hideEvent(self,event):
        super().hideEvent(event)
        self.w.view.update()

    def paint(self,view):
        w = self.w
        if w.editor or not self.markers:
            return
        if not self.isVisible() and not (self.local and self.selected==view.selected and self.selected):
            return
        if (w.doc.owner,w.doc.work,w.doc.revision)!=self.epoch:
            return
        painter = view.p
        painter.save()
        try:
            labels = {}
            for mid,frames in self.markers.items():
                if not frames or self.selected and mid!=self.selected:
                    continue
                points = [view.project(f.o) for f in frames]
                painter.setPen(QPen(QColor("#2b7092"),1.5,Qt.DashLine))
                for other in points[1:]:
                    painter.drawLine(points[0],other)
                painter.setBrush(Qt.NoBrush)
                for i,point in enumerate(points):
                    painter.setPen(QPen(QColor("#087d75" if not i else "#bb4e15"),2))
                    painter.drawEllipse(point,6+i*2,6+i*2)
                group = (round(points[0].x()/24),round(points[0].y()/20))
                idx = labels.get(group,0)
                labels[group] = idx+1
                title = self.graph.by_id[mid]["name"]
                pos = points[0]+QPointF(10,-8+idx*19)
                rect = painter.fontMetrics().boundingRect(title).adjusted(-3,-2,3,2)
                rect.translate(pos.toPoint())
                painter.fillRect(rect,QColor(240,249,252,235))
                painter.setPen(QColor("#123a55"))
                painter.drawText(pos,title)
        finally:
            painter.restore()
