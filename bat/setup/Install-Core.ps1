# Shared by the welcome window and unattended installations.
param(
    [Parameter(Mandatory=$true)][string]$Destination,
    [string]$DesktopDirectory,
    [switch]$Offline,
    [switch]$NoDesktop,
    [switch]$LinkHere,
    [hashtable]$State
)
$ErrorActionPreference = 'Stop'
$source = [IO.Path]::GetFullPath((Split-Path (Split-Path $PSScriptRoot -Parent) -Parent))
$runtimeScript = Join-Path $source 'runtime\setup.ps1'
$description = 'Ascend NX - 3D modeling and assemblies'
$setupId = 'Ascend NX desktop installation 1'
$reportedPercent = -1

function Report-SetupStep([int]$Percent, [string]$Text) {
    if ($null -ne $State) {
        if ($State.Cancel) { throw [OperationCanceledException]::new('Installation cancelled.') }
        $State.Step = [pscustomobject]@{ Percent = $Percent; Text = $Text }
    } elseif ($Percent -ne $script:reportedPercent) {
        $script:reportedPercent = $Percent
        Write-Host ("[{0,3}%] {1}" -f $Percent, $Text)
    }
}

function Confirm-ShortcutName([string]$Path) {
    if ([IO.Directory]::Exists($Path)) { throw "A directory already uses the shortcut name at $Path." }
    if (-not [IO.File]::Exists($Path)) { return }
    $link = $shell.CreateShortcut($Path)
    if ($link.Description -ne $description -or $link.Arguments -notmatch '\\bat\\Launch\.pyw"$' -or
            [IO.Path]::GetFileName($link.TargetPath) -ne 'pythonw.exe') {
        throw "Another shortcut already uses the name Ascend NX. Rename it first or clear the desktop option. Kept $Path"
    }
}

function Save-AscendShortcut([string]$Path) {
    $folder = [IO.Path]::GetDirectoryName($Path)
    $temporary = Join-Path $folder ('.ascend-' + [guid]::NewGuid().ToString('N') + '.lnk')
    $arguments = '-I -B -X utf8 "' + $entry + '"'
    $icon = Join-Path $app 'bat\AscendNX.ico'
    try {
        $link = $shell.CreateShortcut($temporary)
        $link.TargetPath = $pythonw
        $link.Arguments = $arguments
        $link.WorkingDirectory = $app
        $link.IconLocation = "$icon,0"
        $link.Description = $description
        $link.Save()
        $saved = $shell.CreateShortcut($temporary)
        if ($saved.TargetPath -ne $pythonw -or $saved.Arguments -ne $arguments -or
                $saved.WorkingDirectory -ne $app -or ($saved.IconLocation -replace ',\s*0$','') -ne $icon) {
            throw 'Windows could not save the complete shortcut. Try a shorter installation path.'
        }
        Confirm-ShortcutName $Path
        if ([IO.File]::Exists($Path)) {
            $current = $shell.CreateShortcut($Path)
            if ($current.TargetPath -eq $pythonw -and $current.Arguments -eq $arguments -and
                    $current.WorkingDirectory -eq $app -and ($current.IconLocation -replace ',\s*0$','') -eq $icon) {
                return
            }
            # Windows PowerShell converts a null backup name into an invalid empty path.
            $backup = $temporary + '.previous'
            [IO.File]::Replace($temporary, $Path, $backup, $true)
            [IO.File]::Delete($backup)
        } else {
            [IO.File]::Move($temporary, $Path)
        }
    } finally {
        if ([IO.File]::Exists($temporary)) { [IO.File]::Delete($temporary) }
    }
}

Report-SetupStep 3 'Checking Windows, installation files and available space'
if (-not [Environment]::Is64BitOperatingSystem) { throw 'Ascend NX needs Windows x64.' }
if ($LinkHere -and $NoDesktop) { throw 'Linking the working copy requires a desktop shortcut.' }
foreach ($required in 'src\core\product.py','src\ui\main.py','runtime\setup.ps1','bat\Launch.pyw','bat\setup\stage.py',
         'bat\AscendNX.ico','bat\AscendNX.png','bat\GettingStarted.html') {
    if (-not [IO.File]::Exists((Join-Path $source $required))) {
        throw "Missing $required. Extract the complete Ascend NX folder, then run Install.bat."
    }
}
if ($Destination -notmatch '^[A-Za-z]:[\\/]') { throw 'Choose a full path on a local drive.' }
$root = [IO.Path]::GetFullPath($Destination)
if ($LinkHere) { $root = $source }
if ($root -eq [IO.Path]::GetPathRoot($root)) { throw 'Choose an application folder, not an entire drive.' }
$root = $root.TrimEnd('\')
if ($env:ASCEND_SETUP_TEMP) {
    $incoming = [IO.Path]::GetFullPath($env:ASCEND_SETUP_TEMP).TrimEnd('\')
    if ($root -eq $incoming -or $root.StartsWith($incoming + '\', [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Choose a permanent installation folder outside the temporary download.'
    }
}
$base = Join-Path $root '.runtime'
$pin = & $runtimeScript -Details
$package = Join-Path $base $pin.Package
$python = Join-Path $package 'bin\python.exe'
$pythonw = Join-Path $package 'bin\pythonw.exe'
$marker = Join-Path $root '.ascend-install'
$installedLink = Join-Path $root 'Ascend NX.lnk'
$desktopLink = ''
$shell = New-Object -ComObject WScript.Shell
if (-not $NoDesktop) {
    if (-not $DesktopDirectory) { $DesktopDirectory = [Environment]::GetFolderPath('DesktopDirectory') }
    if (-not $DesktopDirectory -or -not [IO.Directory]::Exists($DesktopDirectory)) {
        throw 'The Windows desktop folder is unavailable. Restore it or clear the desktop option.'
    }
    $desktopLink = Join-Path ([IO.Path]::GetFullPath($DesktopDirectory)) 'Ascend NX.lnk'
    if ($env:ASCEND_SETUP_TEMP -and $desktopLink.StartsWith($incoming + '\', [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Choose a desktop folder outside the temporary download.'
    }
    Confirm-ShortcutName $desktopLink
}
if (-not $LinkHere) {
    if ([IO.Directory]::Exists($root) -and [IO.Directory]::GetFileSystemEntries($root).Length -gt 0) {
        if (-not [IO.File]::Exists($marker) -or [IO.File]::ReadAllText($marker) -ne $setupId) {
            throw "Choose an empty folder. The existing contents of $root are not managed by Ascend NX."
        }
    }
    Confirm-ShortcutName $installedLink
}
if (-not [IO.Directory]::Exists($package)) {
    $drive = [IO.DriveInfo]::new([IO.Path]::GetPathRoot($root))
    if ($drive.AvailableFreeSpace -lt 2600MB) { throw 'Free at least 2.6 GB on the installation drive and retry.' }
}
[void][IO.Directory]::CreateDirectory($root)
if (-not $LinkHere -and -not [IO.File]::Exists($marker)) {
    [IO.File]::WriteAllText($marker, $setupId)
}
[void][IO.Directory]::CreateDirectory($base)
try {
    $lock = [IO.File]::Open((Join-Path $base 'setup.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
} catch { throw 'Close any other setup window and check that this folder is writable.' }
try {
    $notify = {param($n,$label) Report-SetupStep $n $label}
    & $runtimeScript -Directory $base -Offline:$Offline -Notify $notify | Out-Null
    if (-not [IO.File]::Exists($pythonw)) { throw "Missing the desktop interpreter in $package." }
    $app = $source
    if (-not $LinkHere) {
        Report-SetupStep 78 'Installing the application and examples'
        $builds = Join-Path $root 'app'
        $build = & $python -I -B -X utf8 (Join-Path $PSScriptRoot 'stage.py') $builds
        if ($LASTEXITCODE -ne 0 -or $build -notmatch '^[0-9a-f]{16}$') {
            throw 'The application could not be copied. Check that the source is complete and the destination is writable.'
        }
        $app = Join-Path $builds $build
    }
    Report-SetupStep 86 'Opening the Guide assembly in a temporary profile'
    $entry = Join-Path $app 'bat\Launch.pyw'
    $check = [Diagnostics.ProcessStartInfo]::new()
    $check.FileName = $pythonw
    $check.Arguments = '-I -B -X utf8 "' + $entry + '" --smoke-test --guide'
    $check.WorkingDirectory = $app
    $check.UseShellExecute = $false
    $check.CreateNoWindow = $true
    $check.WindowStyle = 'Hidden'
    $process = [Diagnostics.Process]::Start($check)
    try {
        if (-not $process.WaitForExit(120000)) {
            $process.Kill()
            throw 'Guide startup timed out. Close other applications and retry.'
        }
        if ($process.ExitCode -ne 0) {
            throw "Guide could not open (exit $($process.ExitCode)). Check the runtime and retry. No shortcut was replaced."
        }
    } finally { $process.Dispose() }
    Report-SetupStep 96 'Saving the launch shortcuts'
    if (-not $LinkHere) { Save-AscendShortcut $installedLink }
    if ($desktopLink -and ($LinkHere -or $desktopLink -ne $installedLink)) { Save-AscendShortcut $desktopLink }
    if ($null -ne $State) {
        $State.Result = [pscustomobject]@{
            App = $app; Root = $root; Launcher = $pythonw; Entry = $entry; Desktop = $desktopLink
        }
    } else {
        Write-Host "Ready. Ascend NX is in $app"
        if ($desktopLink) { Write-Host "Desktop shortcut saved to $desktopLink" }
    }
} finally { $lock.Dispose() }
