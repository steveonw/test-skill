"""Reference-to-3D Studio. Use Python 3.10+, NumPy, SciPy, Pillow, VTK and a C++17 compiler."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ.setdefault('OMP_NUM_THREADS','4')
import argparse
import json
import math
from pathlib import Path
import numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from mesh import Raster, surface, normals, stats, export, preview, prior, unit
from views import read_views

def arguments():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('images',type=Path,help='Image, folder, or ZIP with unique image stems')
    a.add_argument('--out',required=True,type=Path,help='New, unused output directory')
    a.add_argument('--views',help='Comma-separated file stems in angular order')
    a.add_argument('--angles',help='Comma-separated yaw angles. Default is a level 8-camera orbit')
    a.add_argument('--cameras',type=Path,help='Orthographic camera manifest')
    a.add_argument('--scale',type=float,help='Fixed pixels per unit at canvas center')
    a.add_argument('--align',choices=['legs','bbox'],help='Explicitly recenter uncalibrated level images')
    a.add_argument('--background',nargs=3,type=int,metavar=('R','G','B'))
    a.add_argument('--threshold',type=int,default=10,help='Tolerance for flat background mask')
    a.add_argument('--masks',type=Path,help='Matched white foreground masks')
    a.add_argument('--depth',type=Path,help='Matched registered uint16 maps. Zero means background')
    a.add_argument('--depth-offset',type=float,default=32768)
    a.add_argument('--depth-scale',type=float,default=54500)
    a.add_argument('--lathe',action='store_true',help='Solid of revolution from one upright symmetric side view')
    a.add_argument('--prior',type=Path,help='Fit a registered Y-up OBJ, PLY or STL by constrained vertex adjustments')
    a.add_argument('--resolution',type=int,default=192,help='Samples per unit of world height')
    a.add_argument('--half-width',type=float,help='World-space horizontal half-extent, centered on the Y axis')
    a.add_argument('--keep-parts',action='store_true',help='Keep detached components in addition to the principal one')
    a.add_argument('--formats',default='glb',help='Comma-separated glb,obj,stl,blend. GLB is always written.')
    a.add_argument('--frames',type=int,default=0,help='Render a 6-second MP4 for this many frames')
    a.add_argument('--height',type=float,help='Rescale the exported mesh to this height in model units')
    opt=a.parse_args()
    opt.formats=set(opt.formats.split(','))|{'glb'}
    if opt.formats-{'glb','obj','stl','blend'}: a.error('Unknown output format')
    if opt.out.exists(): a.error('Choose a fresh output path')
    if not 40<=opt.resolution<=512 or not 0<=opt.frames<=360 or not 0<=opt.threshold<=254: a.error('Check resolution, threshold or frame count')
    if opt.height is not None and (not np.isfinite(opt.height) or opt.height<=0): a.error("Check height")
    if opt.depth_scale<=0 or not np.isfinite([opt.depth_scale,opt.depth_offset]).all(): a.error('Check units')
    if opt.lathe and (opt.prior or opt.depth or opt.cameras): a.error('Use --lathe alone with one profile')
    return opt

def iou(a,b):
    return float(np.logical_and(a,b).sum()/max(1,np.logical_or(a,b).sum()))

def pairs(views):
    for j,a in enumerate(views):
        for b in views[j+1:]:
            if a.cropped or b.cropped or a.pitch or b.pitch: continue
            if abs((a.yaw-b.yaw)%360-180)>1e-4: continue
            if a.mask.shape!=b.mask.shape: continue
            yield {'pair':[a.name,b.name],'raw_mask_flip_iou':round(iou(a.mask,b.mask[:,::-1]),6)}

def grid(views,opt):
    res=opt.resolution
    ring=[v for v in views if not v.cropped and abs(v.pitch)<1e-5]
    if opt.lathe:
        if len(views)!=1 or len(ring)!=1: raise ValueError('Select exactly one level profile with --lathe')
    elif len(ring)<2 or max(abs(np.sin(np.deg2rad(a.yaw-b.yaw))) for a in ring for b in ring)<.25:
        raise ValueError('Use two or more independent level directions, e.g. front and side')
    radius=max(max(abs(v.bounds[0]-v.center[0]),abs(v.bounds[2]+1-v.center[0]))/v.scale for v in ring)
    half=math.ceil((opt.half_width or max(.12,1.10*radius))*res)+5
    if half<=5 or (2*half+1)**2*(res+11)>85_000_000:
        raise ValueError('Check subject width or lower --resolution to limit RAM')
    x=np.arange(-half,half+1,dtype='f4')/res
    y=np.arange(-5,res+6,dtype='f4')/res
    return ring,x,y

def fields(views,opt):
    """Intersect level-view signed silhouettes. Retain the second constraint for one-miss trials."""
    ring,x,y=grid(views,opt)
    n=len(x)
    res=opt.resolution
    xx,zz=np.meshgrid(x,x)
    shape=(n,len(y),n)
    strict=np.full(shape,np.inf,'f4')
    relaxed=np.full(shape,np.inf,'f4') if len(ring)>=5 else None
    if opt.lathe:
        a=ring[0]
        rad=np.hypot(xx,zz)
        for j,h in enumerate(y):
            row=int(np.floor(a.center[1]-(h-a.origin[1])*a.scale))
            idx=np.where(a.mask[row])[0] if 0<=row<a.h else []
            r=(idx[-1]+1-idx[0])*.5/a.scale if len(idx) else -1/res
            strict[:,j,:]=(r-rad)*res
    else:
        for a in ring:
            if abs(a.R[0,1])>1e-6 or a.R[1,1]>-.999999: raise ValueError('Level views must be upright')
            col=((xx-a.origin[0])*a.R[0,0]+(zz-a.origin[2])*a.R[0,2])*a.scale+a.center[0]-.5
            row=(a.origin[1]-y)*a.scale+a.center[1]-.5
            for lo in range(0,len(y),20):
                j=slice(lo,lo+20)
                coords=np.broadcast_arrays(row[None,j,None],col[:,None,:])
                s=nd.map_coordinates(a.sdf,coords,order=1,mode='constant',cval=-a.scale)*float(res/a.scale)
                if relaxed is not None: np.minimum(relaxed[:,j,:],np.maximum(strict[:,j,:],s),out=relaxed[:,j,:])
                np.minimum(strict[:,j,:],s,out=strict[:,j,:])
    origin=[float(x[0]),float(y[0]),float(x[0])]
    if opt.depth or len(views)>len(ring):
        active=np.where((relaxed if relaxed is not None else strict).ravel()>-3)[0]
        for start in range(0,len(active),200000):
            block=active[start:start+200000]
            iz,iy,ix=np.unravel_index(block,shape)
            points=np.column_stack((x[ix],y[iy],x[iz]))
            extra=np.full(len(block),np.inf,'f4')
            for a in views:
                if a.depth is None and a in ring: continue
                u,v,d,ok=a.sample(a.project(points))
                s=a.sdf[v,u]
                if a not in ring:
                    # Crops only supply evidence inside their frame.
                    extra[ok]=np.minimum(extra[ok],s[ok]*res/a.scale)
                if a.depth is not None:
                    trusted=ok&(s>1.)
                    # Nearer than the observed surface means free space. Hidden points are unknown.
                    delta=(a.depth[v,u]-d)*res+.15
                    extra[trusted]=np.minimum(extra[trusted],delta[trusted])
            for field in (strict,relaxed):
                if field is not None: field.flat[block]=np.minimum(field.flat[block],extra)
    return strict,relaxed,origin

def extract(field,margin,opt,origin):
    a=np.clip(field+margin,-2,2).astype('f4')
    hit=a>0
    if not hit.any(): raise ValueError('Empty intersection. Check the turn order, scale and masks.')
    if any(hit.take([0,-1],axis=ax).any() for ax in range(3)):
        raise ValueError('Silhouette reaches grid edge. Check axes and scale, or expand --half-width.')
    removed=0
    if not opt.keep_parts:
        labels,n=nd.label(hit)
        if n>1:
            lengths=np.bincount(labels.ravel())
            reject=hit&(labels!=np.argmax(lengths[1:])+1)
            removed=int(reject.sum())
            a[reject]=-1.
        del labels
    a=nd.gaussian_filter(a,.54)
    return (*surface(a,origin,opt.resolution,opt.keep_parts),removed)

def score(p,f,views,raster):
    rows=[]
    for a in views:
        z=raster(a.project(p),f,a.mask.shape)
        m=np.isfinite(z)
        row=dict(view=a.name,iou=round(iou(a.mask,m),6),missing_pixels=int((a.mask&~m).sum()),
                 excess_pixels=int((m&~a.mask).sum()))
        if a.depth is not None:
            good=m&a.mask
            row['mean_abs_depth_error']=float(np.abs(z[good]-a.depth[good]).mean()) if good.any() else None
        rows.append(row)
    return rows

def adjacency(p,f):
    i=f[:,[0,1,2]].ravel()
    j=f[:,[1,2,0]].ravel()
    A=coo_matrix((np.ones(len(i),np.float32),(i,j)),shape=(len(p),len(p))).tocsr()
    A=A+A.T
    return A.multiply(1/np.maximum(1,A.sum(1))).tocsr()

def adjust(p,f,views,raster,res,steps=4):
    """Estimate small normal-plane corrections at visible rim vertices and depth residuals."""
    A=adjacency(p,f)
    origin=p.copy()
    grads=[np.gradient(v.sdf) for v in views]
    for step in range(steps):
        n=normals(p,f)
        move=np.zeros_like(p)
        weight=np.zeros(len(p),'f4')
        for a,(gy,gx) in zip(views,grads):
            q=a.project(p)
            z=raster(q,f,a.mask.shape)
            u,v,d,ok=a.sample(q)
            front=ok&(d>=z[v,u]-1.5/res)
            s=a.sdf[v,u]
            facing=np.abs(n@a.R[2])
            rim=front&((s<0)|((facing<.30)&(s<a.scale*.035)))
            g=np.column_stack((gx[v,u],gy[v,u]))@a.R[:2]
            move[rim]-=unit(g[rim])*np.clip(s[rim,None]/a.scale,-.015,.015)
            weight[rim]+=1
            if a.depth is not None:
                valid=front&(s>2)&(facing>.25)
                delta=a.depth[v,u]-d
                valid&=np.abs(delta)<.04
                move[valid]+=delta[valid,None]*a.R[2]
                weight[valid]+=1
        move/=np.maximum(weight[:,None],1)
        for _ in range(3): move=.35*move+.65*(A@move)
        delta=p-origin+move*.52
        p=origin+delta*np.minimum(1,.035/np.maximum(np.linalg.norm(delta,axis=1,keepdims=True),1e-8))
        yield p.copy()

def colorize(p,f,views,raster,res,lathe):
    n=normals(p,f)
    A=adjacency(p,f)
    smooth=n
    for _ in range(4): smooth=unit(.45*smooth+.55*(A@smooth))
    col=np.zeros_like(p)
    wt=np.zeros(len(p),'f4')
    for a in views:
        q=a.project(p)
        z=raster(q,f,a.mask.shape)
        u,v,d,ok=a.sample(q)
        inc=smooth@a.R[2]
        valid=ok&(a.sdf[v,u]>1.2)&(d>=z[v,u]-1.6/res)&(inc>.08)
        if a.depth is not None: valid&=np.abs(d-a.depth[v,u])<max(.009,2.7/res)
        if lathe:
            # Wrap row colors around the solid. Retain front artwork on directly visible vertices.
            rows=np.where(a.mask.any(1))[0]
            mid=(a.mask.argmax(1)+a.w-1-a.mask[:,::-1].argmax(1))//2
            src=rows[np.clip(np.searchsorted(rows,v),0,len(rows)-1)]
            col[:]=a.rgb[src,mid[src]]*.015
            wt[:]=.015
        w=inc[valid]**9*(4 if a.cropped else 1)
        col[valid]+=a.rgb[v[valid],u[valid]]*w[:,None]
        wt[valid]+=w
    seen=wt>1e-8
    if not seen.any(): raise ValueError('No visible surfaces could be colored')
    col[seen]/=wt[seen,None]
    if not seen.all():
        _,idx=cKDTree(p[seen]).query(p[~seen])
        col[~seen]=col[seen][idx]
        for _ in range(5): col[~seen]=(A@col)[~seen]
    return n,np.clip(col/255.,0,1),float((~valid if lathe else ~seen).mean())

def main():
    opt=arguments()
    views=read_views(opt)
    raster=Raster()
    out=opt.out
    out.mkdir(parents=True)
    report=dict(mode='correction' if opt.prior else 'lathe' if opt.lathe else 'depth-assisted' if opt.depth else 'silhouette',
                resolution_per_unit=opt.resolution,opposites=list(pairs(views)),trials=[])
    (out/'cameras.json').write_text(json.dumps(dict(projection='orthographic',views=[v.camera() for v in views]),indent=2))
    best=-1e9
    def consider(label,points,faces,removed=None):
        nonlocal best
        measurements=score(points,faces,views,raster)
        mean=float(np.mean([r['iou'] for r in measurements]))
        err=[r['mean_abs_depth_error'] for r in measurements if r.get('mean_abs_depth_error') is not None]
        objective=mean-(float(np.mean(err)) if err else 0.)
        result=dict(name=label,mean_iou=mean,objective=objective,removed_voxels=removed,views=measurements)
        if not opt.prior:
            result['allowed_level_misses']=int(label=='one-miss')
            result['margin_in_voxels']=.45 if label=='expanded' else 0.
        report['trials'].append(result)
        print(label,'mean IoU',round(mean,5),'selection score',round(objective,5),flush=True)
        if objective>best+1e-7:
            best=objective
            report['selected']=label
            return points.copy(),faces.copy()
    if opt.prior:
        p,f=prior(opt.prior)
        winner=consider('original',p,f)
        if best<.20: raise ValueError('Register prior to the camera world before fitting')
        for k,candidate in enumerate(adjust(p,f,views,raster,opt.resolution)):
            winner=consider(f'fit-{k+1}',candidate,f) or winner
    else:
        strict,loose,origin=fields(views,opt)
        winner=None
        options=[('strict',strict,.0),('expanded',strict,.45)]
        if loose is not None: options.append(('one-miss',loose,0.))
        for label,field,margin in options:
            try: p,f,removed=extract(field,margin,opt,origin)
            except ValueError as exc:
                report['trials'].append(dict(name=label,skipped=str(exc)))
                continue
            winner=consider(label,p,f,removed) or winner
        if winner is None: raise ValueError(str(report['trials']))
    p,f=winner
    n,c,inferred=colorize(p,f,views,raster,opt.resolution,opt.lathe)
    report['inferred_color_fraction']=inferred
    report['mesh']=stats(p,f)
    scale=1. if opt.height is None else opt.height/float(np.ptp(p[:,1]))
    report['formats']=sorted(opt.formats)
    report['output_scale']=scale
    report['exported_height']=float(np.ptp(p[:,1]))*scale
    report['foreground_tolerance']=opt.threshold if any(v.method=='flat background' for v in views) else None
    report['segmentation']={v.name:v.method for v in views}
    report['depth_encoding']={'scale':opt.depth_scale,'offset':opt.depth_offset} if opt.depth else None
    preview(out,raster,p,f,n,c,opt.frames)
    export(out,p*scale,f,n,c,opt.formats)
    (out/'report.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print('Selected',report['selected'],report['mesh'],flush=True)

if __name__=='__main__':
    main()
