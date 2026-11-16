"""Apply verified support painting to a Bambu-native project without changing its mesh.

Usage: python prepare_native_left.py NATIVE_LEFT.3mf PAINTED_LEFT.3mf OUTPUT.3mf
The native project must already contain the X2D, PETG/PLA and support profiles.
"""
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
import zipfile


def prepare(native, painted, output):
    with zipfile.ZipFile(native) as archive:
        payload = {name: archive.read(name) for name in archive.namelist()}
    with zipfile.ZipFile(painted) as archive:
        source = ET.fromstring(archive.read('3D/3dmodel.model'))
    ns = {'m': 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
    old = source.findall('.//m:triangle', ns)
    selected = [i for i, triangle in enumerate(old) if triangle.get('paint_supports') == '4']
    assert len(selected) == 64
    mesh_names = [name for name in payload if name.startswith('3D/Objects/') and name.endswith('.model')]
    assert len(mesh_names) == 1
    name = mesh_names[0]
    mesh = ET.fromstring(payload[name])
    current = mesh.findall('.//m:triangle', ns)
    assert len(old) == len(current)
    assert all(all(a.get(k) == b.get(k) for k in ('v1', 'v2', 'v3')) for a, b in zip(old, current))
    a = source.findall('.//m:vertex', ns)
    b = mesh.findall('.//m:vertex', ns)
    assert len(a) == len(b)
    for axis in ('x', 'y', 'z'):
        shifts = [float(v.get(axis)) - float(u.get(axis)) for u, v in zip(a, b)]
        assert max(shifts) - min(shifts) < 0.0001
    # Preserve native namespace spelling and every geometry value.
    triangles = iter(old)
    def paint(match):
        triangle = next(triangles)
        return match[0][:-2] + b' paint_supports="4"/>' if triangle.get('paint_supports') == '4' else match[0]
    payload[name] = re.sub(rb'<triangle\b[^>]*/>', paint, payload[name])
    settings = json.loads(payload['Metadata/project_settings.config'])
    settings.update({
        'filament_map_mode': 'Manual', 'filament_map': ['1', '1'], 'filament_map_2': ['1', '1'],
        'extruder_nozzle_stats': ['Standard#1', 'Standard#1'],
        'extruder_nozzle_stats_new': ['Standard#1', 'Standard#1'],
        'flush_volumes_matrix': ['0', '800', '800', '0'] * 2,
        'wipe_tower_x': ['35'], 'wipe_tower_y': ['215'],
    })
    payload['Metadata/project_settings.config'] = json.dumps(settings).encode()
    config = payload['Metadata/model_settings.config'].decode()
    for key, value in [('filament_map_mode', 'Manual'), ('filament_maps', '1 1'), ('filament_volume_maps', '0 0')]:
        pattern = rf'(<metadata key="{key}" value=")[^"]*'
        if re.search(pattern, config):
            config = re.sub(pattern, lambda match: match[1] + value, config)
        else:
            marker = '    <metadata key="gcode_file"'
            assert marker in config
            config = config.replace(marker, f'    <metadata key="{key}" value="{value}"/>\n' + marker, 1)
    payload['Metadata/model_settings.config'] = config.encode()
    with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, data in payload.items():
            archive.writestr(name, data)
    print(json.dumps({'output': str(output), 'painted_triangles': 64, 'geometry_unchanged': True}))


if __name__ == '__main__':
    prepare(*(Path(path) for path in sys.argv[1:]))
