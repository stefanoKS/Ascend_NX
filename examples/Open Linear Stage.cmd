@echo off
call "%~dp0..\run.cmd" %* --stage
exit /b %errorlevel%
