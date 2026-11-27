"""Slice and validate Top-Right (v7.18) in Bambu PLA Matte Blue (#0078BF, AMS slot 4) + E-white outer fuzzy skin.

Offline only: no printer API, credentials, or upload.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

import numpy as np
import trimesh

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'rendering/top-luban32-round-ewhite-20261126'))

from maru60.provenance import require_verified  # noqa: E402
import slice_and_validate as base  # noqa: E402

TOP_BUILD = ROOT / 'build/6095-trimode/luban32-canot-inserts/topcase'
BOT_BUILD = ROOT / 'build/6095-trimode/luban32-canot-inserts/no-battery-bay/bottomcase'
INSTALL = Path.home() / '.cache/bambu-studio/2.8.2.61'
REVIEW_PROFILES = ROOT / 'rendering/final-6095-luban32-inserts-20261117/slicing-review-20261117/profiles'
BLUE_PLA_SRC = ROOT / 'rendering/luban32-no-inner-lip-20261116/slicing-blue-upper-infill5-20261117/filament-blue-pla.json'
PROFILES = OUT / 'profiles'
PROFILES.mkdir(parents=True, exist_ok=True)
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
NS = {'m': 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}


def cli(input_path: Path, output_name: str, stage: str, slice_enabled: bool, load_profiles: bool):
    env = os.environ.copy()
    env['LD_LIBRARY_PATH'] = f'{INSTALL}/deps/usr/lib/x86_64-linux-gnu:{INSTALL}/squashfs-root/bin'
    env['LC_ALL'] = 'C.UTF-8'
    datadir = Path.home() / '.cache/maru60-v718-blue-top-right-20261127'
    cmd = [
        'xvfb-run', '-a', str(INSTALL / 'squashfs-root/bin/bambu-studio'),
        '--datadir', str(datadir),
        '--load-settings', str(PROFILES / 'machine.json') +
        (f';{PROFILES / "process-top-right-blue-ewhite.json"}' if load_profiles else ''),
    ]
    if load_profiles:
        cmd += ['--load-filaments', str(PROFILES / 'filament-blue-pla.json')]
    cmd += ['--arrange', '1' if load_profiles else '0', '--orient', '0']
    if slice_enabled:
        cmd += ['--slice', '0']
    cmd += ['--outputdir', str(OUT), '--export-3mf', output_name, str(input_path)]
    with (OUT / f'{stage}.log').open('w') as log:
        res = subprocess.run(cmd, env=env, cwd=OUT, stdout=log, stderr=subprocess.STDOUT)
    base.write_json(OUT / f'{stage}-command.json', {'argv': cmd, 'returncode': res.returncode})
    if res.returncode:
        raise RuntimeError(f'{stage} failed with exit {res.returncode}')


def main():
    require_verified(TOP_BUILD)
    require_verified(BOT_BUILD, (TOP_BUILD,))
    top_v = json.loads((TOP_BUILD / 'verification.json').read_text())
    bot_v = json.loads((BOT_BUILD / 'verification.json').read_text())
    top_report = json.loads((TOP_BUILD / 'draft-report.json').read_text())
    seam_meta = top_report['geometry_mm']['back_seam']

    world_sc = trimesh.load(TOP_BUILD / 'halves-world.3mf', force='scene')
    world_geoms = sorted([m for m in world_sc.dump(concatenate=False) if isinstance(m, trimesh.Trimesh)],
                         key=lambda m: float(m.bounds[0][0]))
    world_min_xy = world_geoms[1].bounds[0][:2]

    shutil.copy2(REVIEW_PROFILES / 'machine.json', PROFILES / 'machine.json')
    shutil.copy2(BLUE_PLA_SRC, PROFILES / 'filament-blue-pla.json')
    proc = json.loads((REVIEW_PROFILES / 'process-top-right.json').read_text())
    proc.update(base.PROCESS_OVERRIDES)
    proc.update(base.FUZZY_SETTINGS)
    base.write_json(PROFILES / 'process-top-right-blue-ewhite.json', proc)

    src = TOP_BUILD / 'maru60-hhkb-right-plate.3mf'
    assert base.sha_file(src) == top_v['input_sha256']['build/maru60-hhkb-right-plate.3mf']
    frozen_geom = OUT / 'maru60-top-right.3mf'
    shutil.copy2(src, frozen_geom)
    ranges = base.read_zip(frozen_geom)['Metadata/layer_config_ranges.xml']
    assert b'min_z="4.8"' in ranges or b'min_z="4.80"' in ranges

    out_name = 'maru60-top-right-v718-blue-pla-ewhite.gcode.3mf'
    cli(frozen_geom, 'native.3mf', 'native', slice_enabled=False, load_profiles=True)

    sv, sf = base.mesh_arrays(base.read_zip(frozen_geom)['3D/3dmodel.model'])
    mask, area_mm2 = base.outer_wall_fuzzy_mask('top-right', sv, sf)
    seam_codes = base.seam_paint_codes('top-right', sv, sf, world_min_xy)
    payload = base.read_zip(OUT / 'native.3mf')
    models = [n for n in payload if n.startswith('3D/Objects/') and n.endswith('.model')]
    assert len(models) == 1
    model = models[0]
    nv, nf = base.mesh_arrays(payload[model])
    assert np.array_equal(sf, nf) and np.max(np.ptp(nv - sv, axis=0)) < 1e-4

    flags = iter(zip(mask, seam_codes))
    def paint_tri(m):
        fz, sc = next(flags)
        extra = (b' paint_fuzzy_skin="4"' if fz else b'') + (f' paint_seam="{sc}"'.encode() if sc else b'')
        return m[0][:-2] + extra + b'/>' if extra else m[0]
    payload[model] = re.sub(rb'<triangle\b[^>]*/>', paint_tri, payload[model])

    settings = json.loads(payload['Metadata/project_settings.config'])
    settings.update({
        'filament_map_mode': 'Manual', 'filament_map': ['1'], 'filament_map_2': ['1'],
        'extruder_nozzle_stats': ['Standard#1'], 'extruder_nozzle_stats_new': ['Standard#1'],
        **base.PROCESS_OVERRIDES,
        **base.FUZZY_SETTINGS,
    })
    payload['Metadata/project_settings.config'] = json.dumps(settings).encode()
    cfg = payload['Metadata/model_settings.config'].decode()
    for k, v in [('filament_map_mode', 'Manual'), ('filament_maps', '1'), ('filament_volume_maps', '0')]:
        pat = rf'(<metadata key="{k}" value=")[^"]*'
        if re.search(pat, cfg):
            cfg = re.sub(pat, lambda m: m[1] + v, cfg)
        else:
            marker = '    <metadata key="gcode_file"'
            cfg = cfg.replace(marker, f'    <metadata key="{k}" value="{v}"/>\n' + marker, 1)
    payload['Metadata/model_settings.config'] = cfg.encode()
    painted = OUT / 'native-fuzzy.3mf'
    base.write_zip(painted, payload)

    cli(painted, out_name, 'slice', slice_enabled=True, load_profiles=False)

    out_path = OUT / out_name
    result = json.loads((OUT / 'result.json').read_text())
    assert result['return_code'] == 0
    payload = base.read_zip(out_path)
    cfg = json.loads(payload['Metadata/project_settings.config'])
    for k, v in {
        'printer_model': 'Bambu Lab X2D', 'layer_height': '0.2', 'wall_loops': '4',
        'sparse_infill_density': '20%', 'sparse_infill_pattern': 'gyroid',
        'enable_support': '0', 'curr_bed_type': 'Textured PEI Plate',
        'filament_ids': ['GFA01'], 'filament_type': ['PLA'], 'filament_colour': ['#0078BF'],
        'filament_map': ['1'],
        **base.PROCESS_OVERRIDES,
        **base.FUZZY_SETTINGS,
    }.items():
        assert cfg.get(k) == v, (k, cfg.get(k), v)

    fields = {x.get('key'): x.get('value') for x in ET.fromstring(payload['Metadata/slice_info.config']).findall('./plate/metadata')}
    assert fields['printer_model_id'] == 'N6' and fields['outside'] == 'false'

    ov, of = base.mesh_arrays(base.read_zip(frozen_geom)['3D/3dmodel.model'])
    models = [n for n in payload if n.startswith('3D/Objects/') and n.endswith('.model')]
    sv, sf = base.mesh_arrays(payload[models[0]])
    assert np.array_equal(of, sf) and np.max(np.ptp(sv - ov, axis=0)) < 1e-4

    expected_mask, area_mm2 = base.outer_wall_fuzzy_mask('top-right', sv, sf)
    actual_mask = np.asarray([f.get('paint_fuzzy_skin') == '4'
                              for f in ET.fromstring(payload[models[0]]).findall('.//m:triangle', NS)], dtype=bool)
    assert np.array_equal(actual_mask, expected_mask)

    item_xy = base.item_translation_xy(payload['3D/3dmodel.model'])
    bed_to_world_xy = world_min_xy - (sv[:, :2].min(axis=0) + item_xy)

    gcode = payload['Metadata/plate_1.gcode']
    assert hashlib.md5(gcode).hexdigest() == payload['Metadata/plate_1.gcode.md5'].decode().strip().lower()
    paths = base.analyze_gcode(gcode, 'top-right', bed_to_world_xy, seam_meta)
    assert all(x['tool'] == 0 for x in paths['counts'])
    z = np.asarray(paths['layer_z_mm'])
    assert all(np.any(abs(z - h) < 1e-5) for h in (4.9, 5.0, 5.1, 6.3, 9.7))
    band = z[(z >= 4.8 - 1e-5) & (z <= 10.0 + 1e-5)]
    assert np.max(abs(np.diff(band) - 0.1)) < 1e-5

    for k, st in paths['outer_wall_fuzzy'].items():
        assert st['covered_mm'] >= 40.0 and st['short_fuzzy_segs'] >= 20, (k, st)
        assert 0.08 <= st['ptp_mm'] <= 0.32, (k, st)
    for k, st in paths['mating_seam_straight'].items():
        assert st['segs'] >= 1 and st['covered_mm'] >= 3.0, (k, st)
        assert st['arc_segs'] == 0 and st['short_fuzzy_segs'] == 0 and st['ptp_mm'] < 0.02, (k, st)
    assert not paths['main_z_seam_violations'], paths['main_z_seam_violations'][:10]

    plate = result['sliced_plates'][0]
    assert plate['warning_message'] == '' and plate['filament_change_times'] == 0
    native_time = json.loads(payload['Metadata/plate_1.json'])['first_layer_time']
    if not math.isfinite(float(fields['first_layer_time'])) or abs(float(fields['first_layer_time']) - native_time) > 1e-6:
        wxml = payload['Metadata/slice_info.config'].decode()
        payload['Metadata/slice_info.config'] = re.sub(
            r'(key="first_layer_time" value=")[^"]*', lambda m: m[1] + str(native_time), wxml
        ).encode()
        tmp = out_path.with_suffix('.tmp')
        base.write_zip(tmp, payload)
        tmp.replace(out_path)
        assert base.read_zip(out_path)['Metadata/plate_1.gcode'] == gcode

    val = {
        'status': 'SLICE_VALIDATED',
        'version': top_report['version'],
        'part': 'RightHalf',
        'file': out_name,
        'source_sha256': base.sha_file(frozen_geom),
        'gcode_3mf_sha256': base.sha_file(out_path),
        'gcode_sha256': base.sha_bytes(gcode),
        'gcode_3mf_md5': hashlib.md5(out_path.read_bytes()).hexdigest(),
        'bytes': out_path.stat().st_size,
        'filament': 'Bambu PLA Matte Blue (#0078BF, GFA01)',
        'intended_ams_slot': 4,
        'estimated_seconds': plate['total_predication'],
        'filament_g': round(plate['filaments'][0]['total_used_g'], 2),
        'layer_count': len(paths['layer_z_mm']),
        'painted_triangles': int(actual_mask.sum()),
        'painted_area_mm2': round(area_mm2, 2),
        'outer_wall_fuzzy': paths['outer_wall_fuzzy'],
        'mating_seam_straight': paths['mating_seam_straight'],
        'main_z_seam_sampled_world_xy': paths['main_z_seam_sampled_world_xy'],
        'main_z_seam_violations': paths['main_z_seam_violations'],
        'cad_verification': {'topcase': top_v['status'], 'bottomcase': bot_v['status']},
    }
    base.write_json(OUT / 'slice-validation.json', val)
    mins = round(val['estimated_seconds'] / 60)
    print(f"SLICE_VALIDATED: {out_name} | {mins // 60}h {mins % 60}m | {val['filament_g']} g | bytes={val['bytes']} | sha256={val['gcode_3mf_sha256']} | z_seam_violations=0")


if __name__ == '__main__':
    main()
