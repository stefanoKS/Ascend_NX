@echo off
setlocal DisableDelayedExpansion
title Ascend NX Setup
set "PSModulePath=%SystemRoot%\System32\WindowsPowerShell\v1.0\Modules"
set "ps=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
"%ps%" -NoLogo -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0setup\Setup.ps1" -LinkHere %*
set "status=%ERRORLEVEL%"
if "%status%"=="0" exit /b 0
if "%~1"=="" pause
exit /b %status%
