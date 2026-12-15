@echo off
setlocal
set "ROOT=%~dp0..\.."
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%ROOT%\deployment\windows\start-llmforge.ps1"
exit /b %ERRORLEVEL%
