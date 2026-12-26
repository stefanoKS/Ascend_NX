# Windows runtime and notices

For a new Windows x64 PC, follow [Install Ascend NX](https://github.com/stefanoKS/Ascend_NX/blob/main/bat/README.md). The default installer downloads what it needs, checks the archive and starts a Guide assembly in a disposable profile. Its private runtime lives under `%LOCALAPPDATA%\Programs\Ascend NX\.runtime` unless you choose a different location. The install folder contains its own shortcut. A separate desktop shortcut is on by default. The source tree and its runtime can stay where they are.

The [offline option](https://github.com/stefanoKS/Ascend_NX/blob/main/bat/Install%20Offline.bat) accepts the original archive next to the installer or in the project’s `.runtime` folder. It requires the full extracted project. Setup verifies a cached archive before using it, and leaves a rejected archive in place for inspection. Move an incorrect file out of the way before retrying online.

## Running from source

The [Ascend NX launcher](https://github.com/stefanoKS/Ascend_NX/blob/main/Ascend%20NX.cmd) uses a private, unmodified, portable Windows x64 [FreeCAD 26.3 release](https://github.com/FreeCAD/FreeCAD/releases/tag/26.3) in `.runtime`. No system Python, separate CAD seat or license service is required. Git excludes the runtime, local profile and private CAD files.

On first launch, [setup.ps1](https://github.com/stefanoKS/Ascend_NX/blob/main/runtime/setup.ps1) downloads the pinned archive with Windows curl and verifies SHA-256 before extracting with Windows tar. For offline setup, create `.runtime` in the project folder and place the matching archive there first. The `-Offline` switch on the setup script or a `.runtime/offline-only` marker prevents a network download if the archive is missing. The project folder must be writable. No machine-wide environment variables or NX settings are changed. User data and recovery go to `.runtime/profile`. Tests use separate directories in `.runtime/checks`.

In PowerShell, from the project root with the archive in place, run the following to check setup and the Guide launch without displaying the workspace.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\runtime\setup.ps1 -Offline
& '.\Ascend NX.cmd' --smoke-test --guide
```

The [technology summary](https://github.com/stefanoKS/Ascend_NX/blob/main/docs/TECHNOLOGY.md) maps modules to their uses. The [verification record](https://github.com/stefanoKS/Ascend_NX/blob/main/docs/VALIDATION.md) identifies the earlier ZIP and its digest. The [handover](https://github.com/stefanoKS/Ascend_NX/blob/main/HANDOVER.md) lists local materials to preserve before any cleanup.

| Item | Observed or pinned value |
| --- | --- |
| Archive | [FreeCAD_26.3-Windows-x86_64.7z](https://github.com/FreeCAD/FreeCAD/releases/download/26.3/FreeCAD_26.3-Windows-x86_64.7z), 361281290 bytes |
| SHA-256 | `097f7bb05e43770583599ed9f079ae3a70649be23a776fa7c426cb33c3413a5a` |
| FreeCAD | 26.3.0, build 20261203, [source revision](https://github.com/FreeCAD/FreeCAD/tree/bdfd04f951df2520c80ef7229a83e37b1d89d4a2), LGPL 2 or later per bundled doc/LICENSE.html |
| Embedded Python | 3.13.18, conda-forge win64, [PSF license and notices](https://docs.python.org/3/license.html) |
| Qt, PySide6, Shiboken6 | 6.11.3, dynamically loaded from that build. Inspect the [Qt for Python licenses](https://doc.qt.io/qtforpython-6/licenses.html) and [Qt module terms](https://www.qt.io/development/open-source-lgpl-obligations) before packaging. Retain the open-source license texts and applicable source and relinking rights. |
| Open CASCADE | 8.0.2 reported by the bundled Part module. [OCCT terms](https://occt3d.com/open-cascade-technology/) include the LGPL with an additional exception. M0 uses analytic reference geometry. |
| NumPy 2.5.3 | Bundled in the pinned FreeCAD archive. The METADATA license expression includes BSD-3-Clause, 0BSD, MIT, Zlib and CC0-1.0. Preserve the dist-info licenses directory. |
| SciPy 1.18.1 | Bundled in the same archive. The solver uses scipy.optimize. Retain the three-clause BSD terms and third-party notices in scipy-1.18.1.dist-info and the runtime. |
| VTK 9.7.0 | Bundled in the same archive. Offscreen graphics use vtkmodules. Preserve share/licenses/VTK/Copyright.txt and all module licenses. |
| defusedxml 0.7.1 | Bundled Python package used for bounded mesh exchange. Retain the [upstream distribution](https://github.com/tiran/defusedxml) and PSF license in defusedxml-0.7.1.dist-info. |
| osifont | The [upstream font](https://github.com/hikikomori82/osifont) in `data/examples/osifont-lgpl3fe.ttf` supplies outline geometry. SHA-256 `81880ba0a1ba2e15752f5ec536f227a69bec98b73ae8200780804b66750320b6`. The adjacent osifont.license lists GPL-2.0-only, GPL-3.0-only or LGPL-3.0-only, each with Font-exception-2.0. |
| Developer checks | Bundled unittest and QtTest. Ruff 0.14.10 was used locally for lint and formatting only. No runtime dependency on Ruff. |

This is a private development build. Runtime binaries remain outside source control. The local offline ZIP includes the unmodified pinned archive and leaves upstream notices intact. Keep all upstream notices in the original runtime. The release still needs a full inventory of the files actually shipped, module-specific license review, corresponding source delivery and installation testing under [distribution checks](https://github.com/stefanoKS/Ascend_NX/blob/main/docs/REFERENCES.md). The archive's packages.txt is insufficient by itself. The running interpreter reported 3.13.18 even though a list entry said 3.11.14. Recheck actual loaded versions after any runtime change.
