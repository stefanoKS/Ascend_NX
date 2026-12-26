"""Copy only application modules and public examples into an immutable build."""
from hashlib import sha256
from pathlib import Path
import os
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
PACKAGES = (
    "additive", "analysis_tools", "annotations3d", "assembly", "automation_api",
    "cam_review", "composites", "core", "curve_tools", "detailing", "direct",
    "exchange", "faceted", "forming", "immersive", "lightweight", "machining",
    "modeling", "modules", "neutral_io", "pcb", "revisions", "routing", "sheetmetal",
    "sketching", "structures", "studies2d", "tooling", "ui",
)
ASSETS = (
    "bat/Launch.pyw", "bat/AscendNX.ico", "bat/AscendNX.png", "bat/GettingStarted.html",
    "examples/Guide.step", "examples/IndexSet.step", "examples/LinearStage.step",
    "runtime/README.md",
)


def files(source):
    for package in PACKAGES:
        root = source / "src" / package
        if not (root / "__init__.py").is_file():
            raise ValueError(f"Incomplete source. Extract the full download. Missing {package}.")
        yield from sorted(root.rglob("*.py"))
    yield from (source / name for name in ASSETS)


def manifest(source):
    result = {}
    for path in files(source):
        if not path.is_file() or path.resolve() != path or path.is_symlink():
            raise ValueError(f"Missing file or unsupported link in the application. Check {path.name}.")
        result[path.relative_to(source).as_posix()] = sha256(path.read_bytes()).hexdigest()
    return result


def install(source, destination):
    source = source.resolve()
    destination = destination.resolve()
    entries = manifest(source)
    digest = sha256()
    for path, value in sorted(entries.items()):
        digest.update(f"{path}\0{value}\n".encode("utf8"))
    name = digest.hexdigest()[:16]
    destination.mkdir(parents=True, exist_ok=True)
    build = destination / name
    if build.exists():
        # A retry should never clobber a modified copy or an owner's extra files.
        if (build.is_dir() and not build.is_symlink() and build.resolve() == build
                and {p.relative_to(build).as_posix() for p in build.rglob("*") if p.is_file()} == set(entries)
                and manifest(build) == entries):
            return build
        raise FileExistsError(f"Existing build {name} has been modified. Keep your files and choose another folder.")
    with tempfile.TemporaryDirectory(dir=destination, prefix="new-") as folder:
        staging = Path(folder) / "application"
        for relative in entries:
            target = staging / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / relative, target)
        if manifest(staging) != entries:
            raise RuntimeError("The copied files differ from the source. Close other writers and try again.")
        os.rename(staging, build)
    return build


if __name__ == "__main__":
    # The output is just the ASCII directory name for Windows PowerShell 5.1.
    print(install(ROOT, Path(sys.argv[1])).name)
