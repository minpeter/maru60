"""Prepare four offline review slices. No printer API, credentials, or upload.

Run from the repository root with uv run python <this file>.
Each part uses a separate plate and slicer data directory. Source geometry stays
unchanged; the upper fine-layer range is expanded and the USB roof is painted.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
import trimesh
from scipy.spatial import cKDTree

OUT = Path(__file__).resolve().parent
FINAL = OUT.parent
ROOT = FINAL.parents[1]
sys.path.insert(0, str(ROOT))
from maru60.mesh_io import to_manifold

INSTALL = Path.home() / '.cache/bambu-studio/2.8.2.61'
OLD = ROOT / 'rendering/bottom-catch-centered-20261115/slicing/profiles'
PLA = ROOT / 'rendering/luban32-no-inner-lip-20261116/slicing-blue-upper-infill5-20261117'
PROFILES = OUT / 'profiles'
PROFILES.mkdir(exist_ok=True)
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
NS = {'m': 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + '\n')


def contents(path):
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        return {n: z.read(n) for n in z.namelist()}


def archive(path, payload):
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for n, data in payload.items():
            z.writestr(n, data)


def geometry(xml):
    root = ET.fromstring(xml)
    verts = np.asarray([[float(v.get(a)) for a in ('x', 'y', 'z')] for v in root.findall('.//m:vertex', NS)])
    faces = np.asarray([[int(f.get(a)) for a in ('v1', 'v2', 'v3')] for f in root.findall('.//m:triangle', NS)])
    return verts, faces


shutil.copy2(PLA / 'machine.json', PROFILES / 'machine.json')
for source, destination, color in [(PLA / 'filament-blue-pla.json', 'filament-pla.json', '#D9D9D9'),
                                    (OLD / 'filament-clear-petg.json', 'filament-petg.json', '#86B6BC')]:
    data = json.loads(source.read_text())
    data['filament_colour'] = [color]  # Preview only; final spool/color/AMS slot is not selected.
    write_json(PROFILES / destination, data)

manifest = json.loads((FINAL / 'package-verification.json').read_text())
jobs = []
for name in ('top-left', 'top-right', 'bottom-left', 'bottom-right'):
    folder = OUT / name
    folder.mkdir(exist_ok=True)
    upper = name.startswith('top')
    source = ROOT / f'models/final-6095-luban32-inserts-20261117/maru60-{name}.3mf'
    expected = next(f for f in manifest['files'] if f['file'] == source.name)
    assert sha(source) == expected['sha256']
    process = json.loads((OLD / 'process-right.json').read_text())
    process.update({'layer_height': '0.2', 'wall_loops': '4', 'sparse_infill_density': '20%',
                    'sparse_infill_pattern': 'gyroid', 'top_shell_layers': '5', 'bottom_shell_layers': '5',
                    'top_shell_thickness': '1', 'bottom_shell_thickness': '1',
                    'brim_width': '5', 'enable_prime_tower': '0'})
    if not upper:
        process.update({'enable_support': '1', 'support_type': 'normal(manual)', 'support_style': 'grid',
                        'support_filament': '0', 'support_interface_filament': '0',
                        'support_interface_top_layers': '3', 'support_interface_bottom_layers': '0',
                        'support_top_z_distance': '0.2', 'support_bottom_z_distance': '0.2',
                        'support_interface_spacing': '0.3', 'support_object_xy_distance': '0.35',
                        'support_on_build_plate_only': '0'})
    profile = PROFILES / f'process-{name}.json'
    write_json(profile, process)
    payload = contents(source)
    if upper:
        ranges = payload['Metadata/layer_config_ranges.xml']
        assert b'min_z="5.4"' in ranges or b'min_z="5.40"' in ranges
        payload['Metadata/layer_config_ranges.xml'] = re.sub(rb'min_z="5\.40?"', b'min_z="4.8"', ranges)
    prepared = folder / 'geometry-input.3mf'
    archive(prepared, payload)
    assert contents(prepared)['3D/3dmodel.model'] == contents(source)['3D/3dmodel.model']
    jobs.append({'name': name, 'source': str(source.relative_to(ROOT)), 'source_sha256': sha(source),
                 'material': 'PLA' if upper else 'PETG', 'profile': profile.name,
                 'fine_layer_range_mm': [4.8, 10.0] if upper else None,
                 'support': ('outer tray steps + USB roof, same PETG' if name == 'bottom-left' else
                             'outer tray steps, same PETG' if name == 'bottom-right' else 'none'),
                 'final_spool_color_and_ams_slot': None})
write_json(OUT / 'preparation.json', {'jobs': jobs, 'printer_contacted': False, 'review_only': True,
                                     'profiles_sha256': {p.name: sha(p) for p in PROFILES.glob('*.json')}})


def cli(job, input_path, output_name, stage, slice_enabled=True, load_profiles=True):
    folder = OUT / job['name']
    env = os.environ.copy()
    env['LD_LIBRARY_PATH'] = f'{INSTALL}/deps/usr/lib/x86_64-linux-gnu:{INSTALL}/squashfs-root/bin'
    command = ['xvfb-run', '-a', str(INSTALL / 'squashfs-root/bin/bambu-studio'),
               '--datadir', str(Path.home() / f'.cache/maru60-full-review-20261117-{job["name"]}'),
               '--load-settings', str(PROFILES / 'machine.json') +
               (f';{PROFILES / job["profile"]}' if load_profiles else '')]
    if load_profiles:
        command += ['--load-filaments', str(PROFILES / f'filament-{job["material"].lower()}.json')]
    command += ['--arrange', '1' if load_profiles else '0', '--orient', '0']
    if slice_enabled:
        command += ['--slice', '0']
    command += ['--outputdir', str(folder), '--export-3mf', output_name, str(input_path)]
    with (folder / f'{stage}.log').open('w') as log:
        completed = subprocess.run(command, env=env, cwd=folder, stdout=log, stderr=subprocess.STDOUT)
    write_json(folder / f'{stage}-command.json', {'argv': command, 'returncode': completed.returncode})
    if completed.returncode:
        raise RuntimeError(f'{job["name"]} {stage}: exit {completed.returncode}, see log')


def paint_support(folder):
    source = folder / 'geometry-input.3mf'
    sv, sf = geometry(contents(source)['3D/3dmodel.model'])
    original = trimesh.Trimesh(sv, sf, process=False)
    report = json.loads((FINAL / 'geometry/bottomcase/draft-report.json').read_text())
    world = trimesh.load_mesh(FINAL / f'geometry/bottomcase/{folder.name}-world.stl')
    transform = np.eye(4)
    transform[:3, :] = np.asarray(report['frames']['to_print_3x4'])
    transformed = world.copy()
    transformed.apply_transform(transform)
    transform[:3, 3] += original.bounds[0] - transformed.bounds[0]
    restored = original.copy()
    restored.apply_transform(np.linalg.inv(transform))
    a, b = to_manifold(restored), to_manifold(world)
    difference = float((a - b).volume() + (b - a).volume())
    vertex_error = float(cKDTree(world.vertices).query(restored.vertices)[0].max())
    # Archived STL coordinates are float32; accumulate micrometre rounding over
    # the full surface, while independently bounding the per-vertex error.
    assert vertex_error < 0.00005 and difference < 0.5, (vertex_error, difference)
    centers = restored.triangles_center
    usb = report['usb_slot_world']
    x, half = usb['x'], usb['width'] / 2
    usb_mask = ((original.face_normals[:, 2] < -0.707) &
            (centers[:, 0] > x - half - 0.8) & (centers[:, 0] < x + half + 0.8) &
            (centers[:, 1] > usb['bridge_y'][0] - .001) & (centers[:, 1] < usb['bridge_y'][1] + .001) &
            (centers[:, 2] > 11.89) & (centers[:, 2] < 13.41))
    usb_area = float(original.area_faces[usb_mask].sum())
    assert (60 < usb_area < 90) if folder.name == 'bottom-left' else usb_area < 1e-6, usb_area
    x0, y0, x1, y1 = report['tray_and_base']['base_outline_world']
    outside_base = ((centers[:, 0] < x0) | (centers[:, 0] > x1) |
                    (centers[:, 1] < y0) | (centers[:, 1] > y1))
    step_mask = (original.face_normals[:, 2] < -0.707) & outside_base & (original.triangles_center[:, 2] > 0.1)
    step_area = float(original.area_faces[step_mask].sum())
    assert 1500 < step_area < 2300, step_area
    mask = usb_mask | step_mask
    area = float(original.area_faces[mask].sum())
    payload = contents(folder / 'native.3mf')
    models = [n for n in payload if n.startswith('3D/Objects/') and n.endswith('.model')]
    assert len(models) == 1
    model = models[0]
    nv, nf = geometry(payload[model])
    assert np.array_equal(sf, nf) and np.max(np.ptp(nv - sv, axis=0)) < 1e-4
    flags = iter(mask)
    def paint(match):
        return match[0][:-2] + b' paint_supports="4"/>' if next(flags) else match[0]
    payload[model] = re.sub(rb'<triangle\b[^>]*/>', paint, payload[model])
    settings = json.loads(payload['Metadata/project_settings.config'])
    settings.update({'filament_map_mode': 'Manual', 'filament_map': ['1'], 'filament_map_2': ['1'],
                     'extruder_nozzle_stats': ['Standard#1'], 'extruder_nozzle_stats_new': ['Standard#1']})
    payload['Metadata/project_settings.config'] = json.dumps(settings).encode()
    config = payload['Metadata/model_settings.config'].decode()
    for key, value in [('filament_map_mode', 'Manual'), ('filament_maps', '1'), ('filament_volume_maps', '0')]:
        pattern = rf'(<metadata key="{key}" value=")[^"]*'
        if re.search(pattern, config):
            config = re.sub(pattern, lambda match: match[1] + value, config)
        else:
            marker = '    <metadata key="gcode_file"'
            assert marker in config
            config = config.replace(marker, f'    <metadata key="{key}" value="{value}"/>\n' + marker, 1)
    payload['Metadata/model_settings.config'] = config.encode()
    output = folder / 'native-support.3mf'
    archive(output, payload)
    write_json(folder / 'support-painting.json', {'selected_triangles': int(mask.sum()), 'area_mm2': area,
               'usb_roof_area_mm2': usb_area, 'outer_step_area_mm2': step_area,
               'geometry_roundtrip_difference_mm3': difference, 'source_triangle_indices': np.flatnonzero(mask).tolist(),
               'archived_stl_vertex_error_max_mm': vertex_error,
               'world_to_input_print': transform.tolist(), 'native_model': model,
               'mesh_vertices_faces_unchanged': True})
    return output


def run(job):
    folder = OUT / job['name']
    output = f'maru60-{job["name"]}-{job["material"].lower()}-review.gcode.3mf'
    if job['name'].startswith('bottom'):
        cli(job, folder / 'geometry-input.3mf', 'native.3mf', 'native', slice_enabled=False)
        input_path = paint_support(folder)
        cli(job, input_path, output, 'slice', load_profiles=False)
    else:
        cli(job, folder / 'geometry-input.3mf', output, 'slice')
    print(f'{job["name"]}: sliced', flush=True)


if __name__ == '__main__':
    selected = sys.argv[1:]
    with ThreadPoolExecutor(max_workers=2) as executor:
        list(executor.map(run, [j for j in jobs if not selected or j['name'] in selected]))
