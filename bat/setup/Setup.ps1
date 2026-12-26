# Windows PowerShell 5.1, current account only.
[CmdletBinding()]
param(
    [string]$Destination = (Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'Programs\Ascend NX'),
    [string]$DesktopDirectory,
    [switch]$Offline,
    [switch]$LinkHere,
    [switch]$NoDesktop,
    [switch]$Quiet
)
$ErrorActionPreference = 'Stop'
try {
    if ($LinkHere) { $Destination = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent }
    $settings = @{
        Destination = $Destination; DesktopDirectory = $DesktopDirectory
        Offline = [bool]$Offline; LinkHere = [bool]$LinkHere; NoDesktop = [bool]$NoDesktop
    }
    $engine = Join-Path $PSScriptRoot 'Install-Core.ps1'
    if ($Quiet) {
        & $engine @settings
    } else {
        . (Join-Path $PSScriptRoot 'Welcome.ps1')
        [void]$window.ShowDialog()
        if ($session.ExitCode) { exit $session.ExitCode }
    }
    exit 0
} catch {
    [Console]::Error.WriteLine('Ascend NX setup stopped. ' + $_.Exception.Message)
    exit 1
}
