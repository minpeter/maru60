"""Project dimensions on the saved v7.16 view; render an uncut side-wall detail."""
from pathlib import Path
import json
import time

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

OUT=Path(__file__).resolve().parent
data=json.loads((OUT/'dimensions.json').read_text())
scene=bpy.context.scene
camera=scene.camera
def project(x,y,z):
    p=world_to_camera_view(scene,camera,Vector((x*.001,y*.001,z*.001)))
    return [round(p.x*scene.render.resolution_x,3),round((1-p.y)*scene.render.resolution_y,3)]

x0,y0,x1,y1=data['inner_bounds_world']
lip=data['lip_z']
seat=data['seat_z']
overview={
    'width':[project(x0,143,lip),project(x1,143,lip)],
    'length':[project(88,y0,lip),project(88,y1,lip)],
    'radius':project(x0+2-2**.5,y1-2+2**.5,lip),
    'depth_site':project(x0,(y0+y1)/2,(lip+seat)/2),
}
ox0,oy0,ox1,oy1=data['opening_bounds_world']
overview['opening_width']=[project(ox0,143,0),project(ox1,143,0)]
overview['opening_length']=[project(88,oy0,0),project(88,oy1,0)]
(OUT/'overview-projection.json').write_text(json.dumps(overview,indent=2))

prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='HIP'
prefs.refresh_devices()
for device in prefs.devices:
    device.use=device.type=='HIP'
devices=[{'name':d.name,'type':d.type,'enabled':d.use} for d in prefs.devices]
assert any(d['type']=='HIP' and d['enabled'] for d in devices)
scene.cycles.device='GPU'
scene.cycles.samples=128
scene.cycles.adaptive_threshold=.015
scene.render.resolution_x=1800
scene.render.resolution_y=1100
focus=Vector((x0*.001,.13886,.0145))
camera.location=focus+Vector((.110,-.035,.068))
camera.rotation_euler=(focus-camera.location).to_track_quat('-Z','Y').to_euler()
camera.data.ortho_scale=.052
bpy.context.view_layer.update()
detail={
    'seat':project(x0,138.86,seat),
    'lip':project(x0,138.86,lip),
    'seat_label':project(x0+1,153,seat),
    'lip_label':project(x0-1,151,lip),
}
(OUT/'depth-projection.json').write_text(json.dumps(detail,indent=2))
scene.render.filepath=str(OUT/'depth-raw.png')
start=time.time()
bpy.ops.render.render(write_still=True)
(OUT/'depth-render-receipt.json').write_text(json.dumps({
    'source_scene':'../maru60-v7.16-two-tone.blend','geometry_changes':False,
    'device':'GPU','backend':'HIP','devices':devices,
    'resolution':[1800,1100],'seconds':round(time.time()-start,2),
},indent=2))
print('Depth detail rendered; geometry unchanged.',flush=True)
