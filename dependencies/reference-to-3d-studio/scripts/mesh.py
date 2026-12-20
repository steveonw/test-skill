"""Geometry, visibility and portable output for the orthographic reconstruction driver."""
import ctypes as ct
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import numpy as np
from PIL import Image
import vtk
from vtk.util.numpy_support import vtk_to_numpy, numpy_to_vtk, numpy_to_vtkIdTypeArray

def unit(x):
    return x / np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-12)

def basis(yaw,pitch=0):
    t,p=np.radians([yaw,pitch])
    c,s=np.cos(t),np.sin(t)
    b,h=np.cos(p),np.sin(p)
    return np.array([[c,0,s],[-s*h,-b,c*h],[-s*b,h,c*b]],np.float32)

class Raster:
    def __init__(self):
        src=Path(__file__).resolve().with_name('raster.cpp')
        with tempfile.TemporaryDirectory() as tmp:
            lib=Path(tmp)/'raster.so'
            subprocess.run(['c++','-O3','-std=c++17','-shared','-fPIC',str(src),'-o',str(lib)],check=True)
            self.draw=ct.CDLL(str(lib)).draw
            ptr=ct.c_void_p
            self.draw.argtypes=[ct.c_int,ct.c_int,ptr,ptr,ct.c_int,ptr,ptr,ptr]
            self.draw.restype=None

    def __call__(self,q,faces,shape,colors=None):
        q=np.ascontiguousarray(q,np.float32)
        faces=np.ascontiguousarray(faces,np.uint32)
        if q.ndim!=2 or q.shape[1]!=3 or faces.ndim!=2 or faces.shape[1]!=3 or faces.max()>=len(q):
            raise ValueError("Invalid mesh indices")
        if not np.isfinite(q).all() or np.abs(q).max()>1e8:
            raise ValueError('Invalid projected coordinates. Check scale and units.')
        z=np.full(shape,-np.inf,np.float32)
        colorptr=imageptr=None
        if colors is not None:
            col=np.ascontiguousarray(colors,np.float32)
            if col.shape!=q.shape: raise ValueError('Vertex colors do not match geometry')
            im=np.full((*shape,3),230,np.uint8)
            colorptr,imageptr=col.ctypes.data,im.ctypes.data
        self.draw(shape[1],shape[0],q.ctypes.data,faces.ctypes.data,len(faces),z.ctypes.data,colorptr,imageptr)
        return z if colors is None else im

def array_mesh(poly):
    tri=vtk.vtkTriangleFilter()
    tri.SetInputData(poly)
    tri.PassVertsOff()
    tri.PassLinesOff()
    tri.Update()
    result=tri.GetOutput()
    if result.GetNumberOfPolys()==0:
        raise ValueError('No surface found. Check masks, calibration and depth encoding.')
    points=vtk_to_numpy(result.GetPoints().GetData()).astype(np.float32,copy=True)
    cells=vtk_to_numpy(result.GetPolys().GetConnectivityArray()).reshape(-1,3).astype(np.uint32)
    if not np.isfinite(points).all() or cells.max()>=len(points): raise ValueError('Bad mesh data')
    return points,cells

def as_poly(p,f):
    pts=vtk.vtkPoints()
    pts.SetData(numpy_to_vtk(np.ascontiguousarray(p,np.float32),deep=True))
    arr=vtk.vtkCellArray()
    arr.SetData(3,numpy_to_vtkIdTypeArray(np.ascontiguousarray(f,np.int64).ravel(),deep=True))
    poly=vtk.vtkPolyData()
    poly.SetPoints(pts)
    poly.SetPolys(arr)
    return poly

def prior(path):
    readers={'.obj':vtk.vtkOBJReader,'.ply':vtk.vtkPLYReader,'.stl':vtk.vtkSTLReader}
    if path.suffix.lower() not in readers:
        raise ValueError('Supply a registered OBJ, PLY or STL. Convert other meshes first.')
    r=readers[path.suffix.lower()]()
    # Use just the geometric mesh. Drop material references and per-vertex RGB
    # extensions which otherwise split UV seams or generate warnings on import.
    with tempfile.TemporaryDirectory() as tmp:
        if path.suffix.lower()=='.obj':
            shape=Path(tmp)/'shape.obj'
            with path.open(errors='replace') as src, shape.open('w') as dst:
                for line in src:
                    row=line.partition('#')[0].split()
                    if not row: continue
                    if row[0]=='v':
                        dst.write(' '.join(row[:4])+'\n')
                    if row[0]=='f':
                        dst.write(' '.join(t.split('/')[0] for t in row)+'\n')
            path=shape
        r.SetFileName(str(path))
        r.Update()
        return array_mesh(r.GetOutput())

def surface(field,origin,res,keep_parts=False):
    cube=vtk.vtkImageData()
    cube.SetDimensions(*field.shape[::-1])
    cube.SetSpacing(*([1/res]*3))
    cube.SetOrigin(*origin)
    a=np.ascontiguousarray(field,dtype=np.float32)
    cube.GetPointData().SetScalars(numpy_to_vtk(a.ravel(),deep=False))
    mc=vtk.vtkFlyingEdges3D()
    mc.SetInputData(cube)
    mc.SetValue(0,0.00013)
    mc.ComputeNormalsOff()
    mc.ComputeGradientsOff()
    mc.Update()
    # Weld coincident vertices where the isosurface hits a grid sample.
    clean=vtk.vtkCleanPolyData()
    clean.SetInputConnection(mc.GetOutputPort())
    clean.ToleranceIsAbsoluteOn()
    clean.SetAbsoluteTolerance(.002/res)
    clean.Update()
    smooth=vtk.vtkWindowedSincPolyDataFilter()
    smooth.SetInputConnection(clean.GetOutputPort())
    smooth.SetNumberOfIterations(14)
    smooth.SetPassBand(.085)
    smooth.NormalizeCoordinatesOn()
    smooth.BoundarySmoothingOff()
    smooth.Update()
    p,f=array_mesh(smooth.GetOutput())
    if keep_parts: return p,f
    # An isolated pocket inside the solid can produce its own closed shell.
    largest=vtk.vtkPolyDataConnectivityFilter()
    largest.SetInputData(as_poly(p,f))
    largest.SetExtractionModeToLargestRegion()
    largest.Update()
    p,f=array_mesh(largest.GetOutput())
    used,remap=np.unique(f.ravel(),return_inverse=True)
    return p[used],remap.reshape(-1,3).astype(np.uint32)

def normals(p,f):
    a,b,c=p[f.T]
    face=np.cross(b-a,c-a)
    if (a*face).sum()<0:
        f[:]=f[:,[0,2,1]]
        face*=-1
    v=np.zeros_like(p)
    for k in range(3): np.add.at(v,f[:,k],face)
    return unit(v)

def stats(p,f):
    edges=np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]])
    edges.sort(axis=1)
    counts=np.unique(edges[:,0].astype(np.int64)*len(p)+edges[:,1],return_counts=True)[1]
    poly=as_poly(p,f)
    connected=vtk.vtkPolyDataConnectivityFilter()
    connected.SetInputData(poly)
    connected.SetExtractionModeToAllRegions()
    connected.Update()
    a,b,c=p[f.T]
    area2=np.linalg.norm(np.cross(b-a,c-a),axis=1)
    return dict(vertices=len(p),triangles=len(f),bounds=[p.min(0).tolist(),p.max(0).tolist()],
                boundary_edges=int((counts==1).sum()),nonmanifold_edges=int((counts>2).sum()),
                zero_area_faces=int((area2<1e-14).sum()),components=connected.GetNumberOfExtractedRegions())

def glb(path,p,f,n,c):
    # glTF vertex colors are linear. Keep the unlit appearance available with a PBR fallback.
    color=np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
    chunks=[]
    views=[]
    acc=[]
    for array,kind,dtype,enum,target in [(p,'VEC3','<f4',5126,34962),(n,'VEC3','<f4',5126,34962),
                                       (color,'VEC3','<f4',5126,34962),(f.ravel(),'SCALAR','<u4',5125,34963)]:
        data=np.asarray(array,dtype=dtype).tobytes()
        views.append(dict(buffer=0,byteOffset=sum(map(len,chunks)),byteLength=len(data),target=target))
        accessor=dict(bufferView=len(chunks),componentType=enum,count=len(array),type=kind)
        if not chunks:
            accessor.update(min=p.min(0).tolist(),max=p.max(0).tolist())
        acc.append(accessor)
        chunks.append(data)
    blob=b''.join(chunks)
    prim=dict(attributes=dict(POSITION=0,NORMAL=1,COLOR_0=2),indices=3,material=0,mode=4)
    mat=dict(name='Projected color',pbrMetallicRoughness=dict(metallicFactor=0,roughnessFactor=.9),
             extensions={'KHR_materials_unlit':{}},doubleSided=True)
    doc=dict(asset=dict(version='2.0',generator='Reference-to-3D Studio'),scene=0,scenes=[dict(nodes=[0])],
             nodes=[dict(mesh=0,name=path.stem)],meshes=[dict(primitives=[prim])],materials=[mat],
             extensionsUsed=['KHR_materials_unlit'],accessors=acc,bufferViews=views,buffers=[dict(byteLength=len(blob))])
    j=json.dumps(doc,separators=(',',':'),allow_nan=False).encode()
    j+=b' '*((-len(j))%4)
    out=struct.pack('<4sII',b'glTF',2,28+len(j)+len(blob))
    path.write_bytes(out+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(blob),b'BIN\0')+blob)
    raw=path.read_bytes()
    assert raw[:4]==b'glTF' and struct.unpack_from('<I',raw,8)[0]==len(raw)
    meta=json.loads(raw[20:20+len(j)])
    assert meta['accessors'][3]['count']==f.size

def export(out,p,f,n,c,formats):
    glb(out/'model.glb',p,f,n,c)
    if 'obj' in formats:
        with (out/'model.obj').open('w') as stream:
            np.savetxt(stream,np.column_stack([p,c]),fmt='v %.8f %.8f %.8f %.5f %.5f %.5f')
            np.savetxt(stream,f+1,fmt='f %d %d %d')
    if 'stl' in formats:
        w=vtk.vtkSTLWriter()
        w.SetInputData(as_poly(p,f))
        w.SetFileTypeToBinary()
        w.SetFileName(str(out/'model.stl'))
        if not w.Write(): raise RuntimeError('STL export failed')
    if 'blend' in formats:
        script=Path(__file__).resolve().with_name('blend.py')
        subprocess.run(['blender','-b','--factory-startup','--disable-autoexec','--python-exit-code','1',
                        '--python',str(script),'--',str(out.resolve())],check=True)
    for ext in formats:
        if not (out/('model.'+ext)).is_file(): raise RuntimeError(f'{ext} export missing')

def render(raster,p,f,n,c,yaw,pitch,size,zoom=None,clay=False):
    center=(p.max(0)+p.min(0))*.5
    R=basis(yaw,pitch)
    q=(p-center)@R.T
    if zoom is None:
        radius=np.linalg.norm((p-center)[:,[0,2]],axis=1).max()
        zoom=.87/max(float(np.ptp(p[:,1])),2*radius)
    q[:,:2]=q[:,:2]*(size*zoom)+size*.5
    if clay:
        light=unit(np.array([-.5,-.7,.8],np.float32))@R
        col=np.tile((153+73*(n@light))[:,None],(1,3))
    else:
        col=c*255
    return Image.fromarray(raster(q,f,(size,size),col))

def preview(out,raster,p,f,n,c,frames):
    sheet=Image.new('RGB',(1440,960),(230,)*3)
    for j,angle in enumerate((0,45,90,135,180,225)):
        sheet.paste(render(raster,p,f,n,c,angle,0,480),(480*(j%3),480*(j//3)))
    sheet.save(out/'preview.png')
    render(raster,p,f,n,c,30,10,720,clay=True).save(out/'surface.png')
    if frames:
        cmd=['ffmpeg','-v','error','-f','rawvideo','-pixel_format','rgb24','-video_size','640x640',
             '-framerate',str(frames/6),'-i','-','-c:v','libx264','-crf','16','-pix_fmt','yuv420p',
             '-movflags','+faststart',str(out/'turntable.mp4')]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
            for k in range(frames):
                proc.stdin.write(render(raster,p,f,n,c,k*360/frames,0,640).tobytes())
            proc.stdin.close()
            if proc.wait(): raise RuntimeError('Turntable export failed')
