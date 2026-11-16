"""Audit exported slicer jobs, including actual material-specific extrusion moves."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parent
NS = {'m': 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
report = {'slicer': 'Bambu Studio 02.08.02.61', 'physical_tested': False, 'print_started': False, 'jobs': {}}
for side in ('left', 'right'):
    suffix = 'petg-pla' if side == 'left' else 'petg'
    path = ROOT / f'maru60-bottom-centered-{side}-{suffix}.gcode.3mf'
    result = json.loads((ROOT / f'{side}-result.json').read_text())
    assert result['return_code'] == 0
    with zipfile.ZipFile(ROOT.parent / 'print' / f'maru60-bottom-centered-6095-stock-inserts-{side}.3mf') as source:
        original = ET.fromstring(source.read('3D/3dmodel.model'))
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        config = json.loads(archive.read('Metadata/project_settings.config'))
        metadata = ET.fromstring(archive.read('Metadata/slice_info.config'))
        fields = {m.get('key'): m.get('value') for m in metadata.findall('./plate/metadata')}
        assert fields['printer_model_id'] == 'N6'
        assert fields['outside'] == 'false'
        assert config['filament_map'] == (['1', '1'] if side == 'left' else ['1'])
        assert config['wall_loops'] == '4'
        assert config['curr_bed_type'] == 'Textured PEI Plate'
        model = ET.fromstring(archive.read('3D/Objects/object_1.model'))
        before = original.findall('.//m:vertex', NS)
        after = model.findall('.//m:vertex', NS)
        assert len(before) == len(after)
        for axis in ('x', 'y', 'z'):
            shifts = [float(b.get(axis)) - float(a.get(axis)) for a, b in zip(before, after)]
            assert max(shifts) - min(shifts) < 0.0001
        old_faces = original.findall('.//m:triangle', NS)
        faces = model.findall('.//m:triangle', NS)
        assert len(old_faces) == len(faces)
        assert all(all(a.get(k) == b.get(k) for k in ('v1', 'v2', 'v3')) for a, b in zip(old_faces, faces))
        gcode = archive.read('Metadata/plate_1.gcode')
        assert archive.read('Metadata/plate_1.gcode.md5').decode().strip().lower() == hashlib.md5(gcode).hexdigest()
    counts = Counter()
    tool, feature = None, None
    for line in gcode.decode().splitlines():
        match = re.match(r'^T(\d+)(?:\s|$)', line)
        if match:
            tool = int(match[1])
        if line.startswith('; FEATURE: '):
            feature = line[11:]
        if re.match(r'^G[123] ', line) and re.search(r'\bE[0-9.]', line) and re.search(r'\b[XY]-?[0-9.]', line):
            counts[(tool, feature)] += 1
    if side == 'left':
        assert sum(f.get('paint_supports') == '4' for f in faces) == 64
        for key, value in {'filament_map_mode': 'Manual', 'support_filament': '1',
                           'support_interface_filament': '2', 'support_interface_top_layers': '3',
                           'support_top_z_distance': '0', 'support_interface_spacing': '0',
                           'flush_into_infill': '0', 'flush_into_objects': '0', 'flush_into_support': '0'}.items():
            assert config[key] == value, (key, config[key])
        assert config['flush_volumes_matrix'] == ['0', '800', '800', '0'] * 2
        assert counts[(1, 'Support interface')] > 0
        allowed = {'Support interface', 'Prime tower', 'Custom'}
        assert not [(feature, count) for (tool, feature), count in counts.items() if tool == 1 and feature not in allowed]
    else:
        assert config['enable_support'] == '0'
        assert not any(tool == 1 for tool, _ in counts)
    plate = result['sliced_plates'][0]
    report['jobs'][side] = {
        'file': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
        'native_slicer_return_code': 0, 'printer_model_id': fields['printer_model_id'],
        'estimated_seconds': plate['total_predication'], 'filaments': plate['filaments'],
        'geometry_unchanged_except_translation': True,
        'extrusion_moves': [{'tool': k[0], 'feature': k[1], 'moves': v} for k, v in sorted(counts.items(), key=lambda item: str(item[0]))],
    }
(ROOT / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({side: {k: v for k, v in job.items() if k != 'extrusion_moves'} for side, job in report['jobs'].items()}, indent=2))
