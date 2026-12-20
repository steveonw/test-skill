"""End-to-end synthetic two-view Lab + bundled Studio test, no private inputs."""
from pathlib import Path
import json, os, subprocess, sys, tempfile, zipfile
from PIL import Image, ImageDraw

def main():
    lab=Path(__file__).resolve().with_name('lab.py')
    with tempfile.TemporaryDirectory(prefix='cpu3d-studio-smoke-') as tmp:
        t=Path(tmp);r=t/'run'
        def invoke(*args):
            p=subprocess.run([sys.executable,'-B',str(lab),*map(str,args)],capture_output=True,text=True,
                env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'})
            if p.returncode: raise RuntimeError(str(args)+'\n'+p.stdout+'\n'+p.stderr)
            print(args[0],p.stdout.strip().splitlines()[-1] if p.stdout.strip() else 'OK',flush=True)
        for name,box,color in [('front',(29,15,99,113),(155,73,48)),('right',(38,15,90,113),(152,70,46))]:
            im=Image.new('RGB',(128,128),(230,230,230));ImageDraw.Draw(im).ellipse(box,fill=color);im.save(t/(name+'.png'))
        invoke('init',r,'--prompt','Synthetic ellipsoid integration fixture, not user artwork','--budget',4)
        invoke('request',r,'R00','--role','anchor','--source','fixture','--yaw',0,'--purpose','Synthetic front')
        invoke('ingest',r,'A01',t/'front.png')
        invoke('review',r,'A01','accept','--note','Synthetic front fixture only')
        (r/'design_ledger.md').write_text('Known synthetic ellipsoid fixture. Test only; no artistic conclusion.')
        invoke('request',r,'R02','--role','fit','--source','fixture','--yaw',90,'--purpose','Synthetic side')
        invoke('ingest',r,'A02',t/'right.png')
        invoke('review',r,'A02','accept','--note','Synthetic side fixture only')
        # No --studio: require auto-discovery of the bundled Studio.
        invoke('build',r,'baseline','--resolution',56)
        cmd=json.loads((r/'builds/baseline/command.json').read_text())
        expected=lab.parent.parent/'dependencies/reference-to-3d-studio/scripts/reconstruct.py'
        assert Path(cmd[1]).resolve()==expected.resolve(), 'Reconstruction failed to use bundled Studio'
        invoke('inspect',r,'baseline')
        invoke('deliver',r,'--model','baseline','--reason','Synthetic portability integration test only','--frames',12)
        report=json.loads((r/'builds/baseline/model/report.json').read_text())
        m=report['mesh']
        assert m['vertices']>0 and m['triangles']>0 and m['components']==1
        assert m['boundary_edges']==m['nonmanifold_edges']==m['zero_area_faces']==0
        p=r/'delivery/model.glb';assert p.is_file() and p.stat().st_size>1000
        with zipfile.ZipFile(r/'delivery/evidence.zip') as z: assert z.testzip() is None
        assert (r/'delivery/before_turntable.mp4').stat().st_size>0
        print('Mesh:',m)
        print('PASS: bundled Studio autodetection, image ledger, reconstruction, GLB, inspection, turntable, evidence ZIP.')
if __name__=='__main__':main()
