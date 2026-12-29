#!/usr/bin/env python3
"""The window side of learning: gui/engine.py and the Api methods of gui/app.py, with the real converter, a scratch
store and a stand-in window. Never the user's own settings folder: HOME, APPDATA and XDG_CONFIG_HOME point into a
temporary folder before app.py is imported.

Run: XDG_CACHE_HOME=<runtime cache> python gui/test_learning_ui.py   (needs pywebview and the converter runtime)"""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

GUI = Path(__file__).resolve().parent
REPO = GUI.parent
TMP = tempfile.TemporaryDirectory(prefix='학습 창 ')
WORK = Path(TMP.name)
HOME = WORK / '집'
HOME.mkdir()
# the converter's runtime stays where it is: its cache folder is fixed before HOME changes
if os.name != 'nt':
    os.environ.setdefault('XDG_CACHE_HOME', str(Path.home() / '.cache'))
os.environ.update(HOME=str(HOME), APPDATA=str(HOME / 'AppData'), XDG_CONFIG_HOME=str(HOME / '.config'))
os.environ.pop('PDF2DWG_LEARN_DIR', None)
os.environ.pop('PDF2DWG_GUI_SELFTEST', None)
sys.path[:0] = [str(GUI), str(REPO / 'scripts')]
import app  # noqa: E402
import engine  # noqa: E402
import pdf2dwg  # noqa: E402

PACK = {'kind': 'pdf2dwg-learning-pack', 'schema': 1, 'from_state': None, 'filter': None}


class Window:
    """Stand-in for the pywebview window: answers dialogs and keeps what the page was told."""

    def __init__(self):
        self.files, self.confirm, self.asked, self.calls = [], False, [], []

    def create_file_dialog(self, kind, **options):
        self.asked.append((kind, options))
        return self.files.pop(0) if self.files else None

    def create_confirmation_dialog(self, title, text):
        self.asked.append((title, text))
        return self.confirm

    def evaluate_js(self, code):
        self.calls.append(code)


def new_api(**settings):
    app.save_settings({'lang': 'ko', **settings})
    api = app.Api()
    api._window = Window()
    return api


def write_store(root, rules, vocab):
    """A learned state as scripts/learn.py stores it."""
    (root / 'states').mkdir(parents=True)
    (root / 'store.json').write_text(json.dumps({'schema': 1, 'active': 's0001', 'seen_styles': {}}), encoding='utf-8')
    (root / 'states' / 's0001.json').write_text(json.dumps(
        {'schema': 1, 'id': 's0001', 'parent': None, 'rules': rules, 'vocab': vocab, 'filter': None},
        ensure_ascii=False), encoding='utf-8')


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


class Base(unittest.TestCase):
    def setUp(self):
        self.store = WORK / f'저장소 {self._testMethodName}'
        patcher = mock.patch.dict(os.environ, {'PDF2DWG_LEARN_DIR': str(self.store)})
        patcher.start()
        self.addCleanup(patcher.stop)


class Wiring(Base):
    def test_folder_default_and_override(self):
        self.assertEqual(app.learn_dir(), self.store)
        del os.environ['PDF2DWG_LEARN_DIR']
        self.assertEqual(app.learn_dir(), app.settings_path().parent / 'learning')
        self.assertTrue(str(app.learn_dir()).startswith(str(HOME)), 'the tests must not see the real settings folder')

    def test_store_argument_and_environment(self):
        args, _, _ = engine.build_args(WORK / 'a.pdf', {'learn_store': '/x/learning'})
        self.assertEqual(args[args.index('--learn-store') + 1], '/x/learning')
        self.assertNotIn('--learn-store', engine.build_args(WORK / 'a.pdf', {'learn_store': None})[0])
        # with learning off in the window, the variable must not switch it on inside the converter
        self.assertNotIn('PDF2DWG_LEARN_DIR', engine.child_env())

    def test_on_by_default_and_the_switch_is_kept(self):
        def store_of(api):
            with mock.patch.object(engine, 'Job') as job:
                api.convert('a.pdf', {'scale': 'auto'})
            return job.call_args.args[1]['learn_store']
        api = new_api()
        self.assertEqual(store_of(api), str(self.store))
        self.assertFalse(api.set_learning(False)['on'])
        again = app.Api()
        self.assertFalse(again._learning_on())
        self.assertIsNone(store_of(again))
        self.assertTrue(again.set_learning(True)['on'])

    def test_result_from_report(self):
        notice = {'id': 'new', 'ko': '가', 'en': 'a'}
        got = engine.learning_result([
            {'learning': {'applied': [{'rule': 'r', 'before': '연관', 'after': '현관', 'box': [1, 2, 3, 4]}], 'notice': notice}},
            {'learning': {'applied': [{'before': '=', 'after': None}], 'self_check_suggested': True}},
            {'learning': {'applied': [{'rule': 'reread:word', 'before': None, 'after': '거실', 'box': [1, 2, 3, 4]}]}}])
        self.assertEqual(got, {'available': True, 'notice': notice, 'self_check': True, 'applied': [
            {'before': '연관', 'after': '현관'}, {'before': '=', 'after': None}, {'before': None, 'after': '거실'}]})
        self.assertFalse(engine.learning_result([{'mode': 'raster'}])['available'])

    def test_scale_and_turn_of_vector_pages(self):
        got = engine.vector_facts([
            {'page': 1, 'mode': 'vector', 'scale_source': 'dimensions', 'scale_ratio': 150.9, 'scale_standard': 150,
             'scale_print_percent': -.6, 'scale_dimensions': [{}, {}, {}], 'scale_printed': [75, 150], 'turned_degrees': 90},
            {'page': 2, 'mode': 'vector', 'scale_source': 'paper', 'scale_ratio': 1, 'scale_standard': None},
            {'page': 3, 'mode': 'raster', 'scale_source': 'OCR consensus'}, {'page': 4, 'mode': 'vector'}])
        self.assertEqual(got, [
            {'page': 1, 'source': 'dimensions', 'scale': 150, 'print': -.6, 'count': 3, 'printed': [75, 150], 'turn': 90},
            {'page': 2, 'source': 'paper', 'scale': 1, 'print': None, 'count': 0, 'printed': [], 'turn': 0}])

    def test_page_has_every_string_in_both_languages(self):
        page = (GUI / 'ui' / 'index.html').read_text(encoding='utf-8')
        ko, en = page[page.index('  ko: {'):page.index('  en: {')], page[page.index('  en: {'):page.index('const CAD')]
        used = set(re.findall(r'data-t="(\w+)"', page)) | set(re.findall(r"\bt\('(\w+)'\)", page))
        used |= set(re.findall(r"(?:accepted|kept|rejected|unmatched|unreadable): '(\w+)'", page))
        used |= {w for pair in re.findall(r"t\([^()']*\? '(\w+)' : '(\w+)'\)", page) for w in pair}
        self.assertGreater(len(used), 60)
        for name, table in (('ko', ko), ('en', en)):
            missing = [k for k in sorted(used) if not re.search(rf'\b{k}:', table)]
            self.assertEqual(missing, [], name)
        codes = [re.findall(r'^      (\w+): ', table[table.index('why: {'):], re.M) for table in (ko, en)]
        self.assertEqual(codes[0], codes[1])
        self.assertEqual(set(codes[0]), {'worse_somewhere', 'contradicts_known_words', 'guard_set_missing',
                                         'reread_not_checkable',
                                         'pack_unreadable', 'pack_unknown_version', 'pack_malformed'})

    def test_ocr_runtime_events_are_off(self):
        with mock.patch.dict(os.environ):
            os.environ.pop('ORT_DISABLE_TELEMETRY', None)
            self.assertEqual(engine.child_env()['ORT_DISABLE_TELEMETRY'], '1')
        source = (GUI / 'app.py').read_text(encoding='utf-8')
        self.assertLess(source.index("setdefault('ORT_DISABLE_TELEMETRY', '1')"), source.index('import pdf2dwg'))

    def test_packaged_files(self):
        spec = (GUI / 'pdf2dwg_gui.spec').read_text(encoding='utf-8')
        self.assertIn("ROOT / 'scripts' / 'learn.py'", spec)
        self.assertIn("ROOT / 'learn' / 'guard_set.json'), 'learn'", spec)
        self.assertIn("'learn'", spec[spec.index('hidden ='):])
        sys.path.insert(0, str(REPO / 'release'))
        import build_zip
        for rel in ('scripts/learn.py', 'learn/guard_set.json'):
            self.assertIn(rel, build_zip.FILES)
            self.assertTrue((REPO / rel).is_file())


class Commands(Base):
    def test_status_rules_export_undo_reset(self):
        api = new_api()
        self.assertEqual(api.export_rules(), {'empty': True})
        self.assertEqual(api._window.asked, [], 'nothing learned: no save dialog')
        write_store(self.store, {'연관': '현관'}, ['펜트리', '가족실'])
        status = api.learning_status()
        self.assertTrue(status['on'])
        self.assertEqual((status['status']['rules'], status['status']['vocab']), (1, 2))
        self.assertEqual(api.list_rules(), {'rules': [['연관', '현관']], 'vocab': ['가족실', '펜트리'], 'filter': False})
        self.assertIsNone(api.export_rules(), 'dialog closed')
        target = WORK / '내보낸 규칙.json'
        api._window.files = [str(target)]
        self.assertEqual(api.export_rules(), {'exported': str(target), 'rules': 1, 'vocab': 2})
        self.assertEqual(json.loads(target.read_text(encoding='utf-8'))['rules'], {'연관': '현관'})
        undone = api.undo_learning()
        self.assertEqual((undone['result']['undone'], undone['status']['rules']), ('s0001', 0))
        self.assertIsNone(api.undo_learning()['result']['undone'])
        # delete all: only after the confirmation, in the window's language
        self.assertIsNone(api.reset_learning())
        self.assertIn('지울까요', api._window.asked[-1][0])
        self.assertTrue((self.store / 'store.json').exists())
        api._window.confirm = True
        self.assertTrue(api.reset_learning()['result']['reset'])
        self.assertEqual(list(self.store.iterdir()), [])

    def test_import(self):
        api = new_api()
        self.assertIsNone(api.import_rules())
        bad, good = WORK / '다른 파일.json', WORK / '규칙.json'
        bad.write_text('{"a": 1}', encoding='utf-8')
        # the store already knows part of the pack; a pack the guard refuses changes nothing
        good.write_text(json.dumps({**PACK, 'rules': {}, 'vocab': ['펜트리']}, ensure_ascii=False), encoding='utf-8')
        api._window.files = [str(bad), str(good)]
        got = api.import_rules()
        self.assertEqual(got['result']['verdict'], 'rejected')
        self.assertTrue(got['result']['reason'])
        self.assertEqual(got['added'], {'rules': 0, 'vocab': 0})
        got = api.import_rules()
        self.assertIn(got['result']['verdict'], ('accepted', 'rejected'))
        self.assertEqual(got['added']['vocab'], got['status']['vocab'])

    def test_broken_store_is_an_answer_not_an_exception(self):
        self.store.mkdir()
        (self.store / 'store.json').write_text('{"schema": 99}', encoding='utf-8')
        api = new_api()
        self.assertTrue(api.learning_status()['status']['error'])
        self.assertTrue(api.list_rules()['error'])
        self.assertTrue(api.export_rules()['error'])
        self.assertTrue(api.undo_learning()['result']['error'])
        api._window.confirm = True
        self.assertNotIn('error', api.reset_learning()['status'], 'delete all starts again from an empty store')

    def test_teach_answers(self):
        api = new_api()
        self.assertIsNone(api.teach())
        broken, dwg = WORK / '깨진 도면.dxf', WORK / '도면.dwg'
        broken.write_text('not a drawing', encoding='utf-8')
        dwg.write_bytes(b'AC1024')
        self.assertTrue(api.teach(str(broken))['result']['error'])
        with mock.patch.dict(os.environ, {'PDF2DWG_TEST_HIDE_SYSTEM_TOOLS': '1'}):
            got = api.teach(str(dwg))['result']
        self.assertEqual(got['verdict'], 'unreadable')
        self.assertIn('DXF', got['message_ko'])
        api._window.files = [str(broken)]
        api.teach(None, str(WORK / '결과' / 'a.dxf'))
        self.assertEqual(api._window.asked[-1][1]['directory'], str(WORK / '결과'), 'opens next to the converted file')

    def test_converter_that_cannot_start(self):
        with mock.patch.object(engine, 'command', return_value=[str(WORK / 'nothing here')]):
            self.assertIn('error', engine.learn_command(self.store, '--learn-status'))
            self.assertIn('error', engine.learn_rules(self.store))


class Conversions(Base):
    def convert(self, api, path, **options):
        api.convert(str(path), {'scale': 50, 'dwg': False, 'out_dir': str(WORK / '결과'), **options})
        end = time.monotonic() + 120
        while api.job and time.monotonic() < end:
            time.sleep(.05)
        done = [c for c in api._window.calls if c.startswith('onDone(')]
        return json.loads(done[-1][len('onDone('):-1])

    @classmethod
    def setUpClass(cls):
        code = ('import sys; sys.path.insert(0, sys.argv[1]); from pathlib import Path; import make_office as m; '
                'd = Path(sys.argv[2]); m.write_pdf(m.drawing("A", 8301), d / "도면.pdf", d / "도면.truth.json"); '
                'm.scan(d / "도면.pdf", d / "스캔.png", 150, 8301)')
        subprocess.run([str(pdf2dwg.RUNTIME_PYTHON), '-B', '-c', code, str(REPO / 'learn'), str(WORK)], check=True)

    def test_scan_notice_teach_off_and_broken(self):
        api = new_api()
        got = self.convert(api, WORK / '스캔.png')
        self.assertTrue(got['ok'], got)
        self.assertTrue(got['learning']['available'])
        self.assertTrue(got['learning']['notice']['ko'] and got['learning']['notice']['en'])
        self.assertFalse(got['learning']['self_check'])
        self.assertEqual(api.learning_status()['status']['records'], 1)
        taught = api.teach(got['dxf'])       # given back unchanged: found again, whatever is learned from it
        self.assertEqual(taught['result']['record'], json.loads(
            Path(got['dxf']).with_suffix('.json').read_text(encoding='utf-8'))['pages'][0]['learning']['record']
            .strip('{}').replace('-', '').lower())
        self.assertIsNone(self.convert(api, WORK / '스캔.png')['learning']['notice'], 'one notice per style')
        # a broken store: the conversion still works and the page is told that learning was not available
        (self.store / 'store.json').write_text('broken', encoding='utf-8')
        got = self.convert(api, WORK / '스캔.png')
        self.assertTrue(got['ok'])
        self.assertFalse(got['learning']['available'])
        # learning off: nothing about learning in the result, nothing written, although the variable is set
        api._window.confirm = True
        api.reset_learning()
        api.set_learning(False)
        got = self.convert(api, WORK / '스캔.png')
        self.assertTrue(got['ok'])
        self.assertNotIn('learning', got)
        self.assertEqual(list(self.store.iterdir()), [])

    def test_self_check_runs_after_the_result(self):
        api = new_api()
        got = self.convert(api, WORK / '도면.pdf')
        self.assertTrue(got['ok'], got)
        self.assertTrue(got['learning']['self_check'])
        end = time.monotonic() + 5
        while not api._checks.running and time.monotonic() < end:
            time.sleep(.01)
        self.assertTrue(api._checks.running, 'the result was shown while the self-check had yet to finish')
        self.assertEqual(api.learning_status()['status']['records'], 1, 'the window keeps answering meanwhile')
        end = time.monotonic() + 150
        while api._checks.running and time.monotonic() < end:
            time.sleep(.1)
        said = [c for c in api._window.calls if c.startswith('onSelfCheck(')]
        self.assertEqual(len(said), 1)
        self.assertNotIn('error', json.loads(said[0][len('onSelfCheck('):-1]))
        self.assertFalse(self.convert(api, WORK / '도면.pdf')['learning']['self_check'], 'once per style')

    def test_quitting_ends_the_self_check(self):
        pids = WORK / 'pids.txt'
        # stands for the converter: starts a child of its own, as the source checkout and Tesseract do
        code = ('import os, subprocess, sys, time; c = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"]); '
                f'open({str(pids)!r}, "w").write(f"{{os.getpid()}} {{c.pid}}"); time.sleep(60)')
        api = new_api()
        with mock.patch.object(engine, 'command', return_value=[sys.executable, '-c', code]):
            api._checks.add('a.pdf', str(self.store))
            api._checks.add('b.pdf', str(self.store))
            end = time.monotonic() + 20
            while not (pids.exists() and len(pids.read_text().split()) == 2) and time.monotonic() < end:
                time.sleep(.05)
            running = [int(p) for p in pids.read_text().split()]
            if os.name != 'nt':
                self.assertTrue(all(alive(p) for p in running))
                self.assertGreaterEqual(os.getpriority(os.PRIO_PROCESS, running[0]), 10, 'low priority')
            start = time.monotonic()
            api._shutdown()
        self.assertLess(time.monotonic() - start, 3)
        self.assertFalse(api._checks.running)
        self.assertEqual(len(api._checks.waiting), 0)
        if os.name != 'nt':
            time.sleep(.3)
            self.assertFalse(any(alive(p) for p in running), 'the converter and what it started are gone')
        self.assertEqual(api._window.calls, [], 'a stopped check reports nothing to a closing window')


if __name__ == '__main__':
    try:
        result = unittest.main(exit=False, verbosity=2).result
    finally:
        TMP.cleanup()
    sys.exit(0 if result.wasSuccessful() else 1)
