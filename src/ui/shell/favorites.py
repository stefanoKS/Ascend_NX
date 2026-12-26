"""Profile-local quick commands and checked, single-stroke accelerators."""
import json
import os
from pathlib import Path

from PySide6.QtCore import QIODevice, QSaveFile, Qt
from PySide6.QtGui import QKeySequence,QShortcut
from PySide6.QtWidgets import (
    QDialog,QDialogButtonBox,QHBoxLayout,QKeySequenceEdit,QLabel,QLineEdit,QListWidget,
    QListWidgetItem,QMenu,QPushButton,QVBoxLayout,
)
from core.locations import ROOT
from ui.style import icon


def profile_path():
    root=Path(os.environ.get("FREECAD_USER_HOME",ROOT/".runtime/profile"))
    return root/"quick-commands.json"


def chord(seq):
    if not seq:
        return ""
    key=QKeySequence.fromString(seq,QKeySequence.SequenceFormat.PortableText)
    if key.count()!=1 or key[0].key() in (Qt.Key.Key_unknown,Qt.Key.Key_Control,Qt.Key.Key_Shift,Qt.Key.Key_Alt,Qt.Key.Key_Meta):
        raise ValueError("Use one complete shortcut")
    text=key.toString(QKeySequence.SequenceFormat.PortableText)
    if not text or not ("Ctrl+" in text or "Alt+" in text or Qt.Key.Key_F1<=key[0].key()<=Qt.Key.Key_F35):
        raise ValueError("Use Ctrl, Alt, or a function key so dimensions remain editable")
    if text in ("Ctrl+C","Ctrl+X","Ctrl+V","Ctrl+A","Ctrl+F","Alt+F4","Alt+Tab","Ctrl+Backspace","Ctrl+Delete","Ctrl+Left","Ctrl+Right"):
        raise ValueError("This shortcut is reserved for text editing or the operating system")
    return text


class QuickCommands:
    def __init__(self,window,button,names,excluded):
        self.window=window
        self.button=button
        self.names={key:title for key,title in names.items() if key not in excluded}
        self.menu=QMenu(button)
        self.menu.aboutToShow.connect(self.fill)
        button.setMenu(self.menu)
        self.bindings=[]
        self.rows=[]
        self.path=profile_path()
        if self.path.is_file():
            try:
                if self.path.stat().st_size>65536:
                    raise ValueError("The favorites file exceeds the size limit")
                data=json.loads(self.path.read_text(encoding="utf8"))
                if data["version"]!=1:
                    raise ValueError("Unknown favorites format")
                self.assign(data["commands"],save=False)
            except (OSError,ValueError,TypeError,KeyError,AttributeError) as exc:
                button.setToolTip("Favorites could not be loaded. "+str(exc))

    def validate(self,rows):
        names=set()
        in_use={s.key().toString(QKeySequence.SequenceFormat.PortableText) for s in self.window.shortcuts}
        result=[]
        if not isinstance(rows,list):
            raise ValueError("Invalid favorites list")
        for row in rows:
            if not isinstance(row,(tuple,list)) or len(row)!=2 or not all(isinstance(v,str) for v in row):
                raise ValueError("Invalid command or shortcut")
            key,seq=row
            if key not in self.names or key in names:
                raise ValueError("Choose each available command only once")
            names.add(key)
            seq=chord(seq)
            if seq:
                if seq in in_use:
                    raise ValueError(seq+" is already assigned")
                in_use.add(seq)
            result.append((key,seq))
        return result

    def assign(self,rows,save=True):
        clean=self.validate(rows)
        if save:
            data=json.dumps({"version":1,"commands":clean},indent=2).encode()
            self.path.parent.mkdir(parents=True,exist_ok=True)
            dest=QSaveFile(str(self.path))
            if not dest.open(QIODevice.OpenModeFlag.WriteOnly) or dest.write(data)!=len(data) or not dest.commit():
                raise OSError("Could not store shortcuts. "+dest.errorString())
        for binding in self.bindings:
            binding.setEnabled(False)
            binding.deleteLater()
        self.bindings.clear()
        self.rows=clean
        for key,seq in clean:
            if seq:
                binding=QShortcut(QKeySequence(seq),self.window)
                binding.activated.connect(lambda k=key:self.window.command(k))
                self.bindings.append(binding)
        self.button.setToolTip("Favorites · "+str(len(clean))+" commands")

    def fill(self):
        self.menu.clear()
        for key,seq in self.rows:
            action=self.menu.addAction(icon(key),self.names[key]+("\t"+seq if seq else ""))
            action.triggered.connect(lambda checked=False,k=key:self.window.command(k))
        if self.rows:
            self.menu.addSeparator()
        self.menu.addAction(icon("customize"),"Customize Favorites…",self.edit)

    def toggle(self,key):
        rows=[row for row in self.rows if row[0]!=key]
        if len(rows)==len(self.rows):
            rows.append((key,""))
        try:
            self.assign(rows)
        except (ValueError,OSError) as exc:
            self.window.prompt.setText(str(exc))

    def context(self,button,key,pos):
        menu=QMenu(button)
        if key in self.names:
            title="Remove from Favorites" if any(k==key for k,_ in self.rows) else "Add to Favorites"
            menu.addAction(icon("favorites"),title,lambda:self.toggle(key))
            menu.addAction(icon("customize"),"Customize Favorites…",lambda:self.edit(key))
        options = self.window.ribbon_options
        tab = options.current_tab()
        if key in options.ids[tab]:
            if not menu.isEmpty():
                menu.addSeparator()
            menu.addAction("Hide on " + tab, lambda: options.set_commands(tab, (key,), False))
        self.popup=menu
        menu.popup(button.mapToGlobal(pos))

    def edit(self,key=None):
        self.dialog=Customize(self,key if isinstance(key,str) else None)
        self.dialog.open()


class Customize(QDialog):
    def __init__(self,controller,key=None):
        super().__init__(controller.window)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("Customize Favorites")
        self.resize(640,455)
        self.owner=controller
        self.rows=list(controller.rows)
        layout=QVBoxLayout(self)
        layout.addWidget(QLabel("Choose commands for the star menu and assign optional keyboard shortcuts."))
        search=QLineEdit()
        search.setPlaceholderText("Filter by command")
        layout.addWidget(search)
        lists=QHBoxLayout()
        layout.addLayout(lists,1)
        self.all=QListWidget()
        lists.addWidget(self.all,1)
        for uid,title in sorted(controller.names.items(),key=lambda row:row[1]):
            item=QListWidgetItem(icon(uid),title,self.all)
            item.setData(Qt.ItemDataRole.UserRole,uid)
            if uid==key:
                self.all.setCurrentItem(item)
        self.all.itemDoubleClicked.connect(lambda:self.add())
        search.textChanged.connect(self.filter)
        controls=QVBoxLayout()
        controls.addStretch()
        for label,method in (("Add →",self.add),("Remove",self.remove),("Move up",lambda:self.move(-1)),("Move down",lambda:self.move(1))):
            b=QPushButton(label)
            b.setAutoDefault(False)
            b.clicked.connect(method)
            controls.addWidget(b)
        controls.addStretch()
        lists.addLayout(controls)
        self.pinned=QListWidget()
        lists.addWidget(self.pinned,1)
        row=QHBoxLayout()
        self.key=QKeySequenceEdit()
        self.key.setMaximumSequenceLength(1)
        self.key.setClearButtonEnabled(True)
        row.addWidget(QLabel("Shortcut"))
        row.addWidget(self.key,1)
        layout.addLayout(row)
        self.feedback=QLabel()
        layout.addWidget(self.feedback)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.pinned.currentRowChanged.connect(self.select)
        self.key.keySequenceChanged.connect(self.set_sequence)
        self.refresh(0)

    def filter(self,term):
        for i in range(self.all.count()):
            item=self.all.item(i)
            item.setHidden(term.casefold() not in item.text().casefold())
        if self.all.currentItem() is None or self.all.currentItem().isHidden():
            self.all.setCurrentRow(next((i for i in range(self.all.count()) if not self.all.item(i).isHidden()),-1))

    def select(self,i):
        self.key.blockSignals(True)
        self.key.setEnabled(i>=0)
        self.key.setKeySequence(QKeySequence(self.rows[i][1] if i>=0 else ""))
        self.key.blockSignals(False)

    def refresh(self,i):
        self.pinned.clear()
        self.feedback.clear()
        for uid,seq in self.rows:
            QListWidgetItem(icon(uid),self.owner.names[uid]+("   ·   "+seq if seq else ""),self.pinned)
        self.pinned.setCurrentRow(min(i,len(self.rows)-1))
        self.select(self.pinned.currentRow())

    def add(self):
        item=self.all.currentItem()
        if not item or item.isHidden():
            return
        uid=item.data(Qt.ItemDataRole.UserRole)
        for i,(key,_) in enumerate(self.rows):
            if uid==key:
                self.pinned.setCurrentRow(i)
                return
        self.rows.append((uid,""))
        self.refresh(len(self.rows)-1)

    def remove(self):
        index=self.pinned.currentRow()
        if index>=0:
            del self.rows[index]
            self.refresh(index)

    def move(self,delta):
        i=self.pinned.currentRow()
        if i>=0 and 0<=i+delta<len(self.rows):
            self.rows.insert(i+delta,self.rows.pop(i))
            self.refresh(i+delta)

    def set_sequence(self,key):
        i=self.pinned.currentRow()
        if i<0:
            return
        uid=self.rows[i][0]
        text=key.toString(QKeySequence.SequenceFormat.PortableText)
        self.rows[i]=uid,text
        self.pinned.item(i).setText(self.owner.names[uid]+("   ·   "+text if text else ""))
        self.feedback.clear()

    def save(self):
        try:
            self.owner.assign(self.rows)
        except (ValueError,OSError) as exc:
            self.feedback.setText(str(exc))
            return
        self.accept()
