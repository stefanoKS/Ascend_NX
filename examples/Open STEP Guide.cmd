@echo off
call "%~dp0..\run.cmd" %* "examples\Guide.step"
exit /b %errorlevel%
