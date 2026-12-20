"""Narrow Studio-output GLB adapter, matched rendering and private export."""
from pathlib import Path
import sys, json, struct, shutil, subprocess, os
from types import SimpleNamespace
import numpy as np
from PIL import Image,ImageDraw,ImageOps
from lab import digest,read,write,require,resolve

def read_glb(p):
    data=Path(p).read_bytes()
    require(len(data)>=28 and struct.unpack_from('<4sII',data)==(b'glTF',2,len(data)),'Invalid GLB header')
    length,tag=struct.unpack_from('<I4s',data,12);require(tag==b'JSON' and 20+length+8<=len(data),'Invalid JSON chunk')
    d=json.loads(data[20:20+length]);size,tag=struct.unpack_from('<I4s',data,20+length);buf=data[28+length:]
    require(tag==b'BIN\0' and len(buf)==size and d['buffers']==[{'byteLength':size}],'Unsupported buffer')
    require(len(d['nodes'])==1 and d['nodes'][0].get('mesh')==0 and not set(d['nodes'][0])-{'name','mesh'} and len(d['meshes'])==1 and len(d['meshes'][0]['primitives'])==1,'Only single static Studio primitive')
    q=d['meshes'][0]['primitives'][0];require(q.get('mode',4)==4,'Not triangles')
    def acc(i,k,comp,cols):
        a=d['accessors'][i];v=d['bufferViews'][a['bufferView']]
        require(a['type']==k and a['componentType']==comp and not a.get('sparse') and not a.get('normalized') and v['buffer']==0 and 'byteStride' not in v,'Unsupported accessor')
        off=int(v.get('byteOffset',0))+int(a.get('byteOffset',0));n=int(a['count'])*cols;nbytes=n*4
        require(0<=off and n>0 and off+nbytes<=len(buf) and off+nbytes<=int(v.get('byteOffset',0))+int(v['byteLength']),'Accessor bounds')
        out=np.frombuffer(buf,dtype='<f4' if comp==5126 else '<u4',count=n,offset=off).copy()
        require(np.isfinite(out).all(),'Nonfinite attribute')
        return out.reshape(-1,cols)
    atr=q['attributes'];p=acc(atr['POSITION'],'VEC3',5126,3);n=acc(atr['NORMAL'],'VEC3',5126,3);linear=acc(atr['COLOR_0'],'VEC3',5126,3);idx=acc(q['indices'],'SCALAR',5125,1).ravel()
    require(len(p)>=3 and len(p)==len(n)==len(linear) and len(idx)%3==0 and idx.max()<len(p),'Bad mesh counts')
    require(np.all((linear>=0)&(linear<=1.00001)),'Color outside expected range')
    rgb=np.clip(np.where(linear<=.0031308,12.92*linear,1.055*np.maximum(linear,0)**(1/2.4)-.055),0,1)
    return SimpleNamespace(p=p,n=n,c=rgb,f=idx.reshape(-1,3),doc=d,buf=buf)
def inspection_copy(src,dest):
    a=read_glb(src);d=a.doc
    require(d.get('extensionsUsed')==['KHR_materials_unlit'] and 'extensionsRequired' not in d and 'extensions' not in d,'Unexpected extensions; adapter not applicable')
    require(all(m.get('extensions')=={'KHR_materials_unlit':{}} for m in d['materials']),'Unsupported material extension')
    original=json.loads(json.dumps(d));d.pop('extensionsUsed')
    for m in d['materials']:m.pop('extensions')
    j=json.dumps(d,separators=(',',':'),allow_nan=False).encode();j+=b' '*((-len(j))%4)
    dest.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(j)+len(a.buf))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(a.buf),b'BIN\0')+a.buf)
    b=read_glb(dest)
    require(a.buf==b.buf and original['accessors']==b.doc['accessors'] and original['bufferViews']==b.doc['bufferViews'] and np.array_equal(a.p,b.p) and np.array_equal(a.f,b.f),'Adapter changed geometry or binary')
    return dict(analysis_only=True,source_sha256=digest(src),derived_sha256=digest(dest),binary_unchanged=True,accessors_unchanged=True)
def modules(s):
    sys.path.insert(0,str(s))
    from mesh import Raster,basis,stats
    from views import View
    return Raster(),basis,stats,View
def view_obj(path,entry,V):
    with Image.open(path) as im:
        im=ImageOps.exif_transpose(im).copy()
    return V(entry,im,SimpleNamespace(scale=None,align=None,threshold=10,background=None,depth_offset=32768,depth_scale=54500,cameras=None,depth=None),None,None)
def projected(m,v,raster):
    q=v.project(m.p);depth=raster(q,m.f,v.mask.shape);rgb=raster(q,m.f,v.mask.shape,m.c*255)
    mask=np.isfinite(depth);target=v.mask
    iou=float((mask&target).sum()/max(1,(mask|target).sum()))
    common=mask&target
    mae=float(np.abs(rgb[common].astype(float)-v.rgb[common]).mean()) if common.any() else None
    overlay=v.rgb.copy();overlay[mask&~target]=[215,58,44];overlay[target&~mask]=[28,110,221]
    return dict(iou=iou,missing_pixels=int((target&~mask).sum()),excess_pixels=int((mask&~target).sum()),common_rgb_mae=mae),rgb,depth,overlay
def tile(img):return ImageOps.contain(img,(300,300))
def board(rows,path,headers,labels=None):
    out=Image.new('RGB',(len(headers)*320,30+len(rows)*330),'#f4f3ef');draw=ImageDraw.Draw(out)
    for i,h in enumerate(headers):draw.text((i*320+10,9),h,fill='#172f39')
    for j,row in enumerate(rows):
        for i,img in enumerate(row):
            if not isinstance(img,Image.Image):img=Image.fromarray(img)
            im=tile(img.convert('RGB'));out.paste(im,(i*320+(320-im.width)//2,30+j*330+(300-im.height)//2))
        draw.text((10,332+j*330),labels[j] if labels else f'View {j+1}',fill='#172f39')
    out.save(path)
def inspect_run(r,sub,s,kit):
    raster,basis,stats,V=modules(s)
    m=read_glb(sub/'model/model.glb');d=read(sub/'model/cameras.json');out=r/'inspection'/sub.name;out.mkdir(parents=True,exist_ok=False)
    rows=[];records=[];cams=[];ns=out/'ns26';eligible=True
    for e in d['views']:
        f=sub/'inputs'/(e['id']+'.png');v=view_obj(f,e,V);rec,rgb,z,ov=projected(m,v,raster);rec['view']=e['id'];records.append(rec);rows.append([v.rgb,rgb,ov])
        folder=out/e['id'];folder.mkdir();Image.fromarray(v.rgb).save(folder/'reference.png');Image.fromarray(rgb).save(folder/'source.png');Image.fromarray(ov).save(folder/'overlay.png')
        np.savez_compressed(folder/'source_depth.npz',depth=np.where(np.isfinite(z),z,np.nan).astype('f4'))
        # NS26 cutout assumes same constant background 230; avoid on alpha or different backgrounds.
        rim=np.concatenate([v.rgb[0],v.rgb[-1],v.rgb[:,0],v.rgb[:,-1]],axis=0)
        if v.method!='flat background' or not np.all(rim==230):eligible=False
        cams.append(v.camera())
    board(rows,out/'matched.png',['Reference (nominal)','Source model','Red excess / blue missing'],[f'{e["id"]} / yaw {e["azimuth_deg"]:g} deg' for e in d['views']])
    info=dict(source_sha256=digest(sub/'model/model.glb'),measurements=records,mesh=stats(m.p,m.f),target_depth=None,authorized=False,ns26='not requested')
    if kit:
        k=Path(kit).resolve();k=k/'kit' if (k/'kit/negative_space_ns26.py').is_file() else k
        if not eligible:info['ns26']='withheld: packet requires suitable common flat RGB background; direct diagnostics saved'
        elif not (k/'negative_space_ns26.py').is_file():info['ns26']='unavailable: kit file missing'
        else:
            try:
                inp=ns/'inputs';(inp/'art').mkdir(parents=True);(inp/'source').mkdir()
                adapter=inspection_copy(sub/'model/model.glb',inp/'subject.glb')
                for cam in cams:
                    id=cam['id'];src=out/id;shutil.copyfile(src/'reference.png',inp/'art'/f'{id}.png');shutil.copyfile(src/'source.png',inp/'source'/f'{id}.png');shutil.copyfile(src/'source_depth.npz',inp/'source'/f'{id}.npz')
                write(inp/'cameras.json',dict(background_rgb=[230,230,230],views=cams))
                write(ns/'packet.json',dict(schema='artwork-inspection-packet-v1',view_ids=[v['id'] for v in cams],files={p.relative_to(ns).as_posix():digest(p) for p in inp.rglob('*') if p.is_file()}))
                write(ns/'adapter.json',adapter);logs=[]
                info['kit_code_sha256']={p.name:digest(p) for p in k.glob('*.py') if p.name.startswith('negative_space') or p.name=='controlled_skinning_glb.py'}
                for cmd in (['overview'],['topology','--precision']):
                    proc=subprocess.run([sys.executable,str(k/'negative_space_ns26.py'),'--packet',str(ns),*cmd],capture_output=True,text=True,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','OPENBLAS_NUM_THREADS':'1'},check=False)
                    logs.append(dict(command=cmd,returncode=proc.returncode,stdout=proc.stdout,stderr=proc.stderr))
                    require(proc.returncode==0,'NS.26 refused compatibility/packet; inspect logs')
                info['ns26']='actual overview and topology receipts complete; source-only, no authorization'
            except Exception as e:info['ns26']='withheld: '+str(e)
            if 'logs' in locals():write(out/'ns26-execution.json',logs)
    write(out/'report.json',info);return info
def compare_run(r,b,c,h,s):
    raster,basis,stats,V=modules(s);m0=read_glb(b/'model/model.glb');m1=read_glb(c/'model/model.glb')
    out=r/'evaluation';out.mkdir()
    rows={}
    for kind,entries in [('fit',[(b/'inputs'/(e['id']+'.png'),e) for e in read(b/'model/cameras.json')['views']]),('holdout',[(resolve(r,a['raw']),dict(id=a['view'],azimuth_deg=a['yaw'])) for a in h])]:
        recs=[]
        for p,e in entries:
            v=view_obj(p,e,V);a,_,_,_=projected(m0,v,raster);z,_,_,_=projected(m1,v,raster);recs.append(dict(view=e['id'],baseline=a,candidate=z))
        rows[kind]=dict(views=recs,baseline_mean=float(np.mean([x['baseline']['iou'] for x in recs])),candidate_mean=float(np.mean([x['candidate']['iou'] for x in recs])))
    t0=stats(m0.p,m0.f);t1=stats(m1.p,m1.f);topo=t1['components']==t0['components'] and all(t1[k]<=t0[k] for k in ('boundary_edges','nonmanifold_edges','zero_area_faces'))
    fitgain=rows['fit']['candidate_mean']-rows['fit']['baseline_mean'];hg=rows['holdout']['candidate_mean']-rows['holdout']['baseline_mean']
    return dict(baseline=b.name,candidate=c.name,baseline_seal_sha256=digest(b/'seal.json'),candidate_seal_sha256=digest(c/'seal.json'),rows=rows,fit_gain=fitgain,holdout_gain=hg,topology=[t0,t1],topology_guard=topo,screen_pass=bool(topo and fitgain>=-.005 and hg>=.005),physical_repair_authorized=False,note='Nominal reference consistency only, not measured geometry; visual review also required.')
def deliver_run(r,b,c,s,frames,delivery):
    raster,basis,stats,V=modules(s);m0=read_glb(b/'model/model.glb');m1=read_glb(c/'model/model.glb')
    both=np.concatenate([m0.p,m1.p]);center=(both.max(0)+both.min(0))/2;radius=float(np.linalg.norm(both-center,axis=1).max());scale=280/max(radius,1e-6);size=640
    def image(m,yaw,pitch,mode='rgb'):
        R=basis(yaw,pitch);q=(m.p-center)@R.T;q[:,:2]=q[:,:2]*scale+size/2
        if mode=='clay':
            light=np.array([-.4,-.55,.73]);light=light/np.linalg.norm(light);light=light@R
            color=np.tile(np.clip(154+70*(m.n@light),0,255)[:,None],(1,3))
        else:color=m.c*255
        im=Image.fromarray(raster(q,m.f,(size,size),color))
        if mode=='wire':
            # Visible face edges approximate: sample midpoint first-hit depth and suppress occluded edges.
            z=raster(q,m.f,(size,size));edges=np.unique(np.sort(np.concatenate([m.f[:,[0,1]],m.f[:,[1,2]],m.f[:,[2,0]]]),axis=1),axis=0);mid=q[edges].mean(1);u=np.clip(mid[:,0].astype(int),0,size-1);v=np.clip(mid[:,1].astype(int),0,size-1);visible=mid[:,2]>=z[v,u]-2/scale;draw=ImageDraw.Draw(im)
            for i,j in edges[visible]:draw.line([tuple(q[i,:2]),tuple(q[j,:2])],fill=(32,51,57),width=1)
        return im
    rows=[]
    for az in (0,45,90,135,180,225,270,315):rows.append([image(m0,az,0),image(m1,az,0)])
    board(rows,delivery/'comparison.png',['Before','Delivered'],[f'Yaw {x} deg' for x in (0,45,90,135,180,225,270,315)])
    board([[image(m0,35,18,'clay'),image(m1,35,18,'clay')],[image(m0,35,18,'wire'),image(m1,35,18,'wire')]],delivery/'clay-wireframe.png',['Before (clay / wire)','Delivered (clay / wire)'],['Clay / yaw 35 deg','Wireframe / yaw 35 deg'])
    import subprocess
    for name,m in [('before',m0),('after',m1)]:
        cmd=['ffmpeg','-v','error','-f','rawvideo','-pixel_format','rgb24','-video_size','640x640','-framerate',str(frames/6),'-i','-','-c:v','libx264','-threads','2','-crf','19','-pix_fmt','yuv420p','-movflags','+faststart',str(delivery/(name+'_turntable.mp4'))]
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
        try:
            for i in range(frames):proc.stdin.write(image(m,360*i/frames,0).tobytes())
        finally:proc.stdin.close()
        require(proc.wait()==0,'FFmpeg failed')
    # Contact sheet names every reserved request, including failed/rejected slots.
    items=read(r/'manifest.json')['attempts'];contact=Image.new('RGB',(800,220*((len(items)+3)//4)),'#f4f3ef');d=ImageDraw.Draw(contact)
    for i,x in enumerate(items):
        left=200*(i%4);top=220*(i//4)
        if x.get('raw'):
            with Image.open(resolve(r,x['raw'])) as raw:
                im=ImageOps.contain(ImageOps.exif_transpose(raw).convert('RGB'),(180,178))
            contact.paste(im,(left+(200-im.width)//2,top+8+(178-im.height)//2))
        d.text((left+8,top+190),f"{x['id']} {x['view']} {x['status']}",fill='#173640')
        d.text((left+8,top+204),f"{x['role']} / {x['yaw']:g} deg",fill='#173640')
    contact.save(delivery/'references.png')
    shutil.copyfile(b/'model/model.glb',delivery/'original.glb');shutil.copyfile(c/'model/model.glb',delivery/'model.glb')
    read_glb(delivery/'model.glb');write(delivery/'render_settings.json',dict(center=center.tolist(),pixels_per_unit=scale,frames=frames,fps=frames/6,resolution=[640,640],same_framing=True))
    write(delivery/'mesh_audit.json',dict(original=stats(m0.p,m0.f),delivered=stats(m1.p,m1.f),physical_accuracy=None,self_intersection_tested=False,print_ready=None))
