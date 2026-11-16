"""Inspect the frozen, printed upper coupon; only face colors and cameras change."""
import hashlib
import json
from pathlib import Path
import time

import bpy
from mathutils import Vector

OUT = Path(__file__).resolve().parent
SOURCE = OUT.parent / 'luban32-fit-coupon-20261115/geometry.json'
data = json.loads(SOURCE.read_text())
part = next(p for p in data['parts'] if p['name'] == 'upper')
cx, cy = data['center']

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 48
scene.cycles.use_denoising = True
scene.render.resolution_x = 1600
scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.view_settings.exposure = -1.0
scene.world.use_nodes = True
scene.world.node_tree.nodes['Background'].inputs['Color'].default_value = (.75, .82, 1, 1)
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = .45


def material(name, color):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (*color, 1)
    bsdf.inputs['Roughness'].default_value = .58
    return m


white = material('White PLA appearance', (.82, .80, .75))
orange = material('Inspection highlight only', (.85, .10, .005))
floor_mat = material('Backdrop', (.42, .47, .53))
mesh = bpy.data.meshes.new('Exact printed upper coupon')
mesh.from_pydata([((x-cx)*.001, (y-cy)*.001, z*.001) for x, y, z in part['vertices']], [], part['faces'])
mesh.update()
obj = bpy.data.objects.new(mesh.name, mesh)
bpy.context.collection.objects.link(obj)
mesh.materials.append(white)
mesh.materials.append(orange)

bpy.ops.mesh.primitive_plane_add(size=2, location=(0, 0, -.00015))
bpy.context.object.data.materials.append(floor_mat)
focus = Vector((0, -.0015, .008))
bpy.ops.object.camera_add(location=(.035, .071, .068))
camera = bpy.context.object
camera.data.type = 'ORTHO'
camera.data.ortho_scale = .062
camera.data.clip_start = .001
camera.rotation_euler = (focus-camera.location).to_track_quat('-Z', 'Y').to_euler()
scene.camera = camera
for xyz, energy, size in [((-.04, .07, .12), .65, .09), ((.09, -.02, .10), .45, .08), ((-.06, -.05, .09), .4, .07)]:
    bpy.ops.object.light_add(type='AREA', location=xyz)
    light = bpy.context.object
    light.data.energy = energy
    light.data.shape = 'DISK'
    light.data.size = size
    light.rotation_euler = (focus-light.location).to_track_quat('-Z', 'Y').to_euler()

receipt = {'source': str(SOURCE), 'geometry_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
           'part': 'upper', 'geometry_modified': False, 'engine': 'Cycles CPU', 'samples': 48, 'views': []}
for highlighted in (False, True):
    for face, indices in zip(mesh.polygons, part['faces']):
        points = [part['vertices'][i] for i in indices]
        lip = (min(v[1] for v in points) >= 90.5373
               and min(v[2] for v in points) >= 4.9999
               and max(v[2] for v in points) <= 6.3001
               and max(v[2] for v in points) > 5.001)
        face.material_index = int(highlighted and lip)
    name = 'upper-lip-highlight.png' if highlighted else 'upper-white.png'
    scene.render.filepath = str(OUT / name)
    start = time.time()
    bpy.ops.render.render(write_still=True)
    receipt['views'].append({'file': name, 'seconds': round(time.time()-start, 2)})
(OUT / 'render-receipt.json').write_text(json.dumps(receipt, indent=2)+'\n')
print('UPPER_LIP_RENDER_COMPLETE', flush=True)
