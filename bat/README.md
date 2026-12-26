# Install Ascend NX on Windows

**[Get Install.bat](https://github.com/stefanoKS/Ascend_NX/blob/main/bat/Install.bat)** · [First steps](GettingStarted.html) · [Runtime versions and notices](../runtime/README.md)

## U20 build

The 26 December bootstrap uses application commit `0ace87790f5cb7889d650325a13493a07edc3e7d`. A copy of Install.bat downloaded earlier remains pinned to its earlier application. Download the current file for an update. A full checkout uses the adjacent source files. The installed application includes **First steps**. The [handover](../HANDOVER.md), [current review](../docs/usability/index.html) and [installation evidence](../docs/usability/evidence/U20-install.json) travel with the source and private offline package. Installation staged 632 matching files, including 624 application modules. The source commit and subsequent bootstrap version appear together in the receipt.

Installation tests used separate folders on the development PC. An independent clean Windows test remains open. Keep any original FCStd models and their backups outside the installation directory.

## New PC

1. On GitHub, choose **Download raw file**. Save **Install.bat** in a folder of its own. Check that the name ends in `.bat`. If you already extracted the complete project, open `bat\Install.bat` there.
2. Double-click **Install.bat**. The single-file version fetches a specific copy of Ascend NX from GitHub and checks its SHA-256 before opening setup. With the full project, setup uses that local source.
3. Choose a folder or keep the proposed location. Leave **Create an Ascend NX desktop shortcut** checked. Choose **Install**. Setup downloads the official FreeCAD 26.3 archive (361 MB) if needed, verifies it, extracts a private copy and opens the Guide assembly in a temporary profile.
4. Choose **Open Ascend NX** for a new part or try the **Guide assembly**. Use **First steps** for an illustrated exercise. After setup finishes, the program runs offline. Save your designs in Documents or another project folder.

Use a current Windows x64 PC with about **3 GB free**. Setup uses the built-in Windows PowerShell, WPF, Windows Script Host shortcuts, curl and tar. It runs for your account without asking for administrator access. Python, Git, Siemens NX and a separately installed FreeCAD are unnecessary. The online installer needs access to GitHub, its download service and release assets. If your organization blocks scripts or downloads, use its approved installation process.

## Other ways to start

| What you have | What to open |
| --- | --- |
| Only the installer, with internet access | [Install.bat](Install.bat) |
| A complete project folder and internet access | [Install.bat](Install.bat) in this folder. It skips the application download. |
| The extracted private offline package | [Install Offline.bat](Install%20Offline.bat). The original archive is already included. |
| A full project on an offline PC | Put [the original FreeCAD archive](https://github.com/FreeCAD/FreeCAD/releases/download/26.3/FreeCAD_26.3-Windows-x86_64.7z) in `bat` or the project’s `.runtime` folder. Leave the name unchanged and run [Install Offline.bat](Install%20Offline.bat). |
| A project you work on in place | [Create Desktop Shortcut.bat](Create%20Desktop%20Shortcut.bat) checks the runtime and links directly to this folder. Keep the project and its `.runtime` folder together. |

The normal location is `%LOCALAPPDATA%\Programs\Ascend NX`. Its **Ascend NX** shortcut works even if you decline the desktop copy. The installer keeps settings in `.runtime\profile`, the verified archive and interpreter in `.runtime` and application versions under `app`. The [first steps page](GettingStarted.html) is also stored in each version’s `bat` folder.

## Updates, repair and removal

- **Update** by downloading a fresh installer and picking the same installation folder. A saved installer continues to use the version it was built for. Setup checks the new build before switching the shortcut. It keeps earlier versions and your profile. Running the same version again verifies and reuses its files.
- **Repair a shortcut** by repeating setup with the desktop box checked. A shortcut with the same name that belongs to a different application stays untouched. If you choose a different location or switch between a working copy and an installation, the new Ascend NX desktop shortcut points to the last successful setup.
- **Failed checks** leave the existing launcher in place. For a checksum error, verify the source of your installer. Move any rejected cached archive aside, get a fresh installer and retry. For a damaged runtime or edited installed files, choose a new empty folder. Save any personal work before moving or removing files. For a launch error, check `.runtime\profile\startup.log` if present.
- **Remove a per-user installation** by closing the app, saving any needed projects and settings outside the installation folder, then removing its shortcuts and the specific installation folder containing `.ascend-install`. Removing a working-copy shortcut only requires deleting that shortcut. Keep the project, its runtime and your local models.

## Unattended setup

Use a full local path to an empty folder or an existing Ascend NX installation. The optional `-DesktopDirectory` must already exist. Omit it for your normal Windows desktop. In PowerShell, from the project root, for example

```powershell
& '.\bat\Install.bat' -Quiet
& '.\bat\Install.bat' -Quiet -NoDesktop -Destination 'D:\Programs\Ascend NX'
& '.\bat\Install Offline.bat' -Quiet -DesktopDirectory 'D:\Test Desktop'
& '.\bat\Create Desktop Shortcut.bat' -Quiet -Offline
```

The single-file version accepts `-Quiet`, `-NoDesktop`, `-Destination` and `-DesktopDirectory`. An offline installation or working-copy link needs the full project. A failed unattended run returns a nonzero exit code. For an isolated test with a disposable desktop, run `powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File .\verification\check_installer.ps1 -Full` with the verified archive in `.runtime`. The test opens a blank design, an editable assembly, the training arm and a STEP file from actual shortcut copies.
