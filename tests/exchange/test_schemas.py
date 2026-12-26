"""F014 header parsing. Independent NX geometry results live in the evidence report."""
import tempfile
from pathlib import Path
from unittest import TestCase
import re

import FreeCAD  # noqa: F401
import Part
from exchange._p21 import Table


class Schemas(TestCase):
    def test_known_application_protocol_identifiers(self):
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/"part.stp"
            Part.makeBox(10,20,30).exportStep(str(file))
            original=file.read_text(encoding="latin1")
            for key,expected in (
                ("AP203_CONFIGURATION_CONTROLLED_3D_DESIGN_OF_MECHANICAL_PARTS_AND_ASSEMBLIES_MIM_LF { 1 0 10303 403 2 1 2}","AP203"),
                ("AP242_MANAGED_MODEL_BASED_3D_ENGINEERING_MIM_LF { 1 0 10303 442 1 1 4 }","AP242"),
                ("CONFIG_CONTROL_DESIGN","AP203"),
                ("AUTOMOTIVE_DESIGN","AP214"),
                ("WRONG_SCHEMA",None)):
                file.write_text(re.sub(r"FILE_SCHEMA\s*\(.*?;",f"FILE_SCHEMA (('{key}'));",original,flags=re.S),encoding="latin1")
                if expected:
                    self.assertEqual(Table(file).schema,expected)
                else:
                    with self.assertRaisesRegex(ValueError,"STEP AP203"):
                        Table(file)
