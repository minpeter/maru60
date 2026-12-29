"""Stock-first Bambu Lab X2D single-plate slicer & strict G-code auditor for `3pc-Core208-PrinterOnly`.

Follows the Bambu Lab X2D stock-first slicing runbook:
  - Official Bambu Studio CLI (`~/.local/bin/bambu-studio`) with live `inherits`/`include` flattening
  - Default `Bambu PLA Matte @BBL X2D 0.4 nozzle` (optional `Bambu PET-CF @BBL X2D 0.4 nozzle`)
  - Honest 3D torsional infill (`cubic`, `20%`) + `wall_loops = 5` + `0-deg` longitudinal `alignedrectilinear`
    top/bottom/internal solid skins (`5 / 5` symmetric shells to eliminate bimetallic warp)
  - `enable_support = 0` (`0.0 g` support, `0` toolchanges, single-nozzle `T0`)
  - `M106 P2 S0` aux fan OFF + slow Layer 1 (`20 / 35 / 250`) for flat Textured PEI adhesion
  - Strict G-code verification (hardened against all Wave 3 blind spots):
      * Embedded `; CONFIG_BLOCK_START` .. `; CONFIG_BLOCK_END` parity check against requested overrides
        (including `elefant_foot_compensation = 0.10 < brim_object_gap = 0.14` and `xy_hole_compensation = 0`)
      * Exact Shapely bead-level L2-over-L1-brim overlap & L2-outside-L1-model audit (`0.00 mm` target!)
      * Fine `0.5 mm` grid ALL-feature unsupported span detector (`Outer wall`, `Inner wall`, `Bridge`,
        `Overhang wall`, `Gap infill`, `Internal solid infill`, `Top surface`) with hard speed & length caps
      * Distinct XY-clustered CANOT M2 bore count assertion (`8` bores on `1plate`, `1` bore on `coupon`, `>= 10` layers each)
      * Opposing Core/Cheek Z-seam collision check on `X = +-104` + Chigiri shoulder / Z-lock plug wedge seam guard
      * Input 3MF SHA-256 provenance recorded inside every audit JSON
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from typing import Any

import shapely.geometry as sg
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

DEFAULT_STUDIO = Path(
    os.environ.get("BAMBU_STUDIO_BIN")
    or shutil.which("bambu-studio")
    or str(Path.home() / ".local/bin/bambu-studio")
)
DEFAULT_BBL_ROOT = Path(
    os.environ.get("BAMBU_BBL_PROFILES")
    or str(Path.home() / ".local/opt/bambu-studio/current/squashfs-root/resources/profiles/BBL")
)
DEFAULT_BUILD_DIR = ROOT / "build/bottomcase-3pc-core208-printer-only"
PUBLISH_DIR = ROOT / "models/bottomcase-3pc-core208-printer-only"

PROC_PRINTER_ONLY: dict[str, Any] = {
    "enable_support": "0",
    "wall_loops": "5",
    "line_width": "0.48",
    "outer_wall_line_width": "0.46",
    "inner_wall_line_width": "0.48",
    "sparse_infill_line_width": "0.48",
    "top_surface_line_width": "0.45",
    "sparse_infill_density": "20%",
    "sparse_infill_pattern": "cubic",
    "infill_direction": "0",
    "top_surface_pattern": "alignedrectilinear",
    "bottom_surface_pattern": "alignedrectilinear",
    "internal_solid_infill_pattern": "alignedrectilinear",
    "top_shell_layers": "5",
    "bottom_shell_layers": "5",
    "wall_sequence": "inner-outer-inner wall",
    "precise_outer_wall": "1",
    "xy_hole_compensation": "0",
    "elefant_foot_compensation": "0.1",
    "brim_type": "outer_only",
    "brim_width": "4",
    "brim_object_gap": "0.14",
    "initial_layer_speed": ["20"] * 6,
    "initial_layer_infill_speed": ["35"] * 6,
    "initial_layer_acceleration": ["250"] * 6,
    "seam_position": "aligned",
    "override_filament_scarf_seam_setting": "0",
    "seam_slope_type": "none",
    "bridge_angle": "0",
    "top_one_wall_type": "not apply",
    "thick_bridges": "0",
}

CONFIG_BLOCK_ASSERT_KEYS: tuple[str, ...] = (
    "enable_support",
    "wall_loops",
    "sparse_infill_density",
    "sparse_infill_pattern",
    "infill_direction",
    "top_surface_pattern",
    "bottom_surface_pattern",
    "internal_solid_infill_pattern",
    "top_shell_layers",
    "bottom_shell_layers",
    "wall_sequence",
    "precise_outer_wall",
    "xy_hole_compensation",
    "elefant_foot_compensation",
    "brim_type",
    "brim_width",
    "brim_object_gap",
    "seam_position",
    "seam_slope_type",
    "bridge_angle",
    "top_one_wall_type",
    "thick_bridges",
)

FILAMENT_RECIPES: dict[str, dict[str, Any]] = {
    "pla-matte": {
        "leaf": "Bambu PLA Matte @BBL X2D 0.4 nozzle",
        "color": "#4F5762",
        "max_m620_temp": 260,
        "overrides": {
            "nozzle_temperature": ["220"],
            "nozzle_temperature_initial_layer": ["225"],
            "textured_plate_temp_initial_layer": ["65"],
            "textured_plate_temp": ["60"],
            "additional_cooling_fan_speed": ["0"],
            "first_x_layer_fan_speed": ["0"],
            "close_fan_the_first_x_layers": ["3"],
            "filament_start_gcode": [
                "; filament start gcode - Maru60 3pc-Core208-PrinterOnly PLA Matte\n"
                "M106 P2 S0 ; aux fan OFF for flat wide PEI adhesion\n"
            ],
        },
    },
    "petcf": {
        "leaf": "Bambu PET-CF @BBL X2D 0.4 nozzle",
        "color": "#33373E",
        "max_m620_temp": 300,
        "overrides": {
            "nozzle_temperature": ["270"],
            "nozzle_temperature_initial_layer": ["270"],
            "textured_plate_temp_initial_layer": ["100"],
            "textured_plate_temp": ["100"],
            "additional_cooling_fan_speed": ["0"],
            "first_x_layer_fan_speed": ["0"],
            "close_fan_the_first_x_layers": ["4"],
            "filament_start_gcode": [
                "; filament start gcode - Maru60 3pc-Core208-PrinterOnly PET-CF\n"
                "M190 S100 ; uniform 100C PEI bed\n"
                "G4 P600000 ; 10-min thermal bed soak\n"
                "M106 P2 S0 ; aux fan OFF\n"
            ],
        },
    },
}

_PROFILE_INDEX: dict[tuple[Path, str], dict[str, dict[str, Any]]] = {}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_bbl_index(bbl_root: Path, kind: str) -> dict[str, dict[str, Any]]:
    key = (bbl_root, kind)
    if key not in _PROFILE_INDEX:
        idx: dict[str, dict[str, Any]] = {}
        for p in (bbl_root / kind).rglob("*.json"):
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            if isinstance(d, dict) and "name" in d:
                idx[d["name"]] = d
        _PROFILE_INDEX[key] = idx
    return _PROFILE_INDEX[key]


def _resolve_profile(bbl_root: Path, kind: str, name: str, seen: set[str] | None = None) -> dict[str, Any]:
    seen = set(seen or ())
    if name in seen:
        return {}
    seen.add(name)
    raw = _load_bbl_index(bbl_root, kind).get(name)
    if raw is None:
        raise KeyError(f"Stock BBL {kind} profile not found: {name}")
    merged: dict[str, Any] = {}
    parent = raw.get("inherits")
    if isinstance(parent, str) and parent:
        merged.update(_resolve_profile(bbl_root, kind, parent, seen))
    for inc in raw.get("include") or []:
        if isinstance(inc, str) and inc:
            inc_d = _resolve_profile(bbl_root, kind, inc, seen)
            for k, v in inc_d.items():
                if k not in ("name", "type", "from", "instantiation", "setting_id", "inherits", "include"):
                    merged[k] = v
    for k, v in raw.items():
        if k not in ("inherits", "include"):
            merged[k] = v
    return merged


def flatten_x2d_profiles(pdir: Path, filament_key: str, *, bbl_root: Path = DEFAULT_BBL_ROOT) -> dict[str, Any]:
    """Resolve official Bambu Studio X2D inherits + include chains for single-nozzle printing."""
    recipe = FILAMENT_RECIPES[filament_key]
    pdir.mkdir(parents=True, exist_ok=True)
    for old in pdir.glob("flat-*.json"):
        old.unlink()

    mach = _resolve_profile(bbl_root, "machine", "Bambu Lab X2D 0.4 nozzle")
    mach["version"] = "02.09.00.89"
    mach["from"] = "system"
    mach["instantiation"] = "true"
    mach["printer_settings_id"] = "Bambu Lab X2D 0.4 nozzle"
    mach_path = pdir / "flat-machine.json"
    mach_path.write_text(json.dumps(mach, indent=1))

    proc = _resolve_profile(bbl_root, "process", "0.16mm High Quality @BBL X2D")
    proc.update(PROC_PRINTER_ONLY)
    proc["curr_bed_type"] = "Textured PEI Plate"
    proc["version"] = "02.09.00.89"
    proc["from"] = "system"
    proc["instantiation"] = "true"
    proc["name"] = f"maru60-3pc-printer-only-{filament_key}"
    proc["print_settings_id"] = f"maru60-3pc-printer-only-{filament_key}"
    proc["compatible_printers"] = ["Bambu Lab X2D 0.4 nozzle"]
    proc_path = pdir / "flat-process.json"
    proc_path.write_text(json.dumps(proc, indent=1))

    fil = _resolve_profile(bbl_root, "filament", recipe["leaf"])
    fil["filament_colour"] = [recipe["color"]]
    for k, v in recipe["overrides"].items():
        if k in fil and isinstance(fil[k], list) and isinstance(v, list) and len(v) == 1:
            fil[k] = v * len(fil[k])
        else:
            fil[k] = v
    fil["version"] = "02.09.00.89"
    fil["from"] = "system"
    fil["instantiation"] = "true"
    fil["compatible_printers"] = ["Bambu Lab X2D 0.4 nozzle"]
    fil_path = pdir / "flat-filament-0.json"
    fil_path.write_text(json.dumps(fil, indent=1))

    return {"machinePath": str(mach_path), "processPath": str(proc_path), "filamentPath": str(fil_path)}


def _parse_gcode_config_block(gc_txt: str) -> dict[str, str]:
    """Extract key=value pairs from Bambu Studio's `; CONFIG_BLOCK_START`..`; CONFIG_BLOCK_END` section."""
    cfg: dict[str, str] = {}
    in_blk = False
    for ln in gc_txt.splitlines():
        if ln.startswith("; CONFIG_BLOCK_START"):
            in_blk = True
            continue
        if ln.startswith("; CONFIG_BLOCK_END"):
            break
        if in_blk and ln.startswith("; ") and "=" in ln:
            k, v = ln[2:].split("=", 1)
            cfg[k.strip()] = v.strip()
    return cfg


def _cluster_xy_points(pts: list[tuple[float, float, float]], tol: float = 1.0) -> list[dict[str, Any]]:
    """Cluster `(x, y, val)` observations by XY proximity within `tol` mm."""
    clusters: list[dict[str, Any]] = []
    for x, y, v in pts:
        matched = None
        for cl in clusters:
            if math.hypot(x - cl["cx"], y - cl["cy"]) <= tol:
                matched = cl
                break
        if matched is None:
            clusters.append({"cx": x, "cy": y, "xs": [x], "ys": [y], "vals": [v]})
        else:
            matched["xs"].append(x)
            matched["ys"].append(y)
            matched["vals"].append(v)
            matched["cx"] = sum(matched["xs"]) / len(matched["xs"])
            matched["cy"] = sum(matched["ys"]) / len(matched["ys"])
    return clusters


def audit_gcode_3mf(
    gcode_3mf: Path,
    *,
    max_m620_temp_limit: int,
    expected_canot_bores: int | None = None,
    plate_tag: str | None = None,
) -> dict[str, Any]:
    """Run strict X2D single-plate G-code safety, CONFIG_BLOCK parity, bead-level L2 brim, ALL-feature span, CANOT clustering & Z-seam audit."""
    with zipfile.ZipFile(gcode_3mf) as zf:
        gc_txt = zf.read("Metadata/plate_1.gcode").decode("utf-8", "ignore")
        info = zf.read("Metadata/slice_info.config").decode("utf-8", "ignore")

    # 1. Verify CONFIG_BLOCK parity against requested process overrides (prevents silent slicer substitutions!)
    cfg_block = _parse_gcode_config_block(gc_txt)
    assert cfg_block, "Missing CONFIG_BLOCK in Metadata/plate_1.gcode"
    config_verified: dict[str, str] = {}
    config_mismatches: dict[str, dict[str, str]] = {}
    for k in CONFIG_BLOCK_ASSERT_KEYS:
        want = str(PROC_PRINTER_ONLY[k])
        got = cfg_block.get(k, "<MISSING>")
        config_verified[k] = got
        # Allow numeric float string equivalence (e.g. "0.1" == "0.10")
        same = got == want
        if not same:
            try:
                same = abs(float(got) - float(want)) < 1e-6
            except ValueError:
                same = False
        if not same:
            config_mismatches[k] = {"wanted": want, "actual": got}
    assert not config_mismatches, f"Bambu Studio silently overrode process keys: {config_mismatches}"

    tool, layer, feat = 0, 0, "?"
    lx = ly = None
    cur_z = 0.0
    cur_f_mm_s = 0.0
    started = False
    e_by: dict[tuple[int, str], float] = collections.defaultdict(float)
    l1_t1 = 0.0
    box: dict[int, list[float]] = {}
    toolchanges = 0
    prev_tool = 0
    scarf_z_moves = 0
    max_m620_temp = 0

    mv_idx = 0
    seen_cells: dict[tuple[int, int], tuple[int, float, float]] = {}
    true_overlaps = 0

    # Bead-level Layer-1 & Layer-2 geometry buffers (P1-C + P1-5: zero ±1.4 mm blind spot!)
    outer_w = float(PROC_PRINTER_ONLY["outer_wall_line_width"])
    line_w = float(PROC_PRINTER_ONLY["line_width"])
    l1_model_segs: list[tuple[tuple[float, float], tuple[float, float]]] = []
    l1_brim_segs: list[tuple[tuple[float, float], tuple[float, float]]] = []
    l2_outer_segs: list[tuple[tuple[float, float], tuple[float, float], str]] = []

    # Fine 0.5 mm occupancy grid (strict 0-neighbor check: only exact 0.5 mm cells occupied by prev-layer model beads!)
    prev_pts: set[tuple[int, int]] = set()
    cur_pts: set[tuple[int, int]] = set()

    # Track ALL outer-wall loops for (a) CANOT M2 XY-clustered bore audit and (b) REAL Z-seam audit (P1-A + P2-5)
    cur_outer_loop: list[tuple[float, float]] = []
    canot_bore_obs: list[tuple[float, float, float]] = []
    outer_seam_starts: list[tuple[int, float, float, float]] = []  # (layer, z, x0, y0)
    had_travel = True
    sparse_pts_le_1p65: list[tuple[int, float, float]] = []

    def _flush_outer_loop() -> None:
        nonlocal cur_outer_loop
        if len(cur_outer_loop) >= 12:
            if math.hypot(cur_outer_loop[0][0] - cur_outer_loop[-1][0], cur_outer_loop[0][1] - cur_outer_loop[-1][1]) < 0.8:
                xs_l = [p[0] for p in cur_outer_loop]
                ys_l = [p[1] for p in cur_outer_loop]
                dx_l = max(xs_l) - min(xs_l)
                dy_l = max(ys_l) - min(ys_l)
                if 3.20 <= dx_l <= 4.10 and 3.20 <= dy_l <= 4.10 and abs(dx_l - dy_l) < 0.15:
                    cx_l = 0.5 * (min(xs_l) + max(xs_l))
                    cy_l = 0.5 * (min(ys_l) + max(ys_l))
                    canot_bore_obs.append((cx_l, cy_l, round((dx_l + dy_l) * 0.5 - outer_w, 3)))
        cur_outer_loop = []

    ALL_SPAN_FEATURES = (
        "Bridge",
        "Overhang wall",
        "Outer wall",
        "Inner wall",
        "Gap infill",
        "Internal solid infill",
        "Top surface",
    )
    max_unbacked_by_feat: dict[str, float] = {f: 0.0 for f in ALL_SPAN_FEATURES}
    max_cont_unbacked_by_feat: dict[str, float] = {f: 0.0 for f in ALL_SPAN_FEATURES}
    max_cont_unbacked_mm = 0.0
    cur_cont_unbacked_mm = 0.0
    cur_cont_feats: set[str] = set()
    cur_cont_anchor: tuple[float, float] | None = None
    cont_unbacked_records: list[dict[str, Any]] = []
    max_int_br = 0.0
    unbacked_records: list[dict[str, Any]] = []
    fast_unbacked_gap_infill: list[dict[str, Any]] = []

    def _flush_cont_unbacked() -> None:
        nonlocal cur_cont_unbacked_mm, cur_cont_feats, cur_cont_anchor, max_cont_unbacked_mm
        if cur_cont_unbacked_mm > 0.0:
            if cur_cont_unbacked_mm > max_cont_unbacked_mm:
                max_cont_unbacked_mm = cur_cont_unbacked_mm
            for cf in cur_cont_feats:
                if cur_cont_unbacked_mm > max_cont_unbacked_by_feat[cf]:
                    max_cont_unbacked_by_feat[cf] = cur_cont_unbacked_mm
            if cur_cont_unbacked_mm > 3.0 and cur_cont_anchor is not None:
                cont_unbacked_records.append(
                    {
                        "features": sorted(cur_cont_feats),
                        "layer": layer,
                        "z_mm": round(cur_z, 2),
                        "x_start": round(cur_cont_anchor[0], 1),
                        "y_start": round(cur_cont_anchor[1], 1),
                        "len_mm": round(cur_cont_unbacked_mm, 2),
                        "speed_mm_s": round(cur_f_mm_s, 1),
                    }
                )
        cur_cont_unbacked_mm = 0.0
        cur_cont_feats = set()
        cur_cont_anchor = None

    for ln in gc_txt.splitlines():
        if ln.startswith("M620.10"):
            mt = re.search(r"T(\d+)", ln)
            if mt:
                max_m620_temp = max(max_m620_temp, int(mt.group(1)))
        if ln.startswith("; CHANGE_LAYER"):
            _flush_outer_loop()
            _flush_cont_unbacked()
            prev_pts = cur_pts
            cur_pts = set()
            layer += 1
            started = True
            had_travel = True
            continue
        if ln.startswith("; Z_HEIGHT:"):
            try:
                cur_z = float(ln.split(":", 1)[1].strip())
            except ValueError:
                pass
            continue
        if ln.startswith("; FEATURE: "):
            _flush_outer_loop()
            feat = ln[11:].strip()
            if feat not in ALL_SPAN_FEATURES:
                _flush_cont_unbacked()
            continue
        if ln.startswith("G0 "):
            _flush_outer_loop()
            _flush_cont_unbacked()
            mx0 = re.search(r"\sX(-?[\d.]+)", ln)
            my0 = re.search(r"\sY(-?[\d.]+)", ln)
            mf0 = re.search(r"\sF([\d.]+)", ln)
            if mx0:
                lx = float(mx0.group(1))
            if my0:
                ly = float(my0.group(1))
            if mf0:
                cur_f_mm_s = float(mf0.group(1)) / 60.0
            continue
        mt_cmd = re.match(r"^T(\d+)(\s.*)?$", ln)
        if mt_cmd and int(mt_cmd.group(1)) < 16:
            nt = int(mt_cmd.group(1))
            if started and nt != prev_tool:
                toolchanges += 1
            tool = prev_tool = nt
            continue
        if ln.startswith(("G1 ", "G2 ", "G3 ")):
            mx = re.search(r"\sX(-?[\d.]+)", ln)
            my = re.search(r"\sY(-?[\d.]+)", ln)
            mz = re.search(r"\sZ(-?[\d.]+)", ln)
            me = re.search(r"\sE(-?[\d.]+)", ln)
            mf = re.search(r"\sF([\d.]+)", ln)
            if mf:
                cur_f_mm_s = float(mf.group(1)) / 60.0
            nx = float(mx.group(1)) if mx else lx
            ny = float(my.group(1)) if my else ly
            if started and me and float(me.group(1)) > 0 and (mx or my) and None not in (lx, ly, nx, ny):
                ev = float(me.group(1))
                e_by[(tool, feat)] += ev
                if layer == 1 and tool == 1:
                    l1_t1 += ev
                b = box.setdefault(tool, [1e9, 1e9, -1e9, -1e9])
                b[0], b[1] = min(b[0], lx, nx), min(b[1], ly, ny)
                b[2], b[3] = max(b[2], lx, nx), max(b[3], ly, ny)

                seg = math.hypot(nx - lx, ny - ly)
                is_model_feat = feat not in ("Brim", "Skirt", "Prime tower")

                # Collect exact L1 model vs brim beads and L2 outer/overhang/bridge beads
                if layer == 1 and seg > 0.02:
                    if is_model_feat:
                        l1_model_segs.append(((lx, ly), (nx, ny)))
                    elif feat == "Brim":
                        l1_brim_segs.append(((lx, ly), (nx, ny)))
                elif layer == 2 and feat in ("Outer wall", "Overhang wall", "Bridge") and seg > 0.02:
                    l2_outer_segs.append(((lx, ly), (nx, ny), feat))

                # Fine 0.5 mm occupancy grid (sampled every 0.25 mm; marks exact bead footprint!)
                steps = max(1, int(math.ceil(seg / 0.25)))
                if is_model_feat:
                    for si in range(steps + 1):
                        t = si / steps
                        px = lx + (nx - lx) * t
                        py = ly + (ny - ly) * t
                        cur_pts.add((int(round(px * 2.0)), int(round(py * 2.0))))

                # ALL-feature per-segment AND continuous-path unsupported span audit on layers >= 2!
                # Continuous-path accumulation catches mid-air U-turns across connected G1 moves (P1-1)!
                if layer >= 2 and feat in ALL_SPAN_FEATURES and seg > 1e-4:
                    ds_step = seg / steps
                    unbacked_samples = 0
                    max_run = 0
                    for si in range(1, steps + 1):
                        t = (si - 0.5) / steps
                        px = lx + (nx - lx) * t
                        py = ly + (ny - ly) * t
                        gx = int(round(px * 2.0))
                        gy = int(round(py * 2.0))
                        # Backed only if the exact 0.5 mm cell (or immediate 0.5 mm neighbor for bead width 0.48) had model extrusion
                        backed = (
                            (gx, gy) in prev_pts
                            or (gx + 1, gy) in prev_pts
                            or (gx - 1, gy) in prev_pts
                            or (gx, gy + 1) in prev_pts
                            or (gx, gy - 1) in prev_pts
                        )
                        if not backed:
                            unbacked_samples += 1
                            if unbacked_samples > max_run:
                                max_run = unbacked_samples
                            if cur_cont_unbacked_mm == 0.0:
                                cur_cont_anchor = (px, py)
                            cur_cont_unbacked_mm += ds_step
                            cur_cont_feats.add(feat)
                        else:
                            unbacked_samples = 0
                            _flush_cont_unbacked()
                    if seg > 0.5:
                        unbacked_len = (max_run / steps) * seg if steps > 0 else 0.0
                        if unbacked_len > max_unbacked_by_feat[feat]:
                            max_unbacked_by_feat[feat] = unbacked_len
                        if unbacked_len > 3.0:
                            rec = {
                                "feature": feat,
                                "layer": layer,
                                "z_mm": round(cur_z, 2),
                                "x_mid": round((lx + nx) * 0.5, 1),
                                "y_mid": round((ly + ny) * 0.5, 1),
                                "len_mm": round(unbacked_len, 2),
                                "speed_mm_s": round(cur_f_mm_s, 1),
                            }
                            unbacked_records.append(rec)
                            if feat == "Gap infill" and unbacked_len > 6.0 and cur_f_mm_s > 100.0:
                                fast_unbacked_gap_infill.append(rec)
                elif feat == "Internal bridge" and seg > max_int_br:
                    _flush_cont_unbacked()
                    max_int_br = seg
                else:
                    _flush_cont_unbacked()

                # P2-1: Sample every 0.5 mm along Sparse infill segments (not just midpoint!) so long lines crossing floor are caught!
                if feat == "Sparse infill" and cur_z <= 1.65:
                    sp_steps = max(1, int(math.ceil(seg / 0.5)))
                    for si in range(sp_steps + 1):
                        ts = si / sp_steps
                        sparse_pts_le_1p65.append((layer, lx + (nx - lx) * ts, ly + (ny - ly) * ts))

                if had_travel and feat in ("Outer wall", "Overhang wall") and seg > 1e-4:
                    outer_seam_starts.append((layer, round(cur_z, 2), lx, ly))
                had_travel = False

                if feat == "Outer wall":
                    if not cur_outer_loop:
                        cur_outer_loop.append((lx, ly))
                    cur_outer_loop.append((nx, ny))
                else:
                    _flush_outer_loop()

                if feat == "Outer wall" and mz is not None:
                    scarf_z_moves += 1
                if layer == 1:
                    mv_idx += 1
                    if seg > 0.5:
                        mxp, myp = (lx + nx) * 0.5, (ly + ny) * 0.5
                        cell = (int(round(mxp / 0.25)), int(round(myp / 0.25)))
                        prev = seen_cells.get(cell)
                        if prev is not None and (mv_idx - prev[0]) > 20 and math.hypot(mxp - prev[1], myp - prev[2]) < 0.20:
                            true_overlaps += 1
                        seen_cells[cell] = (mv_idx, mxp, myp)
            else:
                if None not in (lx, ly, nx, ny) and math.hypot(nx - lx, ny - ly) > 0.05:
                    had_travel = True
                    _flush_cont_unbacked()
                _flush_outer_loop()
            lx, ly = nx, ny

    _flush_outer_loop()
    _flush_cont_unbacked()

    # 2. Exact Shapely Bead-Level L2-Over-Brim & L2-Outside-L1-Model Audit (P1-C + P1-5)
    l1_model_union = unary_union([sg.LineString(s).buffer(line_w * 0.5, cap_style=2, quad_segs=2) for s in l1_model_segs]) if l1_model_segs else sg.Polygon()
    l1_brim_union = unary_union([sg.LineString(s).buffer(outer_w * 0.5, cap_style=2, quad_segs=2) for s in l1_brim_segs]) if l1_brim_segs else sg.Polygon()
    # Allow exact 0.12 mm L1 EFC step-back (0.10 mm EFC + 0.02 mm mesh tolerance) relative to L1 model footprint
    l1_model_allowed = l1_model_union.buffer(0.12, quad_segs=2) if not l1_model_union.is_empty else sg.Polygon()

    l2_over_brim_mm = 0.0
    l2_outside_l1_model_mm = 0.0
    for p0, p1, _ in l2_outer_segs:
        ls = sg.LineString([p0, p1])
        # A bead of width `outer_w` overlaps L1 brim if its centerline comes within `outer_w/2` of the brim polygon!
        if not l1_brim_union.is_empty:
            over_b = ls.intersection(l1_brim_union.buffer(outer_w * 0.45, quad_segs=2))
            if not over_b.is_empty:
                l2_over_brim_mm += float(over_b.length)
        if not l1_model_allowed.is_empty:
            out_m = ls.difference(l1_model_allowed)
            if not out_m.is_empty:
                l2_outside_l1_model_mm += float(out_m.length)

    # 3. Distinct XY-Clustered CANOT M2 Bore Audit (P1-5: deleting even 1 of 8 bores FAILS!)
    canot_clusters = _cluster_xy_points(canot_bore_obs, tol=1.0)
    valid_canot_bores = [cl for cl in canot_clusters if len(cl["vals"]) >= 10]
    all_canot_ids = [v for cl in valid_canot_bores for v in cl["vals"]]

    # 4. Exact Connected-Component Part Classification & Z-Seam Audit (P1-A + P2-5 + P1-5)
    # Identify each part on the bed from L1 model connected components (100% self-contained from G-code!)
    part_boxes: list[tuple[float, float, float, float]] = []
    if not l1_model_union.is_empty:
        l1_parts = l1_model_union.buffer(1.0, quad_segs=2)
        geoms = list(l1_parts.geoms) if hasattr(l1_parts, "geoms") else [l1_parts]
        for g in geoms:
            if g.area > 30.0:
                b = g.bounds
                part_boxes.append((b[0] + 1.0, b[1] + 1.0, b[2] - 1.0, b[3] - 1.0))

    # Classify parts by L1 XY dimensions:
    # 1plate: Core (~208x100), Cheeks (~41.8x100), Chigiri (~19.1x11.5), ZLockPlug (~18.3x10.8), ZLockKey (~17.8x10.4)
    # coupon: FrontCore (~33.8x66.0), FrontCheek (~13.8x66.0), RearCore (~14.8x26.3), RearCheek (~31.9x26.3)
    core_box = None
    cheek_right_box = None
    cheek_left_box = None
    coupon_front_core_box = None
    coupon_front_cheek_box = None
    coupon_rear_core_box = None
    coupon_rear_cheek_box = None
    chigiri_boxes: list[tuple[float, float, float, float]] = []
    plug_boxes: list[tuple[float, float, float, float]] = []
    for pb in part_boxes:
        w, h = pb[2] - pb[0], pb[3] - pb[1]
        if w > 180.0 and h > 90.0:
            core_box = pb
        elif 35.0 <= w <= 50.0 and h > 90.0:
            if pb[0] < 120.0:
                cheek_right_box = pb
            else:
                cheek_left_box = pb
        elif 30.0 <= w <= 42.0 and 58.0 <= h <= 74.0:
            coupon_front_core_box = pb
        elif 11.0 <= w <= 17.0 and 58.0 <= h <= 74.0:
            coupon_front_cheek_box = pb
        elif 12.5 <= w <= 17.5 and 22.0 <= h <= 34.0:
            coupon_rear_core_box = pb
        elif 28.0 <= w <= 36.0 and 22.0 <= h <= 34.0:
            coupon_rear_cheek_box = pb
        elif 18.85 <= w <= 21.5 and 11.1 <= h <= 13.5:
            chigiri_boxes.append(pb)
        elif 18.05 <= w <= 18.75 and 10.2 <= h <= 11.3:
            plug_boxes.append(pb)

    # P2-1: Check actual sparse infill inside BOTH Core AND Cheek Z-lock channel floors (Z <= 1.65 mm -> 100% solid!)
    zlock_floor_sparse_layers: set[int] = set()
    zlock_channel_boxes: list[tuple[float, float, float, float]] = []
    if core_box is not None and cheek_left_box is not None and cheek_right_box is not None:
        cxc = 0.5 * (core_box[0] + core_box[2])
        cy1 = core_box[3]
        # Index from front edge (L1 front edge is 1.20 mm behind 3D Y_max; Z-lock channel center is 40.39 mm behind 3D Y_max -> cy1 - 39.2 +- 5.0)
        zlock_channel_boxes.append((cxc - 103.5, cy1 - 44.2, cxc - 76.5, cy1 - 34.2))
        zlock_channel_boxes.append((cxc + 76.5, cy1 - 44.2, cxc + 103.5, cy1 - 34.2))
        # CheekLeft (+X seam at cheek_left_box[0] -> slot runs +9.3 mm into CheekLeft)
        cl_y1 = cheek_left_box[3]
        zlock_channel_boxes.append((cheek_left_box[0] + 0.2, cl_y1 - 44.2, cheek_left_box[0] + 9.5, cl_y1 - 34.2))
        # CheekRight (-X seam at cheek_right_box[2] -> slot runs -9.3 mm into CheekRight)
        cr_y1 = cheek_right_box[3]
        zlock_channel_boxes.append((cheek_right_box[2] - 9.5, cr_y1 - 44.2, cheek_right_box[2] - 0.2, cr_y1 - 34.2))
    elif coupon_front_core_box is not None and coupon_front_cheek_box is not None:
        fx0, _, fx1, fy1 = coupon_front_core_box
        zlock_channel_boxes.append((fx0 + 6.0, fy1 - 45.2, fx1 - 0.2, fy1 - 35.2))
        ckx0, _, _, cky1 = coupon_front_cheek_box
        zlock_channel_boxes.append((ckx0 + 0.2, cky1 - 45.2, ckx0 + 9.5, cky1 - 35.2))
    for lyr, mx, my in sparse_pts_le_1p65:
        if any(zx0 <= mx <= zx1 and zy0 <= my <= zy1 for zx0, zy0, zx1, zy1 in zlock_channel_boxes):
            zlock_floor_sparse_layers.add(lyr)

    flush_mating_plane_seams_core = 0
    flush_mating_plane_seams_cheek = 0
    opposing_seam_pairs = 0
    chigiri_shoulder_seams = 0
    zlock_plug_wedge_seams = 0
    seam_pairs_checked = 0

    def _audit_mating_pair(
        box_a: tuple[float, float, float, float],
        x_seam_a: float,
        box_b: tuple[float, float, float, float],
        x_seam_b: float,
    ) -> tuple[int, int, int]:
        """Count flush mating-plane seams on Core (box_a), Cheek (box_b), and opposing pairs within 1.0 mm Y on same layer."""
        a_seams: list[tuple[int, float]] = []
        b_seams: list[tuple[int, float]] = []
        ya0, yb0 = box_a[1], box_b[1]
        for lyr, _z, sx, sy in outer_seam_starts:
            if box_a[0] - 1.0 <= sx <= box_a[2] + 5.5 and box_a[1] - 1.0 <= sy <= box_a[3] + 1.0:
                if abs(sx - x_seam_a) < 0.25:
                    a_seams.append((lyr, sy - ya0))
            if box_b[0] - 1.0 <= sx <= box_b[2] + 1.0 and box_b[1] - 1.0 <= sy <= box_b[3] + 1.0:
                if abs(sx - x_seam_b) < 0.25:
                    b_seams.append((lyr, sy - yb0))
        opp = 0
        for lyr, y_rel in a_seams:
            if any(bl == lyr and abs(by - y_rel) <= 1.0 for bl, by in b_seams):
                opp += 1
        return len(a_seams), len(b_seams), opp

    if core_box and cheek_left_box and cheek_right_box:
        core_xc = 0.5 * (core_box[0] + core_box[2])
        efc = float(PROC_PRINTER_ONLY["elefant_foot_compensation"])
        c_l, k_l, o_l = _audit_mating_pair(core_box, core_xc + 104.0, cheek_left_box, cheek_left_box[0] - efc)
        c_r, k_r, o_r = _audit_mating_pair(core_box, core_xc - 104.0, cheek_right_box, cheek_right_box[2] + efc)
        flush_mating_plane_seams_core += c_l + c_r
        flush_mating_plane_seams_cheek += k_l + k_r
        opposing_seam_pairs += o_l + o_r
        seam_pairs_checked = 2
    elif coupon_front_core_box and coupon_front_cheek_box and coupon_rear_core_box and coupon_rear_cheek_box:
        # P2-1: Full mating-plane Z-seam audit on BOTH coupon front AND rear pairs (previously skipped!)
        efc = float(PROC_PRINTER_ONLY["elefant_foot_compensation"])
        cf, kf, of = _audit_mating_pair(
            coupon_front_core_box, coupon_front_core_box[2] + efc,
            coupon_front_cheek_box, coupon_front_cheek_box[0] - efc,
        )
        cr, kr, or_ = _audit_mating_pair(
            coupon_rear_core_box, coupon_rear_core_box[2] + efc,
            coupon_rear_cheek_box, coupon_rear_cheek_box[0] - efc,
        )
        flush_mating_plane_seams_core += cf + cr
        flush_mating_plane_seams_cheek += kf + kr
        opposing_seam_pairs += of + or_
        seam_pairs_checked = 2

    flush_mating_plane_seams = flush_mating_plane_seams_core + flush_mating_plane_seams_cheek

    # Check Chigiri key & Z-lock plug Z-seam placement (P2-5 + P2-1 corner guard!)
    for lyr, z_h, sx, sy in outer_seam_starts:
        for cb in chigiri_boxes:
            if cb[0] - 0.8 <= sx <= cb[2] + 0.8 and cb[1] - 0.8 <= sy <= cb[3] + 0.8:
                xc_c = 0.5 * (cb[0] + cb[2])
                yc_c = 0.5 * (cb[1] + cb[3])
                # Exclude inner debossed grade symbol loops ('-', '0', '+') on the top 3 layers (Z >= 6.20 mm)
                if z_h >= 6.20 and abs(sx - xc_c) < 3.6 and abs(sy - yc_c) < 3.2:
                    continue
                if abs(sx - xc_c) < 8.2:
                    chigiri_shoulder_seams += 1
        for pb in plug_boxes:
            if pb[0] - 0.8 <= sx <= pb[2] + 0.8 and pb[1] - 0.8 <= sy <= pb[3] + 0.8:
                yc_p = 0.5 * (pb[1] + pb[3])
                xc_p = 0.5 * (pb[0] + pb[2])
                # Exclude inner debossed grade symbol loops on top 3 layers (Z >= 2.30 mm)
                if z_h >= 2.30 and abs(sx - xc_p) < 3.6 and abs(sy - yc_p) < 3.2:
                    continue
                # P2-1: Catch BOTH tapered +-Y wedge walls AND all 4 vertical corners (`|sy - yc_p| > 2.5`)!
                if abs(sy - yc_p) > 2.5:
                    zlock_plug_wedge_seams += 1

    meta = dict(re.findall(r'<metadata key="([^"]+)" value="([^"]*)"', info))
    fil = re.findall(r'<filament id="(\d+)"[^>]*type="([^"]+)"[^>]*used_g="([^"]+)"', info)

    e_total = sum(e_by.values()) or 1.0
    e_sup_tower = sum(
        e for (_, f), e in e_by.items() if f in ("Support", "Support interface", "Support transition", "Prime tower")
    )
    wt_g = float(meta.get("weight", 0.0))
    t0_box = [round(v, 1) for v in box[0]] if 0 in box else None
    pred_s = int(meta.get("prediction", 0))

    max_by_feat_rounded = {k: round(v, 2) for k, v in max_unbacked_by_feat.items()}
    max_cont_by_feat_rounded = {k: round(v, 2) for k, v in max_cont_unbacked_by_feat.items()}
    max_ext_br = max_by_feat_rounded["Bridge"]
    max_ovh_wall = max_by_feat_rounded["Overhang wall"]
    max_any_unbacked = round(max(max_unbacked_by_feat.values()) if max_unbacked_by_feat else 0.0, 2)
    max_cont_unbacked_rounded = round(max_cont_unbacked_mm, 2)

    top_unbacked_all = sorted(unbacked_records, key=lambda r: -r["len_mm"])[:10]
    top_cont_unbacked = sorted(cont_unbacked_records, key=lambda r: -r["len_mm"])[:10]
    top_ext_bridges = [r for r in sorted(unbacked_records, key=lambda r: -r["len_mm"]) if r["feature"] == "Bridge"][:6]
    top_ovh_walls = [r for r in sorted(unbacked_records, key=lambda r: -r["len_mm"]) if r["feature"] == "Overhang wall"][:6]

    # P2-1: Aux fan must be turned OFF (`M106 P2 S0`) AND never turned back ON (`M106 P2 S[>0]`) anywhere after MACHINE_START_GCODE_END!
    post_start_gc = gc_txt.split("; MACHINE_START_GCODE_END", 1)[-1]
    aux_fan_on_cmds = re.findall(r"^[ \t]*M106[ \t]+P2[ \t]+S(?!0(?:\.0+)?(?:\s|;|$))\S+", post_start_gc, re.M)
    aux_fan_off = ("M106 P2 S0" in post_start_gc) and (len(aux_fan_on_cmds) == 0)

    aud = {
        "layers": layer,
        "printer_model_id": meta.get("printer_model_id"),
        "outside": meta.get("outside"),
        "prediction_s": pred_s,
        "prediction_min": round(pred_s / 60.0, 1),
        "prediction_h": round(pred_s / 3600.0, 2),
        "weight_g": round(wt_g, 2),
        "support_and_tower_g": round(wt_g * (e_sup_tower / e_total), 2),
        "filaments": [{"id": int(i), "type": t, "used_g": float(g)} for i, t, g in fil],
        "toolchanges": toolchanges,
        "l1_t1_e": round(l1_t1, 4),
        "t0_box": t0_box,
        "scarf_z_moves": scarf_z_moves,
        "l1_true_overlaps": true_overlaps,
        "l2_brim_overlap_mm": round(l2_over_brim_mm, 2),
        "l2_unbacked_overhang_mm": round(l2_outside_l1_model_mm, 2),
        "max_external_bridge_mm": max_ext_br,
        "max_overhang_wall_mm": max_ovh_wall,
        "max_unsupported_any_feature_mm": max_any_unbacked,
        "max_unsupported_by_feature_mm": max_by_feat_rounded,
        "max_continuous_unbacked_path_mm": max_cont_unbacked_rounded,
        "max_continuous_unbacked_by_feature_mm": max_cont_by_feat_rounded,
        "fast_unbacked_gap_infill_count": len(fast_unbacked_gap_infill),
        "max_internal_bridge_mm": round(max_int_br, 2),
        "top_continuous_unbacked_paths": top_cont_unbacked,
        "top_unsupported_all_features": top_unbacked_all,
        "top_external_bridges": top_ext_bridges,
        "top_overhang_walls": top_ovh_walls,
        "max_m620_temp": max_m620_temp,
        "aux_fan_off": aux_fan_off,
        "aux_fan_on_cmd_count": len(aux_fan_on_cmds),
        "canot_distinct_bores": len(valid_canot_bores),
        "canot_gcode_bore_loops": len(all_canot_ids),
        "canot_gcode_physical_id_mm": (
            [min(all_canot_ids), max(all_canot_ids)] if all_canot_ids else None
        ),
        "seam_audit": {
            "seam_pairs_checked": seam_pairs_checked,
            "flush_mating_plane_seams": flush_mating_plane_seams,
            "flush_mating_plane_seams_core": flush_mating_plane_seams_core,
            "flush_mating_plane_seams_cheek": flush_mating_plane_seams_cheek,
            "opposing_seam_pairs": opposing_seam_pairs,
            "chigiri_shoulder_seams": chigiri_shoulder_seams,
            "zlock_plug_wedge_seams": zlock_plug_wedge_seams,
        },
        "zlock_floor_sparse_infill_layers_le_1p65mm": sorted(zlock_floor_sparse_layers),
        "config_block_verified": config_verified,
    }

    assert aud["outside"] == "false", aud
    assert aud["printer_model_id"] == "N6", aud
    assert aud["support_and_tower_g"] == 0.0, aud
    assert aud["toolchanges"] == 0, aud
    assert aud["l1_t1_e"] == 0.0, aud
    assert aud["scarf_z_moves"] == 0, aud
    assert aud["l1_true_overlaps"] == 0, aud
    assert aud["l2_brim_overlap_mm"] <= 0.5, f"P1-C FAIL: L2 outer wall overlaps L1 brim by {aud['l2_brim_overlap_mm']} mm!"
    assert aud["l2_unbacked_overhang_mm"] <= 2.0, f"P1-C FAIL: L2 outer wall overhangs L1 model by {aud['l2_unbacked_overhang_mm']} mm!"
    assert aud["aux_fan_off"], f"P2-1 FAIL: aux fan not kept OFF (on_cmds={aux_fan_on_cmds[:3]})"
    assert aud["max_m620_temp"] <= max_m620_temp_limit, aud
    assert t0_box is not None and t0_box[0] >= 20.5 and t0_box[2] <= 250.5, aud
    assert t0_box[1] >= 4.0 and t0_box[3] <= 252.0, aud
    assert aud["max_external_bridge_mm"] <= 14.5, aud
    assert aud["max_overhang_wall_mm"] <= 14.5, aud
    assert aud["max_unsupported_any_feature_mm"] <= 14.5, (
        f"P1-D FAIL: unsupported span > 14.5 mm across all features: {aud['max_unsupported_by_feature_mm']} | top={top_unbacked_all[:3]}"
    )
    assert aud["max_continuous_unbacked_path_mm"] <= 14.5, (
        f"P1-1 FAIL: continuous unbacked path > 14.5 mm (mid-air U-turn!): {aud['max_continuous_unbacked_path_mm']} mm | top={top_cont_unbacked[:3]}"
    )
    assert aud["fast_unbacked_gap_infill_count"] == 0, (
        f"P1-D FAIL: fast (>100 mm/s) unbacked Gap infill spans detected: {fast_unbacked_gap_infill[:3]}"
    )
    if plate_tag in ("1plate", "coupon"):
        assert aud["seam_audit"]["seam_pairs_checked"] == 2, (
            f"P2-1 FAIL: mating-plane Z-seam audit did not run on {plate_tag}: {aud['seam_audit']}"
        )
    assert aud["seam_audit"]["opposing_seam_pairs"] == 0, (
        f"P1-A FAIL: opposing Core/Cheek Z-seams detected on flush mating plane: {aud['seam_audit']}"
    )
    assert aud["seam_audit"]["flush_mating_plane_seams"] <= 4, (
        f"P1-A FAIL: too many flush mating-plane Z-seams: {aud['seam_audit']}"
    )
    assert aud["seam_audit"]["chigiri_shoulder_seams"] == 0, (
        f"P2-5 FAIL: Chigiri Z-seams landed on 45-deg shoulders: {aud['seam_audit']}"
    )
    assert aud["seam_audit"]["zlock_plug_wedge_seams"] == 0, (
        f"P2-5 FAIL: Z-lock plug Z-seams landed on tapered Y wedge walls or corners: {aud['seam_audit']}"
    )
    assert len(aud["zlock_floor_sparse_infill_layers_le_1p65mm"]) == 0, (
        f"P2-4 FAIL: Z-lock channel floor (<=1.64 mm) is not 100% solid: {aud['zlock_floor_sparse_infill_layers_le_1p65mm']}"
    )
    want_bores = expected_canot_bores
    if want_bores is None and plate_tag in ("1plate", "coupon"):
        want_bores = 8 if plate_tag == "1plate" else 1
    assert all_canot_ids, "Expected closed circular CANOT M2 bore outer-wall loops in G-code"
    if want_bores is not None:
        assert aud["canot_distinct_bores"] == want_bores, (
            f"P1-5 FAIL: expected {want_bores} distinct CANOT bores (>=10 layers), found {aud['canot_distinct_bores']}"
        )
    assert 3.10 <= min(all_canot_ids) and max(all_canot_ids) <= 3.26, (
        f"CANOT M2 G-code physical ID drifted off 3.20 mm target: {aud['canot_gcode_physical_id_mm']}"
    )
    return aud


def slice_plate_x2d(
    *,
    input_3mf: Path,
    out_dir: Path,
    tag: str,
    filament: str = "pla-matte",
    write_audit_to: Path | None = None,
    studio_bin: Path = DEFAULT_STUDIO,
    bbl_root: Path = DEFAULT_BBL_ROOT,
) -> dict[str, Any]:
    """Slice a single-plate 3MF via stock-first Bambu Studio CLI and verify G-code."""
    assert studio_bin.exists(), f"Bambu Studio CLI not found at {studio_bin} (pass --studio or BAMBU_STUDIO_BIN)"
    assert bbl_root.exists(), f"Bambu Studio BBL profiles not found at {bbl_root} (pass --bbl-root or BAMBU_BBL_PROFILES)"

    sdir = out_dir / f"slice-{tag}-{filament}"
    sdir.mkdir(parents=True, exist_ok=True)
    datadir = out_dir / ".bambu-datadir"

    paths = flatten_x2d_profiles(sdir / "profiles", filament, bbl_root=bbl_root)
    out_fname = f"maru60-bottomcase-3pc-{tag}-{filament}.gcode.3mf"
    cmd = [
        str(studio_bin),
        "--datadir",
        str(datadir),
        "--load-settings",
        f"{paths['machinePath']};{paths['processPath']}",
        "--load-filaments",
        paths["filamentPath"],
        "--arrange",
        "0",
        "--orient",
        "0",
        "--slice",
        "0",
        "--outputdir",
        str(sdir),
        "--export-3mf",
        out_fname,
        str(input_3mf),
    ]
    t0 = time.time()
    with (sdir / "cli.log").open("w") as fh:
        rc = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, timeout=300).returncode
    assert rc == 0, f"Bambu Studio failed (rc={rc}); see {sdir / 'cli.log'}"
    rj = json.loads((sdir / "result.json").read_text())
    assert rj["return_code"] == 0, rj.get("error_string")

    gcode_3mf = sdir / out_fname
    aud = audit_gcode_3mf(
        gcode_3mf,
        max_m620_temp_limit=FILAMENT_RECIPES[filament]["max_m620_temp"],
        plate_tag=tag,
    )
    aud["plate_tag"] = tag
    aud["input_3mf_name"] = input_3mf.name
    aud["input_3mf_sha256"] = _sha256(input_3mf)
    aud["filament_recipe"] = filament
    aud["filament_profile"] = FILAMENT_RECIPES[filament]["leaf"]
    aud["process_overrides"] = PROC_PRINTER_ONLY
    aud["slice_wall_s"] = round(time.time() - t0, 1)
    aud["warning"] = rj["sliced_plates"][0].get("warning_message", "")

    (sdir / f"slice-audit-{tag}-{filament}.json").write_text(json.dumps(aud, indent=2) + "\n")
    if write_audit_to is not None:
        write_audit_to.parent.mkdir(parents=True, exist_ok=True)
        write_audit_to.write_text(json.dumps(aud, indent=2) + "\n")
    return aud


def main() -> None:
    parser = argparse.ArgumentParser(description="Slice & audit Maru60 3pc-Core208-PrinterOnly on Bambu Lab X2D.")
    parser.add_argument("--filament", choices=sorted(FILAMENT_RECIPES), default="pla-matte")
    parser.add_argument("--target", choices=("1plate", "coupon"), default="1plate")
    parser.add_argument("--input-3mf", type=Path, default=None, help="Override input 3MF path")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_BUILD_DIR, help="Output directory (gitignored)")
    parser.add_argument(
        "--publish-audit",
        action="store_true",
        help="Write slim JSON audit summary into models/bottomcase-3pc-core208-printer-only/",
    )
    parser.add_argument("--studio", type=Path, default=DEFAULT_STUDIO)
    parser.add_argument("--bbl-root", type=Path, default=DEFAULT_BBL_ROOT)
    args = parser.parse_args()

    in_3mf = args.input_3mf or (args.out_dir / f"maru60-bottomcase-3pc-{args.target}.3mf")
    audit_dst = PUBLISH_DIR / f"slice-audit-{args.target}-{args.filament}.json" if args.publish_audit else None
    aud = slice_plate_x2d(
        input_3mf=in_3mf,
        out_dir=args.out_dir,
        tag=args.target,
        filament=args.filament,
        write_audit_to=audit_dst,
        studio_bin=args.studio,
        bbl_root=args.bbl_root,
    )
    print(
        f"[PASS X2D {args.target.upper()} {args.filament.upper()}] {aud['prediction_h']:.2f} h ({aud['prediction_min']} min) | "
        f"{aud['weight_g']:.1f} g | sup={aud['support_and_tower_g']:.1f} g | TC={aud['toolchanges']} | "
        f"X=[{aud['t0_box'][0]}..{aud['t0_box'][2]}] Y=[{aud['t0_box'][1]}..{aud['t0_box'][3]}] | "
        f"any_unb={aud['max_unsupported_any_feature_mm']} mm (br={aud['max_external_bridge_mm']}, ovh={aud['max_overhang_wall_mm']}) | "
        f"L2_brim={aud['l2_brim_overlap_mm']} mm | CANOT={aud['canot_distinct_bores']}x {aud['canot_gcode_physical_id_mm']} | "
        f"seams={aud['seam_audit']} | cfg=OK"
    )


if __name__ == "__main__":
    main()
