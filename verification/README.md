# Verification tools

**26 December 2026 · Holiday handoff.** The [U8 record](../docs/usability/evidence/U8.json) identifies the reviewed build. These instructions are for an authorized restart. Use the pinned runtime from the project root. Keep private inputs and temporary results in ignored folders. See the [acceptance plan](../docs/ACCEPTANCE.md) and [current results](../docs/VALIDATION.md) for the limits of each check.

| Purpose | Entry point | Result |
| --- | --- | --- |
| Regression | `.\run.cmd test` | Runs the [test suite](../tests/README.md) in an isolated profile. |
| UI routes | `.\run.cmd check-ui .runtime\ui-review.json` | [Interaction checks](interactions.py) cover command discovery, menu routes, toolbar dispatch, open and cancel cycles, and six right-click contexts. |
| Part authoring | `.\run.cmd benchmark-base .runtime\part-review.json` | [Part trials](base_trials.py) check panel opening, available initial commits with undo, saved geometry and edit preview after reopen, and independent extraction. |
| Continuous use | `.\run.cmd walkthrough --short` | Warm-up and one W0–W6 trial. The short run leaves the published result unchanged. The full `.\run.cmd walkthrough` runs five trials and writes to `docs/evidence` in its source tree. |
| Private offline copy | `.\run.cmd package` | Produces a ZIP and SHA-256 in `dist`. Run `.\run.cmd package --verify-only` in a disposable copy containing the archive and checksum. This writes a local offline report. Keep the ZIP outside Git. |
| Installed experience | `powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File .\verification\check_installer.ps1 -Full` | Uses disposable desktop shortcuts and a local runtime archive. Covers setup, rejection, repair and launches. |
| Surface exchange | `.\run.cmd check-surfaces .runtime\five-tools --prepare` | Builds five test features and prepares a STEP file. The comparison needs a matching `Returned.step` and the same command without `--prepare`. [U8](../docs/usability/evidence/U8-surface.json) identifies the archived input and its scope. |
| Installer version | [installer_pin.py](installer_pin.py) | Pins the paths and contents of a reviewed Git commit. Follow the [publication procedure](../HANDOVER.md#installation-and-updates). |
| Appearance | [desktop_icon.py](desktop_icon.py) | Creates the PNG and multi-size ICO from [the original vector mark](../src/ui/branding.py) with the pinned Qt renderer. |

[Snapshot](snapshot.py) defines the inputs for a source fingerprint. [Portable packaging](portable.py) checks the package list. The [review builder](../docs/usability/publish.py) produces the HTML reports. Some full measurement commands replace published evidence. Run those in an isolated copy until the lead accepts the new report.

### Evidence handling

Use new output filenames for each run. The interaction check refuses an existing destination. An empty optional argument can send a report to its default path. Preserve published U4, B0, B1, I0, C0 and U8 evidence. Run full `verify`, walkthrough, package verification and external exchange in isolated trees. Retain the exact source fingerprint, complete verbose log, exit status, independent discovery order, runtime versions and input scope. The log stays private. Only sanitized summaries go into the review.

The [U8 comparison generator](../docs/usability/build_command_review.py) reads matching UI and part snapshots. The [test browser generator](../docs/usability/build_checks.py) checks the recorded test list, source and log hash. Follow [publication steps](../docs/usability/GATES.md#review-package). Treat a same-PC offline check and the independent T14 test separately.

## Repeat the display checks

The 31 modules listed for each scale exercise the command windows, selection, viewport, navigator, sketch and assembly examples. The same 238 tests run at both scales. The U8 record includes the observed Qt device pixel ratio and logical display size. The screens are simulated. A physical screen and an operator are still required to compare mouse timing, font rendering and monitor changes.

From the project root in PowerShell, after setup, run the example below. It starts a fresh process with an isolated profile for each scale and leaves desktop display preferences alone. It uses a relative Qt configuration path because the plugin treats a drive letter separator as an option delimiter on Windows. Check each test count and make sure both runs report `OK` with no skips.

```powershell
@'
from pathlib import Path
from tempfile import TemporaryDirectory
import json, os, subprocess, sys

suites = json.loads(Path("docs/usability/evidence/U8.json").read_text("utf-8"))["suites"]
fc = Path(sys.executable).parent.parent
plugins = fc / "lib/qt6/plugins"
checks = Path(".runtime/checks")
checks.mkdir(parents=True, exist_ok=True)
for key in ("150%", "200%"):
    case = suites[key]
    width, height = case["pixels"]
    with TemporaryDirectory(dir=checks) as folder:
        home = Path(folder).resolve()
        config = home / "screen.json"
        screen = dict(name="Review", x=0, y=0, width=width, height=height,
                      logicalDpi=96, logicalBaseDpi=96, dpr=1.0)
        config.write_text(json.dumps(dict(screens=[screen])), encoding="utf-8")
        rel = config.relative_to(Path.cwd()).as_posix()
        env = dict(os.environ, PATH=str(fc / "bin") + os.pathsep + os.environ["PATH"],
                   FREECAD_USER_HOME=str(home), APPDATA=str(home), LOCALAPPDATA=str(home),
                   QT_PLUGIN_PATH=str(plugins), QT_QPA_PLATFORM_PLUGIN_PATH=str(plugins / "platforms"),
                   QT_QPA_PLATFORM="offscreen:configfile=" + rel, QT_SCALE_FACTOR=str(case["scale"]))
        print(key, width, height, case["tests"], "expected tests", flush=True)
        subprocess.run([sys.executable, "-IB", "runtime/entry.py", "verification.testing",
                        "test", *case["modules"]], env=env, check=True)
'@ | & '.\.runtime\FreeCAD_26.3-Windows-x86_64\bin\python.exe' -IB -X utf8 -
if ($LASTEXITCODE) { throw "Display verification failed" }
```
