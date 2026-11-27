"""Test refined Z-seam painting (Rear-Right only, base+tray) + Scarf Seam on top of V6."""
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

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import trimesh

OUT = Path(__file__).resolve().parent
EXP = OUT / "experiments"
ROOT = OUT.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(OUT))

import slice_and_validate as sv  # noqa: E402
import experiment_variants as ev  # noqa: E402

BOT_BUILD = ROOT / "build/6095-trimode/luban32-canot-inserts/no-battery-bay/bottomcase"
INSTALL = Path.home() / ".cache/bambu-studio/2.8.2.61"
REVIEW_PROFILES = ROOT / "rendering/final-6095-luban32-inserts-20261117/slicing-review-20261117/profiles"
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def compute_refined_masks(src_3mf: Path) -> tuple[np.ndarray, np.ndarray, dict]:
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
    tv_w = restored.vertices[faces]  # (N, 3, 3)

    # Support mask (identical to V6)
    down = (p_n[:, 2] < -0.707) & (p_c[:, 2] > 0.1)
    x0, y0, x1, y1 = report["tray_and_base"]["base_outline_world"]
    outside_base = (w_c[:, 0] < x0) | (w_c[:, 0] > x1) | (w_c[:, 1] < y0) | (w_c[:, 1] > y1)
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

    # Refined Z-seam masks:
    # 1. Blockers ("8"):
    #    - Split mating faces (keep dovetail/butt joint clean)
    #    - Entire front face & front-right corner (faces the user directly)
    #    - Mid right-end outer side wall & mid right-end base side wall
    #    - Rear 47-deg bevel & rear tray flat wall away from rear-right corner
    seam_codes = np.full(len(faces), "", dtype="<U1")

    near_back_leg = (np.abs(w_c[:, 0] - (-53.75)) < 7.5) & (w_c[:, 1] > 114.0)
    near_cross_leg = (np.abs(w_c[:, 1] - 120.0) < 7.5) & (w_c[:, 0] > -62.0) & (w_c[:, 0] < 60.0)
    near_front_leg = (np.abs(w_c[:, 0] - 52.73) < 7.5) & (w_c[:, 1] < 126.0)
    split_blocker = near_back_leg | near_cross_leg | near_front_leg

    # Front face + front-right corner (facing user)
    front_blocker = (w_c[:, 1] < 92.0) & (w_n[:, 1] < -0.1)
    front_right_corner_blocker = (w_c[:, 0] < -138.0) & (w_c[:, 1] < 92.0)

    # Mid right-end side wall (both tray X=-146 and base X=-141.55) away from rear corner
    mid_right_blocker = (
        (w_c[:, 0] < -139.0)
        & (w_c[:, 1] > 86.0) & (w_c[:, 1] < 170.0)
        & (w_n[:, 0] < -0.5)
    )

    # Exposed rear face away from rear-right corner
    rear_mid_blocker = (w_c[:, 0] > -136.0) & (w_c[:, 1] > 170.0) & (w_n[:, 1] > 0.3)

    blocker_mask = (
        split_blocker
        | front_blocker
        | front_right_corner_blocker
        | mid_right_blocker
        | rear_mid_blocker
    )
    seam_codes[blocker_mask] = "8"

    # 2. Enforcers ("4") — Rear-Right corner ONLY, covering BOTH tray (Z=12..22.4) AND base plinth (Z=0..12):
    #    - Rear-Right tray corner fillet (X_w < -142.5, Y_w > 190.5)
    #    - Rear-Right base corner fillet + rear-right bevel corner (X_w < -137.0, Y_w > 170.0, facing -X and/or +Y)
    is_side_or_bevel = np.abs(p_n[:, 2]) < 0.85
    enforcer_rear_tray = (
        is_side_or_bevel
        & (w_c[:, 0] < -142.5) & (w_c[:, 1] > 190.5)
        & ((w_n[:, 0] < -0.15) | (w_n[:, 1] > 0.15))
    )
    enforcer_rear_base = (
        is_side_or_bevel
        & (tv_w[:, :, 0].min(axis=1) < -139.5)
        & (w_c[:, 0] < -137.5)
        & (w_c[:, 1] > 172.0)
        & ((w_n[:, 0] < -0.15) | (w_n[:, 1] > 0.15))
    )
    enforcer_mask = enforcer_rear_tray | enforcer_rear_base
    seam_codes[enforcer_mask] = "4"

    meta = {
        "support_tris": int(support_mask.sum()),
        "step_area_mm2": round(float(original.area_faces[step_mask].sum()), 1),
        "deco_area_mm2": round(float(original.area_faces[deco_mask].sum()), 1),
        "seam_blocker_tris": int((seam_codes == "8").sum()),
        "seam_enforcer_tris": int((seam_codes == "4").sum()),
        "enforcer_rear_tray_tris": int(enforcer_rear_tray.sum()),
        "enforcer_rear_base_tris": int(enforcer_rear_base.sum()),
    }
    return support_mask, seam_codes, meta


def extract_outer_seams(gcode_path: Path) -> tuple[list[tuple[float, float, float]], dict]:
    """Return list of (Z, X, Y) start points for Outer wall loops and scarf Z-ramp stats."""
    text = gcode_path.read_text()
    z_layer = 0.0
    in_outer = False
    first_ext = False
    cx = cy = cz = None
    seams: list[tuple[float, float, float]] = []
    scarf_z_moves = 0
    scarf_layers = set()

    for line in text.splitlines():
        if line.startswith("; Z_HEIGHT:"):
            z_layer = float(line.split(":")[1])
        elif line.startswith("; FEATURE:"):
            feat = line.split(":", 1)[1].strip()
            in_outer = (feat == "Outer wall")
            first_ext = True
        elif line.startswith("G0 ") or line.startswith("G1 "):
            mx = re.search(r"X([-0-9.]+)", line)
            my = re.search(r"Y([-0-9.]+)", line)
            mz = re.search(r"Z([-0-9.]+)", line)
            me = re.search(r"E([-0-9.]+)", line)
            nx = float(mx.group(1)) if mx else cx
            ny = float(my.group(1)) if my else cy
            nz = float(mz.group(1)) if mz else cz
            if in_outer and me and float(me.group(1)) > 0:
                if first_ext and cx is not None:
                    seams.append((z_layer, cx, cy))
                    first_ext = False
                if mz and cz is not None and 1e-4 < abs(nz - cz) < 0.25:
                    scarf_z_moves += 1
                    scarf_layers.add(round(z_layer, 2))
            elif in_outer and line.startswith("G0 ") and (mx or my):
                # Only a genuine G0 travel jump starts a new outer-wall loop
                # (ignore G1 wipe/retract micro-moves at the end of a scarf seam)
                if cx is not None and ((nx - cx) ** 2 + (ny - cy) ** 2) > 0.25:
                    first_ext = True
            cx, cy, cz = nx, ny, nz

    # Classify seams accurately into EXPOSED outer perimeter vs INTERNAL cavity/holes:
    # Tray outer bounds: X=[38.86, 237.64], Y=[72.06, 183.94]
    # Exposed rear outer wall is Y <= 73.5; exposed front outer wall is Y >= 182.5;
    # exposed right-end wall/step is X < 50.
    buckets = {
        "rear_right_corner": 0,   # X < 52, Y <= 95 (tray + base rear-right, hidden rear)
        "front_right_corner": 0,  # X < 55, Y >= 163 (tray + base front-right, faces user)
        "mid_right_side": 0,      # X < 50, 95 < Y < 163 (right-end base step face)
        "rear_wall_exposed": 0,   # X >= 52, Y <= 73.5 (true outer rear bevel)
        "front_wall_exposed": 0,  # X >= 55, Y >= 182.5 (true outer front face)
        "internal_and_holes": 0,  # inside PCB cavity, gasket/catch pockets, screw/bumpon holes
    }
    for z, x, y in seams:
        if x < 52.0 and y <= 95.0:
            buckets["rear_right_corner"] += 1
        elif x < 55.0 and y >= 163.0:
            buckets["front_right_corner"] += 1
        elif x < 50.0 and 95.0 < y < 163.0:
            buckets["mid_right_side"] += 1
        elif x >= 52.0 and y <= 73.5:
            buckets["rear_wall_exposed"] += 1
        elif x >= 55.0 and y >= 182.5:
            buckets["front_wall_exposed"] += 1
        else:
            buckets["internal_and_holes"] += 1

    scarf_layers_sorted = sorted(scarf_layers)
    stats = {
        "total_outer_loops": len(seams),
        "buckets": buckets,
        "scarf_z_ramp_moves": scarf_z_moves,
        "scarf_active_layers": len(scarf_layers_sorted),
        "scarf_z_range": [scarf_layers_sorted[0], scarf_layers_sorted[-1]] if scarf_layers_sorted else [],
        "scarf_upper_layers_ge_12p2": sum(1 for v in scarf_layers_sorted if v >= 12.2),
    }
    return seams, stats


def run_refined(name: str, extra_proc: dict) -> dict:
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
        "sparse_infill_pattern": "crosshatch",
        "sparse_infill_density": "25%",
        "wall_loops": "5",
        "enable_support_ironing": "1",
        **extra_proc,
    }
    proc = json.loads((REVIEW_PROFILES / "process-bottom-right.json").read_text())
    proc.update(base_overrides)
    sv.write_json(pdir / "process.json", proc)

    src = BOT_BUILD / "maru60-hhkb-bottomcase-right.3mf"
    frozen = vdir / "maru60-bottom-right.3mf"
    src_payload = sv.read_zip(src)
    xml = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<objects>\n'
        ' <object id="1">\n'
        '  <range min_z="12.2" max_z="22.4">\n'
        '   <option opt_key="extruder">0</option>\n'
        '   <option opt_key="layer_height">0.12</option>\n'
        '  </range>\n'
        ' </object>\n'
        '</objects>\n'
    )
    src_payload["Metadata/layer_config_ranges.xml"] = xml.encode()
    sv.write_zip(frozen, src_payload)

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
        cmd += ["--outputdir", str(vdir), "--export-3mf", out_name, str(inp.resolve())]
        with (vdir / f"{stage}.log").open("w") as log:
            res = subprocess.run(cmd, env=env, cwd=vdir, stdout=log, stderr=subprocess.STDOUT)
        if res.returncode != 0:
            raise RuntimeError(f"{name}/{stage} failed rc={res.returncode}")

    run_cli(frozen, "native.3mf", "native", slice_on=False, load_prof=True)
    supp_mask, seam_codes, paint_meta = compute_refined_masks(frozen)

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
    seams, seam_stats = extract_outer_seams(gcode_path)
    sec = float(plate["total_predication"])
    return {
        "variant": name,
        "time_hm": f"{int(sec//3600)}h {int((sec%3600)//60)}m",
        "time_s": round(sec, 1),
        "blue_pla_g": round(float(plate["filaments"][0]["total_used_g"]), 2),
        "support_pla_g": round(float(plate["filaments"][1]["total_used_g"]), 2),
        "support_pla_main_g": round(float(plate["filaments"][1]["main_used_g"]), 2),
        "warning": plate.get("warning_message", ""),
        "paint_meta": paint_meta,
        "audit": audit,
        "seam_stats": seam_stats,
        "seams": seams,
        "file": str((vdir / out_name).relative_to(ROOT)),
    }


def plot_comparison(v6_seams, v6_stats, new_seams, new_stats, out_png: Path):
    fig, axes = plt.subplots(1, 2, figsize=(14, 5.8), dpi=160, facecolor="#0f1419")
    panels = [
        (axes[0], v6_seams, v6_stats, "Before: V6 (Rear+Front Enforcer, No Scarf)"),
        (axes[1], new_seams, new_stats, "After: V6 Seam-Refined (Rear-Only + Scarf Seam)"),
    ]
    for ax, seams, stats, title in panels:
        ax.set_facecolor("#161c24")
        xs = np.array([s[1] for s in seams])
        ys = np.array([s[2] for s in seams])
        zs = np.array([s[0] for s in seams])

        # Draw model footprint outline
        ax.plot([38.86, 237.64, 237.64, 38.86, 38.86], [72.06, 72.06, 183.94, 183.94, 72.06],
                color="#475569", lw=1.2, ls="--", label="Tray bounds")
        ax.plot([43.36, 237.64, 237.64, 43.36, 43.36], [78.27, 78.27, 179.44, 179.44, 78.27],
                color="#334155", lw=0.9, ls=":", label="Base bounds")

        sc = ax.scatter(xs, ys, c=zs, cmap="plasma", s=26, alpha=0.9, edgecolors="#0f1419", linewidths=0.4)
        ax.set_title(title, color="#f1f5f9", fontsize=11, fontweight="bold", pad=10)
        ax.set_xlabel("Bed X (mm)  [Left = Right-End of Keyboard, Right = Center Split]", color="#cbd5e1", fontsize=9)
        ax.set_ylabel("Bed Y (mm)  [Bottom = Rear, Top = Front (User)]", color="#cbd5e1", fontsize=9)
        ax.set_xlim(26, 248)
        ax.set_ylim(58, 200)
        ax.set_aspect("equal")
        ax.tick_params(colors="#94a3b8", labelsize=8)
        for sp in ax.spines.values():
            sp.set_color("#334155")

        # Annotate corners cleanly inside bounds
        ax.text(39, 68.5, "Rear-Right (Hidden)", color="#38bdf8", fontsize=8.5, ha="left", va="top", fontweight="bold")
        ax.text(39, 187.5, "Front-Right (User side)", color="#f87171", fontsize=8.5, ha="left", va="bottom", fontweight="bold")
        ax.text(155, 187.5, "FRONT", color="#94a3b8", fontsize=8.5, ha="center", va="bottom")
        ax.text(155, 68.5, "REAR (47° bevel)", color="#94a3b8", fontsize=8.5, ha="center", va="top")

        b = stats["buckets"]
        box = (
            f"Rear-Right corner: {b['rear_right_corner']}\n"
            f"Front-Right corner: {b['front_right_corner']}\n"
            f"Mid right side/step: {b['mid_right_side']}\n"
            f"Outer rear/front wall: {b['rear_wall_exposed']}/{b['front_wall_exposed']}\n"
            f"Internal cavity/holes: {b['internal_and_holes']}\n"
            f"Scarf Z-ramp: {stats['scarf_z_ramp_moves']} moves ({stats['scarf_active_layers']} layers)"
        )
        ax.text(
            0.98, 0.03, box, transform=ax.transAxes,
            fontsize=8, color="#e2e8f0", va="bottom", ha="right", family="monospace",
            bbox=dict(boxstyle="round,pad=0.45", facecolor="#0f1419", edgecolor="#475569", alpha=0.92),
        )

    cbar = fig.colorbar(sc, ax=axes, fraction=0.022, pad=0.02)
    cbar.set_label("Layer Z Height (mm)", color="#cbd5e1", fontsize=9)
    cbar.ax.tick_params(colors="#94a3b8", labelsize=8)
    fig.savefig(out_png, dpi=160, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)


def main():
    v6_gcode = EXP / "v6_hybrid_020_012_crosshatch5/plate_1.gcode"
    v6_seams, v6_stats = extract_outer_seams(v6_gcode)
    print("=== V6 BASELINE SEAM STATS ===")
    print(json.dumps(v6_stats, indent=2))

    scarf_proc = {
        "override_filament_scarf_seam_setting": "1",
        "seam_slope_type": "external",
        "seam_slope_conditional": "0",
        "seam_slope_start_height": "10%",
        "seam_slope_min_length": "10",
        "seam_slope_steps": "10",
        "seam_slope_gap": "0",
        "seam_gap": "10%",
    }
    res = run_refined("v6_seam_refined", scarf_proc)
    out_png = EXP / "v6_seam_refined/v6-seam-before-after.png"
    plot_comparison(v6_seams, v6_stats, res["seams"], res["seam_stats"], out_png)

    res_save = {k: v for k, v in res.items() if k != "seams"}
    res_save["v6_seam_stats"] = v6_stats
    sv.write_json(EXP / "v6_seam_refined/seam-comparison.json", res_save)
    print("\n=== V6_SEAM_REFINED RESULT ===")
    print(json.dumps(res_save, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
