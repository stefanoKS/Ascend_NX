"""File > New. The template determines the initial objects in the same workspace."""

from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLineEdit,
                               QListWidget, QListWidgetItem, QVBoxLayout)
from PySide6.QtCore import QSize
from core.templates import TEMPLATES,new_project
from ui.editor import label
from ui.style import icon

NOTES = {
    "Model":"Begin with an editable datum coordinate system. Its three planes are available for sketches.",
    "Assembly":"Begin with a datum coordinate system at the assembly origin. Add components or model in place.",
    "Blank":"Begin with only the absolute frame. Create your own reference geometry.",
}


class NewPart(QDialog):
    def __init__(self,owner,template="Model"):
        super().__init__(owner)
        self.setWindowTitle("New")
        self.setObjectName("newPart")
        self.setMinimumWidth(374)
        layout = QVBoxLayout(self)
        layout.addWidget(label("Templates","heading"))
        self.templates = QListWidget()
        self.templates.setAccessibleName("Templates")
        self.templates.setIconSize(QSize(25,25))
        self.templates.setFixedHeight(112)
        for name,key in zip(TEMPLATES,("csys","add_component","new")):
            item = QListWidgetItem(icon(key),name,self.templates)
            item.setSizeHint(QSize(230,34))
        layout.addWidget(self.templates)
        self.note = label("","feedback")
        self.note.setMinimumHeight(44)
        self.note.setWordWrap(True)
        layout.addWidget(self.note)
        form = QFormLayout()
        self.units = QComboBox()
        self.units.setAccessibleName("Units")
        self.units.addItem("Millimeters","mm")
        self.units.addItem("Inches","in")
        self.title = QLineEdit()
        self.title.setAccessibleName("Part name")
        form.addRow("Units",self.units)
        form.addRow("Name",self.title)
        layout.addLayout(form)
        choices = QDialogButtonBox.StandardButton
        self.actions = QDialogButtonBox(choices.Ok | choices.Cancel)
        self.actions.accepted.connect(self.accept)
        self.actions.rejected.connect(self.reject)
        self.templates.currentRowChanged.connect(self.changed)
        self.templates.itemDoubleClicked.connect(lambda *_:self.accept())
        self.templates.setCurrentRow(TEMPLATES.index(template))
        layout.addWidget(self.actions)

    def changed(self,idx):
        name = TEMPLATES[idx]
        caption = self.parentWidget().tabs.caption
        self.note.setProperty("sourceCaption",NOTES[name])
        self.title.setProperty("sourceHint","Assembly" if name=="Assembly" else "Untitled")
        self.note.setText(caption(NOTES[name]))
        self.title.setPlaceholderText(caption("Assembly" if name=="Assembly" else "Untitled"))

    def create(self):
        return new_project(TEMPLATES[self.templates.currentRow()],self.units.currentData(),self.title.text())


def present(owner,template="Model"):
    box = NewPart(owner,template)
    try:
        if box.exec()!=QDialog.DialogCode.Accepted or not owner.allow_replace():
            return
        doc = box.create()
        owner.replace(doc)
        show_origin(owner)
        if box.templates.currentRow()==1:
            owner.resources.show_page("assembly")
            for i in range(owner.tabs.count()):
                if owner.tabs.key(i)=="Assembly":
                    owner.tabs.setCurrentIndex(i)
                    break
    finally:
        box.deleteLater()


def show_origin(owner):
    # The fixed absolute triad and the editable initial datum are coincident.
    # Both remain in the navigator and the fixed triad can be shown on demand.
    if owner.doc.local_nodes:
        origin = next(iter(owner.doc.local_nodes))
        owner.view.hidden.add("ABS")
        owner.items["ABS"].setExpanded(False)
        owner.items[origin].setExpanded(True)
        owner.visibility("refresh")
        cue = "Select a datum plane for a sketch or start a modeling command"
        owner.prompt.setProperty("sourceCaption", cue)
        owner.prompt.setText(owner.tabs.caption(cue))
