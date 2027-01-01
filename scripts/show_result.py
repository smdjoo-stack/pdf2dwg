#!/usr/bin/env python3
"""Pictures of one conversion for checking it by eye: the input page, the DXF, and both on top of each other.

Run inside the converter's runtime:  python scripts/show_result.py result.json --out-dir FOLDER [--page N] [--zoom L T R B]
Writes <name>-input.png, <name>-result.png and, for a scanned page, <name>-overlay.png (red: only in the input,
blue: only in the result, black: in both). --zoom takes fractions of the page (0 0 0.5 0.5 = top left quarter).
Nothing is changed and no window opens."""
import argparse
import json
from pathlib import Path
import sys

import cv2
import ezdxf
from ezdxf import path as dxfpath
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONTS = ('C:/Windows/Fonts/malgun.ttf', '/System/Library/Fonts/AppleSDGothicNeo.ttc',
         '/usr/share/fonts/truetype/nanum/NanumGothic.ttf')
LONG_SIDE = 1600


def input_page(source, number, dpi):
    if source.suffix.lower() == '.pdf':
        import pypdfium2
        return np.array(pypdfium2.PdfDocument(str(source))[number - 1].render(scale=dpi / 72).to_pil().convert('L'))
    return np.array(Image.open(source).convert('L'))


def draw(doc, box, size):
    """Modelspace inside box (x0, y0, x1, y1 in drawing units) as a grey picture of size (w, h)."""
    x0, y0, x1, y1 = box
    sx, sy = size[0] / (x1 - x0), size[1] / (y1 - y0)
    img, texts = np.full((size[1], size[0]), 255, np.uint8), []
    for e in doc.modelspace():
        if e.dxftype() in ('TEXT', 'MTEXT'):
            texts.append(e)
            continue
        try:
            p = dxfpath.make_path(e)
        except TypeError:
            continue
        pts = np.array([[(v.x - x0) * sx, (y1 - v.y) * sy] for v in p.flattening((x1 - x0) / 2000)])
        cv2.polylines(img, [np.round(pts * 16).astype(np.int32)], False, 0, 2, cv2.LINE_AA, 4)
    pic = Image.fromarray(img)
    font = next((f for f in FONTS if Path(f).is_file()), None)
    for e in texts:
        text = e.dxf.text if e.dxftype() == 'TEXT' else e.plain_text()
        height = e.dxf.height if e.dxftype() == 'TEXT' else e.dxf.char_height
        px = max(8, round(height * sy * 1.35))
        face = ImageFont.truetype(font, px) if font else ImageFont.load_default(px)
        tile = Image.new('L', (max(1, round(face.getlength(text))) + 4, round(px * 1.4)), 0)
        ImageDraw.Draw(tile).text((2, 0), text, font=face, fill=255)
        turn = e.dxf.get('rotation', 0)
        if e.dxftype() == 'TEXT':
            align, at, _ = e.get_placement()
            name = align.name
        else:
            at, name = e.dxf.insert, ('TOP', 'MIDDLE', 'BOTTOM')[(e.dxf.attachment_point - 1) // 3] + \
                ('_LEFT', '_CENTER', '_RIGHT')[(e.dxf.attachment_point - 1) % 3]
        # anchor inside the unturned tile, then turned with it about the tile's middle
        ax = tile.width / 2 if name in ('MIDDLE', 'CENTER') or 'CENTER' in name else tile.width if 'RIGHT' in name else 0
        ay = px * (.65 if 'MIDDLE' in name else .3 if 'TOP' in name else 1.05)
        a, dx, dy = np.radians(turn), ax - tile.width / 2, ay - tile.height / 2
        tile = tile.rotate(turn, expand=True)
        x = (at[0] - x0) * sx - (dx * np.cos(a) + dy * np.sin(a)) - tile.width / 2
        y = (y1 - at[1]) * sy - (dy * np.cos(a) - dx * np.sin(a)) - tile.height / 2
        pic.paste(0, (round(x), round(y)), tile)
    return np.array(pic)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('report', type=Path, help='the .json next to the converted .dxf')
    ap.add_argument('--out-dir', type=Path, required=True)
    ap.add_argument('--page', type=int, default=None)
    ap.add_argument('--zoom', type=float, nargs=4, default=(0, 0, 1, 1), metavar=('L', 'T', 'R', 'B'))
    args = ap.parse_args()
    info = json.loads(args.report.read_text(encoding='utf-8'))
    pages = info['pages']
    page = next((p for p in pages if args.page in (None, p['page'])), None)
    source, dxf = Path(info['source']), args.report.with_suffix('.dxf')
    for needed in (source, dxf):
        if not needed.is_file():
            sys.exit(f'not found: {needed}')
    if page is None:
        sys.exit(f'page {args.page} is not in the report')
    doc = ezdxf.readfile(str(dxf))
    scan = page['mode'] == 'raster' and len(pages) == 1
    gray = input_page(source, page['page'], page.get('processing_dpi') or 200)
    h, w = gray.shape
    if scan:        # the drawing keeps the page frame: x = column * mm, y = (rows - row) * mm
        mx, my = page['mm_per_pixel_xy']
        box = (0, 0, w * mx, h * my)
    else:           # a vector page may be turned and scaled, so the picture shows the drawing's own extents
        from ezdxf import bbox
        ext = bbox.extents(doc.modelspace(), fast=True)
        pad = .02 * max(ext.size.x, ext.size.y, 1)
        box = (ext.extmin.x - pad, ext.extmin.y - pad, ext.extmax.x + pad, ext.extmax.y + pad)
    l, t, r, b = args.zoom
    bw, bh = box[2] - box[0], box[3] - box[1]
    box = (box[0] + l * bw, box[3] - b * bh, box[0] + r * bw, box[3] - t * bh)
    gray = gray[round(t * h):round(b * h), round(l * w):round(r * w)]
    k = LONG_SIDE / max(gray.shape)
    gray = cv2.resize(gray, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    k = LONG_SIDE / max(box[2] - box[0], box[3] - box[1])
    size = (gray.shape[1], gray.shape[0]) if scan else (round((box[2] - box[0]) * k), round((box[3] - box[1]) * k))
    result = draw(doc, box, size)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    made = {'input': gray, 'result': result}
    if scan:
        a, c = gray < 128, result < 128
        near = np.ones((7, 7), np.uint8)
        over = np.full((*gray.shape, 3), 255, np.uint8)
        over[a | c] = (0, 0, 0)
        over[a & ~cv2.dilate(c.astype(np.uint8), near).astype(bool)] = (220, 0, 0)
        over[c & ~cv2.dilate(a.astype(np.uint8), near).astype(bool)] = (0, 0, 230)
        made['overlay'] = over
    for name, img in made.items():
        out = args.out_dir / f'{args.report.stem}-{name}.png'
        Image.fromarray(img).save(out)
        print(out)


if __name__ == '__main__':
    main()
