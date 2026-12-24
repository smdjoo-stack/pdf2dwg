#!/usr/bin/env python3
"""Create a fictional floor plan and a clean, image-only PDF of the same design."""

import argparse
from io import BytesIO
import math
from pathlib import Path

import ezdxf
from PIL import Image
import pymupdf

PAGE_MM = (250, 200)
SCALE = 50
DPI = 300
PT_PER_MM = 72 / 25.4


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
    with pymupdf.open() as plot:
        page = plot.new_page(width=PAGE_MM[0]*PT_PER_MM, height=PAGE_MM[1]*PT_PER_MM)
        factor = PT_PER_MM / SCALE

        def page_pt(xy):
            return pymupdf.Point(26*PT_PER_MM + xy[0]*factor, page.rect.height-23*PT_PER_MM-xy[1]*factor)

        def line(a, b, weight=.23):
            page.draw_line(page_pt(a),page_pt(b),width=weight*PT_PER_MM)

        def label(center, value, height):
            p = page_pt(center)
            size = height*factor
            width = pymupdf.get_text_length(value,fontname='helv',fontsize=size)
            page.insert_text((p.x-width/2,p.y+size*.33),value,fontsize=size,fontname='helv')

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

        if vector_pdf:
            # Optional vector version of the same sheet, for testing the converter's vector path.
            plot.save(vector_pdf,deflate=True)
        pixmap = page.get_pixmap(dpi=DPI,colorspace=pymupdf.csGRAY,alpha=False)
        image = Image.frombytes('L',(pixmap.width,pixmap.height),pixmap.samples)
        png = BytesIO()
        image.save(png,format='PNG')
        with pymupdf.open() as output:
            raster_page = output.new_page(width=page.rect.width,height=page.rect.height)
            raster_page.insert_image(raster_page.rect,stream=png.getvalue(),keep_proportion=False)
            output.save(raster,deflate=True)
    cad.saveas(reference)
    print(f'Generated {raster} and {reference}')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out_dir',type=Path)
    parser.add_argument('--vector-pdf',type=Path,help='Also write the drawing as a vector PDF (1:50) to this path')
    args=parser.parse_args()
    build(args.out_dir, args.vector_pdf)
