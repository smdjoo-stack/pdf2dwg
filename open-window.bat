@echo off
rem Windows: opens the PDF2DWG window from the source in this folder, so changes to the program show at once.
rem The first run downloads the window parts. "open-window.bat --prepare" only does that and opens nothing.
setlocal
cd /d "%~dp0"
set "PY=%LOCALAPPDATA%\pdf2dwg\venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Not set up yet. Run install.bat first.
  exit /b 3
)
"%PY%" -c "import importlib.util as u, sys; sys.exit(u.find_spec('webview') is None)"
if not errorlevel 1 goto ready
echo Downloading the window parts (first time only) ...
"%PY%" -c "import importlib.util as u, sys; sys.exit(u.find_spec('pip') is None)"
if errorlevel 1 "%PY%" -m ensurepip
"%PY%" -m pip install --disable-pip-version-check proxy-tools==0.1.0
if errorlevel 1 exit /b 1
"%PY%" -m pip install --disable-pip-version-check --only-binary=:all: -r gui\requirements.txt
if errorlevel 1 exit /b 1
:ready
if "%~1"=="--prepare" (
  echo Window parts ready.
  exit /b 0
)
"%PY%" -X utf8 gui\app.py
exit /b %ERRORLEVEL%
