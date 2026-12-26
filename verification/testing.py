"""Forward every test selector supplied to run.cmd, including names after %9."""
# isort: skip_file
import FreeCAD  # noqa: F401
import sys
import unittest

if __name__=="__main__":
    unittest.main(module=None,argv=[sys.argv[0],"-v",*sys.argv[2:]])
