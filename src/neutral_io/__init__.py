"""Neutral geometry transfer, with millimetres as the model-space length unit."""

from contextlib import contextmanager
import os
from pathlib import Path
from tempfile import TemporaryDirectory


UNITS = {"mm": 1.0, "in": 25.4, "cm": 10.0, "m": 1000.0, "ft": 304.8, "um": 0.001}


def factor(unit):
    if unit not in UNITS:
        raise ValueError("Choose the length unit of the coordinates")
    return UNITS[unit]


def input_path(path):
    source = Path(path).absolute()
    if not source.is_file() or not 0 < source.stat().st_size <= 64 * 1024 * 1024:
        raise ValueError("Choose a nonempty geometry file up to 64 MiB")
    return source


@contextmanager
def staging(path, suffix):
    """Only publish an exchange file after its geometry has been read back."""
    output = Path(path).absolute()
    with TemporaryDirectory(dir=output.parent, prefix=".geometry-") as folder:
        stage = Path(folder) / ("transfer" + suffix)
        yield stage
        with stage.open("rb+") as handle:
            os.fsync(handle.fileno())
        os.replace(stage, output)
