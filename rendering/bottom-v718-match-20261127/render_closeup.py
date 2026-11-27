"""Render updated bottom-interior and a close-up of the USB-side gasket corner (CAP_MOUTH_R = 1.80 mm).

Usage:
  uv run python rendering/bottom-v718-match-20261127/render.py --export
  blender --background --factory-startup --threads 24 --python rendering/bottom-v718-match-20261127/render_closeup.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import time

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

OUT = Path(__file__).resolve().parent
parts = json.loads((OUT / "shell-meshes.json").read_text())
sites = json.loads((OUT / "insert-sites.json").read_text())

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 56
scene.cycles.adaptive_threshold = 0.02
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 8
scene.render.resolution_x = 1800
scene.render.resolution_y = 1260
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"

scene.world.use_nodes = True
bg = scene.world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.82, 0.86, 0.94, 1.0)
bg.inputs["Strength"].default_value = 0.38


def make_mat(name: str, rgb: tuple[float, float, float], roughness: float = 0.45, metallic: float = 0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*rgb, 1.0)
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat


mat_blue = make_mat("Diag_Left_Blue", (0.045, 0.25, 0.55), roughness=0.42)
mat_orange = make_mat("Diag_Right_Orange", (0.64, 0.20, 0.055), roughness=0.42)
mat_brass = make_mat("CANOT_M2_Brass", (0.62, 0.38, 0.10), roughness=0.28, metallic=0.84)
mat_floor = make_mat("Studio_Floor", (0.68, 0.69, 0.71), roughness=0.86)


def add_mesh(name: str, vertices, faces, mat):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(x * 0.001, y * 0.001, z * 0.001) for x, y, z in vertices], [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


visible = []
for part in parts:
    if not part["name"].startswith("Bottom"):
        continue
    mat = mat_blue if part["name"].endswith("Left") else mat_orange
    visible.append(add_mesh(part["name"], part["vertices"], part["faces"], mat))

for site in sites:
    if site["part"] != "bottom":
        continue
    count = 64
    vertices = []
    for z, radius in (
        (site["z_min"], site["outer_d"] / 2),
        (site["z_max"], site["outer_d"] / 2),
        (site["z_max"], site["inner_d"] / 2),
        (site["z_min"], site["inner_d"] / 2),
    ):
        for i in range(count):
            angle = 2 * math.pi * i / count
            vertices.append((site["x"] + radius * math.cos(angle), site["y"] + radius * math.sin(angle), z))
    faces = []
    for band in range(4):
        for i in range(count):
            j = (i + 1) % count
            nxt = (band + 1) % 4
            faces.append((band * count + i, band * count + j, nxt * count + j, nxt * count + i))
    visible.append(add_mesh(site["name"], vertices, faces, mat_brass))

bpy.ops.mesh.primitive_plane_add(size=4.0, location=(0, 0, 0))
ground = bpy.context.object
ground.data.materials.append(mat_floor)

bpy.ops.object.camera_add()
camera = bpy.context.object
camera.data.type = "ORTHO"
camera.data.clip_start = 0.001
camera.data.clip_end = 10.0
scene.camera = camera

for name, xyz, energy, size, color in (
    ("Key_Front", (-0.28, 0.24, 0.46), 3.0, 0.42, (1.0, 0.95, 0.89)),
    ("Fill_Right", (0.34, 0.08, 0.34), 2.0, 0.36, (0.88, 0.94, 1.0)),
    ("Key_Rear", (0.26, -0.36, 0.36), 2.8, 0.38, (1.0, 0.97, 0.93)),
    ("Rim_BackLeft", (-0.26, -0.32, 0.28), 1.8, 0.30, (0.90, 0.95, 1.0)),
):
    bpy.ops.object.light_add(type="AREA", location=xyz)
    light = bpy.context.object
    light.data.energy = energy
    light.data.shape = "DISK"
    light.data.size = size
    light.data.color = color
    light.rotation_euler = (Vector((0, 0, 0.012)) - light.location).to_track_quat("-Z", "Y").to_euler()

rotation = Matrix.Rotation(math.radians(174), 4, "X")
for obj in visible:
    obj.matrix_world = rotation
corners = [rotation @ Vector(c) for obj in visible for c in obj.bound_box]
lo = Vector(tuple(min(v[i] for v in corners) for i in range(3)))
hi = Vector(tuple(max(v[i] for v in corners) for i in range(3)))
translation = Vector((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z + 0.0005))
xform = Matrix.Translation(translation) @ rotation
for obj in visible:
    obj.matrix_world = xform

# 1. Close-up of the USB bridge + gasket recess corner (world X=117.1, Y=190.5, Z_p=11.0)
target = xform @ Vector((0.116, 0.190, 0.011))
camera.location = target + Vector((0.045, 0.090, 0.145))
camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
camera.data.ortho_scale = 0.068
scene.render.resolution_x = 1600
scene.render.resolution_y = 1000
scene.render.filepath = str(OUT / "usb-gasket-corner-r1p8-closeup.png")
t0 = time.monotonic()
print("RENDER_START usb-gasket-corner-r1p8-closeup.png", flush=True)
bpy.ops.render.render(write_still=True)
print("RENDER_DONE usb-gasket-corner-r1p8-closeup.png", f"{time.monotonic() - t0:.2f}s", flush=True)

# 2. Updated full bottom-interior
focus = Vector((0, 0, (hi.z - lo.z) * 0.45 + 0.0005))
camera.location = focus + Vector((0.12, 0.24, 0.46))
camera.rotation_euler = (focus - camera.location).to_track_quat("-Z", "Y").to_euler()
camera.data.ortho_scale = 0.30
scene.render.resolution_x = 1800
scene.render.resolution_y = 1260
bpy.context.view_layer.update()
world_corners = [obj.matrix_world @ Vector(c) for obj in visible for c in obj.bound_box]
for _ in range(40):
    projected = [world_to_camera_view(scene, camera, v) for v in world_corners]
    if all(0.055 <= v.x <= 0.945 and 0.065 <= v.y <= 0.935 for v in projected):
        break
    camera.data.ortho_scale *= 1.04
scene.render.filepath = str(OUT / "bottom-interior.png")
t0 = time.monotonic()
print("RENDER_START bottom-interior.png", flush=True)
bpy.ops.render.render(write_still=True)
print("RENDER_DONE bottom-interior.png", f"{time.monotonic() - t0:.2f}s", flush=True)
