"""Unit tests of scripts/learn.py (learning from use): python scripts/test_learn.py (exit 0 = pass).
Needs numpy and ezdxf only; no OCR, no network (every test runs with sockets blocked)."""
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import learn as L  # noqa: E402

ROOMS = ('안방', '주방', '부엌', '현관', '욕실', '화장실', '다용도실', '세탁실', '식당', '침실', '거실', '발코니', '창고',
         '서재', '보일러실', '다락', '베란다', '계단실', '복도', '로비', '주차장', '대피공간')
MAGIC = (b'%PDF', b'\x89PNG', b'\xff\xd8\xff', b'II*\x00', b'MM\x00*', b'GIF8')


def word(t, x, y, conf=95., eng='rapid', h=20, prob=.9, drop=None):
    return {'t': t, 'box': [x, y, 22 * max(len(t), 1), h], 'conf': conf, 'cn': L.norm_conf(conf, eng), 'eng': eng,
            'prob': prob, 'vert': False, 'drop': drop}


def truth(t, x, y, h=20):
    return {'t': t, 'x': x + 11 * max(len(t), 1), 'y': y + h / 2, 'h': h}


def case(cid, pairs, source='teach', extra_words=()):
    """pairs: (read, true, x, y[, conf]); read None = missed, true None = false text. Default conf: 95 for a right
    read, 80 for a misread (below the RapidOCR keep limit .90: a rule from one case may rewrite it; learn-1229 A2.3)."""
    words, truths = list(extra_words), []
    for p in pairs:
        read, true, x, y = p[:4]
        conf = p[4] if len(p) > 4 else (80. if read is not None and true is not None and read != true else 95.)
        if read is not None:
            words.append(word(read, x, y, conf))
        if true is not None:
            truths.append(truth(true, x, y))
    return {'id': cid, 'source': source, 'img': [2000, 1500], 'words': words, 'truths': truths}


class Blocked(OSError):
    pass


def no_network(*args, **kwargs):
    raise Blocked('network use attempted')


class Base(unittest.TestCase):
    def setUp(self):
        self.patches = [mock.patch.object(socket, 'socket', no_network),
                        mock.patch.object(socket, 'create_connection', no_network),
                        mock.patch.object(socket, 'getaddrinfo', no_network)]
        for p in self.patches:
            p.start()
        self.tmp = tempfile.TemporaryDirectory(prefix='학습 테스트 ')
        self.root = Path(self.tmp.name) / '사용자 폴더' / 'learning'

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def store(self):
        store, warning = L.Store.open(self.root)
        self.assertIsNone(warning)
        return store


class StoreTests(Base):
    def test_atomic_write_keeps_old_file_on_failure(self):
        path = self.root / 'x.json'
        L.atomic_write_json(path, {'a': 1})
        with mock.patch.object(L.os, 'replace', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                L.atomic_write_json(path, {'a': 2})
        self.assertEqual(L.read_json(path), {'a': 1})

    def test_lock_busy_and_stale(self):
        store = self.store()
        with mock.patch.object(L, 'LOCK_WAIT', .2):
            with store.lock():
                started = time.monotonic()
                with self.assertRaises(L.StoreBusy):
                    with store.lock():
                        pass
                self.assertLess(time.monotonic() - started, 2)
        lock = self.root / '.lock'
        lock.write_text('999999 0\n')
        old = time.time() - L.LOCK_STALE - 5
        os.utime(lock, (old, old))
        with store.lock():           # a stale lock (crashed writer) is broken
            pass
        self.assertFalse(lock.exists())

    def test_rollback_and_reset(self):
        store = self.store()
        s1 = store.activate({'vocab': ['드레스룸'], 'rules': {}, 'filter': None, 'source': 't1'}, {'ok': True})
        s2 = store.activate({'vocab': ['드레스룸'], 'rules': {'연관': '현관'}, 'filter': None, 'source': 't2'},
                            {'ok': True})
        self.assertEqual((s1, s2), ('s0001', 's0002'))
        self.assertEqual(store.active()['id'], 's0002')
        self.assertEqual(store.undo(), ('s0002', 's0001'))
        self.assertEqual(L.Store.open(self.root)[0].active()['rules'], {})
        self.assertEqual(store.undo(), ('s0001', None))
        self.assertEqual(store.active()['id'], None)
        store.reset()
        self.assertEqual(store.status()['states'], [])
        self.assertFalse((self.root / 'store.json').exists())
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), [])

    def test_broken_or_unknown_store_is_ignored_with_a_warning(self):
        self.root.mkdir(parents=True)
        (self.root / 'store.json').write_text('{not json', encoding='utf-8')
        store, warning = L.Store.open(self.root)
        self.assertIsNone(store)
        self.assertIn('ignored', warning)
        (self.root / 'store.json').write_text(json.dumps({'schema': 99, 'active': None}), encoding='utf-8')
        self.assertIn('unknown store schema', L.Store.open(self.root)[1])
        (self.root / 'store.json').write_text(json.dumps({'schema': 1, 'active': 's0007'}), encoding='utf-8')
        self.assertIn('s0007', L.Store.open(self.root)[1])

    def test_size_cap_drops_oldest_untaught_records_only(self):
        store = self.store()
        for k in range(5):
            store.save_record({'rid': f'r{k}', 'created': f'2026-01-0{k + 1}', 'pages': [], 'pad': 'x' * 2000}, {})
            os.utime(self.root / 'records' / f'r{k}.json', (1000 + k, 1000 + k))
        store.save_case({'id': 'teach-r0-p1', 'rid': 'r0', 'status': 'accepted', 'words': [], 'truths': []})
        with store.lock():
            store.prune(cap=store.size() - 4000)
        left = sorted(p.stem for p in (self.root / 'records').glob('*.json'))
        self.assertIn('r0', left)                       # used by a case: kept although oldest
        self.assertNotIn('r1', left)
        self.assertIn('r4', left)


class TextTests(unittest.TestCase):
    def test_jamo_distance(self):
        self.assertEqual(L.distance('연관', '현관'), 1)
        self.assertTrue(L.close_enough('연관', '현관'))
        self.assertEqual(L.distance('주차', '주방'), 2)
        self.assertFalse(L.close_enough('주차', '주방'))
        self.assertTrue(L.close_enough('드래스룸', '드레스룸'))
        self.assertFalse(L.close_enough('UP', 'DN'))
        self.assertEqual(L.jamo('각'), ['ᄀ', 'ᅡ', 'ᆨ'])

    def test_conf_normalised_per_engine(self):
        self.assertAlmostEqual(L.norm_conf(55, 'tesseract'), .55)
        self.assertAlmostEqual(L.norm_conf(99.5, 'rapid'), .995)   # RapidOCR 0-1 score, stored x100 in Word

    def test_select_mirrors_emit_loop(self):
        words = [word('거실', 100, 100, 90), word('거실', 104, 102, 80), word('x', 300, 300, 99),
                 word('2,400', 500, 100, 70), word('주방', 700, 100, 30)]
        self.assertEqual(L.select(words), [(0, '거실', 'TEXT'), (3, '2400', 'DIM_TEXT')])


class ApplyTests(Base):
    def test_order_rule_then_snap_then_filter(self):
        filt = {'features': list(L.FEATURES), 'mean': [0.] * len(L.FEATURES), 'std': [1.] * len(L.FEATURES),
                'w': [-40.] + [0.] * (len(L.FEATURES) - 1), 'b': 30., 'drop_at': .9}   # drops low-confidence words
        state = {'rules': {'연관': '현관'}, 'vocab': ['드레스룸', '팬트리'], 'filter': filt}
        words = [word('연관', 0, 0, 50), word('드래스룸', 0, 100, 50), word('패트리', 0, 200, 99),
                 word('삐', 0, 300, 50), word('3,600', 0, 400, 50), word('주차', 0, 500, 50)]
        out, applied, dropped = L.apply_state(state, words, ROOMS)
        self.assertEqual([a['kind'] for a in applied], ['rule', 'vocab', 'filter', 'filter'])
        self.assertEqual([w['t'] for w in out], ['현관', '드레스룸', '패트리', '3,600'])
        self.assertEqual(dropped, [3, 5])               # fixed words (rule, snap) and figures are not filtered

    def test_snap_never_touches_known_words_and_needs_a_unique_candidate(self):
        state = {'rules': {}, 'vocab': ['주차', '주밤', '거실'], 'filter': None}
        words = [word('주방', 0, 0, 40), word('거실', 0, 50, 40), word('주자', 0, 100, 40), word('주차', 0, 150, 40)]
        out, applied, _ = L.apply_state(state, words, ROOMS)
        # 주방 is a room name: never snapped to 주밤 (one jamo away); 주자 -> 주차 (unique, one jamo)
        self.assertEqual([w['t'] for w in out], ['주방', '거실', '주차', '주차'])
        state = {'rules': {}, 'vocab': ['가나', '가다'], 'filter': None}
        out, applied, _ = L.apply_state(state, [word('가라', 0, 0, 40)], ROOMS)
        self.assertEqual(applied, [])                   # two candidates: no snap
        out, applied, _ = L.apply_state({'rules': {}, 'vocab': ['드레스룸'], 'filter': None},
                                        [word('드래스룸', 0, 0, 95)], ROOMS)
        self.assertEqual(applied, [])                   # read with high confidence: kept as read

    def test_same_cases_same_state(self):
        cases = [case(f'c{k}', [('연관', '현관', 100, 100), ('드래스룸', '드레스룸', 400, 100, 50),
                                ('삐삐', None, 700, 700, 60), ('거실', '거실', 100, 400)] +
                      [(f'방{j}', f'방{j}', 100 + 60 * j, 900) for j in range(8)] +
                      [('IIII', None, 1200 + 40 * j, 1100, 45) for j in range(3)]) for k in range(4)]
        a = L.build_state(cases, ROOMS, 'x')
        b = L.build_state(list(reversed(cases)), ROOMS, 'x')
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        self.assertEqual(a['rules'], {'연관': '현관', '드래스룸': '드레스룸'})
        self.assertIsNotNone(a['filter'])
        out1 = L.apply_state(a, cases[0]['words'], ROOMS)
        out2 = L.apply_state(b, cases[0]['words'], ROOMS)
        self.assertEqual(out1, out2)

    def test_no_rules_for_figures_or_split_labels(self):
        cases = [case('c1', [('00', '5100', 0, 0), ('193', '19.3', 300, 0), ('천장', '천장 도장', 600, 0),
                             ('파우더롬', '파우더룸', 900, 0)])]
        self.assertEqual(L.build_state(cases, ROOMS, 'x')['rules'], {'파우더롬': '파우더룸'})

    def test_snap_spaces_long_words_and_engine_confidence(self):
        state = {'rules': {}, 'vocab': ['방화문 설치', '실외기실'], 'filter': None}
        words = [word('방화문설치', 0, 0, 85, 'rapid'), word('실회지실', 0, 100, 85, 'rapid'),
                 word('실회지실', 0, 200, 85, 'tesseract'), word('실회지실', 0, 300, 95, 'rapid')]
        out, applied, _ = L.apply_state(state, words, ROOMS)
        # RapidOCR at .85 is below its threshold (.90), Tesseract at .85 is not below its own (.70)
        self.assertEqual([w['t'] for w in out], ['방화문 설치', '실외기실', '실회지실', '실회지실'])

    def test_real_words_are_never_rewritten_by_a_rule(self):
        # S3 harness run 3: a wrong teach turned 가족실 (read right, known from an earlier truth) into 가족신
        cases = [case('c1', [(None, '가족실', 0, 0)]), case('c2', [('가족실', '가족신', 0, 0), ('식당', '식단', 300, 0)])]
        self.assertEqual(L.build_state(cases, ROOMS, 'x')['rules'], {})

    def test_rule_suspended_when_also_seen_correct(self):
        cases = [case('c1', [('팬트리', '팬트리', 0, 0)]), case('c2', [('팬트리', '팬트러', 0, 0)])]
        self.assertEqual(L.build_state(cases, ROOMS, 'x')['rules'], {})
        self.assertEqual(L.build_state(cases[1:], ROOMS, 'x')['rules'], {'팬트리': '팬트러'})
        far = [case('c3', [('현관', '전실', 0, 0)])]       # far from what was read: a pairing slip, no rule
        self.assertEqual(L.build_state(far, ROOMS, 'x')['rules'], {})


class GuardTests(Base):
    def guard_cases(self):
        return [case('g1', [('주방', '주방', 100, 100), ('거실', '거실', 400, 100), ('연관', '현관', 700, 100)],
                     'guard')]

    def test_good_teach_accepted_wrong_teach_rejected(self):
        store = self.store()
        good = case('teach-a', [('연관', '현관', 100, 100), ('거실', '거실', 400, 100)])
        result = L.learn(store, [good], ROOMS, 'teach:a', self.guard_cases())
        self.assertEqual(result['verdict'], 'accepted', result)
        self.assertEqual(store.active()['rules'], {'연관': '현관'})
        wrong = case('teach-b', [('연관', '연괌', 100, 100), ('연관', '연괌', 100, 400), ('주방', '주차', 400, 100),
                                 ('거실', None, 700, 100)])
        before = store.active()
        result = L.learn(store, [wrong], ROOMS, 'teach:b', self.guard_cases())
        self.assertEqual(result['verdict'], 'rejected', result)
        self.assertIn('g1', result['guard']['worse'])
        self.assertEqual(store.active(), before)
        self.assertEqual([c['id'] for c in store.cases('rejected')], ['teach-b'])
        log = (self.root / 'log.jsonl').read_text(encoding='utf-8')
        self.assertIn('"rejected"', log)

    def test_teach_that_rewrites_known_words_is_rejected(self):
        store = self.store()
        L.learn(store, [case('teach-k', [('가족실', '가족실', 100, 100), (None, '세탁실', 400, 100)])], ROOMS, 'teach:k',
                self.guard_cases())
        wrong = case('teach-w', [('가족실', '가족신', 100, 100), ('세탁실', '세탁신', 400, 100), ('드레숨', '드레스룸', 700, 100)])
        result = L.learn(store, [wrong], ROOMS, 'teach:w', self.guard_cases())
        self.assertEqual(result['verdict'], 'rejected', result)
        self.assertIn('contradicts 2 of 3', result['reason'])
        self.assertEqual([c['id'] for c in store.cases('rejected')], ['teach-w'])

    def test_candidate_that_fixes_nothing_keeps_the_truth_but_no_new_state(self):
        store = self.store()
        result = L.learn(store, [case('teach-c', [('거실', '거실', 100, 100), (None, '드레스룸', 400, 100)])], ROOMS,
                         'teach:c', self.guard_cases())
        self.assertEqual(result['verdict'], 'kept')
        self.assertIn('fixes none', result['reason'])
        self.assertIsNone(store.active()['id'])
        self.assertEqual([c['id'] for c in store.cases()], ['teach-c'])
        # a later teach builds from both truths: the kept one gives its vocabulary
        result = L.learn(store, [case('teach-e', [('연관', '현관', 100, 100)])], ROOMS, 'teach:e', self.guard_cases())
        self.assertEqual(result['verdict'], 'accepted', result)
        self.assertIn('드레스룸', store.active()['vocab'])

    def test_missing_guard_set_rejects(self):
        store = self.store()
        with mock.patch.object(L, 'guard_set_path', return_value=self.root / 'absent.json'):
            result = L.learn(store, [case('teach-d', [('연관', '현관', 0, 0)])], ROOMS, 'teach:d')
        self.assertEqual(result['verdict'], 'rejected')

    def test_packs_go_through_the_guard_and_hold_no_drawings(self):
        store = self.store()
        L.learn(store, [case('teach-a', [('연관', '현관', 100, 100)])], ROOMS, 'teach:a', self.guard_cases())
        pack = self.root.parent / '규칙 묶음.json'
        L.export_pack(store, pack)
        data = L.read_json(pack)
        self.assertEqual(sorted(data), ['filter', 'from_state', 'kind', 'rules', 'schema', 'vocab'])
        other = L.Store.open(self.root.parent / 'other')[0]
        self.assertEqual(L.import_pack(other, pack, ROOMS, self.guard_cases())['verdict'], 'accepted')
        poisoned = self.root.parent / 'poisoned.json'
        L.atomic_write_json(poisoned, {**data, 'rules': {'주방': '주차', '거실': '거울'}})
        third = L.Store.open(self.root.parent / 'third')[0]
        result = L.import_pack(third, poisoned, ROOMS, self.guard_cases())
        self.assertEqual(result['verdict'], 'rejected')
        self.assertIsNone(third.active()['id'])
        L.atomic_write_json(poisoned, {'kind': 'something else'})
        self.assertEqual(L.import_pack(third, poisoned, ROOMS, self.guard_cases())['verdict'], 'rejected')
        for folder in (self.root, self.root.parent / 'other'):
            for path in [*folder.rglob('*'), pack]:
                if path.is_file():
                    head = path.read_bytes()
                    self.assertFalse(any(m in head for m in MAGIC), path)

    def test_every_result_carries_stable_codes_and_counts(self):
        keys = {'code', 'reason_code', 'reason', 'rules_added', 'rules_total'}
        store = self.store()
        results = [L.learn(store, [case('teach-c', [('거실', '거실', 100, 100), (None, '드레스룸', 400, 100)])], ROOMS,
                           'teach:c', self.guard_cases())]
        results.append(L.learn(store, [case('teach-a', [('연관', '현관', 100, 100)])], ROOMS, 'teach:a',
                               self.guard_cases()))
        results.append(L.learn(store, [case('teach-w', [('거실', '거울', 100, 100), ('주방', '주차', 400, 100)])], ROOMS,
                               'teach:w', self.guard_cases()))
        self.assertEqual([(r['code'], r['reason_code']) for r in results],
                         [('kept', 'fixes_nothing_yet'), ('accepted', 'fixes_errors'),
                          ('rejected', 'contradicts_known_words')])
        self.assertEqual([(r['rules_added'], r['rules_total']) for r in results], [(0, 0), (1, 1), (0, 1)])
        pack = self.root.parent / 'pack.json'
        L.export_pack(store, pack)
        other = L.Store.open(self.root.parent / 'other')[0]
        results.append(L.import_pack(other, pack, ROOMS, self.guard_cases()))
        self.assertEqual((results[-1]['code'], results[-1]['rules_added'], results[-1]['rules_total']),
                         ('accepted', 1, 1))
        L.atomic_write_json(pack, {'kind': 'something else'})
        results.append(L.import_pack(other, pack, ROOMS, self.guard_cases()))
        self.assertEqual(results[-1]['reason_code'], 'pack_unknown_version')
        for r in results:
            self.assertLessEqual(keys, set(r), r)
            self.assertTrue(r['reason'], r)
            self.assertIn(r['code'], L.CODES)
            self.assertNotIn(' ', r['reason_code'])

    def test_wrong_teach_on_a_fresh_store_changes_no_output(self):
        # learn-1229 A2.3: words read right and sure (conf 95) "corrected" into wrong ones: misread-like swaps of real
        # words (가족실 -> 가족신, 드레스룸 -> 드레스름) and content edits (알파룸 -> 회의실, 서재 -> 작업실 2층)
        store = self.store()
        guard = self.guard_cases()
        held = case('held', [('가족실', '가족실', 100, 100), ('드레스룸', '드레스룸', 400, 100), ('알파룸', '알파룸', 700, 100),
                             ('서재', '서재', 100, 400)])
        def outputs():
            state = store.active()
            return [[w['t'] for w in L.apply_state(state, L.emit_words(c), ROOMS)[0]] for c in [held, *guard]]
        before = outputs()
        wrong = case('teach-wrong', [('가족실', '가족신', 100, 100, 95.), ('드레스룸', '드레스름', 400, 100, 95.),
                                     ('알파룸', '회의실', 700, 100, 95.), ('서재', '작업실 2층', 100, 400, 95.)])
        result = L.learn(store, [wrong], ROOMS, 'teach:wrong', guard)
        self.assertIn(result['code'], ('kept', 'rejected'), result)
        self.assertEqual(outputs(), before)
        state = L.build_state([wrong], ROOMS, 'x')
        self.assertEqual(state['rules'], {'가족실': '가족신', '드레스룸': '드레스름'})   # content edits are no rules
        self.assertEqual(state['support'], {'가족실': 1, '드레스룸': 1})

    def test_misread_like_and_support(self):
        self.assertTrue(L.misread_like('연관', '현관'))
        self.assertTrue(L.misread_like('파우더롬', '파우더룸'))
        self.assertFalse(L.misread_like('알파룸', '회의실'))         # content edit
        self.assertFalse(L.misread_like('거실', '거실 A'))           # script / length
        self.assertFalse(L.misread_like('EV', '엘리베이터'))
        self.assertFalse(L.misread_like('창고', '창고실 1'))
        # a rule seen in two cases rewrites also a sure read; seen in one, only an unsure read
        state = L.build_state([case('t1', [('파우더롬', '파우더룸', 100, 100)]),
                               case('t2', [('파우더롬', '파우더룸', 100, 100)])], ROOMS, 'x')
        self.assertEqual(state['support'], {'파우더롬': 2})
        sure = [word('파우더롬', 100, 100, 99.)]
        self.assertEqual(L.apply_state(state, sure, ROOMS)[0][0]['t'], '파우더룸')
        one = {**state, 'support': {'파우더롬': 1}}
        self.assertEqual(L.apply_state(one, sure, ROOMS)[0][0]['t'], '파우더롬')
        self.assertEqual(L.apply_state(one, [word('파우더롬', 100, 100, 80.)], ROOMS)[0][0]['t'], '파우더룸')

    def test_pack_not_worse_is_enough_and_known_words_are_refused(self):
        store = self.store()
        pack = self.root.parent / 'pack.json'
        L.atomic_write_json(pack, {'kind': 'pdf2dwg-learning-pack', 'schema': L.SCHEMA, 'from_state': 's0001',
                                   'vocab': ['파우더룸'], 'rules': {'파우더롬': '파우더룸'}, 'filter': None})
        result = L.import_pack(store, pack, ROOMS, self.guard_cases())
        self.assertEqual((result['code'], result['reason_code'], result['rules_added']), ('accepted', 'not_worse', 1))
        L.atomic_write_json(pack, {'kind': 'pdf2dwg-learning-pack', 'schema': L.SCHEMA, 'from_state': 's0001',
                                   'vocab': [], 'rules': {'알파룸': '회의실'}, 'filter': None})
        result = L.import_pack(L.Store.open(self.root.parent / 'o2')[0], pack, ROOMS, self.guard_cases())
        self.assertEqual((result['code'], result['reason_code']), ('rejected', 'contradicts_known_words'))


STAMP = 'stamp-of-this-program'


def page_case(cid, missed, src=None, style='A3/both', stamp=STAMP, right=('거실',), junk=()):
    """A page with some right texts, missed ones the second reading read (read, true) and junk reads with no truth."""
    c = case(cid, [(t, t, 100, 100 + 60 * i) for i, t in enumerate(right)])
    items = []
    for i, (read, true) in enumerate(missed):
        w = word(read, 600, 100 + 60 * i, 97.)
        items.append({k: w[k] for k in ('t', 'conf', 'box')})
        c['truths'].append(truth(true, 600, 100 + 60 * i))
    for i, read in enumerate(junk):
        w = word(read, 1200, 100 + 60 * i, 97.)
        items.append({k: w[k] for k in ('t', 'conf', 'box')})
    c.update({'style': style, 'src': src or cid, 'rereads': {'stamp': stamp, 'items': items}})
    return c


class RereadTests(Base):
    guard_set = [page_case('g1', [('안방', '안방')], style='A4/both')]

    def learn(self, store, *cases, stamp=STAMP, guard_set=None):
        return L.learn(store, list(cases), ROOMS, 'test', self.guard_set if guard_set is None else guard_set, stamp)

    def test_emit_rule(self):
        words = L.reread_words({'seen': {'팬트리': 2, '알파룸': 1, '천장 도장': 3}}, ROOMS)
        read = lambda t, conf=97.: L.reread_text({'t': t, 'conf': conf, 'box': [0, 0, 9, 9]}, words)  # noqa: E731
        self.assertEqual(read('팬트리'), ('팬트리', 'word'))
        self.assertEqual(read('천장도장'), ('천장 도장', 'word'))
        self.assertEqual(read('안방'), ('안방', 'word'))              # a room name needs no teaching
        self.assertEqual(read('팬트라'), ('팬트리', 'near'))
        self.assertEqual(read('알파룸'), (None, None))                # taught by one drawing only
        self.assertEqual(read('팬트리', 49.), (None, None))
        self.assertEqual(read('3,500'), ('3500', 'figure'))
        self.assertEqual(read('3500', 89.), (None, None))
        for text in ('22.5', '침실2', '12', 'A-101', '한글아님'):
            self.assertEqual(read(text), (None, None), text)

    def test_words_of_two_drawings_bring_back_missed_texts(self):
        store = self.store()
        first = self.learn(store, page_case('d1', [('팬트리', '팬트리')]))
        self.assertEqual((first['code'], first['reread']['on']), ('kept', False))
        second = self.learn(store, page_case('d2', [('팬트리', '팬트리')]))
        self.assertEqual((second['code'], second['reason_code']), ('accepted', 'fixes_errors'))
        self.assertEqual(second['reread'], {'on': True, 'styles': 1, 'added': 1, 'usable': 3, 'skipped': 0})
        state, held = store.active(), page_case('new', [('팬트리', '팬트리')], junk=('뭐지요',))
        self.assertEqual(L.score(state, held, ROOMS, STAMP)['exact'], 2)
        self.assertEqual(L.score(state, held, ROOMS, STAMP)['false'], 0)
        for other in ({**held, 'style': 'A1/both'}, page_case('old', [('팬트리', '팬트리')], stamp='other')):
            self.assertEqual(L.score(state, other, ROOMS, STAMP)['exact'], 1)
        self.assertEqual(L.score(state, held, ROOMS, 'newer program')['exact'], 1)
        self.assertEqual(L.score(state, held, ROOMS, None)['exact'], 1)

    def test_one_drawing_counts_once(self):
        store = self.store()
        for cid in ('d1-first', 'd1-again'):
            result = self.learn(store, page_case(cid, [('팬트리', '팬트리')], src='d1'))
        self.assertFalse(result['reread']['on'])
        self.assertEqual(result['code'], 'kept')

    def test_no_usable_case_is_never_a_pass(self):
        old = page_case('g1', [('안방', '안방')], stamp='other program')
        for guard_set, stamp in (([old], STAMP), ([case('g2', [('거실', '거실', 1, 1)])], STAMP), (self.guard_set, None)):
            store = self.store()
            result = self.learn(store, page_case('d1', [('안방', '안방')]), guard_set=guard_set, stamp=stamp)
            self.assertFalse(result['reread']['on'])
            self.assertIsNone(store.active().get('reread'))
            self.assertGreaterEqual(result['reread']['skipped'], 1)
            self.assertEqual((result['code'], result['reason_code']),
                             ('kept', 'reread_not_checkable' if stamp else 'fixes_nothing_yet'))
            store.reset()

    def test_worse_on_a_guard_drawing_keeps_it_off(self):
        bad = page_case('g1', [], style='A4/both', junk=('안방',))   # a room name where the drawing has no text
        result = self.learn(self.store(), page_case('d1', [('안방', '안방')]), guard_set=[bad])
        self.assertFalse(result['reread']['on'])
        self.assertEqual((result['code'], result['reason_code']), ('kept', 'fixes_nothing_yet'))
        self.assertIsNone(self.store().active().get('reread'))

    def test_worse_on_a_stored_drawing_switches_its_style_off(self):
        cases = [page_case('d1', [('안방', '안방')]), page_case('d2', [], junk=('안방',)),
                 page_case('d3', [('안방', '안방')], style='A1/both')]
        self.assertEqual(L.build_state(cases, ROOMS, 'test', STAMP)['reread'], {'stamp': STAMP, 'styles': ['A1/both']})

    def test_records_without_second_reads_learn_as_before(self):
        plain = case('old', [('연관실', '현관실', 100, 100), ('거실', '거실', 100, 200)])
        result = self.learn(self.store(), plain)
        self.assertEqual((result['code'], result['rules_added'], result['reread']['on']), ('accepted', 1, False))

    def test_packs_carry_no_second_reads_records_or_paths(self):
        store = self.store()
        self.learn(store, page_case('d1', [('안방', '안방')]), page_case('d2', [('팬트리', '팬트리')]))
        self.assertTrue(store.active()['reread'])
        pack = self.root.parent / 'pack.json'
        L.export_pack(store, pack)
        data = json.loads(pack.read_text(encoding='utf-8'))
        self.assertEqual(set(data), {'kind', 'schema', 'from_state', 'vocab', 'rules', 'filter'})
        text = pack.read_text(encoding='utf-8')
        for private in (STAMP, 'rereads', 'd1', 'd2', 'box', str(self.root), '/', '\\'):
            self.assertNotIn(private, text)
        other = L.Store.open(self.root.parent / 'other')[0]
        L.import_pack(other, pack, ROOMS, self.guard_set, STAMP)
        self.assertIsNone(other.active().get('reread'))

    def test_session_records_reads_and_emits_only_what_was_learned(self):
        from collections import namedtuple
        Word = namedtuple('Word', 'value box confidence vertical')
        items = [{'t': '안방', 'conf': 97., 'box': [600, 100, 44, 20]}, {'t': '뭐지요', 'conf': 97., 'box': [600, 200, 66, 20]}]
        asked = []

        def run(store, readonly=False, stamp=STAMP):
            session = L.Session(store, readonly, ROOMS, Word, 'a' * 64, {}, [])
            session.begin_page(1, 'raster')
            words = [Word('거실', (100, 100, 44, 20), 95., False)]
            session.ocr(words, ['rapid'], [], lambda box: .9)
            session.raster(words, (1754, 2481), 150, 1., 1., 0., 'both')
            read = lambda taken: asked.append(taken) or [dict(i) for i in items]  # noqa: E731
            return session, session.reread(read, stamp)
        store = self.store()
        session, words = run(store)
        self.assertEqual((words, asked), ([], [[[100, 100, 44, 20]]]))
        self.assertEqual(session.page['rereads'], {'stamp': STAMP, 'items': items})
        self.assertEqual(session.page['style'], 'A3/both')
        run(store, readonly=True)
        run(store, stamp=None)
        self.assertEqual(len(asked), 1)                                # not read at all
        self.learn(store, page_case('d1', [('안방', '안방')]))
        session, words = run(store, readonly=True)
        self.assertEqual([w.value for w in words], ['안방'])
        session.emitted(words[0], '안방', 'TEXT', (1., 2.), 3.)
        record = {'pages': session.pages, 'rid': 'r', 'source_sha256': 'a' * 64}
        self.assertEqual([o[2] for o in L.ours(record)], ['안방'])
        for item in session.page['rereads']['items']:
            self.assertLessEqual(set(item), {'t', 'conf', 'box', 'emit'})
        session.dropped(words[0], 'dedupe')
        self.assertEqual(session.page['applied'], [])
        cases, summary = L.teach_cases(record, [])
        self.assertEqual(summary['deleted'], 1)                        # deleting it in CAD is a correction too
        self.assertEqual(cases[0]['src'], 'a' * 12 + '-p1')


class GuardSetTests(unittest.TestCase):
    def test_bundled_guard_set(self):
        path = L.guard_set_path()
        self.assertTrue(path.is_file(), path)
        self.assertLessEqual(path.stat().st_size, 5 * 1024 * 1024)
        raw = path.read_bytes()
        self.assertFalse(any(m in raw for m in MAGIC))
        data = L.read_json(path)
        self.assertGreaterEqual(data['seeds'][0], 7001)
        cases = L.load_guard_set()
        self.assertGreaterEqual(len(cases), 12)
        self.assertEqual(len({c['rereads']['stamp'] for c in cases}), 1)
        self.assertGreaterEqual(sum(len(c['rereads']['items']) for c in cases), 20)
        for c in cases:
            self.assertEqual(sorted(c), ['id', 'img', 'rereads', 'source', 'truths', 'words'])
            self.assertTrue(all(set(i) == {'t', 'conf', 'box'} for i in c['rereads']['items']))
            self.assertTrue(c['truths'])
            self.assertTrue(all(w.get('drop') not in ('script', 'veto') for w in c['words']))
        exact = sum(L.score(L.EMPTY_STATE, c, ROOMS)['exact'] for c in cases)
        truths = sum(len(c['truths']) for c in cases)
        self.assertGreater(exact / truths, .5)          # the OCR read most labels: a usable reference


class SessionTests(Base):
    def test_record_teach_and_guid(self):
        import ezdxf
        from dataclasses import dataclass

        @dataclass(frozen=True)
        class Word:
            value: str
            box: tuple
            confidence: float
            vertical: bool = False

        store = self.store()
        session = L.Session(store, False, ROOMS, Word, 'ab' * 32, {'mode': 'auto'}, 'all')
        self.assertRegex(session.guid, r'^\{[0-9A-F]{8}-[0-9A-F]{4}-4[0-9A-F]{3}-[89AB][0-9A-F]{3}-[0-9A-F]{12}\}$')
        session.begin_page(1, 'raster')
        ws = [Word('연관', (100, 100, 44, 20), 85.), Word('거실', (400, 100, 44, 20), 95.), Word('xyz', (900, 900, 20, 20), 99.),
              Word('=', (950, 900, 20, 20), 99.)]
        session.ocr(ws[:2], ['rapid', 'rapid'], [(ws[2], 'tesseract', 'script'), (ws[3], 'tesseract', 'veto')],
                    lambda box: .8)
        out = session.raster(ws[:2], (1500, 2000), 200, 2.5, 2.5, 0., 'both')
        self.assertEqual([w.value for w in out], ['연관', '거실'])
        doc = ezdxf.new('R2010')
        for w in out:
            x, y, bw, bh = w.box
            insert = ((x + bw / 2) * 2.5, (1500 - y - bh / 2) * 2.5)
            session.emitted(w, w.value, 'TEXT', insert, 42.)
            text = '현관' if w.value == '연관' else w.value
            doc.modelspace().add_text(text, dxfattribs={'height': 42.}).set_placement(insert)
        report = session.page_report()
        self.assertEqual(report['notice']['id'], 'new_style_no_truth')
        record = session.finish()
        self.assertEqual([w['t'] for w in record['pages'][0]['words_dropped']], ['xyz'])
        self.assertEqual(record['pages'][0]['words_dropped'][0]['drop'], 'script')
        self.assertEqual(record['pages'][0]['dropped_counts'], {'script': 1, 'veto': 1})
        self.assertEqual(record['pages'][0]['words'][0]['prob'], .8)
        doc.header['$FINGERPRINTGUID'] = session.guid
        corrected = self.root.parent / '고친 도면.dxf'
        doc.saveas(corrected)
        guard = [case('g1', [('연관', '현관', 100, 100), ('거실', '거실', 400, 100)], 'guard')]
        result = L.teach(store, corrected, ROOMS, guard)
        self.assertEqual(result['verdict'], 'accepted', result)
        self.assertEqual(result['matched_by'], 'guid')
        self.assertEqual(result['texts']['corrected'], 1)
        self.assertEqual(store.active()['rules'], {'연관': '현관'})
        session2 = L.Session(store, True, ROOMS, Word, 'ab' * 32, {'mode': 'auto'}, 'all')
        session2.begin_page(1, 'raster')
        session2.ocr(ws[:2], ['rapid', 'rapid'], [], lambda box: .8)
        out = session2.raster(ws[:2], (1500, 2000), 200, 2.5, 2.5, 0., 'both')
        self.assertEqual([w.value for w in out], ['현관', '거실'])
        self.assertEqual(session2.page_report()['applied'][0]['rule'], 'rule:연관->현관')
        self.assertNotIn('notice', session2.page_report())     # this style was taught
        self.assertIsNone(session2.finish())                    # read-only: nothing written
        stranger = ezdxf.new('R2010')
        stranger.modelspace().add_text('다른 도면').set_placement((5, 5))
        stranger.saveas(self.root.parent / 'stranger.dxf')
        self.assertEqual(L.teach(store, self.root.parent / 'stranger.dxf', ROOMS, guard)['verdict'], 'unmatched')


if __name__ == '__main__':
    result = unittest.main(exit=False, verbosity=2).result
    sys.exit(0 if result.wasSuccessful() else 1)
