"""PDF -> DWG desktop window (pywebview: the system web view, WebView2 on Windows and WebKit on macOS).

Run from a source checkout:  python gui/app.py   (the converter's runtime must be set up: scripts/pdf2dwg.py --setup)
The packaged app (PyInstaller) runs this file; the same executable started with --engine converts one file."""
import io
import json
import locale
import os
from pathlib import Path
import sys


def utf8_streams():
    """Standard output and error as UTF-8 (the engine's result line and the self-test lines carry Korean paths)."""
    for name, fd in (('stdout', 1), ('stderr', 2)):
        if getattr(sys, name) is None:   # a windowed executable can start without standard streams
            try:
                setattr(sys, name, io.TextIOWrapper(io.FileIO(fd, 'w'), encoding='utf-8', line_buffering=True))
            except OSError:
                setattr(sys, name, open(os.devnull, 'w', encoding='utf-8'))
        elif hasattr(getattr(sys, name), 'reconfigure'):
            # redirected to a file or pipe, Windows uses the ANSI code page (cp1252 ...): printing a Korean path then
            # fails after the files are written ('charmap' codec ... exit 1). The window reads this output as UTF-8.
            getattr(sys, name).reconfigure(encoding='utf-8', errors='replace')


def engine_main(argv):
    """The packaged app converting one file in a child process: pdf2dwg --engine <converter arguments>."""
    utf8_streams()
    import pdf2dwg
    code = pdf2dwg.launch(argv)
    if code is not None:
        return code
    sys.argv = ['pdf2dwg', *argv]
    return pdf2dwg.run_cli()


if len(sys.argv) > 1 and sys.argv[1] == '--engine':
    if not getattr(sys, 'frozen', False):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts'))
    sys.exit(engine_main(sys.argv[2:]))


import webview                                   # noqa: E402
from webview.dom import DOMEventHandler          # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine                                    # noqa: E402

HERE = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
UI = HERE / 'ui' / 'index.html'
URLS = {'oda': engine.ODA_URL}
FILE_TYPES = ('PDF / image (*.pdf;*.png;*.jpg;*.jpeg;*.tif;*.tiff;*.bmp)', 'All files (*.*)')


def settings_path():
    if os.name == 'nt':
        base = Path(os.environ.get('APPDATA') or Path.home() / 'AppData' / 'Roaming')
    elif sys.platform == 'darwin':
        base = Path.home() / 'Library' / 'Application Support'
    else:
        base = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
    return base / 'pdf2dwg' / 'gui.json'


def load_settings():
    try:
        return json.loads(settings_path().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def save_settings(data):
    try:
        path = settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding='utf-8')
    except OSError:
        pass


def system_language():
    names = [os.environ.get(k, '') for k in ('LC_ALL', 'LC_MESSAGES', 'LANG')]
    try:
        names.append(locale.getlocale()[0] or '')
    except ValueError:
        pass
    if sys.platform == 'darwin':
        try:
            import subprocess
            names.append(subprocess.run(['defaults', 'read', '-g', 'AppleLanguages'], capture_output=True,
                                        text=True, timeout=5).stdout)
        except (OSError, subprocess.SubprocessError):
            pass
    if os.name == 'nt':
        try:
            import ctypes
            names.append(locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), ''))
        except (AttributeError, OSError):
            pass
    return 'ko' if any(n.lower().startswith('ko') or '"ko' in n.lower() for n in names) else 'en'


class Api:
    def __init__(self):
        self._window = None   # underscore: pywebview does not walk it when it exposes this API to the page
        self.job = None
        self.settings = load_settings()

    def _js(self, function, *args):
        if self._window:
            self._window.evaluate_js(f'{function}({", ".join(json.dumps(a, ensure_ascii=False) for a in args)})')

    def get_lang(self):
        return self.settings.get('lang') or system_language()

    def set_lang(self, lang):
        self.settings['lang'] = lang
        save_settings(self.settings)

    def pick_file(self):
        start = self.settings.get('last_dir') or str(Path.home())
        chosen = self._window.create_file_dialog(webview.FileDialog.OPEN, directory=start, file_types=FILE_TYPES)
        if chosen:
            path = chosen[0] if isinstance(chosen, (list, tuple)) else chosen
            self.settings['last_dir'] = str(Path(path).parent)
            save_settings(self.settings)
            self._js('setFile', str(path))

    def pick_folder(self):
        chosen = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        if chosen:
            return str(chosen[0] if isinstance(chosen, (list, tuple)) else chosen)
        return None

    def convert(self, path, options):
        if self.job:
            return
        lang = self.get_lang()

        def progress(pct, label):
            self._js('onProgress', pct, label)

        def done(result):
            self.job = None
            self._js('onDone', result)

        self.job = engine.Job(path, options, lang, progress, done)
        self.job.start()

    def cancel(self):
        if self.job:
            self.job.cancel()

    def reveal(self, path):
        if path:
            engine.reveal(path)

    def open_url(self, key):
        import webbrowser
        if key in URLS:
            webbrowser.open(URLS[key])


def bind(window, api):
    # a public attribute would make pywebview walk the window and, on Windows, its .NET form before the page counts
    # as loaded: thousands of errors, then 'Main window failed to start' after 20 s
    api._window = window

    def on_drop(event):
        files = (event.get('dataTransfer') or {}).get('files') or []
        for item in files:
            full = item.get('pywebviewFullPath')
            if full:
                api._js('setFile', full)
                return

    window.dom.document.events.drop += DOMEventHandler(on_drop, True, True)
    if os.environ.get('PDF2DWG_GUI_SELFTEST'):
        selftest(window, api, os.environ['PDF2DWG_GUI_SELFTEST'])


def selftest(window, api, spec):
    """PDF2DWG_GUI_SELFTEST='<file>|<out dir>|<pause seconds>': load the file, convert, then close. Used by the
    fresh-user test and for README screenshots (the pause leaves time to capture each state); the window is driven
    only through the same JavaScript functions the buttons call."""
    import threading
    import time
    pdf, out_dir, pause = (spec.split('|') + ['', ''])[:3]
    utf8_streams()          # the result lines name a Korean path; a redirected stdout on Windows is not UTF-8
    pause = float(pause or 0)

    def run():
        window.on_top = True                    # keep the window painted and visible while it is driven
        time.sleep(1.5 + pause)
        window.evaluate_js(f'setFile({json.dumps(pdf)})')
        time.sleep(pause)
        window.evaluate_js(f'outDir = {json.dumps(out_dir or None)}; convert();')
        for _ in range(1200):
            time.sleep(0.5)
            if api.job is None and window.evaluate_js('busy') is False:
                break
        time.sleep(1.0 + pause)
        result = window.evaluate_js('JSON.stringify(last)')
        print('SELFTEST_RESULT ' + str(result), flush=True)
        shown = window.evaluate_js("JSON.stringify(document.getElementById('result').innerText)")
        print('SELFTEST_SHOWN ' + str(shown), flush=True)       # the text the user sees in the result box
        window.destroy()

    threading.Thread(target=run, daemon=True).start()


def main():
    api = Api()
    # A file:// URL: pywebview then starts no local HTTP server (no port to collide, no firewall prompt).
    window = webview.create_window('PDF → DWG', url=UI.resolve().as_uri(), js_api=api, width=700, height=760, min_size=(560, 620),
                                   background_color='#f5f6f8')
    webview.start(bind, (window, api), private_mode=False, storage_path=str(settings_path().parent / 'webview'))


if __name__ == '__main__':
    main()
