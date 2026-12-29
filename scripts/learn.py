"""Learning from use: the converter gets more accurate on the drawings of the people who use it.

Numpy only, no network. Every conversion with learning on keeps its raw OCR words (no image, no PDF, no source
path) in a per-user store. Learning happens only when a truth arrives: a corrected DXF given back (teach), or a PDF
that carries real text (self-check). A learned state (vocabulary, exact correction rules, a small false-text filter)
becomes active only after the guard has replayed the stored words and found it not worse anywhere and better on the
case that triggered it. With learning off nothing in this module runs.
"""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
import time
import unicodedata
import uuid

import numpy as np

SCHEMA = 1
LEARN_ENV = 'PDF2DWG_LEARN_DIR'
STORE_CAP = 20 * 1024 * 1024       # bytes; oldest untaught records go first, cases and states are kept
LOCK_STALE = 60.                   # seconds; the lock is held only around one store write
LOCK_WAIT = 10.
# Confidence scale per OCR engine as it arrives in pdf2dwg.Word: Tesseract reports 0-100; RapidOCR reports 0-1 and
# rapid_words() stores it multiplied by 100. Every threshold below works on the normalised 0-1 value.
ENGINE_CONF_SCALE = {'tesseract': 100., 'rapid': 100.}
# Only words read with less (normalised) confidence than this may snap to the vocabulary. RapidOCR's scores run high:
# its misreads in the learning tests scored .59-.95 (scratch s2 run 1), Tesseract's .74-.97.
SNAP_MAX_CONF = {'tesseract': .70, 'rapid': .90}
FILTER_MIN_LABELS, FILTER_MIN_FALSE, FILTER_DROP_AT = 30, 8, .90
FILTER_STEPS, FILTER_RATE, FILTER_L2 = 300, .5, 1e-3
SELFCHECK_RULE_SUPPORT = 2         # a rule learned only from self-checks needs this many sightings
RULE_SUPPORT_HIGH_CONF = 2         # a rule rewrites a word read at or above SNAP_MAX_CONF only with this many cases
NOTICE = {'id': 'new_style_no_truth',
          'ko': '이 도면을 고쳐서 다시 넣어 주시면 다음부터 더 정확해집니다.',
          'en': 'If you correct this drawing and give it back, the next conversions will be more accurate.'}
# Second reading of places where the detector saw text but nothing was emitted (rule and basis: learn-1229 evidence/P2).
REREAD_MIN_CONF, REREAD_FIGURE_CONF, REREAD_WORD_SUPPORT = .50, .90, 2
GUARD_FILE = 'guard_set.json'
DROPPED_LISTED = 300               # per page: dropped OCR words listed in a record (most confident first)


class StoreError(RuntimeError):
    pass


class StoreBusy(StoreError):
    pass


# ---------------------------------------------------------------- text helpers

def norm_conf(value, engine):
    return max(0., min(1., float(value) / ENGINE_CONF_SCALE.get(engine, 100.)))


def number(value):
    """Same rule as pdf2dwg.number: a dimension figure (DIM_TEXT)."""
    clean = re.sub(r'[,\s]', '', value)
    return int(clean) if re.fullmatch(r'[1-9]\d{2,4}', clean) and int(clean) >= 500 else None


def emit_text(value):
    """The text pdf2dwg writes for an OCR word (raster_page emit loop)."""
    num = number(value)
    return str(num) if num else re.sub(r'(?<=[가-힣])[-–](?=[가-힣0-9])', '', value)


def jamo(text):
    """Hangul syllables decomposed into initial, medial and (if any) final jamo; other characters unchanged."""
    out = []
    for ch in text:
        code = ord(ch) - 0xAC00
        if 0 <= code < 11172:
            out.append(chr(0x1100 + code // 588))
            out.append(chr(0x1161 + (code % 588) // 28))
            if code % 28:
                out.append(chr(0x11A7 + code % 28))
        else:
            out.append(ch)
    return out


def levenshtein(a, b):
    if len(a) < len(b):
        a, b = b, a
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (x != y))
    return row[-1]


def has_hangul(text):
    return bool(re.search('[가-힣]', text))


def distance(a, b):
    """Edit distance; on decomposed jamo when either word holds Hangul (연관 -> 현관 is 1, 주차 -> 주방 is 2)."""
    if has_hangul(a) or has_hangul(b):
        return levenshtein(jamo(a), jamo(b))
    return levenshtein(a, b)


def close_enough(word, target):
    """Near-word test for the vocabulary snap, spaces ignored (OCR drops them: 방화문설치). Hangul: one jamo for words of
    one or two syllables, else 20 % of the jamo (실회지실 -> 실외기실 is 2 of 10). Latin: 20 % of the letters, 4+."""
    word, target = word.replace(' ', ''), target.replace(' ', '')
    if has_hangul(word) or has_hangul(target):
        size = max(len(jamo(word)), len(jamo(target)))
        if max(len(word), len(target)) <= 2:
            return distance(word, target) <= 1
        return distance(word, target) <= max(1, int(.2 * size))
    if min(len(word), len(target)) < 4:
        return False
    return distance(word, target) <= max(1, int(.2 * max(len(word), len(target))))


def script_of(text):
    t = re.sub(r'\s', '', text)
    if t and all('가' <= c <= '힣' for c in t):
        return 'hangul'
    if t and all(c.isascii() and c.isalpha() for c in t):
        return 'latin'
    return 'mixed'


def misread_like(read, true):
    """A correction that looks like an OCR misreading (may become a rule): same script, length within one character,
    and an edit distance (jamo for Hangul) of at most a third of the length. Anything else is a content edit: it stays
    a truth (vocabulary, filter labels) and never becomes a rule (learn-1229 GO2 A2.3)."""
    a, b = read.replace(' ', ''), true.replace(' ', '')
    if not a or not b or script_of(a) != script_of(b) or script_of(a) == 'mixed' or abs(len(a) - len(b)) > 1:
        return False
    size = max(len(jamo(a)), len(jamo(b))) if script_of(a) == 'hangul' else max(len(a), len(b))
    return distance(a, b) <= size / 3


def vocab_word(text):
    """Truth texts that may enter the vocabulary: words with Hangul or with four or more Latin letters, no digit."""
    text = text.strip()
    if len(text) < 2 or re.search(r'\d', text):
        return False
    return has_hangul(text) or len(re.sub('[^A-Za-z]', '', text)) >= 4


# ---------------------------------------------------------------- files

def atomic_write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f'.{path.name}.{os.getpid()}.{time.monotonic_ns()}.tmp')
    with open(tmp, 'w', encoding='utf-8') as handle:
        json.dump(obj, handle, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)


def read_json(path):
    with open(path, encoding='utf-8') as handle:
        return json.load(handle)


def default_store_dir():
    """The app's settings folder (gui/app.py settings_path) + learning/."""
    if os.name == 'nt':
        base = Path(os.environ.get('APPDATA') or Path.home() / 'AppData' / 'Roaming')
    elif sys.platform == 'darwin':
        base = Path.home() / 'Library' / 'Application Support'
    else:
        base = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
    return base / 'pdf2dwg' / 'learning'


def guard_set_path():
    here = Path(__file__).resolve().parent
    # app bundle, source checkout (scripts/ + learn/), Windows install (app/learn.py + app/learn/guard_set.json)
    for base in (Path(getattr(sys, '_MEIPASS', here)) / 'learn', here.parent / 'learn', here / 'learn'):
        if (base / GUARD_FILE).is_file():
            return base / GUARD_FILE
    return here.parent / 'learn' / GUARD_FILE


def load_guard_set(path=None):
    path = Path(path) if path else guard_set_path()
    data = read_json(path)
    if data.get('schema') != SCHEMA or data.get('kind') != 'pdf2dwg-guard-set':
        raise StoreError(f'guard set {path.name}: unknown format')
    return data['cases']


EMPTY_STATE = {'id': None, 'parent': None, 'vocab': [], 'rules': {}, 'support': {}, 'filter': None,
               'seen': {}, 'reread': None}


class Store:
    """<root>/store.json, states/sNNNN.json (immutable), records/<rid>.json, cases/<id>.json, log.jsonl."""

    def __init__(self, root):
        self.root = Path(root)
        self.meta = None

    @classmethod
    def open(cls, root):
        """(store, None) or (None, warning). A missing store is created empty; a broken or unknown one is ignored."""
        store = cls(root)
        try:
            store.load()
            return store, None
        except (StoreError, OSError, ValueError) as exc:
            return None, f'learning store ignored ({exc}); converted without learning'

    def load(self):
        path = self.root / 'store.json'
        if not path.exists():
            if self.root.exists() and not self.root.is_dir():
                raise StoreError('learning store path is not a folder')
            self.meta = {'schema': SCHEMA, 'active': None, 'seen_styles': {}}
            return self.meta
        try:
            meta = read_json(path)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise StoreError(f'store.json unreadable: {exc}') from exc
        if not isinstance(meta, dict) or meta.get('schema') != SCHEMA:
            raise StoreError(f'unknown store schema {meta.get("schema") if isinstance(meta, dict) else "?"}')
        meta.setdefault('seen_styles', {})
        meta.setdefault('active', None)
        if meta['active'] is not None:
            self.state(meta['active'])          # raises when the active state is missing or broken
        self.meta = meta
        return meta

    # -- lock: held only around one write (never around OCR or a whole self-check)
    @contextmanager
    def lock(self):
        self.root.mkdir(parents=True, exist_ok=True)
        path = self.root / '.lock'
        start = time.monotonic()
        while True:
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, f'{os.getpid()} {time.time():.0f}\n'.encode())
                os.close(fd)
                break
            except FileExistsError:
                try:
                    if time.time() - path.stat().st_mtime > LOCK_STALE:
                        path.unlink()
                        continue
                except FileNotFoundError:
                    continue
                if time.monotonic() - start > LOCK_WAIT:
                    raise StoreBusy('learning store is busy (another conversion is writing)')
                time.sleep(.05)
        try:
            yield
        finally:
            try:
                path.unlink()
            except FileNotFoundError:
                pass

    def _write_meta(self):
        atomic_write_json(self.root / 'store.json', self.meta)

    def log(self, event, **fields):
        self.root.mkdir(parents=True, exist_ok=True)
        line = json.dumps({'time': time.strftime('%Y-%m-%dT%H:%M:%S'), 'event': event, **fields},
                          ensure_ascii=False, sort_keys=True)
        with open(self.root / 'log.jsonl', 'a', encoding='utf-8') as handle:
            handle.write(line + '\n')

    # -- states
    def state(self, sid):
        if sid is None:
            return dict(EMPTY_STATE)
        path = self.root / 'states' / f'{sid}.json'
        try:
            data = read_json(path)
        except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise StoreError(f'learned state {sid} unreadable: {exc}') from exc
        if data.get('schema') != SCHEMA:
            raise StoreError(f'learned state {sid}: unknown schema')
        return data

    def active(self):
        return self.state(self.meta['active'])

    def state_ids(self):
        folder = self.root / 'states'
        return sorted(p.stem for p in folder.glob('s*.json')) if folder.is_dir() else []

    def activate(self, candidate, verdict):
        """Store the candidate as a new immutable state and make it active. Returns its id."""
        with self.lock():
            self.load()
            ids = self.state_ids()
            sid = f's{(int(ids[-1][1:]) + 1) if ids else 1:04d}'
            state = {**candidate, 'schema': SCHEMA, 'id': sid, 'parent': self.meta['active'], 'guard': verdict,
                     'created': time.strftime('%Y-%m-%dT%H:%M:%S')}
            atomic_write_json(self.root / 'states' / f'{sid}.json', state)
            self.meta['active'] = sid
            self._write_meta()
            self.log('activated', state=sid, parent=state['parent'], source=candidate.get('source'))
        return sid

    def undo(self):
        """One step back: the active state's parent becomes active (None = nothing learned)."""
        with self.lock():
            self.load()
            current = self.meta['active']
            if current is None:
                return None, None
            parent = self.state(current).get('parent')
            self.meta['active'] = parent
            self._write_meta()
            self.log('undo', state=current, now=parent)
        return current, parent

    def reset(self):
        """Delete everything this module wrote in the store folder (its own names only)."""
        import shutil
        with self.lock():
            for name in ('states', 'records', 'cases'):
                if (self.root / name).is_dir():
                    shutil.rmtree(self.root / name)
            for name in ('store.json', 'log.jsonl'):
                (self.root / name).unlink(missing_ok=True)
            for tmp in self.root.glob('.*.tmp'):
                tmp.unlink()
        self.meta = {'schema': SCHEMA, 'active': None, 'seen_styles': {}}

    # -- records (one per conversion)
    def save_record(self, record, styles):
        with self.lock():
            self.load()
            atomic_write_json(self.root / 'records' / f'{record["rid"]}.json', record)
            seen = self.meta['seen_styles']
            for fp, flags in styles.items():
                entry = seen.setdefault(fp, {'first': record['created']})
                entry.update(flags)
            self._write_meta()
            self.prune()

    def record(self, rid):
        path = self.root / 'records' / f'{rid}.json'
        return read_json(path) if path.is_file() else None

    def records(self):
        folder = self.root / 'records'
        out = []
        for path in sorted(folder.glob('*.json')) if folder.is_dir() else []:
            try:
                out.append(read_json(path))
            except (OSError, json.JSONDecodeError, UnicodeDecodeError):
                continue
        return out

    def mark_style(self, fp, **flags):
        with self.lock():
            self.load()
            self.meta['seen_styles'].setdefault(fp, {'first': time.strftime('%Y-%m-%dT%H:%M:%S')}).update(flags)
            self._write_meta()

    def size(self):
        return sum(p.stat().st_size for p in self.root.rglob('*') if p.is_file())

    def prune(self, cap=None):
        """Called with the lock held. Oldest records not used by a case go first until the store fits the cap."""
        cap = STORE_CAP if cap is None else cap
        total = self.size()
        if total <= cap:
            return 0
        used = {c.get('rid') for c in self.cases(status=None)}
        removed = 0
        folder = self.root / 'records'
        candidates = sorted((p for p in folder.glob('*.json') if p.stem not in used),
                            key=lambda p: (p.stat().st_mtime, p.name))
        for path in candidates:
            if total <= cap:
                break
            total -= path.stat().st_size
            path.unlink()
            removed += 1
        if removed:
            self.log('pruned', records=removed)
        return removed

    # -- cases (a truth for one page: taught or self-checked)
    def save_case(self, case):
        with self.lock():
            atomic_write_json(self.root / 'cases' / f'{case["id"]}.json', case)

    def set_case_status(self, cid, status):
        with self.lock():
            path = self.root / 'cases' / f'{cid}.json'
            case = read_json(path)
            case['status'] = status
            atomic_write_json(path, case)

    def cases(self, status='accepted'):
        folder = self.root / 'cases'
        out = []
        for path in sorted(folder.glob('*.json')) if folder.is_dir() else []:
            try:
                case = read_json(path)
            except (OSError, json.JSONDecodeError, UnicodeDecodeError):
                continue
            if status is None or case.get('status') == status:
                out.append(case)
        return out

    def status(self):
        state = self.active()
        return {'store': str(self.root), 'active': state['id'], 'states': self.state_ids(),
                'rules': len(state['rules']), 'vocab': len(state['vocab']),
                'filter': bool(state.get('filter')), 'reread': bool(state.get('reread')),
                'records': len(list((self.root / 'records').glob('*.json')))
                if (self.root / 'records').is_dir() else 0,
                'cases': len(self.cases()), 'rejected_cases': len(self.cases('rejected')),
                'styles_seen': len(self.meta['seen_styles']), 'bytes': self.size() if self.root.exists() else 0}


# ---------------------------------------------------------------- the emit stage (mirror of pdf2dwg.raster_page)

def select(words):
    """Which words pdf2dwg.raster_page emits as text, in its order: list of (index, text, layer). words: dicts with
    t, box, conf (raw Word.confidence). Keep identical to the emit loop of raster_page (a test checks it)."""
    order = sorted(range(len(words)), key=lambda i: words[i]['conf'], reverse=True)
    kept, out = [], []
    for i in order:
        word = words[i]
        x, y, w, h = word['box']
        label = word['t']
        if not re.search('[가-힣a-zA-Z0-9]', label) or len(label) < 2 or word['conf'] < 40:
            continue
        if any(abs(x + w / 2 - (a + c / 2)) < max(8, min(w, c) * .42) and abs(y + h / 2 - (b + d / 2)) <
               max(8, min(h, d) * .42) for a, b, c, d in kept):
            continue
        kept.append((x, y, w, h))
        out.append((i, emit_text(label), 'DIM_TEXT' if number(label) else 'TEXT'))
    return out


# ---------------------------------------------------------------- learners

FEATURES = ('conf', 'prob', 'has_prob', 'length', 'hangul', 'digit', 'latin', 'height', 'aspect', 'rapid', 'vertical')


def features(words):
    heights = [w['box'][2] if w.get('vert') else w['box'][3] for w in words] or [1]
    median = float(np.median(heights)) or 1.
    rows = []
    for w in words:
        t = w['t']
        n = max(len(t), 1)
        x, y, bw, bh = w['box']
        h = bw if w.get('vert') else bh
        prob = w.get('prob')
        rows.append([w.get('cn', norm_conf(w['conf'], w.get('eng', 'tesseract'))),
                     prob if prob is not None else 0., 0. if prob is None else 1., min(len(t), 20) / 10,
                     len(re.findall('[가-힣]', t)) / n, len(re.findall('[0-9]', t)) / n,
                     len(re.findall('[A-Za-z]', t)) / n, math.log(max(h, 1) / median),
                     math.log(max(bw, 1) / max(bh, 1)), 1. if w.get('eng') == 'rapid' else 0.,
                     1. if w.get('vert') else 0.])
    return np.array(rows, dtype=np.float64).reshape(-1, len(FEATURES))


def train_filter(X, y):
    """Logistic regression, zero start, fixed steps: the same data gives the same weights on every computer."""
    X = np.asarray(X, np.float64)
    y = np.asarray(y, np.float64)
    if len(y) < FILTER_MIN_LABELS or y.sum() < FILTER_MIN_FALSE or y.sum() == len(y):
        return None
    mean = X.mean(0)
    std = X.std(0)
    std[std < 1e-6] = 1.
    Z = (X - mean) / std
    w = np.zeros(Z.shape[1])
    b = 0.
    for _ in range(FILTER_STEPS):
        p = 1 / (1 + np.exp(-(Z @ w + b)))
        g = p - y
        w -= FILTER_RATE * (Z.T @ g / len(y) + FILTER_L2 * w)
        b -= FILTER_RATE * g.mean()
    return {'features': list(FEATURES), 'mean': [round(v, 10) for v in mean], 'std': [round(v, 10) for v in std],
            'w': [round(v, 10) for v in w], 'b': round(b, 10), 'labels': int(len(y)), 'false': int(y.sum()),
            'drop_at': FILTER_DROP_AT}


def filter_prob(model, words):
    if not model or not words:
        return np.zeros(len(words))
    Z = (features(words) - np.array(model['mean'])) / np.array(model['std'])
    return 1 / (1 + np.exp(-(Z @ np.array(model['w']) + model['b'])))


def apply_state(state, words, room_names):
    """Apply a learned state to the words that reach the emit stage. Order: exact rules, then the vocabulary snap,
    then the false-text filter (words a rule or snap just fixed, and dimension figures, are never filtered).
    Returns (new word dicts, applied changes, dropped indexes)."""
    rules = state.get('rules') or {}
    support = state.get('support') or {}
    vocab = sorted(state.get('vocab') or [])
    vocab_set, rooms = set(vocab), set(room_names)
    out, applied, fixed = [], [], set()
    for i, word in enumerate(words):
        word = dict(word)
        before = word['t']
        x, y, w, h = word['box']
        sure = norm_conf(word['conf'], word.get('eng', 'tesseract')) >= SNAP_MAX_CONF.get(word.get('eng'), .70)
        if before in rules and (not sure or support.get(before, 1) >= RULE_SUPPORT_HIGH_CONF):
            # a rule seen in one case only never rewrites a word the OCR was sure of (a wrong teach on a fresh store)
            word['t'] = rules[before]
            fixed.add(i)
            applied.append({'rule': f'rule:{before}->{rules[before]}', 'kind': 'rule', 'before': before,
                            'after': word['t'], 'box': [x, y, w, h], 'index': i})
        elif (vocab and before not in vocab_set and before not in rooms and not re.search(r'\d', before)
              and norm_conf(word['conf'], word.get('eng', 'tesseract')) < SNAP_MAX_CONF.get(word.get('eng'), .70)
              and len(before) >= 2):
            near = [v for v in vocab if close_enough(before, v)]
            if len(near) == 1:
                word['t'] = near[0]
                fixed.add(i)
                applied.append({'rule': f'vocab:{near[0]}', 'kind': 'vocab', 'before': before, 'after': near[0],
                                'box': [x, y, w, h], 'index': i})
        out.append(word)
    dropped = []
    model = state.get('filter')
    if model:
        probs = filter_prob(model, out)
        for i, (word, p) in enumerate(zip(out, probs)):
            if i in fixed or number(word['t']) or p < model.get('drop_at', FILTER_DROP_AT):
                continue
            dropped.append(i)
            x, y, w, h = word['box']
            applied.append({'rule': 'filter', 'kind': 'filter', 'before': word['t'], 'after': None,
                            'p_false': round(float(p), 4), 'box': [x, y, w, h], 'index': i})
    applied.sort(key=lambda a: (a['index'], a['kind'] == 'filter'))
    return [w for i, w in enumerate(out) if i not in set(dropped)], applied, dropped


# ---------------------------------------------------------------- re-reads (saved raw, judged by the state)

def reread_style(width_px, height_px, dpi, engine):
    return f'{size_class(width_px / dpi * 25.4, height_px / dpi * 25.4)}/{engine}'


def reread_on(state, rereads, style, stamp, force=False):
    """Re-reads count only when the state switched them on for this style and everything carries the stamp (engine,
    model files, reading parameters) of the running program."""
    rr = state.get('reread')
    return bool(rr and rereads and stamp and rr.get('stamp') == stamp and rereads.get('stamp') == stamp and
                (force or style in rr.get('styles', ())))


def reread_words(state, room_names):
    return set(room_names) | {w for w, n in (state.get('seen') or {}).items() if n >= REREAD_WORD_SUPPORT}


def reread_text(item, words):
    """(text to emit, why) or (None, None) for one saved re-read. words: reread_words(state)."""
    text, conf = item['t'], item['conf'] / 100
    if conf < REREAD_MIN_CONF:
        return None, None
    figure = number(text)
    if figure:
        return (str(figure), 'figure') if conf >= REREAD_FIGURE_CONF else (None, None)
    if re.search(r'\d', text) or len(text) < 2:
        return None, None
    same = sorted(w for w in words if w.replace(' ', '') == text.replace(' ', ''))
    if same:
        return emit_text(same[0]), 'word'
    near = [w for w in words if close_enough(text, w)]
    return (emit_text(near[0]), 'near') if len(near) == 1 else (None, None)


def reread_emitted(state, rereads, room_names):
    """[(item index, text, why)] of the re-reads a state emits; overlapping regions give one text."""
    words, out, boxes = reread_words(state, room_names), [], []
    for k, item in enumerate(rereads['items']):
        text, why = reread_text(item, words)
        x, y, w, h = item['box']
        if text is None or any(x < a + c and a < x + w and y < b + d and b < y + h for a, b, c, d in boxes):
            continue
        boxes.append(item['box'])
        out.append((k, text, why))
    return out


def drawing_of(case):
    """One drawing counts once, however often it was converted, taught or rendered."""
    return case.get('src') or case['id']


# ---------------------------------------------------------------- replay and scoring

def emit_words(case):
    """The words of a case that reached the emit stage (script/veto drops never do)."""
    return [w for w in case['words'] if w.get('drop') not in ('script', 'veto')]


def text_width(text, h):
    return sum(1. if unicodedata.east_asian_width(c) in 'WF' else .6 for c in text) * h


def match(emitted, truths):
    """Pair emitted texts with truth texts by position (greedy, nearest first, ties by index).
    emitted: (text, cx, cy, h); truths: dicts t, x, y (centre, page pixels), h. Returns pairs (ei, ti)."""
    cands = []
    for i, (_, cx, cy, h) in enumerate(emitted):
        for j, t in enumerate(truths):
            tol = max(1.5 * max(t['h'], 1), .5 * t.get('w', text_width(t['t'], t['h'])), .8 * h)
            d = math.hypot(cx - t['x'], cy - t['y'])
            if d <= tol:
                cands.append((d, i, j))
    cands.sort()
    used_e, used_t, pairs = set(), set(), []
    for d, i, j in cands:
        if i not in used_e and j not in used_t:
            used_e.add(i)
            used_t.add(j)
            pairs.append((i, j))
    return sorted(pairs)


def centre(word):
    x, y, w, h = word['box']
    return x + w / 2, y + h / 2, (w if word.get('vert') else h)


def score(state, case, room_names, stamp=None, force=False):
    """Errors of a state on one case: wrong (paired, text differs), false (emitted, no truth), missing."""
    words, _, _ = apply_state(state, emit_words(case), room_names)
    chosen = select(words)
    emitted = [(text, *centre(words[i])) for i, text, _ in chosen]
    if reread_on(state, case.get('rereads'), case.get('style'), stamp, force):
        items = case['rereads']['items']
        emitted += [(text, *centre(items[k])) for k, text, _ in reread_emitted(state, case['rereads'], room_names)]
    truths = case['truths']
    pairs = match(emitted, truths)
    wrong = sum(emitted[i][0] != truths[j]['t'] for i, j in pairs)
    exact = len(pairs) - wrong
    chars = sum(max(0, len(truths[j]['t']) - distance(emitted[i][0], truths[j]['t'])) for i, j in pairs)
    return {'wrong': wrong, 'false': len(emitted) - len(pairs), 'missing': len(truths) - len(pairs),
            'exact': exact, 'truths': len(truths), 'chars_ok': chars,
            'chars': sum(len(t['t']) for t in truths), 'emitted': len(emitted)}


def errors(s):
    return s['wrong'] + s['false'] + s['missing']


# ---------------------------------------------------------------- building a candidate from truths

def build_state(cases, room_names, source, stamp=None):
    """A candidate state from every accepted truth case. Deterministic: cases are taken sorted by id."""
    votes, correct, kinds, seen_in = {}, {}, {}, {}
    vocab, drawings = set(), {}
    X, y = [], []
    for case in sorted(cases, key=lambda c: c['id']):
        words = emit_words(case)
        chosen = select(words)
        emitted = [(text, *centre(words[i])) for i, text, _ in chosen]
        truths = case['truths']
        pairs = dict(match(emitted, truths))
        for t in truths:
            if vocab_word(t['t']):
                vocab.add(t['t'].strip())
                drawings.setdefault(t['t'].strip(), set()).add(drawing_of(case))
        for k, (i, text, layer) in enumerate(chosen):
            value = words[i]['t']
            if k in pairs:
                truth = truths[pairs[k]]['t']
                if text == truth:
                    correct[value] = correct.get(value, 0) + 1
                else:
                    votes.setdefault(value, {}).setdefault(truth, 0)
                    votes[value][truth] += 1
                    kinds.setdefault((value, truth), set()).add(case.get('source', 'teach'))
                    seen_in.setdefault((value, truth), set()).add(case['id'])
            if layer != 'DIM_TEXT':
                X.append(features([words[i]])[0])
                y.append(0. if k in pairs else 1.)
    real_words = set(room_names) | {t['t'].strip() for case in cases for t in case['truths']}
    rules, support = {}, {}
    for value in sorted(votes):
        ranked = sorted(votes[value].items(), key=lambda kv: (-kv[1], kv[0]))
        truth, count = ranked[0]
        if len(ranked) > 1 and ranked[1][1] == count:
            continue                                 # two truths for one reading: no rule
        if correct.get(value):
            continue                                 # the same reading was also seen correct: suspended
        if value in real_words:
            continue                                 # a real word (room name, or a true text elsewhere) is never rewritten
        if 'teach' not in kinds[(value, truth)] and count < SELFCHECK_RULE_SUPPORT:
            continue
        if not misread_like(value, truth):
            continue                                 # a content edit or a pairing slip, not a misread
        if re.search(r'\d', value + truth):
            continue                                 # figures differ on every drawing: never a fixed rule
        if value in truth.split() or truth in value.split():
            continue                                 # one word of a longer label (천장 of 천장 도장): a split, not a misread
        rules[value] = truth
        support[value] = len(seen_in[(value, truth)])
    model = train_filter(np.array(X).reshape(-1, len(FEATURES)), y) if X else None
    state = {'vocab': sorted(vocab), 'rules': rules, 'support': support, 'filter': model, 'source': source,
             'seen': {w: len(d) for w, d in sorted(drawings.items())}, 'reread': None,
             'cases': sorted(c['id'] for c in cases)}
    state['reread'] = reread_switch(state, cases, room_names, stamp)
    return state


def reread_switch(state, cases, room_names, stamp):
    """{stamp, styles}: the styles where the re-read makes no stored case worse and one better; None when there is none."""
    bad, good = set(), set()
    for case in cases:
        style, trial = case.get('style'), {**state, 'reread': {'stamp': stamp, 'styles': [case.get('style')]}}
        if not style or not reread_on(trial, case.get('rereads'), style, stamp):
            continue
        without, with_it = errors(score(state, case, room_names)), errors(score(trial, case, room_names, stamp))
        if with_it > without:
            bad.add(style)
        elif with_it < without:
            good.add(style)
    return {'stamp': stamp, 'styles': sorted(good - bad)} if good - bad else None


def corrections(case):
    """(read, true) for every emitted text of a case whose paired truth differs from what was read."""
    words = emit_words(case)
    chosen = select(words)
    emitted = [(text, *centre(words[i])) for i, text, _ in chosen]
    return [(emitted[i][0], case['truths'][j]['t']) for i, j in match(emitted, case['truths'])
            if emitted[i][0] != case['truths'][j]['t']]


def tiers(candidate):
    """The full candidate first, then smaller ones: without the filter, without the re-read, then rules only."""
    yield 'full', candidate
    if candidate.get('filter'):
        yield 'no-filter', {**candidate, 'filter': None}
    if candidate.get('reread'):
        yield 'no-reread', {**candidate, 'reread': None}
        if candidate.get('filter'):
            yield 'no-reread-no-filter', {**candidate, 'reread': None, 'filter': None}
    if candidate.get('vocab'):
        yield 'rules-only', {**candidate, 'filter': None, 'vocab': [], 'reread': None}


def guard(candidate, active, cases, guard_cases, trigger_ids, room_names, need_fix=True, stamp=None):
    """Candidate passes when it is not worse than the active state on every stored case and every guard-set case,
    and (need_fix) fixes at least one error of the triggering case(s). Guard drawings are judged with the re-read forced
    on. Cases whose re-reads are missing or carry another stamp are counted (reread_skipped) and prove nothing about it;
    a candidate with the re-read needs at least one usable guard drawing."""
    worse, fixed, rows = [], 0, []
    usable = {g: sum(bool(stamp and (c.get('rereads') or {}).get('stamp') == stamp) for c in items)
              for g, items in (('stored', cases), ('guard', guard_cases))}
    for group, items in (('stored', cases), ('guard', guard_cases)):
        for case in items:
            force = group == 'guard'
            a, c = (errors(score(state, case, room_names, stamp, force)) for state in (active, candidate))
            rows.append({'case': case['id'], 'group': group, 'active': a, 'candidate': c})
            if c > a:
                worse.append(case['id'])
            if case['id'] in trigger_ids:
                fixed += max(0, a - c)
    unproven = bool(candidate.get('reread')) and not usable['guard']
    return {'ok': not worse and not unproven and (fixed >= 1 or not need_fix), 'worse': worse, 'fixed': fixed,
            'cases': len(rows), 'reread_usable': sum(usable.values()),
            'reread_skipped': len(rows) - sum(usable.values()), 'reread_guard': usable['guard'],
            'errors_active': sum(r['active'] for r in rows), 'errors_candidate': sum(r['candidate'] for r in rows)}


CODES = {'accepted', 'kept', 'rejected', 'unmatched', 'unreadable', 'failed', 'nothing_to_learn'}


def coded(result, rules_before, rules_after=None):
    """The stable part of every teach / self-check / import result (listed in ENGINE_CODES.md): code (snake case of
    the verdict), reason_code, reason (English), rules_added and rules_total. The window owns the wording."""
    after = rules_before if rules_after is None else rules_after
    out = dict(result)
    out['code'] = out['verdict'].replace(' ', '_')
    assert out['code'] in CODES, out['code']
    out.setdefault('reason', out.get('message', ''))
    out['rules_added'] = len(set(after.items()) - set(rules_before.items()))
    out['rules_total'] = len(after)
    return out


def reread_summary(before, after, verdict):
    """The re-read part of a result: on, styles it is on for, styles this action added, cases that could and could not
    be used to judge it."""
    old, new = (set((s.get('reread') or {}).get('styles', ())) for s in (before, after))
    return {'on': bool(new), 'styles': len(new), 'added': len(new - old),
            'usable': verdict.get('reread_usable', 0), 'skipped': verdict.get('reread_skipped', 0)}


def learn(store, new_cases, room_names, source, guard_cases=None, stamp=None):
    """Store the new truth case(s), build a candidate from all accepted cases and run the guard. A passing tier
    becomes the active state; otherwise the new cases are kept as rejected and the reason is logged."""
    start = time.perf_counter()
    before = dict(store.active()['rules'])
    if guard_cases is None:
        try:
            guard_cases = load_guard_set()
        except (OSError, ValueError, StoreError) as exc:
            store.log('rejected', source=source, reason=f'guard set missing: {exc}')
            return coded({'verdict': 'rejected', 'reason_code': 'guard_set_missing',
                          'reason': f'guard set missing: {exc}', 'state': store.meta['active']}, before)
    for case in new_cases:
        store.save_case({**case, 'status': 'pending'})
    old = store.cases('accepted')
    new_ids = {c['id'] for c in new_cases}
    known = set(room_names) | {t['t'].strip() for c in old if c['id'] not in new_ids for t in c['truths']}
    changed, against = 0, []
    for case in new_cases:
        for value, truth in corrections(case):
            changed += 1
            if value in known:
                against.append(f'{value}->{truth}')
    if against and len(against) * 2 > changed:
        # Most of the corrections rewrite words already known to be right: a wrong or mismatched file.
        for cid in sorted(new_ids):
            store.set_case_status(cid, 'rejected')
        reason = f'contradicts {len(against)} of {changed} correction(s) with known words: {", ".join(against[:5])}'
        store.log('rejected', source=source, reason=reason, cases=sorted(new_ids))
        return coded({'verdict': 'rejected', 'reason_code': 'contradicts_known_words', 'reason': reason,
                      'state': store.meta['active'], 'seconds': round(time.perf_counter() - start, 3)}, before)
    pool = [c for c in old if c['id'] not in new_ids] + [{**c, 'status': 'pending'} for c in new_cases]
    active = store.active()
    candidate = build_state(pool, room_names, source, stamp)
    result = None
    for tier, cand in tiers(candidate):
        verdict = guard(cand, active, pool, guard_cases, new_ids, room_names, stamp=stamp)
        if verdict['ok']:
            result = (tier, cand, verdict)
            break
    if result is None:
        first = guard(candidate, active, pool, guard_cases, new_ids, room_names, stamp=stamp)
        unproven = bool(candidate.get('reread')) and not first['ok'] and not first['reread_guard']
        if first['worse'] and candidate.get('reread'):
            # a second reading that would do harm stays off; it is no reason to refuse the person's correction
            plain = guard({**candidate, 'reread': None}, active, pool, guard_cases, new_ids, room_names, stamp=stamp)
            first = first if plain['worse'] else plain
        if not first['worse']:
            # Not worse anywhere but nothing to fix yet (the errors were missed texts): the truth is kept for later
            # learning (vocabulary, filter labels); the active state does not change.
            for cid in sorted(new_ids):
                store.set_case_status(cid, 'accepted')
            store.log('kept', source=source, reason='fixes none of the errors that triggered it',
                      cases=sorted(new_ids))
            return coded({'verdict': 'kept', 'reason_code': 'reread_not_checkable' if unproven else 'fixes_nothing_yet',
                          'reason': 'no guard drawing was read again by this version of the program; truth kept' if unproven
                          else 'fixes none of the errors that triggered it; truth kept', 'guard': first,
                          'reread': reread_summary(active, active, first), 'state': store.meta['active'],
                          'seconds': round(time.perf_counter() - start, 3)}, before)
        for cid in sorted(new_ids):
            store.set_case_status(cid, 'rejected')
        reason = f'worse on {len(first["worse"])} case(s): {", ".join(first["worse"][:5])}'
        store.log('rejected', source=source, reason=reason, cases=sorted(new_ids))
        return coded({'verdict': 'rejected', 'reason_code': 'worse_somewhere', 'reason': reason, 'guard': first,
                      'reread': reread_summary(active, active, first), 'state': store.meta['active'],
                      'seconds': round(time.perf_counter() - start, 3)}, before)
    tier, cand, verdict = result
    for cid in sorted(new_ids):
        store.set_case_status(cid, 'accepted')
    sid = store.activate(cand, {**verdict, 'tier': tier})
    return coded({'verdict': 'accepted', 'reason_code': 'fixes_errors',
                  'reason': f'fixes {verdict["fixed"]} error(s) and is worse nowhere', 'state': sid, 'tier': tier,
                  'guard': verdict, 'reread': reread_summary(active, cand, verdict),
                  'rules': len(cand['rules']), 'vocab': len(cand['vocab']),
                  'filter': bool(cand.get('filter')), 'seconds': round(time.perf_counter() - start, 3)},
                 before, dict(cand['rules']))


# ---------------------------------------------------------------- packs (rules files to share; no records)

def export_pack(store, path):
    state = store.active()
    pack = {'kind': 'pdf2dwg-learning-pack', 'schema': SCHEMA, 'from_state': state['id'],
            'vocab': state['vocab'], 'rules': state['rules'], 'filter': state.get('filter')}
    atomic_write_json(path, pack)
    return pack


def import_pack(store, path, room_names, guard_cases=None, stamp=None):
    """Merge a pack into the active state; the result goes through the same guard (stored cases + guard set) and
    must fix at least one error there."""
    before = dict(store.active()['rules'])
    try:
        pack = read_json(path)
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        return coded({'verdict': 'rejected', 'reason_code': 'pack_unreadable', 'reason': f'pack unreadable: {exc}'},
                     before)
    if not isinstance(pack, dict) or pack.get('kind') != 'pdf2dwg-learning-pack' or pack.get('schema') != SCHEMA:
        return coded({'verdict': 'rejected', 'reason_code': 'pack_unknown_version',
                      'reason': 'not a pdf2dwg learning pack of a known version'}, before)
    rules, vocab = pack.get('rules'), pack.get('vocab')
    if not isinstance(rules, dict) or not isinstance(vocab, list) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in rules.items()) or not all(
            isinstance(v, str) for v in vocab):
        return coded({'verdict': 'rejected', 'reason_code': 'pack_malformed', 'reason': 'pack content malformed'},
                     before)
    known = set(room_names) | {t['t'].strip() for c in store.cases('accepted') for t in c['truths']}
    bad = [f'{k}->{v}' for k, v in sorted(rules.items()) if k in known or not misread_like(k, v)]
    if bad:
        # the same test as for a teach: a rule may only fix a misreading, never rewrite a word known to be right
        return coded({'verdict': 'rejected', 'reason_code': 'contradicts_known_words',
                      'reason': f'{len(bad)} rule(s) rewrite known words or are no misreading: {", ".join(bad[:5])}'},
                     before)
    model = pack.get('filter')
    if model is not None and not (isinstance(model, dict) and model.get('features') == list(FEATURES)):
        return coded({'verdict': 'rejected', 'reason_code': 'pack_malformed',
                      'reason': 'pack filter has unknown features'}, before)
    if guard_cases is None:
        try:
            guard_cases = load_guard_set()
        except (OSError, ValueError, StoreError) as exc:
            return coded({'verdict': 'rejected', 'reason_code': 'guard_set_missing',
                          'reason': f'guard set missing: {exc}'}, before)
    active = store.active()
    candidate = {'vocab': sorted(set(active['vocab']) | set(vocab)), 'rules': {**rules, **active['rules']},
                 'support': dict(active.get('support') or {}),
                 'seen': dict(active.get('seen') or {}), 'reread': active.get('reread'),
                 'filter': active.get('filter') or model, 'source': 'pack', 'cases': active.get('cases', [])}
    cases = store.cases('accepted')
    every = {c['id'] for c in cases} | {c['id'] for c in guard_cases}
    for tier, cand in tiers(candidate):
        # a pack has no errors of its own that triggered it: not worse anywhere is enough (GO2 A2.3)
        verdict = guard(cand, active, cases, guard_cases, every, room_names, need_fix=False, stamp=stamp)
        if verdict['ok']:
            sid = store.activate(cand, {**verdict, 'tier': tier})
            fixed = verdict['fixed']
            return coded({'verdict': 'accepted', 'reason_code': 'fixes_errors' if fixed else 'not_worse',
                          'reason': f'fixes {fixed} error(s) and is worse nowhere' if fixed else
                          'worse nowhere; fixes no error seen on this computer yet', 'state': sid,
                          'tier': tier, 'guard': verdict}, before, dict(cand['rules']))
    first = guard(candidate, active, cases, guard_cases, every, room_names, stamp=stamp)
    reason = f'worse on {len(first["worse"])} case(s)'
    store.log('rejected', source='pack', reason=reason)
    return coded({'verdict': 'rejected', 'reason_code': 'worse_somewhere', 'reason': reason, 'guard': first}, before)


# ---------------------------------------------------------------- one conversion (record + apply)

def guid_for(source_sha, options, pages):
    digest = hashlib.sha256(json.dumps([source_sha, options, pages], sort_keys=True).encode()).digest()
    return '{' + str(uuid.UUID(bytes=digest[:16], version=4)).upper() + '}'


def style_fingerprint(info):
    return hashlib.sha1(json.dumps(info, sort_keys=True).encode()).hexdigest()[:12]


def size_class(width_mm, height_mm):
    side = max(width_mm, height_mm)
    for name, limit in (('A4', 310), ('A3', 440), ('A2', 620), ('A1', 870), ('A0', 1230)):
        if side <= limit:
            return name
    return 'large'


def bucket(value, edges):
    return sum(value >= e for e in edges)


def vector_fingerprint(page_data):
    """Style of a vector page with real text: paper size class, median text size and Hangul share."""
    spans = [s for s in page_data.spans if s[0].strip()]
    sizes = sorted(s[1] for s in spans) or [0]
    hangul = sum(has_hangul(s[0]) for s in spans) / max(len(spans), 1)
    info = {'mode': 'vector', 'size': size_class(page_data.width / 72 * 25.4, page_data.height / 72 * 25.4),
            'text_pt': bucket(sizes[len(sizes) // 2], (5, 7, 9, 12, 16)), 'hangul': bucket(hangul, (.01, .25, .5, .75))}
    return style_fingerprint(info)


class Session:
    """Learning for one conversion: applies the active state at the emit stage of each raster page and records the
    OCR words (kept and dropped) so a corrected file can be matched back to this conversion later."""

    def __init__(self, store, readonly, room_names, word_cls, source_sha, options, pages):
        self.store, self.readonly, self.room_names, self.word_cls = store, readonly, room_names, word_cls
        self.state = store.active()
        self.source_sha, self.options = source_sha, options
        self.guid = guid_for(source_sha, options, pages)
        self.rid = self.guid.strip('{}').replace('-', '').lower()
        self.pages, self.page = [], None
        self.styles = {}
        self.seconds = self.reread_seconds = 0.

    # -- OCR hook (pdf2dwg.read_labels)
    def ocr(self, kept, engines, dropped, prob):
        page = self.page
        if page is None:
            return
        page['ocr'] = {id(w): (e, prob(w.box)) for w, e in zip(kept, engines)}
        # Dropped words that could never become a text (fewer than two letters or digits: hatching read as '=', '4')
        # are counted, not listed; a noisy scan has thousands of them.
        listed = [(w, e, r) for w, e, r in dropped if len(re.findall('[가-힣A-Za-z0-9]', w.value)) >= 2]
        listed = sorted(listed, key=lambda item: -item[0].confidence)[:DROPPED_LISTED]
        page['words_dropped'] = [self._word(w, e, prob(w.box), reason) for w, e, reason in listed]
        counts = {}
        for _, _, reason in dropped:
            counts[reason] = counts.get(reason, 0) + 1
        page['dropped_counts'] = counts

    def _word(self, w, engine, prob, drop=None, raw=None):
        d = {'t': w.value, 'box': [int(v) for v in w.box], 'conf': round(float(w.confidence), 4),
             'cn': round(norm_conf(w.confidence, engine), 4), 'eng': engine,
             'prob': None if prob is None else round(float(prob), 4), 'vert': bool(w.vertical), 'drop': drop}
        if raw is not None and raw != w.value:
            d['raw'] = raw
        return d

    def begin_page(self, number, mode):
        self.page = {'page': number, 'mode': mode, 'ocr': {}, 'words_dropped': [], 'applied': []}
        self.pages.append(self.page)

    def raster(self, words, image_shape, dpi, sx, sy, x_offset, engine):
        """Called just before the emit loop. Returns the words the emit loop should use."""
        start = time.perf_counter()
        page = self.page
        h_img, w_img = image_shape[:2]
        default = engine if engine in ENGINE_CONF_SCALE else 'tesseract'
        dicts = []
        for w in words:
            eng, prob = page['ocr'].get(id(w), (default, None))
            dicts.append(self._word(w, eng, prob))
        page.update({'img': [int(w_img), int(h_img)], 'dpi': dpi, 'sx': sx, 'sy': sy, 'x_offset': x_offset,
                     'engine': engine, 'words': dicts})
        heights = sorted((d['box'][2] if d['vert'] else d['box'][3]) for d in dicts) or [0]
        hangul = sum(has_hangul(d['t']) for d in dicts) / max(len(dicts), 1)
        info = {'mode': 'raster', 'size': size_class(w_img / dpi * 25.4, h_img / dpi * 25.4),
                'ppi': int(round(dpi / 50.) * 50), 'engine': engine,
                'text_mm': bucket(heights[len(heights) // 2] / dpi * 25.4, (1.5, 2, 2.5, 3, 4, 5)),
                'hangul': bucket(hangul, (.01, .25, .5, .75))}
        page['fp'] = style_fingerprint(info)
        page['style'] = reread_style(w_img, h_img, dpi, engine)
        new, applied, _ = apply_state(self.state, dicts, self.room_names)
        page['applied'] = applied
        out_words = []
        changed = {a['index']: a for a in applied}
        removed = {a['index'] for a in applied if a['kind'] == 'filter'}
        self.emit_index, self.reread_index = {}, {}
        for i, w in enumerate(words):
            if i in removed:
                dicts[i]['drop'] = 'filter'
                continue
            if i in changed:
                w = self.word_cls(changed[i]['after'], w.box, w.confidence, w.vertical)
            self.emit_index[id(w)] = i
            out_words.append(w)
        self.seconds += time.perf_counter() - start
        return out_words

    def reread(self, read, stamp):
        """Words to add from the second reading. read(taken boxes) gives the raw reads of the free text places, or None
        when it cannot run. The raw reads are recorded; what is emitted is the state's decision."""
        page = self.page
        on = reread_on(self.state, {'stamp': stamp}, page['style'], stamp)
        if stamp is None or (self.readonly and not on):
            return []
        items = read([page['words'][i]['box'] for i, _, _ in select(page['words'])])
        if items is None:
            return []
        page['rereads'] = {'stamp': stamp, 'items': items}
        out = []
        for k, text, why in reread_emitted(self.state, page['rereads'], self.room_names) if on else ():
            word = self.word_cls(text, tuple(items[k]['box']), items[k]['conf'], False)
            self.reread_index[id(word)] = k
            page['applied'].append({'rule': f'reread:{why}', 'kind': 'reread', 'before': None, 'after': text,
                                    'reread': k, 'box': items[k]['box']})
            out.append(word)
        return out

    def dropped(self, word, reason):
        i = self.emit_index.get(id(word))
        if i is not None:
            self.page['words'][i]['drop'] = reason
        k = self.reread_index.get(id(word))
        if k is not None:      # not drawn after all: not listed as a learned change
            self.page['applied'] = [a for a in self.page['applied'] if a.get('reread') != k]

    def emitted(self, word, text, layer, insert, height):
        i, k = self.emit_index.get(id(word)), self.reread_index.get(id(word))
        if i is not None or k is not None:
            target = self.page['words'][i] if i is not None else self.page['rereads']['items'][k]
            target['emit'] = {'text': text, 'layer': layer, 'x': round(insert[0], 4), 'y': round(insert[1], 4),
                              'h': round(height, 4)}

    def vector(self, page_data):
        self.page['fp'] = vector_fingerprint(page_data)
        self.page['has_text'] = bool(page_data.has_text)

    def words_of(self, words, engine):
        """Word dicts of raw OCR words (no learned state applied), for the self-check."""
        default = engine if engine in ENGINE_CONF_SCALE else 'tesseract'
        return [self._word(w, *self.page['ocr'].get(id(w), (default, None))) for w in words]

    def page_report(self):
        page = self.page
        fp = page.get('fp')
        seen = self.store.meta['seen_styles'].get(fp, {}) if fp else {}
        report = {'state': self.state['id'], 'record': None if self.readonly else self.guid, 'fingerprint': fp,
                  'applied': [{k: a[k] for k in ('rule', 'before', 'after', 'box') if k in a} for a in page['applied']]}
        if page['mode'] == 'raster' and page.get('words') and not (seen.get('taught') or seen.get('selfchecked')):
            if not seen.get('hinted') and fp not in self.styles:
                report['notice'] = NOTICE
                self.styles.setdefault(fp, {})['hinted'] = True
        if page['mode'] == 'vector' and page.get('has_text') and not seen.get('selfchecked'):
            report['self_check_suggested'] = True
        if fp:
            self.styles.setdefault(fp, {})
        return report

    def finish(self, created=None):
        if self.readonly:
            return None
        record = {'schema': SCHEMA, 'rid': self.rid, 'guid': self.guid, 'source_sha256': self.source_sha,
                  'options': self.options, 'created': created or time.strftime('%Y-%m-%dT%H:%M:%S'),
                  'state': self.state['id'],
                  'pages': [{k: v for k, v in p.items() if k not in ('ocr',)} for p in self.pages]}
        self.store.save_record(record, self.styles)
        return record


# ---------------------------------------------------------------- teach (a corrected DXF given back)

def dxf_texts(doc):
    out = []
    for e in doc.modelspace():
        kind = e.dxftype()
        if kind == 'TEXT':
            try:
                point = e.get_placement()[1]
            except Exception:
                point = e.dxf.insert
            out.append((e.dxf.text.strip(), float(point[0]), float(point[1]), float(e.dxf.get('height', 0) or 0)))
        elif kind == 'MTEXT':
            out.append((e.plain_text().strip(), float(e.dxf.insert[0]), float(e.dxf.insert[1]),
                        float(e.dxf.get('char_height', 0) or 0)))
    return [t for t in out if t[0]]


def ours(record):
    """Our emitted texts of a record: (page index, word index, text, x, y, h) in model units."""
    out = []
    for p, page in enumerate(record['pages']):
        for i, w in enumerate((page.get('words') or []) + (page.get('rereads') or {}).get('items', [])):
            if w.get('emit'):
                e = w['emit']
                out.append((p, i, e['text'], e['x'], e['y'], e['h']))
    return out


def find_record(store, doc, texts):
    guid = doc.header.get('$FINGERPRINTGUID')
    if guid:
        rid = str(guid).strip('{}').replace('-', '').lower()
        if re.fullmatch('[0-9a-f]{32}', rid):
            record = store.record(rid)
            if record:
                return record, 'guid'
    best, best_share = None, 0.
    for record in store.records():
        mine = ours(record)
        if not mine:
            continue
        hits = 0
        for _, _, text, x, y, h in mine:
            tol = max(1.5 * h, 300.)
            if any(t == text and math.hypot(x - a, y - b) <= tol for t, a, b, _ in texts):
                hits += 1
        share = hits / len(mine)
        if share > best_share:
            best, best_share = record, share
    if best is not None and best_share >= .8:
        return best, f'texts {best_share:.0%}'
    return None, None


def teach_cases(record, texts):
    """Truth cases (one per raster page) from the texts of a corrected drawing, matched by position to ours."""
    cases, summary = [], {'corrected': 0, 'deleted': 0, 'added': 0, 'unchanged': 0}
    pages = [p for p in record['pages'] if p.get('words') is not None and p.get('mode') == 'raster']
    for page in pages:
        sx, sy, xo = page['sx'], page['sy'], page['x_offset']
        w_img, h_img = page['img']
        written = page['words'] + (page.get('rereads') or {}).get('items', [])
        mine = [(i, w['emit']) for i, w in enumerate(written) if w.get('emit')]
        theirs = []
        for text, x, y, h in texts:
            px, py = (x - xo) / sx, h_img - y / sy
            if -0.02 * w_img <= px <= 1.02 * w_img and -0.02 * h_img <= py <= 1.02 * h_img:
                theirs.append({'t': text, 'x': px, 'y': py, 'h': max(h / sy / .84, 1.)})
        emitted = [(e['text'], *centre(written[i])) for i, e in mine]
        pairs = dict(match(emitted, theirs))
        for k, (i, e) in enumerate(mine):
            if k not in pairs:
                summary['deleted'] += 1
            elif theirs[pairs[k]]['t'] != e['text']:
                summary['corrected'] += 1
            else:
                summary['unchanged'] += 1
        summary['added'] += len(theirs) - len(pairs)
        cases.append({'id': f'teach-{record["rid"]}-p{page["page"]}', 'source': 'teach', 'rid': record['rid'],
                      'page': page['page'], 'fp': page.get('fp'), 'img': page['img'], 'style': page.get('style'),
                      'src': f'{record["source_sha256"][:12]}-p{page["page"]}', 'rereads': page.get('rereads'),
                      'words': page['words'] + page.get('words_dropped', []), 'truths': theirs})
    return cases, summary


def teach(store, dxf_path, room_names, guard_cases=None, stamp=None):
    import ezdxf
    start = time.perf_counter()
    doc = ezdxf.readfile(str(dxf_path))
    texts = dxf_texts(doc)
    record, how = find_record(store, doc, texts)
    before = dict(store.active()['rules'])
    none = {'changed': 0, 'deleted': 0, 'added': 0}
    if record is None:
        return coded({'verdict': 'unmatched', 'reason_code': 'no_matching_record', 'edits': none,
                      'message_ko': '이 도면은 이 컴퓨터에서 변환한 기록이 없습니다.',
                      'message': 'This drawing was not converted on this computer (no matching record); '
                                 'nothing learned.'}, before)
    cases, summary = teach_cases(record, texts)
    edits = {'changed': summary['corrected'], 'deleted': summary['deleted'], 'added': summary['added']}
    if not cases:
        return coded({'verdict': 'unmatched', 'reason_code': 'no_scanned_text', 'edits': edits,
                      'message': 'The matched conversion has no scanned page with OCR text.',
                      'message_ko': '이 변환에는 글자 인식을 한 스캔 페이지가 없습니다.'}, before)
    result = learn(store, cases, room_names, f'teach:{record["rid"]}', guard_cases, stamp)
    for case in cases:
        if case.get('fp'):
            store.mark_style(case['fp'], taught=True)
    return {**result, 'matched_by': how, 'record': record['rid'], 'texts': summary, 'edits': edits,
            'seconds_total': round(time.perf_counter() - start, 3)}


def dxf_signature(path):
    """The "DXF hash" of evidence/DXF_HASH.md: sha256 over the model-space entities in file order (type, layer,
    rounded geometry, text, height, rotation). Header variables (GUIDs, times) and object order are not part of it."""
    import ezdxf
    doc = ezdxf.readfile(str(path))
    h = hashlib.sha256()
    for e in doc.modelspace():
        h.update(e.dxftype().encode())
        h.update(e.dxf.layer.encode())
        for k in ('start', 'end', 'center', 'insert', 'align_point', 'radius', 'start_angle', 'end_angle',
                  'height', 'rotation', 'char_height'):
            if e.dxf.hasattr(k):
                v = e.dxf.get(k)
                h.update(f'{k}={tuple(round(x, 4) for x in v) if hasattr(v, "__iter__") else round(v, 4)}'.encode())
        if e.dxftype() == 'LWPOLYLINE':
            h.update(repr([tuple(round(x, 4) for x in p[:2]) for p in e.get_points()]).encode())
        if e.dxftype() == 'TEXT':
            h.update(e.dxf.text.encode())
        elif e.dxftype() == 'MTEXT':
            h.update(e.text.encode())
    return h.hexdigest()
