# Verification tools

**27 December 2026 · U21 handoff.** The [U21 record](../docs/usability/evidence/U21.json) identifies the reviewed build. Use the pinned runtime from the project root. Keep private inputs and temporary results in ignored folders. See the [acceptance plan](../docs/ACCEPTANCE.md) and [current results](../docs/VALIDATION.md) for the limits of each check.

| Purpose | Entry point | Result |
| --- | --- | --- |
| Regression | `.\run.cmd test` | Runs the [test suite](../tests/README.md) in an isolated profile. |
| U21 evidence audit | `python -IB -X utf8 docs/usability/audit_u21.py --git-archive` | [Check](../docs/usability/audit_u21.py) the checkout, pinned Git archive, installer, recorded tests, report data and captures against the U21 index. Use a clone with the program commit available locally. This does not rerun the tests. |
| U21 single part | `python -IB -X utf8 docs/usability/check_part_flow.py` | [Replay](../docs/usability/check_part_flow.py) the datum, tangent, sketch return, spline, sheets, restoration, history, native and STEP reopens. Also exercise Extend Sheet on the same three screens. |
| U21 from New Model | `python -IB -X utf8 docs/usability/check_new_model.py` | Start in the actual template dialog for each [window and scale](../docs/usability/evidence/U21-new-model.json). Preserve the automatic camera. Check the radius and stroke against pixel rounding, then both sheets against measured length × 5 mm. |
| Typed dimensions | `python -IB -X utf8 docs/usability/check_new_model.py --typed` | Repeat the seven windows and [type 20](../docs/usability/evidence/U21-typed.json) for both diameter and length. Confirm each point with Enter and check the flat sheet area after native reopen. |
| Stationary contacts | `python -IB -X utf8 docs/usability/check_new_model.py --contacts` | [Check five fixed pixels](../docs/usability/U21-WALK.html#contacts) on a 2,560 × 1,440 virtual screen at 175%. Match move, press and release before checking the endpoint, saved relation, undo and redo. |
| Profile and Polyline | `python -IB -X utf8 docs/usability/check_new_model.py --chain` | [Type two legs](../docs/usability/U21-PATHS.html) at 0° and 90°. Verify open termination, hover, the pixel comparison, End, area, undo and native reopen at 1366 × 768 and 1280 × 720. |
| U21 illustrated inputs | `python -IB -X utf8 docs/usability/check_pick_targets.py` | Capture the [19 marked targets](../docs/usability/U21-WALK.html) before each press. Compare the generated 48 clicks and seven hovers to the [stored positions](../docs/usability/evidence/U21-targets.json). |
| Open-section wall | Included in `check_part_flow.py` | [Compare](../docs/usability/wall_flow.py) the 100 mm² sheet, invalid solid, Cancel, new command, zero thickness, 100 mm³ solid wall, undo and native reopen. See [the actual readouts](../docs/usability/U21-PATHS.html#wall). |
| Signed open walls | `python -IB -X utf8 docs/usability/check_offset_reference.py` | [Replay 14 NXOpen measurements](../docs/usability/evidence/U21-offsets.json) offline. Use the measured section start, offset and direction. The test flags the two known differences and compares four live wall views. |
| Installed input | `python -IB -X utf8 docs/usability/check_installed_picks.py "<install>\app\<build>"` | Point to the directory containing the installed packages. The checkout supplies the pinned interpreter and test code. The script checks the staged files before [four runs](../docs/usability/evidence/U21-installed-picks.json) at 125% and 175% in English and Japanese. |
| Two-sheet STEP return | `python -IB -X utf8 docs/usability/check_sheet_exchange.py "<AP242>" "<AP214>"` | [Check two independently exchanged files](../docs/EXCHANGE.md#u21--a-pair-of-open-sheets) against the U21 fixture. The files stay local. |
| U21 measured curves | `python -IB -X utf8 docs/usability/check_spline_reference.py` | [Compare](../docs/usability/U21-SPLINES.html) open degree 5 profiles with stored NX measurements offline. |
| U13–U21 examples | `python -IB -X utf8 docs/usability/replay_selection.py --display` | [Repeat nine reports](../docs/usability/SELECTION-GUIDE.md#repeat-the-examples) with isolated profiles and no change to published evidence. Omit `--display` for the six modeling and assembly examples. |
| UI routes | `.\run.cmd check-ui .runtime\ui-review.json` | [Interaction checks](interactions.py) cover command discovery, menu routes, toolbar dispatch, open and cancel cycles, and six right-click contexts. |
| Pick rows at startup | `.\run.cmd check-picks .runtime\pick-review.json` | [Input checks](selection_checks.py) open the available selection windows, inspect icons and filters, change the local rule, cancel and check the previous values. |
| Part authoring | `.\run.cmd benchmark-base .runtime\part-review.json` | [Part trials](base_trials.py) check panel opening, available initial commits with undo, saved geometry and edit preview after reopen, and independent extraction. |
| Continuous use | `.\run.cmd walkthrough --short` | Warm-up and one W0–W6 trial. The short run leaves the published result unchanged. The full `.\run.cmd walkthrough` runs five trials and writes to `docs/evidence` in its source tree. |
| Private offline copy | `.\run.cmd package` | Produces a ZIP and SHA-256 in `dist`. Run `.\run.cmd package --verify-only` in a disposable copy containing the archive and checksum. This writes a local offline report. Keep the ZIP outside Git. |
| Installed experience | `powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File .\verification\check_installer.ps1 -Full` | Uses disposable desktop shortcuts and a local runtime archive. Covers setup, rejection, repair and launches. |
| Surface exchange | `.\run.cmd check-surfaces .runtime\five-tools --prepare` | Builds five test features and prepares a STEP file. The comparison needs a matching `Returned.step` and the same command without `--prepare`. [U17](../docs/usability/evidence/U17-surfaces.json) records the current synthetic input and NX return. |
| Installer version | [installer_pin.py](installer_pin.py) | Pins the paths and contents of a reviewed Git commit. Follow the [publication procedure](../HANDOVER.md#installation-and-updates). |
| Appearance | [desktop_icon.py](desktop_icon.py) | Creates the PNG and multi-size ICO from [the original vector mark](../src/ui/branding.py) with the pinned Qt renderer. |

[Snapshot](snapshot.py) defines the inputs for a source fingerprint. [Portable packaging](portable.py) checks the package list. The [review builder](../docs/usability/publish.py) produces the HTML reports. Some full measurement commands replace published evidence. Run those in an isolated copy until the lead accepts the new report.

### Evidence handling

Use new output filenames for each run. The interaction check refuses an existing destination. An empty optional argument can send a report to its default path. Preserve published U4, B0, B1, I0, C0, U8, U16, U20 and U21 evidence. Run full `verify`, walkthrough, package verification and external exchange in isolated trees. Retain the exact source fingerprint, complete verbose log, exit status, independent discovery order, runtime versions and input scope. The log stays private. Only sanitized summaries go into the review.

The [U21 comparison generator](../docs/usability/build_command_review.py) reads matching UI, part and selection records with `--u21`. The [test browser generator](../docs/usability/build_checks.py) checks the recorded test list, source and log hash. Follow [publication steps](../docs/usability/GATES.md#review-package). Treat a same-PC offline check and the independent T14 test separately.

## Conditional selection checks

After `check-picks`, use the [alternate-mode probe](../docs/usability/check_optional_inputs.py) in a disposable profile. The startup report and application must describe the same source. Use a fresh path for each report. Run the following example from a prepared project root in PowerShell. The temporary environment is scoped to a child Python process. The second JSON file is a new destination.

```powershell
@'
from pathlib import Path
from tempfile import TemporaryDirectory
import os, subprocess
fc = Path(".runtime/FreeCAD_26.3-Windows-x86_64").resolve()
plugins = fc / "lib/qt6/plugins"
with TemporaryDirectory() as home:
    env = dict(os.environ, PATH=str(fc/"bin")+os.pathsep+os.environ["PATH"],
               FREECAD_USER_HOME=home, APPDATA=home, LOCALAPPDATA=home,
               QT_PLUGIN_PATH=str(plugins), QT_QPA_PLATFORM_PLUGIN_PATH=str(plugins/"platforms"),
               QT_QPA_PLATFORM="offscreen")
    subprocess.run([fc/"bin/python.exe", "-IB", "-X", "utf8",
                    "docs/usability/check_optional_inputs.py", ".runtime/pick-review.json",
                    ".runtime/optional-review.json"], env=env, check=True)
    subprocess.run([fc/"bin/python.exe", "-IB", "-X", "utf8",
                    "docs/usability/check_rule_switches.py", ".runtime/switch-review.json",
                    "--picks", ".runtime/pick-review.json", "--optional", ".runtime/optional-review.json"],
                   env=env, check=True)
    subprocess.run([fc/"bin/python.exe", "-IB", "-X", "utf8",
                    "docs/usability/check_direct_picks.py", ".runtime/bores-review.json"],
                   env=env, check=True)
    subprocess.run([fc/"bin/python.exe", "-IB", "-X", "utf8",
                    "docs/usability/check_curve_picks.py", ".runtime/curves-review.json"],
                   env=env, check=True)
'@ | python -IB -
```

[Startup](../docs/usability/evidence/U21-picks.json) and [alternate modes](../docs/usability/evidence/U21-optional.json) cover 439 and 200 different rows. Use command, input **and control class** to identify each one. Replace Blend has two face rows. The `after` count is the number of ordered actions in `steps` before the row was observed. These controls were reached through normal configuration changes. Some steps exercise earlier inputs. Two fields stay dormant. Repeat a specific geometry test before drawing conclusions about a rule's effect.

The [rule replay](../docs/usability/check_rule_switches.py) chooses each rule via the input ellipsis. It confirms OK, reopens the **active** Selection Options on the viewport bar and cancels the command. This distinction matters for the 31 cases where Extrude and Revolve move to a different input. [Recorded choices](../docs/usability/evidence/U21-switches.json) cover 300 configurations. The [direct edit replay](../docs/usability/check_direct_picks.py) checks the effect of two rules in three commands using a viewport click. Compare the [six results](../docs/usability/evidence/U21-direct.json) after preview, commit, undo, redo and native reopen.

The [curve comparison](../docs/usability/check_curve_picks.py) exercises five rules on the same three-segment path in six commands. Compare [30 measurements](../docs/usability/evidence/U21-curves.json) and [the selection guide](../docs/usability/SELECTION-REVIEW.html?rule=Tangent#extrude/section). The in-place fixture checks actual extents as well as length or area. The On Guide placement can intentionally move the path.

### Reference and assembly inputs

Run each probe from the root with a new JSON filename. Each creates an isolated profile. The [datum probe](../docs/usability/datum_inputs.py) follows the 97 datum and WCS methods, including inputs made available by changing a placement option. The [assembly probe](../docs/usability/check_assembly_inputs.py) uses repeated plates and a cylindrical sleeve. It previews 20 constraint types, cancels and checks the undo count. Use `--captures` on the assembly command to retain images alongside its output.

```powershell
.\.runtime\FreeCAD_26.3-Windows-x86_64\bin\python.exe -IB -X utf8 docs\usability\datum_inputs.py .runtime\datum-review.json
.\.runtime\FreeCAD_26.3-Windows-x86_64\bin\python.exe -IB -X utf8 docs\usability\check_assembly_inputs.py .runtime\mates-review.json
```

The [datum](../docs/usability/evidence/U21-datums.json) and [assembly](../docs/usability/evidence/U21-assembly.json) records add 178 and 77 input dialog checks to the 639 part controls. These 894 visits include role changes. A visible control does not establish that the resulting geometry can be committed or edited.

## Repeat the display checks

Repeat the module lists in the [U21 record](../docs/usability/evidence/U21.json). They include command windows, selection, viewport, navigator, sketch, spline geometry and assembly. Use the same inputs at both scales. Compare the actual Qt device pixel ratio, logical size and recipient. An operator and a physical screen are still required to assess timing, rendering and monitor transitions.

From the project root in PowerShell, after setup, run the example below. It starts a fresh process with an isolated profile for each scale and leaves desktop display preferences alone. It uses a relative Qt configuration path because the plugin treats a drive letter separator as an option delimiter on Windows. Check each test count and make sure both runs report `OK` with no skips.

```powershell
@'
from pathlib import Path
from tempfile import TemporaryDirectory
import json, os, subprocess, sys

suites = json.loads(Path("docs/usability/evidence/U21.json").read_text("utf-8"))["suites"]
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
