"""End-to-end tests of learning with the real converter on generated drawings (learn/make_office.py, seeds 8201+).
Run inside the converter's runtime: python scripts/test_learn_e2e.py (exit 0 = pass). Takes about a minute.
Every folder has a Korean name; one test runs convert, teach, self-check and a pack import in-process with sockets
blocked."""
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'learn'))
import learn as L  # noqa: E402
import make_office  # noqa: E402

ENGINE = HERE / 'pdf2dwg.py'
PPI = 150
TMP = tempfile.TemporaryDirectory(prefix='학습 e2e ')
WORK = Path(TMP.name)
GEN = WORK / '생성 도면'


def engine(*args, env=None):
    done = subprocess.run([sys.executable, '-X', 'utf8', str(ENGINE), *map(str, args)], capture_output=True,
                          env={**os.environ, **(env or {})})
    return done.returncode, done.stdout.decode('utf-8', 'replace'), done.stderr.decode('utf-8', 'replace')


def drawing(office, seed):
    stem = f'{office}-{seed}'
    pdf = GEN / f'{stem}.pdf'
    if not pdf.exists():
        GEN.mkdir(parents=True, exist_ok=True)
        make_office.write_pdf(make_office.drawing(office, seed), pdf, GEN / f'{stem}.truth.json')
        make_office.scan(pdf, GEN / f'{stem}-{PPI}n.png', PPI, seed)
    return pdf, GEN / f'{stem}-{PPI}n.png', GEN / f'{stem}.truth.json'


def convert(png, out, *extra):
    stem = png.stem
    code, stdout, stderr = engine(png, '--out-dir', out, '--stem', stem, '--dwg-engine', 'none', '--paper-scale', '50',
                                  *extra)
    assert code == 0, (code, stdout, stderr)
    return out / f'{stem}.dxf', json.loads((out / f'{stem}.json').read_text(encoding='utf-8')), stderr


def corrected(dxf, report, truth, dest):
    """Simulated CAD edit from the truth (change, delete, add), keeping our header."""
    import ezdxf
    sx, sy = report['pages'][0]['mm_per_pixel_xy']
    h_img = round(json.loads(truth.read_text(encoding='utf-8'))['page_pt'][1] * PPI / 72)
    truths = make_office.truths_px(truth, PPI)
    for t in truths:
        t['t'] = L.emit_text(t['t'])
    doc = ezdxf.readfile(str(dxf))
    msp = doc.modelspace()
    texts = [e for e in msp if e.dxftype() == 'TEXT']
    emitted = [(e.dxf.text, e.get_placement()[1][0] / sx, h_img - e.get_placement()[1][1] / sy, e.dxf.height / sy / .84)
               for e in texts]
    pairs = dict(L.match(emitted, truths))
    for i, e in enumerate(texts):
        if i not in pairs:
            msp.delete_entity(e)
        elif truths[pairs[i]]['t'] != e.dxf.text:
            e.dxf.text = truths[pairs[i]]['t']
    for j, t in enumerate(truths):
        if j not in set(pairs.values()):
            msp.add_text(t['t'], dxfattribs={'height': 50}).set_placement((t['x'] * sx, (h_img - t['y']) * sy))
    doc.saveas(str(dest))


class E2E(unittest.TestCase):
    def test_off_and_empty_store_give_the_same_drawing(self):
        _, png, _ = drawing('A', 8201)
        off_dxf, off_json, _ = convert(png, WORK / '끔')
        store = WORK / '빈 저장소'
        on_dxf, on_json, stderr = convert(png, WORK / '켬', '--learn-store', store)
        self.assertEqual(L.dxf_signature(off_dxf), L.dxf_signature(on_dxf))
        self.assertNotIn('learning', off_json['pages'][0])
        strip = lambda j: [{k: v for k, v in p.items() if k != 'learning'} for p in j['pages']]  # noqa: E731
        self.assertEqual(strip(off_json), strip(on_json))
        self.assertIn('learning:', stderr)
        import ezdxf
        guid = ezdxf.readfile(str(on_dxf)).header['$FINGERPRINTGUID']
        self.assertEqual(guid, on_json['pages'][0]['learning']['record'])
        self.assertRegex(guid, r'^\{[0-9A-F]{8}-[0-9A-F]{4}-4[0-9A-F]{3}-[89AB][0-9A-F]{3}-[0-9A-F]{12}\}$')
        self.assertNotEqual(ezdxf.readfile(str(off_dxf)).header['$FINGERPRINTGUID'], guid)
        record = L.Store.open(store)[0].record(guid.strip('{}').replace('-', '').lower())
        self.assertEqual([p['page'] for p in record['pages']], [1])
        # the record's emitted texts are the DXF's texts, and learn.select mirrors the emit loop
        page = record['pages'][0]
        emitted = sorted((w['emit']['text'], round(w['emit']['x'], 1), round(w['emit']['y'], 1))
                         for w in page['words'] if w.get('emit'))
        dxf_texts = sorted((t, round(x, 1), round(y, 1)) for t, x, y, _ in L.dxf_texts(ezdxf.readfile(str(on_dxf))))
        self.assertEqual(emitted, dxf_texts)
        self.assertEqual(sorted(t for _, t, _ in L.select(page['words'])), sorted(t for t, _, _ in emitted))
        self.assertTrue(all(w['drop'] in (None, 'chars', 'conf', 'dedupe') for w in page['words']))
        blob = b''.join(p.read_bytes() for p in store.rglob('*') if p.is_file())
        self.assertFalse(any(m in blob for m in (b'%PDF', b'\x89PNG', b'\xff\xd8\xff')))

    def test_readonly_and_broken_store(self):
        _, png, _ = drawing('B', 8202)
        off_dxf, _, _ = convert(png, WORK / 'ro 끔')
        store = WORK / '읽기 전용'
        dxf, report, _ = convert(png, WORK / 'ro 켬', '--learn-store', store, '--learn-readonly')
        self.assertFalse(store.exists() and any(store.rglob('*')))
        self.assertIsNone(report['pages'][0]['learning']['record'])
        broken = WORK / '깨진 저장소'
        broken.mkdir()
        (broken / 'store.json').write_text('{"schema": 1, "active": "s0042"}', encoding='utf-8')
        dxf2, report2, stderr = convert(png, WORK / '깨짐', '--learn-store', broken)
        self.assertIn('learning store ignored', ' '.join(report2['warnings']))
        self.assertNotIn('learning', report2['pages'][0])
        self.assertEqual(L.dxf_signature(dxf2), L.dxf_signature(off_dxf))
        self.assertEqual(L.dxf_signature(dxf), L.dxf_signature(off_dxf))

    def test_converter_without_its_learning_module(self):
        # an install that copied only pdf2dwg.py (install.ps1 before learn-1229): convert without learning, warn
        import shutil
        _, png, _ = drawing('B', 8202)
        alone = WORK / '변환기만'
        alone.mkdir(exist_ok=True)
        shutil.copy2(ENGINE, alone / 'pdf2dwg.py')
        off_dxf, _, _ = convert(png, WORK / '모듈 없음 끔')
        out = WORK / '모듈 없음'
        done = subprocess.run([sys.executable, '-X', 'utf8', '-I', str(alone / 'pdf2dwg.py'), str(png), '--out-dir', str(out),
                               '--stem', png.stem, '--dwg-engine', 'none', '--paper-scale', '50', '--learn-store',
                               str(WORK / '모듈 없음 저장소')], capture_output=True)
        stderr = done.stderr.decode('utf-8', 'replace')
        self.assertEqual(done.returncode, 0, stderr[-800:])
        self.assertIn('learning is off', stderr)
        report = json.loads((out / f'{png.stem}.json').read_text(encoding='utf-8'))
        self.assertIn('learning is off', ' '.join(report['warnings']))
        self.assertNotIn('learning', report['pages'][0])
        self.assertEqual(L.dxf_signature(out / f'{png.stem}.dxf'), L.dxf_signature(off_dxf))
        self.assertFalse((WORK / '모듈 없음 저장소').exists())
        done = subprocess.run([sys.executable, '-X', 'utf8', '-I', str(alone / 'pdf2dwg.py'), '--teach',
                               str(out / f'{png.stem}.dxf'), '--learn-store', str(WORK / '모듈 없음 저장소')],
                              capture_output=True)
        self.assertEqual(done.returncode, 1)
        result = json.loads(done.stdout.decode('utf-8').strip().splitlines()[-1])
        self.assertEqual((result['code'], result['reason_code']), ('failed', 'learning_not_installed'))
        self.assertFalse(list(alone.glob('__pycache__')))

    def test_teach_unmatched_and_dwg_message(self):
        import ezdxf
        store = WORK / '낯선 도면 저장소'
        doc = ezdxf.new('R2010')
        doc.modelspace().add_text('다른 도면').set_placement((10, 10))
        doc.saveas(WORK / '낯선 도면.dxf')
        code, stdout, _ = engine('--teach', WORK / '낯선 도면.dxf', '--learn-store', store)
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(stdout)['verdict'], 'unmatched')
        (WORK / '도면.dwg').write_bytes(b'AC1024')
        code, stdout, _ = engine('--teach', WORK / '도면.dwg', '--learn-store', store,
                                 env={'PDF2DWG_TEST_HIDE_SYSTEM_TOOLS': '1'})
        self.assertEqual(code, 2)
        self.assertIn('DXF', json.loads(stdout)['message'])
        code, _, stderr = engine('--teach', WORK / '낯선 도면.dxf')
        self.assertEqual(code, 2)
        self.assertIn('learning store is needed', stderr)

    def test_self_check_once_per_style_and_time_cap(self):
        pdf, _, _ = drawing('A', 8203)
        store = WORK / '자가 점검'
        code, stdout, stderr = engine('--self-check', pdf, '--learn-store', store, '--time-cap', '0.001')
        result = json.loads(stdout)
        self.assertTrue(result['timed_out'], result)
        self.assertEqual(result['cases'], [])
        code, stdout, _ = engine('--self-check', pdf, '--learn-store', store)
        self.assertEqual(json.loads(stdout)['skipped'], [{'page': 1, 'why': 'style already checked'}])
        code, stdout, stderr = engine('--self-check', pdf, '--learn-store', store, '--force')
        result = json.loads(stdout)
        self.assertEqual(code, 0, stderr)
        self.assertEqual(len(result['cases']), 3, result)
        self.assertIn(result['verdict'], ('accepted', 'kept', 'rejected'))
        self.assertLess(result['seconds_total'], 90)
        status = L.Store.open(store)[0].status()
        self.assertEqual(status['cases'] + status['rejected_cases'], 3)
        meta = json.loads((store / 'store.json').read_text(encoding='utf-8'))
        self.assertTrue(all(v.get('selfchecked') for v in meta['seen_styles'].values()))

    def test_teach_learns_and_undo_reset_restore(self):
        _, png, truth = drawing('A', 8204)
        store = WORK / '가르치기'
        base_dxf, report, _ = convert(png, WORK / '가르치기 전', '--learn-store', store)
        dest = WORK / '고친 도면.dxf'
        corrected(base_dxf, report, truth, dest)
        code, stdout, stderr = engine('--teach', dest, '--learn-store', store)
        result = json.loads(stdout)
        self.assertEqual(code, 0, stderr)
        self.assertEqual(result['matched_by'], 'guid')
        self.assertIn(result['verdict'], ('accepted', 'kept', 'rejected'))
        self.assertLess(result['seconds_total'], 5)
        after_dxf, after, _ = convert(png, WORK / '가르친 후', '--learn-store', store, '--learn-readonly')
        if result['verdict'] == 'accepted':
            self.assertTrue(after['pages'][0]['learning']['applied'])
            self.assertNotEqual(L.dxf_signature(after_dxf), L.dxf_signature(base_dxf))
        engine('--learn-undo', '--learn-store', store)
        undo_dxf, _, _ = convert(png, WORK / '되돌린 후', '--learn-store', store, '--learn-readonly')
        self.assertEqual(L.dxf_signature(undo_dxf), L.dxf_signature(base_dxf))
        engine('--teach', dest, '--learn-store', store)
        engine('--learn-reset', '--learn-store', store)
        reset_dxf, _, _ = convert(png, WORK / '지운 후', '--learn-store', store, '--learn-readonly')
        self.assertEqual(L.dxf_signature(reset_dxf), L.dxf_signature(base_dxf))
        self.assertEqual(sorted(store.iterdir()), [])

    def test_learned_second_reading_adds_missed_texts(self):
        store = WORK / '다시 읽기'
        results = []
        for seed in (8206, 8207):
            _, png, truth = drawing('A', seed)
            dxf, report, _ = convert(png, WORK / '다시 전', '--learn-store', store)
            self.assertFalse([a for p in report['pages'] for a in p['learning']['applied']] if not results else [])
            corrected(dxf, report, truth, WORK / f'다시 {seed}.dxf')
            code, stdout, stderr = engine('--teach', WORK / f'다시 {seed}.dxf', '--learn-store', store)
            self.assertEqual(code, 0, stderr)
            results.append(json.loads(stdout))
        self.assertTrue(results[-1]['reread']['on'], results)
        self.assertGreaterEqual(results[-1]['reread']['usable'], 16)
        for seed in (8206, 8207):
            _, png, truth = drawing('A', seed)
            off, _, _ = convert(png, WORK / '다시 끔')
            on, report, _ = convert(png, WORK / '다시 켬', '--learn-store', store, '--learn-readonly')
            added = [a for a in report['pages'][0]['learning']['applied'] if a['rule'].startswith('reread:')]
            truths = {L.emit_text(t['t']) for t in make_office.truths_px(truth, PPI)}
            self.assertTrue(added)
            self.assertLessEqual({a['after'] for a in added}, truths)       # every added text stands on the drawing
            self.assertNotEqual(L.dxf_signature(on), L.dxf_signature(off))
        for record in (store / 'records').glob('*.json'):
            for page in json.loads(record.read_text(encoding='utf-8'))['pages']:
                self.assertEqual(set(page['rereads']), {'stamp', 'items'})
                for item in page['rereads']['items']:
                    self.assertLessEqual(set(item), {'t', 'conf', 'box', 'emit'})
        pack = WORK / '다시 규칙.json'
        self.assertEqual(engine('--learn-export', pack, '--learn-store', store)[0], 0)
        text = pack.read_text(encoding='utf-8')
        for private in ('reread', 'stamp', 'box', str(WORK), '"cases"'):
            self.assertNotIn(private, text)

    def test_second_reading_without_a_score_is_left_out(self):
        import numpy as np
        sys.argv = ['pdf2dwg']
        import pdf2dwg as P
        gray = np.full((100, 200), 255, np.uint8)
        gray[40:60, 50:110] = 0
        prob = np.zeros(gray.shape, np.float32)
        prob[38:62, 48:112] = .9
        read = lambda txts, scores: mock.patch.object(  # noqa: E731
            P, 'rapid_engine', return_value=lambda *a, **k: mock.Mock(txts=txts, scores=scores))
        with mock.patch.object(P, 'TEXT_MAP', [prob]):
            with read(('거실',), (.97,)):
                self.assertEqual([i['t'] for i in P.reread_places(gray, [])], ['거실'])
            for txts, scores in ((('거실',), None), (('거실',), ()), (None, None), ((), ())):
                with read(txts, scores):
                    self.assertEqual(P.reread_places(gray, []), [], (txts, scores))

    def test_learning_off_never_reads_a_second_time(self):
        _, png, _ = drawing('A', 8206)
        sys.argv = ['pdf2dwg']
        import pdf2dwg as P
        P.TESSERACT = P.find_tesseract()
        with mock.patch.object(P, 'reread_places', side_effect=AssertionError('read again')) as places, \
                mock.patch.object(P, 'reread_stamp', side_effect=AssertionError('stamp asked')), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            sys.argv = ['pdf2dwg', str(png), '--out-dir', str(WORK / '끔 확인'), '--dwg-engine', 'none',
                        '--paper-scale', '50']
            self.assertEqual(P.run_cli(), 0)
        self.assertFalse(places.called)

    @unittest.skipUnless(sys.platform == 'darwin', 'the folder checked here is where macOS builds of onnxruntime write')
    def test_ocr_runtime_queues_no_telemetry(self):
        # native code: the blocked Python sockets below cannot see it, so its event queue on disk is checked instead
        _, png, _ = drawing('A', 8205)
        home, out = WORK / '새 사용자', WORK / '원격 측정 없음'
        home.mkdir()
        cache = os.environ.get('XDG_CACHE_HOME') or str(Path.home() / '.cache')
        code, _, err = engine(png, '--out-dir', out, '--stem', 't', '--dwg-engine', 'none', '--paper-scale', '50',
                              '--ocr-engine', 'rapid', env={'HOME': str(home), 'XDG_CACHE_HOME': cache})
        self.assertEqual(code, 0, err)
        self.assertEqual([str(p) for p in home.rglob('*onnxruntime*')], [])

    def test_ocr_runtime_switch_is_called(self):
        sys.argv = ['pdf2dwg']
        import pdf2dwg as P
        self.assertEqual(os.environ.get('ORT_DISABLE_TELEMETRY'), '1')
        try:
            import onnxruntime
        except ImportError:
            self.skipTest('onnxruntime is not installed')
        for use in (P.rapid_available, P.rapid_engine):
            P._RAPID = None
            with mock.patch.object(onnxruntime, 'disable_telemetry_events', create=True) as off:
                use()
            self.assertTrue(off.called, use.__name__)
        with mock.patch.dict(sys.modules, {'onnxruntime': type(sys)('onnxruntime')}):
            P.quiet_onnxruntime()                  # a build without the function: no error

    def test_no_network_in_process(self):
        def blocked(*args, **kwargs):
            raise OSError('network use attempted')
        pdf, png, truth = drawing('A', 8205)
        store = WORK / '네트워크 없음'
        sys.argv = ['pdf2dwg']
        import pdf2dwg as P
        P.TESSERACT = P.find_tesseract()
        def run(*args):
            sys.argv = ['pdf2dwg', *map(str, args)]
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                code = P.run_cli()
            return code, out.getvalue(), err.getvalue()
        with mock.patch.object(socket, 'socket', blocked), mock.patch.object(socket, 'create_connection', blocked), \
                mock.patch.object(socket, 'getaddrinfo', blocked):
            code, out, err = run(png, '--out-dir', WORK / '망 없음', '--dwg-engine', 'none', '--paper-scale', '50',
                                 '--learn-store', store)
            self.assertEqual(code, 0, err)
            report = json.loads((WORK / '망 없음' / f'{png.stem}.json').read_text(encoding='utf-8'))
            dest = WORK / '망 없음 고침.dxf'
            corrected(WORK / '망 없음' / f'{png.stem}.dxf', report, truth, dest)
            code, out, err = run('--teach', dest, '--learn-store', store)
            self.assertEqual(code, 0, err)
            code, out, err = run('--self-check', pdf, '--learn-store', store, '--force')
            self.assertEqual(code, 0, err)
            pack = WORK / '규칙.json'
            self.assertEqual(run('--learn-export', pack, '--learn-store', store)[0], 0)
            code, out, err = run('--learn-import', pack, '--learn-store', WORK / '다른 사람')
            self.assertEqual(code, 0, err)
            self.assertIn(json.loads(out)['verdict'], ('accepted', 'rejected'))
        self.assertIsNone(P.LEARN[0])


if __name__ == '__main__':
    try:
        result = unittest.main(exit=False, verbosity=2).result
    finally:
        TMP.cleanup()
    sys.exit(0 if result.wasSuccessful() else 1)
