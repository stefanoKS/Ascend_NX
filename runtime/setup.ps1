# Per-user portable runtime. No system environment or file associations are changed.
param(
    [switch]$Offline,
    [string]$Directory,
    [scriptblock]$Notify,
    [switch]$Details
)
$ErrorActionPreference = 'Stop'
$package = 'FreeCAD_26.3-Windows-x86_64'
$hash = '097f7bb05e43770583599ed9f079ae3a70649be23a776fa7c426cb33c3413a5a'
$url = "https://github.com/FreeCAD/FreeCAD/releases/download/26.3/$package.7z"
if ($Details) {
    return [pscustomobject]@{ Package = $package; SHA256 = $hash; Url = $url }
}
$source = Split-Path $PSScriptRoot -Parent
$cache = Join-Path $source '.runtime'
if (-not $Directory) { $Directory = $cache }
$base = [IO.Path]::GetFullPath($Directory)
$target = Join-Path $base $package
$archive = Join-Path $base "$package.7z"
[void][IO.Directory]::CreateDirectory($base)
$system = [Environment]::GetFolderPath('System')
$offlineOnly = $Offline -or [IO.File]::Exists((Join-Path $base 'offline-only')) -or
    [IO.File]::Exists((Join-Path $cache 'offline-only'))

function Write-RuntimeStep([int]$Percent, [string]$Text) {
    if ($Notify) { & $Notify $Percent $Text } else { Write-Host $Text }
}

function Confirm-RuntimeArchive([string]$File) {
    Write-RuntimeStep 38 'Checking the downloaded file against the pinned SHA-256 checksum'
    $reader = [IO.File]::OpenRead($File)
    $digest = [Security.Cryptography.SHA256]::Create()
    try {
        $actual = [BitConverter]::ToString($digest.ComputeHash($reader)).Replace('-', '')
    } finally {
        $reader.Dispose()
        $digest.Dispose()
    }
    if ($actual -ne $hash) {
        throw "The FreeCAD archive failed its checksum. Nothing was extracted. Check the download at $File and retry."
    }
}

function Invoke-RuntimeTool([string]$Name, [string]$Arguments, [string]$Failure) {
    # Only fixed tool flags, the pinned URL and quoted Windows filenames are used.
    $info = [Diagnostics.ProcessStartInfo]::new()
    $info.FileName = Join-Path $system $Name
    $info.Arguments = $Arguments
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $info.WindowStyle = 'Hidden'
    $task = [Diagnostics.Process]::Start($info)
    try {
        while (-not $task.WaitForExit(500)) {
            if ($Notify -and $Name -eq 'curl.exe') {
                $amount = if ([IO.File]::Exists($part)) { [IO.FileInfo]::new($part).Length } else { 0 }
                $mb = [math]::Min(361, [math]::Floor($amount / 1000000))
                Write-RuntimeStep (16 + [int](21 * $mb / 361)) "Downloading FreeCAD 26.3 ($mb of 361 MB)"
            } elseif ($Notify) {
                Write-RuntimeStep 47 'Unpacking the verified runtime. This can take a few minutes.'
            }
        }
        if ($task.ExitCode -ne 0) { throw "$Failure ($Name exit $($task.ExitCode))" }
    } finally {
        if (-not $task.HasExited) {
            $task.Kill()
            $task.WaitForExit()
        }
        $task.Dispose()
    }
}

if ([IO.File]::Exists($archive)) {
    Confirm-RuntimeArchive $archive
} else {
    $part = Join-Path $base ("download-" + [guid]::NewGuid().ToString('N') + '.part')
    try {
        $local = Join-Path $cache "$package.7z"
        if (-not [IO.File]::Exists($local)) { $local = Join-Path $source "bat\$package.7z" }
        if ([IO.File]::Exists($local)) {
            Write-RuntimeStep 16 'Copying the local FreeCAD archive'
            [IO.File]::Copy($local, $part)
        } elseif ($offlineOnly) {
            throw "Offline setup needs $package.7z in the bat or .runtime folder. No download was attempted."
        } else {
            Write-RuntimeStep 16 'Downloading FreeCAD 26.3 from GitHub (361 MB)'
            $flags = '-q -fLsS --proto =https --proto-redir =https --retry 3 --connect-timeout 30 --max-time 3600'
            Invoke-RuntimeTool 'curl.exe' ($flags + ' -o "' + $part + '" "' + $url + '"') "Download failed. Check GitHub access or place $package.7z in the bat folder."
        }
        Confirm-RuntimeArchive $part
        [IO.File]::Move($part, $archive)
    } finally {
        if ([IO.File]::Exists($part)) { [IO.File]::Delete($part) }
    }
}

if (-not [IO.Directory]::Exists($target)) {
    Write-RuntimeStep 47 'Unpacking the verified runtime. This can take a few minutes.'
    $stage = Join-Path $base ('extract-' + [guid]::NewGuid().ToString('N'))
    [void][IO.Directory]::CreateDirectory($stage)
    try {
        Invoke-RuntimeTool 'tar.exe' ('-xf "' + $archive + '" -C "' + $stage + '"') 'Extraction failed. Check disk space and folder permissions.'
        $payload = Join-Path $stage $package
        foreach ($exe in 'python.exe', 'pythonw.exe') {
            if (-not [IO.File]::Exists((Join-Path $payload "bin\$exe"))) { throw "Runtime missing $exe" }
        }
        Write-RuntimeStep 70 'Saving the private runtime'
        if ([IO.Path]::GetDirectoryName($stage) -ne $base -or
                [IO.Path]::GetDirectoryName($target) -ne $base) { throw 'Unexpected runtime directory.' }
        [IO.Directory]::Move($payload, $target)
    } finally {
        # Only a staging directory created by this invocation can be discarded.
        if ([IO.Directory]::Exists($stage) -and [IO.Path]::GetDirectoryName($stage) -eq $base -and
                [IO.Path]::GetFileName($stage) -match '^extract-[0-9a-f]{32}$') {
            Remove-Item -LiteralPath $stage -Recurse -Force
        }
    }
}
Write-RuntimeStep 74 'Checking the private interpreter'
& (Join-Path $target 'bin\python.exe') -I -B -c "import sys; print(sys.version); sys.exit(sys.version_info[:3] != (3, 13, 18))"
if ($LASTEXITCODE -ne 0) { throw 'Runtime check failed. Install into a new writable folder.' }
