"""Final B-plan slicing for BottomRight on Bambu Lab X2D dual-nozzle:
- Uniform 0.16 mm layer height (25% finer 47-deg exposed rear bevel + crisp internal fit)
- Arachne + inner-outer-inner + 5 walls + Crosshatch 25% + 45 mm/s uniform outer wall
- Dual-nozzle support: T0 (Blue PLA Matte) base + T1 (Support For PLA GFS02) ironed interface @ 40 mm/s
- Fix #1: Explicit `M106 P2 S0` in filament_start_gcode so X2D start gcode's 40% aux fan is turned OFF before Layer 1
- Fix #2: Surgical `support_blocker` box over the tiny 3.7x3.5 mm Z<0.55 mm front-right corner so L1 T1 on model == 0
- Rear-Right-Only seam enforcer + front/side/split seam blockers + full Scarf Seam on all outer layers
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

OUT = Path(__file__).resolve().parent
EXP = OUT / "experiments"
ROOT = OUT.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(OUT))

import slice_and_validate as sv  # noqa: E402
import experiment_variants as ev  # noqa: E402
import experiment_seam_refined as esr  # noqa: E402

BOT_BUILD = ROOT / "build/6095-trimode/luban32-canot-inserts/no-battery-bay/bottomcase"
INSTALL = Path.home() / ".cache/bambu-studio/2.8.2.61"
REVIEW_PROFILES = ROOT / "rendering/final-6095-luban32-inserts-20261117/slicing-review-20261117/profiles"
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def make_box_object_xml(obj_id: int, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> str:
    """Create a watertight 12-triangle 3MF <object> XML snippet to embed inside object_1.model."""
    verts = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    tris = [
        (0, 2, 1), (0, 3, 2),  # bottom (-Z)
        (4, 5, 6), (4, 6, 7),  # top (+Z)
        (0, 1, 5), (0, 5, 4),  # -Y
        (2, 3, 7), (2, 7, 6),  # +Y
        (0, 4, 7), (0, 7, 3),  # -X
        (1, 2, 6), (1, 6, 5),  # +X
    ]
    v_xml = "\n".join(f'     <vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}"/>' for x, y, z in verts)
    t_xml = "\n".join(f'     <triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in tris)
    return (
        f'  <object id="{obj_id}" p:UUID="00010000-b206-40ff-9872-83e8017abed9" type="model">\n'
        '   <mesh>\n'
        '    <vertices>\n'
        f'{v_xml}\n'
        '    </vertices>\n'
        '    <triangles>\n'
        f'{t_xml}\n'
        '    </triangles>\n'
        '   </mesh>\n'
        '  </object>\n'
    )


def deep_audit(gcode_path: Path) -> dict:
    lines = gcode_path.read_text().splitlines()
    base_audit = ev.audit_gcode(gcode_path)
    seams, seam_stats = esr.extract_outer_seams(gcode_path)

    # Check exact M106 P2 timeline relative to Layer 1 start
    layer1_line = next((i + 1 for i, l in enumerate(lines) if l.startswith("; CHANGE_LAYER")), 0)
    layer_end_line = next((i + 1 for i in range(len(lines) - 1, -1, -1) if l_start(lines[i])), len(lines))
    m106_p2_all = [(i + 1, l.strip()) for i, l in enumerate(lines) if l.startswith("M106 P2")]
    # Last M106 P2 before first extrusion of layer 1, and any M106 P2 during print body
    first_ext_line = next((i + 1 for i, l in enumerate(lines) if i + 1 > layer1_line and l.startswith("G1 ") and " E" in l), layer1_line)
    p2_before_ext = [x for x in m106_p2_all if x[0] < first_ext_line]
    p2_during_print = [x for x in m106_p2_all if first_ext_line <= x[0] < layer_end_line]

    # Exact L1 T1 model vs prime tower tracking via M620 S0/S1
    tool = 0
    z = 0.0
    feat = ""
    cx = cy = None
    l1_t1_model = 0
    l1_t1_tower = 0
    ironing_moves = 0
    cur_f = 0.0
    ow_speed_len: Counter[int] = Counter()
    dz_set = set()
    prev_z = None

    for l in lines:
        if l.startswith("; Z_HEIGHT:"):
            z = float(l.split(":")[1])
            if prev_z is not None and z > prev_z:
                dz_set.add(round(z - prev_z, 2))
            prev_z = z
        elif l.startswith("; FEATURE:"):
            feat = l.split(":", 1)[1].strip()
        elif m := re.match(r"M620 S(\d+)", l):
            val = int(m.group(1))
            if val in (0, 1):
                tool = val
        elif l.startswith("G0 ") or l.startswith("G1 "):
            mf = re.search(r"F([-0-9.]+)", l)
            if mf:
                cur_f = float(mf.group(1)) / 60.0
            mx = re.search(r"X([-0-9.]+)", l)
            my = re.search(r"Y([-0-9.]+)", l)
            me = re.search(r"E([-0-9.]+)", l)
            nx = float(mx.group(1)) if mx else cx
            ny = float(my.group(1)) if my else cy
            if me and float(me.group(1)) > 0:
                if tool == 1 and z <= 0.25 and ny is not None:
                    if ny < 195:
                        l1_t1_model += 1
                    else:
                        l1_t1_tower += 1
                if feat == "Support ironing":
                    ironing_moves += 1
                if feat == "Outer wall" and cx is not None:
                    d = ((nx - cx) ** 2 + (ny - cy) ** 2) ** 0.5
                    ow_speed_len[round(cur_f / 5) * 5] += d
            cx, cy = nx, ny

    tot_ow = sum(ow_speed_len.values()) or 1.0
    ow_speed_pct = {str(k): round(v / tot_ow * 100, 1) for k, v in sorted(ow_speed_len.items())}

    return {
        "base_audit": base_audit,
        "seam_stats": seam_stats,
        "seams": seams,
        "layer_dz_values_mm": sorted(dz_set),
        "aux_fan_last_before_l1_extrusion": p2_before_ext[-1] if p2_before_ext else None,
        "aux_fan_during_print": p2_during_print,
        "aux_fan_all": m106_p2_all,
        "l1_t1_model_moves_exact": l1_t1_model,
        "l1_t1_tower_moves_exact": l1_t1_tower,
        "support_ironing_moves": ironing_moves,
        "outer_wall_speed_pct": ow_speed_pct,
    }


def l_start(s: str) -> bool:
    return s.startswith("; EXECUTABLE_BLOCK_END")


def main():
    name = "final_b_016_perfected"
    vdir = EXP / name
    vdir.mkdir(parents=True, exist_ok=True)
    pdir = vdir / "profiles"
    pdir.mkdir(exist_ok=True)

    shutil.copy2(REVIEW_PROFILES / "machine.json", pdir / "machine.json")
    ev.build_tuned_blue_pla_profile(pdir / "filament-blue-pla.json", prime_vol="20")
    ev.build_tuned_support_profile(pdir / "filament-support-pla.json", prime_vol="20")

    # Fix #1: explicitly shut off X2D aux cooling fan right after machine_start_gcode (Line 657 turns it on at S102)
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

    src = BOT_BUILD / "maru60-hhkb-bottomcase-right.3mf"
    frozen = vdir / "maru60-bottom-right.3mf"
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
        cmd += ["--outputdir", str(vdir), "--export-3mf", out_name, str(inp.resolve())]
        with (vdir / f"{stage}.log").open("w") as log:
            res = subprocess.run(cmd, env=env, cwd=vdir, stdout=log, stderr=subprocess.STDOUT)
        if res.returncode != 0:
            raise RuntimeError(f"{name}/{stage} failed rc={res.returncode}")

    run_cli(frozen, "native.3mf", "native", slice_on=False, load_prof=True)
    supp_mask, seam_codes, paint_meta = esr.compute_refined_masks(frozen)

    # Fix #2: Do NOT paint the 18 long right-end step triangles that reach down to Z=0.00..0.49
    # (which forced 33 moves of weak-adhesion T1 directly onto the Layer-1 PEI bed).
    # Instead, paint ONLY the rear step (Z=3.93..11.71) + deco recess roof (Z=2.30),
    # and enforce the right-end 6-deg step for Z >= 0.65 mm via a native Bambu Studio
    # `support_enforcer` volume box!
    verts_m, faces_m = sv.mesh_arrays(sv.read_zip(frozen)["3D/3dmodel.model"])
    tv_p_zmin = verts_m[faces_m][:, :, 2].min(axis=1)
    supp_mask = supp_mask & (tv_p_zmin >= 1.0)
    paint_meta["support_tris_painted_ge_1mm"] = int(supp_mask.sum())

    payload = sv.read_zip(vdir / "native.3mf")
    models = [n for n in payload if n.startswith("3D/Objects/") and n.endswith(".model")]
    model = models[0]
    flags = iter(zip(supp_mask, seam_codes))

    def paint_tri(m):
        sp, sc = next(flags)
        extra = (b' paint_supports="4"' if sp else b"") + (f' paint_seam="{sc}"'.encode() if sc else b"")
        return m[0][:-2] + extra + b"/>" if extra else m[0]

    payload[model] = re.sub(rb"<triangle\b[^>]*/>", paint_tri, payload[model])

    # Embed a native Bambu Studio `support_enforcer` object (id=3) covering the right-end 6-deg
    # step ONLY for Z >= 0.65 mm (Bed X=[38.0, 44.2], Y=[71.5, 177.2], Z=[0.65, 12.5])
    root_xml = payload["3D/3dmodel.model"].decode()
    m_tr = re.search(r'<item objectid="2"[^>]*transform="1 0 0 0 1 0 0 0 1 ([-0-9.]+) ([-0-9.]+) ([-0-9.]+)"', root_xml)
    assert m_tr, "Could not parse build transform in 3D/3dmodel.model"
    ox, oy, oz = float(m_tr.group(1)), float(m_tr.group(2)), float(m_tr.group(3))

    enforcer_obj_xml = make_box_object_xml(
        obj_id=3,
        x0=38.0 - ox, x1=44.2 - ox,
        y0=71.5 - oy, y1=177.2 - oy,
        z0=0.65 - oz, z1=12.5 - oz,
    )
    obj1_xml = payload[model].decode()
    assert "</resources>" in obj1_xml
    payload[model] = obj1_xml.replace("</resources>", enforcer_obj_xml + " </resources>", 1).encode()

    # Register component in 3D/3dmodel.model referencing the same /3D/Objects/object_1.model
    comp_line = (
        f'    <component p:path="/{model}" objectid="3" '
        f'p:UUID="00010000-b206-40ff-9872-83e8017abed9" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>\n'
    )
    root_xml = root_xml.replace("   </components>", comp_line + "   </components>", 1)
    payload["3D/3dmodel.model"] = root_xml.encode()

    # Register support_enforcer part in Metadata/model_settings.config
    cfg = payload["Metadata/model_settings.config"].decode()
    enforcer_part_xml = (
        '    <part id="3" subtype="support_enforcer" uuid="e6af7096-ea65-4072-b81b-030c2bee6cc9">\n'
        '      <metadata key="name" value="Right-Step-Enforcer-Zge0p65"/>\n'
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

    out_name = "maru60-bottom-right-final-b-016.gcode.3mf"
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

    da = deep_audit(gcode_path)
    sec = float(plate["total_predication"])

    # Also copy final file to top of folder for clean access
    final_copy = OUT / out_name
    shutil.copy2(vdir / out_name, final_copy)

    # Render seam comparison vs V6 baseline
    v6_seams, v6_stats = esr.extract_outer_seams(EXP / "v6_hybrid_020_012_crosshatch5/plate_1.gcode")
    out_png = vdir / "final-b-016-seam-map.png"
    esr.plot_comparison(v6_seams, v6_stats, da["seams"], da["seam_stats"], out_png)

    summary = {
        "variant": name,
        "time_hm": f"{int(sec // 3600)}h {int((sec % 3600) // 60)}m",
        "time_s": round(sec, 1),
        "blue_pla_g": round(float(plate["filaments"][0]["total_used_g"]), 2),
        "support_pla_g": round(float(plate["filaments"][1]["total_used_g"]), 2),
        "support_pla_main_g": round(float(plate["filaments"][1]["main_used_g"]), 2),
        "warning": plate.get("warning_message", ""),
        "paint_meta": paint_meta,
        "deep_audit": {k: v for k, v in da.items() if k != "seams"},
        "file": str(final_copy.relative_to(ROOT)),
    }
    sv.write_json(vdir / "final-b-016-validation.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
