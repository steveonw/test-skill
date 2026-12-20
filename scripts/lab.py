"""Cooperative orchestration; images are produced by the operator, not this CLI."""
from pathlib import Path
from hashlib import sha256
import argparse, json, math, os, re, shutil, subprocess, sys, zipfile
from PIL import Image, ImageOps

def digest(p):
    h=sha256()
    with Path(p).open('rb') as f:
        for block in iter(lambda:f.read(1<<20),b''):h.update(block)
    return h.hexdigest()
def read(p):return json.loads(Path(p).read_text())
def write(p,d):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_name(p.name+'.tmp')
    tmp.write_text(json.dumps(d,sort_keys=True,indent=2,allow_nan=False)+'\n');os.replace(tmp,p)
def require(ok,msg):
    if not ok:raise ValueError(msg)
def ident(x):
    require(re.fullmatch('[A-Za-z][A-Za-z0-9_-]{0,31}',x),'Invalid identifier');return x
def resolve(r,rel):
    p=(r/rel).resolve()
    require(p.is_relative_to(r.resolve()),'Path outside run');return p
def manifest(r):
    d=read(r/'manifest.json')
    require(d['schema']=='cpu3d-lab-v1' and 4<=d['budget']<=20 and len(d['attempts'])<=d['budget'],'Bad manifest or budget')
    require(digest(r/'original_prompt.txt')==d['prompt_sha256'],'Prompt changed')
    ids=[]
    for i,a in enumerate(d['attempts'],1):
        require(a['id']==f'A{i:02d}','Attempt sequence changed');ids.append(a['id'])
        if a.get('raw'):
            require(digest(resolve(r,a['raw']))==a['sha256'],'Raw image changed: '+a['id'])
        require(digest(resolve(r,a['prompt_path']))==a['prompt_sha256'],'Request prompt changed')
    if d['anchor']:
        a=next((a for a in d['attempts'] if a['id']==d['anchor']['id']),None)
        require(a and a['status']=='accepted' and a['role']=='anchor' and a['sha256']==d['anchor']['sha256'],'Anchor lock mismatch')
    return d
def accepted(d):return [a for a in d['attempts'] if a['status']=='accepted']
def get(d,id):
    return next((a for a in d['attempts'] if a['id']==id),None)
def fit(d):
    return [a for a in accepted(d) if a['role'] in ('anchor','fit') and a['kind']=='full' and a['pitch']==0]
def holdout(d):return [a for a in accepted(d) if a['role']=='holdout' and a['kind']=='full' and a['pitch']==0]
def studio_path(p=None):
    if p:
        s=Path(p).resolve()
        if (s/'scripts/reconstruct.py').is_file():s=s/'scripts'
    elif (Path(__file__).resolve().parents[1]/'dependencies/reference-to-3d-studio/scripts/reconstruct.py').is_file():
        s=Path(__file__).resolve().parents[1]/'dependencies/reference-to-3d-studio/scripts'
    else:
        root=Path(os.environ.get('CODEX_HOME',str(Path.home()/'.codex')))/'skills/remote-skills'
        matches=[]
        for f in root.glob('skill-*/SKILL.md'):
            if re.search(r'^name:\s*["\']?reference-to-3d-studio["\']?\s*$',f.read_text(),re.M):matches.append(f.parent/'scripts')
        require(len(matches)==1,'Supply --studio; active Reference-to-3D Studio not uniquely found')
        s=matches[0]
    require(all((s/x).is_file() for x in ('reconstruct.py','views.py','mesh.py','raster.cpp')),'Invalid Studio path')
    return s
def init(a,r):
    require(4<=a.budget<=20,'Budget 4–20')
    require(a.prompt.strip(),'Empty prompt');r.mkdir(parents=True,exist_ok=False)
    (r/'original_prompt.txt').write_text(a.prompt+'\n')
    write(r/'manifest.json',dict(schema='cpu3d-lab-v1',budget=a.budget,anchor=None,attempts=[],prompt_sha256=digest(r/'original_prompt.txt')))
def request(a,r,d):
    ident(a.view);require(not (r/'delivery').exists(),'Run delivered; start a new run');require(a.purpose.strip(),'Purpose required')
    require(len(d['attempts'])<d['budget'],'Image request budget exhausted, including failures/retries')
    require(math.isfinite(a.yaw) and math.isfinite(a.pitch) and -90<=a.pitch<=90,'Invalid angles')
    require(a.role!='fit' or a.kind=='full' and a.pitch==0,'Only full level fit views supported')
    require(a.role=='anchor' or d['anchor'],'Lock the anchor before requesting subsequent references')
    require(a.role!='anchor' or not d['anchor'],'Anchor already locked')
    require(not any(x['view']==a.view and x['status'] not in ('rejected','failed') for x in d['attempts']),'View already pending/accepted; retry only a rejected/failed view')
    yaw=a.yaw%360
    if a.role in ('fit','holdout') and a.kind=='full' and a.pitch==0:
        require(not any(x['kind']=='full' and x['pitch']==0 and x['yaw']==yaw and x['role'] in ('fit','holdout','anchor') and x['status'] not in ('rejected','failed') for x in d['attempts']),'Duplicate camera role/angle')
    if a.role=='anchor' and a.kind=='full':require(yaw==0 and a.pitch==0,'Full anchor is direct front; use --kind hero otherwise')
    n=len(d['attempts'])+1;id=f'A{n:02d}';p=r/'requests'/id;p.mkdir(parents=True)
    anchor=d['anchor'];src=r/'original_prompt.txt';context=src.read_text().strip()
    ledger=(r/'design_ledger.md').read_text().strip() if (r/'design_ledger.md').exists() else ''
    text=f"""Request {id} / {a.view} / {a.role} / {a.kind}
Original design: {context}
Purpose: {a.purpose}
"""
    if anchor:
        text+=f"""ATTACH frozen anchor image {anchor['raw']} (SHA256 {anchor['sha256']}); use it as the design authority. Preserve identity and the exact pose. Move only the camera.
Nominal yaw: {yaw:g} degrees, elevation {a.pitch:g} degrees; at 0 front, at 90 right side (front points screen right), 180 rear, 270 left. Do not mirror side-specific details.
Design ledger: {ledger}
"""
    else:text+="Generate one original master design reference; full direct front unless a supplied hero anchor. Center the intact subject at a stable scale.\n"
    text+="Keep same silhouette-defining proportions, colors, costume, accessories, asymmetry and deliberate gaps. Use near-orthographic framing, readable diffuse lighting, uniform neutral background, ample margins, no text/collage, crop only if expressly requested. Do not invent hidden facts; record uncertainty separately. Return ONE image.\n"
    f=p/'prompt.txt';f.write_text(text)
    rec=dict(id=id,view=a.view,role=a.role,source=a.source,kind=a.kind,yaw=yaw,pitch=a.pitch,purpose=a.purpose,status='reserved',
             prompt_path=str(f.relative_to(r)),prompt_sha256=digest(f),parent_anchor=anchor['sha256'] if anchor else None,depth_evidence='unavailable_not_certified')
    d['attempts'].append(rec);write(r/'manifest.json',d)
    print(text+'\nRemaining slots: '+str(d['budget']-len(d['attempts'])))
def ingest(a,r,d):
    x=get(d,a.id);require(x and x['status']=='reserved','Needs a reserved attempt')
    if x['source']=='generated' and x['role']!='anchor':require(a.attached_anchor_sha==x['parent_anchor'],'Declare frozen anchor image was attached (not proof of conditioning)')
    src=Path(a.image);require(src.is_file(),'Missing raw image')
    with Image.open(src) as im:
        require(im.format in ('PNG','JPEG','WEBP','TIFF') and 0<im.width*im.height<=25_000_000,'Unsupported/oversized image')
        ext={'PNG':'.png','JPEG':'.jpg','WEBP':'.webp','TIFF':'.tif'}[im.format];size=list(im.size);im.verify()
    p=r/'raw'/(x['id']+ext);p.parent.mkdir(exist_ok=True);require(not p.exists(),'Raw already exists');shutil.copyfile(src,p)
    x.update(raw=str(p.relative_to(r)),sha256=digest(p),size=size,status='imported',declared_attached_anchor_sha=a.attached_anchor_sha)
    if a.tool_note:x['tool_note']=a.tool_note
    write(r/'manifest.json',d)
def review(a,r,d):
    x=get(d,a.id);require(x and x['status'] in ('imported','reserved'),'Review needs imported or reserved attempt')
    require(a.note.strip(),'QC note required')
    if a.action=='accept':
        require(x['status']=='imported','No image to accept')
        require(not any(y['sha256']==x['sha256'] for y in accepted(d)),'Identical bytes duplicate another accepted reference')
        if x['role']=='anchor':
            require(not d['anchor'],'Anchor locked');d['anchor']={k:x[k] for k in ('id','raw','sha256')}
        x['status']='accepted'
    else:x['status']='rejected' if x['status']=='imported' else 'failed'
    x['qc_note']=a.note;write(r/'manifest.json',d)
def pins(r,items):
    for p,h in items.items():require(digest(resolve(r,p))==h,'Frozen file changed: '+p)
def freeze_build(r,d,label,s,res):
    require(d['anchor'] and (r/'design_ledger.md').is_file() and (r/'design_ledger.md').stat().st_size>0,'Lock reference and write design_ledger.md')
    require(not (r/'comparison.json').exists() and not (r/'comparison-start.json').exists(),'Holdouts exposed; no further builds in same run')
    require(not (r/'delivery').exists(),'Run delivered; start a new run')
    require(40<=res<=512,'Studio resolution outside range')
    f=sorted(fit(d),key=lambda x:x['yaw']);require(len(f)>=2 and max(abs(math.sin(math.radians(x['yaw']-y['yaw']))) for x in f for y in f)>=.25,'Need two nonparallel level directions')
    require(len({x['yaw'] for x in f})==len(f),'Duplicate level directions')
    require(label=='baseline' or (r/'builds/baseline/seal.json').exists(),'Build baseline first')
    sub=r/'builds'/ident(label);sub.mkdir(parents=True,exist_ok=False);inputs=sub/'inputs';inputs.mkdir()
    for a in f:
        with Image.open(resolve(r,a['raw'])) as im:
            ImageOps.exif_transpose(im).save(inputs/(a['view']+'.png'))
    hashes={str(p.relative_to(r)):digest(p) for p in sorted(inputs.glob('*.png'))}
    shutil.copyfile(r/'design_ledger.md',sub/'design_ledger_frozen.md')
    hashes[str((sub/'design_ledger_frozen.md').relative_to(r))]=digest(sub/'design_ledger_frozen.md')
    doc=dict(label=label,fit=[dict(view=x['view'],id=x['id'],yaw=x['yaw'],raw_sha256=x['sha256']) for x in f],inputs=hashes,
             declared_holdouts=[x['id'] for x in holdout(d)],holdout_sha256={x['id']:x['sha256'] for x in holdout(d)},anchor=d['anchor'],manifest_sha256=digest(r/'manifest.json'),ledger_sha256=digest(r/'design_ledger.md'),
             studio={x:digest(s/x) for x in ('reconstruct.py','views.py','mesh.py','raster.cpp')},resolution=res,
             evidence='nominal level image fit, no metric depth')
    write(sub/'frozen.json',doc)
    cmd=[sys.executable,str(s/'reconstruct.py'),str(inputs),'--out',str(sub/'model'),'--views',','.join(x['view'] for x in f),'--angles',','.join(str(x['yaw']) for x in f),'--resolution',str(res),'--formats','glb,obj','--frames','0']
    write(sub/'command.json',cmd)
    with (sub/'build.log').open('w') as out:subprocess.run(cmd,stdout=out,stderr=subprocess.STDOUT,check=True,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'1'})
    from render_lab import read_glb
    read_glb(sub/'model/model.glb')
    files={str(p.relative_to(r)):digest(p) for p in sorted((sub/'model').iterdir()) if p.is_file()}
    files[str((sub/'frozen.json').relative_to(r))]=digest(sub/'frozen.json')
    files[str((sub/'command.json').relative_to(r))]=digest(sub/'command.json')
    write(sub/'seal.json',files)
    print('Frozen build',label,read(sub/'model/report.json')['mesh'])
    return sub
def build_checked(r,label):
    sub=r/'builds'/ident(label);pins(r,read(sub/'seal.json'));pins(r,read(sub/'frozen.json')['inputs']);return sub
def inspect(a,r,d,s):
    from render_lab import inspect_run
    sub=build_checked(r,a.label);result=inspect_run(r,sub,s,a.kit);pins(r,read(sub/'seal.json'));print(json.dumps(result,indent=2))
def compare(a,r,d,s):
    from render_lab import compare_run
    require(a.baseline=='baseline' and a.candidate!='baseline','Compare baseline and candidate')
    require(not (r/'comparison-start.json').exists(),'Comparison already started; holdouts cannot be reused as fresh')
    b=build_checked(r,a.baseline);c=build_checked(r,a.candidate)
    # Eligible holdouts must be reserved, accepted and frozen in both fits.
    h0=set(read(b/'frozen.json')['declared_holdouts']);h1=set(read(c/'frozen.json')['declared_holdouts'])
    h=[x for x in holdout(d) if x['id'] in h0&h1 and x['sha256']==read(b/'frozen.json')['holdout_sha256'].get(x['id'])==read(c/'frozen.json')['holdout_sha256'].get(x['id'])]
    require(h,'No pre-frozen complete level holdout; retain baseline')
    write(r/'comparison-start.json',dict(baseline=a.baseline,candidate=a.candidate,holdouts=[x['id'] for x in h],sealed_baseline=read(b/'seal.json'),sealed_candidate=read(c/'seal.json')))
    report=compare_run(r,b,c,h,s)
    write(r/'comparison.json',report);print(json.dumps(report,indent=2))
def deliver(a,r,d,s):
    from render_lab import deliver_run
    b=build_checked(r,'baseline');c=build_checked(r,a.model)
    require(a.reason.strip(),'Explicit visual decision/limitations required')
    for sub in {b,c}:
        q=read(r/'inspection'/sub.name/'report.json')
        require(q['source_sha256']==digest(sub/'model/model.glb'),'Inspection report does not match selected model')
    require(12<=a.frames<=120,'Frames 12–120 (6-second video)')
    if a.model!='baseline':
        q=read(r/'comparison.json');require(q['candidate']==a.model and q['screen_pass'] and q['baseline_seal_sha256']==digest(b/'seal.json') and q['candidate_seal_sha256']==digest(c/'seal.json'),'Candidate not screened; retain baseline')
    # Baseline-only deliveries still evaluate any pre-frozen complete level review views.
    if a.model=='baseline' and not (r/'comparison-start.json').exists():
        frozen=read(b/'frozen.json');h=[x for x in holdout(d) if x['sha256']==frozen['holdout_sha256'].get(x['id'])]
        if h:
            from render_lab import compare_run
            write(r/'comparison-start.json',dict(baseline='baseline',candidate=None,holdouts=[x['id'] for x in h],sealed_baseline=read(b/'seal.json')))
            q=compare_run(r,b,b,h,s);q['candidate']=None;q['note']='Baseline-only final holdout consistency, no candidate, no physical truth';write(r/'baseline_holdout.json',q)
    delivery=r/'delivery';delivery.mkdir(exist_ok=False)
    deliver_run(r,b,c,s,a.frames,delivery)
    write(delivery/'decision.json',dict(model=a.model,reason=a.reason,status='baseline_approximation' if a.model=='baseline' else 'screened_artistic_approximation',physical_repair_authorized=False,source_sha256=digest(b/'model/model.glb'),delivered_sha256=digest(delivery/'model.glb'),budget=d['budget'],requests_used=len(d['attempts'])))
    (delivery/'findings.md').write_text(f"# CPU3D experimental delivery\n\n{a.reason}\n\nExport: {a.model} (approximate image-based geometry, not an authorized metric repair). {len(d['attempts'])}/{d['budget']} image slots reserved. Pose, hidden surfaces and physical scale may be inferred. Source retained. NS.32 physical brush not run: default lab has no certified target range. See diagnostics, comparison if present, decision and original build.\n")
    (delivery/'replay.md').write_text('Replay from original_prompt.txt, raw imagery, manifest and frozen build inputs. Use matching installed CPU3D Prompt-to-Model Lab and Reference-to-3D Studio; command.json records reconstruction arguments (adjust paths to extracted archive), frozen.json records hashes and resolution. Generated image randomness is not replayable. Compare full SHA256SUMS; model and video replay bytes may depend on tools/platform.\n')
    pins(r,read(b/'seal.json'));pins(r,read(c/'seal.json'))
    files=[]
    for p in sorted(r.rglob('*')):
        require(not p.is_symlink(),'Refuse symlink in evidence archive')
        if p.is_file() and p.name not in ('SHA256SUMS','evidence.zip','.lab-lock') and not p.name.endswith('.tmp'):files.append(p)
    sums=r/'SHA256SUMS';sums.write_text(''.join(digest(p)+'  '+p.relative_to(r).as_posix()+'\n' for p in files))
    with zipfile.ZipFile(delivery/'evidence.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in files+[sums]:z.write(p,p.relative_to(r).as_posix())
    with zipfile.ZipFile(delivery/'evidence.zip') as z:
        require(z.testzip() is None,'Archive corrupt')
        for p in files:require(sha256(z.read(p.relative_to(r).as_posix())).hexdigest()==digest(p),'Archive mismatch')
    print('Delivery:',delivery)
def main():
    p=argparse.ArgumentParser(description=__doc__);sp=p.add_subparsers(dest='cmd',required=True)
    def sub(n):
        a=sp.add_parser(n);a.add_argument('run',type=Path);return a
    a=sub('init');a.add_argument('--prompt',required=True);a.add_argument('--budget',type=int,default=20)
    a=sub('request');a.add_argument('view');a.add_argument('--role',choices=['anchor','fit','holdout','review','targeted'],required=True);a.add_argument('--source',choices=['generated','user','fixture','measured'],required=True);a.add_argument('--kind',choices=['full','hero','crop'],default='full');a.add_argument('--yaw',type=float,required=True);a.add_argument('--pitch',type=float,default=0);a.add_argument('--purpose',required=True)
    a=sub('ingest');a.add_argument('id');a.add_argument('image');a.add_argument('--attached-anchor-sha');a.add_argument('--tool-note')
    a=sub('review');a.add_argument('id');a.add_argument('action',choices=['accept','reject']);a.add_argument('--note',required=True)
    sub('status')
    a=sub('build');a.add_argument('label');a.add_argument('--resolution',type=int,default=192);a.add_argument('--studio')
    a=sub('inspect');a.add_argument('label');a.add_argument('--kit');a.add_argument('--studio')
    a=sub('compare');a.add_argument('baseline');a.add_argument('candidate');a.add_argument('--studio')
    a=sub('deliver');a.add_argument('--model',default='baseline');a.add_argument('--reason',required=True);a.add_argument('--frames',type=int,default=72);a.add_argument('--studio')
    a=p.parse_args();r=a.run.resolve()
    try:
        if a.cmd=='init':init(a,r);return
        # Serialize cooperating invocations; never overwrite user inputs.
        lock=r/'.lab-lock'
        with lock.open('x') as f:f.write(str(os.getpid()))
        try:
            d=manifest(r)
            require(a.cmd=='status' or not (r/'delivery/decision.json').exists(),'Run already delivered; preserve frozen archive and start a new run')
            if a.cmd=='request':request(a,r,d)
            elif a.cmd=='ingest':ingest(a,r,d)
            elif a.cmd=='review':review(a,r,d)
            elif a.cmd=='status':print(json.dumps({**d,'slots_remaining':d['budget']-len(d['attempts'])},indent=2))
            else:
                s=studio_path(a.studio)
                if a.cmd=='build':freeze_build(r,d,a.label,s,a.resolution)
                elif a.cmd=='inspect':inspect(a,r,d,s)
                elif a.cmd=='compare':compare(a,r,d,s)
                elif a.cmd=='deliver':deliver(a,r,d,s)
        finally:lock.unlink()
    except (ValueError,OSError,KeyError,subprocess.CalledProcessError) as e:p.exit(2,f'Error: {e}\n')
if __name__=='__main__':main()
