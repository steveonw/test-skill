"""Synthetic smoke test; never represents a user model or real visual review."""
import json, struct, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from scipy.spatial import ConvexHull
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'hybrid'))
from cuff_loft import rounded_sweep_field,section_segments,section_field,blend_sections,collapse_local_edge

def write_glb(path,p,f):
    arrays=[p.astype('<f4'),p.astype('<f4')/np.linalg.norm(p,axis=1,keepdims=True).astype('<f4'),np.full(p.shape,.35,'<f4'),f.astype('<u4').ravel()]
    data=b'';views=[];access=[]
    for i,a in enumerate(arrays):
        n=a.nbytes;views.append({'buffer':0,'byteOffset':len(data),'byteLength':n})
        access.append({'bufferView':i,'componentType':5126 if i<3 else 5125,'count':len(a),'type':'VEC3' if i<3 else 'SCALAR'})
        data+=a.tobytes()
    d={'asset':{'version':'2.0'},'buffers':[{'byteLength':len(data)}],'bufferViews':views,'accessors':access,
       'nodes':[{'mesh':0}],'scenes':[{'nodes':[0]}],'scene':0,'meshes':[{'primitives':[{'attributes':{'POSITION':0,'NORMAL':1,'COLOR_0':2},'indices':3}]}]}
    jb=json.dumps(d,separators=(',',':')).encode();jb+=b' '*(-len(jb)%4)
    path.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(jb)+len(data))+struct.pack('<I4s',len(jb),b'JSON')+jb+struct.pack('<I4s',len(data),b'BIN\0')+data)

def run(*args, ok=True):
    proc=subprocess.run([sys.executable,str(ROOT/'artist_review.py'),*map(str,args)],capture_output=True,text=True)
    assert (proc.returncode==0)==ok,(args,proc.stdout,proc.stderr)
    return proc

def main():
    p=np.array([[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]],float)
    f=ConvexHull(p).simplices.copy()
    tri=p[f]
    bad=(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])*tri.mean(1)).sum(1)<0
    f[bad]=f[bad][:,[0,2,1]]
    section=section_segments(p,f,.25); xs=np.linspace(-1.2,1.2,41)
    sf=section_field(section,xs,xs);assert sf[20,20]>0 and sf[0,0]<0
    field=rounded_sweep_field(np.array([0,3]),0,0,[[-1,1],[0,0],[1,1]],[.2,.3,.2],[.2,.3,.2])
    assert field[0]>0 and field[1]<0
    assert np.allclose(blend_sections([1,1],[2,2],[0,1]),[1,2])
    _,g=collapse_local_edge(p,f,0,2,[[-.1,-.1,-.1],[1.1,1.1,.1]],1.5);assert len(g)==len(f)-2
    with tempfile.TemporaryDirectory() as td:
        t=Path(td)
        write_glb(t/'source.glb',p,f)
        q=p.copy();q[0,0]=1.10;write_glb(t/'candidate.glb',q,f)
        q[1,0]=-1.10;write_glb(t/'outscope.glb',q,f)
        (t/'box.json').write_text(json.dumps([[.6,-.2,-.2],[1.2,.2,.2]]))
        (t/'scores.json').write_text(json.dumps({'screen_pass':False,'fixture':True}))
        (t/'review.txt').write_text('SYNTHETIC smoke-test fixture; no actual artistic visual claim.')
        run('plan','--source',t/'source.glb','--bounds',t/'box.json','--intent','fixture','--assumptions','fixture','--out',t/'plan.json')
        common=['--source',t/'source.glb','--plan',t/'plan.json','--scores',t/'scores.json']
        run('audit',*common,'--candidate',t/'candidate.glb','--out',t/'audit.json')
        assert json.loads((t/'audit.json').read_text())['geometry_guard_pass']
        options=['--choose','candidate','--authorized-artistic','--attest-reviewed','--reason','synthetic test only','--limitations','not real art','--visual-review',t/'review.txt']
        run('select',*common,'--candidate',t/'candidate.glb','--audit',t/'audit.json',*options,'--out',t/'selected')
        result=json.loads((t/'selected/decision.json').read_text())
        assert result['selection']=='candidate' and result['reference_screen']['reported_screen_pass'] is False and result['physical_repair_authorized'] is False
        assert (t/'selected/model.glb').read_bytes()==(t/'candidate.glb').read_bytes()
        run('audit',*common,'--candidate',t/'outscope.glb','--out',t/'bad.json')
        assert not json.loads((t/'bad.json').read_text())['geometry_guard_pass']
        run('select',*common,'--candidate',t/'outscope.glb','--audit',t/'bad.json',*options,'--out',t/'refused',ok=False)
        assert not (t/'refused').exists()
        run('select',*common,'--candidate',t/'candidate.glb','--audit',t/'audit.json',*[a for a in options if a!='--authorized-artistic'],'--out',t/'unauthorized',ok=False)
    print('PASS: source sections, rounded sweep, blend, local link collapse, scoped GLB guard, failed-screen artistic selection, out-of-scope and unauthorized selection refusal.')

if __name__=='__main__':main()
