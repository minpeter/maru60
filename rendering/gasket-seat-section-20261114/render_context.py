"""Full assembly with local viewing channel, on llm-labs HIP GPU.

The detail is cropped from the full high-resolution render by compose_context.py.
"""
from pathlib import Path
import argparse
import json
import sys
import time

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

OUT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--preview', action='store_true')
args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'HIP'
prefs.refresh_devices()
for device in prefs.devices:
    device.use = device.type == 'HIP'
devices = [{'name': d.name, 'type': d.type, 'enabled': d.use} for d in prefs.devices]
assert any(d['enabled'] and d['type'] == 'HIP' for d in devices), devices
scene.cycles.device = 'GPU'
scene.cycles.samples = 24 if args.preview else 160
scene.cycles.adaptive_threshold = .035 if args.preview else .014
scene.cycles.use_denoising = True
scene.cycles.denoiser = 'OPENIMAGEDENOISE'
scene.cycles.max_bounces = 6
scene.render.resolution_x = 1400 if args.preview else 5400
scene.render.resolution_y = 1050 if args.preview else 4050
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.film_transparent = True
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.world.use_nodes = True
bg = scene.world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (.8, .86, 1, 1)
bg.inputs['Strength'].default_value = .40

def material(name, color):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color,1)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (*color,1)
    bsdf.inputs['Roughness'].default_value = .42
    return mat

materials = {'Upper': material('Upper housing blue', (.055, .25, .48)),
             'Lower': material('Lower housing orange', (.68, .22, .06))}

def point(x, y, zp):
    return Vector((x*.001, -y*.001, -zp*.001))

objects = {'intact': [], 'cutaway': []}
for part in json.loads((OUT / 'context-meshes.json').read_text()):
    mesh = bpy.data.meshes.new(part['name']+'_'+part['mode'])
    mesh.from_pydata([point(*v) for v in part['vertices']], [], part['faces'])
    mesh.update()
    obj = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(materials[part['role']])
    objects[part['mode']].append(obj)

focus = Vector((0, -.100, -.009))
def aim(obj):
    obj.rotation_euler = (focus-obj.location).to_track_quat('-Z','Y').to_euler()

bpy.ops.object.camera_add(location=(.19, .44, .33))
cam = bpy.context.object
cam.data.type = 'ORTHO'
cam.data.ortho_scale = .390
cam.data.clip_start = .001
aim(cam)
scene.camera = cam

for name, location, energy, size in [
    ('Large key', (-.15, .25, .45), 3.7, .30),
    ('Front fill', (.35, .25, .18), 1.9, .25),
    ('Rear rim', (-.15, -.40, .30), 2.8, .23),
]:
    bpy.ops.object.light_add(type='AREA', location=location)
    light = bpy.context.object
    light.name = name
    light.data.energy = energy
    light.data.shape = 'DISK'
    light.data.size = size
    aim(light)

bpy.context.view_layer.update()
def project(x, y, z):
    q = world_to_camera_view(scene, cam, point(x,y,z))
    return [round(q.x*scene.render.resolution_x,3), round((1-q.y)*scene.render.resolution_y,3)]

projection = {f'{name}_{key}': project(x, 87.57, z)
              for name,x in [('left',83.1),('right',126.8),('total',101),('parts',116),('shoulder',132)]
              for key,z in [('upper',6.3),('mate',9.69),('lower',10.74)]}
projection['detail_corners'] = [project(x, y, z) for x in [74,136] for y in [86,96] for z in [-1,23]]
projection['target'] = project(105,87.57,8.52)
projection['wrist'] = project(-28,33,0)
projection['keys'] = project(-16,140,18.2)
projection['upper_label'] = project(-104,188,0)
projection['lower_label'] = project(-146,142,25)
(OUT / ('context-preview-projection.json' if args.preview else 'context-projection.json')).write_text(json.dumps(projection,indent=2))

receipts = []
for mode in ['cutaway','intact']:
    for m,objs in objects.items():
        for obj in objs:
            obj.hide_render = m != mode
    scene.render.filepath = str(OUT / (f'context-{mode}-preview.png' if args.preview else f'context-{mode}.png'))
    start=time.time()
    print('RENDER_START',mode,devices,flush=True)
    bpy.ops.render.render(write_still=True)
    receipts.append({'mode':mode,'seconds':round(time.time()-start,2), 'file':Path(scene.render.filepath).name})
    if args.preview:
        break

if not args.preview:
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'gasket-context.blend'))
    (OUT / 'context-render-receipt.json').write_text(json.dumps({
        'backend':'HIP','device':'GPU','devices':devices,'blender':bpy.app.version_string,
        'resolution':[scene.render.resolution_x,scene.render.resolution_y],
        'samples':scene.cycles.samples,'renders':receipts,
    },indent=2))
print('RENDER_COMPLETE',receipts,flush=True)
