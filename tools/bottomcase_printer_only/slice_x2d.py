"""Stock-first Bambu Lab X2D single-plate slicer & strict G-code auditor for `3pc-Core208-PrinterOnly`.

Follows the Bambu Lab X2D stock-first slicing runbook:
  - Official Bambu Studio CLI (`~/.local/bin/bambu-studio`) with live `inherits`/`include` flattening
  - Default `Bambu PLA Matte @BBL X2D 0.4 nozzle` (optional `Bambu PET-CF @BBL X2D 0.4 nozzle`)
  - Honest 3D torsional infill (`cubic`, `20%`) + `wall_loops = 5` + `0-deg` longitudinal `alignedrectilinear`
    top/bottom/internal solid skins (`5 / 5` symmetric shells to eliminate bimetallic warp)
  - `enable_support = 0` (`0.0 g` support, `0` toolchanges, single-nozzle `T0`)
  - `M106 P2 S0` aux fan OFF + slow Layer 1 (`20 / 35 / 250`) for flat Textured PEI adhesion
  - Strict G-code verification:
      * Embedded `; CONFIG_BLOCK_START` .. `; CONFIG_BLOCK_END` parity check against requested overrides
      * Fine `1.0 mm` grid bridge & overhang-wall detector (honestly reporting Ø13.6 mm bumpon & 15.1 mm USB roofs)
      * Layer-1 duplicate overlap audit + Layer-2 brim-fusion overhang guard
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
    "xy_hole_compensation": "0.06",
    "brim_type": "outer_only",
    "brim_width": "4",
    "brim_object_gap": "0.14",
    "initial_layer_speed": ["20"] * 6,
    "initial_layer_infill_speed": ["35"] * 6,
    "initial_layer_acceleration": ["250"] * 6,
    "seam_position": "aligned",
    "override_filament_scarf_seam_setting": "0",
    "seam_slope_type": "none",
    "bridge_angle": "90",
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
    "brim_type",
    "brim_width",
    "seam_position",
    "seam_slope_type",
    "bridge_angle",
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


def audit_gcode_3mf(gcode_3mf: Path, *, max_m620_temp_limit: int) -> dict[str, Any]:
    """Run strict X2D single-plate G-code safety, CONFIG_BLOCK parity, L1 overlap, L2 brim-fusion, & 1 mm bridge audit."""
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
        if got != want:
            config_mismatches[k] = {"wanted": want, "actual": got}
    assert not config_mismatches, f"Bambu Studio silently overrode process keys: {config_mismatches}"

    tool, layer, feat = 0, 0, "?"
    lx = ly = None
    cur_z = 0.0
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

    # Fine 1.0 mm occupancy grid (sampled every 0.5 mm) for accurate unsupported bridge/overhang detection
    prev_pts: set[tuple[int, int]] = set()
    cur_pts: set[tuple[int, int]] = set()
    l1_model_pts: set[tuple[int, int]] = set()
    l2_brim_overhang_mm = 0.0

    max_ext_br = 0.0
    max_ovh_wall = 0.0
    max_int_br = 0.0
    ext_bridges: list[dict[str, Any]] = []
    ovh_walls: list[dict[str, Any]] = []

    for ln in gc_txt.splitlines():
        if ln.startswith("M620.10"):
            mt = re.search(r"T(\d+)", ln)
            if mt:
                max_m620_temp = max(max_m620_temp, int(mt.group(1)))
        if ln.startswith("; CHANGE_LAYER"):
            prev_pts = cur_pts
            cur_pts = set()
            layer += 1
            started = True
            continue
        if ln.startswith("; Z_HEIGHT:"):
            try:
                cur_z = float(ln.split(":", 1)[1].strip())
            except ValueError:
                pass
            continue
        if ln.startswith("; FEATURE: "):
            feat = ln[11:].strip()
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
                # Populate 1.0 mm occupancy grid (excluding Skirt/Brim from structural backing!)
                steps = max(1, int(math.ceil(seg / 0.5)))
                is_model_feat = feat not in ("Brim", "Skirt", "Prime tower")
                if is_model_feat:
                    for si in range(steps + 1):
                        t = si / steps
                        gx = int(round(lx + (nx - lx) * t))
                        gy = int(round(ly + (ny - ly) * t))
                        cur_pts.add((gx, gy))
                        if layer == 1:
                            l1_model_pts.add((gx, gy))

                # Check Layer-2 overhang outside Layer-1 model footprint (catches L2-to-brim fusion!)
                if layer == 2 and feat in ("Overhang wall", "Bridge", "Outer wall") and seg > 0.5:
                    mx_g = int(round((lx + nx) * 0.5))
                    my_g = int(round((ly + ny) * 0.5))
                    backed_l1 = any((mx_g + dx, my_g + dy) in l1_model_pts for dx in (-1, 0, 1) for dy in (-1, 0, 1))
                    if not backed_l1:
                        l2_brim_overhang_mm += seg

                # Fine 1.0 mm unsupported bridge / overhang wall audit
                if feat in ("Bridge", "Overhang wall") and seg > 0.5:
                    # Measure longest contiguous unbacked span along the segment using 1.0 mm grid
                    unbacked_samples = 0
                    max_run = 0
                    for si in range(steps + 1):
                        t = si / steps
                        gx = int(round(lx + (nx - lx) * t))
                        gy = int(round(ly + (ny - ly) * t))
                        if (gx, gy) not in prev_pts:
                            unbacked_samples += 1
                            if unbacked_samples > max_run:
                                max_run = unbacked_samples
                        else:
                            unbacked_samples = 0
                    unbacked_len = (max_run / steps) * seg if steps > 0 else 0.0
                    if unbacked_len > 2.5:
                        rec = {
                            "layer": layer,
                            "z_mm": round(cur_z, 2),
                            "x_mid": round((lx + nx) * 0.5, 1),
                            "y_mid": round((ly + ny) * 0.5, 1),
                            "len_mm": round(unbacked_len, 2),
                        }
                        if feat == "Bridge":
                            if unbacked_len > max_ext_br:
                                max_ext_br = unbacked_len
                            ext_bridges.append(rec)
                        else:
                            if unbacked_len > max_ovh_wall:
                                max_ovh_wall = unbacked_len
                            ovh_walls.append(rec)
                elif feat == "Internal bridge" and seg > max_int_br:
                    max_int_br = seg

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
            lx, ly = nx, ny

    meta = dict(re.findall(r'<metadata key="([^"]+)" value="([^"]*)"', info))
    fil = re.findall(r'<filament id="(\d+)"[^>]*type="([^"]+)"[^>]*used_g="([^"]+)"', info)

    e_total = sum(e_by.values()) or 1.0
    e_sup_tower = sum(
        e for (_, f), e in e_by.items() if f in ("Support", "Support interface", "Support transition", "Prime tower")
    )
    wt_g = float(meta.get("weight", 0.0))
    t0_box = [round(v, 1) for v in box[0]] if 0 in box else None
    pred_s = int(meta.get("prediction", 0))

    top_ext_bridges = sorted(ext_bridges, key=lambda r: -r["len_mm"])[:6]
    top_ovh_walls = sorted(ovh_walls, key=lambda r: -r["len_mm"])[:6]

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
        "l2_unbacked_overhang_mm": round(l2_brim_overhang_mm, 2),
        "max_external_bridge_mm": round(max_ext_br, 2),
        "max_overhang_wall_mm": round(max_ovh_wall, 2),
        "max_internal_bridge_mm": round(max_int_br, 2),
        "top_external_bridges": top_ext_bridges,
        "top_overhang_walls": top_ovh_walls,
        "max_m620_temp": max_m620_temp,
        "aux_fan_off": "M106 P2 S0" in gc_txt,
        "config_block_verified": config_verified,
    }

    assert aud["outside"] == "false", aud
    assert aud["printer_model_id"] == "N6", aud
    assert aud["support_and_tower_g"] == 0.0, aud
    assert aud["toolchanges"] == 0, aud
    assert aud["l1_t1_e"] == 0.0, aud
    assert aud["scarf_z_moves"] == 0, aud
    assert aud["l1_true_overlaps"] == 0, aud
    assert aud["l2_unbacked_overhang_mm"] <= 15.0, f"Layer-2 overhang fused toward brim: {aud['l2_unbacked_overhang_mm']} mm"
    assert aud["aux_fan_off"], aud
    assert aud["max_m620_temp"] <= max_m620_temp_limit, aud
    assert t0_box is not None and t0_box[0] >= 20.5 and t0_box[2] <= 250.5, aud
    assert t0_box[1] >= 4.0 and t0_box[3] <= 252.0, aud
    assert aud["max_external_bridge_mm"] <= 16.5, aud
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
    aud = audit_gcode_3mf(gcode_3mf, max_m620_temp_limit=FILAMENT_RECIPES[filament]["max_m620_temp"])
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
        f"ext_br={aud['max_external_bridge_mm']} mm | ovh_w={aud['max_overhang_wall_mm']} mm | "
        f"L2_ovh={aud['l2_unbacked_overhang_mm']} mm | L1_ov=0 | cfg=OK"
    )


if __name__ == "__main__":
    main()
