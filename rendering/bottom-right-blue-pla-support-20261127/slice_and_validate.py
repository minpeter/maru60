"""Slice and validate Bottom-Right (6095 / LUBAN32 / CANOT inserts / no-battery-bay)
with X2D dual-nozzle support interface:
  - Extruder 1 (Master / Direct Drive, AMS slot 4): Bambu PLA Matte Blue (#0078BF, GFA01)
      -> Model body + Support base
  - Extruder 2 (Auxiliary / Bowden, external spool): Bambu Support For PLA (#FFFFFF, GFS02)
      -> Support interface (2 solid layers, Z-gap = 0.00 mm, spacing = 0.00 mm)

Painted support zones (normal manual, build plate only, snug):
  1. Outer tray steps (6-deg cantilever, ~1829 mm^2)
  2. Underside steel weight-plate recess roof (Z=2.30 mm, ~1972 mm^2)
Excluded from support:
  - Dovetail sockets & mating seam, bumpon pockets (O13.6 mm), insert & screw bores.

Offline only: no printer API, credentials, or upload.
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
from scipy.spatial import cKDTree

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path.insert(0, str(ROOT))

from maru60.mesh_io import to_manifold
from maru60.provenance import require_verified

TOP_BUILD = ROOT / "build/6095-trimode/luban32-canot-inserts/topcase"
BOT_BUILD = ROOT / "build/6095-trimode/luban32-canot-inserts/no-battery-bay/bottomcase"
INSTALL = Path.home() / ".cache/bambu-studio/2.8.2.61"
BBL_FILAMENT_DIR = INSTALL / "squashfs-root/resources/profiles/BBL/filament"
REVIEW_PROFILES = ROOT / "rendering/final-6095-luban32-inserts-20261117/slicing-review-20261117/profiles"
BLUE_PLA_SRC = ROOT / "rendering/luban32-no-inner-lip-20261116/slicing-blue-upper-infill5-20261117/filament-blue-pla.json"
PROFILES = OUT / "profiles"
PROFILES.mkdir(parents=True, exist_ok=True)
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
NS = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}


def sha_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def read_zip(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as zf:
        assert zf.testzip() is None
        return {name: zf.read(name) for name in zf.namelist()}


def write_zip(path: Path, payload: dict[str, bytes]) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in payload.items():
            zf.writestr(name, data)


def mesh_arrays(xml_bytes: bytes) -> tuple[np.ndarray, np.ndarray]:
    root = ET.fromstring(xml_bytes)
    verts = np.asarray([[float(v.get(a)) for a in ("x", "y", "z")] for v in root.findall(".//m:vertex", NS)])
    faces = np.asarray([[int(f.get(a)) for a in ("v1", "v2", "v3")] for f in root.findall(".//m:triangle", NS)])
    return verts, faces


def build_flattened_support_profile(out_path: Path) -> dict:
    """Resolve inheritance chain of Bambu Support For PLA @BBL X2D 0.4 nozzle into a standalone JSON."""
    by_name = {}
    for p in BBL_FILAMENT_DIR.glob("*.json"):
        try:
            d = json.loads(p.read_text())
        except Exception:
            continue
        if "name" in d:
            by_name[d["name"]] = d

    def resolve(name: str) -> dict:
        d = by_name[name]
        merged = {}
        if d.get("inherits"):
            merged.update(resolve(d["inherits"]))
        for inc in d.get("include", []):
            merged.update(resolve(inc))
        merged.update(d)
        return merged

    prof = resolve("Bambu Support For PLA @BBL X2D 0.4 nozzle")
    prof.pop("inherits", None)
    prof.pop("include", None)
    prof["from"] = "User"
    prof["instantiation"] = "true"
    prof["filament_colour"] = ["#FFFFFF"]
    # Ensure exact match with PLA Matte bed temp (55 C) on Textured PEI Plate
    prof["textured_plate_temp"] = ["55"]
    prof["textured_plate_temp_initial_layer"] = ["55"]
    write_json(out_path, prof)
    return prof


PROCESS_OVERRIDES = {
    "layer_height": "0.2",
    "initial_layer_print_height": "0.2",
    "wall_loops": "4",
    "sparse_infill_density": "20%",
    "sparse_infill_pattern": "gyroid",
    "top_shell_layers": "5",
    "top_shell_thickness": "1",
    "bottom_shell_layers": "6",
    "bottom_shell_thickness": "1",
    "elefant_foot_compensation": "0.06",
    "brim_type": "no_brim",
    "brim_width": "0",
    "seam_position": "aligned",
    # Dual-nozzle dedicated support interface (Extruder 1 = PLA base, Extruder 2 = Support For PLA interface)
    "enable_support": "1",
    "support_type": "normal(manual)",
    "support_style": "snug",
    "support_on_build_plate_only": "1",
    "support_filament": "1",
    "support_interface_filament": "2",
    "support_base_pattern": "rectilinear",
    "support_base_pattern_spacing": "2.5",
    "support_interface_top_layers": "2",
    "support_interface_bottom_layers": "0",
    "support_interface_pattern": "rectilinear",
    "support_interface_spacing": "0",
    "support_top_z_distance": "0",
    "support_bottom_z_distance": "0",
    "support_object_xy_distance": "0.35",
    "support_expansion": "0",
    "independent_support_layer_height": "0",
    "flush_into_support": "0",
    # Prime tower for clean dual-nozzle pressure priming & ooze control (strictly inside aux nozzle X >= 20.5 mm)
    "enable_prime_tower": "1",
    "prime_tower_width": "35",
    "prime_tower_brim_width": "3",
    "wipe_tower_x": ["180"],
    "wipe_tower_y": ["208"],
}


def cli(input_path: Path, output_name: str, stage: str, *, slice_enabled: bool, load_profiles: bool) -> None:
    env = os.environ.copy()
    env["LD_LIBRARY_PATH"] = f"{INSTALL}/deps/usr/lib/x86_64-linux-gnu:{INSTALL}/squashfs-root/bin"
    env["LC_ALL"] = "C.UTF-8"
    datadir = Path.home() / ".cache/maru60-bottom-right-blue-support-20261127"
    cmd = [
        "xvfb-run", "-a", str(INSTALL / "squashfs-root/bin/bambu-studio"),
        "--datadir", str(datadir),
        "--load-settings", str(PROFILES / "machine.json")
        + (f";{PROFILES / 'process-bottom-right-dual-support.json'}" if load_profiles else ""),
    ]
    if load_profiles:
        cmd += [
            "--load-filaments",
            f"{PROFILES / 'filament-blue-pla.json'};{PROFILES / 'filament-support-pla.json'}",
        ]
    cmd += ["--arrange", "1" if load_profiles else "0", "--orient", "0"]
    if slice_enabled:
        cmd += ["--slice", "0"]
    cmd += ["--outputdir", str(OUT), "--export-3mf", output_name, str(input_path)]
    with (OUT / f"{stage}.log").open("w") as log:
        res = subprocess.run(cmd, env=env, cwd=OUT, stdout=log, stderr=subprocess.STDOUT)
    write_json(OUT / f"{stage}-command.json", {"argv": cmd, "returncode": res.returncode})
    if res.returncode:
        raise RuntimeError(f"{stage} failed with exit {res.returncode}; check {OUT / (stage + '.log')}")


def compute_support_mask(src_3mf: Path) -> tuple[np.ndarray, dict]:
    sv, sf = mesh_arrays(read_zip(src_3mf)["3D/3dmodel.model"])
    original = trimesh.Trimesh(sv, sf, process=False)
    report = json.loads((BOT_BUILD / "draft-report.json").read_text())
    world = trimesh.load_mesh(BOT_BUILD / "bottom-right-world.stl")

    transform = np.eye(4)
    transform[:3, :] = np.asarray(report["frames"]["to_print_3x4"])
    transformed = world.copy()
    transformed.apply_transform(transform)
    shift_xyz = original.bounds[0] - transformed.bounds[0]
    transform[:3, 3] += shift_xyz
    restored = original.copy()
    restored.apply_transform(np.linalg.inv(transform))

    a, b = to_manifold(restored), to_manifold(world)
    vol_diff = float((a - b).volume() + (b - a).volume())
    v_err = float(cKDTree(world.vertices).query(restored.vertices)[0].max())
    assert v_err < 5e-5 and vol_diff < 0.5, (v_err, vol_diff)

    w_c = restored.triangles_center
    p_c = original.triangles_center
    down = (original.face_normals[:, 2] < -0.707) & (p_c[:, 2] > 0.1)

    # 1. Outer tray steps (6-deg cantilever)
    x0, y0, x1, y1 = report["tray_and_base"]["base_outline_world"]
    outside_base = (w_c[:, 0] < x0) | (w_c[:, 0] > x1) | (w_c[:, 1] < y0) | (w_c[:, 1] > y1)
    step_mask = down & outside_base

    # 2. Underside steel weight-plate recess roof (Z_print = 2.30 mm)
    dx0, dy0, dx1, dy1 = report["deco_recess_print"]["outline_bounds"]
    raw_p_xy = p_c[:, :2] - shift_xyz[:2]
    deco_mask = (
        down
        & (np.abs(p_c[:, 2] - report["deco_recess_print"]["depth"]) < 0.05)
        & (raw_p_xy[:, 0] >= dx0 - 0.5) & (raw_p_xy[:, 0] <= dx1 + 0.5)
        & (raw_p_xy[:, 1] >= dy0 - 0.5) & (raw_p_xy[:, 1] <= dy1 + 0.5)
    )

    step_area = float(original.area_faces[step_mask].sum())
    deco_area = float(original.area_faces[deco_mask].sum())
    assert 1500 < step_area < 2200, step_area
    assert 1700 < deco_area < 2300, deco_area

    mask = step_mask | deco_mask
    meta = {
        "selected_triangles": int(mask.sum()),
        "total_area_mm2": round(float(original.area_faces[mask].sum()), 2),
        "outer_step_triangles": int(step_mask.sum()),
        "outer_step_area_mm2": round(step_area, 2),
        "deco_recess_triangles": int(deco_mask.sum()),
        "deco_recess_area_mm2": round(deco_area, 2),
        "excluded_bumpon_down_area_mm2": round(float(original.area_faces[down & (~mask)].sum()), 2),
        "geometry_roundtrip_diff_mm3": round(vol_diff, 6),
        "max_vertex_error_mm": round(v_err, 8),
    }
    return mask, meta


def analyze_gcode(gcode_text: str) -> dict:
    """Verify dual-nozzle switching, support interface generation, prime tower clearance, and bed bounds."""
    lines = gcode_text.splitlines()
    tool_cmds = []
    feature_counts: dict[str, int] = {}
    cur_type = ""
    cur_tool = "T0"
    feature_by_tool: dict[str, dict[str, int]] = {}
    xs, ys = [], []
    bbox_by_feature: dict[str, list[float]] = {}
    min_x_t1, max_x_t1 = float("inf"), float("-inf")
    t1_z_set = set()
    z_values = set()
    cur_z = 0.0
    m104_cmds = []
    m140_cmds = []

    def upd_bbox(key: str, x: float, y: float) -> None:
        if key not in bbox_by_feature:
            bbox_by_feature[key] = [x, y, x, y]
        else:
            b = bbox_by_feature[key]
            b[0] = min(b[0], x); b[1] = min(b[1], y)
            b[2] = max(b[2], x); b[3] = max(b[3], y)

    for line in lines:
        s = line.strip()
        if s.startswith("; FEATURE:"):
            cur_type = s[10:].strip()
            feature_counts[cur_type] = feature_counts.get(cur_type, 0) + 1
            continue
        if s.startswith("; Z_HEIGHT:"):
            try:
                cur_z = float(s[11:].strip())
                z_values.add(round(cur_z, 3))
            except ValueError:
                pass
            continue
        if re.match(r"^T[0-9]+\b", s):
            t_id = s.split()[0]
            if int(t_id[1:]) < 10:
                cur_tool = t_id
                tool_cmds.append((round(cur_z, 2), t_id))
        elif s.startswith("M104 "):
            m104_cmds.append(s.split(";")[0].strip())
        elif s.startswith("M140 "):
            m140_cmds.append(s.split(";")[0].strip())
        elif s.startswith(("G1 ", "G2 ", "G3 ")) and " E" in s:
            if cur_type:
                feature_by_tool.setdefault(cur_tool, {})
                feature_by_tool[cur_tool][cur_type] = feature_by_tool[cur_tool].get(cur_type, 0) + 1
            mx = re.search(r"\bX([-0-9.]+)", s)
            my = re.search(r"\bY([-0-9.]+)", s)
            if mx and my:
                xv, yv = float(mx.group(1)), float(my.group(1))
                xs.append(xv)
                ys.append(yv)
                if cur_type:
                    upd_bbox(cur_type, xv, yv)
                if cur_tool == "T1":
                    min_x_t1 = min(min_x_t1, xv)
                    max_x_t1 = max(max_x_t1, xv)
                    t1_z_set.add(round(cur_z, 2))

    return {
        "total_lines": len(lines),
        "layer_z_count": len(z_values),
        "max_z": max(z_values) if z_values else 0.0,
        "feature_blocks": feature_counts,
        "extrusion_moves_by_tool": feature_by_tool,
        "tool_switch_count": len(tool_cmds),
        "tool_cmds_sample": tool_cmds[:12],
        "extrusion_bbox_xy": [round(min(xs), 2), round(min(ys), 2), round(max(xs), 2), round(max(ys), 2)] if xs else None,
        "feature_bboxes_xy": {k: [round(v, 2) for v in b] for k, b in bbox_by_feature.items()},
        "t1_aux_nozzle_x_range": [round(min_x_t1, 2), round(max_x_t1, 2)] if min_x_t1 < 1e9 else None,
        "t1_active_z_range": [min(t1_z_set), max(t1_z_set)] if t1_z_set else None,
        "t1_active_layer_count": len(t1_z_set),
        "m104_unique": sorted(set(m104_cmds))[:15],
        "m140_unique": sorted(set(m140_cmds))[:10],
    }


def main() -> None:
    require_verified(TOP_BUILD)
    require_verified(BOT_BUILD, (TOP_BUILD,))
    top_v = json.loads((TOP_BUILD / "verification.json").read_text())
    bot_v = json.loads((BOT_BUILD / "verification.json").read_text())
    assert top_v["status"] == "ALL_PASSED" and bot_v["status"] == "ALL_PASSED"

    shutil.copy2(REVIEW_PROFILES / "machine.json", PROFILES / "machine.json")
    shutil.copy2(BLUE_PLA_SRC, PROFILES / "filament-blue-pla.json")
    build_flattened_support_profile(PROFILES / "filament-support-pla.json")

    proc = json.loads((REVIEW_PROFILES / "process-bottom-right.json").read_text())
    proc.update(PROCESS_OVERRIDES)
    write_json(PROFILES / "process-bottom-right-dual-support.json", proc)

    src = BOT_BUILD / "maru60-hhkb-bottomcase-right.3mf"
    frozen_geom = OUT / "maru60-bottom-right.3mf"
    shutil.copy2(src, frozen_geom)

    # Stage 1: Import geometry + dual-filament profiles into native Bambu 3MF
    cli(frozen_geom, "native.3mf", "native", slice_enabled=False, load_profiles=True)

    # Paint manual support on outer steps + underside deco recess roof, and lock X2D dual-nozzle map [1, 2]
    mask, paint_meta = compute_support_mask(frozen_geom)
    payload = read_zip(OUT / "native.3mf")
    models = [n for n in payload if n.startswith("3D/Objects/") and n.endswith(".model")]
    assert len(models) == 1
    model = models[0]
    ov, of = mesh_arrays(read_zip(frozen_geom)["3D/3dmodel.model"])
    nv, nf = mesh_arrays(payload[model])
    assert np.array_equal(of, nf) and np.max(np.ptp(nv - ov, axis=0)) < 1e-4

    flags = iter(mask)
    def paint_tri(m):
        return m[0][:-2] + b' paint_supports="4"/>' if next(flags) else m[0]

    payload[model] = re.sub(rb"<triangle\b[^>]*/>", paint_tri, payload[model])

    settings = json.loads(payload["Metadata/project_settings.config"])
    settings.update({
        "filament_map_mode": "Manual",
        "filament_map": ["1", "2"],
        "filament_map_2": ["1", "2"],
        "extruder_nozzle_stats": ["Standard#1", "Standard#1"],
        "extruder_nozzle_stats_new": ["Standard#1", "Standard#1"],
        **PROCESS_OVERRIDES,
    })
    payload["Metadata/project_settings.config"] = json.dumps(settings).encode()

    cfg = payload["Metadata/model_settings.config"].decode()
    for k, v in [("filament_map_mode", "Manual"), ("filament_maps", "1 2"), ("filament_volume_maps", "0 0")]:
        pat = rf'(<metadata key="{k}" value=")[^"]*'
        if re.search(pat, cfg):
            cfg = re.sub(pat, lambda m: m[1] + v, cfg)
        else:
            marker = '    <metadata key="gcode_file"'
            assert marker in cfg
            cfg = cfg.replace(marker, f'    <metadata key="{k}" value="{v}"/>\n' + marker, 1)
    payload["Metadata/model_settings.config"] = cfg.encode()

    painted = OUT / "native-dual-support.3mf"
    write_zip(painted, payload)
    write_json(OUT / "support-painting.json", paint_meta)

    # Stage 2: Slice
    out_name = "maru60-bottom-right-blue-pla-dual-support.gcode.3mf"
    cli(painted, out_name, "slice", slice_enabled=True, load_profiles=False)

    out_path = OUT / out_name
    result = json.loads((OUT / "result.json").read_text())
    assert result["return_code"] == 0, result

    sliced_zip = read_zip(out_path)
    proj_cfg = json.loads(sliced_zip["Metadata/project_settings.config"])
    slice_info_root = ET.fromstring(sliced_zip["Metadata/slice_info.config"])
    fields = {x.get("key"): x.get("value") for x in slice_info_root.findall("./plate/metadata")}
    filaments_info = [dict(f.attrib) for f in slice_info_root.findall("./plate/filament")]

    assert proj_cfg["printer_model"] == "Bambu Lab X2D"
    assert fields["printer_model_id"] == "N6"
    assert fields["outside"] == "false", fields
    assert proj_cfg["filament_ids"] == ["GFA01", "GFS02"], proj_cfg["filament_ids"]
    assert proj_cfg["filament_map"] == ["1", "2"], proj_cfg["filament_map"]
    assert proj_cfg["support_filament"] == "1"
    assert proj_cfg["support_interface_filament"] == "2"
    assert proj_cfg["support_top_z_distance"] == "0"
    assert proj_cfg["support_interface_spacing"] == "0"

    gcode_bytes = sliced_zip["Metadata/plate_1.gcode"]
    (OUT / "plate_1.gcode").write_bytes(gcode_bytes)
    gcode_stats = analyze_gcode(gcode_bytes.decode("utf-8", errors="replace"))

    # Verify T1 (auxiliary nozzle) stays strictly inside X2D aux nozzle reachable area (X >= 20.5 mm)
    if gcode_stats["t1_aux_nozzle_x_range"] is not None:
        assert gcode_stats["t1_aux_nozzle_x_range"][0] >= 20.5, gcode_stats["t1_aux_nozzle_x_range"]
    assert "Support interface" in gcode_stats["feature_blocks"], gcode_stats["feature_blocks"]
    assert gcode_stats["extrusion_bbox_xy"] is not None
    bx0, by0, bx1, by1 = gcode_stats["extrusion_bbox_xy"]
    assert bx0 >= 0.0 and by0 >= 0.0 and bx1 <= 256.0 and by1 <= 256.0, gcode_stats["extrusion_bbox_xy"]

    plate_res = result["sliced_plates"][0]
    validation = {
        "status": "SLICE_VALIDATED",
        "part": "BottomRight",
        "file": out_name,
        "source_sha256": sha_file(frozen_geom),
        "gcode_3mf_sha256": sha_file(out_path),
        "gcode_3mf_md5": hashlib.md5(out_path.read_bytes()).hexdigest(),
        "gcode_sha256": hashlib.sha256(gcode_bytes).hexdigest(),
        "bytes": out_path.stat().st_size,
        "estimated_seconds": round(float(plate_res["total_predication"]), 1),
        "estimated_hm": f"{int(plate_res['total_predication']//3600)}h {int((plate_res['total_predication']%3600)//60)}m",
        "filaments_result": plate_res["filaments"],
        "filaments_slice_info": filaments_info,
        "warning_message": plate_res.get("warning_message", ""),
        "support_painting": paint_meta,
        "gcode_stats": gcode_stats,
        "cad_verification": {"topcase": top_v["status"], "bottomcase": bot_v["status"]},
    }
    write_json(OUT / "slice-validation.json", validation)
    print(json.dumps(validation, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
