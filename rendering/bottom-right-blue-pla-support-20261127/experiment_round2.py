"""Round-2 advanced slicing experiments for BottomRight dual-nozzle PLA + Support For PLA (GFS02).

Tests 4 advanced configurations:
  V4 (full_016_precision):           uniform 0.16 mm + Arachne + inner-outer-inner + interface 40 mm/s + Z>=0.75 (0 L1 T1)
  V5 (full_012_ultra):               uniform 0.12 mm + Arachne + inner-outer-inner + interface 40 mm/s + Z>=0.75
  V6 (hybrid_heavy_support_ironing): 0.20/0.12 hybrid + Arachne + inner-outer-inner + crosshatch 25% + 5 walls
                                     + interface 40 mm/s + support interface ironing ON + Z>=0.75
  V7 (hybrid_tree_hybrid):           0.20/0.12 hybrid + Arachne + inner-outer-inner + tree(manual) tree_hybrid + Z>=0.75
"""
from __future__ import annotations

import json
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
EXP = OUT / "experiments"
EXP.mkdir(parents=True, exist_ok=True)
ROOT = OUT.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(OUT))

import slice_and_validate as sv  # noqa: E402
import experiment_variants as ev  # noqa: E402

BOT_BUILD = ROOT / "build/6095-trimode/luban32-canot-inserts/no-battery-bay/bottomcase"
INSTALL = Path.home() / ".cache/bambu-studio/2.8.2.61"
REVIEW_PROFILES = ROOT / "rendering/final-6095-luban32-inserts-20261117/slicing-review-20261117/profiles"
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def compute_masks_zmin(src_3mf: Path, step_min_z: float = 0.75) -> tuple[np.ndarray, np.ndarray, dict]:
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

    down = (p_n[:, 2] < -0.707) & (p_c[:, 2] > 0.1)
    x0, y0, x1, y1 = report["tray_and_base"]["base_outline_world"]
    outside_base = (w_c[:, 0] < x0) | (w_c[:, 0] > x1) | (w_c[:, 1] < y0) | (w_c[:, 1] > y1)
    # Keep full right-end 6-deg step (X_w < x0, Z=0.33..11.90) and rear step (Y_w > y1, Z=3.93..11.71);
    # omit ONLY the ultra-low front step (Y_w < y0, Z=0.16..0.47 mm) so T1 never lays a 195 mm strip directly on the bed.
    step_mask = down & outside_base & (w_c[:, 1] >= y0)

    dx0, dy0, dx1, dy1 = report["deco_recess_print"]["outline_bounds"]
    raw_p_xy = p_c[:, :2] - shift_xyz[:2]
    deco_mask = (
        down
        & (np.abs(p_c[:, 2] - report["deco_recess_print"]["depth"]) < 0.05)
        & (raw_p_xy[:, 0] >= dx0 - 0.5) & (raw_p_xy[:, 0] <= dx1 + 0.5)
        & (raw_p_xy[:, 1] >= dy0 - 0.5) & (raw_p_xy[:, 1] <= dy1 + 0.5)
    )
    support_mask = step_mask | deco_mask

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
    seam_codes[enforcer_rear | enforcer_front] = "4"

    meta = {
        "support_tris": int(support_mask.sum()),
        "step_area_mm2": round(float(original.area_faces[step_mask].sum()), 1),
        "deco_area_mm2": round(float(original.area_faces[deco_mask].sum()), 1),
    }
    return support_mask, seam_codes, meta


def run_variant(name: str, extra_proc: dict, upper_fine_lh: float | None, step_min_z: float = 0.75) -> dict:
    vdir = EXP / name
    vdir.mkdir(parents=True, exist_ok=True)
    pdir = vdir / "profiles"
    pdir.mkdir(exist_ok=True)
    shutil.copy2(REVIEW_PROFILES / "machine.json", pdir / "machine.json")
    ev.build_tuned_blue_pla_profile(pdir / "filament-blue-pla.json", prime_vol="20")
    ev.build_tuned_support_profile(pdir / "filament-support-pla.json", prime_vol="20")

    base_overrides = {
        **sv.PROCESS_OVERRIDES,
        "wall_generator": "arachne",
        "wall_infill_order": "inner-outer-inner wall/infill",
        "seam_placement_away_from_overhangs": "1",
        "support_interface_speed": ["40", "40", "40", "40", "40", "40"],
        "prime_tower_width": "25",
        "prime_tower_brim_width": "3",
        "wipe_tower_x": ["185"],
        "wipe_tower_y": ["212"],
        **extra_proc,
    }
    proc = json.loads((REVIEW_PROFILES / "process-bottom-right.json").read_text())
    proc.update(base_overrides)
    sv.write_json(pdir / "process.json", proc)

    src = BOT_BUILD / "maru60-hhkb-bottomcase-right.3mf"
    frozen = vdir / "maru60-bottom-right.3mf"
    if upper_fine_lh is not None:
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
    supp_mask, seam_codes, paint_meta = compute_masks_zmin(frozen, step_min_z=step_min_z)

    payload = sv.read_zip(vdir / "native.3mf")
    models = [n for n in payload if n.startswith("3D/Objects/") and n.endswith(".model")]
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
        **base_overrides,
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

    audit = ev.audit_gcode(gcode_path)
    sec = float(plate["total_predication"])
    ft = plate["feature_type_times"]
    return {
        "variant": name,
        "time_hm": f"{int(sec//3600)}h {int((sec%3600)//60)}m",
        "time_s": round(sec, 1),
        "prime_tower_s": round(float(ft.get("Prime tower", 0)), 1),
        "support_iface_s": round(float(ft.get("Support interface", 0)), 1),
        "ironing_s": round(float(ft.get("Ironing", 0)), 1),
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
    configs = [
        ("v4_full_016_gyroid4", {"layer_height": "0.16"}, None),
        ("v5_full_012_gyroid4", {"layer_height": "0.12"}, None),
        ("v6_hybrid_020_012_crosshatch5", {
            "sparse_infill_pattern": "crosshatch",
            "sparse_infill_density": "25%",
            "wall_loops": "5",
            "enable_support_ironing": "1",
        }, 0.12),
        ("v7_hybrid_020_012_tree", {
            "support_type": "tree(manual)",
            "support_style": "tree_hybrid",
            "sparse_infill_pattern": "crosshatch",
            "sparse_infill_density": "25%",
            "wall_loops": "5",
        }, 0.12),
        ("v8_full_016_crosshatch5", {
            "layer_height": "0.16",
            "sparse_infill_pattern": "crosshatch",
            "sparse_infill_density": "25%",
            "wall_loops": "5",
        }, None),
    ]
    for name, extra, fine_lh in configs:
        print(f"=== SLICING {name} ===", flush=True)
        r = run_variant(name, extra, fine_lh)
        results.append(r)
        print(json.dumps(r, ensure_ascii=False, indent=2), flush=True)
    sv.write_json(EXP / "comparison_round2.json", {"results": results})


if __name__ == "__main__":
    main()
