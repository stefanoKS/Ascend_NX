"""Pin the single-file Windows installer to a reviewed Git source revision."""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "bat/Install.bat"


def digest(archive, prefix=""):
    """Hash paths and bytes independently of ZIP metadata and compression."""
    lines = []
    names = set()
    for item in archive.infolist():
        if item.is_dir():
            continue
        if not item.filename.startswith(prefix):
            raise ValueError("Unexpected top-level directory")
        path = item.filename[len(prefix):]
        if (not path.isascii() or any(c in path for c in "\n\r\\:=")
                or any(part in ("", ".", "..") for part in path.split("/"))
                or path.lower() in names):
            raise ValueError(f"Unsupported Windows package path {path!r}")
        names.add(path.lower())
        lines.append(path + "=" + sha256(archive.read(item)).hexdigest().upper())
    if not lines:
        raise ValueError("Empty package")
    return sha256("\n".join(sorted(lines)).encode("utf8")).hexdigest()


def pin(revision):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT)

    commit = git("rev-parse", "--verify", "--end-of-options", revision + "^{commit}").decode("ascii").strip()
    if not re.fullmatch("[0-9a-f]{40}", commit):
        raise ValueError("Expected an immutable Git commit")
    with ZipFile(BytesIO(git("archive", "--format=zip", commit))) as archive:
        for required in ("bat/setup/Setup.ps1", "bat/Launch.pyw", "runtime/setup.ps1", "src/ui/main.py"):
            archive.getinfo(required)
        return commit, digest(archive)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision", help="Commit containing the complete reviewed application")
    parser.add_argument("--write", action="store_true", help="Replace both pins in bat/Install.bat")
    args = parser.parse_args()
    commit, checksum = pin(args.revision)
    content = INSTALLER.read_text(encoding="ascii")
    for variable, value in (("ASCEND_REVISION", commit), ("ASCEND_SHA256", checksum)):
        print(variable, value)
        content, n = re.subn(rf'(?m)^set "{variable}=[0-9a-f]+"$', f'set "{variable}={value}"', content)
        if n != 1:
            raise ValueError(f"Expected exactly one {variable} assignment")
    if args.write:
        INSTALLER.write_bytes(content.replace("\n", "\r\n").encode("ascii"))


if __name__ == "__main__":
    main()
