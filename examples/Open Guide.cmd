@echo off
call "%~dp0..\run.cmd" %* --guide
exit /b %errorlevel%
