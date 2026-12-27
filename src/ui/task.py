"""Consistent task panels and atomic preview lifecycle for design commands."""


from PySide6.QtCore import QEvent,Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QFrame, QLineEdit, QPlainTextEdit,
    QScrollArea, QSizePolicy, QToolButton, QVBoxLayout, QWidget,
)
from .catalog import NAMES,caption
from .editor import button,row,combo,label,value_of


class _TaskForm(QFormLayout):
    """Keep conditional fields independent of a user's collapsed sections."""

    def __init__(self, parent):
        super().__init__(parent)
        self._sections = {}
        self._headings = {}
        self.setContentsMargins(0, 1, 4, 4)
        self.setVerticalSpacing(4)
        self.setHorizontalSpacing(6)
        self.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)

    def setRowVisible(self, row, visible):
        form = self._sections.get(row)
        if form is None:
            return super().setRowVisible(row, visible)
        form.setRowVisible(row, visible)

    def isRowVisible(self, row):
        form = self._sections.get(row)
        return super().isRowVisible(row) if form is None else form.isRowVisible(row)

    def labelForField(self, field):
        form = self._sections.get(field)
        return super().labelForField(field) if form is None else form.labelForField(field)

    def section_heading(self, field):
        """The heading for a grouped field, including during a method switch."""
        return self._headings.get(field)

    def set_section_visible(self, field, visible):
        heading = self.section_heading(field)
        if heading is not None:
            heading.setVisible(visible)
            self._sections[field].parentWidget().setVisible(visible and heading.isChecked())

    def split_sections(self, starts, tail=None):
        # Only static forms opt in. Dynamic forms still own their complete row order.
        if self._sections:
            return
        boundaries = {}
        for field, title, expanded in starts:
            if field is not None:
                index, _ = self.getWidgetPosition(field)
                if index >= 0:
                    boundaries[index] = (title, expanded)
        if not boundaries:
            return
        # Status hints and in-view controls must stay outside the advanced folds.
        if tail is not None:
            end, _ = self.getWidgetPosition(tail)
            boundaries[end] = None
        row = min(boundaries)
        stop = self.rowCount()
        for i in range(row, stop):
            if i in boundaries and boundaries[i] is None:
                form = self
            elif i in boundaries:
                title, expanded = boundaries[i]
                box = QWidget(self.parentWidget())
                form = QFormLayout(box)
                form.setContentsMargins(3, 0, 1, 3)
                form.setHorizontalSpacing(self.horizontalSpacing())
                form.setVerticalSpacing(self.verticalSpacing())
                form.setFieldGrowthPolicy(self.fieldGrowthPolicy())
                box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
                heading = _Section(title, box, expanded)
                self.addRow(heading)
                self.addRow(box)
            item = self.takeRow(row)
            field = item.fieldItem.widget()
            if form is not self:
                self._sections[field] = form
                self._headings[field] = heading
            if item.labelItem is None:
                form.addRow(field)
            else:
                form.addRow(item.labelItem.widget(), field)


class _Section(QToolButton):
    def __init__(self, title, contents, expanded):
        super().__init__()
        self.setText(title)
        self.setAccessibleName(title)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.setStyleSheet("""
            QToolButton {background:#f0f5f7; color:#175978; font-weight:600;
                         border:1px solid #d7e2e7; border-radius:0; padding:2px;}
            QToolButton:hover, QToolButton:focus {background:#dcebf2;}
        """)
        self.setCheckable(True)
        self.primary_group=bool(expanded)
        self.setChecked(expanded)
        self._arrow(expanded)
        if not expanded:
            contents.hide()
        self.toggled.connect(contents.setVisible)
        self.toggled.connect(self._arrow)

    def _arrow(self, expanded):
        self.setArrowType(Qt.ArrowType.DownArrow if expanded else Qt.ArrowType.RightArrow)
        if getattr(self,"hide_collapsed",False):
            self.setVisible(expanded)


class Task(QFrame):
    def __init__(self,window,kind,uid=None,title=None,*,apply=True):
        super().__init__()
        self.window=window
        self.d=window.doc
        self.kind,self.uid=kind,uid
        self.setObjectName("editor")
        self.setFixedWidth(344)
        self.fields={}
        self.rows={}
        self.change=None
        self.active=""
        self.initial={}
        self.applied=False
        self.building=True
        self.epoch=(self.d.owner,self.d.revision,self.d.work)
        self.layout_main=QVBoxLayout(self)
        self.layout_main.setContentsMargins(8,5,8,8)
        self.layout_main.setSpacing(5)
        self.heading=label(title or (("Edit " if uid else "")+NAMES[kind]),"heading")
        self.layout_main.addWidget(self.heading)
        part=self.d.design[self.d.target]
        uses=self.d.model.uses(self.d.target)
        msg=part["name"]+"   /   "+self.d.units+"    ·    °"
        if len(uses)>1:
            msg+="\nShared by "+", ".join(self.d.model.label(p) for p in uses[:6])
        self.target=label(msg)
        self.target.setAccessibleName("Work part and affected occurrences")
        if len(uses)>1:
            self.target.setStyleSheet("background:#fff1cf; color:#734300; padding:4px;")
            self.target.setToolTip("\n".join(self.d.model.label(p) for p in uses))
        self.layout_main.addWidget(self.target)
        self.scroll=QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setAccessibleName("Command inputs")
        shell=QWidget()
        self.scroll.setWidget(shell)
        self.form=_TaskForm(shell)
        self.layout_main.addWidget(self.scroll,1)
        self.feedback=label("","feedback")
        self.feedback.setAccessibleName("Command feedback")
        self.feedback.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.layout_main.addWidget(self.feedback)
        self.ok=button("OK",lambda:self.apply_now(True),True)
        self.apply=button("Apply",self.apply_now)
        self.cancel=button("Cancel",window.cancel)
        self.footer=row(self.ok,self.apply,self.cancel)
        self.footer.setObjectName("commandActions")
        self.footer.layout().insertStretch(0)
        for control in (self.ok, self.apply, self.cancel):
            control.setMinimumWidth(62)
        self.layout_main.addWidget(self.footer)
        self.apply.setVisible(apply)
        self.ok.setEnabled(False)
        self.apply.setEnabled(False)

    def group_inputs(self):
        """Group completed forms once, before the workspace starts the preview."""
        # Qt's hit area covers the indicator and caption. Keep the widget
        # within it when a picker widens the form or a translation is shorter.
        for box in self.scroll.widget().findChildren(QCheckBox):
            policy = box.sizePolicy()
            if policy.horizontalPolicy() != QSizePolicy.Fixed:
                policy.setHorizontalPolicy(QSizePolicy.Maximum)
                box.setSizePolicy(policy)
        tail = None
        if self.kind in ("extrude", "revolve"):
            linear = self.kind == "extrude"
            tail = getattr(self, "extent_note", None)
            groups = [
                ("section", "Section", True),
                ("direction", "Direction", True) if linear else ("axis", "Axis", True),
                ("start_limit", "Limits", True),
                ("output", "Body and Boolean", True),
                ("region", "Profile options", self.initial.get("region") not in (None, "All")),
                ("offset_mode", "Offset", bool(self.uid)),
                ("draft_from", "Draft", bool(self.uid)),
            ]
        elif self.kind == "extract_geometry":
            groups = [("target", "Source", True), ("associative", "Settings", True)]
        elif self.kind in ("fillet", "chamfer"):
            tail = getattr(self, "edge_note", None)
            groups = [
                ("target", "Edge", True),
                ("stop_short", "Stop short of corner", bool(self.initial.get("stop_short"))),
            ]
        elif self.kind == "seat_components":
            groups = [("reference", "Reference and tolerances", True), ("seats", "Constraints and matches", True)]
        elif hasattr(self, "option_groups"):
            groups = self.option_groups
            tail = getattr(self, "show_dims", None)
        else:
            return
        self.form.split_sections([(self.fields.get(k), title, on) for k, title, on in groups], tail)

    def start(self):
        self.building=False
        self.refresh()

    def field(self,k,value,options=None,*,text=None,widget=None):
        if widget is not None:
            box=widget
        elif options is not None:
            box=combo([(i,i) if isinstance(i,str) else i for i in options],value)
        elif isinstance(value,bool):
            box=QCheckBox(text or caption(k))
            box.setChecked(value)
        elif isinstance(value,list) and (not value or isinstance(value[0],(list,tuple))):
            box=QPlainTextEdit()
            box.setMinimumWidth(100)
            box.setFixedHeight(86)
            box.setPlainText("\n".join(", ".join(map(str,r)) for r in value))
            box.setPlaceholderText("One point per line, separated by commas")
            box.setToolTip("Use one row per point. Separate coordinates with commas.")
        else:
            box=QLineEdit(", ".join(map(str,value)) if isinstance(value,list) else str(value))
            box.setToolTip("Enter a value, unit or expression")
        self.fields[k]=box
        if not box.accessibleName():
            box.setAccessibleName(text or caption(k))
        self.initial[k]=value
        box.setObjectName("field_"+k)
        box.setMinimumWidth(36)
        if hasattr(box,"changed"):
            box.changed.connect(self.input_changed)
        elif isinstance(box,QComboBox):
            box.currentIndexChanged.connect(self.input_changed)
        elif isinstance(box,(QLineEdit,QPlainTextEdit)):
            box.textChanged.connect(self.input_changed)
        elif isinstance(box,QCheckBox):
            box.toggled.connect(self.input_changed)
        box.installEventFilter(self)
        if isinstance(box,QCheckBox):
            self.form.addRow(box)
        else:
            self.form.addRow(text or caption(k),box)
        self.rows[k]=box
        return box

    def eventFilter(self,obj,event):
        if event.type()==QEvent.Type.FocusIn:
            for k,w in self.fields.items():
                if w is obj:
                    self.active=k
                    break
        return super().eventFilter(obj,event)

    def show_field(self,k,on):
        if k in self.rows:
            self.form.setRowVisible(self.rows[k],on)

    def value(self,k):
        box=self.fields[k]
        if hasattr(box,"set_value"):
            return box.value()
        if isinstance(box,QPlainTextEdit):
            rows=[[s.strip() for s in r.split(",")] for r in box.toPlainText().splitlines() if r.strip()]
            return self.initial[k] if rows==[list(map(str,r)) for r in self.initial[k]] else rows
        if isinstance(box,QLineEdit) and isinstance(self.initial.get(k),list):
            return [s.strip() for s in box.text().split(",")]
        v=value_of(box)
        original=self.initial.get(k)
        return original if v==str(original) else v

    def set_value(self,k,v):
        box=self.fields[k]
        if hasattr(box,"set_value"):
            return box.set_value(v)
        if isinstance(box,QPlainTextEdit):
            box.setPlainText("\n".join(", ".join(map(str,r)) for r in v) if isinstance(v,list) else str(v))
            return True
        if isinstance(box,QComboBox):
            i=box.findData(v)
            if i<0:
                return False
            box.setCurrentIndex(i)
        elif isinstance(box,QCheckBox):
            box.setChecked(bool(v))
        else:
            box.setText(", ".join(map(str,v)) if isinstance(v,list) else str(v))
        return True

    def inputs(self):
        return {k:self.value(k) for k in self.fields}

    def input_changed(self,*_):
        if not self.building:
            self.applied=False
            self.refresh()

    def take(self,uid):
        if self.active in self.fields and isinstance(self.fields[self.active],QComboBox):
            self.set_value(self.active,uid)

    def place_from_view(self,pos):
        return False

    def prepare(self):
        raise NotImplementedError

    def preview(self,c):
        self.window.display(c)

    def status(self,c):
        return "Ready to apply"

    def invalid(self,exc):
        self.change=None
        self.apply.setEnabled(False)
        self.ok.setEnabled(False)
        self.feedback.setText(str(exc))
        self.feedback.setStyleSheet("background:#fff1de;color:#843e10;")
        self.window.display()

    def refresh(self):
        if self.building:
            return
        try:
            if (self.d.owner,self.d.revision,self.d.work)!=self.epoch:
                raise ValueError("Stale command. Cancel and reopen it.")
            c=self.prepare()
            self.preview(c)
            self.feedback.setText(self.status(c))
            self.feedback.setStyleSheet("")
            self.change=c
            self.apply.setEnabled(True)
            self.ok.setEnabled(True)
        except (ValueError,RuntimeError,ArithmeticError) as exc:
            self.invalid(exc)
        if hasattr(self, "input_rows"):
            self.input_rows.update()

    def apply_now(self,close=False):
        if self.applied:
            if close:
                self.window.cancel()
            return
        if getattr(getattr(self, "collector", None), "pending_chain", False):
            self.window.prompt.setText("Complete or clear the pending selection")
            return
        if not self.change:
            return
        try:
            uid=self.d.commit(self.change)
        except (ValueError,RuntimeError) as exc:
            self.invalid(exc)
            return
        self.epoch=(self.d.owner,self.d.revision,self.d.work)
        self.applied=True
        self.change=None
        self.after_commit(uid,close)

    def after_commit(self,uid,close):
        w=self.window
        if close:
            w.cancel()
        w.view.selected=uid
        w.sync()
        if not close:
            self.apply.setEnabled(False)
            self.ok.setEnabled(True)
            self.feedback.setText("Applied. Change an input to preview again.")

    def dispose(self):
        pass
