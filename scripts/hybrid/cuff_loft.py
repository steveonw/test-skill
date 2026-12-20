"""Generic source-section / rounded planar sweep helpers. Positive field is inside.

Operator supplies coordinates in a cuff-local frame; no calibration or semantic
inference. Sample in chunks for large grids. Extract/Boolean with external tools.
"""
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import distance_transform_edt

def section_segments(vertices, faces, height):
    """Return X/Z intersection segments at a nonvertex local Y section."""
    v=np.asarray(vertices,float);f=np.asarray(faces)
    if v.ndim!=2 or v.shape[1]!=3 or not np.isfinite(v).all() or f.ndim!=2 or f.shape[1]!=3 or f.dtype.kind not in 'iu' or f.min()<0 or f.max()>=len(v):raise ValueError('invalid triangles')
    if not np.isfinite(height) or np.any(v[:,1]==height):raise ValueError('choose a nonvertex section height')
    t=v[f]; hits=t[(t[:,:,1].min(1)<height)&(t[:,:,1].max(1)>height)]
    seg=np.zeros((len(hits),2,2)); n=np.zeros(len(hits),int)
    for i,j in ((0,1),(1,2),(2,0)):
        a,b=hits[:,i],hits[:,j]
        k=np.flatnonzero((a[:,1]<height)!=(b[:,1]<height))
        aa,bb=a[k],b[k];u=(height-aa[:,1])/(bb[:,1]-aa[:,1])
        pts=aa+u[:,None]*(bb-aa)
        seg[k,n[k]]=pts[:,[0,2]]; n[k]+=1
    return seg[n==2]

def section_field(segments, xs, zs):
    """Parity from a *closed* source cross section; positive inside distance."""
    s=np.asarray(segments,float);xs=np.asarray(xs,float);zs=np.asarray(zs,float)
    if s.ndim!=3 or s.shape[1:]!=(2,2) or len(s)==0 or not np.isfinite(s).all():raise ValueError('need finite closed section')
    if any(len(q)<2 or not np.isfinite(q).all() or (np.diff(q)<=0).any() or not np.allclose(np.diff(q),np.diff(q)[0]) for q in (xs,zs)):raise ValueError('need uniform increasing grid')
    mask=np.zeros((len(xs),len(zs)),bool)
    for j,z in enumerate(zs):
        a,b=s[:,0],s[:,1];hit=(a[:,1]<=z)!=(b[:,1]<=z);a,b=a[hit],b[hit]
        cross=np.sort(a[:,0]+(z-a[:,1])*(b[:,0]-a[:,0])/(b[:,1]-a[:,1]))
        if len(cross)%2:raise ValueError('odd crossing parity; section may be open')
        mask[:,j]=np.searchsorted(cross,xs,side='right')%2==1
    if not mask.any() or mask[[0,-1],:].any() or mask[:,[0,-1]].any():raise ValueError('section mask empty or clipped; enlarge local grid')
    spacing=(float(xs[1]-xs[0]),float(zs[1]-zs[0]))
    return distance_transform_edt(mask,sampling=spacing)-distance_transform_edt(~mask,sampling=spacing)

def rounded_sweep_field(x,y,z,controls,widths,depths,depth_centers=0.,samples=120):
    """Union of sampled ellipsoids along a cubic planar centerline.

    Widths/depths are radii at control points. This is an approximate smooth
    field, not an exact swept-surface signed distance. Endpoint caps rounded.
    """
    c=np.asarray(controls,float);w=np.asarray(widths,float);d=np.asarray(depths,float);zc=np.broadcast_to(np.asarray(depth_centers,float),w.shape)
    if c.ndim!=2 or c.shape[1]!=2 or len(c)<3 or w.shape!=(len(c),) or d.shape!=w.shape or not all(np.isfinite(a).all() for a in (c,w,d,zc)) or (w<=0).any() or (d<=0).any() or samples<10:raise ValueError('invalid sweep controls')
    s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(c,axis=0),axis=1))]
    if (np.diff(s)<=0).any():raise ValueError('repeated controls')
    s/=s[-1];u=np.linspace(0,1,samples);curve=CubicSpline(s,c,bc_type='natural')(u)
    wr,dr,centers=[np.interp(u,s,a) for a in (w,d,zc)]
    x,y,z=np.broadcast_arrays(np.asarray(x,float),np.asarray(y,float),np.asarray(z,float))
    field=np.full(x.shape,-np.inf)
    for (a,b),r,h,center in zip(curve,wr,dr,centers):
        field=np.maximum(field,(1-np.sqrt(((x-a)/r)**2+((y-b)/r)**2+((z-center)/h)**2))*min(r,h))
    return field

def blend_sections(artistic, source, fraction):
    """Smoothstep blend to source support at the cuff; blend ONLY inside scope."""
    t=np.clip(np.asarray(fraction,float),0,1);t=t*t*(3-2*t)
    return (1-t)*np.asarray(artistic,float)+t*np.asarray(source,float)

def collapse_local_edge(vertices, faces, i, j, bounds, max_length):
    """Keep exact surviving coordinate i; refuse invalid link or face flips.

    Returns original vertex array and updated faces (unreferenced j must be
    removed/reindexed by caller, with all corresponding attributes). Audit the
    actual export again. This is not a general remesher.
    """
    from hybrid_stage import box_membership,mesh_edges
    p=np.asarray(vertices);f=np.asarray(faces)
    if not (0<=i<len(p) and 0<=j<len(p) and i!=j and np.isfinite(max_length) and max_length>0):raise ValueError('bad collapse')
    if not box_membership(p[[i,j]],bounds).all() or np.linalg.norm(p[i]-p[j])>max_length:raise ValueError('edge out of scope or too long')
    has_i=(f==i).any(1);has_j=(f==j).any(1);both=has_i&has_j
    ni=set(f[has_i].ravel())-{i};nj=set(f[has_j].ravel())-{j}
    opp=set(f[both].ravel())-{i,j}
    if both.sum()!=2 or len(opp)!=2 or ni&nj!=opp:raise ValueError('edge fails manifold link condition')
    g=f.copy();g[g==j]=i
    changed=has_j&~both
    if changed.any():
        def normals(a):
            x,y,z=p[a.T].astype(float);return np.cross(y-x,z-x)
        n0,n1=normals(f[changed]),normals(g[changed])
        if (np.sum(n0*n1,axis=1)<=0).any():raise ValueError('face flip or degeneracy')
    g=g[~both]
    b,a=mesh_edges(p,f),mesh_edges(p,g)
    if any(a[k]>b[k] for k in b):raise ValueError('topology regression')
    return p.copy(),g
