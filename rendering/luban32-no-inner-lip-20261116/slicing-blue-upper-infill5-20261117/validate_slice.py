"""Validate the corrected upper mesh, PLA process and toolpath archive before transfer."""
import hashlib
import json
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parent
JOB = ROOT / 'maru60-luban32-upper-no-lip-blue-pla-infill5.gcode.3mf'
SOURCE = ROOT.parent / 'maru60-luban32-coupon-upper.3mf'
SOURCE_HASH = 'aac3a22c60dfaf182332e89c4818f13ba6f25a4b3ade5692944ef921464ca374'
assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == SOURCE_HASH
geometry = json.loads((ROOT.parent / 'verification.json').read_text())
assert geometry['checks']['upper_inner_strike_path_blocked_mm3'] == 0
repo = ROOT.parents[2]
for name, digest in geometry['source']['working_tree_files_sha256'].items():
    assert hashlib.sha256((repo / name).read_bytes()).hexdigest() == digest, name
result = json.loads((ROOT / 'result.json').read_text())
assert result['return_code'] == 0 and len(result['sliced_plates']) == 1
with zipfile.ZipFile(JOB) as archive:
    assert archive.testzip() is None
    payload = {name: archive.read(name) for name in archive.namelist()}
config = json.loads(payload['Metadata/project_settings.config'])
expected = {
    'printer_model': 'Bambu Lab X2D', 'layer_height': '0.1',
    'initial_layer_print_height': '0.2', 'wall_loops': '4',
    'enable_support': '0', 'enable_prime_tower': '0',
    'sparse_infill_density': '5%', 'sparse_infill_pattern': 'gyroid', 'brim_width': '3',
    'curr_bed_type': 'Textured PEI Plate', 'filament_type': ['PLA'],
    'filament_ids': ['GFA01'], 'filament_colour': ['#0078BF'],
    'nozzle_temperature': ['220'] * 6, 'nozzle_temperature_initial_layer': ['220'] * 6,
    'textured_plate_temp': ['55'], 'textured_plate_temp_initial_layer': ['55'],
    'filament_map': ['1'],
}
for key, value in expected.items():
    assert config[key] == value, (key, config[key])
baseline = repo / 'rendering/luban32-fit-coupon-20261115/slicing-pla-infill5-20261116'
assert (ROOT / 'process-coupon-infill5.json').read_bytes() == (baseline / 'process-coupon-infill5.json').read_bytes()
old_material = json.loads((baseline / 'filament-white-pla.json').read_text())
new_material = json.loads((ROOT / 'filament-blue-pla.json').read_text())
assert {k for k in old_material.keys() | new_material.keys() if old_material.get(k) != new_material.get(k)} == {'filament_colour'}
metadata = ET.fromstring(payload['Metadata/slice_info.config'])
fields = {item.get('key'): item.get('value') for item in metadata.findall('./plate/metadata')}
assert fields['printer_model_id'] == 'N6' and fields['outside'] == 'false'
objects = metadata.findall('./plate/object')
assert len(objects) == 1 and objects[0].get('name') == 'UpperCoupon'
assert objects[0].get('skipped') == 'false'
gcode = payload['Metadata/plate_1.gcode']
assert hashlib.md5(gcode).hexdigest() == payload['Metadata/plate_1.gcode.md5'].decode().strip().lower()
plate_json = json.loads(payload['Metadata/plate_1.json'])
first_layer_time = plate_json['first_layer_time']
assert math.isfinite(first_layer_time) and 0 <= first_layer_time <= result['sliced_plates'][0]['total_predication']
if abs(float(fields['first_layer_time']) - first_layer_time) > .000001:
    repair = {'field': 'Metadata/slice_info.config:first_layer_time', 'before': fields['first_layer_time'],
              'after': first_layer_time, 'source': 'Metadata/plate_1.json:first_layer_time',
              'gcode_unchanged_md5': hashlib.md5(gcode).hexdigest()}
    payload['Metadata/slice_info.config'] = re.sub(
        r'(key="first_layer_time" value=")[^"]*',
        lambda match: match[1] + str(first_layer_time), payload['Metadata/slice_info.config'].decode()).encode()
    temporary = JOB.with_suffix('.tmp')
    with zipfile.ZipFile(temporary, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, data in payload.items():
            archive.writestr(name, data)
    temporary.replace(JOB)
    (ROOT / 'metadata-repair.json').write_text(json.dumps(repair, indent=2) + '\n')
    with zipfile.ZipFile(JOB) as archive:
        assert archive.testzip() is None and archive.read('Metadata/plate_1.gcode') == gcode

ns = {'m': 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}
with zipfile.ZipFile(SOURCE) as archive:
    source_model = ET.fromstring(archive.read('3D/3dmodel.model'))
source_objects = source_model.findall('./m:resources/m:object', ns)
assert len(source_objects) == 1 and source_objects[0].get('name') == 'UpperCoupon'
mesh_names = [name for name in payload if name.startswith('3D/Objects/') and name.endswith('.model')]
assert len(mesh_names) == 1
sliced_model = ET.fromstring(payload[mesh_names[0]])
old_vertices = source_objects[0].findall('.//m:vertex', ns)
old_triangles = source_objects[0].findall('.//m:triangle', ns)
vertices = sliced_model.findall('.//m:vertex', ns)
triangles = sliced_model.findall('.//m:triangle', ns)
assert len(vertices) == len(old_vertices) and len(triangles) == len(old_triangles)
assert all(all(a.get(k) == b.get(k) for k in ('v1', 'v2', 'v3')) for a, b in zip(triangles, old_triangles))
offset_summary = {}
for axis in ('x', 'y', 'z'):
    offsets = [float(a.get(axis)) - float(b.get(axis)) for a, b in zip(vertices, old_vertices)]
    assert max(offsets) - min(offsets) < .0001
    offset_summary[axis] = sum(offsets) / len(offsets)
for model in (source_model, ET.fromstring(payload['3D/3dmodel.model'])):
    for item in model.iter():
        if 'transform' in item.attrib:
            transform = list(map(float, item.get('transform').split()))
            assert transform[:9] == [1, 0, 0, 0, 1, 0, 0, 0, 1], 'Unexpected rotation or scale'
plate = result['sliced_plates'][0]
assert plate['warning_message'] == '' and result['sparse_infill_density'] == 5.0
assert plate['filament_change_times'] == 0
assert len(plate['filaments']) == 1 and plate['filaments'][0]['filament_id'] == 'GFA01'
assert len(plate['objects']) == 1 and plate['objects'][0]['name'] == 'UpperCoupon'
bbox = plate['objects'][0]['bbox']
assert abs(bbox['z']) < .001
for axis, value in zip(('width', 'depth', 'height'), geometry['parts']['upper']['print_extents_mm']):
    assert abs(bbox[axis] - value) < .001
bed_points = [tuple(map(float, point.split('x'))) for point in config['printable_area']]
x0, y0, x1, y1 = plate_json['bbox_all']
assert min(x for x, y in bed_points) <= x0 < x1 <= max(x for x, y in bed_points)
assert min(y for x, y in bed_points) <= y0 < y1 <= max(y for x, y in bed_points)
receipt = {
    'status': 'SLICE_VALIDATED', 'parts': ['UpperCoupon'], 'inner_lip_removed': True,
    'geometry_unchanged_except_translation': True, 'mesh_translation_mm': offset_summary,
    'source_files_match_geometry_verification': True, 'process_settings_unchanged': True,
    'material_profile_changed_fields': ['filament_colour'], 'printer': 'Bambu Lab X2D 0.4 nozzle',
    'sparse_infill_density': '5%', 'sparse_infill_pattern': 'gyroid', 'wall_loops': 4,
    'layer_height_mm': .1, 'filament': 'Bambu PLA Matte / blue', 'filament_colour': '#0078BF',
    'ams_slot_intended': 4, 'ams_slot_live_confirmation_required': True,
    'nozzle_c': 220, 'bed_c': 55, 'estimated_seconds': plate['total_predication'],
    'filament_g': plate['filaments'][0]['total_used_g'], 'source_sha256': SOURCE_HASH,
    'gcode_3mf_sha256': hashlib.sha256(JOB.read_bytes()).hexdigest(),
    'gcode_sha256': hashlib.sha256(gcode).hexdigest(), 'print_started_at_validation': False,
    'uploaded_at_validation': False, 'physical_fit_validated': False,
    'first_layer_time_status': 'unavailable (0), canonicalized to native plate JSON; toolpath unchanged',
}
(ROOT / 'slice-validation.json').write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps(receipt, indent=2))
