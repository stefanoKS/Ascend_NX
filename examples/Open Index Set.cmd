@echo off
call "%~dp0..\run.cmd" %* --index-set
exit /b %errorlevel%
