"""Opt-in Qt captures. Set ASCEND_ICON_EVIDENCE to a private output directory."""
from math import ceil
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import skipUnless
from unittest.mock import patch

import FreeCAD
import Part
import PySide6
from PySide6.QtCore import Qt, QRect, QSize, qVersion
from PySide6.QtGui import QColor, QFont, QFontDatabase, QImage, QPainter
from tests.command_windows.test_host import WindowCase
from tests.surface_options.test_thicken_options import body

from ui.tool_icons import gallery_data
from ui.window import NAMES, TABS
from .test_selection_art import groups
from .render_audit import sheet


def comparison(path, sections, columns=5):
    """Draw both real palettes, with stable identifiers for spotting regressions."""
    width, height = 300, 68
    rows = sum(1 + ceil(len(light)/columns) for _,light,_ in sections)
    page = QImage(width*columns, height*rows, QImage.Format_ARGB32_Premultiplied)
    page.fill(QColor("#f2f6fa"))
    pen = QPainter(page)
    try:
        small = QFont("Segoe UI")
        small.setPixelSize(13)
        large = QFont("Segoe UI")
        large.setPixelSize(18)
        large.setBold(True)
        top = 0
        for title, light, dark in sections:
            pen.setFont(large)
            pen.setPen(QColor("#123a53"))
            pen.drawText(14,top+43,title)
            pen.setFont(small)
            pen.drawText(page.width()-290,top+42,"Light and dark    ·    16 px    ·    24 px    ·    32 px")
            top += height
            for i, key in enumerate(light):
                x, y = width*(i%columns), top + height*(i//columns)
                for j, (palette,tint) in enumerate(((light,"#ffffff"),(dark,"#1f3443"))):
                    left = x + width//2*j
                    pen.fillRect(left+2,y,width//2-2,42,QColor(tint))
                    for size in (16,24,32):
                        left += 19
                        picture = palette[key].pixmap(QSize(size,size),1.0)
                        pen.drawPixmap(left,y+(42-size)//2,picture)
                        left += size
                pen.setPen(QColor("#264657"))
                pen.drawText(QRect(x,y+43,width,21),Qt.AlignCenter,key.replace("_"," "))
            top += ceil(len(light)/columns)*height
    finally:
        pen.end()
    if not page.save(str(path)):
        raise OSError(path)


@skipUnless(os.environ.get("ASCEND_ICON_EVIDENCE"), "Set ASCEND_ICON_EVIDENCE for optional captures")
class Evidence(WindowCase):
    def setUp(self):
        self.dest = Path(os.environ["ASCEND_ICON_EVIDENCE"]).resolve()
        self.dest.mkdir(exist_ok=True, parents=True)
        profile = TemporaryDirectory()
        self.addCleanup(profile.cleanup)
        home = patch.dict(os.environ,FREECAD_USER_HOME=profile.name)
        home.start()
        self.addCleanup(home.stop)
        if "WINDIR" in os.environ:
            for font in ("segoeui.ttf","meiryo.ttc","YuGothR.ttc"):
                QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / font))
        super().setUp()
        self.w.resize(1570,920)
        self.pump()

    def shot(self, key, widget):
        self.pump()
        self.assertTrue(widget.isVisible(), key)
        self.assertTrue(widget.grab().save(str(self.dest/(key+".png"))), key)

    def popup(self, key, box):
        box.showPopup()
        self.pump()
        self.shot(key,box.view().window())
        box.hidePopup()
        self.pump()

    def test_static_catalogs_and_live_windows(self):
        w = self.w
        sample = body(self.d,Part.makeBox(40,25,12))
        w.sync()
        w.select(sample)
        w.view.fit()
        self.pump()
        data = {"FreeCAD":".".join(FreeCAD.Version()[:3]), "Python":sys.version.split()[0],
                "PySide6":PySide6.__version__, "Qt":qVersion(), "platform":self.app.platformName(),
                "commands":len(NAMES), "ribbon":len({k for groups_ in TABS.values()
                                                      for row in groups_ for k in row.split()}),
                "search_routes":len(set(w.lookup.values())), "search_titles":len(w.lookup)}
        light, dark = dict(groups(False)), dict(groups(True))
        data["additional"] = {k:len(items) for k,items in light.items()}
        print(data)
        (self.dest/"inventory.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
        for page, keys in {
                "selection-rules":("rule","option"),
                "filter-types":("type","scope","surface","curve","solid"),
                "datum-methods":("plane","axis","point","csys","wcs","geometry"),
                "sketch-and-assembly":("sketch","constraint"),
                "display-actions":("view","selection","actions"),
        }.items():
            comparison(self.dest/(page+".png"),[(key.title(),light[key],dark[key]) for key in keys])
        commands = [entry["id"] for entry in gallery_data()]
        for theme in ("light","dark"):
            for i in range(0,len(commands),120):
                sheet(self.dest/f"catalog-{theme}-{i//120+1}.png",commands[i:i+120],10,(16,24,32),theme=="dark")
            w.appearance.apply("en",theme)
            self.pump()
            self.shot(f"{theme}-timeline-disabled",w.part_nav.timeline)
            self.shot(f"{theme}-ribbon-minimize",w.minimize_ribbon)
            self.click(w.minimize_ribbon)
            self.shot(f"{theme}-ribbon-expand",w.minimize_ribbon)
            self.click(w.minimize_ribbon)
            for name in ("composite","thicken","law_extension","studio_spline","sketch"):
                w.select(sample if name in ("thicken","law_extension") else "")
                p = self.open(name)
                if name == "sketch":
                    w.command("arc")
                    self.pump()
                    self.shot(f"{theme}-sketch",w)
                    self.popup(f"{theme}-arc-methods",p.method)
                elif name == "studio_spline":
                    self.shot(f"{theme}-studio-spline",self.host)
                    self.popup(f"{theme}-spline-g",p.fields["start_condition"])
                else:
                    self.shot(f"{theme}-{name}-toolbar",w.intent)
                    self.popup(f"{theme}-{name}-rules",w.intent.rule)
                    self.shot(f"{theme}-{name}-task",self.host)
                    if name == "composite":
                        self.shot(f"{theme}-{name}-window",w)
                    self.click(w.intent.options)
                    dialog = w.intent.source_row().options_dialog
                    if dialog.rule:
                        index = dialog.rule.findData("Tangent faces" if name=="thicken" else "Tangent")
                        if index >= 0:
                            dialog.rule.setCurrentIndex(index)
                    self.shot(f"{theme}-{name}-options",dialog)
                    dialog.reject()
                self.pump()
                w.cancel()
                self.pump()
        w.appearance.apply("ja","dark")
        self.open("thicken")
        self.shot("ja-dark-thicken",self.host)
        self.popup("ja-dark-face-rules",w.intent.rule)
