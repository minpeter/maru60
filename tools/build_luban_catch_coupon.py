"""Make a small mating pair cut from the current LUBAN32 upper/lower cases.

The FR site avoids both case split joints. Geometry is cropped, never thickened
or moved relative to the mating case. Four CANOT M2 OD3.5/L3 inserts are required.
This checks the assumed compatible catch fit; it does not qualify full-case warp.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

import manifold3d as md
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build_bottomcase_draft as bottom
import build_topcase_draft as top
from maru60.mesh_io import to_manifold, to_trimesh, write_3mf


def box(x0, y0, x1, y1, z0, z1):
    return md.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def cylinder(x, y, z0, z1, diameter):
    return md.Manifold.cylinder(z1 - z0, diameter / 2, circular_segments=96).translate([x, y, z0])


def volume(solid):
    return max(0.0, float(solid.volume()))


def hardware(x, y, width):
    catch = top.LUBAN['catch']
    strike = top.LUBAN['strike']
    zc, zs = top.LUBAN_CATCH_Z, top.LUBAN_STRIKE_Z
    body = box(x - catch['barrel_length'] / 2, y - width / 2,
               x + catch['barrel_length'] / 2, y + width / 2, zc - catch['height'], zc)
    body += box(x - catch['length'] / 2, y - width / 2, x + catch['length'] / 2,
                y + width / 2, zc - catch['ear_thickness'], zc)
    plate = box(x - strike['length'] / 2, y - width / 2, x + strike['length'] / 2,
                y + width / 2, zs, zs + strike['thickness'])
    for dx in (-catch['screw_pitch'] / 2, catch['screw_pitch'] / 2):
        body -= cylinder(x + dx, y, zc - catch['ear_thickness'] - .01, zc + .01, 3.2)
    for dx in (-strike['screw_pitch'] / 2, strike['screw_pitch'] / 2):
        plate -= cylinder(x + dx, y, zs - .01, zs + strike['thickness'] + .01, 3.2)
    return body, plate


def build(board='6095-trimode'):
    upper_halves = top.build_halves(board, inserts=True, luban_catches=True)
    lower_full, lower_report = bottom.build(board, battery_bay=False, inserts=True, luban_catches=True)
    site = next(site for site in lower_report['catches'] if site['name'] == 'FR')
    x, y = top.pw(*site['strike_p'])
    clip = box(x - 24, top.WRIST_D, x + 24, top.WRIST_D + 18, -1, 40)
    sources = {'upper': upper_halves[0] + upper_halves[1], 'lower': lower_full}
    solids = {name: solid ^ clip for name, solid in sources.items()}
    return solids, sources, clip, (x, y)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--board', choices=top.spec.board_ids(), default='6095-trimode')
    parser.add_argument('--output', type=Path, default=ROOT / 'build/luban32-fit-coupon')
    args = parser.parse_args()
    output = args.output.resolve()
    protected = [ROOT / name for name in ('models', 'evidence', 'topcase-draft', 'bottomcase-draft')]
    if output == ROOT or any(output == path or path in output.parents for path in protected):
        raise ValueError('Use a separate coupon output directory')
    output.mkdir(parents=True, exist_ok=True)
    solids, sources, clip, (x, y) = build(args.board)
    checks = {}

    def require_zero(name, value, maximum=.001):
        checks[name] = round(value, 8)
        if value > maximum:
            raise AssertionError((name, value))

    for name, solid in solids.items():
        expected = sources[name] ^ clip
        require_zero(name + '_crop_difference_mm3', volume(solid - expected) + volume(expected - solid))
        require_zero(name + '_outside_original_mm3', volume(solid - sources[name]))
    require_zero('seated_plastic_collision_mm3', volume(solids['upper'] ^ solids['lower']))
    require_zero('closing_path_collision_mm3', max(volume(solids['upper'] ^ solids['lower'].translate([0, 0, float(d)]))
                                                 for d in np.linspace(0, 24, 49)))
    # The owner identified the inner lip as the physical obstruction. The
    # complete strike-pocket mouth must now connect to the interior at Zp=5.
    inward_y = top.pw(0, top.OPENING_P[1])[1]
    require_zero('upper_inner_strike_path_blocked_mm3', volume(solids['upper'] ^
                 box(x - 12.3, y, x + 12.3, inward_y + .05, 5.01, 6.29)))
    assert abs(top.LUBAN_CATCH_Z - top.LUBAN_STRIKE_Z - 11.0) < 1e-9
    bores = []
    # Independent dimensions from the seller drawing, not the generator's screw-axis helper.
    for name, pitch, seat, direction in [('upper', 11.0, 5.0, -1), ('lower', 25.0, 16.0, 1)]:
        for index, dx in enumerate((-pitch / 2, pitch / 2), 1):
            z0, z1 = sorted((seat, seat + direction * 3.2))
            key = f'{name}_{index}'
            require_zero(key + '_bore_blocked_mm3', volume(solids[name] ^ cylinder(x + dx, y, z0 + .01, z1 - .01, 3.18)))
            floor_z0, floor_z1 = (z0 - .8, z0) if direction < 0 else (z1, z1 + .8)
            require_zero(key + '_blind_floor_missing_mm3', volume(cylinder(x + dx, y, floor_z0, floor_z1, 3.18) - solids[name]))
            shell = cylinder(x + dx, y, z0 + .01, z1 - .01, 5.8) - cylinder(x + dx, y, z0, z1, 3.22)
            require_zero(key + '_surrounding_material_missing_mm3', volume(shell - solids[name]))
            tool_z0, tool_z1 = (seat + .01, seat + 24) if direction < 0 else (seat - 24, seat - .01)
            require_zero(key + '_d4_tool_access_blocked_mm3', volume(cylinder(x + dx, y, tool_z0, tool_z1, 4.0) ^ solids[name]))
            bores.append({'part': name, 'index': index, 'axis_world': [x + dx, y],
                          'seat_zp': seat, 'diameter': 3.2, 'depth': 3.2, 'pitch': pitch})
    metal, strike = hardware(x, y, 7.2)
    require_zero('assumed_7p2_hardware_vs_plastic_mm3', volume((metal + strike) ^ (solids['upper'] + solids['lower'])))
    wide_metal, wide_strike = hardware(x, y, 8.0)
    width_risk = volume((wide_metal + wide_strike) ^ (solids['upper'] + solids['lower']))

    meshes, geometry, parts = {}, [], {}
    for index, (name, solid) in enumerate(solids.items()):
        world = to_trimesh(solid, single_shell=True)
        world.export(output / f'{name}-world.stl')
        transform = np.eye(4)
        if name == 'lower':
            transform[:3, :] = bottom.TO_PRINT
        printed = world.copy()
        printed.apply_transform(transform)
        shift = np.array([20 + index * 60, 25, 0]) - printed.bounds[0]
        printed.apply_translation(shift)
        transform[:3, 3] += shift
        assert np.all(printed.bounds[0] >= -1e-6) and np.all(printed.bounds[1] <= 256)
        restored = printed.copy()
        restored.apply_transform(np.linalg.inv(transform))
        restored_solid = to_manifold(restored)
        require_zero(name + '_export_roundtrip_difference_mm3', volume(restored_solid - solid) + volume(solid - restored_solid), .002)
        printed.export(output / f'maru60-luban32-coupon-{name}.stl')
        write_3mf(output / f'maru60-luban32-coupon-{name}.3mf', f'LUBAN32 {name} local fit coupon / CANOT inserts',
                  [(name.title() + 'Coupon', printed)], fine_layer_z=None)
        meshes[name] = printed
        parts[name] = {'print_extents_mm': np.round(printed.extents, 3).tolist(),
                       'volume_mm3': round(solid.volume(), 3), 'world_to_print': transform.tolist(),
                       'watertight': True, 'connected_components': 1}
        geometry.append({'name': name, 'vertices': world.vertices.tolist(), 'faces': world.faces.tolist(),
                         'print_vertices': printed.vertices.tolist()})
    write_3mf(output / 'maru60-luban32-coupon-pair.3mf', 'LUBAN32 mating fit coupon / 6095 / CANOT / NOT STOCK',
              [(name.title() + 'Coupon', mesh) for name, mesh in meshes.items()], fine_layer_z=None)
    for name, solid in [('catch-envelope', metal), ('strike-envelope', strike)]:
        mesh = to_trimesh(solid)
        geometry.append({'name': name, 'vertices': mesh.vertices.tolist(), 'faces': mesh.faces.tolist()})
    (output / 'geometry.json').write_text(json.dumps({'site': 'FR', 'center': [x, y], 'parts': geometry}))
    report = {'board': args.board, 'catch': 'luban32', 'site': 'FR', 'geometry': 'exact cropped case solids, no thickening',
              'strike_inner_edge': 'open to keycap opening at strike seat height; inner lip removed',
              'assembled_seat_spacing_mm': 11.0, 'insert': {**top.CANOT_INSERT, 'depth': 3.2, 'required_count': 4},
              'hardware_spec': top.LUBAN, 'hardware_width_status': '7.2 mm assumed; seller bounding width 8.0 mm',
              'width_8p0_envelope_collision_mm3': round(width_risk, 4), 'bores': bores, 'parts': parts,
              'checks': checks, 'status': 'CAD_CHECKS_PASSED', 'physical_tested': False,
              'uploaded_to_printer': False, 'print_started': False, 'user_review_required_before_print': True,
              'limitations': ['No real ball/spring/tongue or screw-head fit simulation.',
                              'FR local fit only; rear seam/skin, full-case bowing, PCB and gasket/plate interference are not physically tested.',
                              'The 8 mm comparison changes both catch and strike widths as an envelope sensitivity check, not a measured shape.']}
    files = ['build_topcase_draft.py', 'build_bottomcase_draft.py', 'spec/rule60-v3.json', 'spec/boards.json',
             'maru60/frames.py', 'maru60/mesh_io.py', 'tools/build_luban_catch_coupon.py']
    report['source'] = {'head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                        'working_tree_files_sha256': {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in files}}
    report['output_sha256'] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(output.glob('maru60-*.3mf'))}
    (output / 'verification.json').write_text(json.dumps(report, indent=2) + '\n')
    with zipfile.ZipFile(output / 'maru60-luban32-fit-coupon.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(output.glob('maru60-*.3mf')) + sorted(output.glob('maru60-*.stl')) + [output / 'verification.json']:
            archive.write(path, path.name)
    print(json.dumps({'output': str(output), 'parts': parts, 'status': report['status'],
                      'width_8p0_envelope_collision_mm3': report['width_8p0_envelope_collision_mm3']}, indent=2))


if __name__ == '__main__':
    main()
