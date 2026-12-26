"""Ordered geometry selection with editable order and rule-based edge collection."""

from PySide6.QtCore import Qt,Signal
from PySide6.QtWidgets import QWidget,QListWidget,QVBoxLayout,QListWidgetItem,QAbstractItemView
from ui.editor import combo,button,row

class ObjectList(QWidget):
    changed=Signal()
    def __init__(self,options,value=()):
        super().__init__()
        self.options=dict(options)
        outer=QVBoxLayout(self)
        outer.setContentsMargins(0,0,0,0)
        outer.setSpacing(3)
        self.menu=combo(options)
        add = self.add_button = button("+", lambda: self.add(self.menu.currentData()))
        add.setAccessibleName("Add selected reference")
        add.setFixedWidth(29)
        self.menu.setMinimumWidth(108)
        outer.addWidget(row(self.menu, add))
        self.list=QListWidget()
        self.list.setFixedHeight(88)
        self.list.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        outer.addWidget(self.list)
        up, down = button("↑",lambda:self.move_item(-1)), button("↓",lambda:self.move_item(1))
        for control, title in ((up, "Move earlier"), (down, "Move later")):
            control.setFixedWidth(30)
            control.setAccessibleName(title)
        self.order_buttons = (up, down, button("Remove", self.remove))
        self.actions = row(*self.order_buttons)
        outer.addWidget(self.actions)
        self.set_value(value)

    def replace_options(self,options):
        self.options=dict(options)
        self.menu.clear()
        for value,title in options:
            self.menu.addItem(title,value)
        self.list.clear()

    def add(self,uid):
        if uid in self.options and uid not in self.value():
            item=QListWidgetItem(self.options[uid],self.list)
            item.setData(Qt.UserRole,uid)
            self.list.setCurrentItem(item)
            self.changed.emit()
            return True
        return False

    def move_item(self,delta):
        n=self.list.currentRow()
        i=n+delta
        if n>=0 and 0<=i<self.list.count():
            item=self.list.takeItem(n)
            self.list.insertItem(i,item)
            self.list.setCurrentItem(item)
            self.changed.emit()

    def remove(self):
        i=self.list.currentRow()
        if i>=0:
            self.list.takeItem(i)
            self.changed.emit()

    def value(self):
        return [self.list.item(i).data(Qt.UserRole) for i in range(self.list.count())]

    def set_value(self,values):
        if isinstance(values,str):
            values=[values] if values else []
        if any(v not in self.options for v in values):
            return False
        self.blockSignals(True)
        self.list.clear()
        for v in values:
            self.add(v)
        self.blockSignals(False)
        self.changed.emit()
        return True
