#!/bin/bash
# Mac: opens the PDF2DWG window from the source in this folder, so changes to the program show at once.
# The first run downloads the window parts. "./open-window.command --prepare" only does that and opens nothing.
cd "$(dirname "$0")" || exit 1
PY="${XDG_CACHE_HOME:-$HOME/.cache}/pdf2dwg/venv/bin/python"
if [ ! -x "$PY" ]; then echo "Not set up yet. Run first: python3 scripts/pdf2dwg.py --setup"; exit 3; fi
if ! "$PY" -c 'import importlib.util as u, sys; sys.exit(u.find_spec("webview") is None)'; then
  echo "Downloading the window parts (first time only) ..."
  "$PY" -c 'import importlib.util as u, sys; sys.exit(u.find_spec("pip") is None)' || "$PY" -m ensurepip || exit 1
  "$PY" -m pip install --disable-pip-version-check proxy-tools==0.1.0 &&
    "$PY" -m pip install --disable-pip-version-check --only-binary=:all: -r gui/requirements.txt || exit 1
fi
[ "$1" = "--prepare" ] && { echo "Window parts ready."; exit 0; }
exec "$PY" gui/app.py
