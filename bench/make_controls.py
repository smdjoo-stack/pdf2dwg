#!/usr/bin/env python3
"""Generate empty, image-only, and seeded random DXF controls from a reference."""
import argparse
from pathlib import Path
import subprocess

import ezdxf
import numpy as np
import pypdfium2

from score import segments


def make_controls(reference, pdf, output, with_potrace, raster_dpi=()):
    if output.exists():
        raise FileExistsError('Use a new control directory')
    ref=ezdxf.readfile(reference)
    if ref.units != 4:
        raise ValueError('Reference DXF must use millimetres')
    geometry=segments(ref)
    if not len(geometry):
        raise ValueError('Reference contains no eligible geometry')
    lo=geometry.reshape(-1,2).min(axis=0)
    hi=geometry.reshape(-1,2).max(axis=0)
    output.mkdir(parents=True)
    ezdxf.new('R2010',units=4).saveas(output/'empty.dxf')
    doc=pypdfium2.PdfDocument(Path(pdf).read_bytes())
    im=doc[0].render(scale=124/72,grayscale=True).to_pil().convert('L')
    doc.close()
    im.save(output/'control-image.png')
    doc=ezdxf.new('R2010',units=4)
    definition=doc.add_image_def('control-image.png',im.size)
    doc.modelspace().add_image(definition,insert=tuple(lo),size_in_units=tuple(np.maximum(hi-lo,1)))
    doc.saveas(output/'image-only.dxf')
    rng=np.random.default_rng(4)
    random_doc=ezdxf.new('R2010',units=4)
    for a in rng.uniform(lo,hi,(150,2)):
        b=a+rng.uniform(-650,650,2)
        random_doc.modelspace().add_line(a,b)
    random_doc.saveas(output/'random.dxf')
    # Synthetic raster inputs: the same sheet rendered at fixed resolutions, with the resolution in the PNG tag,
    # so that the converter processes each at that dpi (used by the Windows/macOS parity check).
    for dpi in raster_dpi:
        doc=pypdfium2.PdfDocument(Path(pdf).read_bytes())
        doc[0].render(scale=dpi/72,grayscale=True).to_pil().convert('L').save(output/f'raster-{dpi}.png',dpi=(dpi,dpi))
        doc.close()
    if with_potrace:
        bitmap=output/'threshold.pbm'
        im.point(lambda x:255 if x>=145 else 0,mode='1').save(bitmap)
        subprocess.run(['potrace','-b','dxf','-r','124','-o',str(output/'potrace.dxf'),str(bitmap)],check=True)
    print(f'Wrote control DXFs to {output}')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference',type=Path)
    parser.add_argument('pdf',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--potrace',action='store_true',help='Also run the external Potrace DXF baseline')
    parser.add_argument('--raster-dpi',type=int,nargs='*',default=[],help='Also write raster-<dpi>.png renderings of the PDF')
    args=parser.parse_args()
    make_controls(args.reference,args.pdf,args.output,args.potrace,args.raster_dpi)
