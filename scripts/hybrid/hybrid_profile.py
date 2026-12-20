"""Opt-in local profile-constrained sculpting; not recovery of measured depth.

The profile constrains the row-wise outer silhouette envelope. A smooth
cross section between artist-chosen landmarks is a shape hypothesis.
Opposing camera silhouettes repeat an axis; do not count them as independent.
"""
import numpy as np

def paired_profile(left_mask, right_mask, *, center, scale, max_disagreement_px=2):
    """Return positive-front coordinate per row and usability flags.

    Matched upright orthographic side images, front toward right in the
    first, front toward left in the second. center is the common projected
    zero pixel; returned coordinates use pixel centers. Empty rows and
    disagreeing rows are flagged unavailable, not interpolated silently.
    """
    a,b=np.asarray(left_mask),np.asarray(right_mask)
    if (a.ndim!=2 or a.shape!=b.shape or a.dtype!=bool or b.dtype!=bool
            or min(a.shape)<1 or not np.isfinite([center,scale,max_disagreement_px]).all()
            or scale<=0 or max_disagreement_px<0 or not 0<=center<=a.shape[1]):
        raise ValueError("invalid paired masks or calibration")
    present=a.any(1)&b.any(1)
    right=a.shape[1]-1-np.argmax(a[:,::-1],axis=1)+.5
    left=np.argmax(b,axis=1)+.5
    x1=right-center;x2=center-left
    ok=present&(abs(x1-x2)<=max_disagreement_px)
    result=np.full(len(a),np.nan)
    result[ok]=(x1[ok]+x2[ok])/(2*scale)
    return result,ok

def smoothstep(t):
    t=np.clip(np.asarray(t,dtype=float),0,1)
    return t*t*(3-2*t)

def cross_section(old, x, y, *, halfwidth, y_low, y_high, fade_y,
                  left, right, crest, exponent=1.5, fade_x=.30,
                  max_shift=np.inf):
    """Fit a rounded front-depth chart with a compact blend to old depth.

    x is signed distance from the centerline in the same units as halfwidth.
    Rows supply the two boundary depth samples and silhouette-derived crest.
    Positive and negative deltas are permitted. Outside support is exact.
    The shape is not measured, and no surface/assembly clearance is implied.
    """
    old,x,y,halfwidth,left,right,crest=np.broadcast_arrays(
        *[np.asarray(v,dtype=float) for v in (old,x,y,halfwidth,left,right,crest)])
    if (not np.isfinite(np.stack([old,x,y,halfwidth,left,right,crest])).all()
            or not np.isfinite([y_low,y_high,fade_y,exponent,fade_x]).all()
            or (halfwidth<=0).any() or y_high<=y_low or not 0<fade_y<=(y_high-y_low)/2
            or not 1<=exponent<=4 or not 0<fade_x<=1
            or np.isnan(max_shift) or max_shift<=0):
        raise ValueError("invalid patch parameters")
    t=np.clip(x/halfwidth,-1,1)
    base=(left+right)/2+(right-left)*t/2
    target=base+(crest-(left+right)/2)*np.maximum(0,1-t*t)**exponent
    w=smoothstep((1-np.abs(x/halfwidth))/fade_x)*smoothstep((y-y_low)/fade_y)*smoothstep((y_high-y)/fade_y)
    shift=np.clip(w*(target-old),-max_shift,max_shift)
    return np.where(w>0,old+shift,old)

def protected_vertex_ring(faces, moved):
    """Normals can change only on vertices incident to a moved face."""
    f=np.asarray(faces);m=np.asarray(moved)
    if (f.ndim!=2 or f.shape[1]!=3 or f.dtype.kind not in "iu" or m.ndim!=1 or m.dtype!=bool
            or not len(m) or (len(f) and (f.min()<0 or f.max()>=len(m)))):
        raise ValueError("invalid indexed topology or moved flags")
    incident=m[f].any(1)
    ring=np.zeros_like(m);ring[f[incident].ravel()]=True
    return incident,ring
