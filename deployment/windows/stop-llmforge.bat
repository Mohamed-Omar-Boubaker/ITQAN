@echo off
setlocal
set "ROOT=%~dp0..\.."
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%ROOT%\deployment\windows\stop-llmforge.ps1"
exit /b %ERRORLEVEL%
