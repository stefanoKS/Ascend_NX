@echo off
setlocal DisableDelayedExpansion
title Ascend NX Setup
set "PSModulePath=%SystemRoot%\System32\WindowsPowerShell\v1.0\Modules"
set "ps=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
set "interactive="
if "%~1"=="" set "interactive=1"
if exist "%~dp0..\src\core\product.py" if exist "%~dp0..\src\ui\main.py" if exist "%~dp0setup\Setup.ps1" goto local

rem A single downloaded file pins the full set of paths and file digests.
rem Maintainers refresh these two values with verification\installer_pin.py.
set "ASCEND_REVISION=9ffcb793182cd14e63bb78baf1231effa23a15ee"
set "ASCEND_SHA256=01bbf7e44c2f1528ecce13af2d1d8decc52881a2867761c063b0e9566b39023c"
set "ASCEND_QUIET="
set "ASCEND_NO_DESKTOP="
set "ASCEND_DEST="
set "ASCEND_DESKTOP="

:options
if "%~1"=="" goto download
if /i "%~1"=="-Quiet" goto quiet
if /i "%~1"=="-NoDesktop" goto nodesktop
if /i "%~1"=="-Destination" goto destination
if /i "%~1"=="-DesktopDirectory" goto desktop
if /i "%~1"=="-Offline" goto needproject
if /i "%~1"=="-LinkHere" goto needproject
goto usage
:quiet
set "ASCEND_QUIET=1"
shift
goto options
:nodesktop
set "ASCEND_NO_DESKTOP=1"
shift
goto options
:destination
if "%~2"=="" goto usage
set "ASCEND_DEST=%~2"
shift
shift
goto options
:desktop
if "%~2"=="" goto usage
set "ASCEND_DESKTOP=%~2"
shift
shift
goto options
:needproject
echo An offline install or a working-copy shortcut needs the full extracted project. No download was attempted.
exit /b 2
:usage
echo Usage: Install.bat [-Quiet] [-NoDesktop] [-Destination "folder"] [-DesktopDirectory "folder"]
exit /b 2

:download
echo Downloading Ascend NX from GitHub. Setup will open after verification.
"%ps%" -NoLogo -NoProfile -STA -ExecutionPolicy Bypass -Command ^
 "$ErrorActionPreference='Stop'; $code=1; $temp=[IO.Path]::GetFullPath([IO.Path]::GetTempPath());" ^
 "$work=Join-Path $temp ('AscendNX-'+[guid]::NewGuid().ToString('N')); $created=$false; try {" ^
 "if (Test-Path -LiteralPath $work) { throw 'Choose a new temporary folder.' };" ^
 "[void][IO.Directory]::CreateDirectory($work); $created=$true; $env:ASCEND_SETUP_TEMP=$work;" ^
 "$file=Join-Path $work 'application.zip'; $uri='https://codeload.github.com/stefanoKS/Ascend_NX/zip/'+$env:ASCEND_REVISION;" ^
 "$curl=Join-Path ([Environment]::GetFolderPath('System')) 'curl.exe';" ^
 "& $curl -q -fLsS --proto '=https' --proto-redir '=https' --connect-timeout 30 --max-time 900 --retry 3 -o $file $uri;" ^
 "if ($LASTEXITCODE) {throw 'Unable to download Ascend NX. Check GitHub access or use the complete project.'};" ^
 "Write-Host 'Checking the application files...'; Add-Type -AssemblyName System.IO.Compression.FileSystem;" ^
 "$prefix='Ascend_NX-'+$env:ASCEND_REVISION+'/'; $sha=[Security.Cryptography.SHA256]::Create(); $archive=[IO.Compression.ZipFile]::OpenRead($file); try {" ^
 "$items=[Collections.Generic.List[string]]::new(); $total=0; foreach ($item in $archive.Entries) {" ^
 "if (-not $item.FullName.StartsWith($prefix,[StringComparison]::Ordinal)) {throw 'Unexpected application folder.'};" ^
 "if (-not $item.Name) {continue}; $total+=$item.Length; if ($total -gt 200MB) {throw 'Unexpected application size.'};" ^
 "$name=$item.FullName.Substring($prefix.Length); if ($name -match '[^ -~]|[=:\\]') {throw 'Unexpected application path.'};" ^
 "$stream=$item.Open(); try { $hash=[BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','') } finally { $stream.Dispose() };" ^
 "$items.Add($name+'='+$hash) }; $items.Sort([StringComparer]::Ordinal); $manifest=[string]::Join([string][char]10,$items.ToArray());" ^
 "$actual=[BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($manifest))).Replace('-','');" ^
 "if ($actual -ne $env:ASCEND_SHA256) {throw 'Application checksum mismatch. No files were installed. Get a fresh Install.bat from the project.'};" ^
 "foreach ($item in $archive.Entries) { if (-not $item.Name) {continue}; $output=Join-Path $work $item.FullName;" ^
 "[void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($output)); [IO.Compression.ZipFileExtensions]::ExtractToFile($item,$output) }" ^
 "} finally { $archive.Dispose(); $sha.Dispose() };" ^
 "$opts=@{}; if ($env:ASCEND_DEST) {$opts.Destination=$env:ASCEND_DEST}; if ($env:ASCEND_DESKTOP) {$opts.DesktopDirectory=$env:ASCEND_DESKTOP};" ^
 "if ($env:ASCEND_NO_DESKTOP) {$opts.NoDesktop=$true}; if ($env:ASCEND_QUIET) {$opts.Quiet=$true};" ^
 "$setup=Join-Path $work ($prefix+'bat/setup/Setup.ps1'); & $setup @opts; $code=$LASTEXITCODE" ^
 "} catch { [Console]::Error.WriteLine('Ascend NX setup stopped. '+$_.Exception.Message) } finally {" ^
 "if ($created -and (Test-Path -LiteralPath $work)) { $actual=(Resolve-Path -LiteralPath $work).Path;" ^
 "if ($actual -eq $work -and [IO.Path]::GetDirectoryName($actual) -eq $temp.TrimEnd('\') -and [IO.Path]::GetFileName($actual) -match '^AscendNX-[0-9a-f]{32}$') {" ^
 "Remove-Item -LiteralPath $actual -Recurse -Force } } }; exit $code"
set "status=%ERRORLEVEL%"
goto finish

:local
"%ps%" -NoLogo -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0setup\Setup.ps1" %*
set "status=%ERRORLEVEL%"
:finish
if "%status%"=="0" exit /b 0
if defined interactive pause
exit /b %status%
