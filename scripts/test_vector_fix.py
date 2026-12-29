"""Tests of the vector-page steps: scale from the dimensions, upright turn, joining of text pieces.
Run inside the converter's runtime: python scripts/test_vector_fix.py (exit 0 = pass). Every drawing is generated here."""
import contextlib
import ctypes
import io
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'learn')]
import make_office  # noqa: E402
import pdf2dwg as P  # noqa: E402

TMP = tempfile.TemporaryDirectory(prefix='벡터 시험 ')
WORK = Path(TMP.name)
PT = 72 / 25.4
CHARS = ''.join(sorted(set('방침실거주이상도로층평면지축척구배 0123456789-+:/=.,()#ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz')))
OFF = ('--no-auto-scale', '--no-upright', '--no-join-text')
NUMBER = [0]


class Sheet:
    """A vector page: lines and texts in paper mm (y upwards), written with PDFium."""

    def __init__(self, wide=297, high=210, scale=100):
        self.wide, self.high, self.scale = wide, high, scale
        self.lines, self.texts = [], []

    def line(self, x0, y0, x1, y1):
        self.lines.append((x0, y0, x1, y1))

    def box(self, x0, y0, x1, y1):
        for a in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)):
            self.line(*a)

    def text(self, value, x, y, size=3.5, rot=0):
        """Baseline start at x, y; size is the font size in mm. Returns the width in mm."""
        self.texts.append((value, x, y, size, rot))
        return font().width(value, size)

    def dim(self, x, y, value, scale=None, vertical=False, inline=False, mark='tick'):
        """A dimension of `value` model mm with extension lines and ticks, from x, y to the right (or upwards)."""
        length = value / (scale or self.scale)
        put = (lambda a, b: (x - b, y + a)) if vertical else (lambda a, b: (x + a, y + b))
        def seg(a, b, c, d):
            self.line(*put(a, b), *put(c, d))
        label = f'{value}'
        wide = font().width(label, 3.5)
        if inline:
            seg(0, 0, (length - wide) / 2 - .5, 0); seg((length + wide) / 2 + .5, 0, length, 0)
        else:
            seg(0, 0, length, 0)
        for a in (0, length):
            seg(a, -6, a, 1.5)
            if mark == 'tick':
                seg(a - .8, -.8, a + .8, .8)
            elif mark in ('dot', 'small dot'):        # a filled dot, plotted as many short lines
                r = .8 if mark == 'dot' else .3
                ring = [(a + r * math.cos(k * math.pi / 12), r * math.sin(k * math.pi / 12)) for k in range(25)]
                for p, q in zip(ring, ring[1:]):
                    seg(*p, *q)
            else:
                tip = 2.5 if a == 0 else -2.5
                seg(a, 0, a + tip, .4); seg(a + tip, .4, a + tip, -.4); seg(a + tip, -.4, a, 0)
        self.text(label, *put((length - wide) / 2, -1.2 if inline else .8), 3.5, 90 if vertical else 0)
        return length

    def turned(self, angle):
        """The same sheet turned counter-clockwise by 90, 180 or 270 degrees, as if printed sideways."""
        move = {90: lambda x, y: (self.high - y, x), 180: lambda x, y: (self.wide - x, self.high - y),
                270: lambda x, y: (y, self.wide - x)}[angle]
        out = Sheet(*((self.wide, self.high) if angle == 180 else (self.high, self.wide)), self.scale)
        out.lines = [(*move(a, b), *move(c, d)) for a, b, c, d in self.lines]
        out.texts = [(t, *move(x, y), size, (rot + angle) % 360) for t, x, y, size, rot in self.texts]
        return out

    def save(self):
        import pypdfium2
        import pypdfium2.raw as raw
        NUMBER[0] += 1
        path = WORK / f'도면-{NUMBER[0]}.pdf'
        doc = raw.FPDF_CreateNewDocument()
        page = raw.FPDFPage_New(doc, 0, self.wide * PT, self.high * PT)
        data = (ctypes.c_uint8 * len(font().data)).from_buffer_copy(font().data)
        handle = raw.FPDFText_LoadFont(doc, data, len(font().data), raw.FPDF_FONT_TRUETYPE, 1)
        for x0, y0, x1, y1 in self.lines:
            obj = raw.FPDFPageObj_CreateNewPath(x0 * PT, y0 * PT)
            raw.FPDFPath_LineTo(obj, x1 * PT, y1 * PT)
            raw.FPDFPath_SetDrawMode(obj, 0, 1)
            raw.FPDFPageObj_SetStrokeWidth(obj, .4)
            raw.FPDFPage_InsertObject(page, obj)
        for value, x, y, size, rot in self.texts:
            obj = raw.FPDFPageObj_CreateTextObj(doc, handle, size * PT)
            buf = ctypes.create_string_buffer((value + '\x00').encode('utf-16-le'))
            raw.FPDFText_SetText(obj, ctypes.cast(buf, ctypes.POINTER(raw.FPDF_WCHAR)))
            c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
            raw.FPDFPageObj_Transform(obj, c, s, -s, c, x * PT, y * PT)
            raw.FPDFPage_InsertObject(page, obj)
        raw.FPDFPage_GenerateContent(page)
        pdf = pypdfium2.PdfDocument(doc)
        pdf.save(str(path))
        pdf.close()
        return path


FONT = []


def font():
    if not FONT:
        name = next(n for n in make_office.FONT_PLACES if make_office.font_file(n))
        FONT.append(make_office.Font(name, CHARS))
    return FONT[0]


def convert(sheet, *options):
    """(report page, warnings, modelspace, exit code) of one conversion, run in this process."""
    import ezdxf
    pdf = sheet if isinstance(sheet, Path) else sheet.save()
    NUMBER[0] += 1
    out = WORK / f'결과-{NUMBER[0]}'
    argv = ['pdf2dwg', str(pdf), '--out-dir', str(out), '--stem', 'r', '--dwg-engine', 'none', '--mode', 'vector', *options]
    with mock.patch.object(sys, 'argv', argv), contextlib.redirect_stdout(io.StringIO()), \
            contextlib.redirect_stderr(io.StringIO()):
        code = P.main()
    report = json.loads((out / 'r.json').read_text(encoding='utf-8'))
    return report['pages'][0], report['warnings'], ezdxf.readfile(out / 'r.dxf').modelspace(), code


def texts(msp):
    return sorted(e.dxf.text for e in msp.query('TEXT'))


def lengths(msp):
    return [e.dxf.start.distance(e.dxf.end) for e in msp.query('LINE')]


def plan(scale=100, mark='tick', **size):
    """A small plan with a chain of dimensions, a total and one vertical dimension."""
    s = Sheet(scale=scale, **size)
    x = 40
    for value in (4200, 2400, 3600):
        x += s.dim(x, 60, value, mark=mark)
    s.dim(40, 50, 10200, mark=mark)
    s.dim(30, 70, 6000, vertical=True, mark=mark)
    s.box(40, 70, 40 + 10200 / scale, 70 + 6000 / scale)
    s.text('침실', 50, 90)
    s.text('거실', 80, 90)
    return s


class Scale(unittest.TestCase):
    def test_measured_from_the_dimensions(self):
        for scale in (50, 100, 150):
            page, warnings, msp, code = convert(plan(scale))
            self.assertEqual((code, warnings), (0, []))
            self.assertEqual((page['scale_source'], page['scale_ratio'], page['scale_standard']), ('dimensions', scale, scale))
            self.assertEqual(sorted(d['value'] for d in page['scale_dimensions']), [2400, 3600, 4200, 6000, 10200])
            self.assertTrue(any(abs(n - 10200) < 1 for n in lengths(msp)))

    def test_dots_and_arrows_at_the_line_ends(self):
        for mark in ('dot', 'small dot', 'arrow'):
            page = convert(plan(150, mark))[0]
            self.assertEqual((page['scale_source'], page['scale_ratio'], len(page['scale_dimensions'])), ('dimensions', 150, 5))
            self.assertAlmostEqual(page['scale_measured'], 150, delta=.05)

    def test_number_inside_the_line_and_on_a_rotated_page(self):
        s = Sheet()
        s.dim(40, 60, 4200, inline=True)
        s.dim(100, 60, 3000, inline=True)
        self.assertEqual(convert(s)[0]['scale_ratio'], 100)
        import pypdfium2
        path = plan().save()
        with contextlib.closing(pypdfium2.PdfDocument(path.read_bytes())) as doc:
            doc[0].set_rotation(90)
            turned = path.with_name('회전.pdf')
            doc.save(str(turned))
        page, _, msp, _ = convert(turned)
        self.assertEqual((page['scale_ratio'], page['turned_degrees']), (100, 90))
        self.assertTrue(all(abs(e.dxf.rotation) < .1 for e in msp.query('TEXT') if e.dxf.text == '침실'))

    def test_horizontal_numbers_beside_vertical_lines(self):
        s = Sheet()
        s.dim(40, 40, 9600)
        for x, value in ((30, 7200), (150, 6800)):
            s.dim(x, 60, value, vertical=True)
            s.texts.pop()
            s.text(str(value), x + 1.5, 60 + value / 200 - 1.2)
        page = convert(s)[0]
        self.assertEqual((page['scale_source'], page['scale_ratio'], len(page['scale_dimensions'])), ('dimensions', 100, 3))

    def test_equal_chain_takes_the_nearest_ends(self):
        s = Sheet(scale=150)
        x = 30
        for _ in range(6):
            x += s.dim(x, 60, 4200)
        s.dim(30, 50, 25200)
        page = convert(s)[0]
        self.assertEqual((page['scale_source'], page['scale_ratio']), ('dimensions', 150))

    def test_no_dimensions_keeps_paper_size_with_a_warning(self):
        s = Sheet()
        s.box(40, 40, 140, 100)
        s.text('거실', 60, 60)
        s.text('축척 1/150', 200, 20)
        page, warnings, msp, code = convert(s)
        self.assertEqual((code, page['scale_source'], page['scale_ratio'], page['scale_reason']), (0, 'paper', 1, 'no_dimensions'))
        self.assertEqual(page['scale_printed'], [150])
        self.assertEqual(len(warnings), 1)
        self.assertIn('1:150', warnings[0])
        self.assertTrue(any(abs(n - 100) < .01 for n in lengths(msp)))

    def test_one_dimension_or_equal_boxes_are_not_enough(self):
        s = Sheet()
        s.dim(40, 60, 4200)
        self.assertEqual(convert(s)[0]['scale_reason'], 'no_dimensions')
        s = Sheet()
        for k, room in enumerate(('1201', '1202', '1203')):      # room numbers in equal boxes
            s.box(40 + 24 * k, 40, 64 + 24 * k, 46)
            s.text(room, 52 + 24 * k - font().width(room, 3.5) / 2, 41.5)
        self.assertEqual(convert(s)[0]['scale_source'], 'paper')

    def test_two_scales_on_one_sheet_keep_paper_size(self):
        s = plan(100)
        for k, value in enumerate((900, 1200, 1500)):
            s.dim(170, 60 + 20 * k, value, scale=20)
        page, warnings, _, code = convert(s)
        self.assertEqual((code, page['scale_source'], page['scale_reason']), (0, 'paper', 'dimensions_disagree'))
        self.assertEqual(len(warnings), 1)

    def test_two_agree_by_chance_among_others(self):
        s = Sheet()                                               # numbers that do not fit their lines, two fit 1:100
        for k, (length, value) in enumerate(((42, 4200), (30, 3000), (36, 6111), (24, 1717), (50, 7307))):
            s.dim(40, 40 + 15 * k, value, scale=value / length)
        page, warnings, _, _ = convert(s)
        self.assertEqual((page['scale_source'], page['scale_reason'], len(warnings)), ('paper', 'dimensions_disagree', 1))

    def test_printed_scale_only_checks(self):
        s = plan(150)                                             # printed on A3, the title block names both sheets
        s.text('A1', 200, 30); s.text('1/75', 210, 30)
        s.text('A3', 200, 24); s.text('1/150', 210, 24)
        page, warnings, _, _ = convert(s)
        self.assertEqual((page['scale_source'], page['scale_ratio'], page['scale_printed']), ('dimensions', 150, [75, 150]))
        self.assertEqual(warnings, [])
        s = plan(100)
        s.text('SCALE 1/50', 200, 24)
        page, warnings, _, _ = convert(s)
        self.assertEqual((page['scale_source'], page['scale_reason']), ('paper', 'printed_disagrees'))
        self.assertIn('1:50', warnings[0])
        s = plan(100)
        s.text('구배 1/50', 200, 24)                              # a slope is no scale
        self.assertEqual(convert(s)[0]['scale_ratio'], 100)

    def test_unusual_and_slightly_shrunk_prints(self):
        page = convert(plan(137))[0]
        self.assertEqual((page['scale_source'], page['scale_reason']), ('paper', 'not_standard'))
        page, warnings, msp, _ = convert(plan(150 / .994))        # a 1:150 drawing printed at 99.4 %
        self.assertEqual((page['scale_source'], page['scale_standard'], warnings), ('dimensions', 150, []))
        self.assertAlmostEqual(page['scale_ratio'], 150 / .994, delta=.02)
        self.assertAlmostEqual(page['scale_measured'], page['scale_ratio'], delta=.001)
        self.assertAlmostEqual(page['scale_print_percent'], -.6, delta=.02)
        self.assertTrue(any(abs(n - 10200) < 2 for n in lengths(msp)))
        page = convert(plan(100.05))[0]                           # only rounded: the exact scale
        self.assertEqual((page['scale_ratio'], 'scale_print_percent' in page), (100, False))
        s = Sheet(scale=100.6)                                    # two dimensions are not enough to follow the print
        s.dim(40, 60, 4200)
        s.dim(100, 60, 3000)
        self.assertEqual(convert(s)[0]['scale_ratio'], 100)

    def test_user_scale_wins(self):
        page, warnings, _, _ = convert(plan(100), '--paper-scale', '50')
        self.assertEqual((page['scale_source'], page['scale_ratio'], warnings), ('user', 50, []))


class Upright(unittest.TestCase):
    def test_sideways_drawings_are_turned(self):
        flat = convert(plan(), '--no-upright')[2]
        want = sorted((round(e.dxf.insert.x), round(e.dxf.insert.y), e.dxf.text) for e in flat.query('TEXT'))
        for angle in (90, 180, 270):
            page, _, msp, _ = convert(plan().turned(angle))
            self.assertEqual((page['turned_degrees'], page['scale_ratio']), (360 - angle, 100))
            self.assertEqual(sorted((round(e.dxf.insert.x), round(e.dxf.insert.y), e.dxf.text) for e in msp.query('TEXT')), want)
            for e in msp.query('TEXT'):
                self.assertAlmostEqual(e.dxf.rotation, 90 if e.dxf.text == '6000' else 0, delta=.05)

    def test_some_vertical_labels_do_not_turn_it(self):
        s = Sheet()
        for k in range(7):
            s.text('ABCD', 40, 40 + 10 * k)
        for k in range(3):
            s.text('ABCD', 100 + 10 * k, 40, rot=90)
        page, _, msp, _ = convert(s)
        self.assertEqual((page['turned_degrees'], page['sideways_text_share']), (0, .3))
        self.assertEqual(sum(abs(e.dxf.rotation - 90) < .1 for e in msp.query('TEXT')), 3)

    def test_upright_portrait_page_stays(self):
        page, _, msp, _ = convert(plan(wide=210, high=297))
        self.assertEqual(page['turned_degrees'], 0)
        self.assertTrue(any(abs(n - 10200) < 1 for n in lengths(msp)))

    def test_text_both_ways_stays(self):
        s = Sheet()
        s.text('ABCDEFGH', 60, 40, rot=90)
        s.text('ABCDEFGH', 80, 90, rot=270)
        self.assertEqual(convert(s)[0]['turned_degrees'], 0)


class Join(unittest.TestCase):
    def pieces(self, *parts, gap=0., size=3.5, rot=0, extra=None):
        s = Sheet()
        x, y = 60, 60
        c, d = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        for part in parts:
            step = s.text(part, x, y, size, rot) + gap
            x, y = x + step * c, y + step * d
        if extra:
            extra(s)
        return texts(convert(s, '--no-upright')[2])

    def test_pieces_become_one_text(self):
        for rot in (0, 90, 180, 270, 20):
            self.assertEqual(self.pieces('방', '-1', rot=rot), ['방-1'], rot)
            self.assertEqual(self.pieces('12M ', ' ', '구배도로', rot=rot), ['12M 구배도로'], rot)
        self.assertEqual(self.pieces('주거', '2', '층 도면'), ['주거2층 도면'])
        self.assertEqual(self.pieces('12', ',500'), ['12,500'])
        self.assertEqual(self.pieces('거실', 'ABC', gap=.3 * .72 * 3.5), ['거실 ABC'])

    def test_what_stays_apart(self):
        self.assertEqual(self.pieces('거실', '침실', gap=.6 * .72 * 3.5), ['거실', '침실'])
        self.assertEqual(self.pieces('4200', '2400', gap=.2), ['2400', '4200'])
        s = Sheet()
        w = s.text('거실', 60, 60)
        s.text('침실', 60 + w, 60 + .3 * 3.5)                     # another baseline
        w = s.text('거실', 60, 80)
        s.text('침실', 60 + w, 80, 4.5)                           # another size
        w = s.text('거실', 60, 100)
        s.text('침실', 60 + w, 100, rot=5)                        # another angle
        self.assertEqual(texts(convert(s)[2]), ['거실'] * 3 + ['침실'] * 3)

    def test_neighbouring_table_cells(self):
        s = Sheet()
        w = s.text('A1', 60.2, 60)
        s.line(60.5 + w, 58, 60.5 + w, 65)
        s.text('B2', 60.8 + w, 60)
        self.assertEqual(texts(convert(s)[2]), ['A1', 'B2'])
        s.lines.clear()                                           # the same texts without the cell border
        self.assertEqual(texts(convert(s)[2]), ['A1 B2'])

    def test_report_lists_every_joined_text(self):
        s = Sheet()
        w = s.text('방', 60, 60)
        s.text('-1', 60 + w, 60)
        s.text('거실', 60, 90)
        page = convert(s)[0]
        self.assertEqual((page['text_pieces'], page['texts'], page['joined_texts']),
                         (3, 2, [{'text': '방-1', 'parts': ['방', '-1']}]))


class Switches(unittest.TestCase):
    def test_all_off_is_the_plain_page(self):
        s = plan().turned(90)
        w = s.text('방', 60, 60)
        s.text('-1', 60 + w, 60)
        page, warnings, msp, _ = convert(s, *OFF)
        self.assertEqual(set(page) & {'scale_source', 'scale_ratio', 'turned_degrees', 'joined_texts'}, set())
        self.assertEqual((warnings, page['mm_per_pdf_point']), ([], P.POINT_MM))
        self.assertIn('방', texts(msp))
        self.assertEqual(len(msp), len(s.lines) + len(s.texts))

    def test_each_switch_alone(self):
        s = plan().turned(90)
        w = s.text('방', 60, 60)
        s.text('-1', 60 + w, 60)
        for off in OFF:
            page, _, msp, _ = convert(s, off)
            self.assertEqual('scale_source' in page, off != '--no-auto-scale')
            self.assertEqual('turned_degrees' in page, off != '--no-upright')
            self.assertEqual('joined_texts' in page, off != '--no-join-text')
            self.assertEqual('방-1' in texts(msp), off != '--no-join-text')


if __name__ == '__main__':
    unittest.main(verbosity=2)
