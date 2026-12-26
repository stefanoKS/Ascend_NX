"""Directly editable law nodes. Values and positions retain their expressions."""

from PySide6.QtCore import Qt, Signal, QSignalBlocker
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem, QLineEdit,
                               QAbstractItemView, QHeaderView)
from modeling.surface.extension_law import TRANSITIONS
from ui.editor import button, combo, row


class Stations(QWidget):
    changed = Signal()

    def __init__(self, values):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        self.grid = g = QTableWidget(0,3,self)
        g.setAccessibleName("Values along spine")
        g.setHorizontalHeaderLabels(("%", "Value", "Transition"))
        g.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        g.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        g.horizontalHeader().setMinimumSectionSize(35)
        for i in (0,1):
            g.horizontalHeader().setSectionResizeMode(i,QHeaderView.ResizeMode.Stretch)
        g.setColumnWidth(2,114)
        g.verticalHeader().setVisible(False)
        g.setFixedHeight(132)
        g.setMinimumWidth(170)
        self.new = button("Add location",self.add)
        self.drop = button("Remove",self.remove)
        self.value_box = QLineEdit()
        self.value_box.setAccessibleName("Selected station value")
        self.value_box.setPlaceholderText("Value or expression")
        self.syncing = False
        layout.addWidget(g)
        layout.addWidget(row(self.new,self.drop))
        layout.addWidget(self.value_box)
        g.itemChanged.connect(self._edited)
        g.currentCellChanged.connect(self._edited)
        self.value_box.textChanged.connect(self._typed)
        self.set_value(values)

    def _typed(self,text):
        if not self.syncing and self.grid.currentRow()>=0:
            self.grid.item(self.grid.currentRow(),1).setText(text)

    def _edited(self,*_):
        self._update()
        self.changed.emit()

    def _update(self,*_):
        self.drop.setEnabled(0 < self.grid.currentRow() < self.grid.rowCount()-1)
        self.new.setEnabled(self.grid.rowCount() < 256)
        self.syncing = True
        try:
            if self.grid.currentRow()>=0:
                self.value_box.setText(self.grid.item(self.grid.currentRow(),1).text())
        finally:
            self.syncing = False

    def _insert(self,i,values,endpoint=False,last=False):
        g = self.grid
        g.insertRow(i)
        for j, value in enumerate(values[:2]):
            cell = QTableWidgetItem(str(value))
            if j==0 and endpoint:
                cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
            g.setItem(i,j,cell)
        if not last:
            mode = values[2] if len(values)>2 else "Linear"
            if mode not in TRANSITIONS:
                raise ValueError("Unknown law transition")
            box = combo([(s,s) for s in TRANSITIONS],mode)
            box.setAccessibleName("Transition to next station")
            box.currentIndexChanged.connect(lambda *_:self.changed.emit())
            g.setCellWidget(i,2,box)

    def set_value(self, rows):
        if (not isinstance(rows,(list,tuple)) or not 2<=len(rows)<=256
                or any(len(r) not in (2,3) for r in rows)):
            return False
        with QSignalBlocker(self.grid):
            self.grid.setRowCount(0)
            for i,r in enumerate(rows):
                self._insert(i,r,i in (0,len(rows)-1),i==len(rows)-1)
            self.grid.setCurrentCell(0,1)
        self._update()
        self.changed.emit()
        return True

    def value(self):
        g = self.grid
        rows = []
        for i in range(g.rowCount()):
            r = [g.item(i,j).text().strip() for j in (0,1)]
            if box:=g.cellWidget(i,2):
                r.append(box.currentData())
            rows.append(r)
        return rows

    def add(self):
        g = self.grid
        if g.rowCount()>=256:
            return
        i = max(1,min(g.rowCount()-1,g.currentRow()+1))
        with QSignalBlocker(g):
            a,b = g.item(i-1,0).text(), g.item(i,0).text()
            try:
                at = f"{(float(a)+float(b))/2:.10g}"
            except ValueError:
                at = f"(({a})+({b}))/2"
            self._insert(i,[at,g.item(i-1,1).text(),"Linear"])
            g.setCurrentCell(i,1)
        self._update()
        self.changed.emit()
        g.editItem(g.item(i,1))

    def insert_at(self, index, percent, value):
        if self.grid.rowCount()>=256:
            raise ValueError("Use at most 256 stations")
        with QSignalBlocker(self.grid):
            previous = self.grid.cellWidget(index-1,2).currentData()
            self._insert(index,[f"{percent:.10g}",value,previous])
            self.grid.setCurrentCell(index,1)
        self._edited()

    def remove(self):
        if self.drop.isEnabled():
            with QSignalBlocker(self.grid):
                self.grid.removeRow(self.grid.currentRow())
            self._update()
            self.changed.emit()
