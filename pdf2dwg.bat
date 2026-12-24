@echo off
rem Usage: pdf2dwg.bat input.pdf [--out-dir folder] [other options of scripts\pdf2dwg.py]
rem Works from the repository folder and from %LOCALAPPDATA%\pdf2dwg\app (copied there by install.ps1).
setlocal
set "SCRIPT=%~dp0scripts\pdf2dwg.py"
if not exist "%SCRIPT%" set "SCRIPT=%~dp0pdf2dwg.py"
set "PY=%LOCALAPPDATA%\pdf2dwg\venv\Scripts\python.exe"
if exist "%PY%" goto runtime
where py >nul 2>nul
if not errorlevel 1 goto launcher
python "%SCRIPT%" %*
exit /b %ERRORLEVEL%
:launcher
py -3 "%SCRIPT%" %*
exit /b %ERRORLEVEL%
:runtime
"%PY%" -X utf8 -I "%SCRIPT%" %*
exit /b %ERRORLEVEL%
