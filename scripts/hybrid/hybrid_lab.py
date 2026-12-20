"""Opt-in H.4 extension for CPU3D Prompt-to-Model Lab.

Uses original lab seals and its actual renderer. Register a separately made
artistic candidate, freeze edits before exposing holdouts, and screen the
actual GLB. Never modifies the baseline or asserts measured depth.
"""
from pathlib import Path
import sys,argparse,shutil,json,itertools
import numpy as np
from hybrid_stage import scope_boxes,box_membership,protected_geometry,view_score,roi_from_projected_box,mesh_edges,local_contacts,screen

def initialize(lab_path,studio):
    sys.path.insert(0,str(Path(lab_path).resolve()/'scripts'))
    import lab,render_lab
    s=lab.studio_path(studio);return lab,render_lab,s

def linear(m):
    q=m.doc['meshes'][0]['primitives'][0];a=m.doc['accessors'][q['attributes']['COLOR_0']];v=m.doc['bufferViews'][a['bufferView']];return np.frombuffer(m.buf,'<f4',count=a['count']*3,offset=v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,3)

def topology(m,stats):return mesh_edges(m.p,m.f)|{'components':int(stats(m.p,m.f)['components'])}

def file_seal(lab,r,sub):
    files={str(p.relative_to(r)):lab.digest(p) for p in sorted((sub/'model').iterdir()) if p.is_file()}
    for n in ('frozen.json','command.json'):files[str((sub/n).relative_to(r))]=lab.digest(sub/n)
    lab.write(sub/'seal.json',files)


def make_plan(a,r,lab,renderer,s):
    d=lab.manifest(r);b=lab.build_checked(r,'baseline');lab.require(not (r/'comparison-start.json').exists() and not (r/'delivery').exists(),'Holdouts already exposed or delivered')
    z=lab.read(a.plan);keys={'kind','method','artistic_assumptions','bounds','parameters','fit_views'};lab.require(keys<=set(z),'Plan needs method, assumptions, bounds, parameters, fit_views and kind')
    lab.require(z['kind'] in ('fitted_part','negative_space','profile_patch','combined') and isinstance(z['method'],str) and z['method'].strip() and isinstance(z['artistic_assumptions'],list) and z['artistic_assumptions'] and all(isinstance(v,str) and v.strip() for v in z['artistic_assumptions']),'Explicit artistic method/assumptions required')
    f=lab.read(b/'frozen.json');lab.require(set(z['fit_views']) and set(z['fit_views'])<=set(x['view'] for x in f['fit']),'Only baseline fit views may guide candidate')
    m=renderer.read_glb(b/'model/model.glb');inside=box_membership(m.p,z['bounds']);lab.require(inside.any() and (~inside).any(),'Scope must be local and overlap prior')
    sub=r/'hybrid'/lab.ident(a.label);sub.mkdir(parents=True,exist_ok=False)
    p={'schema':'h4-artistic-plan-v1','label':a.label,'plan':z,'source_sha256':lab.digest(b/'model/model.glb'),'baseline_seal_sha256':lab.digest(b/'seal.json'),'declared_holdouts':f['holdout_sha256'],'thresholds':{'whole_tolerance':.005,'fit_roi_tolerance':.005,'holdout_roi_gain':.005},'physical_repair_authorized':False}
    lab.write(sub/'plan.json',p);lab.write(sub/'plan-seal.json',{'sha256':lab.digest(sub/'plan.json')});print('Sealed artistic plan',sub)


def register(a,r,lab,renderer,s):
    d=lab.manifest(r);b=lab.build_checked(r,'baseline');lab.require(not (r/'comparison-start.json').exists() and not (r/'delivery').exists(),'Holdouts already exposed or delivered')
    h=r/'hybrid'/lab.ident(a.label);p=lab.read(h/'plan.json');lab.require(lab.digest(h/'plan.json')==lab.read(h/'plan-seal.json')['sha256'] and p['baseline_seal_sha256']==lab.digest(b/'seal.json'),'Frozen plan or baseline changed')
    source=Path(a.candidate).resolve();lab.require(source.is_file() and lab.digest(source)!=p['source_sha256'],'Expected separately constructed candidate')
    m=renderer.read_glb(source);m0=renderer.read_glb(b/'model/model.glb');pres=protected_geometry(m0.p,m0.f,{'normal':m0.n,'linear_color':linear(m0)},m.p,m.f,{'normal':m.n,'linear_color':linear(m)},p['plan']['bounds'])
    sub=r/'builds'/a.label;sub.mkdir(exist_ok=False);(sub/'model').mkdir();shutil.copyfile(source,sub/'model/model.glb');shutil.copyfile(b/'model/cameras.json',sub/'model/cameras.json');shutil.copytree(b/'inputs',sub/'inputs');shutil.copyfile(b/'design_ledger_frozen.md',sub/'design_ledger_frozen.md')
    f=lab.read(b/'frozen.json');f['label']=a.label;f['hybrid_plan_sha256']=lab.digest(h/'plan.json');f['inputs']={str(i.relative_to(r)):lab.digest(i) for i in (list((sub/'inputs').glob('*.png'))+[sub/'design_ledger_frozen.md'])};lab.write(sub/'frozen.json',f)
    lab.write(sub/'command.json',{'operation':'register_external_artistic_candidate','candidate_sha256':lab.digest(source),'construction':a.construction,'plan_sha256':f['hybrid_plan_sha256']});_,_,stats,_=renderer.modules(s)
    lab.write(sub/'model/report.json',{'mesh':stats(m.p,m.f),'protected':pres,'evidence':'artistic fitted part, no measured depth','source_sha256':p['source_sha256']});file_seal(lab,r,sub)
    lab.write(h/'registration.json',{'protected':pres,'candidate_sha256':lab.digest(sub/'model/model.glb'),'candidate_seal_sha256':lab.digest(sub/'seal.json')});print('Registered and sealed candidate',a.label,'protected',pres)


def compare(a,r,lab,renderer,s):
    d=lab.manifest(r);b=lab.build_checked(r,'baseline');c=lab.build_checked(r,a.label);h=r/'hybrid'/a.label;p=lab.read(h/'plan.json');fr=lab.read(c/'frozen.json');lab.require(not (r/'comparison-start.json').exists() and not (r/'delivery').exists(),'Holdouts already exposed or delivered');lab.require(lab.digest(h/'plan.json')==lab.read(h/'plan-seal.json')['sha256']==fr['hybrid_plan_sha256'],'Plan changed')
    reg=lab.read(h/'registration.json');lab.require(reg['candidate_sha256']==lab.digest(c/'model/model.glb') and reg['candidate_seal_sha256']==lab.digest(c/'seal.json'),'Candidate changed')
    holdouts=[x for x in lab.holdout(d) if x['sha256']==p['declared_holdouts'].get(x['id'])==fr['holdout_sha256'].get(x['id'])];lab.require(holdouts,'Need accepted pre-frozen complete level holdout')
    lab.write(r/'comparison-start.json',{'baseline':'baseline','candidate':a.label,'holdouts':[x['id'] for x in holdouts],'sealed_baseline':lab.read(b/'seal.json'),'sealed_candidate':lab.read(c/'seal.json'),'hybrid_plan_sha256':fr['hybrid_plan_sha256']})
    m0=renderer.read_glb(b/'model/model.glb');m1=renderer.read_glb(c/'model/model.glb');raster,_,stats,V=renderer.modules(s);bounds=p['plan']['bounds'];corners=[np.array(list(itertools.product(*zip(*box)))) for box in scope_boxes(bounds)]
    rows={};images=[]
    for kind,entries in [('fit',[(b/'inputs'/(e['id']+'.png'),e) for e in lab.read(b/'model/cameras.json')['views']]),('holdout',[(lab.resolve(r,x['raw']),dict(id=x['view'],azimuth_deg=x['yaw'])) for x in holdouts])]:
        records=[]
        for path,e in entries:
            v=renderer.view_obj(path,e,V);roi=np.logical_or.reduce([roi_from_projected_box(v.mask.shape,v.project(box)[:,:2]) for box in corners]);aa=np.isfinite(raster(v.project(m0.p),m0.f,v.mask.shape));bb=np.isfinite(raster(v.project(m1.p),m1.f,v.mask.shape));rec={'view':e['id'],'baseline':view_score(v.mask,aa,roi),'candidate':view_score(v.mask,bb,roi)};records.append(rec)
            _,im0,_,_=renderer.projected(m0,v,raster);_,im1,_,_=renderer.projected(m1,v,raster);images.append((kind,e['id'],v.rgb,im0,im1,roi))
        rows[kind]=records
    t0,t1=topology(m0,stats),topology(m1,stats);pro=protected_geometry(m0.p,m0.f,{'normal':m0.n,'linear_color':linear(m0)},m1.p,m1.f,{'normal':m1.n,'linear_color':linear(m1)},bounds);print('Running scoped contacts',flush=True);k0=local_contacts(m0.p,m0.f,bounds);k1=local_contacts(m1.p,m1.f,bounds)
    result=screen(rows['fit'],rows['holdout'],t0,t1,pro,{'before':k0['pairs'],'after':k1['pairs']},**p['thresholds'])|{'baseline':'baseline','candidate':a.label,'baseline_seal_sha256':lab.digest(b/'seal.json'),'candidate_seal_sha256':lab.digest(c/'seal.json'),'plan_sha256':fr['hybrid_plan_sha256'],'rows':rows,'topology':[t0,t1],'protected':pro,'contacts':{'before':k0,'after':k1},'note':'Local review only. Generated views are not measured depth. Requires explicit visual review.'}
    lab.write(r/'comparison.json',result)
    from PIL import Image
    boards=[];labels=[]
    for kind,name,ref,base,cand,roi in images:
        yy,xx=np.where(roi)
        if not len(xx):continue
        box=(int(xx.min()),int(yy.min()),int(xx.max()+1),int(yy.max()+1));boards.append([Image.fromarray(v).crop(box) for v in (ref,base,cand)]);labels.append(kind+' '+name)
    renderer.board(boards,h/'roi-comparison.png',['Reference','Original','Fitted candidate'],labels)
    print(json.dumps({k:v for k,v in result.items() if k not in ['rows','contacts','topology']},indent=2))


def preview(a,r,lab,renderer,s):
    b=lab.build_checked(r,'baseline');c=lab.build_checked(r,a.label);lab.require((r/'comparison.json').is_file(),'Compare sealed candidate first');out=r/'hybrid'/a.label/'preview';out.mkdir(exist_ok=False)
    # Reuse the lab renderer without its standard delivery panel wording.
    original_board=renderer.board
    def review_board(rows,path,headers,labels=None):
        return original_board(rows,path,[x.replace('Delivered','Review candidate') for x in headers],labels)
    renderer.board=review_board
    try:renderer.deliver_run(r,b,c,s,a.frames,out)
    finally:renderer.board=original_board
    lab.write(out/'review-only.json',{'review_only':True,'candidate_sha256':lab.digest(c/'model/model.glb'),'not_delivery':True});print('Review preview (not selected delivery)',out)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--lab',required=True,help='CPU3D Prompt-to-Model Lab skill directory');p.add_argument('--studio');sp=p.add_subparsers(dest='cmd',required=True)
    for n in ('plan','register','compare','preview'):
        q=sp.add_parser(n);q.add_argument('run',type=Path);q.add_argument('label')
        if n=='plan':q.add_argument('plan',type=Path)
        elif n=='register':q.add_argument('candidate',type=Path);q.add_argument('--construction',required=True)
        elif n=='preview':q.add_argument('--frames',type=int,default=48)
    a=p.parse_args();r=a.run.resolve();lab,renderer,s=initialize(a.lab,a.studio);lab.ident(a.label);lab.require(a.label!='baseline','Use other label')
    lock=r/'.lab-lock'
    with lock.open('x') as f:f.write('hybrid')
    try:dict(plan=make_plan,register=register,compare=compare,preview=preview)[a.cmd](a,r,lab,renderer,s)
    finally:lock.unlink()
if __name__=='__main__':main()
