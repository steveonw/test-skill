"""Use Blender 4.3+ in background mode to check freshly generated studio runs."""
import sys
import json
from pathlib import Path
import bpy
import numpy as np

def verify(folder):
    info=json.loads((folder/'report.json').read_text())
    dims=np.diff(np.array(info['mesh']['bounds']),axis=0)[0,[0,2,1]]*info['output_scale']
    expected=info.get('formats',['glb'])
    for ext in ('glb','obj','stl','blend'):
        path=folder/('model.'+ext)
        if not path.is_file():
            if ext in expected: raise FileNotFoundError(path)
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if ext=='glb': bpy.ops.import_scene.gltf(filepath=str(path))
        if ext=='obj': bpy.ops.wm.obj_import(filepath=str(path),forward_axis='NEGATIVE_Z',up_axis='Y')
        if ext=='stl': bpy.ops.wm.stl_import(filepath=str(path),forward_axis='NEGATIVE_Z',up_axis='Y')
        if ext=='blend': bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
        bpy.context.view_layer.update()
        objs=[o for o in bpy.context.scene.objects if o.type=='MESH']
        if len(objs)!=1: raise ValueError(f'Expected one mesh in {path}')
        obj=objs[0]
        n=len(obj.data.vertices)
        tris=len(obj.data.polygons)
        if n<3 or not tris or tris!=info['mesh']['triangles']:
            raise ValueError(f'Unexpected face count in {path}')
        xyz=np.empty(n*3,dtype=np.float32)
        obj.data.vertices.foreach_get('co',xyz)
        world=xyz.reshape(-1,3)@np.array(obj.matrix_world)[:3,:3].T
        size=np.ptp(world,axis=0)
        if not np.isfinite(world).all() or not np.allclose(size,dims,rtol=.0001,atol=1e-6):
            raise ValueError(f'Invalid transformed dimensions for {path}: {size}, expected {dims}')
        if ext!='stl' and not obj.data.color_attributes:
            raise ValueError(f'No color attribute in {path}')
        print('PASS',folder.name,ext,n,'vertices,',tris,'faces, XYZ extents',size,flush=True)

if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:]
    if not args: raise ValueError('Provide one or more studio output folders')
    for directory in args: verify(Path(directory).resolve())
