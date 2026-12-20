"""Measure registered meshes on identical orthographic cameras, without fitting."""
import argparse
import json
from pathlib import Path
from reconstruct import read_views,score,prior,Raster
import numpy as np

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('images',type=Path)
    a.add_argument('models',nargs='+',type=Path,help='Registered OBJ, PLY or STL in camera units')
    a.add_argument('--out',required=True,type=Path,help='Fresh JSON output filename')
    a.add_argument('--cameras',type=Path,required=True)
    a.add_argument('--views',help='List of image stems separated by commas')
    a.add_argument('--background',type=int,nargs=3)
    a.add_argument('--threshold',type=int,default=10)
    a.add_argument('--masks',type=Path)
    a.add_argument('--depth',type=Path)
    a.add_argument('--depth-offset',type=float,default=32768)
    a.add_argument('--depth-scale',type=float,default=54500)
    a.set_defaults(align=None,angles=None,scale=None,lathe=False)
    opt=a.parse_args()
    if opt.out.exists(): a.error('Use a new JSON file for --out')
    if opt.depth_scale<=0 or not np.isfinite([opt.depth_scale,opt.depth_offset]).all():
        a.error('Check depth encoding')
    views=read_views(opt)
    raster=Raster()
    records=[]
    for i,path in enumerate(opt.models):
        p,f=prior(path)
        rows=score(p,f,views,raster)
        mean=float(np.mean([r['iou'] for r in rows]))
        result=dict(index=i+1,model=path.name,mean_iou=mean,views=rows)
        if opt.depth:
            errors=[r['mean_abs_depth_error'] for r in rows if r['mean_abs_depth_error'] is not None]
            result['depth_overlap_views']=len(errors)
            result['mean_abs_depth_error']=float(np.mean(errors)) if errors else None
        print(i+1,path.name,'mean IoU',round(mean,6),'depth error',result.get('mean_abs_depth_error'))
        records.append(result)
    with opt.out.open('x') as dst:
        json.dump(dict(cameras=[v.camera() for v in views],models=records),dst,indent=2,allow_nan=False)
        dst.write('\n')

if __name__=='__main__':
    main()
