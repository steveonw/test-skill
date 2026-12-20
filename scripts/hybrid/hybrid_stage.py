"""Review-gated local artistic part proposal, not an independent depth repair.

Generic math, geometry guards and fixed-view screening; never auto-select a
semantic part, assume a hidden shape, or certify a mesh for printing.
"""
from __future__ import annotations
import itertools
import numpy as np
from scipy.ndimage import binary_fill_holes
from scipy.spatial import cKDTree
from hybrid_panel import edge_audit


def _finite(a, shape):
    a=np.asarray(a,dtype=float)
    if a.shape!=shape or not np.isfinite(a).all():raise ValueError('invalid finite dimensions')
    return a


def rounded_rectangle_sdf(x,y,center,half,corner):
    """Signed distance, negative inside, for a rounded planar rectangle."""
    c=_finite(center,(2,));h=_finite(half,(2,))
    if (h<=0).any() or not np.isfinite(corner) or not 0<=corner<=min(h):raise ValueError('invalid rounded rectangle')
    x,y=np.broadcast_arrays(np.asarray(x,float),np.asarray(y,float));a=np.abs(x-c[0])-h[0]+corner;b=np.abs(y-c[1])-h[1]+corner
    if not np.isfinite(a).all() or not np.isfinite(b).all():raise ValueError('invalid grid')
    return np.hypot(np.maximum(a,0),np.maximum(b,0))+np.minimum(np.maximum(a,b),0)-corner


def rounded_arch_field(x,y,z,*,outer_center,outer_half,outer_corner,inner_center,inner_half,inner_corner,z_center,half_depth,edge):
    """Positive-inside rounded frame or U arch. Inner may extend below outer.

    All dimensions are explicit artist-fit hypotheses. No claimed optical depth.
    The cross section is an extrusion with rounded depth edges, not exact SDF
    of arbitrary boolean geometry.
    """
    if not np.isfinite([z_center,half_depth,edge]).all() or half_depth<=0 or not 0<=edge<half_depth:raise ValueError('invalid extrusion')
    outer=rounded_rectangle_sdf(x,y,outer_center,outer_half,outer_corner);inner=rounded_rectangle_sdf(x,y,inner_center,inner_half,inner_corner)
    xy=np.maximum(outer,-inner);zz=np.abs(np.asarray(z,float)-z_center)-half_depth
    a,b=np.broadcast_arrays(xy+edge,zz+edge)
    if not np.isfinite(b).all():raise ValueError('invalid depth grid')
    return -(np.hypot(np.maximum(a,0),np.maximum(b,0))+np.minimum(np.maximum(a,b),0)-edge)


def scope_boxes(bounds):
    b=np.asarray(bounds,dtype=float)
    if b.shape==(2,3):b=b[None,...]
    if b.ndim!=3 or b.shape[1:]!=(2,3) or not len(b) or not np.isfinite(b).all() or (b[:,1]<=b[:,0]).any():raise ValueError('bad scope bounds')
    return b


def box_membership(p,bounds):
    p=np.asarray(p);b=scope_boxes(bounds)
    if p.ndim!=2 or p.shape[1]!=3 or not np.isfinite(p).all():raise ValueError('bad scope')
    return np.any(np.all((p[:,None]>=b[None,:,0])&(p[:,None]<=b[None,:,1]),axis=2),axis=1)


def profile_extrusion_field(profile,z,z_center,half_depth,edge):
    """Extrude a signed planar profile (negative inside) with rounded edges.

    The profile may contain open negative-space gaps. Thickness is a named
    artistic hypothesis; not a recovered physical depth measurement.
    """
    half_depth=np.asarray(half_depth,float)
    if not np.isfinite([z_center,edge]).all() or not np.isfinite(half_depth).all() or (half_depth<=0).any() or edge<0 or (edge>=half_depth).any():raise ValueError('bad extrusion parameters')
    a,b=np.broadcast_arrays(np.asarray(profile,float)+edge,np.abs(np.asarray(z,float)-z_center)-half_depth+edge)
    if not np.isfinite(a).all() or not np.isfinite(b).all():raise ValueError('nonfinite profile')
    return -(np.hypot(np.maximum(a,0),np.maximum(b,0))+np.minimum(np.maximum(a,b),0)-edge)



def _canon(f):
    # Canonical cyclic ordering, retaining winding; lexically order triangles.
    f=np.asarray(f,dtype=np.int64);i=np.argmin(f,axis=1);ordered=f[np.arange(len(f))[:,None],(i[:,None]+np.arange(3))%3]
    return ordered[np.lexsort(ordered.T[::-1])]


def protected_geometry(p,f,attrs,q,g,newattrs,bounds):
    """Unmodified coordinate/attribute bytes and oriented protected faces.

    Requires unique exact coordinate rows for protected vertices; ambiguity
    refuses rather than taking an arbitrary nearest duplicate. Crossing
    faces are not wholly protected; include the required attachment halo.
    """
    p=np.asarray(p);q=np.asarray(q);f=np.asarray(f);g=np.asarray(g)
    old=~box_membership(p,bounds);new=~box_membership(q,bounds)
    if (not old.any()) or p.dtype!=q.dtype or f.ndim!=2 or g.ndim!=2 or f.shape[1]!=3 or g.shape[1]!=3 or f.dtype.kind not in 'iu' or g.dtype.kind not in 'iu' or f.min()<0 or g.min()<0 or f.max()>=len(p) or g.max()>=len(q):raise ValueError('bad mesh or empty protected scope')
    oi=np.flatnonzero(old);ni=np.flatnonzero(new)
    a=p[oi];b=q[ni]
    order0=np.lexsort(a.T[::-1]);order1=np.lexsort(b.T[::-1]);a=a[order0];b=b[order1];oi=oi[order0];ni=ni[order1]
    unique=lambda x:len(x)<2 or not np.any(np.all(x[1:]==x[:-1],axis=1))
    pos=bool(a.shape==b.shape and unique(a) and unique(b) and a.tobytes()==b.tobytes())
    attr=False;face=False
    if pos:
        if set(attrs)!=set(newattrs):raise ValueError('different attribute names')
        attr=all(np.asarray(attrs[k]).shape[0]==len(p) and np.asarray(newattrs[k]).shape[0]==len(q) and np.asarray(attrs[k]).dtype==np.asarray(newattrs[k]).dtype and np.asarray(attrs[k])[oi].tobytes()==np.asarray(newattrs[k])[ni].tobytes() for k in attrs)
        i0=np.full(len(p),-1);i1=np.full(len(q),-1);i0[oi]=np.arange(len(oi));i1[ni]=np.arange(len(ni))
        face=np.array_equal(_canon(i0[f[old[f].all(1)]]),_canon(i1[g[new[g].all(1)]]))
    return dict(protected_vertices=int(old.sum()),protected_faces=int(old[f].all(1).sum()),positions_exact=pos,attributes_exact=bool(attr),oriented_faces_exact=bool(face),passed=bool(pos and attr and face))


def roi_from_projected_box(shape,projected,pad=2):
    p=np.asarray(projected,float)
    if len(shape)!=2 or min(shape)<1 or p.shape!=(8,2) or not np.isfinite(p).all() or not isinstance(pad,int) or pad<0:raise ValueError('bad projected box')
    h,w=shape;lo=np.maximum(0,np.floor(p.min(0)-pad).astype(int));hi=np.minimum([w,h],np.ceil(p.max(0)+pad).astype(int));out=np.zeros(shape,bool)
    if np.all(hi>lo):out[lo[1]:hi[1],lo[0]:hi[0]]=True
    return out


def view_score(target,actual,roi):
    target,actual,roi=map(np.asarray,(target,actual,roi))
    if target.ndim!=2 or target.shape!=actual.shape or target.shape!=roi.shape or any(a.dtype!=bool for a in (target,actual,roi)):raise ValueError('need same-shape boolean masks')
    # True background bracketed by foreground in one continuous ROI row,
    # plus enclosed background. Does not claim that background is a measured
    # through-hole or specify its depth.
    gap=binary_fill_holes(target)&~target&roi
    for i in range(len(roi)):
        e=np.flatnonzero(np.diff(np.r_[False,roi[i],False]));
        for start,stop in zip(e[::2],e[1::2]):
            ids=np.flatnonzero(target[i,start:stop])
            if len(ids)>=2:gap[i,start+ids[0]:start+ids[-1]+1]|=~target[i,start+ids[0]:start+ids[-1]+1]
    def iou(r):
        den=int(((target|actual)&r).sum());return None if den==0 else float(((target&actual)&r).sum()/den)
    return dict(iou=iou(np.ones_like(roi)),roi_iou=iou(roi),gap_pixels=int(gap.sum()),covered_gap_pixels=int((gap&actual).sum()),roi_missing=int((target&~actual&roi).sum()),roi_excess=int((~target&actual&roi).sum()),missing=int((target&~actual).sum()),excess=int((~target&actual).sum()))


def mesh_edges(p,f):
    p=np.asarray(p);f=np.asarray(f);a,b,c=p[f.T];cross=np.cross((b-a).astype(float),(c-a).astype(float));return edge_audit(f)|{'zero_or_tiny_faces':int((np.linalg.norm(cross,axis=1)<=1e-14).sum())}


def screen(fit,held,source_topo,candidate_topo,protection,contacts,*,whole_tolerance=.005,fit_roi_tolerance=.005,holdout_roi_gain=.005):
    """Local repair screening (not physical repair authorization).

    Each row has baseline/candidate score from the SAME fixed view and ROI.
    Requires pre-frozen complete holdouts; explicit visual review is external.
    A missing ROI or unfinished contact check fails closed.
    """
    tol=[whole_tolerance,fit_roi_tolerance,holdout_roi_gain]
    if not np.isfinite(tol).all() or min(tol)<0 or holdout_roi_gain<=0:raise ValueError('invalid screen thresholds')
    def means(rows,key):
        if not rows or any(r[b].get(key) is None or not np.isfinite(r[b][key]) for r in rows for b in ('baseline','candidate')):return None
        return float(np.mean([r['candidate'][key]-r['baseline'][key] for r in rows]))
    fg,hg=means(fit,'iou'),means(held,'iou');fr,hr=means(fit,'roi_iou'),means(held,'roi_iou')
    gap=sum(r['candidate']['covered_gap_pixels']-r['baseline']['covered_gap_pixels'] for r in fit+held)
    keys=['boundary','nonmanifold','winding_conflicts','duplicate_faces','zero_or_tiny_faces']
    topo=all(k in source_topo and k in candidate_topo and candidate_topo[k]<=source_topo[k] for k in keys) and source_topo.get('components')==candidate_topo.get('components') and 'components' in source_topo
    gates=dict(protected=bool(protection.get('passed')),topology=bool(topo),contact_nonregression=bool(contacts and isinstance(contacts.get('before'),int) and isinstance(contacts.get('after'),int) and 0<=contacts['after']<=contacts['before']),fit_whole=fg is not None and fg>=-whole_tolerance,holdout_whole=hg is not None and hg>=-whole_tolerance,fit_roi=fr is not None and fr>=-fit_roi_tolerance,holdout_roi_gain=hr is not None and hr>=holdout_roi_gain,gap_nonregression=bool(fit and held and all(r['candidate']['covered_gap_pixels']<=r['baseline']['covered_gap_pixels'] for r in fit+held)))
    return dict(screen_pass=all(gates.values()),gates=gates,fit_gain=fg,holdout_gain=hg,fit_roi_gain=fr,holdout_roi_gain=hr,covered_gap_delta=gap,physical_repair_authorized=False,requires_visual_review=True)


def local_contacts(p,f,bounds):
    """VTK triangle contacts involving at least one triangle AABB in scope.

    Excludes pairs sharing a vertex index. A conservative radius/AABB
    broadphase includes triangles outside the scope that may contact it.
    Counts are a local comparison, not a global intersection certificate.
    """
    import vtk
    p=np.asarray(p);f=np.asarray(f);b=scope_boxes(bounds)
    box_membership(p,bounds) # validate
    t=p[f].astype(float);lo=t.min(1);hi=t.max(1)
    touched=np.any(np.all(hi[:,None]>=b[None,:,0],axis=2)&np.all(lo[:,None]<=b[None,:,1],axis=2),axis=1)
    ids=np.flatnonzero(touched)
    if not len(ids):return {'pairs':0,'tested':0,'examples':[],'scope_triangles':0}
    # Triangles contacting a touched one must overlap its aggregate AABB.
    near=np.flatnonzero(np.all(hi>=lo[ids].min(0),axis=1)&np.all(lo<=hi[ids].max(0),axis=1))
    ce=t.mean(1);rad=np.linalg.norm(t-ce[:,None],axis=2).max(1)
    limit=max(float(np.max(rad[near])),1e-12);bins=np.minimum(15,np.floor(np.log2(np.maximum(rad[near]/limit,2**-15)))+15).astype(int)
    count=tested=0;examples=[]
    for k in np.unique(bins):
        loc=near[bins==k];tree=cKDTree(ce[loc]);mr=float(rad[loc].max())
        for start in range(0,len(ids),512):
            src=ids[start:start+512];ls=tree.query_ball_point(ce[src],rad[src]+mr,return_sorted=False);n=np.array([len(x) for x in ls]);a=np.repeat(src,n);c=loc[np.concatenate(ls).astype(int)]
            keep=(a!=c)&((~touched[c])|(c>a));a=a[keep];c=c[keep]
            keep=np.all(hi[a]>=lo[c],axis=1)&np.all(hi[c]>=lo[a],axis=1);a=a[keep];c=c[keep]
            keep=~np.any(f[a,:,None]==f[c,None,:],axis=(1,2));a=a[keep];c=c[keep];tested+=len(a)
            for i,j in zip(a,c):
                if vtk.vtkTriangle.TrianglesIntersect(*t[i],*t[j]):
                    count+=1
                    if len(examples)<20:examples.append([int(i),int(j)])
    return {'pairs':count,'tested':tested,'examples':examples,'scope_triangles':len(ids)}
