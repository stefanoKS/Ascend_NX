"""Run full discovery and focused selectors with the same CAD initialization."""
# isort: skip_file
import FreeCAD  # noqa: F401  Register Part before loading the first test module.
import sys
import unittest


if __name__ == "__main__":
    # run.cmd passes the word "test" before any requested module names.
    selectors = sys.argv[2:]
    arguments = ["-v", *selectors] if selectors else ["discover", "-v"]
    unittest.main(module=None, argv=[sys.argv[0], *arguments])
