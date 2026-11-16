"""Project the uncut rear gasket pocket beside USB in the existing full render."""
from pathlib import Path
import json

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

OUT = Path(__file__).resolve().parent
scene = bpy.context.scene
camera = scene.camera
def project(x,y,z):
    q=world_to_camera_view(scene,camera,Vector((x*.001,-y*.001,-z*.001)))
    return [round(q.x*scene.render.resolution_x,3),round((1-q.y)*scene.render.resolution_y,3)]

data={f'{name}_{key}':project(x,187.436,z)
      for name,x in [('left',74.5),('right',115.5),('total',93),('parts',105)]
      for key,z in [('upper',6.3),('mate',9.69),('lower',10.74)]}
data['detail_corners']=[project(x,y,z) for x in [69,137] for y in [181,196] for z in [-2,24]]
data['usb']=project(124.4975,187.5,15.5)
data['target']=project(94,187.436,8.52)
data['gasket_label']=project(87,183,18.2)
(OUT / 'usb-gasket-projection.json').write_text(json.dumps(data,indent=2))
print('Projected existing intact render; no rendering or geometry change.')
