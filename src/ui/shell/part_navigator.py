"""Visibility, timeline, direct dependencies and editable Details under the Part Navigator."""

from PySide6.QtCore import Qt,QSignalBlocker,QTimer,QEvent
from PySide6.QtGui import QColor,QIcon
from PySide6.QtWidgets import (QAbstractItemView,QHeaderView,QTableWidget,QTableWidgetItem,QStyledItemDelegate,
                               QToolButton,QWidget,QVBoxLayout)
from core.part_details import dependencies,details,edit_detail,result_owners
from ui.editor import label
from ui.style import icon


class _ValueEditor(QStyledItemDelegate):
    def eventFilter(self,editor,event):
        # The workspace also listens for Enter and Escape. While typing, Qt's
        # delegate owns those keys and can commit or cancel the cell itself.
        if event.type()==QEvent.ShortcutOverride and event.key() in (Qt.Key_Return,Qt.Key_Enter,Qt.Key_Escape):
            event.accept()
            return True
        return super().eventFilter(editor,event)


class PartNavigator(QWidget):
    def __init__(self,w):
        super().__init__()
        self.w = w
        self.rows = []
        self.stamp = None
        self.uid = ""
        self.parents,self.children,self.links = {},{},{}
        self.current = ""
        self._tinted = set()
        self._muted = set()
        self._busy = False
        tree = w.tree
        tree.setAccessibleName("Part Navigator")
        tree.setHeaderHidden(False)
        tree.setColumnCount(3)
        tree.setHeaderLabels(["Name","Show","Now"])
        tree.headerItem().setToolTip(0,"Red indicates a parent and blue a child of the selected feature")
        tree.headerItem().setToolTip(1,"Show or hide the associated object")
        tree.headerItem().setToolTip(2,"Current Feature · click a row to move through history")
        top = tree.header()
        top.setStretchLastSection(False)
        top.setSectionsMovable(False)
        top.setMinimumSectionSize(32)
        top.setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        for col in (1,2):
            top.setSectionResizeMode(col,QHeaderView.ResizeMode.Fixed)
            top.resizeSection(col,max(41,tree.fontMetrics().horizontalAdvance(tree.headerItem().text(col))+16))
            tree.headerItem().setTextAlignment(col,Qt.AlignCenter)
        tree.itemClicked.connect(self.click)
        tree.itemDoubleClicked.connect(lambda item,column:self.w.command("edit") if column==0 else None)
        self.open = QToolButton()
        self.open.setAccessibleName("Feature Details")
        self.open.setText("Details")
        self.open.setObjectName("featureDetails")
        self.open.setCheckable(True)
        self.open.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.open.setStyleSheet("QToolButton {border:0;background:#e9eff2;color:#23425d;"
                                "font-weight:600;text-align:left;padding:3px;}")
        self.open.toggled.connect(self.toggle)
        self.area = QWidget(self)
        box = QVBoxLayout(self.area)
        box.setContentsMargins(0,0,0,0)
        box.setSpacing(3)
        self.note = label("")
        self.note.setWordWrap(True)
        self.note.setMaximumHeight(49)
        self.table = grid = QTableWidget(0,2)
        grid.setItemDelegate(_ValueEditor(grid))
        grid.setAccessibleName("Editable feature values")
        grid.setHorizontalHeaderLabels(("Parameter","Value"))
        grid.verticalHeader().hide()
        grid.verticalHeader().setDefaultSectionSize(22)
        grid.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        grid.setMinimumWidth(80)
        grid.setFixedHeight(143)
        grid.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        grid.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked |
                             QAbstractItemView.EditTrigger.EditKeyPressed |
                             QAbstractItemView.EditTrigger.AnyKeyPressed)
        grid.itemChanged.connect(self.change)
        box.addWidget(self.note)
        box.addWidget(grid)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0,0,0,0)
        outer.setSpacing(2)
        outer.addWidget(self.open)
        outer.addWidget(self.area)
        self.toggle(False)

    def toggle(self,on):
        self.open.setArrowType(Qt.DownArrow if on else Qt.RightArrow)
        self.area.setVisible(on)
        if on and hasattr(self.w,"view"):
            self.fill(self.uid)
            QTimer.singleShot(0,self,self.reveal)

    def reveal(self):
        item = self.w.items.get(self.uid)
        if item:
            self.w.tree.scrollToItem(item)

    def reload(self):
        d = self.w.doc
        self.parents,self.children = dependencies(d)
        self.links = result_owners(d)
        self.history = [rec["id"] for rec in d.design[d.target]["features"]]
        self.current = ""
        self._tinted = set()
        self._muted = set()
        self.uid = ""
        self.stamp = None
        for key in self.history:
            if "before_rollback" in self.w.records[key]:
                break
            self.current = key
        for key in self.history:
            item = self.w.items[key]
            active = key==self.current
            item.setText(2,"▶" if active else "○")
            item.setForeground(2,QColor("#08725e" if active else "#8fa5af"))
            item.setTextAlignment(2,Qt.AlignCenter)
            item.setToolTip(2,"Current Feature" if active else "Make Current Feature")
        for uid,item in self.w.items.items():
            item.setTextAlignment(1,Qt.AlignCenter)
            if uid in self.history and self.w.records[uid].get("suppressed"):
                item.setToolTip(1,"Roll forward or unsuppress this feature first")
            else:
                item.setToolTip(1,"Show or hide "+self.w.title_for(uid))

    def muted(self,uid,off):
        item = self.w.items[uid]
        if off:
            self._muted.add(uid)
        else:
            self._muted.discard(uid)
        self.color(uid)
        available = not self.w.records.get(uid,{}).get("suppressed")
        if available and uid not in self.w.doc.model.annotations:
            item.setIcon(1,QIcon() if off else icon("visibility"))
            item.setText(1,"–" if off else "")
        else:
            item.setIcon(1,QIcon())
            item.setText(1,"")

    def color(self,uid):
        if uid not in self.w.items:
            return
        tint = ("#b13328" if uid in self.parents.get(self.uid,()) else
                "#075ec5" if uid in self.children.get(self.uid,()) else
                "#93a0ac" if uid in self._muted else "#23425d")
        self.w.items[uid].setForeground(0,QColor(tint))

    def focus(self):
        w = self.w
        raw = w.view.selected.partition(":")[0].partition(".")[0]
        uid = raw if raw in w.items else ""
        stamp = (w.doc.owner,w.doc.revision,w.doc.work,uid,w.editor is not None)
        if stamp==self.stamp:
            return
        self.stamp = stamp
        self.uid = uid
        hot = self.parents.get(uid,set()) | self.children.get(uid,set())
        for other in self._tinted | hot:
            self.color(other)
        self._tinted = hot
        owners = self.links.get(uid,set())-{uid}
        w.view.navigator_marks = () if w.editor else tuple((key,"picked",(),()) for key in owners)
        if self.open.isChecked():
            self.fill(uid)

    def fill(self,uid):
        w = self.w
        d = w.doc
        rows = details(d,uid) if uid and not w.editor else []
        uses = d.model.uses(d.target)
        title = w.title_for(uid) if uid else ""
        if w.editor:
            title = "Finish the active command to edit values"
        elif not rows:
            title = "Select a feature with driving values"
        elif len(uses)>1:
            title += f"  ·  {len(uses)} shared uses"
        self.note.setText(title)
        self.note.setToolTip("\n".join(d.model.label(p) for p in uses))
        self.note.setStyleSheet("color:#19445b")
        self.table.setVisible(bool(rows))
        self.rows = rows
        with QSignalBlocker(self.table):
            self.table.clearContents()
            self.table.setRowCount(len(rows))
            for i,r in enumerate(rows):
                name = QTableWidgetItem(r.label+(" · "+r.linked if r.linked else ""))
                name.setFlags(name.flags() & ~Qt.ItemIsEditable)
                name.setToolTip(r.label+"  ·  "+r.result)
                val = QTableWidgetItem(r.text)
                val.setToolTip((f"Edit {r.linked} everywhere it is used" if r.linked
                                else "Enter a value, expression or Name = formula")+"\n"+r.result)
                if r.linked:
                    val.setForeground(QColor("#057868"))
                self.table.setItem(i,0,name)
                self.table.setItem(i,1,val)

    def change(self,item):
        if self._busy or self.w.doc.host is None or item.column()!=1 or item.row()>=len(self.rows):
            return
        w = self.w
        uid = self.uid
        entry = self.rows[item.row()]
        if entry.text==item.text():
            return
        if w.editor or self.stamp!=(w.doc.owner,w.doc.revision,w.doc.work,uid,False):
            self.fill(uid)
            return
        try:
            self._busy = True
            plan = edit_detail(w.doc,uid,entry,item.text())
            w.doc.commit(plan)
        except (ValueError,RuntimeError,ArithmeticError) as exc:
            with QSignalBlocker(self.table):
                item.setText(entry.text)
            self.note.setText(str(exc))
            self.note.setStyleSheet("color:#aa3715")
            w.prompt.setText(str(exc))
        else:
            w.view.selected = uid
            # Let Qt finish closing its cell editor before replacing any items.
            QTimer.singleShot(0,self,w.sync)
        finally:
            self._busy = False

    def click(self,item,column):
        uid = item.data(0,Qt.UserRole)
        w = self.w
        if not uid:
            return
        if column==0:
            w.select(uid)
        elif column==1:
            if not w.records.get(uid,{}).get("suppressed"):
                w.view.selected = uid
                w.visibility("toggle")
        elif column==2 and uid in self.history and uid!=self.current:
            if w.editor:
                w.prompt.setText("Finish the current command before changing model history")
                return
            from core.organize import rollback
            try:
                w.commit_change(rollback(w.doc,None if uid==self.history[-1] else uid))
                w.view.selected = uid
                w.select(uid)
            except (ValueError,RuntimeError) as exc:
                w.prompt.setText(str(exc))
