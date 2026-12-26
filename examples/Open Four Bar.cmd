@echo off
call "%~dp0..\run.cmd" %* --four-bar
exit /b %errorlevel%
