#!/usr/bin/env python3
"""Create a fictional floor plan and a clean, image-only PDF of the same design."""
# Needs only ezdxf, numpy and pypdfium2 (all in the default runtime; no AGPL package). The PDF files are
# written directly; PDFium renders the vector sheet that becomes the image-only PDF.

import argparse
import math
from pathlib import Path
import zlib

import ezdxf
import numpy as np
import pypdfium2

PAGE_MM = (250, 200)
SCALE = 50
DPI = 300
PT_PER_MM = 72 / 25.4
# Advance widths of the standard Helvetica font (1/1000 em) for the characters used in the labels.
HELVETICA_WIDTHS = {**dict.fromkeys('0123456789', 556), 'A': 667, 'B': 667, 'C': 722, 'D': 722, 'E': 667,
                    'F': 611, 'I': 278, 'L': 556, 'O': 778, 'R': 722, 'S': 667, 'T': 611, 'U': 722, 'Y': 667}


def num(value):
    return f'{value:.5f}'.rstrip('0').rstrip('.')


def write_pdf(path, width, height, content, resources, extra=()):
    """Write a one-page PDF. extra: (dictionary, stream bytes) objects numbered from 5 upwards."""
    objects = [b'<< /Type /Catalog /Pages 2 0 R >>',
               b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
               f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {num(width)} {num(height)}] '
               f'/Resources {resources} /Contents 4 0 R >>'.encode()]
    for dictionary, stream in [('<< /Filter /FlateDecode', zlib.compress(content, 9)), *extra]:
        objects.append(f'{dictionary} /Length {len(stream)} >>\nstream\n'.encode() + stream + b'\nendstream')
    out = bytearray(b'%PDF-1.7\n%\xe2\xe3\xcf\xd3\n')
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f'{number} 0 obj\n'.encode() + body + b'\nendobj\n'
    xref = len(out)
    out += f'xref\n0 {len(objects) + 1}\n0000000000 65535 f \n'.encode()
    out += b''.join(f'{offset:010d} 00000 n \n'.encode() for offset in offsets)
    out += f'trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode()
    Path(path).write_bytes(bytes(out))


def build(out_dir, vector_pdf=None):
    out_dir.mkdir(parents=True, exist_ok=True)
    reference = out_dir / 'reference.dxf'
    raster = out_dir / 'plan.pdf'
    if reference.exists() or raster.exists():
        raise FileExistsError('Use a new output directory to generate the two demo files')

    ezdxf.options.write_fixed_meta_data_for_testing = True
    cad = ezdxf.new('R2010', units=4)
    model = cad.modelspace()
    for name in ('WALL', 'DOOR', 'DIM', 'ROOM_LABEL'):
        cad.layers.new(name)
    page_w, page_h = PAGE_MM[0]*PT_PER_MM, PAGE_MM[1]*PT_PER_MM
    ops = []
    factor = PT_PER_MM / SCALE

    def page_pt(xy):
        # PDF user space: origin bottom left, y upwards.
        return 26*PT_PER_MM + xy[0]*factor, 23*PT_PER_MM + xy[1]*factor

    def line(a, b, weight=.23):
        (x0, y0), (x1, y1) = page_pt(a), page_pt(b)
        ops.append(f'q {num(x0)} {num(y0)} m {num(x1)} {num(y1)} l {num(weight*PT_PER_MM)} w 0 G S Q')

    def label(center, value, height):
        x, y = page_pt(center)
        size = height*factor
        width = sum(HELVETICA_WIDTHS[c] for c in value) * size / 1000
        ops.append(f'q BT 0 g 1 0 0 1 {num(x-width/2)} {num(y-size*.33)} Tm /F1 {num(size)} Tf '
                   f'<{value.encode("ascii").hex()}> Tj ET Q')

    walls = [
        [(0,0),(9600,0),(9600,7200),(0,7200),(0,0)],
        [(180,180),(9420,180),(9420,7020),(180,7020),(180,180)],
        [(4450,180),(4450,2980),(4630,2980),(4630,180)],
        [(4450,3880),(4450,7020),(4630,7020),(4630,3880),(4450,3880)],
        [(4630,3300),(5900,3300),(5900,3480),(4630,3480)],
        [(6800,3300),(9420,3300),(9420,3480),(6800,3480),(6800,3300)],
    ]
    for wall in walls:
        model.add_lwpolyline(wall,dxfattribs={'layer':'WALL'})
        for a,b in zip(wall,wall[1:]):
            line(a,b)

    door = cad.blocks.new('SYNTHETIC_SWING_900')
    door.add_line((0,0),(900,0))
    door.add_arc((0,0),900,0,90)
    for hinge,angle in [((4450,2980),0),((5900,3300),0)]:
        model.add_blockref(door.name,hinge,dxfattribs={'layer':'DOOR','rotation':angle})
        a = math.radians(angle)
        line(hinge,(hinge[0]+900*math.cos(a),hinge[1]+900*math.sin(a)),.18)
        arc = [(hinge[0]+900*math.cos(a+t*math.pi/48),
                hinge[1]+900*math.sin(a+t*math.pi/48)) for t in range(25)]
        for p,q in zip(arc,arc[1:]):
            line(p,q,.18)

    for center,value in [((2200,4930),'STUDIO'),((7050,5050),'LIBRARY'),((7000,1650),'OFFICE')]:
        room = model.add_text(value,dxfattribs={'layer':'ROOM_LABEL','height':250})
        room.set_placement(center,align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
        label(center,value,250)

    for a,b,at,rotation in [
        ((0,0),(9600,0),(0,-580),0), ((0,7200),(9600,7200),(0,7770),0),
        ((9600,0),(9600,7200),(10180,0),90), ((0,180),(0,7020),(-580,180),90),
    ]:
        dim = model.add_linear_dim(base=at,p1=a,p2=b,angle=rotation,dimstyle='Standard',
                override={'dimtxt':180,'dimasz':100,'dimexo':55,'dimexe':115},
                dxfattribs={'layer':'DIM'})
        dim.render()
        if rotation == 0:
            legs = (a[0],at[1]),(b[0],at[1])
            line(a,(legs[0][0],at[1]+(-100 if at[1]<a[1] else 100)),.16)
            line(b,(legs[1][0],at[1]+(-100 if at[1]<b[1] else 100)),.16)
            text_at = ((a[0]+b[0])/2,at[1]+235)
        else:
            legs = (at[0],a[1]),(at[0],b[1])
            line(a,(at[0]+(-100 if at[0]<a[0] else 100),a[1]),.16)
            line(b,(at[0]+(-100 if at[0]<b[0] else 100),b[1]),.16)
            text_at = (at[0]+260,(a[1]+b[1])/2)
        line(*legs,.16)
        for x,y in legs:
            line((x-65,y-65),(x+65,y+65),.19)
        label(text_at,str(round(math.dist(a,b))),205)

    font = '<< /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >> >> >>'
    # The vector sheet is kept only with --vector-pdf (for testing the converter's vector path).
    vector = Path(vector_pdf) if vector_pdf else out_dir / '.vector-sheet.pdf'
    vector.parent.mkdir(parents=True, exist_ok=True)
    write_pdf(vector, page_w, page_h, '\n'.join(ops).encode(), font)
    try:
        sheet = pypdfium2.PdfDocument(vector.read_bytes())
        pixels = np.ascontiguousarray(sheet[0].render(scale=DPI/72, grayscale=True).to_numpy())
        sheet.close()
    finally:
        if not vector_pdf:
            vector.unlink(missing_ok=True)
    # Image-only PDF: the 300 dpi grey rendering as one Flate image (PNG "Up" predictor) filling the page.
    rows, cols = pixels.shape
    up = np.diff(pixels, axis=0, prepend=np.zeros((1, cols), np.uint8)).astype(np.uint8)
    data = zlib.compress(np.hstack([np.full((rows, 1), 2, np.uint8), up]).tobytes(), 9)
    image = (f'<< /Type /XObject /Subtype /Image /Width {cols} /Height {rows} /ColorSpace /DeviceGray '
             f'/BitsPerComponent 8 /Filter /FlateDecode /DecodeParms << /Predictor 15 /Colors 1 '
             f'/BitsPerComponent 8 /Columns {cols} >>', data)
    write_pdf(raster, page_w, page_h, f'q {num(page_w)} 0 0 {num(page_h)} 0 0 cm /Im0 Do Q'.encode(),
              '<< /XObject << /Im0 5 0 R >> >>', [image])
    cad.saveas(reference)
    print(f'Generated {raster} and {reference}')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out_dir',type=Path)
    parser.add_argument('--vector-pdf',type=Path,help='Also write the drawing as a vector PDF (1:50) to this path')
    args=parser.parse_args()
    build(args.out_dir, args.vector_pdf)
