"""Run controlled slicing experiments for BottomRight dual-nozzle PLA + Support For PLA (GFS02).

Compares 3 tuned variants against the initial baseline:
  V1 (0.20mm_tuned):        seam blockers/enforcer + aux fan 0% + drop Z<0.6mm T1 bed strip + compact prime tower
  V2 (0.12mm_upper_tuned):  V1 + 0.12 mm fine layers on Z=12.2..22.4 mm (single-nozzle upper mating/catch/gasket band)
  V3 (0.12mm_upper_arachne):V2 + wall_generator=arachne
"""
from __future__ import annotations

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

OUT = Path(__file__).resolve().parent
EXP = OUT / "experiments"
EXP.mkdir(parents=True, exist_ok=True)
ROOT = OUT.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(OUT))

import slice_and_validate as sv  # noqa: E402

BOT_BUILD = ROOT / "build/6095-trimode/luban32-canot-inserts/no-battery-bay/bottomcase"
INSTALL = Path.home() / ".cache/bambu-studio/2.8.2.61"
REVIEW_PROFILES = ROOT / "rendering/final-6095-luban32-inserts-20261117/slicing-review-20261117/profiles"
BLUE_PLA_SRC = ROOT / "rendering/luban32-no-inner-lip-20261116/slicing-blue-upper-infill5-20261117/filament-blue-pla.json"
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def build_tuned_support_profile(out_path: Path, prime_vol: str = "20") -> dict:
    prof = sv.build_flattened_support_profile(out_path)
    # Prevent 70% aux fan blast from warping large flat PLA bottom case during T1 layers
    prof["additional_cooling_fan_speed"] = ["0"]
    prof["filament_prime_volume"] = [prime_vol]
    prof["filament_minimal_purge_on_wipe_tower"] = ["10"]
    sv.write_json(out_path, prof)
    return prof


def build_tuned_blue_pla_profile(out_path: Path, prime_vol: str = "20") -> dict:
    prof = json.loads(BLUE_PLA_SRC.read_text())
    prof["filament_prime_volume"] = [prime_vol]
    prof["filament_minimal_purge_on_wipe_tower"] = ["10"]
    sv.write_json(out_path, prof)
    return prof


def compute_masks(src_3mf: Path) -> tuple[np.ndarray, np.ndarray, dict]:
    """Return (support_mask, seam_codes, meta) aligned with triangle order in src_3mf."""
    verts, faces = sv.mesh_arrays(sv.read_zip(src_3mf)["3D/3dmodel.model"])
    original = trimesh.Trimesh(verts, faces, process=False)
    report = json.loads((BOT_BUILD / "draft-report.json").read_text())
    world = trimesh.load_mesh(BOT_BUILD / "bottom-right-world.stl")

    T = np.eye(4)
    T[:3, :] = np.asarray(report["frames"]["to_print_3x4"])
    wt = world.copy()
    wt.apply_transform(T)
    shift_xyz = original.bounds[0] - wt.bounds[0]
    T[:3, 3] += shift_xyz
    restored = original.copy()
    restored.apply_transform(np.linalg.inv(T))

    w_c = restored.triangles_center
    p_c = original.triangles_center
    p_n = original.face_normals
    w_n = restored.face_normals

    # 1. Support mask: outer tray steps with Z_print >= 0.60 mm (skip ultra-low 0.16..0.47 mm front strip so T1 never
    #    prints directly on the build plate) + underside steel weight-plate recess roof (Z_print = 2.30 mm).
    down = (p_n[:, 2] < -0.707) & (p_c[:, 2] > 0.1)
    x0, y0, x1, y1 = report["tray_and_base"]["base_outline_world"]
    outside_base = (w_c[:, 0] < x0) | (w_c[:, 0] > x1) | (w_c[:, 1] < y0) | (w_c[:, 1] > y1)
    # Exclude low front-step triangles whose mean print Z < 0.60 mm (1-2 layers above bed, no T0 support base possible)
    step_mask = down & outside_base & (p_c[:, 2] >= 0.60)
    skipped_low_front = down & outside_base & (p_c[:, 2] < 0.60)

    dx0, dy0, dx1, dy1 = report["deco_recess_print"]["outline_bounds"]
    raw_p_xy = p_c[:, :2] - shift_xyz[:2]
    deco_mask = (
        down
        & (np.abs(p_c[:, 2] - report["deco_recess_print"]["depth"]) < 0.05)
        & (raw_p_xy[:, 0] >= dx0 - 0.5) & (raw_p_xy[:, 0] <= dx1 + 0.5)
        & (raw_p_xy[:, 1] >= dy0 - 0.5) & (raw_p_xy[:, 1] <= dy1 + 0.5)
    )
    support_mask = step_mask | deco_mask

    # 2. Z-seam paint codes:
    #    '8' = Blocker on all ㄴㄱ mating seam faces & dovetail sockets (all normals, incl. 46.4-deg ramps).
    #    '4' = Enforcer on both outer far-right R2.7 corners (rear & front, hidden inside top-case skirt).
    seam_codes = np.full(len(faces), "", dtype="<U1")
    near_back_leg = (np.abs(w_c[:, 0] - (-53.75)) < 7.5) & (w_c[:, 1] > 114.0)
    near_cross_leg = (np.abs(w_c[:, 1] - 120.0) < 7.5) & (w_c[:, 0] > -62.0) & (w_c[:, 0] < 60.0)
    near_front_leg = (np.abs(w_c[:, 0] - 52.73) < 7.5) & (w_c[:, 1] < 126.0)
    blocker_mask = near_back_leg | near_cross_leg | near_front_leg
    seam_codes[blocker_mask] = "8"

    is_vertical_ish = np.abs(p_n[:, 2]) < 0.75
    enforcer_rear = (
        is_vertical_ish
        & (w_c[:, 0] < -143.0) & (w_c[:, 1] > 191.5)
        & ((w_n[:, 0] < -0.15) | (w_n[:, 1] > 0.15))
    )
    enforcer_front = (
        is_vertical_ish
        & (w_c[:, 0] < -143.0) & (w_c[:, 1] < 86.2)
        & ((w_n[:, 0] < -0.15) | (w_n[:, 1] < -0.15))
    )
    enforcer_mask = enforcer_rear | enforcer_front
    seam_codes[enforcer_mask] = "4"

    meta = {
        "support_tris": int(support_mask.sum()),
        "step_area_mm2": round(float(original.area_faces[step_mask].sum()), 1),
        "skipped_low_front_area_mm2": round(float(original.area_faces[skipped_low_front].sum()), 1),
        "deco_area_mm2": round(float(original.area_faces[deco_mask].sum()), 1),
        "seam_blocker_tris": int(blocker_mask.sum()),
        "seam_enforcer_tris": int(enforcer_mask.sum()),
    }
    return support_mask, seam_codes, meta


def audit_gcode(gcode_path: Path) -> dict:
    report = json.loads((BOT_BUILD / "draft-report.json").read_text())
    world = trimesh.load_mesh(BOT_BUILD / "bottom-right-world.stl")
    T = np.eye(4)
    T[:3, :] = np.asarray(report["frames"]["to_print_3x4"])
    wt = world.copy()
    wt.apply_transform(T)
    shift = np.array([38.86, 72.056, 0.0]) - wt.bounds[0]
    T[:3, 3] += shift
    Tinv = np.linalg.inv(T)

    lines = gcode_path.read_text(errors="replace").splitlines()
    cur_z, cur_type, cur_tool = 0.0, "", "T0"
    px, py = 0.0, 0.0
    t1_zs = set()
    t1_xs = []
    pt_xs, pt_ys = [], []
    obj_xs, obj_ys = [], []
    seams = []
    first_outer = False
    z_heights = set()
    tool_switches = 0
    l1_t1_moves = 0

    for line in lines:
        s = line.strip()
        if s.startswith("; Z_HEIGHT:"):
            try:
                cur_z = round(float(s[11:].strip()), 3)
                z_heights.add(cur_z)
            except ValueError:
                pass
            continue
        if s.startswith("; FEATURE:"):
            cur_type = s[10:].strip()
            first_outer = (cur_type == "Outer wall")
            continue
        if re.match(r"^T[0-9]+\b", s):
            t = s.split()[0]
            if int(t[1:]) < 10:
                if t != cur_tool:
                    tool_switches += 1
                cur_tool = t
            continue
        if s.startswith(("G0 ", "G1 ")):
            mx = re.search(r"\bX([-0-9.]+)", s)
            my = re.search(r"\bY([-0-9.]+)", s)
            me = re.search(r"\bE([-0-9.]+)", s)
            nx = float(mx.group(1)) if mx else px
            ny = float(my.group(1)) if my else py
            e = float(me.group(1)) if me else 0.0
            if e > 0 and (nx != px or ny != py):
                if cur_type == "Prime tower":
                    pt_xs.extend([px, nx]); pt_ys.extend([py, ny])
                elif cur_type in ("Outer wall", "Inner wall"):
                    obj_xs.extend([px, nx]); obj_ys.extend([py, ny])
                if cur_tool == "T1":
                    t1_zs.add(round(cur_z, 2))
                    t1_xs.extend([px, nx])
                    if cur_z <= 0.25 and cur_type != "Prime tower":
                        l1_t1_moves += 1
                if first_outer:
                    seams.append((cur_z, px, py))
                    first_outer = False
            px, py = nx, ny

    pts_p = np.array([[x, y, z, 1.0] for z, x, y in seams])
    pts_w = (Tinv @ pts_p.T).T[:, :3] if len(pts_p) else np.zeros((0, 3))
    back_viol = int(np.sum((np.abs(pts_w[:, 0] - (-53.75)) < 4.5) & (pts_w[:, 1] > 118)))
    cross_viol = int(np.sum((np.abs(pts_w[:, 1] - 120.0) < 4.5) & (pts_w[:, 0] > -55) & (pts_w[:, 0] < 54)))
    front_viol = int(np.sum((np.abs(pts_w[:, 0] - 52.73) < 4.5) & (pts_w[:, 1] < 122)))
    zs_sorted = sorted(z_heights)
    upper_dz = sorted(set(round(b - a, 2) for a, b in zip(zs_sorted, zs_sorted[1:]) if a >= 12.2))

    return {
        "layer_count": len(zs_sorted),
        "upper_dz_mm": upper_dz,
        "tool_switches": tool_switches,
        "l1_t1_model_moves": l1_t1_moves,
        "t1_z_range": [min(t1_zs), max(t1_zs)] if t1_zs else None,
        "t1_x_min": round(min(t1_xs), 2) if t1_xs else None,
        "prime_tower_gap_y_mm": round(min(pt_ys) - max(obj_ys), 2) if pt_ys and obj_ys else None,
        "seam_violations": {"back_leg": back_viol, "cross_leg": cross_viol, "front_leg": front_viol,
                            "total": back_viol + cross_viol + front_viol},
    }


def run_variant(name: str, extra_proc: dict, upper_fine_lh: float | None) -> dict:
    vdir = EXP / name
    vdir.mkdir(parents=True, exist_ok=True)
    pdir = vdir / "profiles"
    pdir.mkdir(exist_ok=True)
    shutil.copy2(REVIEW_PROFILES / "machine.json", pdir / "machine.json")
    build_tuned_blue_pla_profile(pdir / "filament-blue-pla.json", prime_vol="20")
    build_tuned_support_profile(pdir / "filament-support-pla.json", prime_vol="20")

    proc = json.loads((REVIEW_PROFILES / "process-bottom-right.json").read_text())
    proc.update(sv.PROCESS_OVERRIDES)
    proc.update({
        "prime_tower_width": "25",
        "prime_tower_brim_width": "3",
        "wipe_tower_x": ["185"],
        "wipe_tower_y": ["212"],
        **extra_proc,
    })
    sv.write_json(pdir / "process.json", proc)

    src = BOT_BUILD / "maru60-hhkb-bottomcase-right.3mf"
    frozen = vdir / "maru60-bottom-right.3mf"
    if upper_fine_lh is not None:
        # Inject layer_config_ranges.xml BEFORE Stage 1 import (matches topcase fine-layer provenance)
        src_payload = sv.read_zip(src)
        xml = (
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<objects>\n'
            ' <object id="1">\n'
            f'  <range min_z="12.2" max_z="22.4">\n'
            '   <option opt_key="extruder">0</option>\n'
            f'   <option opt_key="layer_height">{upper_fine_lh}</option>\n'
            '  </range>\n'
            ' </object>\n'
            '</objects>\n'
        )
        src_payload["Metadata/layer_config_ranges.xml"] = xml.encode()
        sv.write_zip(frozen, src_payload)
    else:
        shutil.copy2(src, frozen)

    env = os.environ.copy()
    env["LD_LIBRARY_PATH"] = f"{INSTALL}/deps/usr/lib/x86_64-linux-gnu:{INSTALL}/squashfs-root/bin"
    env["LC_ALL"] = "C.UTF-8"
    datadir = Path.home() / f".cache/maru60-exp-{name}"

    def run_cli(inp: Path, out_name: str, stage: str, slice_on: bool, load_prof: bool):
        cmd = [
            "xvfb-run", "-a", str(INSTALL / "squashfs-root/bin/bambu-studio"),
            "--datadir", str(datadir),
            "--load-settings", str(pdir / "machine.json") + (f";{pdir / 'process.json'}" if load_prof else ""),
        ]
        if load_prof:
            cmd += ["--load-filaments", f"{pdir / 'filament-blue-pla.json'};{pdir / 'filament-support-pla.json'}"]
        cmd += ["--arrange", "1" if load_prof else "0", "--orient", "0"]
        if slice_on:
            cmd += ["--slice", "0"]
        cmd += ["--outputdir", str(vdir), "--export-3mf", out_name, str(inp)]
        with (vdir / f"{stage}.log").open("w") as log:
            res = subprocess.run(cmd, env=env, cwd=vdir, stdout=log, stderr=subprocess.STDOUT)
        if res.returncode != 0:
            raise RuntimeError(f"{name}/{stage} failed rc={res.returncode}")

    run_cli(frozen, "native.3mf", "native", slice_on=False, load_prof=True)
    supp_mask, seam_codes, paint_meta = compute_masks(frozen)

    payload = sv.read_zip(vdir / "native.3mf")
    models = [n for n in payload if n.startswith("3D/Objects/") and n.endswith(".model")]
    assert len(models) == 1
    model = models[0]
    flags = iter(zip(supp_mask, seam_codes))
    def paint_tri(m):
        sp, sc = next(flags)
        extra = (b' paint_supports="4"' if sp else b"") + (f' paint_seam="{sc}"'.encode() if sc else b"")
        return m[0][:-2] + extra + b"/>" if extra else m[0]

    payload[model] = re.sub(rb"<triangle\b[^>]*/>", paint_tri, payload[model])

    settings = json.loads(payload["Metadata/project_settings.config"])
    settings.update({
        "filament_map_mode": "Manual",
        "filament_map": ["1", "2"],
        "filament_map_2": ["1", "2"],
        "extruder_nozzle_stats": ["Standard#1", "Standard#1"],
        "extruder_nozzle_stats_new": ["Standard#1", "Standard#1"],
        "additional_cooling_fan_speed": ["0", "0"],
        "filament_prime_volume": ["20", "20"],
        "filament_minimal_purge_on_wipe_tower": ["10", "10"],
        "prime_volume_mode": "Custom",
        **sv.PROCESS_OVERRIDES,
        "prime_tower_width": "25",
        "prime_tower_brim_width": "3",
        "wipe_tower_x": ["185"],
        "wipe_tower_y": ["212"],
        **extra_proc,
    })
    payload["Metadata/project_settings.config"] = json.dumps(settings).encode()

    cfg = payload["Metadata/model_settings.config"].decode()
    for k, v in [("filament_map_mode", "Manual"), ("filament_maps", "1 2"), ("filament_volume_maps", "0 0")]:
        pat = rf'(<metadata key="{k}" value=")[^"]*'
        if re.search(pat, cfg):
            cfg = re.sub(pat, lambda m: m[1] + v, cfg)
        else:
            marker = '    <metadata key="gcode_file"'
            cfg = cfg.replace(marker, f'    <metadata key="{k}" value="{v}"/>\n' + marker, 1)
    payload["Metadata/model_settings.config"] = cfg.encode()

    painted = vdir / "native-tuned.3mf"
    sv.write_zip(painted, payload)

    out_name = f"maru60-bottom-right-{name}.gcode.3mf"
    run_cli(painted, out_name, "slice", slice_on=True, load_prof=False)

    res_json = json.loads((vdir / "result.json").read_text())
    assert res_json["return_code"] == 0, res_json
    plate = res_json["sliced_plates"][0]
    sz = sv.read_zip(vdir / out_name)
    gcode_path = vdir / "plate_1.gcode"
    gcode_path.write_bytes(sz["Metadata/plate_1.gcode"])
    slice_info = ET.fromstring(sz["Metadata/slice_info.config"])
    meta_fields = {x.get("key"): x.get("value") for x in slice_info.findall("./plate/metadata")}
    assert meta_fields["outside"] == "false", meta_fields

    audit = audit_gcode(gcode_path)
    sec = float(plate["total_predication"])
    return {
        "variant": name,
        "time_hm": f"{int(sec//3600)}h {int((sec%3600)//60)}m",
        "time_s": round(sec, 1),
        "prime_tower_s": round(float(plate["feature_type_times"].get("Prime tower", 0)), 1),
        "blue_pla_g": round(float(plate["filaments"][0]["total_used_g"]), 2),
        "support_pla_g": round(float(plate["filaments"][1]["total_used_g"]), 2),
        "support_pla_main_g": round(float(plate["filaments"][1]["main_used_g"]), 2),
        "warning": plate.get("warning_message", ""),
        "paint_meta": paint_meta,
        "audit": audit,
        "file": str((vdir / out_name).relative_to(ROOT)),
    }


def main():
    results = []
    for name, extra, fine_lh in [
        ("v1_020_tuned", {"wall_generator": "classic"}, None),
        ("v2_012_upper_classic", {"wall_generator": "classic"}, 0.12),
        ("v3_012_upper_arachne", {"wall_generator": "arachne"}, 0.12),
    ]:
        print(f"=== SLICING {name} ===", flush=True)
        r = run_variant(name, extra, fine_lh)
        results.append(r)
        print(json.dumps(r, ensure_ascii=False, indent=2), flush=True)
    sv.write_json(EXP / "comparison.json", {"results": results})


if __name__ == "__main__":
    main()
