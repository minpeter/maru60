"""Freeze the verified LUBAN/insert pair, four print files, and exact render meshes."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

import manifold3d as md
import numpy as np
import trimesh

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path.insert(0, str(ROOT))
from maru60.provenance import require_verified
from maru60.frames import pw

TOP = OUT / 'geometry/topcase'
BOTTOM = OUT / 'geometry/bottomcase'
PRINT = ROOT / 'models/final-6095-luban32-inserts-20261117'
PRINT.mkdir(parents=True, exist_ok=True)
require_verified(TOP)
require_verified(BOTTOM, (TOP,))
upper = json.loads((TOP / 'draft-report.json').read_text())
lower = json.loads((BOTTOM / 'draft-report.json').read_text())
top_check = json.loads((TOP / 'verification.json').read_text())
bottom_check = json.loads((BOTTOM / 'verification.json').read_text())
for check in (top_check, bottom_check):
    assert check['status'] == 'ALL_PASSED'
    assert check['board'] == '6095-trimode' and check['catch_hardware'] == 'luban32' and check['inserts']
assert not lower['battery_bay']
assert upper['luban32']['strike_inner_edge'] == 'open to keycap opening at strike seat height'
assert upper['luban32']['strike_seat_zp'] == 5 and upper['luban32']['catch_seat_zp'] == 16

parts = []
meshes = {}
scene = trimesh.load_scene(TOP / 'halves-world.3mf')
for name in sorted(scene.graph.nodes_geometry):
    transform, geometry = scene.graph[name]
    mesh = scene.geometry[geometry].copy()
    mesh.apply_transform(transform)
    label = 'TopLeft' if name == 'LeftHalf' else 'TopRight'
    assert name in ('LeftHalf', 'RightHalf') and mesh.is_watertight
    meshes[label] = mesh
for name, label in [('bottom-left', 'BottomLeft'), ('bottom-right', 'BottomRight')]:
    mesh = trimesh.load_mesh(BOTTOM / f'{name}-world.stl')
    assert mesh.is_watertight
    meshes[label] = mesh
for name, mesh in meshes.items():
    parts.append({'name': name, 'vertices': mesh.vertices.tolist(), 'faces': mesh.faces.tolist()})
(OUT / 'shell-meshes.json').write_text(json.dumps(parts, separators=(',', ':')) + '\n')

sites = []
for site in lower['catches']:
    x, y = pw(*site['strike_p'])
    for index, dx in enumerate((-5.5, 5.5), 1):
        sites.append({'name': f'U-{site["name"]}.{index}', 'part': 'top', 'x': x + dx, 'y': y,
                      'z_min': 2.0, 'z_max': 5.0, 'outer_d': 3.5, 'inner_d': 2.0})
    for index, pilot in enumerate(site['pilots'], 1):
        sites.append({'name': f'L-{site["name"]}.{index}', 'part': 'bottom',
                      'x': pilot['world'][0], 'y': pilot['world'][1],
                      'z_min': 16.0, 'z_max': 19.0, 'outer_d': 3.5, 'inner_d': 2.0})
assert len(sites) == 16
(OUT / 'insert-sites.json').write_text(json.dumps(sites, indent=2) + '\n')

# Compare the exact archived world meshes to the physically tried FR coupon.
def manifold(mesh):
    return md.Manifold(md.Mesh(np.asarray(mesh.vertices, dtype=np.float32),
                               np.asarray(mesh.faces, dtype=np.uint32)))

coupon = json.loads((ROOT / 'rendering/luban32-no-inner-lip-20261116/geometry.json').read_text())
x, y = coupon['center']
clip = md.Manifold.cube([48, 18, 41]).translate([x - 24, 80, -1])
crop_checks = {}
for kind, labels in [('upper', ('TopLeft', 'TopRight')), ('lower', ('BottomLeft', 'BottomRight'))]:
    actual = (manifold(meshes[labels[0]]) + manifold(meshes[labels[1]])) ^ clip
    original = next(p for p in coupon['parts'] if p['name'] == kind)
    expected = manifold(trimesh.Trimesh(vertices=original['vertices'], faces=original['faces'], process=False))
    difference = (actual - expected).volume() + (expected - actual).volume()
    assert difference < .005, (kind, difference)
    crop_checks[kind + '_coupon_difference_mm3'] = round(difference, 8)

files = []
for folder, filename, target, label in (
    (TOP, 'maru60-hhkb-left-plate.3mf', 'maru60-top-left.3mf', 'TopLeft'),
    (TOP, 'maru60-hhkb-right-plate.3mf', 'maru60-top-right.3mf', 'TopRight'),
    (BOTTOM, 'maru60-hhkb-bottomcase-left.3mf', 'maru60-bottom-left.3mf', 'BottomLeft'),
    (BOTTOM, 'maru60-hhkb-bottomcase-right.3mf', 'maru60-bottom-right.3mf', 'BottomRight'),
):
    source, destination = folder / filename, PRINT / target
    shutil.copy2(source, destination)
    with zipfile.ZipFile(destination) as archive:
        assert archive.testzip() is None
        assert 'Metadata/plate_1.gcode' not in archive.namelist()
        if label.startswith('Top'):
            assert 'Metadata/layer_config_ranges.xml' in archive.namelist()
    print_scene = trimesh.load_scene(destination)
    assert len(print_scene.graph.nodes_geometry) == 1
    mesh = print_scene.to_mesh()
    assert mesh.is_watertight and len(mesh.split()) == 1
    assert abs(mesh.bounds[0][2]) < .001
    assert np.all(mesh.bounds[0] >= -.001) and np.all(mesh.bounds[1] <= [256.001, 256.001, 260.001])
    assert abs(abs(mesh.volume) - abs(meshes[label].volume)) < .05
    files.append({'file': target, 'part': label, 'sha256': hashlib.sha256(destination.read_bytes()).hexdigest(),
                  'source': str(source.relative_to(ROOT)), 'extents_mm': np.round(mesh.extents, 4).tolist(),
                  'closed_single_shell': True, 'print_orientation_preserved': True})
manifest = {
    'created_at': datetime.now(timezone.utc).isoformat(),
    'source_base_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
    'board': '6095-trimode', 'catches': 'luban32', 'inserts': 'CANOT M2 OD3.5 x L3; 8 upper + 8 lower',
    'battery_bay': False, 'inner_strike_lip_removed': True, 'catch_seat_spacing_mm': 11.0,
    'gasket_seat_spacing_mm': 4.8, 'files': files, 'coupon_comparison': crop_checks,
    'verification': {'top': 'ALL_PASSED', 'bottom': 'ALL_PASSED',
                     'top_receipt_sha256': hashlib.sha256((TOP / 'verification.json').read_bytes()).hexdigest(),
                     'bottom_receipt_sha256': hashlib.sha256((BOTTOM / 'verification.json').read_bytes()).hexdigest()},
    'source_sha256': {k: v for k, v in top_check['input_sha256'].items() if not k.startswith('build/')},
    'owner_coupon_observation': {'date': '2026-11-17', 'engages_well': True, 'metal_to_metal_gap_mm_approx': .4,
                                 'location': 'between ball-catch metal parts only',
                                 'design_change_for_gap': False, 'full_case_fit_tested': False},
    'sliced': False, 'full_case_print_started': False,
    'printing_notes': ['Slice all four files at 100% scale in their supplied orientation.',
                       'The bottom-left USB bridge requires support.',
                       'Material and full-case infill are not selected by the coupon PLA/5% settings.',
                       'Full assembly with PCB, plate and gaskets remains a physical test.'],
}
(PRINT / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
(OUT / 'package-verification.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'parts': files, 'coupon_comparison': crop_checks}, indent=2))
