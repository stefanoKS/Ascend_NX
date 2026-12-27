"""Visibility, timeline, direct dependencies and editable Details under the Part Navigator."""

from PySide6.QtCore import Qt,QSignalBlocker,QTimer,QEvent
from PySide6.QtGui import QColor,QIcon,QBrush
from PySide6.QtWidgets import (QAbstractItemView,QHeaderView,QTableWidget,QTableWidgetItem,QStyledItemDelegate,
                               QToolButton,QWidget,QVBoxLayout,QHBoxLayout,QSlider,QLabel,QTreeWidgetItem,
                               QStyle,QStyleOptionSlider)
from core.part_details import dependencies,details,edit_detail,result_owners
from ui.editor import label
from ui.style import icon
from ui.selection.selection_art import decorate_button
from .navigator_options import NavigatorColumns, suppression_cell


class HistorySlider(QSlider):
    """Jump to the clicked time stamp instead of paging by ten positions."""
    def __init__(self,timeline):
        super().__init__(Qt.Horizontal)
        self.timeline = timeline
        self.setTracking(False)
        self.offset = self.press_epoch = None

    def event(self,event):
        # Reserve Escape from the workspace's Cancel shortcut only while
        # scrubbing. A blocked press must still let Escape close the editor.
        if (event.type() in (QEvent.ShortcutOverride,QEvent.KeyPress)
                and event.key()==Qt.Key_Escape and self.isSliderDown()):
            if event.type()==QEvent.KeyPress:
                self.cancel_drag()
            event.accept()
            return True
        return super().event(event)

    def cancel_drag(self):
        if self.press_epoch is None:
            return
        self.press_epoch = self.offset = None
        # With tracking off, releasing a displaced thumb commits its value.
        self.setSliderPosition(self.value())
        self.setSliderDown(False)

    def focusOutEvent(self,event):
        self.cancel_drag()
        super().focusOutEvent(event)

    def position_at(self,x):
        option = QStyleOptionSlider()
        self.initStyleOption(option)
        style = self.style()
        groove = style.subControlRect(QStyle.CC_Slider,option,QStyle.SC_SliderGroove,self)
        thumb = style.subControlRect(QStyle.CC_Slider,option,QStyle.SC_SliderHandle,self)
        if self.offset is None:
            # Preserve the grip point on ordinary handle drags.
            self.offset = (x-thumb.center().x() if thumb.left()<=x<=thumb.right() else 0)
        pixel = x-self.offset-groove.left()-(thumb.width()-1)//2
        span = max(1,groove.width()-thumb.width())
        return QStyle.sliderValueFromPosition(
            self.minimum(),self.maximum(),pixel,span,option.upsideDown)

    def mousePressEvent(self,event):
        if event.button()!=Qt.LeftButton:
            return super().mousePressEvent(event)
        event.accept()
        self.press_epoch = self.timeline.press_context()
        if self.press_epoch is None:
            return
        self.setFocus(Qt.MouseFocusReason)
        self.offset = 0 if event.modifiers() & Qt.ControlModifier else None
        self.setSliderDown(True)
        self.setSliderPosition(self.position_at(event.position().toPoint().x()))

    def mouseMoveEvent(self,event):
        if self.offset is None:
            return super().mouseMoveEvent(event)
        self.setSliderPosition(self.position_at(event.position().toPoint().x()))
        event.accept()

    def mouseReleaseEvent(self,event):
        if event.button()!=Qt.LeftButton:
            return super().mouseReleaseEvent(event)
        event.accept()
        if self.press_epoch is None:
            return
        if self.press_epoch != self.timeline.press_context():
            self.cancel_drag()
            return
        self.setSliderPosition(self.position_at(event.position().toPoint().x()))
        self.offset = self.press_epoch = None
        self.setSliderDown(False)


class Timeline(QWidget):
    """Scrub a temporary position, then issue one undoable change on release."""
    def __init__(self, nav):
        super().__init__()
        self.nav = nav
        self.setAccessibleName("Feature Timeline")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(1)

        def step(key, title, callback):
            button = QToolButton()
            decorate_button(button,key,nav.w.tabs.dark)
            button.setToolTip(title)
            button.setAccessibleName(title)
            button.setFixedSize(24,22)
            epoch = None
            def remember_press():
                nonlocal epoch
                epoch = self.press_context()
            button.pressed.connect(remember_press)
            button.clicked.connect(lambda: self.on_release(epoch,callback))
            layout.addWidget(button)
            return button

        self.first = step("first_feature","First Feature",lambda: self.change(1))
        self.previous = step("previous_feature","Previous Feature",lambda: self.change(self.position-1))
        self.slider = HistorySlider(self)
        self.slider.setAccessibleName("Current Feature")
        self.slider.sliderMoved.connect(self.preview)
        self.slider.valueChanged.connect(self.change)
        self.slider.setMinimumWidth(34)
        layout.addWidget(self.slider,1)
        self.next = step("next_feature","Next Feature",lambda: self.change(self.position+1))
        self.end = step("last_feature","Roll Forward",lambda: self.change(len(nav.history)))
        self.counter = QLabel()
        self.counter.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.counter)

    def press_context(self):
        w = self.nav.w
        if w.editor:
            w.prompt.setText("Finish the current command before changing model history")
            return None
        return w.doc.owner,w.doc.revision,w.doc.work

    def on_release(self,epoch,callback):
        if epoch is not None and epoch==self.press_context():
            callback()

    def reload(self):
        nav = self.nav
        count = len(nav.history)
        self.position = nav.history.index(nav.current)+1 if nav.current else 0
        with QSignalBlocker(self.slider):
            self.slider.cancel_drag()
            self.slider.setRange(int(bool(count)),count)
            self.slider.setValue(self.position)
        self.first.setEnabled(self.position>1)
        self.previous.setEnabled(self.position>1)
        self.next.setEnabled(self.position<count)
        self.end.setEnabled(self.position<count)
        self.slider.setEnabled(count>1)
        self.preview(self.position)

    def preview(self, number):
        nav = self.nav
        self.counter.setText(f"{number}/{len(nav.history)}")
        name = nav.w.title_for(nav.history[number-1]) if number else "No modeling features"
        self.counter.setToolTip(name)
        self.slider.setToolTip(name)

    def change(self, position):
        if 1 <= position <= len(self.nav.history):
            self.nav.make_current(self.nav.history[position-1])
        self.reload()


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
        self.ordered = w.nav_settings.get("time_stamp_order",True)
        self.columns = NavigatorColumns(w,tree,"part_columns",(
            ("Name",0,True), ("Show",45,True), ("Now",40,True), ("Suppress",64,True),
            ("Time Stamp",98,False), ("Type",100,False), ("Status",112,False),
            ("Parents",110,False), ("Children",110,False),
        ),self.options)
        tree.headerItem().setToolTip(0,"Red indicates a parent and blue a child of the selected feature")
        tree.headerItem().setToolTip(1,"Show or hide the associated object")
        tree.headerItem().setToolTip(2,"Current Feature · click a row to move through history")
        tree.headerItem().setToolTip(3,"Suppress or resume a feature and review affected children")
        tree.headerItem().setToolTip(4,"Ctrl+click a time stamp to make that feature current")
        tree.itemClicked.connect(self.click)
        tree.itemDoubleClicked.connect(self.activate)
        self._history_cell = None
        tree.viewport().installEventFilter(self)
        self.timeline = Timeline(self)
        self.timeline.setVisible(w.nav_settings.get("timeline",True))
        self.open = QToolButton()
        self.open.setAccessibleName("Feature Details")
        self.open.setText("Details")
        self.open.setObjectName("featureDetails")
        self.open.setCheckable(True)
        self.open.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.open.setStyleSheet("QToolButton {border:0;font-weight:600;text-align:left;padding:3px;}")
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
        outer.addWidget(self.timeline)
        outer.addWidget(self.open)
        outer.addWidget(self.area)
        self.toggle(False)

    def eventFilter(self, obj, event):
        # Handle history controls before extended selection changes the edit
        # target. A Ctrl+click in the Name column still belongs to the tree.
        if event.type() in (QEvent.MouseButtonPress,QEvent.MouseButtonRelease) and event.button()==Qt.LeftButton:
            point = event.position().toPoint()
            column = self.w.tree.columnAt(point.x())
            item = self.w.tree.itemAt(point)
            uid = item.data(0,Qt.UserRole) if item else None
            if event.type()==QEvent.MouseButtonPress:
                self._history_cell = None
                if uid and (column==2 or column==4 and event.modifiers() & Qt.ControlModifier):
                    self._history_cell = (uid,column),self.timeline.press_context()
                    return True
            elif self._history_cell:
                pressed,epoch = self._history_cell
                self._history_cell = None
                if pressed==(uid,column):
                    self.timeline.on_release(epoch,lambda: self.make_current(uid))
                return True
        return super().eventFilter(obj,event)

    def options(self, menu):
        for text,checked,callback in (
            ("Time Stamp Order", self.ordered, self.order),
            ("Show Timeline", not self.timeline.isHidden(), self.show_timeline),
        ):
            action = menu.addAction(text)
            action.setCheckable(True)
            action.setChecked(checked)
            action.toggled.connect(callback)
        menu.addAction("Expand All", self.w.tree.expandAll)
        menu.addAction("Collapse All", self.w.tree.collapseAll)

    def order(self, on):
        self.ordered = on
        self.w.nav_settings.put("time_stamp_order",on)
        self.arrange()

    def show_timeline(self, on):
        self.timeline.setVisible(on)
        self.w.nav_settings.put("timeline",on)

    def activate(self,item,column):
        uid = item.data(0,Qt.UserRole)
        if column != 0:
            return
        if uid:
            self.w.activation(uid)
        elif item.childCount():
            item.setExpanded(not item.isExpanded())

    def arrange(self):
        """Switch between history and a result-oriented view without rebuilding the model."""
        tree = self.w.tree
        selected = tree.selectedItems()
        current = tree.currentItem()
        with QSignalBlocker(tree):
            for i in reversed(range(tree.topLevelItemCount())):
                item = tree.topLevelItem(i)
                if item.data(0,Qt.UserRole+1) == "result":
                    for child in item.takeChildren():
                        tree.addTopLevelItem(child)
                    tree.takeTopLevelItem(i)
            if self.ordered:
                for i,item in enumerate(self.original):
                    location = tree.indexOfTopLevelItem(item)
                    if location != i:
                        tree.insertTopLevelItem(i,tree.takeTopLevelItem(location))
            else:
                buckets = {}
                shapes = self.w.doc.active.shapes
                for key in self.history:
                    item = self.w.items[key]
                    if item.parent():
                        continue  # An explicit feature group takes precedence.
                    owners = self.links.get(key,set())
                    if len(owners)==1:
                        owner = next(iter(owners))
                        shape = shapes.get(owner)
                        if shape is not None and shape.Solids:
                            bucket = ("Body", owner)
                        elif shape is not None and shape.Faces:
                            bucket = ("Sheet", owner)
                        else:
                            bucket = ("Curves and Sketches", "")
                    elif self.w.records[key].get("suppressed"):
                        bucket = ("Inactive Features","")
                    elif owners:
                        bucket = ("Shared Features","")
                    else:
                        bucket = ("Other Features","")
                    buckets.setdefault(bucket,[]).append(item)
                for (label,key),members in buckets.items():
                    title = label+" · "+self.w.title_for(key) if key else label
                    group = QTreeWidgetItem(tree,[title])
                    group.setFlags(group.flags() & ~Qt.ItemIsSelectable)
                    group.setData(0,Qt.UserRole+1,"result")
                    for item in members:
                        group.addChild(tree.takeTopLevelItem(tree.indexOfTopLevelItem(item)))
                    group.setExpanded(True)
            if current:
                tree.setCurrentItem(current)
            for item in selected:
                item.setSelected(True)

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
        from ui.window import NAMES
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
        for number,key in enumerate(self.history,1):
            item = self.w.items[key]
            active = key==self.current
            item.setText(2,"▶" if active else "○")
            item.setForeground(2,QColor("#08725e" if active else "#8fa5af"))
            item.setTextAlignment(2,Qt.AlignCenter)
            item.setToolTip(2,"Current Feature" if active else "Make Current Feature")
            item.setText(4,str(number))
            item.setToolTip(4,"Ctrl+click to make this feature current")
            item.setTextAlignment(4,Qt.AlignCenter)
        for uid,item in self.w.items.items():
            rec = self.w.records.get(uid,{})
            if rec:
                state = suppression_cell(item,3,rec)
                operation = rec.get("op")
                if operation:
                    kind = NAMES.get(operation,operation.replace("_"," ").title())
                elif "moving" in rec:
                    kind = rec["kind"]
                elif "members" in rec:
                    kind = "Feature Group"
                else:
                    kind = "Assembly Cut"
                item.setText(5,kind)
                item.setText(6,state)
            for column,relations in ((7,self.parents),(8,self.children)):
                if uid in relations:
                    titles = ", ".join(sorted(self.w.title_for(key) for key in relations[uid]))
                    item.setText(column,titles)
                    item.setToolTip(column,titles)
            item.setTextAlignment(1,Qt.AlignCenter)
            if "moving" in rec:
                item.setToolTip(1,"Select the constraint to highlight its components")
            elif rec.get("suppressed"):
                item.setToolTip(1,"Roll forward or unsuppress this feature first")
            else:
                item.setToolTip(1,"Show or hide "+self.w.title_for(uid))
        self.original = [self.w.tree.topLevelItem(i) for i in range(self.w.tree.topLevelItemCount())]
        if not self.ordered:
            self.arrange()
        self.timeline.reload()

    def muted(self,uid,off):
        item = self.w.items[uid]
        rec = self.w.records.get(uid,{})
        if rec.get("op")=="sketch":
            from ui.viewport.section_display import hidden
            off = off or hidden(self.w,uid)
        if off:
            self._muted.add(uid)
        else:
            self._muted.discard(uid)
        self.color(uid)
        available = not rec.get("suppressed") and "moving" not in rec
        if available and uid not in self.w.doc.model.annotations:
            item.setIcon(1,QIcon() if off else icon("visibility"))
            item.setText(1,"–" if off else "")
        else:
            item.setIcon(1,QIcon())
            item.setText(1,"")

    def color(self,uid):
        if uid not in self.w.items:
            return
        dark = getattr(getattr(self.w,"appearance",None),"theme","light")=="dark"
        tint = (("#ff9b86" if dark else "#b13328") if uid in self.parents.get(self.uid,()) else
                ("#7ac7ff" if dark else "#075ec5") if uid in self.children.get(self.uid,()) else
                ("#a6b6c3" if dark else "#657987") if uid in self._muted else None)
        self.w.items[uid].setForeground(0,QBrush(QColor(tint)) if tint else QBrush())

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
        rec = w.records.get(uid,{})
        if "moving" in rec:
            paths = {"/".join(filter(None,(w.doc.work,rec[field]))) for field in ("moving","reference")}
            owners = {sid for sid,item in w.scene_ids.items() if any(
                item["path"]==path or path and item["path"].startswith(path+"/") for path in paths
            )}
        w.resources.constraints.focus(uid)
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
        self.note.setStyleSheet("")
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
        if column not in (1,2,3):
            w.select(uid)
        elif column==1:
            rec = w.records.get(uid,{})
            if not rec.get("suppressed") and "moving" not in rec:
                w.view.selected = uid
                single = rec.get("op")=="sketch" or uid in w.view.result.frames
                w.visibility("toggle",targets=(uid,) if single else None)
        elif column==2:
            self.make_current(uid)
        elif column==3 and uid in w.records:
            if not w.editor:
                w.select(uid)
                w.command("suppress")
            else:
                w.prompt.setText("Finish the current command before changing suppression")

    def make_current(self, uid):
        if uid not in self.history or uid==self.current:
            return
        w = self.w
        if w.editor:
            w.prompt.setText("Finish the current command before changing model history")
            return
        from core.organize import rollback
        try:
            w.commit_change(rollback(w.doc,None if uid==self.history[-1] else uid))
            w.select(uid)
        except (ValueError,RuntimeError) as exc:
            w.prompt.setText(str(exc))
