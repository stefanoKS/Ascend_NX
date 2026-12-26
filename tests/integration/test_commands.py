"""Open the whole modeling catalog through the dispatcher in two states.

This is a constructor, diagnostic and Cancel test. Successful geometry and the
per-command recovery paths belong in the respective feature suites.
"""
import sys
import traceback
import unittest
from unittest.mock import patch

from PySide6.QtCore import QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication

from ui import catalog
from ui.window import Window


class Commands(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.w=Window()
        self.addCleanup(self.dispose)

    def dispose(self):
        w=self.w
        w.cancel()
        w.doc.saved=w.doc.state()
        w.close()
        w.deleteLater()
        self.flush()

    def flush(self):
        self.app.processEvents()
        QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)

    def sweep(self,groups):
        w=self.w
        d=w.doc
        start=d.state(),d.depth,d.work
        for group in groups:
            for op in group:
                with self.subTest(op=op):
                    errors=[]
                    def caught(*args):
                        errors.append("".join(traceback.format_exception(*args)))
                    try:
                        with patch.object(sys,"excepthook",caught):
                            w.command(op)
                            self.flush()
                            editor=w.editor
                            self.assertIsNotNone(editor,w.prompt.text())
                            self.assertEqual(editor.kind,op)
                            if op in catalog.PART_COMMANDS:
                                self.assertTrue(editor.feedback.text().strip())
                                self.assertEqual(editor.change is not None,editor.ok.isEnabled())
                            editor.cancel.click()
                            self.flush()
                            self.assertIsNone(w.editor)
                        self.assertEqual(errors,[])
                        self.assertEqual((d.state(),d.depth,d.work),start)
                    finally:
                        w.cancel()

    def modeling(self):
        self.sweep([catalog.PART_COMMANDS,catalog.GEOMETRY_COMMANDS,
                    catalog.ANALYSIS_COMMANDS,catalog.SHEET_COMMANDS,catalog.COMPOSITE_COMMANDS,catalog.ADDITIVE_COMMANDS,
                    catalog.ANNOTATION_COMMANDS,catalog.NEUTRAL_COMMANDS,catalog.FACET_COMMANDS,catalog.ROUTING_COMMANDS,catalog.STRUCTURE_COMMANDS])

    def test_blank(self):
        self.modeling()

    def test_selected_body(self):
        w=self.w
        uid=w.doc.create("block","Stock",length=40,width=30,height=10)
        w.sync()
        w.select(uid)
        self.modeling()

    def test_guide_panels(self):
        from core.guide import guide
        self.w.replace(guide())
        d=self.w.doc
        uid=next(p for p,c in d.model.occurrences.items() if c["name"]=="Pin-L")
        self.w.select(uid)
        actions={"work_part","parent_part","display_part","make_displayed","display_back","fix",
                 "synchronize","parts_list","clearance","freedom"}
        self.sweep([[op for op in catalog.ASSEMBLY_COMMANDS if op not in actions],
                    catalog.LIBRARY_COMMANDS,["named_views","layers","appearance","reference_sets",
                    "assign_reference_set","find_component","compare_assemblies","clip_section","lighting"]])
