# Verification tools

Use the pinned runtime from the project root. Keep private inputs and temporary results in ignored folders. See the [acceptance plan](../docs/ACCEPTANCE.md) and [current results](../docs/VALIDATION.md) for the limits of each check.

| Purpose | Entry point | Result |
| --- | --- | --- |
| Regression | `.\run.cmd test` | Runs the [test suite](../tests/README.md) in an isolated profile. |
| Installed experience | `powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File .\verification\check_installer.ps1 -Full` | Uses disposable desktop shortcuts and a local runtime archive. Covers setup, rejection, repair and launches. |
| Interactive modeling sequence | `.\run.cmd walkthrough --short` | Warm-up and one W0–W6 trial. The short run leaves the published report alone. |
| Private package | `.\run.cmd package` | Creates an offline copy and digest in `dist` using the pinned archive. Keep the archive out of Git. |
| Installer version | [installer_pin.py](installer_pin.py) | Pins the paths and contents of a reviewed Git commit. Follow the [publication procedure](../HANDOVER.md#installation-and-updates). |
| Appearance | [desktop_icon.py](desktop_icon.py) | Creates the PNG and multi-size ICO from [the original vector mark](../src/ui/branding.py) with the pinned Qt renderer. |

[Snapshot](snapshot.py) defines the inputs for a source fingerprint. [Portable packaging](portable.py) checks the package list. The [review builder](../docs/usability/publish.py) produces the HTML reports. Some full measurement commands replace published evidence. Run those in an isolated copy until the lead accepts the new report.