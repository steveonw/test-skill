"""Open the studio GLB and save a Blender scene. Run only through Blender."""
import bpy,sys
from pathlib import Path
folder=Path(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(folder/'model.glb'))
assert any(obj.type=='MESH' and len(obj.data.polygons) for obj in bpy.context.scene.objects)
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        area.spaces.active.shading.color_type='VERTEX'
        area.spaces.active.shading.light='FLAT'
        area.spaces.active.overlay.show_overlays=False
        with bpy.context.temp_override(area=area,region=next(r for r in area.regions if r.type=='WINDOW')):
            bpy.ops.view3d.view_all(center=False)
bpy.ops.wm.save_as_mainfile(filepath=str(folder/'model.blend'))
