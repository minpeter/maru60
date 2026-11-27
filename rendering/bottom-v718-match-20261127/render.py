"""Render the current v7.18-council-refined top case paired with its matching bottom case.

Usage:
  uv run python rendering/bottom-v718-match-20261127/render.py --export
  blender --background --factory-startup --threads 24 --python rendering/bottom-v718-match-20261127/render.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import time

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
TOP = ROOT / "build/6095-trimode/luban32-canot-inserts/topcase"
BOTTOM = ROOT / "build/6095-trimode/luban32-canot-inserts/no-battery-bay/bottomcase"


def export_meshes() -> None:
    sys.path.insert(0, str(ROOT))
    import trimesh
    from maru60.frames import pw
    from maru60.provenance import require_verified

    require_verified(TOP)
    require_verified(BOTTOM, (TOP,))

    upper = json.loads((TOP / "draft-report.json").read_text())
    lower = json.loads((BOTTOM / "draft-report.json").read_text())
    top_check = json.loads((TOP / "verification.json").read_text())
    bottom_check = json.loads((BOTTOM / "verification.json").read_text())
    for check in (top_check, bottom_check):
        assert check["status"] == "ALL_PASSED"
        assert check["board"] == "6095-trimode"
        assert check["catch_hardware"] == "luban32"
        assert check["inserts"] is True
    assert lower["battery_bay"] is False

    parts = []
    scene = trimesh.load_scene(TOP / "halves-world.3mf")
    for name in sorted(scene.graph.nodes_geometry):
        transform, geometry = scene.graph[name]
        mesh = scene.geometry[geometry].copy()
        mesh.apply_transform(transform)
        label = "TopLeft" if name == "LeftHalf" else "TopRight"
        assert name in ("LeftHalf", "RightHalf") and mesh.is_watertight
        parts.append({"name": label, "vertices": mesh.vertices.tolist(), "faces": mesh.faces.tolist()})

    for fname, label in (("bottom-left", "BottomLeft"), ("bottom-right", "BottomRight")):
        mesh = trimesh.load_mesh(BOTTOM / f"{fname}-world.stl")
        assert mesh.is_watertight
        parts.append({"name": label, "vertices": mesh.vertices.tolist(), "faces": mesh.faces.tolist()})

    (OUT / "shell-meshes.json").write_text(json.dumps(parts, separators=(",", ":")) + "\n")

    sites = []
    for site in lower["catches"]:
        x, y = pw(*site["strike_p"])
        for index, dx in enumerate((-5.5, 5.5), 1):
            sites.append({
                "name": f"U-{site['name']}.{index}",
                "part": "top",
                "x": x + dx,
                "y": y,
                "z_min": 2.0,
                "z_max": 5.0,
                "outer_d": 3.5,
                "inner_d": 2.0,
            })
        for index, pilot in enumerate(site["pilots"], 1):
            sites.append({
                "name": f"L-{site['name']}.{index}",
                "part": "bottom",
                "x": pilot["world"][0],
                "y": pilot["world"][1],
                "z_min": 16.0,
                "z_max": 19.0,
                "outer_d": 3.5,
                "inner_d": 2.0,
            })
    assert len(sites) == 16
    (OUT / "insert-sites.json").write_text(json.dumps(sites, indent=2) + "\n")
    print(f"Exported {len(parts)} verified shells and {len(sites)} insert sites to {OUT}")


def render_blender(preview: bool) -> None:
    import bpy
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Matrix, Vector

    parts = json.loads((OUT / "shell-meshes.json").read_text())
    sites = json.loads((OUT / "insert-sites.json").read_text())

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16 if preview else 56
    scene.cycles.adaptive_threshold = 0.05 if preview else 0.02
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 8
    scene.render.resolution_x = 1000 if preview else 1800
    scene.render.resolution_y = 700 if preview else 1260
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

    # Distinct diagnostic colors (left/right split visibility)
    mat_diag_blue = make_mat("Diag_Left_Blue", (0.045, 0.25, 0.55), roughness=0.42)
    mat_diag_orange = make_mat("Diag_Right_Orange", (0.64, 0.20, 0.055), roughness=0.42)
    # Realistic match colors (printed Bambu PLA Matte Blue #0078BF top + neutral matte light-gray PETG bottom)
    mat_pla_blue = make_mat("PLA_Matte_Blue_0078BF", (0.015, 0.19, 0.48), roughness=0.52)
    mat_petg_light = make_mat("PETG_Matte_LightGray", (0.72, 0.74, 0.77), roughness=0.38)
    mat_brass = make_mat("CANOT_M2_Brass", (0.62, 0.38, 0.10), roughness=0.28, metallic=0.84)
    mat_floor = make_mat("Studio_Floor", (0.68, 0.69, 0.71), roughness=0.86)

    shell_objs: dict[str, tuple[object, str]] = {}
    insert_objs: list[tuple[object, str]] = []

    def add_mesh(name: str, vertices, faces, mat):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([(x * 0.001, y * 0.001, z * 0.001) for x, y, z in vertices], [], faces)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.data.materials.append(mat)
        return obj

    for part in parts:
        name = part["name"]
        group = "top" if name.startswith("Top") else "bottom"
        obj = add_mesh(name, part["vertices"], part["faces"], mat_diag_blue if name.endswith("Left") else mat_diag_orange)
        shell_objs[name] = (obj, group)

    for site in sites:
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
        obj = add_mesh(site["name"], vertices, faces, mat_brass)
        insert_objs.append((obj, site["part"]))

    bpy.ops.mesh.primitive_plane_add(size=4.0, location=(0, 0, 0))
    ground = bpy.context.object
    ground.name = "Studio_Ground"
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
        light.name = name
        light.data.energy = energy
        light.data.shape = "DISK"
        light.data.size = size
        light.data.color = color
        light.rotation_euler = (Vector((0, 0, 0.012)) - light.location).to_track_quat("-Z", "Y").to_euler()

    views = [
        {
            "name": "bottom-interior",
            "group": "bottom",
            "color_mode": "split",
            "show_inserts": True,
            "rotation_x": 174,
            "offset": (0.12, 0.24, 0.46),
        },
        {
            "name": "bottom-underside",
            "group": "bottom",
            "color_mode": "split",
            "show_inserts": False,
            "rotation_x": -6,
            "offset": (0.16, 0.28, 0.40),
        },
        {
            "name": "assembled-front",
            "group": "all",
            "color_mode": "match",
            "show_inserts": False,
            "rotation_x": 174,
            "offset": (0.24, 0.36, 0.30),
        },
        {
            "name": "assembled-rear",
            "group": "all",
            "color_mode": "match",
            "show_inserts": False,
            "rotation_x": 174,
            "offset": (0.28, -0.34, 0.20),
        },
    ]

    receipts = []
    for view in views:
        rotation = Matrix.Rotation(math.radians(view["rotation_x"]), 4, "X")
        visible = []

        for name, (obj, group) in shell_objs.items():
            show = view["group"] in ("all", group)
            obj.hide_render = not show
            obj.matrix_world = rotation
            if view["color_mode"] == "split":
                mat = mat_diag_blue if name.endswith("Left") else mat_diag_orange
            else:
                mat = mat_pla_blue if group == "top" else mat_petg_light
            obj.data.materials[0] = mat
            if show:
                visible.append(obj)

        for obj, part_group in insert_objs:
            show = view["show_inserts"] and (view["group"] in ("all", part_group))
            obj.hide_render = not show
            obj.matrix_world = rotation
            if show:
                visible.append(obj)

        corners = [rotation @ Vector(c) for obj in visible for c in obj.bound_box]
        lo = Vector(tuple(min(v[i] for v in corners) for i in range(3)))
        hi = Vector(tuple(max(v[i] for v in corners) for i in range(3)))
        translation = Vector((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z + 0.0005))
        for obj in visible:
            obj.matrix_world = Matrix.Translation(translation) @ rotation

        focus = Vector((0, 0, (hi.z - lo.z) * 0.45 + 0.0005))
        camera.location = focus + Vector(view["offset"])
        camera.rotation_euler = (focus - camera.location).to_track_quat("-Z", "Y").to_euler()
        camera.data.ortho_scale = 0.30
        bpy.context.view_layer.update()

        world_corners = [obj.matrix_world @ Vector(c) for obj in visible for c in obj.bound_box]
        for _ in range(40):
            projected = [world_to_camera_view(scene, camera, v) for v in world_corners]
            if all(0.055 <= v.x <= 0.945 and 0.065 <= v.y <= 0.935 for v in projected):
                break
            camera.data.ortho_scale *= 1.04
        else:
            raise RuntimeError(f"Could not frame view {view['name']}")

        filename = view["name"] + ("-preview" if preview else "") + ".png"
        scene.render.filepath = str(OUT / filename)
        t0 = time.monotonic()
        print("RENDER_START", filename, flush=True)
        bpy.ops.render.render(write_still=True)
        elapsed = round(time.monotonic() - t0, 2)
        receipts.append({
            "image": filename,
            "seconds": elapsed,
            "sha256": hashlib.sha256((OUT / filename).read_bytes()).hexdigest(),
            "pose": view,
        })
        print("RENDER_DONE", filename, f"{elapsed}s", flush=True)

    receipt = {
        "blender": bpy.app.version_string,
        "engine": "Cycles CPU",
        "samples": scene.cycles.samples,
        "resolution": [scene.render.resolution_x, scene.render.resolution_y],
        "variant": "6095-trimode / luban32 / canot-inserts / no-battery-bay + v7.18-council-refined top",
        "renders": receipts,
    }
    (OUT / "render-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    parser = argparse.ArgumentParser()
    parser.add_argument("--export", action="store_true")
    parser.add_argument("--preview", action="store_true")
    args, _ = parser.parse_known_args(argv)
    if args.export:
        export_meshes()
    else:
        render_blender(preview=args.preview)
