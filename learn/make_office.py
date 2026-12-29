#!/usr/bin/env python3
"""Fictional Korean floor plans for the learning tests and the bundled guard set (learn-1229).

Three styles with their own vocabulary and layout: office 'A' (flats: rooms on a grid), office 'B' (offices: rooms
on both sides of a corridor, another font and text size) and 'G' (general words in Korean and English, for the guard
set). This is not the frozen bench generator and shares none of its seeds: the guard set uses seeds 7001+, the
learning tests 8001+.

Each drawing is a one-page vector PDF with real text (a subset of a Korean system font, written with PDFium) plus a
truth JSON (every label with its box in page points). scan() renders such a PDF like a scan (PNG with its dpi tag,
optional seeded blur and noise). Needs only the default runtime (numpy, pypdfium2, fonttools, pillow, opencv).

Usage: make_office.py OUTDIR --office A --seeds 8001 8002 ... [--scan 150 --noise]
"""
import argparse
import ctypes
import glob
import io
import json
import math
import os
from pathlib import Path

import numpy as np

PT = 72 / 25.4
SCALE = 50                     # drawing scale 1:50 (pass --paper-scale 50 to the converter)
VOCAB = {
    'A': ('거실', '주방', '안방', '현관', '욕실', '드레스룸', '팬트리', '알파룸', '실외기실', '다용도실', '발코니',
          '파우더룸', '서재', '현관창고', '가족실', '세탁실', '아이방', '공부방', '붙박이장', '보일러실', '침실',
          '식당', '전실', '취미실'),
    'B': ('회의실', '사무실', '탕비실', '전산실', '휴게실', '문서고', '대표이사실', '접견실', '안내데스크', '기계실',
          '전기실', '남자화장실', '여자화장실', '비상계단', '엘리베이터홀', '샤워실', '교육장', '상담실', '직원식당',
          '임원실', '자료실', '방재실'),
    'G': ('거실', '주방', '침실', '현관', '욕실', '화장실', '다용도실', '발코니', '창고', '계단실', '복도', '로비',
          '사무실', '회의실', '기계실', '전기실', '식당', '세탁실', '서재', '대피공간', '주차장', 'OFFICE', 'STORAGE',
          'LOBBY', 'KITCHEN', 'BEDROOM'),
}
NOTES = {'A': ('현장 확인 후 시공', '바닥 강마루', '천장 도장'), 'B': ('방화문 설치', '이중 바닥', '천장 텍스'),
         'G': ('NOTE', '현장 확인', 'TYP')}
STYLE = {   # text height on paper (mm), font preference, title text
    'A': {'text_mm': 3.2, 'fonts': ('NanumGothic',), 'title': '평면도'},
    'B': {'text_mm': 2.8, 'fonts': ('AppleGothic', 'NanumGothic'), 'title': '사무소 평면도'},
    'G': {'text_mm': 3.0, 'fonts': ('NanumGothic', 'AppleGothic'), 'title': 'FLOOR PLAN'},
}
FONT_PLACES = {
    'NanumGothic': ['/System/Library/AssetsV2/com_apple_MobileAsset_Font*/*.asset/AssetData/NanumGothic.ttc',
                    '/usr/share/fonts/truetype/nanum/NanumGothic.ttf', 'C:/Windows/Fonts/NanumGothic.ttf'],
    'AppleGothic': ['/System/Library/Fonts/Supplemental/AppleGothic.ttf', 'C:/Windows/Fonts/malgun.ttf'],
}


def font_file(name):
    env = os.environ.get('PDF2DWG_LEARN_FONT')
    if env and Path(env).is_file():
        return env
    for pattern in FONT_PLACES[name]:
        hits = sorted(glob.glob(pattern))
        if hits:
            return hits[0]
    return None


class Font:
    """A Korean TrueType font cut down to the characters used, plus its advance widths."""

    def __init__(self, name, text):
        from fontTools import subset
        from fontTools.ttLib import TTCollection, TTFont
        path = font_file(name)
        if not path:
            raise FileNotFoundError(f'font {name} not found (set PDF2DWG_LEARN_FONT)')
        font = TTCollection(path).fonts[0] if path.lower().endswith('.ttc') else TTFont(path)
        options = subset.Options()
        options.notdef_outline = True
        options.name_IDs = ['*']
        options.drop_tables += ['meta']
        sub = subset.Subsetter(options)
        sub.populate(text=''.join(sorted(set(text))) + ' ')
        sub.subset(font)
        buffer = io.BytesIO()
        font.save(buffer)
        self.data = buffer.getvalue()
        self.units = font['head'].unitsPerEm
        cmap = font.getBestCmap()
        self.advance = {ch: font['hmtx'][cmap[ord(ch)]][0] / self.units for ch in set(text) if ord(ch) in cmap}
        self.ascent = font['hhea'].ascent / self.units
        self.descent = -font['hhea'].descent / self.units

    def width(self, text, size):
        return sum(self.advance.get(ch, .6) for ch in text) * size


def layout(office, rng):
    """Model geometry (mm) and labels: walls, door arcs, hatching, furniture, dimensions, room names, notes."""
    lines, labels = [], []      # lines: ((x0,y0),(x1,y1)); labels: (text, x, y, height_mm_model, rotation, kind)
    words = list(VOCAB[office])
    rng.shuffle(words)
    t = 200
    if office == 'B':
        W, H = int(rng.integers(15, 19)) * 1000, int(rng.integers(9, 11)) * 1000
        corridor = (H // 2 - 900, H // 2 + 900)
        top = np.sort(rng.choice(np.arange(2500, W - 2000, 500), int(rng.integers(3, 5)), replace=False))
        bottom = np.sort(rng.choice(np.arange(2500, W - 2000, 500), int(rng.integers(2, 4)), replace=False))
        rooms = []
        for cuts, (y0, y1) in ((top, (corridor[1], H)), (bottom, (0, corridor[0]))):
            xs = [0, *cuts.tolist(), W]
            for a, b in zip(xs, xs[1:]):
                rooms.append((a, y0, b, y1))
        rooms.append((0, corridor[0], W, corridor[1]))
        xs_dim = [0, *top.tolist(), W]
        ys_dim = [0, corridor[0], corridor[1], H]
    else:
        W, H = int(rng.integers(11, 15)) * 1000, int(rng.integers(8, 10)) * 1000
        cols = int(rng.integers(3, 5)) if office == 'A' else int(rng.integers(2, 5))
        rows = 2 if office == 'A' else int(rng.integers(2, 4))
        xs = sorted({0, W, *[int(round(W * (i + rng.uniform(-.18, .18)) / cols / 100) * 100) for i in range(1, cols)]})
        ys = sorted({0, H, *[int(round(H * (j + rng.uniform(-.15, .15)) / rows / 100) * 100) for j in range(1, rows)]})
        rooms = [(a, c, b, d) for a, b in zip(xs, xs[1:]) for c, d in zip(ys, ys[1:])]
        xs_dim, ys_dim = xs, ys
    # walls: two faces per room edge (outer and inner), drawn once per edge
    edges = set()
    for x0, y0, x1, y1 in rooms:
        for e in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x0, y1), (x1, y1)), ((x0, y0), (x0, y1))):
            edges.add(tuple(sorted(e)))
    for (a, b) in sorted(edges):
        if a[1] == b[1]:
            lines += [((a[0], a[1] - t / 2), (b[0], b[1] - t / 2)), ((a[0], a[1] + t / 2), (b[0], b[1] + t / 2))]
        else:
            lines += [((a[0] - t / 2, a[1]), (b[0] - t / 2, b[1])), ((a[0] + t / 2, a[1]), (b[0] + t / 2, b[1]))]
    text_h = STYLE[office]['text_mm'] * SCALE
    for k, (x0, y0, x1, y1) in enumerate(rooms):
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        name = words[k % len(words)]
        if office == 'B' and k == len(rooms) - 1:
            name = '복도'
        labels.append((name, cx + rng.uniform(-300, 300), cy + rng.uniform(-200, 200), text_h, 0, 'room'))
        if rng.random() < .35 and (x1 - x0) > 2500:
            labels.append((f'{(x1 - x0) * (y1 - y0) / 1e6:.1f}', cx, cy - 2.2 * text_h, text_h * .8, 0, 'area'))
        # door: quarter circle and leaf near the lower left corner of the room
        r = 900
        dx, dy = x0 + 300, y0 + t / 2
        steps = [math.radians(a) for a in range(0, 91, 10)]
        arc = [(dx + r * math.cos(s), dy + r * math.sin(s)) for s in steps]
        lines += list(zip(arc, arc[1:])) + [((dx, dy), (dx, dy + r))]
        # hatching (tiles) in some rooms: lines that OCR may read as text
        if rng.random() < .3:
            hx0, hy0, hx1, hy1 = x0 + 400, y0 + 400, min(x1 - 400, x0 + 2600), min(y1 - 400, y0 + 2000)
            for s in np.arange(0, (hx1 - hx0) + (hy1 - hy0), 150):
                a = (hx0 + max(0, s - (hy1 - hy0)), hy0 + min(s, hy1 - hy0))
                b = (hx0 + min(s, hx1 - hx0), hy0 + max(0, s - (hx1 - hx0)))
                if math.dist(a, b) > 50:
                    lines.append((a, b))
        # furniture: a box in the upper right
        if rng.random() < .5 and (x1 - x0) > 2200 and (y1 - y0) > 2200:
            fx, fy = x1 - 1500, y1 - 1100
            box = [(fx, fy), (fx + 1100, fy), (fx + 1100, fy + 700), (fx, fy + 700), (fx, fy)]
            lines += list(zip(box, box[1:]))
    # dimension chains: top (horizontal figures) and left (vertical figures)
    yd = H + 1200
    lines.append(((xs_dim[0], yd), (xs_dim[-1], yd)))
    for x in xs_dim:
        lines.append(((x, yd - 250), (x, yd + 250)))
    for a, b in zip(xs_dim, xs_dim[1:]):
        labels.append((f'{b - a:,}', (a + b) / 2, yd + 0.9 * text_h, text_h * .9, 0, 'dim'))
    xd = -1200
    lines.append(((xd, ys_dim[0]), (xd, ys_dim[-1])))
    for y in ys_dim:
        lines.append(((xd - 250, y), (xd + 250, y)))
    for a, b in zip(ys_dim, ys_dim[1:]):
        if b - a >= 1500:
            labels.append((f'{b - a:,}', xd - 0.9 * text_h, (a + b) / 2, text_h * .9, 90, 'dim'))
    # notes
    note = NOTES[office][int(rng.integers(len(NOTES[office])))]
    labels.append((note, W * .5, -1600, text_h * .8, 0, 'note'))
    return W, H, lines, labels


def drawing(office, seed):
    rng = np.random.default_rng(seed)
    W, H, lines, labels = layout(office, rng)
    page_w, page_h = 420 * PT, 297 * PT
    f = PT / SCALE
    ox = (page_w - W * f) / 2
    oy = (page_h - H * f) / 2 + 10 * PT
    title = STYLE[office]['title']
    number = f'{office}-{seed % 1000:03d}'
    labels = [*labels]
    # title block (paper mm, lower right)
    tb = (page_w - 130 * PT, 8 * PT, page_w - 8 * PT, 30 * PT)
    paper_lines = [((tb[0], tb[1]), (tb[2], tb[1])), ((tb[2], tb[1]), (tb[2], tb[3])), ((tb[2], tb[3]), (tb[0], tb[3])),
                   ((tb[0], tb[3]), (tb[0], tb[1])), ((tb[0] + 70 * PT, tb[1]), (tb[0] + 70 * PT, tb[3]))]
    model = [((ox + a[0] * f, oy + a[1] * f), (ox + b[0] * f, oy + b[1] * f)) for a, b in lines]
    texts = []
    for text, x, y, h, rot, kind in labels:
        texts.append((text, ox + x * f, oy + y * f, h * f, rot, kind))
    size = STYLE[office]['text_mm'] * PT
    texts.append((title, tb[0] + 6 * PT, tb[1] + 8 * PT, size * 1.3, 0, 'title'))
    texts.append((number, tb[0] + 76 * PT, tb[1] + 8 * PT, size * 1.1, 0, 'title'))
    return {'office': office, 'seed': seed, 'page_pt': [page_w, page_h], 'lines': model + paper_lines,
            'texts': texts, 'font': STYLE[office]['fonts'][seed % len(STYLE[office]['fonts'])]}


def write_pdf(spec, pdf_path, truth_path):
    """PDF user space has y upwards; the truth boxes are in display points (y downwards) like pdf2dwg's spans."""
    import pypdfium2
    import pypdfium2.raw as raw
    name = spec['font']
    if not font_file(name):
        name = next(n for n in FONT_PLACES if font_file(n))
    font = Font(name, ''.join(t[0] for t in spec['texts']))
    page_w, page_h = spec['page_pt']
    doc = raw.FPDF_CreateNewDocument()
    page = raw.FPDFPage_New(doc, 0, page_w, page_h)
    data = (ctypes.c_uint8 * len(font.data)).from_buffer_copy(font.data)
    handle = raw.FPDFText_LoadFont(doc, data, len(font.data), raw.FPDF_FONT_TRUETYPE, 1)
    if not handle:
        raise RuntimeError('PDFium could not load the font')
    for (x0, y0), (x1, y1) in spec['lines']:
        path = raw.FPDFPageObj_CreateNewPath(x0, y0)
        raw.FPDFPath_LineTo(path, x1, y1)
        raw.FPDFPath_SetDrawMode(path, 0, 1)
        raw.FPDFPageObj_SetStrokeWidth(path, .5)
        raw.FPDFPageObj_SetStrokeColor(path, 0, 0, 0, 255)
        raw.FPDFPage_InsertObject(page, path)
    truths = []
    for text, x, y, size, rot, kind in spec['texts']:
        obj = raw.FPDFPageObj_CreateTextObj(doc, handle, size)
        buf = ctypes.create_string_buffer((text + '\x00').encode('utf-16-le'))
        raw.FPDFText_SetText(obj, ctypes.cast(buf, ctypes.POINTER(raw.FPDF_WCHAR)))
        width = font.width(text, size)
        # (x, y) is the centre of the label in PDF user space
        if rot == 90:
            bx, by = x + size * .35, y - width / 2
            raw.FPDFPageObj_Transform(obj, 0, 1, -1, 0, bx, by)
            box = (x - size * .45, y - width / 2, x + size * .45, y + width / 2)
        else:
            bx, by = x - width / 2, y - size * .35
            raw.FPDFPageObj_Transform(obj, 1, 0, 0, 1, bx, by)
            box = (x - width / 2, y - size * .45, x + width / 2, y + size * .45)
        raw.FPDFPage_InsertObject(page, obj)
        truths.append({'t': text, 'kind': kind, 'rot': rot, 'size_pt': round(size, 4),
                       'box_pt': [round(box[0], 3), round(page_h - box[3], 3), round(box[2], 3), round(page_h - box[1], 3)]})
    raw.FPDFPage_GenerateContent(page)
    pdf = pypdfium2.PdfDocument(doc)
    pdf.save(str(pdf_path))
    pdf.close()
    Path(truth_path).write_text(json.dumps({'office': spec['office'], 'seed': spec['seed'], 'font': name,
                                            'page_pt': spec['page_pt'], 'labels': truths}, ensure_ascii=False,
                                           indent=1), encoding='utf-8')


def scan(pdf_path, png_path, ppi, noise_seed=None):
    """Render like a scan: grey PNG with its dpi tag; with a seed also blur and grey noise."""
    import cv2
    import pypdfium2
    from PIL import Image
    doc = pypdfium2.PdfDocument(Path(pdf_path).read_bytes())
    gray = np.ascontiguousarray(doc[0].render(scale=ppi / 72, grayscale=True).to_numpy())
    doc.close()
    if noise_seed is not None:
        rng = np.random.default_rng(noise_seed)
        gray = cv2.GaussianBlur(gray, (3, 3), .9).astype(np.float32)
        gray = np.clip(gray + rng.normal(0, 16, gray.shape), 0, 255).astype(np.uint8)
    Image.fromarray(gray).save(str(png_path), dpi=(ppi, ppi))


def truths_px(truth_path, ppi):
    """Truth labels as pdf2dwg.learn truth dicts in page pixels at ppi."""
    data = json.loads(Path(truth_path).read_text(encoding='utf-8'))
    k = ppi / 72
    out = []
    for item in data['labels']:
        x0, y0, x1, y1 = item['box_pt']
        w, h = (x1 - x0) * k, (y1 - y0) * k
        if item['rot'] == 90:
            w, h = h, w
        out.append({'t': item['t'], 'x': (x0 + x1) / 2 * k, 'y': (y0 + y1) / 2 * k, 'h': h, 'w': w, 'kind': item['kind']})
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--office', choices=sorted(VOCAB), required=True)
    parser.add_argument('--seeds', type=int, nargs='+', required=True)
    parser.add_argument('--scan', type=int, nargs='*', default=[], help='also write scan PNGs at these ppi')
    parser.add_argument('--noise', action='store_true', help='scans get seeded blur and noise')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for seed in args.seeds:
        stem = f'{args.office}-{seed}'
        pdf, truth = args.out / f'{stem}.pdf', args.out / f'{stem}.truth.json'
        if pdf.exists():
            raise FileExistsError(f'{pdf} exists; use a new folder')
        write_pdf(drawing(args.office, seed), pdf, truth)
        for ppi in args.scan:
            scan(pdf, args.out / f'{stem}-{ppi}{"n" if args.noise else ""}.png', ppi, seed if args.noise else None)
        print(f'wrote {stem}')


if __name__ == '__main__':
    main()
