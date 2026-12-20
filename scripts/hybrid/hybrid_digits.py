"""Artist-guided digit section fitting from a registered silhouette and prior geometry.

One cross-section is an inferred shape, not measured depth. This module never
selects a hand or claims that a projected 2-D gap proves a hidden cavity.
"""
import numpy as np

def foreground_runs(mask,min_run=1):
    a=np.asarray(mask)
    if a.ndim!=1 or a.dtype!=bool or not isinstance(min_run,(int,np.integer)) or min_run<1:
        raise ValueError("expected Boolean scanline and positive integer run length")
    t=np.diff(np.r_[False,a,False].astype(np.int8));s=np.flatnonzero(t==1);e=np.flatnonzero(t==-1)
    return [(int(x),int(y)) for x,y in zip(s,e) if y-x>=min_run]

def lane_bounds(seeds):
    """Return lane boundaries midway between strictly ordered nonoverlapping seed runs."""
    a=np.asarray(seeds,dtype=float)
    if a.ndim!=2 or a.shape[1]!=2 or len(a)<2 or not np.isfinite(a).all() or (a[:,1]<=a[:,0]).any() or (a[:-1,1]>a[1:,0]).any():
        raise ValueError("need ordered separate positive-width seed runs")
    return (a[:-1,1]+a[1:,0])/2

def section_limits(mask, coords, boundaries):
    """For each chosen lane, estimate its silhouette min/max from occupied samples.

    An absent lane returns NaN; the caller must not turn an absent observation
    into a solid section. A merged run assigned to lanes is an artistic prior.
    """
    a=np.asarray(mask);z=np.asarray(coords,dtype=float);b=np.asarray(boundaries,dtype=float)
    if a.dtype!=bool or a.ndim!=2 or z.ndim!=1 or a.shape[1]!=len(z) or len(z)<2 or b.ndim!=1 or not np.isfinite(z).all() or not np.isfinite(b).all() or (np.diff(z)<=0).any() or (np.diff(b)<=0).any():
        raise ValueError("invalid scanline coordinates or lane boundaries")
    bins=np.searchsorted(b,z,side="right");out=np.full((len(a),len(b)+1,2),np.nan)
    for k in range(len(b)+1):
        ids=np.flatnonzero(bins==k)
        if len(ids)==0:continue
        for i in range(len(a)):
            q=ids[a[i,ids]]
            if len(q):out[i,k]=(z[q[0]],z[q[-1]])
    return out

def ellipse_field(y,z,cy,cz,ry,rz,slope=0.):
    """Positive inside fitted tilted elliptical section; not exact signed distance."""
    if not np.isfinite([cy,cz,ry,rz,slope]).all() or ry<=0 or rz<=0:raise ValueError("invalid ellipse")
    y,z=np.broadcast_arrays(np.asarray(y,float),np.asarray(z,float))
    if not(np.isfinite(y).all() and np.isfinite(z).all()):raise ValueError("invalid samples")
    a=(y-cy-slope*(z-cz))/ry;b=(z-cz)/rz
    return (1-np.sqrt(a*a+b*b))*min(ry,rz)

def compact_blend(x, start, stop):
    """C1 transition from unchanged prior to fully proposed part."""
    if not np.isfinite([start,stop]).all() or not stop>start:raise ValueError("invalid transition")
    t=np.clip((np.asarray(x,float)-start)/(stop-start),0,1)
    if not np.isfinite(t).all():raise ValueError("invalid positions")
    return t*t*(3-2*t)

def blend_fields(prior,proposal,weight,strength=1.):
    a,b,w=np.broadcast_arrays(np.asarray(prior,float),np.asarray(proposal,float),np.asarray(weight,float))
    if not np.isfinite(a).all() or not np.isfinite(b).all() or not np.isfinite(w).all() or (w<0).any() or (w>1).any() or not np.isfinite(strength) or not 0<=strength<=1:raise ValueError("invalid field or blend")
    t=w*strength
    return np.where(t==0,a,np.where(t==1,b,(1-t)*a+t*b))
