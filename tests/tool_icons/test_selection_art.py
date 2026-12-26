"""Render and exercise the actual icon routes, with an isolated settings profile."""
import os
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QComboBox, QMenu, QPushButton, QWidget

from tests.command_windows.test_host import WindowCase
from ui.shell.ribbon import route_icon
from ui.selection.collectors import EDGES, FACES
from ui.tool_icons import _ACTION_ART, _SELECTION_ART, _VIEW_ART, registered
from ui.style import icon
from ui.selection import selection_art as art
from ui.parameters import method_art as methods, relation_art
from ui.sketch_tools import menus
from tests.tool_icons.test_tools import tone_mask, pixels, luminance
from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QIcon

def groups(dark):
    for group, entries in (("actions",_ACTION_ART),("selection",_SELECTION_ART),("view",_VIEW_ART)):
        yield group, {key:icon(key,dark) for key in entries}
    for group, entries in (("rule",art.RULES),("option",art.OPTIONS),("type",art.TYPES),
                           ("shortcut",art.SHORTCUTS),
                           ("scope",art.SCOPE),("surface",art.SURFACES),("curve",art.CURVES),("solid",art.SOLIDS)):
        yield group, {key:art._art(group,key,dark) for key in entries}
    for kind, table in methods.PLATES.items():
        yield kind, {key: methods.artwork(kind,key,dark) for key in table}
    yield "geometry", {key:methods.artwork("axis",key,dark) for key in methods.GEOMETRY}
    yield "constraint", {key:relation_art.artwork(key,dark) for key in relation_art.ART}
    yield "sketch", {key:menus.method_icon(key,dark) for key in menus._SYMBOLS}

def contrast(image,bg):
    values = bytes(image.constBits())
    passed = 0
    for i in range(0,len(values),4):
        r,g,b,a = values[i:i+4]
        if a < 48:
            continue
        mix = tuple(round((v*a+w*(255-a))/255) for v,w in zip((r,g,b),bg))
        lo,hi = sorted((luminance(mix),luminance(bg)))
        if (hi+.05)/(lo+.05) >= 3:
            passed+=1
    return passed


class Artwork(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_ordered_inputs_reuse_the_same_controls_in_narrow_dialogs(self):
        from ui.selection.selections import ObjectList
        panel = QWidget()
        box = ObjectList([("one", "First"), ("two", "Second")])
        box.setParent(panel)
        first, last, remove = box.order_buttons
        icons = [box.add_button, first, last, remove]
        for dark in (False, True, False):
            art.decorate_shortcuts(panel, dark)
            for control in icons:
                art.refresh_artwork(control, dark)
                self.assertFalse(control.icon().isNull(), control.accessibleName())
                self.assertTrue(control.toolTip())
            self.assertEqual(len({c.icon().cacheKey() for c in icons}), len(icons))
            self.assertEqual([c.text() for c in icons], ["", "", "", "Remove"])
            self.assertEqual(first.icon().cacheKey(), icon("earlier", dark).cacheKey())
        box.add_button.click()
        box.menu.setCurrentIndex(1)
        box.add_button.click()
        first.click()
        self.assertEqual(box.value(), ["two", "one"])
        last.click()
        remove.click()
        self.assertEqual(box.value(), ["one"])

    def test_distinct_geometry_contrast_and_dpi(self):
        # Keep the same 16px contrast and ink-mask screen used by the catalog.
        # A shared path across menus is intentional. Within a menu, each
        # method must remain distinguishable without relying on hue.
        for dark in (False,True):
            bg = QColor("#006487" if dark else "#ffffff").getRgb()[:3]
            for family, drawings in groups(dark):
                masks, renders = {}, set()
                for key, glyph in drawings.items():
                    ref = (family, key, dark)
                    self.assertFalse(glyph.isNull(), ref)
                    for size,scale in ((16,1.25),(24,1.5),(27,2.0),(32,3.0)):
                        pm = glyph.pixmap(QSize(size,size), scale)
                        self.assertEqual(pm.width(), round(size*scale), ref)
                        self.assertEqual(pm.height(), pm.width(), ref)
                        self.assertAlmostEqual(pm.devicePixelRatio(), scale, places=2, msg=ref)
                    image = pixels(glyph.pixmap(QSize(16,16),1.0))
                    data = bytes(image.constBits())
                    self.assertGreater(sum(data[3::4]), 255*16*16*.045, ref)
                    self.assertGreaterEqual(contrast(image,bg), 8, ref)
                    self.assertTrue(data not in renders, ref)
                    renders.add(data)
                    if not dark:
                        mask = tone_mask(image)
                        for other, old in masks.items():
                            difference = (mask ^ old).bit_count() / (mask | old).bit_count()
                            self.assertGreaterEqual(difference, .15, (ref,other))
                        masks[key] = mask

    def test_named_routes_and_unknown_guards(self):
        for key in ("full_screen","select_pointer","navigator_constraints","see_thru/Layers","fit_selection"):
            self.assertTrue(registered(key))
            self.assertFalse(icon(key).isNull())
        for key in ("missing_command","axis/no_such_method","constraint/no_such_relation",
                    "see_thru/unknown","extract_geometry/undefined","unknown/plane"):
            self.assertFalse(registered(key))
            self.assertTrue(icon(key).isNull())
            self.assertTrue(route_icon(key).isNull())
        self.assertTrue(art.rule_icon("Unknown rule").isNull())
        self.assertTrue(art.option_icon("Unknown option").isNull())
        self.assertTrue(art.filter_icon("Unknown type").isNull())
        self.assertEqual(route_icon("axis/offset").cacheKey(),methods.artwork("axis","offset",False).cacheKey())
        self.assertEqual(route_icon("geometry_point/Along curve",True).cacheKey(),
                         methods.artwork("point","Along curve",True).cacheKey())
        self.assertEqual(route_icon("extract_geometry/Parallel faces").cacheKey(),
                         art.rule_icon("Parallel faces").cacheKey())
        self.assertNotEqual(art.rule_icon("Feature").cacheKey(),
                            art.rule_icon("Feature",family="edge").cacheKey())
        self.assertEqual(art.rule_icon("Feature",family="explicit").cacheKey(),
                         art.rule_icon("Feature",family="edge").cacheKey())
        self.assertEqual(art.rule_icon("region_pick").cacheKey(),
                         art.rule_icon("Region Boundary").cacheKey())

    def test_decorating_makes_no_pick_and_preserves_item_data(self):
        for family, rules in (("edge",EDGES),("face",FACES)):
            box = QComboBox()
            for key, text in rules:
                box.addItem(text,key)
            box.setCurrentIndex(1)
            changes = []
            box.currentIndexChanged.connect(changes.append)
            box.activated.connect(changes.append)
            art.decorate_rules(box, family=family)
            for dark in (False,True,False):
                art.refresh_artwork(box,dark)
                self.assertEqual(box.currentIndex(), 1)
                self.assertFalse(changes)
                for i,(key,text) in enumerate(rules):
                    self.assertEqual((box.itemData(i),box.itemText(i)),(key,text))
                    self.assertFalse(box.itemIcon(i).isNull(), (family,key))
                    self.assertEqual(box.itemIcon(i).cacheKey(),art.rule_icon(key,dark,family=family).cacheKey())

    def test_shortcuts_preserve_explicit_icons_and_unrelated_buttons(self):
        panel = QWidget()
        explicit = QPushButton("Pick face", panel)
        explicit.setIcon(icon("plane"))
        untouched = QPushButton("Pick a different command", panel)
        named = QPushButton("Pick face", panel)
        named.setProperty("userLabel",True)
        translated = QPushButton("X平面を選択", panel)
        translated.setProperty("sourceCaption", "Pick X plane")
        explicit_id = explicit.icon().cacheKey()
        buttons = {key:QPushButton(key,panel) for key in art._SHORTCUT_ART}
        events = []
        translated.clicked.connect(events.append)
        art.decorate_shortcuts(panel)
        for dark in (False, True, False):
            for child in panel.findChildren(QPushButton):
                art.refresh_artwork(child,dark)
            self.assertTrue(untouched.icon().isNull())
            self.assertTrue(named.icon().isNull())
            self.assertEqual(explicit.icon().cacheKey(),explicit_id)
            self.assertEqual(translated.text(),"X平面を選択")
            self.assertEqual(translated.icon().cacheKey(),buttons["Pick X plane"].icon().cacheKey())
            for source, child in buttons.items():
                self.assertEqual(child.text(),source)
                self.assertFalse(child.icon().isNull(),source)
                expected = art._art(*art._SHORTCUT_ART[source],dark)
                self.assertEqual(child.icon().cacheKey(),expected.cacheKey(),source)
        self.assertFalse(events)


class LiveArtwork(WindowCase):
    def setUp(self):
        self.profile = TemporaryDirectory()
        self.addCleanup(self.profile.cleanup)
        home = patch.dict(os.environ, FREECAD_USER_HOME=self.profile.name)
        home.start()
        self.addCleanup(home.stop)
        super().setUp()
        self.w.resize(1490,870)
        self.pump()

    def check_menu(self, menu):
        for a in menu.actions():
            if not a.isSeparator():
                self.assertFalse(a.icon().isNull(), (menu.title(),a.text(),a.objectName()))
            if a.menu():
                self.check_menu(a.menu())

    def test_search_aliases_and_all_display_actions_survive_palette_switch(self):
        w = self.w
        model = w.finder.completer().model()
        initial = self.d.state(), self.d.depth
        for dark in (False,True):
            if dark:
                self.click(w.appearance.language_button)
                self.click(w.appearance.theme_button)
            self.assertEqual(w.tabs.dark,dark)
            seen = set()
            for i in range(model.rowCount()):
                idx = model.index(i,0)
                title = idx.data().lower()
                route = w.lookup[title]
                actual = idx.data(Qt.DecorationRole)
                self.assertFalse(actual.isNull(), (route,title))
                self.assertEqual(actual.cacheKey(),route_icon(route,dark).cacheKey(),(route,title))
                seen.add(route)
            self.assertEqual(seen,set(w.lookup.values()))
            for k in ("assembly","part","constraints"):
                self.assertEqual(w.resources.buttons[k].icon().cacheKey(),icon("navigator_"+k,dark).cacheKey())
            for key in ("standard","visibility"):
                menu = QMenu(w)
                w.view_menu(menu,key)
                self.check_menu(menu)
            toolbar = w.view_toolbar
            toolbar.rotation_options()
            for menu in (w.file_button.menu(),w.resources.options.menu(),toolbar.rotate_menu,
                         toolbar.fit_menu,toolbar.style_menu):
                self.check_menu(menu)
            for key, action in toolbar.visibility_actions.items():
                self.assertEqual(action.icon().cacheKey(),icon(key,dark).cacheKey())
            self.assertEqual(toolbar.fit_selected.icon().cacheKey(),icon("fit_selection",dark).cacheKey())
            for key, action in w.view.see_thru.actions.items():
                self.assertEqual(action.icon().cacheKey(),icon("see_thru/"+key,dark).cacheKey())
            self.assertEqual(initial,(self.d.state(),self.d.depth))

    def test_composite_picker_and_studio_spline_reuse_live_rule_shapes(self):
        w = self.w
        start = self.d.state(), self.d.depth
        for command in ("composite","studio_spline"):
            p = self.open(command)
            if command == "composite":
                boxes = [w.intent.rule]
                self.assertGreater(w.intent.rule.count(),3)
            else:
                boxes = [p.fields[k] for k in ("method","start_condition","end_condition","spacing_rule")]
                self.assertEqual(p.fields["points"].rowCount(),0)
            for _ in range(2):
                dark = w.tabs.dark
                for box in boxes:
                    for i in range(box.count()):
                        key = box.itemData(i)
                        expected = art.rule_icon(key,dark) if command=="composite" else art.spline_icon(key,dark)
                        self.assertFalse(expected.isNull(), (command,key))
                        self.assertEqual(box.itemIcon(i).cacheKey(),expected.cacheKey(), (command,key,dark))
                menu = QMenu(w)
                p.curve_context(menu,w.view.rect().center())
                self.check_menu(menu)
                self.click(w.appearance.theme_button)
            if command == "composite":
                self.click(w.intent.options)
                dialog = w.intent.source_row().options_dialog
                self.assertTrue(dialog.isVisible())
                for i in range(dialog.rule.count()):
                    self.assertEqual(dialog.rule.itemIcon(i).cacheKey(),w.intent.rule.itemIcon(i).cacheKey())
                dialog.reject()
            else:
                self.assertEqual(p.fields["points"].rowCount(),0)
            self.click(p.cancel)
            self.assertEqual(start,(self.d.state(),self.d.depth))

    def test_legacy_selection_controls_and_active_task_header(self):
        w = self.w
        for command in ("extract_geometry","sweep","through_curves","curve_mesh"):
            p = self.open(command)
            self.assertEqual(self.host.bar.options.icon().cacheKey(),icon(command,True).cacheKey())
            self.assertTrue(self.host.bar.options.menu() is not None)
            for _ in range(2):
                if command == "extract_geometry":
                    selector = p.fields["extract"]
                    for i in range(selector.count()):
                        key = selector.itemData(i)
                        self.assertFalse(selector.itemIcon(i).isNull(),key)
                        expected = route_icon(key if key=="mirror/Bodies" else "extract_geometry/"+key,w.tabs.dark)
                        self.assertEqual(selector.itemIcon(i).cacheKey(),expected.cacheKey(),key)
                elif command == "sweep":
                    for i in range(p.guide_rule.count()):
                        self.assertFalse(p.guide_rule.itemIcon(i).isNull())
                    self.assertFalse(p.pick_guide.icon().isNull())
                elif command == "through_curves":
                    self.assertFalse(p.pick_sections.icon().isNull())
                else:
                    for pick in p.edge_collectors.values():
                        self.assertFalse(pick.icon().isNull())
                self.click(w.appearance.theme_button)
            self.click(p.cancel)

    def test_point_xy_pick_survives_method_rebuild_and_recolor(self):
        before = self.d.state(), self.d.depth
        p = self.open("point")
        for method, lang, theme in (("wcs", "en", "light"), ("xyz", "ja", "dark"),
                                    ("wcs", "ja", "light"), ("xyz", "en", "dark")):
            with self.subTest(method=method, language=lang, theme=theme):
                self.w.appearance.apply(lang, theme)
                self.pump()
                index = p.mode.findData(method)
                self.assertGreaterEqual(index, 0)
                p.mode.setCurrentIndex(index)
                self.pump()
                button = p.cursor_pick
                self.assertFalse(button.icon().isNull())
                expected = art.filter_icon("point", dark=theme == "dark")
                self.assertEqual(button.icon().cacheKey(), expected.cacheKey())
                self.click(button)
                self.assertTrue(button.isChecked())
                self.click(button)
                self.assertFalse(button.isChecked())
        self.click(p.cancel)
        self.assertEqual(before, (self.d.state(), self.d.depth))

    def test_pick_shortcuts_respond_to_theme_and_keep_the_original_action(self):
        before = self.d.state(), self.d.depth
        p = self.open("pocket")
        pairs = ((p.x_button,"x_plane"), (p.y_button,"y_plane"))
        for dark in (False, True):
            if dark:
                self.click(self.w.appearance.theme_button)
                self.click(self.w.appearance.language_button)
            for button,key in pairs:
                self.assertEqual(button.icon().cacheKey(),art._art("shortcut",key,dark).cacheKey())
                self.assertGreaterEqual(button.width(),button.sizeHint().width())
                p.scroll.ensureWidgetVisible(button)
                self.pump()
                self.click(button)
                self.assertEqual(p.cut_pick,key)
            self.assertEqual(before, (self.d.state(), self.d.depth))
        self.click(p.cancel)
        self.assertIsNone(self.w.editor)
        self.assertEqual(before, (self.d.state(), self.d.depth))

    def test_timeline_and_ribbon_use_vectors_including_disabled_state(self):
        w = self.w
        timeline = w.part_nav.timeline
        for dark in (False,True):
            if dark:
                self.click(w.appearance.theme_button)
            disabled = set()
            for control, key in ((timeline.first,"first_feature"),(timeline.previous,"previous_feature"),
                                 (timeline.next,"next_feature"),(timeline.end,"last_feature")):
                self.assertFalse(control.isEnabled())
                self.assertFalse(control.text())
                self.assertEqual(control.icon().cacheKey(),icon(key,dark).cacheKey())
                pix = control.icon().pixmap(QSize(16,16),1.0,QIcon.Disabled)
                disabled_image = pixels(pix)
                bg = QColor("#1f3443" if dark else "#edf2f5").getRgb()[:3]
                self.assertGreaterEqual(contrast(disabled_image,bg),8,key)
                rgba = bytes(disabled_image.constBits())
                self.assertGreater(sum(rgba[3::4]),255*8)
                disabled.add(rgba)
            self.assertEqual(len(disabled),4)
            for glyph in ("ribbon_minimize","ribbon_expand"):
                self.assertEqual(w.minimize_ribbon.icon().cacheKey(),icon(glyph,True).cacheKey())
                self.click(w.minimize_ribbon)
            self.assertTrue(w.ribbon.isVisible())
