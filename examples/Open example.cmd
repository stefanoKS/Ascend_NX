@echo off
call "%~dp0..\run.cmd" %* --example
exit /b %errorlevel%
