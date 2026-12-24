#!/usr/bin/env python3
"""Score editable DXF geometry and text against a user-supplied reference."""
import argparse
import json
import math
from pathlib import Path
import re
import subprocess
import unicodedata

import cv2
import ezdxf
from ezdxf import path
import numpy as np
from scipy.optimize import linear_sum_assignment, minimize
from scipy.spatial import cKDTree
from scipy.spatial.distance import cdist


CURVES = {'LINE','ARC','CIRCLE','ELLIPSE','LWPOLYLINE','POLYLINE','SPLINE'}
ANGLE = math.radians(15)
STEP = 20.0


def norm(value):
    return ''.join(c.lower() for c in unicodedata.normalize('NFKC', value) if c.isalnum())


def numeric(value):
    clean = re.sub(r'[,\s]', '', str(value))
    return float(clean) if re.fullmatch(r'\d+(?:\.\d+)?', clean) else None


def entities(source, inherited='0'):
    for entity in source:
        layer = entity.dxf.get('layer', '0').upper()
        if layer == '0':
            layer = inherited
        if entity.dxftype() == 'INSERT':
            yield from entities(entity.virtual_entities(), layer)
        else:
            yield entity, layer


def segments(doc, layers=None):
    rows = []
    for entity, layer in entities(doc.modelspace()):
        kind = entity.dxftype()
        if kind not in CURVES or (layers and layer not in layers):
            continue
        if kind == 'LINE':
            vertices = [tuple(entity.dxf.start)[:2], tuple(entity.dxf.end)[:2]]
        else:
            vertices = [tuple(v)[:2] for v in path.make_path(entity).flattening(4, segments=4)]
        for a, b in zip(vertices, vertices[1:]):
            if math.dist(a, b) > 1e-7:
                rows.append([a,b])
    return np.array(rows, dtype=float).reshape(-1,2,2)


def clip(lines, limit):
    if not len(lines):
        return lines
    start = lines[:,0].copy()
    delta = lines[:,1] - start
    low = np.zeros(len(lines))
    high = np.ones(len(lines))
    valid = np.ones(len(lines),bool)
    for axis in (0,1):
        changing = np.abs(delta[:,axis]) > 1e-12
        valid &= changing | (np.abs(start[:,axis]) <= limit[axis])
        d = np.where(changing, delta[:,axis], 1.)
        ta = (-limit[axis]-start[:,axis])/d
        tb = (limit[axis]-start[:,axis])/d
        low = np.maximum(low,np.where(changing,np.minimum(ta,tb),0.))
        high = np.minimum(high,np.where(changing,np.maximum(ta,tb),1.))
    valid &= high > low
    return np.stack((start+low[:,None]*delta,start+high[:,None]*delta),axis=1)[valid]


def sample(lines, step=STEP):
    starts = lines[:,0]
    delta = lines[:,1]-starts
    lens = np.linalg.norm(delta,axis=1)
    counts = np.maximum(1,np.ceil(lens/step).astype(int))
    ids = np.repeat(np.arange(len(lens)),counts)
    order = np.arange(len(ids))-np.repeat(np.cumsum(counts)-counts,counts)
    pts = starts[ids]+delta[ids]*((order+.5)/counts[ids])[:,None]
    angles = np.arctan2(delta[:,1],delta[:,0])[ids] % np.pi
    return pts, angles, lens[ids]/counts[ids]


def rotation(angle):
    co,si = np.cos(angle),np.sin(angle)
    return np.array([[co, -si],[si,co]])


def direction_trees(pts, ang):
    return [cKDTree(pts[np.abs((ang-k*np.pi/18+np.pi/2)%np.pi-np.pi/2)<=ANGLE])
            for k in range(18)]


def distances(pts, ang, trees):
    slots = np.rint(ang*18/np.pi).astype(int)%18
    out = np.full(len(pts),np.inf)
    for i,tree in enumerate(trees):
        sub = slots==i
        if sub.any() and tree.n:
            out[sub] = tree.query(pts[sub])[0]
    return out


def paint(lines, shape, factor, origin):
    im = np.zeros(shape,np.uint8)
    coords = np.rint((lines-origin)*factor).astype(np.int32)
    for a,b in coords:
        cv2.line(im,tuple(a),tuple(b),255,1,cv2.LINE_8)
    return im


def align(pred, target, limit):
    if len(pred)==len(target) and np.array_equal(pred,target):
        return np.zeros(2),1.,0.,np.zeros(2)
    broad = pred.reshape(-1,2)
    lo,hi = broad.min(axis=0),broad.max(axis=0)
    span = hi-lo
    pixel = max(span)/360
    if pixel<=0:
        return np.zeros(2),1.,0.,np.zeros(2)
    w,h = (np.ceil(span/pixel)+7).astype(int)
    lo = lo - 3*pixel
    canvas = cv2.GaussianBlur(paint(pred,(h,w),1/pixel,lo),(0,0),1.05)
    long = np.linalg.norm(target[:,1]-target[:,0],axis=1)>90
    use = target[long] if long.any() else target
    candidates = []
    for fraction in np.linspace(.32,.98,19):
        width = int(w*fraction)
        tscale = width/(2*limit[0])
        height = int(2*limit[1]*tscale)
        if height>h or width<20:
            continue
        mask = paint(use,(height,width),tscale,-limit)
        sim = cv2.matchTemplate(canvas, mask, cv2.TM_CCORR_NORMED)
        _, value, _, xy = cv2.minMaxLoc(sim)
        raw_center = lo + (np.array(xy)+np.array([width,height])/2)*pixel
        candidates.append((value,raw_center,1/(tscale*pixel)))
    if not candidates:
        return broad.mean(axis=0),1.,0.,np.zeros(2)
    rp,ra,rw = sample(use,70.)
    best = None
    for _,center,guess in sorted(candidates,key=lambda item:item[0],reverse=True)[:4]:
        relevant = np.max(np.abs((pred-center)*guess),axis=(1,2))<max(2*limit)
        pts,ang,_ = sample((pred[relevant]-center)*guess,35.)
        if not len(pts):
            continue
        trees = direction_trees(pts,ang)
        def loss(z):
            shift=z[:2]*180
            scale=np.exp(z[2]*.04)
            turn=z[3]*.035
            q=(rp-shift)@rotation(turn)/scale
            ds=distances(q,(ra-turn)%np.pi,trees)
            return np.average(1-np.exp(-.5*(np.minimum(ds,450)/100)**2),weights=rw)
        opt=minimize(loss,np.zeros(4),method='Powell',bounds=[(-2,2),(-2,2),(-1.5,1.5),(-1.4,1.4)],
                     options={'maxiter':14,'xtol':.025,'ftol':.001})
        result=(opt.fun,center,guess*np.exp(opt.x[2]*.04),opt.x[3]*.035,opt.x[:2]*180)
        if best is None or result[0]<best[0]:
            best=result
    if best is None:
        _,center,guess=max(candidates,key=lambda item:item[0])
        return center,guess,0.,np.zeros(2)
    return best[1:]


def text_records(doc):
    texts, dims = [], []
    for entity, layer in entities(doc.modelspace()):
        kind=entity.dxftype()
        if kind=='DIMENSION':
            label = entity.dxf.get('text','')
            raw = numeric(label) if label not in ('','<>') else entity.get_measurement()
            if isinstance(raw,(int,float)) and raw>0:
                dims.append((float(raw),tuple(entity.dxf.text_midpoint)[:2],True))
        elif kind in ('TEXT','MTEXT'):
            label=entity.plain_text()
            p=tuple(entity.dxf.insert)[:2]
            n=numeric(label)
            if n is not None:
                dims.append((n,p,False))
            elif norm(label):
                texts.append((norm(label),p,layer))
    return texts,dims


def match_records(truth, pred, origin, warp, radius, compare):
    if not truth or not pred:
        return []
    ds = cdist(np.array([p for _,p,_ in truth])-origin,warp(np.array([p for _,p,_ in pred])))
    valid = (ds<=radius)&np.array([[compare(a,b) for b,_,_ in pred] for a,_,_ in truth])
    ix,iy=linear_sum_assignment(np.where(valid,ds,1e8))
    return [(int(i),int(j)) for i,j in zip(ix,iy) if valid[i,j]]


def reopen(candidate, dwg, evidence):
    if not dwg:
        return {'requested':False}
    dest=Path(evidence).with_suffix('.reopened.dxf')
    if dest.exists():
        raise FileExistsError(dest)
    cmd=['dwg2dxf','-o',str(dest),str(dwg)]
    run=subprocess.run(cmd,capture_output=True,text=True,check=False)
    log=Path(evidence).with_suffix('.dwg.log')
    log.write_text(f'{cmd!r}\nexit={run.returncode}\n{run.stdout}{run.stderr}')
    if run.returncode or not dest.exists():
        return {'requested':True,'ok':False,'reader_exit':run.returncode}
    d=ezdxf.readfile(dest)
    audit=d.audit()
    source=len(candidate.modelspace())
    reopened=len(d.modelspace())
    return {'requested':True,'ok':not audit.errors and reopened==source,'reader_exit':run.returncode,
            'entities':reopened,'expected_entities':source,'audit_errors':len(audit.errors),'audit_fixes':len(audit.fixes)}


def score(candidate, ref, dwg, evidence, ref_layers, candidate_layers, room_layers):
    full = segments(candidate, candidate_layers)
    identity = segments(ref, ref_layers)
    if not len(identity):
        raise ValueError('Reference contains no eligible line or curve geometry')
    sheet = identity.reshape(-1, 2)
    origin = (sheet.min(axis=0) + sheet.max(axis=0)) / 2
    nominal = np.ptp(sheet, axis=0)
    limit = np.maximum(nominal / 2 + 350, 350)
    target = clip(identity - origin, limit)
    if np.array_equal(full, identity):
        center, scale, angle, shift = origin, 1., 0., np.zeros(2)
    elif len(full):
        center, scale, angle, shift = align(full, target, limit)
    else:
        center, scale, angle, shift = np.zeros(2), 1., 0., np.zeros(2)
    def warp(pts):
        return (pts-center)@rotation(angle).T*scale+shift
    warped=warp(full)
    pred=clip(warped, limit)
    rp,ra,rw=sample(target)
    pp,pa,pw=sample(pred)
    pred_d=distances(pp,pa,direction_trees(rp,ra))
    ref_d=distances(rp,ra,direction_trees(pp,pa))
    metrics={}
    for tol in (50,100):
        precision=float(pw[pred_d<=tol].sum()/pw.sum()) if len(pw) else 0.
        recall=float(rw[ref_d<=tol].sum()/rw.sum())
        metrics[str(tol)]={'precision':precision,'recall':recall,
                           'f1':2*precision*recall/(precision+recall) if precision+recall else 0}
    a,b=text_records(ref)
    c,d=text_records(candidate)
    b = [record for record in b if record[2]]
    labels = [r for r in a if r[2] in room_layers and np.all(np.abs(np.array(r[1])-origin) < limit)]
    rec_labels = match_records(labels,c,origin,warp,650.,lambda a,b:a==b)
    rec_dim = match_records(b,d,origin,warp,1000.,lambda a,b:abs(a-b)<=.5)
    loc_dim = match_records(b,d,origin,warp,1000.,lambda a,b:True)
    native=sum(d[j][2] for i,j in rec_dim)
    raw_extents=aligned_extents=None
    if len(warped):
        keep=np.all(np.abs(warped)<=limit,axis=(1,2)) & (np.linalg.norm(warped[:,1]-warped[:,0],axis=1)>=300)
        if np.any(keep):
            aligned_extents=np.ptp(warped[keep].reshape(-1,2),axis=0)
            raw_extents=aligned_extents/scale
    def extents(values):
        if values is None:
            return None
        return {'width_height_mm':values.tolist(),'absolute_error_mm':np.abs(values-nominal).tolist()}
    audit=candidate.audit()
    text_total = len(labels) + len(b)
    text_recall = (len(rec_labels) + len(rec_dim)) / text_total if text_total else None
    f1=metrics['100']['f1']
    readiness = (2*f1*text_recall/(f1+text_recall) if f1+text_recall else 0.) if text_recall is not None else None
    return {'editable_plan_score':readiness,'geometry':metrics,'candidate_length_in_window_mm':float(pw.sum()),'reference_length_mm':float(rw.sum()),
            'similarity':{'scale':float(scale),'rotation_deg':math.degrees(angle),'center':center.tolist(),'shift_mm':shift.tolist()},
            'extents_raw':extents(raw_extents) if candidate.units == 4 else None,'extents_aligned':extents(aligned_extents),
            'room_names':{'matched':len(rec_labels),'reference':len(labels),'recall':len(rec_labels)/len(labels) if labels else None},
            'dimension_values':{'correct':len(rec_dim),'reference':len(b),'recalled':len(rec_dim)/len(b) if b else None,
                                'detected_near_reference':len(loc_dim),'precision_at_reference':len(rec_dim)/len(loc_dim) if loc_dim else None,
                                'native_correct':int(native)},
            'text_recall_combined':text_recall,
            'audit_errors':len(audit.errors),'audit_fixes':len(audit.fixes),
            'dwg_reopen':reopen(candidate,dwg,evidence)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate',type=Path)
    parser.add_argument('--reference',type=Path,required=True,help='Ground-truth DXF in millimetres')
    parser.add_argument('--reference-layer',action='append',default=[],help='Repeat to limit reference geometry')
    parser.add_argument('--candidate-layer',action='append',default=[],help='Repeat to limit candidate geometry')
    parser.add_argument('--room-layer',action='append',help='Repeat to select reference room-label layers (default: ROOM_LABEL)')
    parser.add_argument('--dwg',type=Path,help='Optionally reopen this DWG with LibreDWG')
    parser.add_argument('--evidence',type=Path,required=True)
    args=parser.parse_args()
    reference = ezdxf.readfile(args.reference)
    if reference.units != 4:
        parser.error('reference DXF must declare millimetres')
    if args.evidence.exists():
        parser.error('choose a fresh evidence path')
    if args.dwg:
        from shutil import which
        if not which('dwg2dxf'):
            parser.error('--dwg requires the LibreDWG dwg2dxf command')
    args.evidence.parent.mkdir(parents=True,exist_ok=True)
    results=score(ezdxf.readfile(args.candidate),reference,args.dwg,args.evidence,
                  {name.upper() for name in args.reference_layer},
                  {name.upper() for name in args.candidate_layer},
                  {name.upper() for name in (args.room_layer or ['ROOM_LABEL'])})
    args.evidence.write_text(json.dumps(results,indent=2)+'\n')
    print(json.dumps(results,separators=(',',':')))
    if results['audit_errors'] or (args.dwg and not results['dwg_reopen']['ok']):
        raise SystemExit(1)


if __name__=='__main__':
    main()
