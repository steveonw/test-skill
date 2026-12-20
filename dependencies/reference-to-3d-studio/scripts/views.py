"""Image input, registration and foreground masks. ZIP files are read in memory."""
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile
import numpy as np
from PIL import Image,ImageOps
from scipy import ndimage as nd
from mesh import basis

def image_files(path):
    zipfile=path.is_file() and path.suffix.lower()=='.zip'
    if zipfile:
        with ZipFile(path) as z:
            items=[(i.filename,i.file_size) for i in z.infolist() if not i.is_dir()]
    elif path.is_dir():
        items=[(str(i.relative_to(path)),i.stat().st_size) for i in path.rglob('*') if i.is_file() and not i.is_symlink()]
    else:
        items=[(path.name,path.stat().st_size)]
    files={}
    for name,size in items:
        p=Path(name)
        if p.suffix.lower() not in {'.png','.jpg','.jpeg','.webp','.tif','.tiff'}: continue
        if '__MACOSX' in p.parts or p.name.startswith('.'): continue
        if p.stem in files:
            raise ValueError(f'Duplicate {p.stem}. Select a folder with exactly one file per view.')
        if size>100_000_000: raise ValueError(f'Oversized image {name}')
        files[p.stem]=name
    def load(stem):
        name=files[stem]
        if zipfile:
            with ZipFile(path) as z: handle=io.BytesIO(z.read(name))
        else: handle=path/name if path.is_dir() else path
        with Image.open(handle) as im:
            if im.width*im.height>25_000_000: raise ValueError('Resize the input to at most 25 MP first')
            return ImageOps.exif_transpose(im).copy()
    return files,load

def key(x):
    return [int(p) if p.isdigit() else p.casefold() for p in re.split(r'(\d+)',x)]

def segment(img,tolerance,background=None):
    rgba=np.asarray(img.convert('RGBA'))
    a=rgba[:,:,3]
    rgb=rgba[:,:,:3].copy()
    if a.min()<120 and a.max()>127:
        return rgb,a>127,'alpha'
    rim=np.concatenate([rgb[:2].reshape(-1,3),rgb[-2:].reshape(-1,3),rgb[:,:2].reshape(-1,3),rgb[:,-2:].reshape(-1,3)])
    bg=np.median(rim,axis=0) if background is None else np.array(background)
    if np.mean(np.max(np.abs(rim.astype(float)-bg),axis=1)>max(tolerance*2,15))>.24:
        raise ValueError('Border is uneven or cut off. Provide an alpha cutout or explicit mask.')
    diff=np.max(np.abs(rgb.astype(np.int16)-bg.astype(np.int16)),axis=-1)
    m=diff>tolerance
    holes=nd.binary_fill_holes(m)&~m
    lab,_=nd.label(holes)
    areas=np.bincount(lab.ravel())
    exact=np.bincount(lab.ravel(),weights=(diff<=2).ravel())
    m|=holes & (2*exact[lab]<areas[lab])
    lab,_=nd.label(m)
    size=np.bincount(lab.ravel())
    m&=size[lab]>=max(3,int(m.sum()*.0001))
    return rgb,m,'flat background'

class View:
    def __init__(self,entry,img,opt,maskload,depthload):
        self.entry=entry
        self.name=entry['id']
        self.kind=entry.get('kind','body')
        self.yaw=float(entry['azimuth_deg'])
        self.pitch=float(entry.get('elevation_deg',0))
        self.cropped=self.kind in ('crop','head') or bool(entry.get('cropped',False))
        self.R=basis(self.yaw,self.pitch)
        if 'right' in entry:
            self.R=np.array([entry[k] for k in ('right','down','toward_camera')],np.float32)
            if self.R.shape!=(3,3) or not np.allclose(self.R@self.R.T,np.eye(3),atol=1e-5):
                raise ValueError(f'Invalid axes for {self.name}')
        self.depth=None
        self.rgb=np.asarray(img.convert('RGB'))
        if depthload is not None:
            q=np.asarray(depthload(self.name))
            if q.ndim!=2 or q.dtype.kind not in 'ui' or q.max()<=255:
                raise ValueError('Expected a registered 16-bit depth map with 0 as background')
            self.depth=(q.astype(np.float32)-opt.depth_offset)/opt.depth_scale
            self.mask=q>0
            self.method='registered depth'
        elif maskload is not None:
            self.mask=np.asarray(maskload(self.name).convert('L'))>127
            self.method='mask'
        else:
            self.rgb,self.mask,self.method=segment(img,opt.threshold,opt.background)
        if self.mask.shape!=self.rgb.shape[:2] or self.mask.sum()<40 or self.mask.mean()>.95:
            raise ValueError(f'Check mask or size for {self.name}')
        ys,xs=np.where(self.mask)
        self.bounds=[int(xs.min()),int(ys.min()),int(xs.max()),int(ys.max())]
        self.h,self.w=self.mask.shape
        if not self.cropped and (ys.min()==0 or xs.min()==0 or xs.max()==self.w-1 or ys.max()==self.h-1):
            raise ValueError(f'{self.name} touches the frame. Check background, framing or mark a calibrated partial view as cropped.')
        self.origin=np.array(entry.get('origin',[0,.5,0]),np.float32)
        self.center=np.array(entry.get('centre_px',[self.w/2,self.h/2]),np.float32)
        self.scale=entry.get('pixels_per_unit',opt.scale)
        if self.scale is None and (self.cropped or self.pitch):
            raise ValueError('Crops and elevated cameras need explicit scale and framing')
        if self.scale is None or opt.align:
            if self.cropped or self.pitch or opt.cameras or opt.depth:
                raise ValueError('Use --align only for uncalibrated level RGB views')
            self.scale=float(ys.max()-ys.min()+1)
            self.center[1]=.5*(ys.max()+ys.min()+1)
            if opt.align=='bbox':
                self.center[0]=.5*(xs.max()+xs.min()+1)
            if opt.align=='legs':
                low=(ys>ys.min()+self.scale*.62)&(ys<ys.min()+self.scale*.97)
                self.center[0]=xs[low].mean()+.5
        self.scale=float(self.scale)
        if self.scale<=0 or not np.isfinite(self.scale) or self.origin.shape!=(3,) or self.center.shape!=(2,):
            raise ValueError('Invalid camera center, scale or origin')
        if not all(np.isfinite(x).all() for x in (self.R,self.center,self.origin)):
            raise ValueError('Non-finite calibration data')
        inside=nd.distance_transform_edt(self.mask).astype('f4')
        outside=nd.distance_transform_edt(~self.mask).astype('f4')
        self.sdf=(inside-outside-.5*np.sign(inside-outside)).astype('f4')

    def camera(self):
        return dict(id=self.name,kind=self.kind,azimuth_deg=self.yaw,elevation_deg=self.pitch,
                    origin=self.origin.tolist(),centre_px=self.center.tolist(),pixels_per_unit=self.scale,
                    right=self.R[0].tolist(),down=self.R[1].tolist(),toward_camera=self.R[2].tolist(),
                    cropped=self.cropped,mask=self.method,bounds_xyxy=self.bounds)

    def project(self,points):
        q=(points-self.origin)@self.R.T
        q[:,:2]=q[:,:2]*self.scale+self.center
        return q

    def sample(self,q):
        x,y,d=q.T
        valid=(x>=0)&(x<self.w)&(y>=0)&(y<self.h)
        u=np.clip(x.astype(np.int32),0,self.w-1)
        v=np.clip(y.astype(np.int32),0,self.h-1)
        return u,v,d,valid

def read_views(opt):
    files,get=image_files(opt.images)
    manifest={}
    if opt.cameras:
        manifest=json.loads(opt.cameras.read_text())
        if manifest.get('projection','orthographic')!='orthographic':
            raise ValueError('Only orthographic cameras are supported')
    entries={v['id']:v for v in manifest.get('views',[])}
    if len(entries)!=len(manifest.get('views',[])): raise ValueError('Duplicate camera ID')
    names=opt.views.split(',') if opt.views else ([v['id'] for v in entries.values() if v.get('kind')!='clay' and v['id'] in files] if entries else sorted(files,key=key))
    if not opt.views and not entries:
        for prefix in ('R2','P1'):
            ring=[f'{prefix}-{i:02}' for i in range(1,9)]
            if all(n in files for n in ring):
                names=ring
                break
    if not names or len(set(names))!=len(names) or len(names)>40:
        raise ValueError('Select between 1 and 40 distinct view IDs')
    if set(names)-files.keys(): raise ValueError(f'Missing images {set(names)-files.keys()}')
    if opt.angles and entries: raise ValueError('Supply a camera manifest or manual angles, not both')
    angles=[float(v) for v in opt.angles.split(',')] if opt.angles else [360*k/len(names) for k in range(len(names))]
    if len(angles)!=len(names): raise ValueError('Provide one angle per view')
    if not opt.angles and not entries and len(names)!=8 and not opt.lathe:
        raise ValueError('Supply --angles explicitly for a non-eight-view input')
    if opt.depth and not entries: raise ValueError('Specify --cameras for registered depth')
    if opt.masks and opt.depth: raise ValueError('Choose either external masks or depth')
    load_mask=image_files(opt.masks)[1] if opt.masks else None
    load_depth=image_files(opt.depth)[1] if opt.depth else None
    views=[]
    for name,angle in zip(names,angles):
        if entries and name not in entries: raise ValueError(f'Unknown camera {name}')
        entry=entries[name] if entries else dict(id=name,azimuth_deg=angle)
        v=View(entry,get(name),opt,load_mask,load_depth)
        if any(np.allclose(v.R,w.R,atol=1e-6) and np.allclose(v.origin,w.origin) and abs(v.scale-w.scale)<.001 and not v.cropped for w in views):
            raise ValueError('Duplicate camera vote. Keep clay companions separate.')
        views.append(v)
    if sum(v.h*v.w for v in views)>85_000_000:
        raise ValueError('Reduce the number of simultaneous views to fit the CPU memory budget')
    return views
