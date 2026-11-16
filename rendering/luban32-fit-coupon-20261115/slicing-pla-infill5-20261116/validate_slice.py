"""Validate the two real sliced coupon meshes and repair only invalid UI timing metadata."""
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parent
job = ROOT / 'maru60-luban32-coupon-white-pla-infill5.gcode.3mf'
source = ROOT.parent / 'maru60-luban32-coupon-pair.3mf'
result = json.loads((ROOT / 'result.json').read_text())
assert result['return_code'] == 0
with zipfile.ZipFile(job) as archive:
    assert archive.testzip() is None
    payload = {name: archive.read(name) for name in archive.namelist()}
config = json.loads(payload['Metadata/project_settings.config'])
for key, expected in {'printer_model': 'Bambu Lab X2D', 'layer_height': '0.1',
                      'initial_layer_print_height': '0.2', 'wall_loops': '4',
                      'enable_support': '0', 'enable_prime_tower': '0',
                      'sparse_infill_density': '5%', 'brim_width': '3',
                      'curr_bed_type': 'Textured PEI Plate',
                      'filament_type': ['PLA'], 'filament_ids': ['GFA01'], 'filament_colour': ['#FFFFFF'],
                      'nozzle_temperature': ['220'] * 6, 'nozzle_temperature_initial_layer': ['220'] * 6,
                      'textured_plate_temp': ['55'], 'textured_plate_temp_initial_layer': ['55'],
                      'filament_map': ['1']}.items():
    assert config[key] == expected, (key, config[key])
with zipfile.ZipFile(ROOT.parent / 'slicing-infill5-20261116/maru60-luban32-coupon-petg-infill5.gcode.3mf') as baseline:
    old_config = json.loads(baseline.read('Metadata/project_settings.config'))
    old_gcode = baseline.read('Metadata/plate_1.gcode')
config_diff = {key: {'before': old_config.get(key), 'after': config.get(key)}
               for key in old_config.keys() | config.keys() if old_config.get(key) != config.get(key)}
material_profile = json.loads((ROOT / 'filament-white-pla.json').read_text())
allowed_changes = set(material_profile) | {'filament_ids'}
assert set(config_diff) <= allowed_changes, set(config_diff) - allowed_changes
assert (ROOT / 'process-coupon-infill5.json').read_bytes() == (ROOT.parent / 'slicing-infill5-20261116/process-coupon-infill5.json').read_bytes()
assert config['filament_settings_id'] == [material_profile['name']]
(ROOT / 'material-change.json').write_text(json.dumps(config_diff, indent=2) + '\n')
metadata = ET.fromstring(payload['Metadata/slice_info.config'])
fields = {item.get('key'): item.get('value') for item in metadata.findall('./plate/metadata')}
assert fields['printer_model_id'] == 'N6' and fields['outside'] == 'false'
gcode = payload['Metadata/plate_1.gcode']
assert gcode != old_gcode
assert hashlib.md5(gcode).hexdigest() == payload['Metadata/plate_1.gcode.md5'].decode().strip().lower()

# This CLI build exports an uninitialized cali_bboxes first-layer time into XML.
# Use its valid JSON counterpart (0 = unavailable). Never change a toolpath byte.
first_layer_time = json.loads(payload['Metadata/plate_1.json'])['first_layer_time']
if abs(float(fields['first_layer_time']) - first_layer_time) > .000001:
    repair = {'field': 'Metadata/slice_info.config:first_layer_time', 'before': fields['first_layer_time'],
              'after': first_layer_time, 'source': 'Metadata/plate_1.json:first_layer_time',
              'gcode_unchanged_md5': hashlib.md5(gcode).hexdigest()}
    text = payload['Metadata/slice_info.config'].decode()
    payload['Metadata/slice_info.config'] = re.sub(r'(key="first_layer_time" value=")[^"]*',
                                                   lambda match: match[1] + str(first_layer_time), text).encode()
    temporary = job.with_suffix('.tmp')
    with zipfile.ZipFile(temporary, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, data in payload.items():
            archive.writestr(name, data)
    temporary.replace(job)
    (ROOT / 'metadata-repair.json').write_text(json.dumps(repair, indent=2) + '\n')

ns = {'m': 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
with zipfile.ZipFile(source) as archive:
    model = ET.fromstring(archive.read('3D/3dmodel.model'))
original = {}
for obj in model.findall('./m:resources/m:object', ns):
    vertices = obj.findall('.//m:vertex', ns)
    triangles = obj.findall('.//m:triangle', ns)
    original[len(triangles)] = (obj.get('name'), vertices, triangles)
checked = []
for name in payload:
    if not name.startswith('3D/Objects/') or not name.endswith('.model'):
        continue
    obj = ET.fromstring(payload[name])
    vertices = obj.findall('.//m:vertex', ns)
    triangles = obj.findall('.//m:triangle', ns)
    label, old_vertices, old_triangles = original[len(triangles)]
    assert len(vertices) == len(old_vertices)
    assert all(all(a.get(k) == b.get(k) for k in ('v1', 'v2', 'v3')) for a, b in zip(triangles, old_triangles))
    for axis in ('x', 'y', 'z'):
        offsets = [float(a.get(axis)) - float(b.get(axis)) for a, b in zip(vertices, old_vertices)]
        assert max(offsets) - min(offsets) < .0001
    checked.append(label)
assert sorted(checked) == ['LowerCoupon', 'UpperCoupon']
plate = result['sliced_plates'][0]
assert plate['warning_message'] == ''
assert result['sparse_infill_density'] == 5.0
assert plate['filament_change_times'] == 0
assert len(plate['filaments']) == 1 and plate['filaments'][0]['filament_id'] == 'GFA01'
receipt = {'status': 'SLICE_VALIDATED', 'slicer_return_code': 0, 'geometry_unchanged_except_translation': checked,
           'changed_material_settings': sorted(config_diff), 'process_settings_unchanged': True,
           'printer': 'Bambu Lab X2D 0.4 nozzle', 'sparse_infill_density': '5%', 'wall_loops': 4, 'filament': 'Bambu PLA Matte / white', 'ams_slot_intended': 2,
           'ams_slot_last_confirmed': '2026-11-15 (not queried during this reslice)', 'nozzle_c': 220, 'bed_c': 55,
           'estimated_seconds': plate['total_predication'], 'filament_g': plate['filaments'][0]['total_used_g'],
           'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
           'gcode_3mf_sha256': hashlib.sha256(job.read_bytes()).hexdigest(),
           'gcode_sha256': hashlib.sha256(gcode).hexdigest(), 'print_started': False,
           'uploaded_to_printer': False, 'review_required_before_print': True,
           'first_layer_time_status': 'unavailable (0), canonicalized to native plate JSON; preview thumbnail unavailable'}
(ROOT / 'slice-validation.json').write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps(receipt, indent=2))
