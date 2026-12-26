"""Windows setup must work from a clean copy without touching the user's desktop."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import os
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from verification.installer_pin import digest
from verification.snapshot import ROOT, sources

STAGE = runpy.run_path(str(ROOT / "bat/setup/stage.py"))


class InstallationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Ascend NX ")
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name).resolve() / "source"
        self.builds = self.source.parent / "application"
        for path in (*[f"src/{p}/__init__.py" for p in STAGE["PACKAGES"]], *STAGE["ASSETS"]):
            file = self.source / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(path.encode("utf8"))

    def install(self):
        return STAGE["install"](self.source, self.builds)

    def test_download_pin_covers_paths_and_bytes_independent_of_repacking(self):
        def checksum(entries, method=ZIP_STORED):
            stream = BytesIO()
            with ZipFile(stream, "w", compression=method) as output:
                for name, data in entries:
                    output.writestr("source/" + name, data)
            with ZipFile(stream) as archive:
                return digest(archive, "source/")

        files = [("src/ui/main.py", b"sample"), ("bat/setup/Setup.ps1", b"setup")]
        expected = checksum(files)
        self.assertEqual(expected, checksum(files[::-1], ZIP_DEFLATED))
        for item in [("src/ui/run.py", b"sample"), ("src/ui/main.py", b"other")]:
            self.assertNotEqual(expected, checksum([item, files[1]]))
        self.assertNotEqual(expected, checksum(files[:1]))
        for path in ("../extra", "src/UI/main.py", "app:extra"):
            with self.assertRaisesRegex(ValueError, "Unsupported Windows"):
                checksum(files + [(path, b"other")])

    def test_real_build_is_complete_in_the_frozen_source(self):
        packages = {p.name for p in (ROOT / "src").iterdir() if (p / "__init__.py").is_file()}
        self.assertEqual(packages, set(STAGE["PACKAGES"]))
        frozen = set(sources(ROOT))
        paths = set(Path(p) for p in STAGE["manifest"](ROOT))
        self.assertLessEqual(paths, frozen)
        self.assertTrue({"src/core/product.py", "src/ui/main.py", "bat/Launch.pyw"} <= {p.as_posix() for p in paths})
        self.assertEqual({p.as_posix() for p in paths if p.suffix == ".step"},
                         {"examples/Guide.step", "examples/IndexSet.step", "examples/LinearStage.step"})

    def test_stage_excludes_user_data_and_reuses_only_verified_files(self):
        for relative in ["local-models/project.FCStd", ".runtime/profile/secret.py",
                         "examples/private.step", "src/ui/secret.txt", "bat/user.bat"]:
            hidden = self.source / relative
            hidden.parent.mkdir(exist_ok=True, parents=True)
            hidden.write_text("personal data", encoding="utf8")
        target = self.install()
        self.assertEqual(self.install(), target)
        self.assertEqual(list(self.builds.iterdir()), [target])
        self.assertNotIn(b"personal data", [p.read_bytes() for p in target.rglob("*") if p.is_file()])
        local = target / "src/ui/__init__.py"
        local.write_bytes(b"personal edits")
        with self.assertRaisesRegex(FileExistsError, "modified"):
            self.install()
        self.assertEqual(local.read_bytes(), b"personal edits")

    def test_missing_source_and_changed_copy_leave_no_build(self):
        with patch.object(STAGE["shutil"], "copyfile", lambda src, dst: dst.write_bytes(b"changed")):
            with self.assertRaisesRegex(RuntimeError, "differ"):
                self.install()
        self.assertEqual(list(self.builds.iterdir()), [])
        (self.source / "src/core/__init__.py").unlink()
        with self.assertRaisesRegex(ValueError, "Missing core"):
            self.install()
        self.assertEqual(list(self.builds.iterdir()), [])

    def test_new_build_preserves_the_previous_installation(self):
        old = self.install()
        previous = old / "src/ui/__init__.py"
        original = sha256(previous.read_bytes()).digest()
        (self.source / "src/ui/__init__.py").write_bytes(b"new release")
        new = self.install()
        self.assertNotEqual(old, new)
        self.assertEqual(sha256(previous.read_bytes()).digest(), original)
        self.assertEqual((new / "src/ui/__init__.py").read_bytes(), b"new release")
        self.assertEqual(len(list(self.builds.iterdir())), 2)

    @unittest.skipUnless(os.name == "nt", "requires Windows command interpreter")
    def test_single_file_honours_offline_before_fetching_anything(self):
        downloads = self.builds.parent / "One download & nothing else"
        downloads.mkdir()
        target = downloads / "Install.bat"
        target.write_bytes((ROOT / "bat/Install.bat").read_bytes())
        cmd = Path(os.environ["SystemRoot"]) / "System32/cmd.exe"
        for flag in ("-Offline", "-LinkHere"):
            with self.subTest(option=flag):
                result = subprocess.run(
                    [str(cmd), "/d", "/c", "Install.bat", "-Quiet", flag],
                    cwd=downloads, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    timeout=15, creationflags=subprocess.CREATE_NO_WINDOW,
                    env={**os.environ, "HTTPS_PROXY": "http://127.0.0.1:1", "NO_PROXY": ""},
                )
                self.assertEqual(result.returncode, 2)
                self.assertIn(b"No download was attempted", result.stdout)
                self.assertEqual(list(downloads.iterdir()), [target])

    @unittest.skipUnless(os.name == "nt", "requires Windows PowerShell and WPF")
    def test_welcome_window_and_offline_failure_paths(self):
        system = Path(os.environ["SystemRoot"]) / "System32"
        ps = system / "WindowsPowerShell/v1.0/powershell.exe"
        result = subprocess.run(
            [str(ps), "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass",
             "-File", str(ROOT / "verification/check_installer.ps1")],
            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        self.assertEqual(result.returncode, 0, result.stdout.decode("utf8", errors="replace"))
        self.assertIn(b"background failure reaches the welcome window", result.stdout)
