"""Final B (0.16 mm dual-nozzle dedicated support) slicing for BottomLeft (USB-C port half)
on Bambu Lab X2D:
- Uniform 0.16 mm layer height (1st layer 0.20 mm), 5 walls, Crosshatch 25%, Arachne, inner-outer-inner
- T0 (Extruder 1, AMS slot 4): Bambu PLA Matte Blue (#0078BF, GFA01)
- T1 (Extruder 2, External Spool vir_slot 254): Bambu Support For PLA (#FFFFFF, GFS02)
- Explicit `M106 P2 S0` in filament_start_gcode (aux fan 0% across all print layers)
- Native `support_enforcer` volume for Left-end 6-deg step (Z >= 0.65 mm) so L1 T1 on PEI == 0
- Support ironing ON + interface speed 40 mm/s + Z gap = 0 (covers 5,449 mm2 deco recess,
  rear step, left 6-deg step, and 14.75 mm USB-C bridge ceiling @ Z=19.1..20.15 mm)
- Rear-Left-Only seam enforcer + USB-C port / front / mid-left / split-face seam blockers + full Scarf Seam
Compares two USB-C bridge support strategies:
  1) plate_only: support_on_build_plate_only=1 (supports outer 5.1 mm of USB bridge straight from PEI)
  2) full_usb:   support_on_build_plate_only=0 + support_interface_bottom_layers=2 (supports full 7.1 mm
                 of USB bridge including the 2.0 mm inner overhang with clean T1 top & bottom release)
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
from collections import Counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import trimesh

OUT = Path(__file__).resolve().parent
EXP = OUT / "experiments"
EXP.mkdir(parents=True, exist_ok=True)
ROOT = OUT.parents[1]
RIGHT_DIR = ROOT / "rendering/bottom-right-blue-pla-support-20261127"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(RIGHT_DIR))

import slice_and_validate as sv  # noqa: E402
import experiment_variants as ev  # noqa: E402
import experiment_seam_refined as esr  # noqa: E402
import experiment_b_final as ebf  # noqa: E402

BOT_BUILD = ROOT / "build/6095-trimode/luban32-canot-inserts/no-battery-bay/bottomcase"
INSTALL = Path.home() / ".cache/bambu-studio/2.8.2.61"
REVIEW_PROFILES = ROOT / "rendering/final-6095-luban32-inserts-20261117/slicing-review-20261117/profiles"
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def compute_bottom_left_masks(src_3mf: Path, include_inner_usb_bridge: bool) -> tuple[np.ndarray, np.ndarray, dict]:
    verts, faces = sv.mesh_arrays(sv.read_zip(src_3mf)["3D/3dmodel.model"])
    original = trimesh.Trimesh(verts, faces, process=False)
    report = json.loads((BOT_BUILD / "draft-report.json").read_text())
    world = trimesh.load_mesh(BOT_BUILD / "bottom-left-world.stl")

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
    tv_w = restored.vertices[faces]
    tv_p = original.vertices[faces]

    down = (p_n[:, 2] < -0.707) & (p_c[:, 2] > 0.1)
    x0, y0, x1, y1 = report["tray_and_base"]["base_outline_world"]
    outside_base = (w_c[:, 0] < x0) | (w_c[:, 0] > x1) | (w_c[:, 1] < y0) | (w_c[:, 1] > y1)

    # Rear step (Z=11.5..12.2) + USB-C outer bridge (Z=19.1..20.15) — never reaches Layer 1
    rear_and_usb_outer = down & outside_base & (w_c[:, 1] > y1) & (w_c[:, 0] <= x1)
    # Note: left_step (w_c[:,0] > x1, Z=0.00..12.09) is enforced via native `support_enforcer` box
    # for Z >= 0.65 mm so Layer-1 PEI bed has ZERO T1 contact!

    # Deco recess roof (Z=2.30 mm, 5,448.7 mm2)
    dx0, dy0, dx1, dy1 = report["deco_recess_print"]["outline_bounds"]
    raw_p_xy = p_c[:, :2] - shift_xyz[:2]
    deco_mask = (
        down
        & (np.abs(p_c[:, 2] - report["deco_recess_print"]["depth"]) < 0.05)
        & (raw_p_xy[:, 0] >= dx0 - 0.5) & (raw_p_xy[:, 0] <= dx1 + 0.5)
        & (raw_p_xy[:, 1] >= dy0 - 0.5) & (raw_p_xy[:, 1] <= dy1 + 0.5)
    )

    # Optional inner 2.0 mm of USB-C bridge ceiling (X_w=116.5..132.5, Y_w=187.0..189.5, Z_p=19.0..20.2)
    usb_inner_bridge = (
        down
        & (w_c[:, 0] >= 116.5) & (w_c[:, 0] <= 132.5)
        & (w_c[:, 1] >= 187.0) & (w_c[:, 1] <= y1 + 0.2)
        & (p_c[:, 2] >= 19.0)
    )

    support_mask = (rear_and_usb_outer | deco_mask) & (tv_p[:, :, 2].min(axis=1) >= 1.0)
    if include_inner_usb_bridge:
        support_mask = support_mask | usb_inner_bridge

    # Z-seam masks (mirror of BottomRight + explicit USB-C port rim blocker):
    seam_codes = np.full(len(faces), "", dtype="<U1")

    near_back_leg = (np.abs(w_c[:, 0] - (-53.75)) < 7.5) & (w_c[:, 1] > 114.0)
    near_cross_leg = (np.abs(w_c[:, 1] - 120.0) < 7.5) & (w_c[:, 0] > -62.0) & (w_c[:, 0] < 60.0)
    near_front_leg = (np.abs(w_c[:, 0] - 52.73) < 7.5) & (w_c[:, 1] < 126.0)
    split_blocker = near_back_leg | near_cross_leg | near_front_leg

    # Front face + front-left corner (faces user)
    front_blocker = (w_c[:, 1] < 92.0) & (w_n[:, 1] < -0.1)
    front_left_corner_blocker = (w_c[:, 0] > 138.0) & (w_c[:, 1] < 92.0)

    # Mid left-end side wall (both tray X=+146 and base X=+141.55) away from rear corner
    mid_left_blocker = (
        (w_c[:, 0] > 139.0)
        & (w_c[:, 1] > 86.0) & (w_c[:, 1] < 170.0)
        & (w_n[:, 0] > 0.5)
    )

    # USB-C port cutout & bridge rim blocker (keep USB port 100% seam-free!)
    usb_port_blocker = (w_c[:, 0] > 113.0) & (w_c[:, 0] < 136.0) & (w_c[:, 1] > 176.0)

    # Exposed rear face away from Rear-Left corner
    rear_mid_blocker = (w_c[:, 0] < 136.0) & (w_c[:, 1] > 170.0) & (w_n[:, 1] > 0.3)

    blocker_mask = (
        split_blocker
        | front_blocker
        | front_left_corner_blocker
        | mid_left_blocker
        | usb_port_blocker
        | rear_mid_blocker
    )
    seam_codes[blocker_mask] = "8"

    # Enforcer ("4") — Rear-Left corner ONLY (hidden behind keyboard, >=15 mm away from USB port)
    is_side_or_bevel = np.abs(p_n[:, 2]) < 0.85
    enforcer_rear_tray = (
        is_side_or_bevel
        & (w_c[:, 0] > 142.5) & (w_c[:, 1] > 190.5)
        & ((w_n[:, 0] > 0.15) | (w_n[:, 1] > 0.15))
    )
    enforcer_rear_base = (
        is_side_or_bevel
        & (tv_w[:, :, 0].max(axis=1) > 139.5)
        & (w_c[:, 0] > 137.5)
        & (w_c[:, 1] > 172.0)
        & ((w_n[:, 0] > 0.15) | (w_n[:, 1] > 0.15))
    )
    seam_codes[enforcer_rear_tray | enforcer_rear_base] = "4"

    meta = {
        "support_tris_painted": int(support_mask.sum()),
        "rear_and_usb_outer_area_mm2": round(float(original.area_faces[rear_and_usb_outer].sum()), 1),
        "usb_inner_bridge_area_mm2": round(float(original.area_faces[usb_inner_bridge].sum()), 1),
        "deco_area_mm2": round(float(original.area_faces[deco_mask].sum()), 1),
        "seam_blocker_tris": int((seam_codes == "8").sum()),
        "seam_enforcer_tris": int((seam_codes == "4").sum()),
    }
    return support_mask, seam_codes, meta


def extract_left_seams(gcode_path: Path, x_max_bed: float) -> tuple[list[tuple[float, float, float]], dict]:
    seams, base_stats = esr.extract_outer_seams(gcode_path)
    # BottomLeft outer left-end is at Bed X ≈ x_max_bed (~229.8..236); Rear is Y <= 95; Front is Y >= 163
    buckets = {
        "rear_left_corner": 0,    # hidden rear-left corner
        "front_left_corner": 0,   # user-facing front-left corner
        "mid_left_side": 0,       # left-end base step side
        "usb_port_rim": 0,        # exposed USB-C port outer edge (X around x_max-28..x_max-14, Y<=75)
        "rear_wall_exposed": 0,   # outer rear bevel (Y<=73.5, away from rear-left)
        "front_wall_exposed": 0,  # outer front face (Y>=182.5, away from front-left)
        "internal_and_holes": 0,
    }
    for z, x, y in seams:
        if x > x_max_bed - 12.0 and y <= 95.0:
            buckets["rear_left_corner"] += 1
        elif x > x_max_bed - 15.0 and y >= 163.0:
            buckets["front_left_corner"] += 1
        elif x > x_max_bed - 10.0 and 95.0 < y < 163.0:
            buckets["mid_left_side"] += 1
        elif (x_max_bed - 30.0 <= x <= x_max_bed - 13.0) and y <= 75.5 and z >= 11.5:
            buckets["usb_port_rim"] += 1
        elif x <= x_max_bed - 12.0 and y <= 73.5:
            buckets["rear_wall_exposed"] += 1
        elif x <= x_max_bed - 15.0 and y >= 182.5:
            buckets["front_wall_exposed"] += 1
        else:
            buckets["internal_and_holes"] += 1

    return seams, {
        "total_outer_loops": base_stats["total_outer_loops"],
        "buckets": buckets,
        "scarf_z_ramp_moves": base_stats["scarf_z_ramp_moves"],
        "scarf_active_layers": base_stats["scarf_active_layers"],
        "scarf_z_range": base_stats["scarf_z_range"],
    }


def run_variant(name: str, plate_only: bool) -> dict:
    vdir = EXP / name
    vdir.mkdir(parents=True, exist_ok=True)
    pdir = vdir / "profiles"
    pdir.mkdir(exist_ok=True)

    shutil.copy2(REVIEW_PROFILES / "machine.json", pdir / "machine.json")
    ev.build_tuned_blue_pla_profile(pdir / "filament-blue-pla.json", prime_vol="20")
    ev.build_tuned_support_profile(pdir / "filament-support-pla.json", prime_vol="20")

    for fname in ["filament-blue-pla.json", "filament-support-pla.json"]:
        fp = pdir / fname
        d = json.loads(fp.read_text())
        d["filament_start_gcode"] = ["; filament start gcode\nM106 P2 S0 ; ensure aux fan is OFF for flat PLA\n"]
        sv.write_json(fp, d)

    base_overrides = {
        **sv.PROCESS_OVERRIDES,
        "layer_height": "0.16",
        "initial_layer_print_height": "0.2",
        "wall_generator": "arachne",
        "wall_infill_order": "inner-outer-inner wall/infill",
        "seam_placement_away_from_overhangs": "1",
        "support_interface_speed": ["40", "40", "40", "40", "40", "40"],
        "support_on_build_plate_only": "1" if plate_only else "0",
        "support_interface_bottom_layers": "0" if plate_only else "2",
        "prime_tower_width": "25",
        "prime_tower_brim_width": "3",
        "wipe_tower_x": ["185"],
        "wipe_tower_y": ["212"],
        "sparse_infill_pattern": "crosshatch",
        "sparse_infill_density": "25%",
        "wall_loops": "5",
        "enable_support_ironing": "1",
        "override_filament_scarf_seam_setting": "1",
        "seam_slope_type": "external",
        "seam_slope_conditional": "0",
        "seam_slope_start_height": "10%",
        "seam_slope_min_length": "10",
        "seam_slope_steps": "10",
        "seam_slope_gap": "0",
        "seam_gap": "10%",
    }
    proc = json.loads((REVIEW_PROFILES / "process-bottom-right.json").read_text())
    proc.update(base_overrides)
    sv.write_json(pdir / "process.json", proc)

    src = BOT_BUILD / "maru60-hhkb-bottomcase-left.3mf"
    frozen = vdir / "maru60-bottom-left.3mf"
    shutil.copy2(src, frozen)

    env = os.environ.copy()
    env["LD_LIBRARY_PATH"] = f"{INSTALL}/deps/usr/lib/x86_64-linux-gnu:{INSTALL}/squashfs-root/bin"
    env["LC_ALL"] = "C.UTF-8"
    datadir = Path.home() / f".cache/maru60-bl-{name}"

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
        cmd += ["--outputdir", str(vdir), "--export-3mf", out_name, str(inp.resolve())]
        with (vdir / f"{stage}.log").open("w") as log:
            res = subprocess.run(cmd, env=env, cwd=vdir, stdout=log, stderr=subprocess.STDOUT)
        if res.returncode != 0:
            raise RuntimeError(f"{name}/{stage} failed rc={res.returncode}")

    run_cli(frozen, "native.3mf", "native", slice_on=False, load_prof=True)
    supp_mask, seam_codes, paint_meta = compute_bottom_left_masks(frozen, include_inner_usb_bridge=not plate_only)

    payload = sv.read_zip(vdir / "native.3mf")
    models = [n for n in payload if n.startswith("3D/Objects/") and n.endswith(".model")]
    model = models[0]
    flags = iter(zip(supp_mask, seam_codes))

    def paint_tri(m):
        sp, sc = next(flags)
        extra = (b' paint_supports="4"' if sp else b"") + (f' paint_seam="{sc}"'.encode() if sc else b"")
        return m[0][:-2] + extra + b"/>" if extra else m[0]

    payload[model] = re.sub(rb"<triangle\b[^>]*/>", paint_tri, payload[model])

    # Parse arranged build offset of object 2 so support_enforcer box aligns to exact bed coords
    root_xml = payload["3D/3dmodel.model"].decode()
    m_tr = re.search(r'<item objectid="2"[^>]*transform="1 0 0 0 1 0 0 0 1 ([-0-9.]+) ([-0-9.]+) ([-0-9.]+)"', root_xml)
    assert m_tr, "Could not parse build transform"
    ox, oy, oz = float(m_tr.group(1)), float(m_tr.group(2)), float(m_tr.group(3))

    # Measure local object_1 bounds to locate exact Left-end 6-deg step (+X side of model)
    v1, _ = sv.mesh_arrays(payload[model])
    x_bed_min = float(v1[:, 0].min()) + ox
    x_bed_max = float(v1[:, 0].max()) + ox
    y_bed_min = float(v1[:, 1].min()) + oy
    y_bed_max = float(v1[:, 1].max()) + oy

    # Left-end 6-deg step spans [x_bed_max - 5.2 .. x_bed_max + 0.5], Y=[y_bed_min - 0.5 .. y_bed_max - 6.7], Z=[0.65 .. 12.5]
    enforcer_obj_xml = ebf.make_box_object_xml(
        obj_id=3,
        x0=(x_bed_max - 5.2) - ox, x1=(x_bed_max + 0.5) - ox,
        y0=(y_bed_min - 0.5) - oy, y1=(y_bed_max - 6.7) - oy,
        z0=0.65 - oz, z1=12.5 - oz,
    )
    obj1_xml = payload[model].decode()
    payload[model] = obj1_xml.replace("</resources>", enforcer_obj_xml + " </resources>", 1).encode()

    comp_line = (
        f'    <component p:path="/{model}" objectid="3" '
        f'p:UUID="00010000-b206-40ff-9872-83e8017abed9" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>\n'
    )
    root_xml = root_xml.replace("   </components>", comp_line + "   </components>", 1)
    payload["3D/3dmodel.model"] = root_xml.encode()

    cfg = payload["Metadata/model_settings.config"].decode()
    enforcer_part_xml = (
        '    <part id="3" subtype="support_enforcer" uuid="e6af7096-ea65-4072-b81b-030c2bee6cc9">\n'
        '      <metadata key="name" value="Left-Step-Enforcer-Zge0p65"/>\n'
        '      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>\n'
        '      <metadata key="source_file" value=""/>\n'
        '      <metadata key="source_object_id" value="0"/>\n'
        '      <metadata key="source_volume_id" value="0"/>\n'
        '      <mesh_stat face_count="12" edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/>\n'
        '    </part>\n'
    )
    cfg = cfg.replace("  </object>", enforcer_part_xml + "  </object>", 1)
    for k, v in [("filament_map_mode", "Manual"), ("filament_maps", "1 2"), ("filament_volume_maps", "0 0")]:
        pat = rf'(<metadata key="{k}" value=")[^"]*'
        if re.search(pat, cfg):
            cfg = re.sub(pat, lambda m: m[1] + v, cfg)
        else:
            marker = '    <metadata key="gcode_file"'
            cfg = cfg.replace(marker, f'    <metadata key="{k}" value="{v}"/>\n' + marker, 1)
    payload["Metadata/model_settings.config"] = cfg.encode()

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
        "filament_start_gcode": [
            "; filament start gcode\nM106 P2 S0 ; ensure aux fan is OFF for flat PLA\n",
            "; filament start gcode\nM106 P2 S0 ; ensure aux fan is OFF for flat PLA\n",
        ],
        **base_overrides,
    })
    payload["Metadata/project_settings.config"] = json.dumps(settings).encode()

    painted = vdir / "native-tuned.3mf"
    sv.write_zip(painted, payload)

    out_name = f"maru60-bottom-left-{name}.gcode.3mf"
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

    da = ebf.deep_audit(gcode_path)
    seams, left_seam_stats = extract_left_seams(gcode_path, x_max_bed=x_bed_max)

    # Check USB-C bridge T1 support moves specifically (Z >= 18.5 mm, Y < 195)
    usb_t1_moves = 0
    usb_t1_ironing = 0
    tool = 0; z = 0.0; feat = ""; cx = cy = None
    for l in gcode_path.read_text().splitlines():
        if l.startswith("; Z_HEIGHT:"): z = float(l.split(":")[1])
        elif l.startswith("; FEATURE:"): feat = l.split(":",1)[1].strip()
        elif m := re.match(r"M620 S(\d+)", l):
            if int(m.group(1)) in (0, 1): tool = int(m.group(1))
        elif l.startswith("G1 ") and " E" in l:
            my = re.search(r"Y([-0-9.]+)", l)
            ny = float(my.group(1)) if my else cy
            if tool == 1 and z >= 18.5 and ny is not None and ny < 195:
                usb_t1_moves += 1
                if feat == "Support ironing":
                    usb_t1_ironing += 1
            cy = ny

    non_zero_p2 = [x for x in da["aux_fan_during_print"] if "S0" not in x[1]]
    sec = float(plate["total_predication"])
    return {
        "variant": name,
        "plate_only": plate_only,
        "bed_bounds_xy": [round(x_bed_min, 2), round(y_bed_min, 2), round(x_bed_max, 2), round(y_bed_max, 2)],
        "time_hm": f"{int(sec // 3600)}h {int((sec % 3600) // 60)}m",
        "time_s": round(sec, 1),
        "blue_pla_g": round(float(plate["filaments"][0]["total_used_g"]), 2),
        "support_pla_g": round(float(plate["filaments"][1]["total_used_g"]), 2),
        "support_pla_main_g": round(float(plate["filaments"][1]["main_used_g"]), 2),
        "warning": plate.get("warning_message", ""),
        "layer_count": da["base_audit"]["layer_count"],
        "tool_switches": da["base_audit"]["tool_switches"],
        "t1_x_min": da["base_audit"]["t1_x_min"],
        "t1_z_range": da["base_audit"]["t1_z_range"],
        "prime_tower_gap_y_mm": da["base_audit"]["prime_tower_gap_y_mm"],
        "l1_t1_model_moves_exact": da["l1_t1_model_moves_exact"],
        "l1_t1_tower_moves_exact": da["l1_t1_tower_moves_exact"],
        "aux_fan_last_before_l1": da["aux_fan_last_before_l1_extrusion"],
        "aux_fan_non_s0_during_print": len(non_zero_p2),
        "support_ironing_moves": da["support_ironing_moves"],
        "usb_bridge_t1_moves": usb_t1_moves,
        "usb_bridge_t1_ironing_moves": usb_t1_ironing,
        "outer_wall_speed_pct": da["outer_wall_speed_pct"],
        "paint_meta": paint_meta,
        "seam_stats": left_seam_stats,
        "file": str((vdir / out_name).relative_to(ROOT)),
    }


def main():
    results = []
    for name, plate_only in [("bl_plate_only", True), ("bl_full_usb_bridge", False)]:
        print(f"=== SLICING {name} ===", flush=True)
        r = run_variant(name, plate_only=plate_only)
        results.append(r)
        print(json.dumps(r, ensure_ascii=False, indent=2), flush=True)
    sv.write_json(OUT / "bottom-left-comparison.json", {"results": results})


if __name__ == "__main__":
    main()
