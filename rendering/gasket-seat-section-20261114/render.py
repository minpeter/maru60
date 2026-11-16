"""GPU render on llm-labs; annotation coordinates projected from actual CAD planes."""
from pathlib import Path
import json
import time

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

OUT = Path(__file__).resolve().parent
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
scene.cycles.samples = 192
scene.cycles.adaptive_threshold = 0.012
scene.cycles.use_denoising = True
scene.cycles.denoiser = 'OPENIMAGEDENOISE'
scene.cycles.max_bounces = 6
scene.render.resolution_x = 2200
scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.film_transparent = True
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.world.use_nodes = True
bg = scene.world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (.80, .86, 1.0, 1)
bg.inputs['Strength'].default_value = .45

def mat(name, color):
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*color, 1)
    material.use_nodes = True
    bsdf = material.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (*color, 1)
    bsdf.inputs['Roughness'].default_value = .48
    return material

materials = {'Upper': mat('Upper housing / blue', (.055, .29, .58)),
             'Lower': mat('Lower housing / orange', (.73, .24, .065))}

def point(x, y, zp):
    # Rigid 180-degree rotation about X. Z is up in the rendered assembly.
    return Vector(((x - 105) * .001, -(y - 87.57) * .001, -zp * .001))

for part in json.loads((OUT / 'section-meshes.json').read_text()):
    mesh = bpy.data.meshes.new(part['name'])
    mesh.from_pydata([point(*v) for v in part['vertices']], [], part['faces'])
    mesh.update()
    obj = bpy.data.objects.new(part['name'], mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(materials[part['name']])

focus = Vector((0, -.0015, -.008))
def aim(obj):
    obj.rotation_euler = (focus - obj.location).to_track_quat('-Z', 'Y').to_euler()

bpy.ops.object.camera_add(location=(.012, .130, .020))
camera = bpy.context.object
camera.data.type = 'ORTHO'
camera.data.ortho_scale = .079
camera.data.clip_start = .001
aim(camera)
scene.camera = camera
for name, location, energy, size in [
    ('Large key', (-.05, .075, .10), .34, .10),
    ('Front fill', (.08, .09, .02), .16, .08),
    ('Back rim', (-.03, -.08, .065), .25, .07),
]:
    bpy.ops.object.light_add(type='AREA', location=location)
    light = bpy.context.object
    light.name = name
    light.data.energy = energy
    light.data.shape = 'DISK'
    light.data.size = size
    aim(light)

bpy.context.view_layer.update()
def project(x, zp):
    p = world_to_camera_view(scene, camera, point(x, 87.57, zp))
    return [round(p.x * 2200, 2), round((1-p.y) * 1000, 2)]

points = {f'{name}_{key}': project(x, z) for name, x in
          [('left', 83.1), ('right', 126.8), ('total', 103), ('parts', 116), ('shoulder', 132)]
          for key, z in [('upper', 6.3), ('mate', 9.69), ('lower', 10.74)]}
(OUT / 'projection.json').write_text(json.dumps(points, indent=2))
scene.render.filepath = str(OUT / 'section-raw.png')
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'gasket-seat-section.blend'))
start = time.time()
print('GPU_RENDER_START', devices, flush=True)
bpy.ops.render.render(write_still=True)
(OUT / 'render-receipt.json').write_text(json.dumps({
    'backend': 'HIP', 'device': 'GPU', 'devices': devices,
    'blender': bpy.app.version_string, 'samples': scene.cycles.samples,
    'resolution': [2200, 1000], 'seconds': round(time.time()-start, 2)
}, indent=2))
print('GPU_RENDER_COMPLETE', flush=True)
