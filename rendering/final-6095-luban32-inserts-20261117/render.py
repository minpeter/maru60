"""Render the exact verified four shells and nominal insert sleeves using Blender.

Shell geometry comes from the frozen exports. Only rigid display transforms
are used. Inserts show nominal installation locations, without knurling/threads.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

OUT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument('--preview', action='store_true')
args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
parts = json.loads((OUT / 'shell-meshes.json').read_text())
sites = json.loads((OUT / 'insert-sites.json').read_text())
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 16 if args.preview else 96
scene.cycles.adaptive_threshold = .06 if args.preview else .015
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 8
scene.render.resolution_x = 1000 if args.preview else 2400
scene.render.resolution_y = 700 if args.preview else 1680
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.world.use_nodes = True
background = scene.world.node_tree.nodes['Background']
background.inputs['Color'].default_value = (.78, .84, .95, 1)
background.inputs['Strength'].default_value = .32


def material(name, rgb, roughness=.42, metallic=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*rgb, 1)
    bsdf = mat.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (*rgb, 1)
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Metallic'].default_value = metallic
    return mat


blue = material('Blue identifies left exported half', (.045, .25, .55))
orange = material('Orange identifies right exported half', (.64, .20, .055))
brass = material('Nominal CANOT insert sleeves', (.60, .36, .095), .28, .82)
floor = material('Neutral studio floor', (.61, .61, .60), .85)
objects = []


def mesh_object(name, vertices, faces, mat, group):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(x * .001, y * .001, z * .001) for x, y, z in vertices], [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    objects.append((obj, group))
    return obj


for part in parts:
    name = part['name']
    mesh_object(name, part['vertices'], part['faces'], blue if name.endswith('Left') else orange,
                'top' if name.startswith('Top') else 'bottom')

for site in sites:
    count = 72
    vertices = []
    for z, radius in ((site['z_min'], site['outer_d'] / 2), (site['z_max'], site['outer_d'] / 2),
                      (site['z_max'], site['inner_d'] / 2), (site['z_min'], site['inner_d'] / 2)):
        for i in range(count):
            angle = 2 * math.pi * i / count
            vertices.append((site['x'] + radius * math.cos(angle), site['y'] + radius * math.sin(angle), z))
    faces = []
    for band in range(4):
        for i in range(count):
            j, following = (i + 1) % count, (band + 1) % 4
            faces.append((band * count + i, band * count + j, following * count + j, following * count + i))
    mesh_object(site['name'], vertices, faces, brass, site['part'])

bpy.ops.mesh.primitive_plane_add(size=3, location=(0, 0, 0))
ground = bpy.context.object
ground.name = 'Studio ground'
ground.data.materials.append(floor)
bpy.ops.object.camera_add()
camera = bpy.context.object
camera.data.type = 'ORTHO'
camera.data.clip_start = .001
camera.data.clip_end = 10
scene.camera = camera
for name, xyz, energy, size, color in (
    ('Warm key', (-.25, .15, .44), 3.0, .36, (1, .94, .86)),
    ('Cool fill', (.3, -.15, .30), 1.8, .30, (.86, .93, 1)),
    ('Rim', (-.08, -.4, .28), 2.2, .25, (1, 1, 1)),
):
    bpy.ops.object.light_add(type='AREA', location=xyz)
    light = bpy.context.object
    light.name = name
    light.data.energy, light.data.shape, light.data.size = energy, 'DISK', size
    light.data.color = color
    light.rotation_euler = (Vector((0, 0, .01)) - light.location).to_track_quat('-Z', 'Y').to_euler()

views = [
    {'name': 'assembled', 'group': 'all', 'rotation_x': 174, 'offset': (.24, .36, .36)},
    {'name': 'top-interior', 'group': 'top', 'rotation_x': 0, 'offset': (.08, -.06, .52)},
    {'name': 'bottom-interior', 'group': 'bottom', 'rotation_x': 180, 'offset': (.12, .21, .47)},
]
receipts = []
for view in views:
    rotation = Matrix.Rotation(math.radians(view['rotation_x']), 4, 'X')
    visible = []
    for obj, group in objects:
        obj.hide_render = view['group'] not in ('all', group)
        obj.matrix_world = rotation
        if not obj.hide_render:
            visible.append(obj)
    corners = [rotation @ Vector(corner) for obj in visible for corner in obj.bound_box]
    lo = Vector(tuple(min(v[i] for v in corners) for i in range(3)))
    hi = Vector(tuple(max(v[i] for v in corners) for i in range(3)))
    translation = Vector((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z + .001))
    for obj in visible:
        obj.matrix_world = Matrix.Translation(translation) @ rotation
    focus = Vector((0, 0, (hi.z - lo.z) * .45 + .001))
    camera.location = focus + Vector(view['offset'])
    camera.rotation_euler = (focus - camera.location).to_track_quat('-Z', 'Y').to_euler()
    camera.data.ortho_scale = .37
    bpy.context.view_layer.update()
    world_corners = [obj.matrix_world @ Vector(corner) for obj in visible for corner in obj.bound_box]
    for _ in range(30):
        projected = [world_to_camera_view(scene, camera, v) for v in world_corners]
        if all(.06 <= v.x <= .94 and .07 <= v.y <= .93 for v in projected):
            break
        camera.data.ortho_scale *= 1.06
    else:
        raise RuntimeError('Could not frame all shell bounds')
    filename = view['name'] + ('-preview' if args.preview else '') + '.png'
    scene.render.filepath = str(OUT / filename)
    start = time.monotonic()
    print('RENDER_START', filename, flush=True)
    bpy.ops.render.render(write_still=True)
    receipts.append({'image': filename, 'seconds': round(time.monotonic() - start, 2),
                     'sha256': hashlib.sha256((OUT / filename).read_bytes()).hexdigest(),
                     'pose': view, 'shell_count': 4 if view['group'] == 'all' else 2,
                     'insert_count': 16 if view['group'] == 'all' else 8})
    print('RENDER_DONE', filename, flush=True)
if not args.preview:
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'final-6095-luban32-inserts.blend'))
receipt = {'blender': bpy.app.version_string, 'engine': 'Cycles CPU', 'samples': scene.cycles.samples,
           'resolution': [scene.render.resolution_x, scene.render.resolution_y],
           'shell_geometry_unchanged': True, 'display_transforms': 'rigid rotation/translation only',
           'hardware': 'Nominal OD3.5/L3 insert sleeves; no threads, knurling, ball catches, PCB or gasket plate modeled',
           'color': 'Blue/orange identify exported left/right pieces; not a print material selection',
           'input_sha256': {name: hashlib.sha256((OUT / name).read_bytes()).hexdigest()
                            for name in ('shell-meshes.json', 'insert-sites.json', 'render.py')},
           'renders': receipts}
(OUT / ('preview-receipt.json' if args.preview else 'render-receipt.json')).write_text(json.dumps(receipt, indent=2) + '\n')
