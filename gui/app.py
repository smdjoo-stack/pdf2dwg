"""PDF -> DWG desktop window (pywebview: the system web view, WebView2 on Windows and WebKit on macOS).

Run from a source checkout:  python gui/app.py   (the converter's runtime must be set up: scripts/pdf2dwg.py --setup)
The packaged app (PyInstaller) runs this file; the same executable started with --engine converts one file."""
import io
import json
import locale
import os
from pathlib import Path
import sys
import threading
import time

os.environ.setdefault('ORT_DISABLE_TELEMETRY', '1')   # the OCR runtime sends no usage events; set before any import of it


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
CAD_TYPES = ('DXF / DWG (*.dxf;*.dwg)', 'All files (*.*)')
RULES_TYPES = ('JSON (*.json)', 'All files (*.*)')
RESET_TEXT = {   # the system's confirmation dialog before the user's learned data is deleted
    'ko': ('배운 내용을 모두 지울까요?', '지금까지 배운 규칙과 변환 기록을 이 컴퓨터에서 모두 지웁니다. 되돌릴 수 '
           '없습니다. 변환한 도면 파일은 지우지 않습니다.'),
    'en': ('Delete everything that was learned?', 'All learned rules and conversion records are deleted from this '
           'computer. This cannot be undone. Your converted drawings are not deleted.'),
}
FILE_TYPES = ('PDF / image (*.pdf;*.png;*.jpg;*.jpeg;*.tif;*.tiff;*.bmp)', 'All files (*.*)')


def settings_path():
    if os.name == 'nt':
        base = Path(os.environ.get('APPDATA') or Path.home() / 'AppData' / 'Roaming')
    elif sys.platform == 'darwin':
        base = Path.home() / 'Library' / 'Application Support'
    else:
        base = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
    return base / 'pdf2dwg' / 'gui.json'


def learn_dir():
    """Where the converter keeps what it learned: next to the window's settings, or where the variable says."""
    override = os.environ.get(engine.LEARN_ENV)
    return Path(override).expanduser() if override else settings_path().parent / 'learning'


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
        self._learn_lock = threading.Lock()        # one learning command at a time
        self._checks = engine.SelfCheck(lambda result: self._js('onSelfCheck', result))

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

        store = str(learn_dir()) if self._learning_on() else None

        def done(result):
            self.job = None
            self._js('onDone', result)
            if store and (result.get('learning') or {}).get('self_check') and self._learning_on():
                self._checks.add(str(path), store)      # in the background; the result is already on screen

        self.job = engine.Job(path, {**options, 'learn_store': store}, lang, progress, done)
        self.job.start()

    def cancel(self):
        if self.job:
            self.job.cancel()

    # -- learning. Every method returns plain data (or None when the user closed the dialog); the page words it.
    def _learning_on(self):
        return self.settings.get('learning', True) is not False

    def _pick(self, dialog, **options):
        chosen = self._window.create_file_dialog(dialog, **options)
        if not chosen:
            return None
        return str(chosen[0] if isinstance(chosen, (list, tuple)) else chosen)

    def _status(self):
        return engine.learn_command(learn_dir(), '--learn-status')

    def _change(self, *args):
        """A command that changes what was learned. A self-check that is still running would work on the state from
        before the change, so it is ended first; its drawing style stays unchecked and comes up again later."""
        with self._learn_lock:
            self._checks.stop()
            before = self._status() if args[0] in ('--teach', '--learn-import') else {}
            result = engine.learn_command(learn_dir(), *args)
            status = self._status()
        added = None
        if not before.get('error') and not status.get('error') and 'rules' in before and 'rules' in status:
            added = {k: max(0, status.get(k, 0) - before.get(k, 0)) for k in ('rules', 'vocab')}
        return {'result': result, 'status': status, 'added': added}

    def learning_status(self):
        on = self._learning_on()
        return {'on': on, 'status': self._status()}

    def set_learning(self, on):
        self.settings['learning'] = bool(on)
        save_settings(self.settings)
        if not on:
            self._checks.stop()
        return self.learning_status()

    def teach(self, path=None, near=None):
        """The user gives back a corrected drawing: chosen in a dialog (opened in the folder of the file `near`), or
        dropped on the window (path). The converter says whether it can read and match it."""
        if not path:
            folder = str(Path(near).parent) if near else self.settings.get('last_dir') or str(Path.home())
            path = self._pick(webview.FileDialog.OPEN, directory=folder, file_types=CAD_TYPES)
        return self._change('--teach', path) if path else None

    def undo_learning(self):
        return self._change('--learn-undo')

    def reset_learning(self):
        title, text = RESET_TEXT.get(self.get_lang(), RESET_TEXT['en'])
        return self._change('--learn-reset') if self._window.create_confirmation_dialog(title, text) else None

    def list_rules(self):
        rules = engine.learn_rules(learn_dir())
        rules.pop('pack', None)
        return rules

    def export_rules(self):
        """The rules file is made first: with nothing learned (or a broken store) no dialog opens and no file is written."""
        rules = engine.learn_rules(learn_dir())
        if rules.get('error') or not (rules['rules'] or rules['vocab'] or rules['filter']):
            return rules if rules.get('error') else {'empty': True}
        path = self._pick(webview.FileDialog.SAVE, save_filename='pdf2dwg-rules.json', file_types=RULES_TYPES)
        if not path:
            return None
        try:
            Path(path).write_text(rules['pack'], encoding='utf-8')
        except OSError as exc:
            return {'error': str(exc)}
        return {'exported': path, 'rules': len(rules['rules']), 'vocab': len(rules['vocab'])}

    def import_rules(self):
        path = self._pick(webview.FileDialog.OPEN, file_types=RULES_TYPES)
        return self._change('--learn-import', path) if path else None

    def _shutdown(self, *_):
        """The window is closing: end the background self-check, wait for it only briefly."""
        self._checks.stop(wait=3)

    def reveal(self, path):
        if path:
            engine.reveal(path)

    def open_url(self, key):
        import webbrowser
        if key in URLS:
            webbrowser.open(URLS[key])


PAGE_LOAD_NOTE_S = 180


def wait_for_page(window):
    """Wait until the page has loaded, however long a slow PC takes; the seconds it took, or None when the window was
    closed first. pywebview's own wait raises 'Main window failed to start' after 20 s (seen on the Windows CI runner,
    run 52644827316), and drag and drop was then never connected."""
    start, noted = time.monotonic(), False
    while not window.events.loaded.wait(1):
        if window.events.closed.is_set():       # this thread would keep the closed app running
            return None
        if not noted and time.monotonic() - start >= PAGE_LOAD_NOTE_S:
            noted = True
            print(f'the page has not loaded after {PAGE_LOAD_NOTE_S} s; still waiting', file=sys.stderr, flush=True)
    return time.monotonic() - start


def bind(window, api):
    """Started by webview.start() in a thread of its own, so waiting here never blocks the window."""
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

    load_s = wait_for_page(window)
    if load_s is None:
        return
    window.dom.document.events.drop += DOMEventHandler(on_drop, True, True)
    if os.environ.get('PDF2DWG_GUI_SELFTEST'):
        selftest(window, api, os.environ['PDF2DWG_GUI_SELFTEST'], load_s)


def selftest(window, api, spec, load_s):
    """PDF2DWG_GUI_SELFTEST='<file>|<out dir>|<pause seconds>': load the file, convert, then close. Used by the
    fresh-user test and for README screenshots (the pause leaves time to capture each state); the window is driven
    only through the same JavaScript functions the buttons call."""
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
        print(f'SELFTEST_RESULT {result} page_load_s={load_s:.1f}', flush=True)
        shown = window.evaluate_js("JSON.stringify(document.getElementById('result').innerText)")
        print('SELFTEST_SHOWN ' + str(shown), flush=True)       # the text the user sees in the result box
        window.destroy()

    threading.Thread(target=run, daemon=True).start()


def main():
    api = Api()
    # A file:// URL: pywebview then starts no local HTTP server (no port to collide, no firewall prompt).
    window = webview.create_window('PDF → DWG', url=UI.resolve().as_uri(), js_api=api, width=700, height=760, min_size=(560, 620),
                                   background_color='#f5f6f8')
    window.events.closing += api._shutdown      # also on Cmd+Q, where start() does not always return
    webview.start(bind, (window, api), private_mode=False, storage_path=str(settings_path().parent / 'webview'))
    api._shutdown()


if __name__ == '__main__':
    main()
