@echo off
rem Double-click installer: runs install.ps1 with a one-off execution policy bypass (no system setting is changed).
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
set "CODE=%ERRORLEVEL%"
if "%PDF2DWG_NO_PAUSE%"=="" pause
exit /b %CODE%
