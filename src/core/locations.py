"""Locations shared by an installed build and a source checkout."""
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1]
ROOT = SOURCE.parent
