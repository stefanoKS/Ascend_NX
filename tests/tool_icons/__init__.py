"""The launcher supports this package as well as individual test selectors."""


def load_tests(loader, tests, pattern):
    """Support both explicit package selection and full unittest discovery."""
    from pathlib import Path

    return loader.discover(str(Path(__file__).parent), pattern=pattern or "test*.py",
                           top_level_dir=str(Path(__file__).parents[2]))
