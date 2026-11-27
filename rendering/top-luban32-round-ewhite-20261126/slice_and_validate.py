"""Slice and validate the v7.18 rounded-pocket LUBAN32 + back dovetail/half-lap top cases in White PLA Matte + E-white.

Offline only: no printer API, credentials, or upload.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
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
import zipfile

import numpy as np
import trimesh

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path.insert(0, str(ROOT))
from maru60.provenance import require_verified  # noqa: E402

TOP_BUILD = ROOT / 'build/6095-trimode/luban32-canot-inserts/topcase'
BOT_BUILD = ROOT / 'build/6095-trimode/luban32-canot-inserts/no-battery-bay/bottomcase'
INSTALL = Path.home() / '.cache/bambu-studio/2.8.2.61'
REVIEW_PROFILES = ROOT / 'rendering/final-6095-luban32-inserts-20261117/slicing-review-20261117/profiles'
WHITE_PLA_SRC = ROOT / 'rendering/luban32-fit-coupon-20261115/slicing-pla-infill5-20261116/filament-white-pla.json'
PROFILES = OUT / 'profiles'
PROFILES.mkdir(parents=True, exist_ok=True)
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
NS = {'m': 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'}

PROCESS_OVERRIDES = {
    # Council 2 unanimous White PLA Matte top-face-down slicer refinements:
    'brim_type': 'no_brim',               # Keep split seam faces & outer 0.70 mm chamfer completely burr-free
    'brim_width': '0',
    'elefant_foot_compensation': '0.06',  # Avoid 0.30 mm V-groove on split seam & 60-deg chamfer Layer-2 jump
    'bottom_shell_layers': '6',           # Solid 2.20 mm honeycomb skin (eliminates ~3,000 internal micro-bridges)
    'seam_position': 'aligned',           # Aligns all 126 layers cleanly onto the paint_seam="4" far fuzzy back corner
}

FUZZY_SETTINGS = {
    'fuzzy_skin': 'none',                 # None(allow paint)
    'fuzzy_skin_noise_type': 'perlin',
    'fuzzy_skin_point_distance': '0.2',
    'fuzzy_skin_thickness': '0.1',
    'fuzzy_skin_scale': '0.6',
    'fuzzy_skin_mode': 'displacement',
    'fuzzy_skin_first_layer': '0',
    'fuzzy_skin_octaves': '4',
    'fuzzy_skin_persistence': '0.5',
}


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, indent=2) + '\n')


def read_zip(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        return {n: z.read(n) for n in z.namelist()}


def write_zip(path: Path, payload: dict[str, bytes]) -> None:
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for n, d in payload.items():
            z.writestr(n, d)


def mesh_arrays(xml_bytes: bytes):
    root = ET.fromstring(xml_bytes)
    v = np.asarray([[float(p.get(a)) for a in ('x', 'y', 'z')] for p in root.findall('.//m:vertex', NS)])
    f = np.asarray([[int(p.get(a)) for a in ('v1', 'v2', 'v3')] for p in root.findall('.//m:triangle', NS)])
    return v, f


def item_translation_xy(model_xml: bytes) -> np.ndarray:
    """Read the XY translation of the single build item in 3D/3dmodel.model."""
    root = ET.fromstring(model_xml)
    item = root.find('.//m:build/m:item', NS)
    assert item is not None
    tr = item.get('transform')
    if not tr:
        return np.zeros(2)
    nums = [float(x) for x in tr.split()]
    assert len(nums) == 12
    # 3MF row-major 4x3 matrix: translation is indices 9, 10, 11
    return np.asarray([nums[9], nums[10]], dtype=float)


def outer_wall_fuzzy_mask(part_name: str, verts: np.ndarray, faces: np.ndarray):
    pts = verts[faces]
    c = pts.mean(axis=1)
    n = np.cross(pts[:, 1] - pts[:, 0], pts[:, 2] - pts[:, 0])
    nl = np.linalg.norm(n, axis=1, keepdims=True)
    n = np.divide(n, np.where(nl > 1e-9, nl, 1.0))

    xmin, xmax = float(verts[:, 0].min()), float(verts[:, 0].max())
    ymin, ymax = float(verts[:, 1].min()), float(verts[:, 1].max())
    zmin, zmax = float(verts[:, 2].min()), float(verts[:, 2].max())

    is_vertical = np.abs(n[:, 2]) < 0.55
    not_top_or_lip = (c[:, 2] > zmin + 0.1) & (c[:, 2] < zmax - 0.1)
    near_front = (c[:, 1] < ymin + 0.8) & (n[:, 1] < -0.25)
    near_back = (c[:, 1] > ymax - 0.8) & (n[:, 1] > 0.25)

    if part_name == 'top-left':
        near_side = (c[:, 0] < xmin + 0.8) & (n[:, 0] < -0.25)
        in_fc = (c[:, 0] < xmin + 6.5) & (c[:, 1] < ymin + 6.5) & (n[:, 0] < -0.05) & (n[:, 1] < -0.05)
        in_bc = (c[:, 0] < xmin + 6.5) & (c[:, 1] > ymax - 6.5) & (n[:, 0] < -0.05) & (n[:, 1] > 0.05)
        mask = is_vertical & not_top_or_lip & (near_side | near_front | near_back | in_fc | in_bc)
        assert not np.any(mask & (n[:, 0] > 0.1))
    else:
        near_side = (c[:, 0] > xmax - 0.8) & (n[:, 0] > 0.25)
        in_fc = (c[:, 0] > xmax - 6.5) & (c[:, 1] < ymin + 6.5) & (n[:, 0] > 0.05) & (n[:, 1] < -0.05)
        in_bc = (c[:, 0] > xmax - 6.5) & (c[:, 1] > ymax - 6.5) & (n[:, 0] > 0.05) & (n[:, 1] > 0.05)
        mask = is_vertical & not_top_or_lip & (near_side | near_front | near_back | in_fc | in_bc)
        assert not np.any(mask & (n[:, 0] < -0.1))
        usb_interior = (c[:, 1] > ymax - 3.0) & (c[:, 1] < ymax - 0.1) & (c[:, 2] > 10.5) & (c[:, 0] > 170.0) & (c[:, 0] < 188.0)
        assert not np.any(mask & usb_interior)

    interior_box = (c[:, 0] > xmin + 6.5) & (c[:, 0] < xmax - 6.5) & (c[:, 1] > ymin + 0.8) & (c[:, 1] < ymax - 0.8)
    assert not np.any(mask & interior_box)
    area_mm2 = float(0.5 * np.linalg.norm(np.cross(pts[mask, 1] - pts[mask, 0], pts[mask, 2] - pts[mask, 0]), axis=1).sum())
    return mask, area_mm2


def seam_paint_codes(part_name: str, verts: np.ndarray, faces: np.ndarray, world_min_xy: np.ndarray) -> np.ndarray:
    """Return per-triangle paint_seam code: '' (none), '4' (enforcer on far fuzzy back corner), '8' (blocker on seams).

    Forces the outer-wall Z-seam onto the far R4.85 back outer corner (~120-170 mm away from X=28 and X=-2.9,
    hidden inside E-white Perlin fuzzy skin) and blocks it from all split seam & lap faces.
    """
    pts = verts[faces]
    c = pts.mean(axis=1)
    # Shift local mesh XY to world XY
    shift_xy = world_min_xy - verts[:, :2].min(axis=0)
    cw = c[:, :2] + shift_xy
    n = np.cross(pts[:, 1] - pts[:, 0], pts[:, 2] - pts[:, 0])
    nl = np.linalg.norm(n, axis=1, keepdims=True)
    n = np.divide(n, np.where(nl > 1e-9, nl, 1.0))

    xmin, xmax = float(verts[:, 0].min()), float(verts[:, 0].max())
    ymax = float(verts[:, 1].max())
    zmax = float(verts[:, 2].max())
    # Include both vertical walls (|n_z| < 0.55) and the 45-deg top chamfer (|n_z| ~ 0.707) so Z = 0.2..0.6 are covered!
    wall_or_chamfer = np.abs(n[:, 2]) < 0.85
    not_lip = c[:, 2] < zmax - 0.1

    if part_name == 'top-left':
        enforcer = wall_or_chamfer & not_lip & (c[:, 0] < xmin + 7.0) & (c[:, 1] > ymax - 7.0) & (n[:, 0] < -0.05) & (n[:, 1] > 0.05)
    else:
        enforcer = wall_or_chamfer & not_lip & (c[:, 0] > xmax - 7.0) & (c[:, 1] > ymax - 7.0) & (n[:, 0] > 0.05) & (n[:, 1] > 0.05)

    # Block all mating faces around X=28.0 back joint / lap and X=-2.9 front seam (never overlap enforcer)
    near_back_joint = (cw[:, 0] > 26.0) & (cw[:, 0] < 37.5) & (cw[:, 1] > 186.0) & (cw[:, 1] <= 198.0)
    near_front_seam = (cw[:, 0] > -4.5) & (cw[:, 0] < 4.5) & (cw[:, 1] < 92.5)
    blocker = wall_or_chamfer & (near_back_joint | near_front_seam) & (~enforcer)

    codes = np.full(len(faces), '', dtype='<U1')
    codes[enforcer] = '4'
    codes[blocker] = '8'
    assert int(enforcer.sum()) >= 6, (part_name, int(enforcer.sum()))
    return codes


def cli(job, input_path: Path, output_name: str, stage: str, slice_enabled: bool, load_profiles: bool):
    folder = OUT / job['name']
    env = os.environ.copy()
    env['LD_LIBRARY_PATH'] = f'{INSTALL}/deps/usr/lib/x86_64-linux-gnu:{INSTALL}/squashfs-root/bin'
    env['LC_ALL'] = 'C.UTF-8'
    datadir = Path.home() / f'.cache/maru60-round-ewhite-20261126-{job["name"]}'
    cmd = [
        'xvfb-run', '-a', str(INSTALL / 'squashfs-root/bin/bambu-studio'),
        '--datadir', str(datadir),
        '--load-settings', str(PROFILES / 'machine.json') +
        (f';{PROFILES / job["profile"]}' if load_profiles else ''),
    ]
    if load_profiles:
        cmd += ['--load-filaments', str(PROFILES / 'filament-white-pla.json')]
    cmd += ['--arrange', '1' if load_profiles else '0', '--orient', '0']
    if slice_enabled:
        cmd += ['--slice', '0']
    cmd += ['--outputdir', str(folder), '--export-3mf', output_name, str(input_path)]
    with (folder / f'{stage}.log').open('w') as log:
        res = subprocess.run(cmd, env=env, cwd=folder, stdout=log, stderr=subprocess.STDOUT)
    write_json(folder / f'{stage}-command.json', {'argv': cmd, 'returncode': res.returncode})
    if res.returncode:
        raise RuntimeError(f'{job["name"]} {stage} failed with exit {res.returncode}')


def analyze_gcode(data: bytes, part_name: str, bed_to_world_xy: np.ndarray, seam_meta: dict):
    pos = np.zeros(3)
    rel_xyz, rel_e, ext = False, True, 0.0
    feat, layer, tool = None, None, None
    heights, counts, pts = [], Counter(), []
    outer_segs_by_z: dict[float, list[tuple[np.ndarray, np.ndarray, str]]] = {z: [] for z in (1.0, 3.0, 9.6, 12.0, 18.0)}
    # Track the primary outer perimeter loop start per layer (longest Outer wall loop on each layer)
    cur_layer_loops: list[tuple[float, np.ndarray]] = []
    cur_loop_start: np.ndarray | None = None
    cur_loop_len = 0.0
    main_seam_by_layer: dict[float, list[float]] = {}

    def flush_loop():
        nonlocal cur_loop_start, cur_loop_len
        if cur_loop_start is not None and cur_loop_len > 1.0:
            cur_layer_loops.append((cur_loop_len, cur_loop_start))
        cur_loop_start = None
        cur_loop_len = 0.0

    def flush_layer(prev_z: float | None):
        flush_loop()
        if prev_z is not None and cur_layer_loops:
            # Longest Outer wall loop on the layer is the main outer perimeter (excludes hex holes & bores)
            _, best_pt = max(cur_layer_loops, key=lambda item: item[0])
            main_seam_by_layer[round(prev_z, 2)] = [round(float(best_pt[0]), 2), round(float(best_pt[1]), 2)]
        cur_layer_loops.clear()

    in_skippable = False
    for line in data.decode().splitlines():
        if line.startswith('; SKIPPABLE_START'):
            in_skippable = True
            continue
        if line.startswith('; SKIPPABLE_END'):
            in_skippable = False
            continue
        if in_skippable:
            continue
        if line.startswith('; FEATURE: '):
            new_feat = line[11:]
            # Overhang wall <-> Outer wall mid-perimeter feature label switches are continuous extrusions (NOT Z-seams!)
            if new_feat not in ('Outer wall', 'Overhang wall'):
                flush_loop()
            feat = new_feat
        if line.startswith('; Z_HEIGHT: '):
            flush_layer(layer)
            layer = float(line[12:])
            heights.append(layer)
        cmd = line.split(';', 1)[0].strip()
        if not cmd:
            continue
        code = cmd.split()[0]
        args = {k: float(v) for k, v in re.findall(r'\b([XYZEIJ])(-?(?:\d+(?:\.\d*)?|\.\d+))', cmd)}
        if re.fullmatch(r'T\d+', code):
            tool = int(code[1:])
        if code in ('G90', 'G91'):
            rel_xyz = code == 'G91'
        if code in ('M82', 'M83'):
            rel_e = code == 'M83'
        if code == 'G92':
            if 'E' in args:
                ext = args['E']
            for i, a in enumerate('XYZ'):
                if a in args:
                    pos[i] = args[a]
        if code not in ('G0', 'G1', 'G2', 'G3'):
            continue
        before = pos.copy()
        for i, a in enumerate('XYZ'):
            if a in args:
                pos[i] = (pos[i] if rel_xyz else 0) + args[a]
        de = args.get('E', 0.0) if rel_e else args.get('E', ext) - ext
        if 'E' in args:
            ext = ext + args['E'] if rel_e else args['E']
        if de <= 0 or not any(a in args for a in ('X', 'Y')) or feat in (None, 'Custom'):
            # Only an actual XY travel move (or wipe/retract travel) breaks an outer perimeter loop, NOT a bare `G1 F...` speed change!
            if feat in ('Outer wall', 'Overhang wall') and any(a in args for a in ('X', 'Y')) and de <= 0:
                flush_loop()
            continue
        counts[(tool, feat)] += 1
        path = [before.copy(), pos.copy()]
        if code in ('G2', 'G3') and ('I' in args or 'J' in args):
            center = before[:2] + [args.get('I', 0), args.get('J', 0)]
            r = np.linalg.norm(before[:2] - center)
            a0 = math.atan2(*(before[:2] - center)[::-1])
            a1 = math.atan2(*(pos[:2] - center)[::-1])
            da = (a1 - a0) % (2 * math.pi) if code == 'G3' else -((a0 - a1) % (2 * math.pi))
            for t in np.linspace(0, 1, 9):
                ang = a0 + da * t
                path.append(np.asarray([center[0] + r * math.cos(ang), center[1] + r * math.sin(ang),
                                        before[2] + t * (pos[2] - before[2])]))
        pts.extend(path)
        if feat in ('Outer wall', 'Overhang wall') and layer is not None:
            p0 = before[:2] + bed_to_world_xy
            p1 = pos[:2] + bed_to_world_xy
            if cur_loop_start is None:
                cur_loop_start = p0
            cur_loop_len += float(np.linalg.norm(p1 - p0))
            if feat == 'Outer wall':
                for z_ref in outer_segs_by_z:
                    if abs(layer - z_ref) < 0.06:
                        outer_segs_by_z[z_ref].append((p0, p1, code))
                        break
    flush_layer(layer)

    pts = np.asarray(pts)
    assert pts.size and np.min(pts[:, :2]) >= -0.01 and np.max(pts[:, :2]) <= 256.01

    def check_wall_line(z_ref: float, axis: int, target_val: float, band: float, span_lo: float, span_hi: float):
        """Measure outer-wall segments aligned along `axis == target_val` (within +/-band) over other-axis [span_lo, span_hi]."""
        other = 1 - axis
        matched_coords = []
        total_len = 0.0
        short_segs = 0
        arc_segs = 0
        seg_count = 0
        for p0, p1, move_code in outer_segs_by_z[z_ref]:
            mid = 0.5 * (p0 + p1)
            if abs(mid[axis] - target_val) <= band and span_lo <= mid[other] <= span_hi:
                d = p1 - p0
                seg_len = float(np.linalg.norm(d))
                if seg_len < 1e-4:
                    continue
                if abs(d[other]) >= 0.5 * seg_len:
                    seg_count += 1
                    total_len += seg_len
                    if move_code in ('G2', 'G3'):
                        arc_segs += 1
                    if seg_len < 0.35:
                        short_segs += 1
                    matched_coords.extend([float(p0[axis]), float(p1[axis])])
        arr = np.asarray(matched_coords, dtype=float)
        return {
            'segs': seg_count,
            'arc_segs': arc_segs,
            'short_fuzzy_segs': short_segs,
            'covered_mm': round(total_len, 2),
            'std_mm': round(float(arr.std()), 4) if arr.size >= 2 else 0.0,
            'ptp_mm': round(float(np.ptp(arr)), 4) if arr.size >= 2 else 0.0,
        }

    # Nominal outer-wall centerline inset is half of outer_wall_line_width (0.42 / 2 = 0.21 mm)
    half_w = 0.21
    sx = seam_meta['x_world']       # 28.0
    lap_proj = seam_meta['lap_proj']  # 7.5
    tip_clr = seam_meta['tip_clear']  # 0.15
    lap_y_clr = seam_meta['lap_y_clear']  # 0.06
    lap_y_r = seam_meta['lap_y_span'][1]  # 196.345
    lap_y_l = round(lap_y_r - lap_y_clr, 3)  # 196.285

    if part_name == 'top-left':
        outer_fuzzy = {
            'front_outer_y_z3': check_wall_line(3.0, 1, 0.0 + half_w, 0.40, -140.0, -12.0),
            'back_outer_y_z3': check_wall_line(3.0, 1, 197.77 - half_w, 0.40, -140.0, 20.0),
            'side_outer_x_z3': check_wall_line(3.0, 0, -149.25 + half_w, 0.40, 12.0, 185.0),
        }
        mating_straight = {
            'front_seam_x_z3': check_wall_line(3.0, 0, -2.90 - half_w, 0.35, 16.0, 82.0),
            'back_seam_x_z1': check_wall_line(1.0, 0, sx - half_w, 0.35, 187.0, 197.5),
            'back_lap_y_z12': check_wall_line(12.0, 1, lap_y_l - half_w, 0.35, sx + 0.5, sx + lap_proj - 0.3),
            'back_lap_y_z18': check_wall_line(18.0, 1, lap_y_l - half_w, 0.35, sx + 0.5, sx + lap_proj - 0.3),
        }
    else:
        outer_fuzzy = {
            'front_outer_y_z3': check_wall_line(3.0, 1, 0.0 + half_w, 0.40, 10.0, 140.0),
            'back_outer_y_z3': check_wall_line(3.0, 1, 197.77 - half_w, 0.40, 36.0, 115.0),
            'side_outer_x_z3': check_wall_line(3.0, 0, 149.25 - half_w, 0.40, 12.0, 185.0),
        }
        mating_straight = {
            'front_seam_x_z3': check_wall_line(3.0, 0, -2.90 + half_w, 0.35, 16.0, 82.0),
            'back_seam_x_z1': check_wall_line(1.0, 0, sx + half_w, 0.35, 187.0, 197.5),
            'back_lap_y_z12': check_wall_line(12.0, 1, lap_y_r + half_w, 0.35, sx + 0.5, sx + lap_proj + tip_clr - 0.3),
            'back_lap_y_z18': check_wall_line(18.0, 1, lap_y_r + half_w, 0.35, sx + 0.5, sx + lap_proj + tip_clr - 0.3),
        }

    # Assert primary outer-wall Z-seam across ALL layers stays >= 2.0 mm away from X=28 back seam, X=-2.9 front seam, and lap corner
    seam_violations = []
    for z_l, (px, py) in main_seam_by_layer.items():
        if py > 184.0 and abs(px - sx) < 2.0:
            seam_violations.append({'z': z_l, 'xy': [px, py], 'reason': 'near_back_seam_x28'})
        if py > 194.0 and abs(px - (sx + lap_proj)) < 2.0 and abs(py - lap_y_r) < 1.5:
            seam_violations.append({'z': z_l, 'xy': [px, py], 'reason': 'near_lap_corner'})
        if py < 93.0 and abs(px - (-2.90)) < 2.0:
            seam_violations.append({'z': z_l, 'xy': [px, py], 'reason': 'near_front_seam'})
    bridge_moves = sum(v for (_, f), v in counts.items() if f == 'Bridge')
    return {
        'layer_z_mm': heights,
        'bounds_mm': [pts.min(axis=0).tolist(), pts.max(axis=0).tolist()],
        'counts': [{'tool': k[0], 'feature': k[1], 'moves': v} for k, v in counts.items()],
        'bridge_moves': int(bridge_moves),
        'outer_wall_fuzzy': outer_fuzzy,
        'mating_seam_straight': mating_straight,
        'main_z_seam_sampled_world_xy': {str(z_k): main_seam_by_layer.get(z_k) for z_k in (1.0, 3.0, 9.6, 12.0, 18.0)},
        'main_z_seam_violations': seam_violations,
    }


def main():
    # Cryptographically verify BOTH top and bottom receipts (with top as bottom dependency) — rejects stale builds.
    require_verified(TOP_BUILD)
    require_verified(BOT_BUILD, (TOP_BUILD,))
    top_v = json.loads((TOP_BUILD / 'verification.json').read_text())
    bot_v = json.loads((BOT_BUILD / 'verification.json').read_text())
    assert top_v['status'] == 'ALL_PASSED' and bot_v['status'] == 'ALL_PASSED'
    top_report = json.loads((TOP_BUILD / 'draft-report.json').read_text())
    seam_meta = top_report['geometry_mm']['back_seam']

    # World-frame halves to compute exact plate->world offset for G-code coordinate checks
    world_sc = trimesh.load(TOP_BUILD / 'halves-world.3mf', force='scene')
    world_geoms = sorted([m for m in world_sc.dump(concatenate=False) if isinstance(m, trimesh.Trimesh)],
                         key=lambda m: float(m.bounds[0][0]))
    world_mins = {'top-left': world_geoms[0].bounds[0][:2], 'top-right': world_geoms[1].bounds[0][:2]}

    shutil.copy2(REVIEW_PROFILES / 'machine.json', PROFILES / 'machine.json')
    shutil.copy2(WHITE_PLA_SRC, PROFILES / 'filament-white-pla.json')

    jobs = []
    for name, src_name in [('top-left', 'maru60-hhkb-left-plate.3mf'), ('top-right', 'maru60-hhkb-right-plate.3mf')]:
        src = TOP_BUILD / src_name
        assert sha_file(src) == top_v['input_sha256'][f'build/{src_name}']
        frozen_geom = OUT / f'maru60-{name}.3mf'
        shutil.copy2(src, frozen_geom)

        folder = OUT / name
        folder.mkdir(exist_ok=True)
        proc = json.loads((REVIEW_PROFILES / f'process-{name}.json').read_text())
        proc.update(PROCESS_OVERRIDES)
        proc.update(FUZZY_SETTINGS)
        prof = PROFILES / f'process-{name}-ewhite.json'
        write_json(prof, proc)

        # Verify native 4.80..10.00 mm fine-layer band is ALREADY embedded by build_topcase_draft.py (no regex hack!)
        payload = read_zip(frozen_geom)
        ranges = payload['Metadata/layer_config_ranges.xml']
        assert b'min_z="4.8"' in ranges or b'min_z="4.80"' in ranges, ranges.decode()
        shutil.copy2(frozen_geom, folder / 'geometry-input.3mf')

        jobs.append({
            'name': name,
            'source': str(frozen_geom.relative_to(ROOT)),
            'source_sha256': sha_file(frozen_geom),
            'profile': prof.name,
            'output_name': f'maru60-{name}-luban32-round-white-pla-ewhite.gcode.3mf',
        })

    def run_job(job):
        folder = OUT / job['name']
        cli(job, folder / 'geometry-input.3mf', 'native.3mf', 'native', slice_enabled=False, load_profiles=True)
        sv, sf = mesh_arrays(read_zip(folder / 'geometry-input.3mf')['3D/3dmodel.model'])
        mask, area_mm2 = outer_wall_fuzzy_mask(job['name'], sv, sf)
        seam_codes = seam_paint_codes(job['name'], sv, sf, world_mins[job['name']])
        payload = read_zip(folder / 'native.3mf')
        models = [n for n in payload if n.startswith('3D/Objects/') and n.endswith('.model')]
        assert len(models) == 1
        model = models[0]
        nv, nf = mesh_arrays(payload[model])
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
            **PROCESS_OVERRIDES,
            **FUZZY_SETTINGS,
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
        painted = folder / 'native-fuzzy.3mf'
        write_zip(painted, payload)
        write_json(folder / 'fuzzy-painting.json', {
            'selected_triangles': int(mask.sum()), 'total_triangles': int(len(sf)),
            'painted_area_mm2': round(area_mm2, 2), 'fuzzy_settings': FUZZY_SETTINGS,
        })
        cli(job, painted, job['output_name'], 'slice', slice_enabled=True, load_profiles=False)
        print(f"{job['name']}: sliced -> {job['output_name']}", flush=True)

    with ThreadPoolExecutor(max_workers=2) as ex:
        list(ex.map(run_job, jobs))

    report = {
        'status': 'OFFLINE_V718_LUBAN32_EWHITE_TOP_CHECKED',
        'version': top_report['version'],
        'geometry_change': 'v7.18: Dedicated LUBAN32 rounded pocket (23.6 mm, R1.2/R1.0) + Solid-Block-A back dovetail/half-lap (X=28.0, 0.15 mm tip / 0.06 mm lap-Y relief) + uniform wrist honeycomb (2.25 mm cut) + R0.5 Row-3 corners + native 4.8-10.0 mm fine band',
        'printer': 'Bambu Lab X2D / N6 / 0.4 mm Standard',
        'slicer': 'Bambu Studio 02.08.02.61',
        'filament': 'Bambu PLA Matte @BBL X2D 0.4 nozzle (#FFFFFF)',
        'process_overrides': PROCESS_OVERRIDES,
        'fuzzy_skin': FUZZY_SETTINGS,
        'cad_verification': {'topcase': top_v['status'], 'bottomcase': bot_v['status']},
        'printer_contacted': False,
        'print_started': False,
        'jobs': [],
    }
    for job in jobs:
        name = job['name']
        folder = OUT / name
        out_path = folder / job['output_name']
        src_path = ROOT / job['source']
        result = json.loads((folder / 'result.json').read_text())
        assert result['return_code'] == 0
        payload = read_zip(out_path)
        cfg = json.loads(payload['Metadata/project_settings.config'])
        for k, v in {
            'printer_model': 'Bambu Lab X2D', 'layer_height': '0.2', 'wall_loops': '4',
            'sparse_infill_density': '20%', 'sparse_infill_pattern': 'gyroid',
            'enable_support': '0', 'curr_bed_type': 'Textured PEI Plate',
            'filament_type': ['PLA'], 'filament_colour': ['#FFFFFF'],
            **PROCESS_OVERRIDES,
            **FUZZY_SETTINGS,
        }.items():
            assert cfg.get(k) == v, (name, k, cfg.get(k), v)

        fields = {x.get('key'): x.get('value') for x in ET.fromstring(payload['Metadata/slice_info.config']).findall('./plate/metadata')}
        assert fields['printer_model_id'] == 'N6' and fields['outside'] == 'false'

        ov, of = mesh_arrays(read_zip(src_path)['3D/3dmodel.model'])
        models = [n for n in payload if n.startswith('3D/Objects/') and n.endswith('.model')]
        sv, sf = mesh_arrays(payload[models[0]])
        assert np.array_equal(of, sf) and np.max(np.ptp(sv - ov, axis=0)) < 1e-4
        src_s = trimesh.load_scene(src_path).to_geometry()
        out_s = trimesh.load_scene(out_path).to_geometry()
        assert np.array_equal(src_s.faces, out_s.faces) and np.max(np.ptp(out_s.vertices - src_s.vertices, axis=0)) < 1e-4

        # Face-by-face paint mask equality check (not just total triangle count!)
        expected_mask, area_mm2 = outer_wall_fuzzy_mask(name, sv, sf)
        actual_mask = np.asarray([f.get('paint_fuzzy_skin') == '4'
                                  for f in ET.fromstring(payload[models[0]]).findall('.//m:triangle', NS)], dtype=bool)
        assert np.array_equal(actual_mask, expected_mask), (name, int(actual_mask.sum()), int(expected_mask.sum()))
        p_cnt = int(actual_mask.sum())

        # Exact bed->world XY shift using 3D/3dmodel.model item transform + mesh local min vs world min
        item_xy = item_translation_xy(payload['3D/3dmodel.model'])
        bed_min_xy = sv[:, :2].min(axis=0) + item_xy
        bed_to_world_xy = world_mins[name] - bed_min_xy

        gcode = payload['Metadata/plate_1.gcode']
        md5 = hashlib.md5(gcode).hexdigest()
        assert md5 == payload['Metadata/plate_1.gcode.md5'].decode().strip().lower()
        paths = analyze_gcode(gcode, name, bed_to_world_xy, seam_meta)
        assert all(x['tool'] == 0 for x in paths['counts'])
        z = np.asarray(paths['layer_z_mm'])
        assert all(np.any(abs(z - h) < 1e-5) for h in (4.9, 5.0, 5.1, 6.3, 9.7))
        band = z[(z >= 4.8 - 1e-5) & (z <= 10.0 + 1e-5)]
        assert np.max(abs(np.diff(band) - 0.1)) < 1e-5

        # Non-vacuous G-code assertions: outer walls MUST have real fuzzy wobble, mating seams MUST be straight G1 moves,
        # and the main outer-wall Z-seam across ALL 126 layers MUST stay clear of all split-seam & lap corners!
        for k, st in paths['outer_wall_fuzzy'].items():
            assert st['covered_mm'] >= 40.0 and st['short_fuzzy_segs'] >= 20, (name, k, st)
            assert 0.08 <= st['ptp_mm'] <= 0.32, (name, k, st)
        for k, st in paths['mating_seam_straight'].items():
            assert st['segs'] >= 1 and st['covered_mm'] >= 3.0, f"Vacuous seam check for {name}/{k}: {st}"
            assert st['arc_segs'] == 0, f"Bowed arc (G2/G3) on mating face {name}/{k}: {st}"
            assert st['short_fuzzy_segs'] == 0 and st['ptp_mm'] < 0.02, f"Fuzzy bleed on mating face {name}/{k}: {st}"
        assert not paths['main_z_seam_violations'], f"Main outer-wall Z-seam landed on mating seam/corner in {name}: {paths['main_z_seam_violations'][:10]}"

        plate = result['sliced_plates'][0]
        assert plate['warning_message'] == '' and plate['filament_change_times'] == 0
        native_time = json.loads(payload['Metadata/plate_1.json'])['first_layer_time']
        if not math.isfinite(float(fields['first_layer_time'])) or abs(float(fields['first_layer_time']) - native_time) > 1e-6:
            wxml = payload['Metadata/slice_info.config'].decode()
            payload['Metadata/slice_info.config'] = re.sub(
                r'(key="first_layer_time" value=")[^"]*', lambda m: m[1] + str(native_time), wxml
            ).encode()
            tmp = out_path.with_suffix('.tmp')
            write_zip(tmp, payload)
            tmp.replace(out_path)
            assert read_zip(out_path)['Metadata/plate_1.gcode'] == gcode

        report['jobs'].append({
            **job,
            'file': str(out_path.relative_to(OUT)),
            'sha256': sha_file(out_path),
            'gcode_sha256': sha_bytes(gcode),
            'painted_triangles': p_cnt,
            'painted_area_mm2': round(area_mm2, 2),
            'bridge_moves': paths['bridge_moves'],
            'outer_wall_fuzzy': paths['outer_wall_fuzzy'],
            'mating_seam_straight': paths['mating_seam_straight'],
            'main_z_seam_sampled_world_xy': paths['main_z_seam_sampled_world_xy'],
            'main_z_seam_violations': paths['main_z_seam_violations'],
            'estimated_seconds': plate['total_predication'],
            'filament_g': round(plate['filaments'][0]['total_used_g'], 2),
            'layer_count': len(paths['layer_z_mm']),
        })

    report['total_estimated_seconds'] = sum(j['estimated_seconds'] for j in report['jobs'])
    report['total_filament_g'] = round(sum(j['filament_g'] for j in report['jobs']), 2)
    write_json(OUT / 'validation.json', report)

    zip_path = OUT / 'maru60-top-luban32-round-white-pla-ewhite-20261126.zip'
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as z:
        for j in report['jobs']:
            p = OUT / j['file']
            z.write(p, p.name)
            g = ROOT / j['source']
            z.write(g, f'geometry/{g.name}')
        z.write(OUT / 'validation.json', 'validation.json')

    print(json.dumps({k: v for k, v in report.items() if k != 'jobs'}, indent=2))
    for j in report['jobs']:
        mins = round(j['estimated_seconds'] / 60)
        print(f"{j['name']}: {mins // 60}h {mins % 60}m | {j['filament_g']:.2f} g | layers={j['layer_count']} | bridges={j['bridge_moves']} | painted={j['painted_triangles']} ({j['painted_area_mm2']} mm2)")
        print("   outer_wall_fuzzy:", j['outer_wall_fuzzy'])
        print("   mating_seam_straight:", j['mating_seam_straight'])
        print("   main_z_seam_sampled_world_xy:", j['main_z_seam_sampled_world_xy'], "| violations:", len(j['main_z_seam_violations']))


if __name__ == '__main__':
    main()
