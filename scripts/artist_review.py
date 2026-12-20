"""Cooperative artistic local-edit plan, GLB guard and selection; no metric authorization."""
from pathlib import Path
import argparse, json, shutil, sys, zipfile
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from lab import digest, require, read
from render_lab import read_glb
sys.path.insert(0, str(Path(__file__).parent / 'hybrid'))
from hybrid_stage import scope_boxes, box_membership, protected_geometry, mesh_edges, local_contacts
from hybrid_lab import linear

ERRORS = ('boundary','nonmanifold','winding_conflicts','duplicate_faces','zero_or_tiny_faces','unused_vertices')

def save(path, obj):
    with Path(path).open('x', encoding='utf-8') as out:
        json.dump(obj, out, indent=2, allow_nan=False)
        out.write('\n')

def mesh(path):
    m = read_glb(path)
    d=m.doc; q=d['meshes'][0]['primitives'][0]
    require(set(q['attributes'])=={'POSITION','NORMAL','COLOR_0'} and not q.get('targets') and not d.get('skins') and not d.get('animations'), 'Unsupported attributes, morphs, skins or animation; use a qualified inspection route')
    require(not d.get('extensionsRequired') and not set(d.get('extensionsUsed',[]))-{'KHR_materials_unlit'}, 'Unsupported GLB extensions')
    return m

def topology(m):
    f=m.f.astype(np.int64); edges=np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]])
    graph=coo_matrix((np.ones(len(edges),dtype=np.uint8),(edges[:,0],edges[:,1])),shape=(len(m.p),len(m.p))).tocsr()
    used=np.unique(f)
    return mesh_edges(m.p,f) | {'vertices':len(m.p),'triangles':len(f),'components':int(connected_components(graph,directed=False,return_labels=False)),'unused_vertices':int(len(m.p)-len(used))}

def prepare(a):
    s=mesh(a.source)
    bounds=scope_boxes(read(a.bounds))
    inside=box_membership(s.p,bounds)
    require(inside.any() and not inside.all(),'Need a nonempty local scope and protected source region')
    require(a.intent.strip() and a.assumptions.strip(),'Record intent and artistic assumptions')
    save(a.out, {'version':1, 'source_sha256':digest(a.source),'scope':bounds.tolist(),'intent':a.intent,'assumptions':a.assumptions,
                 'note':'Create before construction/holdout exposure. Cooperative record, not an adversarial seal.'})

def evaluate(plan_path, source, candidate, scores=None):
    p=read(plan_path)
    require(p['version']==1 and p['source_sha256']==digest(source),'Plan/source mismatch')
    s,c=mesh(source),mesh(candidate)
    bounds=scope_boxes(p['scope'])
    t0,t1=topology(s),topology(c)
    prot=protected_geometry(s.p,s.f,{'normal':s.n,'linear_color':linear(s)},c.p,c.f,{'normal':c.n,'linear_color':linear(c)},bounds)
    k0,k1=local_contacts(s.p,s.f,bounds),local_contacts(c.p,c.f,bounds)
    gates={'protected_exact':prot['passed'],
           'topology_nonregression':all(t1[k]<=t0[k] for k in ERRORS) and t0['components']==t1['components'],
           'scoped_contact_nonregression':0<=k1['pairs']<=k0['pairs'] and k0['scope_triangles']>0 and k1['scope_triangles']>0}
    # Existing defects must be disclosed, not presented as clean geometry.
    record={'version':1,'plan_sha256':digest(plan_path),'source_sha256':digest(source),'candidate_sha256':digest(candidate),
            'geometry_guard_pass':all(gates.values()),'gates':gates,'protection':prot,'topology':{'source':t0,'candidate':t1},
            'contacts':{'source':k0,'candidate':k1},'physical_repair_authorized':False,
            'limits':'Scoped nonincident triangle contacts; not global intersection/print/metric certification. Crossing faces require a reviewed seam halo.'}
    if scores:
        q=read(scores)
        status=q.get('screen_pass')
        require(status in (True,False,None) and (status is None or isinstance(status,bool)),'Invalid screen_pass')
        record['reference_screen']={'sha256':digest(scores),'reported_screen_pass':status,
            'note':'Original supplied diagnostic, not newly evaluated or independently validated here.'}
    else:
        record['reference_screen']={'sha256':None,'reported_screen_pass':None,'note':'Not supplied; not evaluated.'}
    return record

def audit(a):
    r=evaluate(a.plan,a.source,a.candidate,a.scores)
    save(a.out,r)
    print(json.dumps({'geometry_guard_pass':r['geometry_guard_pass'],'gates':r['gates']},indent=2))

def select(a):
    require(a.reason.strip() and a.limitations.strip(),'Record visual rationale and limitations')
    r=read(a.audit)
    # Recompute rather than merely trust boolean flags in a previous receipt.
    current=evaluate(a.plan,a.source,a.candidate,a.scores)
    require(r==current,'Audit differs from recalculated guards; re-audit the exact files')
    review=Path(a.visual_review)
    require(review.is_file() and review.stat().st_size>0,'Provide actual matched-review evidence')
    require(a.attest_reviewed,'Operator must explicitly attest actual fixed-camera color/clay visual review')
    if a.choose=='candidate':
        require(a.authorized_artistic,'Explicit authorization for artistic selection required')
        require(r['geometry_guard_pass'],'Essential mesh guard failed: candidate selection refused')
    # No overwriting; self-contained private review packet, not a full reconstruction run.
    out=Path(a.out); out.mkdir(parents=True,exist_ok=False)
    for name,src in [('original.glb',a.source),('candidate.glb',a.candidate),('plan.json',a.plan),('audit.json',a.audit)]:
        shutil.copyfile(src,out/name)
    if a.scores: shutil.copyfile(a.scores,out/'reference-screen-original.json')
    shutil.copyfile(review,out/('visual-review'+review.suffix))
    chosen=out/('candidate.glb' if a.choose=='candidate' else 'original.glb')
    shutil.copyfile(chosen,out/'model.glb')
    for file,key in [('original.glb','source_sha256'),('candidate.glb','candidate_sha256'),('plan.json','plan_sha256')]:
        require(digest(out/file)==r[key],'Copied file differs from audited input')
    if a.scores: require(digest(out/'reference-screen-original.json')==r['reference_screen']['sha256'],'Score copy mismatch')
    mesh(out/'model.glb')
    save(out/'decision.json',{'selection':a.choose,'status':'authorized_artistic_approximation' if a.choose=='candidate' else 'baseline_approximation',
         'reason':a.reason,'limitations':a.limitations,'geometry_guard_pass':r['geometry_guard_pass'],'reference_screen':r['reference_screen'],
         'artistic_policy_attested':a.authorized_artistic,'visual_review_attested':True,
         'visual_review_sha256':digest(out/('visual-review'+review.suffix)),'model_sha256':digest(out/'model.glb'),
         'physical_repair_authorized':False,'scope':'Private local-review packet; add complete run provenance, actual turntable, and construction evidence separately.'})
    files=sorted(out.iterdir())
    (out/'SHA256SUMS').write_text(''.join(digest(p)+'  '+p.name+'\n' for p in files))
    with zipfile.ZipFile(out/'review-packet.zip','x',compression=zipfile.ZIP_DEFLATED) as z:
        for p in files+[out/'SHA256SUMS']: z.write(p,p.name)
    with zipfile.ZipFile(out/'review-packet.zip') as z:
        require(z.testzip() is None,'Archive CRC error')
        from hashlib import sha256
        for p in files: require(sha256(z.read(p.name)).hexdigest()==digest(p),'Archive checksum error')
    print('Private artistic-selection packet:',out)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sp=parser.add_subparsers(dest='cmd',required=True)
    p=sp.add_parser('plan'); p.add_argument('--source',required=True);p.add_argument('--bounds',required=True,help='JSON [[lo],[hi]] or list of boxes');p.add_argument('--intent',required=True);p.add_argument('--assumptions',required=True);p.add_argument('--out',required=True);p.set_defaults(call=prepare)
    for name,fn in [('audit',audit),('select',select)]:
        p=sp.add_parser(name)
        for field in ('plan','source','candidate','out'):p.add_argument('--'+field,required=True)
        p.add_argument('--scores',help='Optional unchanged historical numerical screen JSON')
        if name=='select':
            p.add_argument('--audit',required=True);p.add_argument('--choose',choices=('source','candidate'),required=True)
            p.add_argument('--reason',required=True);p.add_argument('--limitations',required=True);p.add_argument('--visual-review',required=True,help='Actual comparison board or visual-review record')
            p.add_argument('--attest-reviewed',action='store_true');p.add_argument('--authorized-artistic',action='store_true')
        p.set_defaults(call=fn)
    a=parser.parse_args()
    try: a.call(a)
    except (ValueError,RuntimeError,OSError,KeyError,TypeError) as e: parser.exit(1,f'Refused: {e}\n')

if __name__=='__main__': main()
