#!/usr/bin/env python3
"""Two Windows faults of the desktop app, tested on any OS (found on the Windows CI runner, run 52415256881).

1. The engine entry (PDF2DWG --engine) printed its result with a Korean path to a redirected stdout in the ANSI code
   page: 'charmap' codec error, exit 1 after the files were written. Reproduced here with PYTHONIOENCODING=cp1252
   and the converter runtime's Python, which converts in this process as the packaged app does.
2. The window object was a public attribute of the JS API: pywebview walks public attributes before the page counts
   as loaded, so on Windows it walked the .NET form ('Main window failed to start' after 20 s).

Run: XDG_CACHE_HOME=<runtime cache> python gui/test_app_windows.py   (needs pywebview and the converter runtime)"""
import inspect
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

GUI = Path(__file__).resolve().parent
REPO = GUI.parent
sys.path.insert(0, str(REPO / 'scripts'))
bad = 0


def check(ok, label):
    global bad
    bad += not ok
    print('ok  ' if ok else 'FAIL', label)


# 1. engine output with a non-UTF-8 stdout and a Korean file name
import pdf2dwg  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    src = Path(tmp) / '도면 예시.pdf'
    src.write_bytes((REPO / 'demo' / 'plan.pdf').read_bytes())
    out = Path(tmp) / 'out 결과'
    out.mkdir()
    env = {**os.environ, 'PYTHONIOENCODING': 'cp1252', 'PYTHONUTF8': '0'}
    done = subprocess.run([str(pdf2dwg.RUNTIME_PYTHON), str(GUI / 'app.py'), '--engine', str(src), '--out-dir', str(out),
                           '--stem', 'engine'], capture_output=True, env=env)
    text = done.stdout.decode('utf-8', 'replace') + done.stderr.decode('utf-8', 'replace')
    check(done.returncode == 0, f'engine exit {done.returncode} with a cp1252 stdout (want 0)')
    check('charmap' not in text, "no 'charmap' codec error")
    last = done.stdout.decode('utf-8', 'replace').strip().splitlines()[-1:] or ['{}']
    try:
        result = json.loads(last[0])
    except ValueError:
        result = {}
    check('결과' in str(result.get('dxf')), f"result line is UTF-8 JSON naming the Korean folder: {last[0][:120]!r}")

# 1b. the self-test prints its result lines (Korean paths) through the same UTF-8 streams
probe = ('import sys; sys.argv = ["app"]; sys.path.insert(0, sys.argv[0]); import app; app.utf8_streams(); '
         'print("SELFTEST_RESULT 도면 예시 결과"); src = open(app.__file__, encoding="utf-8").read(); '
         'body = src[src.index("def selftest("):src.index("def run():")]; sys.exit(0 if "utf8_streams()" in body else 3)')
done = subprocess.run([sys.executable, '-c', probe.replace('sys.argv[0]', repr(str(GUI)))], capture_output=True,
                      env={**os.environ, 'PYTHONIOENCODING': 'cp1252', 'PYTHONUTF8': '0'})
check(done.returncode == 0 and '도면 예시 결과' in done.stdout.decode('utf-8', 'replace'),
      f'self-test lines print as UTF-8 with a cp1252 stdout, and selftest() sets the streams (exit {done.returncode})')

# 2. the JS API must not expose the window (pywebview's walk: public, non-callable objects with __module__)
import app  # noqa: E402


class Native:
    """Stands for the .NET form; walk() records when it gets here."""
    touched = False


class Events:
    def __init__(self):
        self.drop = self

    def __iadd__(self, handler):
        return self


class FakeWindow:
    """What app.bind() touches: window.dom.document.events.drop += handler; plus the native object."""
    def __init__(self):
        self.native = Native()
        self.dom = type('Dom', (), {})()
        self.dom.document = type('Doc', (), {})()
        self.dom.document.events = Events()


def walk(obj, seen):
    """The rule of webview.util.inject_pywebview.get_functions (pywebview 6.2.1)."""
    if id(obj) in seen:
        return
    seen.add(id(obj))
    if isinstance(obj, Native):
        Native.touched = True
        return
    for name in dir(obj):
        if name.startswith('_'):
            continue
        try:
            attr = getattr(obj, name)
        except AttributeError:
            continue
        if inspect.ismethod(attr) or inspect.isfunction(attr):
            continue
        if inspect.isclass(attr) or (not callable(attr) and hasattr(attr, '__module__')):
            walk(attr, seen)


os.environ.pop('PDF2DWG_GUI_SELFTEST', None)
api = app.Api()
app.bind(FakeWindow(), api)          # the real binding code
walk(api, set())
check(not Native.touched, "pywebview's walk over the JS API does not reach the window's native object")
check('window' not in [n for n in dir(api) if not n.startswith('_')], "the JS API has no public 'window' attribute")

print(f'app windows tests: {"all passed" if not bad else f"{bad} failed"}')
sys.exit(1 if bad else 0)
