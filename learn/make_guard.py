#!/usr/bin/env python3
"""Build the bundled guard set (learn/guard_set.json): records and truths only, no images.

Fresh synthetic drawings of style 'G' (make_office.py, seeds 7001+) are rendered as scans, converted once by the
converter with a scratch learning store (so their OCR words are recorded), and each page becomes a guard case: the
recorded words plus the generator's true labels in page pixels. The guard replays these words, so the result is the
same on every computer whatever its OCR does.

Usage: make_guard.py WORKDIR [--count 16] [--python PY]   (WORKDIR must be new; the images stay there)
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'scripts'))
import make_office  # noqa: E402
import learn  # noqa: E402

SCANS = ((150, True), (200, False), (150, False), (200, True))


def build(work, count, python, out):
    work.mkdir(parents=True)
    store_dir = work / 'store'
    cases = []
    for k in range(count):
        seed = 7001 + k
        ppi, noise = SCANS[k % len(SCANS)]
        stem = f'G-{seed}'
        pdf, truth = work / f'{stem}.pdf', work / f'{stem}.truth.json'
        make_office.write_pdf(make_office.drawing('G', seed), pdf, truth)
        png = work / f'{stem}-{ppi}{"n" if noise else ""}.png'
        make_office.scan(pdf, png, ppi, seed if noise else None)
        log = work / f'{stem}.log'
        with open(log, 'w', encoding='utf-8') as handle:
            code = subprocess.call([python, '-X', 'utf8', str(HERE.parent / 'scripts' / 'pdf2dwg.py'), str(png),
                                    '--out-dir', str(work / 'out'), '--stem', png.stem, '--dwg-engine', 'none',
                                    '--paper-scale', str(make_office.SCALE), '--learn-store', str(store_dir)],
                                   stdout=handle, stderr=subprocess.STDOUT)
        if code not in (0, 4):
            raise RuntimeError(f'converter exit {code} for {png.name}; see {log}')
        report = json.loads((work / 'out' / f'{png.stem}.json').read_text(encoding='utf-8'))
        rid = report['pages'][0]['learning']['record'].strip('{}').replace('-', '').lower()
        record = json.loads((store_dir / 'records' / f'{rid}.json').read_text(encoding='utf-8'))
        page = record['pages'][0]
        truths = make_office.truths_px(truth, ppi)
        cases.append({'id': f'guard-{seed}-{ppi}{"n" if noise else ""}', 'source': 'guard', 'img': page['img'],
                      # only the words that reach the emit stage: the guard replays from there
                      'rereads': page['rereads'],     # raw second reads with their stamp (made with the pinned models)
                      'words': [{k2: v for k2, v in w.items() if k2 != 'emit'} for w in page['words']],
                      'truths': [{'t': learn.emit_text(t['t']), 'x': round(t['x'], 2), 'y': round(t['y'], 2),
                                  'h': round(t['h'], 2), 'w': round(t['w'], 2)} for t in truths]})
        print(f'{png.name}: {len(page["words"])} words, {len(truths)} truths', flush=True)
    data = {'kind': 'pdf2dwg-guard-set', 'schema': learn.SCHEMA, 'generator': 'learn/make_office.py style G',
            'seeds': [7001, 7000 + count], 'cases': cases}
    out.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':'), sort_keys=True) + '\n',
                   encoding='utf-8')
    print(f'wrote {out} ({out.stat().st_size} bytes, {len(cases)} cases)')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('--count', type=int, default=16)
    parser.add_argument('--python', default=sys.executable)
    parser.add_argument('--out', type=Path, default=HERE / learn.GUARD_FILE)
    args = parser.parse_args()
    build(args.work, args.count, args.python, args.out)
