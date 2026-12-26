@echo off
setlocal
cd /d "%~dp0"
set "FC=%CD%\.runtime\FreeCAD_26.3-Windows-x86_64"
if not exist "%FC%\bin\python.exe" (
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%CD%\runtime\setup.ps1"
    if errorlevel 1 exit /b 1
)
set "PATH=%FC%\bin;%PATH%"
set "QT_PLUGIN_PATH=%FC%\lib\qt6\plugins"
set "QT_QPA_PLATFORM_PLUGIN_PATH=%QT_PLUGIN_PATH%\platforms"
set "QT_QPA_PLATFORM=windows"
set "FREECAD_USER_HOME=%CD%\.runtime\profile"
if /i "%~1"=="test" goto tests
if /i "%~1"=="verify" goto tests
if /i "%~1"=="benchmark-base" goto tests
if /i "%~1"=="check-ui" goto tests
if /i "%~1"=="check-picks" goto tests
if /i "%~1"=="check-surfaces" goto tests
if /i "%~1"=="benchmark-ur10e" goto tests
if not exist "%FREECAD_USER_HOME%" mkdir "%FREECAD_USER_HOME%"
set "APPDATA=%FREECAD_USER_HOME%"
set "LOCALAPPDATA=%FREECAD_USER_HOME%"
if /i "%~1"=="endurance" (
    "%FC%\bin\python.exe" -IB "%CD%\runtime\entry.py" verification.endurance %2
    goto finish
)
if /i "%~1"=="package" (
    "%FC%\bin\python.exe" -IB "%CD%\runtime\entry.py" verification.portable %2
    goto finish
)
if /i "%~1"=="check-seats" (
    "%FC%\bin\python.exe" -IB "%CD%\runtime\entry.py" verification.seat_trials %2 %3 %4
    goto finish
)
if /i "%~1"=="check-machine" (
    "%FC%\bin\python.exe" -IB "%CD%\runtime\entry.py" verification.machine_trials %2 %3 %4
    goto finish
)
if /i "%~1"=="check-products" (
    "%FC%\bin\python.exe" -IB "%CD%\runtime\entry.py" verification.local_trials %2 %3
    goto finish
)
if /i "%~1"=="check-shapes" (
    "%FC%\bin\python.exe" -IB "%CD%\runtime\entry.py" verification.shape_trials %2 %3
    goto finish
)
if /i "%~1"=="check-step-output" (
    "%FC%\bin\python.exe" -IB "%CD%\runtime\entry.py" verification.outgoing %2 %3
    goto finish
)
if /i "%~1"=="check-nx-exports" (
    "%FC%\bin\python.exe" -IB "%CD%\runtime\entry.py" verification.protocols %2 %3
    goto finish
)
if /i "%~1"=="walkthrough" (
    "%FC%\bin\python.exe" -IB "%CD%\runtime\entry.py" verification.walkthrough %2
    goto finish
)
if /i "%~1"=="benchmark-assembly" (
    "%FC%\bin\python.exe" -IB "%CD%\runtime\entry.py" verification.performance %2
    goto finish
)
if /i "%~1"=="benchmark" (
    "%FC%\bin\python.exe" -IB "%CD%\runtime\entry.py" tests.navigation
    goto finish
)
"%FC%\bin\python.exe" -IB "%CD%\runtime\entry.py" ui.main %*
:finish
exit /b %errorlevel%

:tests
set "QT_QPA_PLATFORM=offscreen"
for /f %%G in ('powershell.exe -NoProfile -Command "[guid]::NewGuid().ToString()"') do set "FREECAD_USER_HOME=%CD%\.runtime\checks\%%G"
mkdir "%FREECAD_USER_HOME%" || exit /b 1
set "APPDATA=%FREECAD_USER_HOME%"
set "LOCALAPPDATA=%FREECAD_USER_HOME%"
if /i "%~1"=="benchmark-base" (
    "%FC%\bin\python.exe" -IB "%CD%\runtime\entry.py" verification.base_trials %2
) else if /i "%~1"=="check-ui" (
    "%FC%\bin\python.exe" -IB "%CD%\runtime\entry.py" verification.interactions %2
) else if /i "%~1"=="check-picks" (
    "%FC%\bin\python.exe" -IB "%CD%\runtime\entry.py" verification.selection_checks %2
) else if /i "%~1"=="check-surfaces" (
    "%FC%\bin\python.exe" -IB "%CD%\runtime\entry.py" verification.surface_exchange %2 %3
) else if /i "%~1"=="benchmark-ur10e" (
    "%FC%\bin\python.exe" -IB "%CD%\runtime\entry.py" verification.ur10e %2 %3 %4
) else if /i "%~1"=="verify" (
    "%FC%\bin\python.exe" -IB "%CD%\runtime\entry.py" verification.snapshot
) else (
    "%FC%\bin\python.exe" -IB "%CD%\runtime\entry.py" verification.testing %*
)
exit /b %errorlevel%
