#!/usr/bin/env python3
"""Windows/macOS parity check for CI.

collect: convert the parity inputs with this platform's install, score them and write one summary JSON.
compare: read two summaries and fail (exit 1) when any case differs by more than the tolerances below.

Tolerances (why): the geometry path (rendering, thresholds, skeleton, polylines) is the same code and the same
pinned wheels on both systems; on the first CI run (51515879729) its entity counts and scores were identical to
1e-15 when the OCR words agreed. OCR is the only part that differs by platform build (31 vs 34 words on the demo
with Tesseract 5.5.3 Windows vs Homebrew), and OCR words feed the text output and the mask that keeps text out of
the line drawing. So:
  - entities: within 3 % (OCR text entities are a few % of the total)
  - line F1 at 50 and 100 mm: within 0.01 absolute
  - OCR word count: within 15 % or 6 words, whichever is larger
  - emitted text, rooms and dimension values: within 1 item
  - scale (mm per pixel, x and y): within 0.5 %, and the scale source must be the same
  - processing dpi and DWG-independent outputs (mode, scale_verified): identical
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

TOL = {'entities_rel': 0.03, 'f1_abs': 0.01, 'ocr_rel': 0.15, 'ocr_abs': 6, 'items_abs': 1, 'scale_rel': 0.005}


def collect(args):
    repo = Path(__file__).resolve().parent.parent
    cases = []
    for spec in args.case:
        name, _, rest = spec.partition('=')
        cases.append((name, rest.split('|')))
    summary = {'platform': sys.platform, 'cases': {}}
    for name, parts in cases:
        out = args.out / name
        out.mkdir(parents=True, exist_ok=False)
        cmd = [*args.converter, parts[0], '--out-dir', str(out), '--stem', name, *parts[1:]]
        log = out / 'convert.log'
        with log.open('w', encoding='utf-8') as handle:
            code = subprocess.call(cmd, stdout=handle, stderr=subprocess.STDOUT)
        row = {'exit': code, 'input_sha256': hashlib.sha256(Path(parts[0]).read_bytes()).hexdigest()}
        report = out / f'{name}.json'
        if report.is_file():
            r = json.loads(report.read_text(encoding='utf-8'))
            pg = r['pages'][0]
            row.update({k: pg.get(k) for k in ('mode', 'entities', 'ocr_words', 'emitted_text', 'mm_per_pixel_xy',
                                                'scale_source', 'processing_dpi', 'scale_verified')})
            row['environment'] = r.get('environment')
            ev = out / 'score.json'
            scode = subprocess.call([sys.executable, '-X', 'utf8', str(repo / 'bench/score.py'), str(out / f'{name}.dxf'),
                                     '--reference', str(repo / 'demo/reference.dxf'), '--evidence', str(ev)])
            row['score_exit'] = scode
            if ev.is_file():
                s = json.loads(ev.read_text(encoding='utf-8'))
                row.update({'f1_50': s['geometry']['50']['f1'], 'f1_100': s['geometry']['100']['f1'],
                            'rooms': s['room_names']['matched'], 'dims': s['dimension_values']['correct']})
        summary['cases'][name] = row
        print(name, json.dumps({k: v for k, v in row.items() if k != 'environment'}), flush=True)
    args.summary.write_text(json.dumps(summary, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    bad = [n for n, r in summary['cases'].items() if r['exit'] != 0 or r.get('score_exit') != 0]
    if bad:
        print('conversion or scoring failed:', bad)
        return 1
    return 0


def compare(args):
    a = json.loads(args.a.read_text(encoding='utf-8'))
    b = json.loads(args.b.read_text(encoding='utf-8'))
    problems, lines = [], []
    for name in sorted(set(a['cases']) | set(b['cases'])):
        x, y = a['cases'].get(name), b['cases'].get(name)
        if not x or not y:
            problems.append(f'{name}: missing on one platform')
            continue
        def check(label, ok, vx, vy):
            lines.append(f'{name:12s} {label:14s} {str(vx):>28s} {str(vy):>28s}  {"ok" if ok else "OUT OF TOLERANCE"}')
            if not ok:
                problems.append(f'{name} {label}: {vx} vs {vy}')
        for key in ('input_sha256', 'exit', 'mode', 'processing_dpi', 'scale_source', 'scale_verified'):
            check(key, x.get(key) == y.get(key), x.get(key), y.get(key))
        ex, ey = x.get('entities') or 0, y.get('entities') or 0
        check('entities', abs(ex - ey) <= TOL['entities_rel'] * max(ex, ey, 1), ex, ey)
        for key in ('f1_50', 'f1_100'):
            vx, vy = x.get(key), y.get(key)
            check(key, vx is not None and vy is not None and abs(vx - vy) <= TOL['f1_abs'],
                  None if vx is None else round(vx, 4), None if vy is None else round(vy, 4))
        ox, oy = x.get('ocr_words') or 0, y.get('ocr_words') or 0
        check('ocr_words', abs(ox - oy) <= max(TOL['ocr_abs'], TOL['ocr_rel'] * max(ox, oy)), ox, oy)
        for key in ('emitted_text', 'rooms', 'dims'):
            vx, vy = x.get(key), y.get(key)
            check(key, vx == vy or (vx is not None and vy is not None and abs(vx - vy) <= TOL['items_abs']), vx, vy)
        sx, sy = x.get('mm_per_pixel_xy'), y.get('mm_per_pixel_xy')
        ok = sx == sy or bool(sx and sy) and all(abs(p - q) <= TOL['scale_rel'] * max(p, q) for p, q in zip(sx, sy))
        check('mm_per_pixel', ok, sx and [round(v, 4) for v in sx], sy and [round(v, 4) for v in sy])
    envs = []
    for side in (a, b):
        first = next(iter(side['cases'].values()), {}) or {}
        env = first.get('environment') or {}
        envs.append({'platform': side['platform'], 'tesseract': (env.get('tesseract') or {}).get('version'),
                     'traineddata': env.get('traineddata_sha256'), 'python': env.get('python'),
                     'packages': env.get('packages'), 'pdfium': env.get('pdfium')})
    text = '\n'.join([f'{"case":12s} {"item":14s} {a["platform"]:>28s} {b["platform"]:>28s}', *lines, '',
                      'environments:', *[json.dumps(e) for e in envs], '',
                      f'tolerances: {json.dumps(TOL)}', f'RESULT: {"FAIL" if problems else "PASS"} '
                      f'({len(problems)} out of tolerance)', *problems])
    print(text)
    if args.report:
        args.report.write_text(text + '\n', encoding='utf-8')
    if envs[0]['traineddata'] != envs[1]['traineddata']:
        print('traineddata differs between platforms')
        return 1
    return 1 if problems else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('collect')
    c.add_argument('--out', type=Path, required=True)
    c.add_argument('--summary', type=Path, required=True)
    c.add_argument('--case', action='append', required=True, help='name=input[|option|option...]')
    c.add_argument('converter', nargs='+', help='converter command, e.g. pdf2dwg.bat or python scripts/pdf2dwg.py')
    k = sub.add_parser('compare')
    k.add_argument('a', type=Path)
    k.add_argument('b', type=Path)
    k.add_argument('--report', type=Path)
    args = ap.parse_args()
    return collect(args) if args.cmd == 'collect' else compare(args)


if __name__ == '__main__':
    sys.exit(main())
