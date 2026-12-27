"""Display preferences are local to this installation's profile, never a CAD file."""
import json
import os
from pathlib import Path

from PySide6.QtCore import Qt, QObject, QIODevice, QSaveFile, QEvent, QSignalBlocker
from PySide6.QtWidgets import (QApplication, QTabBar, QToolButton, QAbstractButton, QComboBox, QDialog,
                                QLabel, QLineEdit, QListWidget, QMenu, QTreeWidget, QTabWidget, QWidget, QWidgetItem)

from core.locations import ROOT
from .language import japanese
from .theme import palette, dark_style, sheet


class WorkTabs(QTabBar):
    """Keep route ids independent of the visible language, including contextual Sketch."""
    language = "en"
    dark = False

    def addTab(self, title):
        index = super().addTab(self.caption(title))
        self.setTabData(index, title)
        return index

    def key(self, index):
        return self.tabData(index) or self.tabText(index)

    def caption(self, key):
        if self.language == "ja":
            return japanese(key)
        return key

    def localize(self, language):
        self.language = language
        for i in range(self.count()):
            self.setTabText(i, self.caption(self.key(i)))


class Appearance(QObject):
    def __init__(self, owner, top):
        super().__init__(owner)
        self.owner = owner
        self._changing = False
        self._installed = False
        self._watched = (QEvent.Show, QEvent.StyleChange, QEvent.LayoutRequest, QEvent.WindowTitleChange,
                         QEvent.ToolTipChange, QEvent.Polish)
        from PySide6.QtGui import QFontDatabase
        if "WINDIR" in os.environ and not {"Meiryo","Yu Gothic UI","Yu Gothic"} & set(QFontDatabase.families()):
            for font in ("meiryo.ttc","YuGothM.ttc","msgothic.ttc"):
                if QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / font)) >= 0:
                    break
        self.path = Path(os.environ.get("FREECAD_USER_HOME", ROOT / ".runtime/profile")) / "display.json"
        self.language, self.theme = "en", "light"
        self.owner.setPalette(palette(False))
        self.language_button = self.button(top, "languageSwitch", self.change_language)
        self.language_button.setStyleSheet("font-family:'Meiryo','Yu Gothic UI','Segoe UI';")
        self.theme_button = self.button(top, "themeSwitch", self.change_theme)
        self.refresh()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("version") == 1:
                self.apply(data.get("language"), data.get("theme"))
        except (ValueError, OSError):
            pass

    def button(self, top, name, handler):
        button = QToolButton(top)
        button.setObjectName(name)
        button.setFocusPolicy(Qt.NoFocus)
        button.setCursor(Qt.PointingHandCursor)
        button.clicked.connect(handler)
        top.layout().addWidget(button)
        return button

    def change_language(self):
        self.apply("ja" if self.language == "en" else "en", self.theme, save=True)

    def change_theme(self):
        self.apply(self.language, "light" if self.theme == "dark" else "dark", save=True)

    def refresh(self):
        dark = self.theme == "dark"
        caption = ("Light" if dark else "Dark") if self.language == "en" else ("ライト" if dark else "ダーク")
        self.language_button.setText("日本語" if self.language == "en" else "English")
        self.theme_button.setText(("☀ " if dark else "☾ ") + caption)
        for control, title in ((self.language_button, "English / 日本語"),
                               (self.theme_button, "Light / Dark" if self.language == "en" else "ライト / ダーク")):
            control.setAccessibleName(title)
            control.setToolTip(title)

    def apply(self, language, theme, *, save=False):
        if language not in ("en", "ja") or theme not in ("light", "dark"):
            raise ValueError("Unknown display preference")
        if self.language == language and self.theme == theme:
            return
        language_changed = self.language != language
        active = language == "ja" or theme == "dark"
        owner = self.owner
        self._changing = True
        try:
            self.language, self.theme = language, theme
            if active != self._installed:
                app = QApplication.instance()
                (app.installEventFilter if active else app.removeEventFilter)(self)
                self._installed = active
            owner.setPalette(palette(theme == "dark"))
            owner.setStyleSheet(sheet(theme == "dark",language == "ja"))
            owner.tabs.localize(language)
            owner.tabs.dark = theme == "dark"
            if hasattr(owner,"view_toolbar"):
                owner.view_toolbar.theme(theme == "dark")
            self.refresh()
            owner.render_tab()
            for child in owner.findChildren(QWidget):
                self.update_control(child)
            if language_changed and owner.view.result is not None:
                owner.update_work_caption()
                owner.refresh_csys_captions()
                owner.inspect()
                if owner.view.hover:
                    owner.hovered(owner.view.hover)
                owner.view.update()
            if refresh := getattr(owner.editor, "point_row_changed", None):
                refresh()
            owner.fit_ribbon()
            if language_changed and (note := getattr(owner.editor, "extent_note", None)) is not None:
                # A regrouped form can cache the previous language's line count
                # at this width. Keep the label in its row with an uncached item.
                form = owner.editor.form
                row, role = form.getWidgetPosition(note)
                width = note.width()
                if row >= 0 and form.itemAt(row, role).heightForWidth(width) != note.heightForWidth(width):
                    form.takeAt(form.indexOf(note))
                    form.setItem(row, role, QWidgetItem(note))
            # Viewport callouts are positioned outside the form layout. Measure
            # the new captions now, without recreating the focused value editor.
            if owner.view.dimensions is not None:
                owner.view.dimensions.position()
        finally:
            self._changing = False
        if save:
            self.save()

    def eventFilter(self, obj, event):
        # English/light windows have no global event filter. Other windows share
        # one QApplication but must never translate another document's controls.
        if self._changing or event.type() not in self._watched or not isinstance(obj,QWidget):
            return False
        parent = obj
        while parent is not None and parent is not self.owner:
            parent = parent.parentWidget()
        if parent is None:
            return False
        self._changing = True
        try:
            if obj is not self.owner:
                self.update_control(obj)
            if event.type() == QEvent.LayoutRequest and self.language == "ja":
                for w in obj.findChildren(QWidget, options=Qt.FindDirectChildrenOnly):
                    if isinstance(w,(QLabel,QAbstractButton,QComboBox,QLineEdit)):
                        self.translate(w)
        finally:
            self._changing = False
        return False

    def update_control(self, obj):
        if obj is self.language_button or obj is self.theme_button:
            return
        if obj.property("selectionArtwork"):
            from ..selection.selection_art import refresh_artwork
            refresh_artwork(obj,self.theme == "dark")
        style = obj.styleSheet()
        if style and not obj.property("keepContrast") and obj.objectName() not in ("commandTitle","selection_target","selection_options","selection_reverse"):
            original = getattr(obj,"_untinted",None)
            if original is None or original[1] != style:
                original = (style, dark_style(style))
            replacement = original[1] if self.theme == "dark" else original[0]
            if replacement != style:
                obj._untinted = original
                obj.setStyleSheet(replacement)
        if isinstance(obj,QDialog):
            obj.setPalette(palette(self.theme == "dark"))
        self.translate(obj)

    def _caption(self, obj, field, value, put):
        if not value:
            return
        old = obj.property(field)
        source = old if old and value == japanese(old) else value
        translated = japanese(source) if self.language == "ja" else source
        if translated != value:
            obj.setProperty(field, source)
            put(translated)

    def translate(self, obj):
        # These compose localized terms with user-defined names. Translating
        # the assembled string would also rename a part or datum called Home.
        if obj in (self.owner.title, self.owner.work, self.owner.info, self.owner.hint,
                   self.language_button, self.theme_button):
            return
        if isinstance(obj, (QLabel,QAbstractButton)):
            # The title and working part/instance labels are document data.
            if obj.accessibleName().casefold() == "work part and affected occurrences":
                return
            if not obj.property("command") and obj.objectName() not in ("groupCaption","ribbonFold","ribbonMore"):
                self._caption(obj,"sourceCaption",obj.text(),obj.setText)
        elif isinstance(obj,QDialog):
            self._caption(obj,"sourceTitle",obj.windowTitle(),obj.setWindowTitle)
        elif isinstance(obj,QLineEdit):
            self._caption(obj,"sourceHint",obj.placeholderText(),obj.setPlaceholderText)
        elif isinstance(obj,QMenu):
            for action in obj.actions():
                if action.property("artKey"):
                    from ui.style import icon
                    plate = icon(action.property("artKey"), self.theme == "dark")
                    if action.icon().cacheKey() != plate.cacheKey():
                        action.setIcon(plate)
                if not action.property("userLabel"):
                    self._caption(action,"sourceCaption",action.text(),action.setText)
        elif isinstance(obj,QComboBox) and not obj.isEditable():
            self.translate_combo(obj)
        elif isinstance(obj,QTabWidget):
            for i in range(obj.count()):
                self._caption(obj.widget(i),"sourceTab",obj.tabText(i),lambda title: obj.setTabText(i,title))
        elif isinstance(obj,QTreeWidget) and obj.headerItem():
            header=obj.headerItem()
            for i in range(header.columnCount()):
                self._item(header,i,header.text(i),lambda title: header.setText(i,title))
        elif isinstance(obj,QListWidget) and obj.accessibleName()=="Templates":
            for i in range(obj.count()):
                item = obj.item(i)
                self._item(item,None,item.text(),item.setText)
        self._caption(obj,"sourceTip",obj.toolTip(),obj.setToolTip)

    def _item(self,item,column,title,put):
        role=Qt.UserRole+751
        original=item.data(role) if column is None else item.data(column,role)
        source=original if original and title==japanese(original) else title
        replacement=japanese(source) if self.language=="ja" else source
        if title!=replacement:
            if column is None:
                item.setData(role,source)
            else:
                item.setData(column,role,source)
            put(replacement)

    def translate_combo(self, box):
        # Translate labels only for enumerated options with separate route data.
        # Never rewrite a free-form option, reference id, file name or part name.
        family = box.property("constructionFamily")
        if family:
            from ..parameters.datum_methods import decorate
            decorate(box,family,self.theme=="dark")
        elif box.property("relationMethods"):
            from ..parameters.relation_art import decorate
            decorate(box,self.theme=="dark")
        role=Qt.UserRole+750
        with QSignalBlocker(box):
            for i in range(box.count()):
                data = box.itemData(i)
                if isinstance(data, str) and "." in data and data in self.owner.items:
                    # Preserve compact and custom reference labels. Update only
                    # the standard child caption, without changing item data.
                    source = self.owner.title_for(data)
                    localized = self.owner.title_for(data, caption=japanese)
                    title = box.itemText(i)
                    text = localized if self.language == "ja" else source
                    if title in (source, localized) and title != text:
                        box.setItemText(i, text)
                    continue
                if data is None or isinstance(data,str) and ("@" in data or len(data)>=32):
                    continue
                title = box.itemText(i)
                old = box.itemData(i,role)
                source = old if old and title == japanese(old) else title
                text = japanese(source) if self.language=="ja" else source
                if text != title:
                    box.setItemData(i,source,role)
                    box.setItemText(i,text)

    def save(self):
        data = json.dumps(dict(version=1, language=self.language, theme=self.theme)).encode("utf-8")
        try:
            self.path.parent.mkdir(exist_ok=True, parents=True)
            file = QSaveFile(str(self.path))
            if file.open(QIODevice.WriteOnly) and file.write(data) == len(data) and file.commit():
                return
            reason = file.errorString()
        except OSError as exc:
            reason = str(exc)
        self.owner.prompt.setText("Display changed for this session only. " + reason)
