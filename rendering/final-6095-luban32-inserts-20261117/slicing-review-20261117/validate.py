"""Check review jobs against the frozen meshes and their actual G-code."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
import trimesh

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
NS = {'m': 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_archive(path):
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        return {n: archive.read(n) for n in archive.namelist()}


def mesh_arrays(data):
    xml = ET.fromstring(data)
    v = np.asarray([[float(p.get(a)) for a in ('x', 'y', 'z')] for p in xml.findall('.//m:vertex', NS)])
    f = np.asarray([[int(p.get(a)) for a in ('v1', 'v2', 'v3')] for p in xml.findall('.//m:triangle', NS)])
    return v, f


def analyze_gcode(data):
    position = np.zeros(3)
    relative_xyz, relative_e, extrusion = False, True, 0.0
    feature, layer, tool = None, None, None
    heights, counts, points, support_points, support_layers = [], Counter(), [], [], set()
    for line in data.decode().splitlines():
        if line.startswith('; FEATURE: '):
            feature = line[11:]
        if line.startswith('; Z_HEIGHT: '):
            layer = float(line[12:])
            heights.append(layer)
        command = line.split(';', 1)[0].strip()
        if not command:
            continue
        code = command.split()[0]
        args = {k: float(v) for k, v in re.findall(r'\b([XYZEIJ])(-?(?:\d+(?:\.\d*)?|\.\d+))', command)}
        if re.fullmatch(r'T\d+', code):
            tool = int(code[1:])
        if code in ('G90', 'G91'):
            relative_xyz = code == 'G91'
        if code in ('M82', 'M83'):
            relative_e = code == 'M83'
        if code == 'G92':
            if 'E' in args:
                extrusion = args['E']
            for i, axis in enumerate('XYZ'):
                if axis in args:
                    position[i] = args[axis]
        if code not in ('G0', 'G1', 'G2', 'G3'):
            continue
        before = position.copy()
        for i, axis in enumerate('XYZ'):
            if axis in args:
                position[i] = (position[i] if relative_xyz else 0) + args[axis]
        delta_e = args.get('E', 0.0) if relative_e else args.get('E', extrusion) - extrusion
        if 'E' in args:
            extrusion = extrusion + args['E'] if relative_e else args['E']
        if delta_e <= 0 or not any(a in args for a in ('X', 'Y')) or feature in (None, 'Custom'):
            continue
        counts[(tool, feature)] += 1
        path = [before.copy(), position.copy()]
        if code in ('G2', 'G3') and ('I' in args or 'J' in args):
            center = before[:2] + [args.get('I', 0), args.get('J', 0)]
            radius = np.linalg.norm(before[:2] - center)
            start = math.atan2(*(before[:2] - center)[::-1])
            end = math.atan2(*(position[:2] - center)[::-1])
            delta = (end - start) % (2 * math.pi) if code == 'G3' else -((start - end) % (2 * math.pi))
            for fraction in np.linspace(0, 1, 17):
                angle = start + delta * fraction
                path.append(np.asarray([center[0] + radius * math.cos(angle), center[1] + radius * math.sin(angle),
                                        before[2] + fraction * (position[2] - before[2])]))
        points.extend(path)
        if feature.startswith('Support'):
            support_points.extend(path)
            support_layers.add(layer)
    points = np.asarray(points)
    assert points.size and np.min(points[:, :2]) >= -0.01 and np.max(points[:, :2]) <= 256.01
    return {'layer_z_mm': heights, 'model_brim_support_path_bounds_mm': [points.min(axis=0).tolist(), points.max(axis=0).tolist()],
            'extrusion_moves_by_tool_feature': [{'tool': k[0], 'feature': k[1], 'moves': v} for k, v in counts.items()],
            'support_layer_z_mm': sorted(support_layers),
            'support_path_bounds_mm': [np.min(support_points, axis=0).tolist(), np.max(support_points, axis=0).tolist()] if support_points else None}


(OUT / 'validation.json').unlink(missing_ok=True)
preparation = json.loads((OUT / 'preparation.json').read_text())
report = {'status': 'OFFLINE_REVIEW_SLICES_CHECKED', 'printer': 'Bambu Lab X2D / N6 / 0.4 mm Standard',
          'slicer': 'Bambu Studio 02.08.02.61', 'printer_contacted': False, 'print_started': False,
          'physical_qualification_complete': False, 'jobs': []}
for job in preparation['jobs']:
    name = job['name']
    folder = OUT / name
    source = ROOT / job['source']
    output = folder / f'maru60-{name}-{job["material"].lower()}-review.gcode.3mf'
    result = json.loads((folder / 'result.json').read_text())
    command = json.loads((folder / 'slice-command.json').read_text())
    assert command['returncode'] == 0 and result['return_code'] == 0
    assert sha(source.read_bytes()) == job['source_sha256']
    payload = read_archive(output)
    config = json.loads(payload['Metadata/project_settings.config'])
    expected = {'printer_model': 'Bambu Lab X2D', 'layer_height': '0.2', 'initial_layer_print_height': '0.2',
                'wall_loops': '4', 'sparse_infill_density': '20%', 'sparse_infill_pattern': 'gyroid',
                'brim_width': '5', 'enable_prime_tower': '0', 'curr_bed_type': 'Textured PEI Plate',
                'filament_type': [job['material']], 'filament_map': ['1'],
                'enable_support': '1' if name.startswith('bottom') else '0'}
    for key, value in expected.items():
        assert config[key] == value, (name, key, config.get(key))
    fields = {x.get('key'): x.get('value') for x in ET.fromstring(payload['Metadata/slice_info.config']).findall('./plate/metadata')}
    assert fields['printer_model_id'] == 'N6' and fields['outside'] == 'false'
    original_v, original_f = mesh_arrays(read_archive(source)['3D/3dmodel.model'])
    models = [n for n in payload if n.startswith('3D/Objects/') and n.endswith('.model')]
    assert len(models) == 1
    sliced_v, sliced_f = mesh_arrays(payload[models[0]])
    assert np.array_equal(original_f, sliced_f)
    assert np.max(np.ptp(sliced_v - original_v, axis=0)) < 1e-4
    # Also check the complete 3MF scene, so a hidden build/item rotation or scale
    # cannot pass merely because the local mesh vertex array is unchanged.
    src_scene = trimesh.load_scene(source).to_geometry()
    out_scene = trimesh.load_scene(output).to_geometry()
    assert np.array_equal(src_scene.faces, out_scene.faces)
    assert np.max(np.ptp(out_scene.vertices - src_scene.vertices, axis=0)) < 1e-4
    gcode = payload['Metadata/plate_1.gcode']
    md5 = hashlib.md5(gcode).hexdigest()
    assert md5 == payload['Metadata/plate_1.gcode.md5'].decode().strip().lower()
    paths = analyze_gcode(gcode)
    counts = paths['extrusion_moves_by_tool_feature']
    assert all(x['tool'] == 0 for x in counts), (name, counts)
    if name.startswith('top'):
        assert paths['support_path_bounds_mm'] is None
        z = np.asarray(paths['layer_z_mm'])
        assert all(np.any(abs(z - height) < 1e-5) for height in (4.9, 5.0, 5.1, 6.3, 9.7))
        band = z[(z >= 4.8 - 1e-5) & (z <= 10 + 1e-5)]
        assert np.max(abs(np.diff(band) - .1)) < 1e-5
    else:
        assert paths['support_path_bounds_mm'] is not None
        assert any(x['feature'] == 'Support interface' for x in counts)
        for key, value in {'support_type': 'normal(manual)', 'support_top_z_distance': '0.2',
                           'support_interface_filament': '0', 'support_interface_top_layers': '3'}.items():
            assert config[key] == value, (name, key, config[key])
        painting = json.loads((folder / 'support-painting.json').read_text())
        faces = ET.fromstring(payload[models[0]]).findall('.//m:triangle', NS)
        assert sum(f.get('paint_supports') == '4' for f in faces) == painting['selected_triangles']
    plate = result['sliced_plates'][0]
    assert len(result['sliced_plates']) == 1 and plate['filament_change_times'] == 0
    assert len(plate['filaments']) == 1
    assert plate['warning_message'] == '', (name, plate['warning_message'])
    # Known headless-CLI UI timing defect: copy the native JSON counterpart,
    # which is zero (unavailable), without changing any G-code bytes.
    native_time = json.loads(payload['Metadata/plate_1.json'])['first_layer_time']
    repaired = False
    if not math.isfinite(float(fields['first_layer_time'])) or abs(float(fields['first_layer_time']) - native_time) > 1e-6:
        write = payload['Metadata/slice_info.config'].decode()
        payload['Metadata/slice_info.config'] = re.sub(r'(key="first_layer_time" value=")[^"]*',
                                                       lambda m: m[1] + str(native_time), write).encode()
        temporary = output.with_suffix('.tmp')
        with zipfile.ZipFile(temporary, 'w', zipfile.ZIP_DEFLATED) as archive:
            for n, data in payload.items():
                archive.writestr(n, data)
        temporary.replace(output)
        repair = {'field': 'Metadata/slice_info.config:first_layer_time', 'before': fields['first_layer_time'],
                  'after': native_time, 'gcode_md5_unchanged': md5}
        (folder / 'metadata-repair.json').write_text(json.dumps(repair, indent=2) + '\n')
        assert read_archive(output)['Metadata/plate_1.gcode'] == gcode
        repaired = True
    path_data = folder / 'toolpath-validation.json'
    path_data.write_text(json.dumps(paths, indent=2) + '\n')
    report['jobs'].append({**job, 'file': str(output.relative_to(OUT)), 'sha256': sha(output.read_bytes()),
                            'gcode_sha256': sha(gcode), 'geometry_and_orientation_preserved': True,
                            'slicer_return_code': 0, 'slicer_warning': plate['warning_message'],
                            'estimated_seconds': plate['total_predication'],
                            'filament_g': plate['filaments'][0]['total_used_g'],
                            'layer_count': len(paths['layer_z_mm']),
                            'support_layer_count': len(paths['support_layer_z_mm']),
                            'metadata_repaired_this_run': repaired,
                            'headless_cli_limitations': 'No native thumbnails; first-layer time unavailable. Logs retain ZFiller and vendor-end-tool parser diagnostics.'})
report['total_estimated_seconds'] = sum(j['estimated_seconds'] for j in report['jobs'])
report['total_filament_g'] = sum(j['filament_g'] for j in report['jobs'])
(OUT / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({k: v for k, v in report.items() if k != 'jobs'}, indent=2))
for job in report['jobs']:
    print(job['name'], round(job['estimated_seconds']), round(job['filament_g'], 2), job['layer_count'])
