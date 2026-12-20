"""Opt-in structured two-skin shell construction for artistic part hypotheses.

No inference from imagery and no physical-repair or watertight-assembly claim.
Skins must correspond on an R x C grid. Topology checks are not intersection checks.
"""
import numpy as np


def _grid(a):
    a = np.asarray(a)
    if a.ndim != 3 or a.shape[-1] != 3 or min(a.shape[:2]) < 2:
        raise ValueError("expected R x C x 3 grid, R,C >= 2")
    if not np.issubdtype(a.dtype, np.number) or np.iscomplexobj(a) or not np.isfinite(a).all():
        raise ValueError("expected finite real coordinates")
    return a.astype(np.float64)


def edge_audit(faces):
    f = np.asarray(faces)
    if f.ndim != 2 or f.shape[1] != 3 or not len(f) or f.dtype.kind not in 'iu' or f.min() < 0:
        raise ValueError("expected nonempty nonnegative indexed triangles")
    e = np.concatenate((f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]))
    _, ix, cnt = np.unique(np.sort(e, axis=1), return_inverse=True, return_counts=True, axis=0)
    balance = np.bincount(ix, weights=2*(e[:, 0] < e[:, 1]).astype(np.int8)-1)
    return dict(boundary=int(np.count_nonzero(cnt == 1)),
                nonmanifold=int(np.count_nonzero(cnt > 2)),
                winding_conflicts=int(np.count_nonzero((cnt == 2) & (balance != 0))),
                duplicate_faces=int(len(f)-len(np.unique(np.sort(f, axis=1), axis=0))))


def signed_volume(points, faces):
    p = np.asarray(points, dtype=np.float64)
    f = np.asarray(faces)
    if (p.ndim != 2 or p.shape[1] != 3 or not len(p) or not np.isfinite(p).all()
            or f.ndim != 2 or f.shape[1] != 3 or not len(f) or f.dtype.kind not in 'iu'
            or f.min() < 0 or f.max() >= len(p)):
        raise ValueError("invalid vertices or face indices")
    # Translation to a local frame reduces numerical cancellation.
    a, b, c = (p-p.mean(0))[f.T]
    return float(np.einsum('ij,ij->i', a, np.cross(b-a, c-a)).sum()/6)


def shell_faces(front, back):
    """Return oriented indices for front.ravel then back.ravel; no vertex edits."""
    a, b = _grid(front), _grid(back)
    if a.shape != b.shape:
        raise ValueError("skins must correspond")
    r, c = a.shape[:2]
    m = r*c
    v = np.concatenate((a.reshape(-1, 3), b.reshape(-1, 3)))
    if not np.all(np.linalg.norm(a-b, axis=-1) > 0):
        raise ValueError("corresponding skins must be separated")
    faces = []
    for j in range(r-1):
        for k in range(c-1):
            i = j*c+k
            faces.extend(((i,i+1,i+c),(i+1,i+c+1,i+c),
                          (m+i,m+i+c,m+i+1),(m+i+1,m+i+c,m+i+c+1)))
    rim = (list(range(c)) + [j*c+c-1 for j in range(1,r)] +
           list(range(m-2,(r-1)*c-1,-1)) + [j*c for j in range(r-2,0,-1)])
    for i, j in zip(rim, rim[1:]+rim[:1]):
        # The front skin already traverses i -> j. The wall must traverse j -> i.
        faces.extend(((i,m+i,j),(j,m+i,m+j)))
    f = np.asarray(faces, dtype=np.int64)
    a0, b0, c0 = v[f.T]
    scale = float(np.max(np.ptp(v, axis=0)))
    if scale <= 0 or np.any(np.linalg.norm(np.cross(b0-a0,c0-a0),axis=1) <= 1e-14*scale**2):
        raise ValueError("degenerate shell triangle")
    volume = signed_volume(v,f)
    if not np.isfinite(volume) or abs(volume) <= 1e-14*scale**3:
        raise ValueError("near-zero oriented shell volume")
    if volume < 0:
        f = f[:,[0,2,1]]
    if any(edge_audit(f).values()):
        raise ValueError("shell connectivity/winding invariant failed")
    return f


def grid_normals(mid):
    """Smooth grid finite-difference normals. Refuse singular local tangents."""
    p = _grid(mid)
    du, dv = np.gradient(p, axis=(0,1))
    n = np.cross(du,dv)
    l = np.linalg.norm(n,axis=2)
    scale=float(np.max(np.ptp(p.reshape(-1,3),axis=0)))
    if scale <= 0 or (l <= 1e-12*scale**2).any():
        raise ValueError("singular mid-surface derivatives")
    n /= l[...,None]
    # Treat abrupt normal reversals as a diagnostic failure, not repair authority.
    if any(np.any(np.sum(x*y,axis=-1) <= 0)
           for x,y in ((n[1:],n[:-1]),(n[:,1:],n[:,:-1]))):
        raise ValueError("adjacent mid-surface normals reverse")
    return n


def taper_thickness(mid, nominal, *, width_fraction=.15, curvature_fraction=.25):
    """A conservative geometric hypothesis, not measured thickness.
    
    Cap requested thickness by cross-span and a discrete local curvature-radius
    estimate. Even this cap cannot guarantee clearance or acceptable strength.
    """
    p = _grid(mid)
    t = np.broadcast_to(np.asarray(nominal,dtype=np.float64),p.shape[:2])
    if (not np.isfinite(t).all() or (t<=0).any()
            or not np.isfinite([width_fraction,curvature_fraction]).all()
            or not 0<width_fraction<=1 or not 0<curvature_fraction<=1):
        raise ValueError("positive finite nominal thickness and fractions <=1 required")
    n=grid_normals(p)
    du,dv=np.gradient(p,axis=(0,1));nu,nv=np.gradient(n,axis=(0,1))
    ru=np.linalg.norm(du,axis=2)/np.maximum(np.linalg.norm(nu,axis=2),1e-12)
    rv=np.linalg.norm(dv,axis=2)/np.maximum(np.linalg.norm(nv,axis=2),1e-12)
    width=np.linalg.norm(p[:,0]-p[:,-1],axis=1)[:,None]
    out=np.minimum(t,np.minimum(width_fraction*width,curvature_fraction*np.minimum(ru,rv)))
    if not np.isfinite(out).all() or (out<=0).any():
        raise ValueError("collapsed thickness hypothesis")
    return out


def normal_skins(mid, thickness):
    """Sample an explicit normal-offset hypothesis; no collision guarantee."""
    p = _grid(mid)
    t = np.broadcast_to(np.asarray(thickness,dtype=np.float64),p.shape[:2])
    if not np.isfinite(t).all() or (t <= 0).any():
        raise ValueError("positive finite thickness required")
    n = grid_normals(p)
    a,b = p+n*(t[...,None]/2), p-n*(t[...,None]/2)
    return a,b,shell_faces(a,b)


def vertex_normals(points, faces):
    """Area-weighted normals without mutating face order or other components."""
    p = np.asarray(points,dtype=np.float64); f=np.asarray(faces)
    if (p.ndim!=2 or p.shape[1]!=3 or not len(p) or not np.isfinite(p).all()
            or f.ndim!=2 or f.shape[1]!=3 or not len(f) or f.dtype.kind not in 'iu'
            or f.min()<0 or f.max()>=len(p)):raise ValueError("invalid indexed mesh")
    a,b,c=p[f.T]; cr=np.cross(b-a,c-a); n=np.zeros_like(p)
    for k in range(3): np.add.at(n,f[:,k],cr)
    l=np.linalg.norm(n,axis=1)
    if (l==0).any() or not np.isfinite(l).all():
        raise ValueError("undefined vertex normal")
    return n/l[:,None]
