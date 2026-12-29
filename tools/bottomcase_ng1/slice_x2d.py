"""Stock-first Bambu Lab X2D single-plate slicer & strict G-code auditor for Maru60 NG1.

Implements the NG1 zero-glue PET-CF (default) / PLA-CF (optional) recipe:
  - Official Bambu Studio CLI (`~/.local/bin/bambu-studio`) with live `inherits`/`include` flattening
  - 0-deg longitudinal stiffness: `wall_loops = 5`, `infill_direction = 0`, `20%` `rectilinear`,
    `alignedrectilinear` top/bottom/internal solid infill
  - Symmetric top/bottom skins (`5 / 5`) to cancel bimetallic curl
  - `enable_support = 0` (`0.0 g` support, `0` toolchanges, single-nozzle `T0`)
  - `seam_slope_type = none`, `override_filament_scarf_seam_setting = 0`
  - `M106 P2 S0` aux fan OFF + `G4 P600000` 10-min thermal bed soak
"""
from __future__ import annotations

import argparse
import collections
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
DEFAULT_BUILD_DIR = ROOT / "build/bottomcase-ng1-triplespar"
PUBLISH_DIR = ROOT / "models/bottomcase-ng1-triplespar-petcf"

PROC_NG1_SYM: dict[str, Any] = {
    "enable_support": "0",
    "wall_loops": "5",
    "line_width": "0.48",
    "outer_wall_line_width": "0.46",
    "inner_wall_line_width": "0.48",
    "sparse_infill_line_width": "0.48",
    "top_surface_line_width": "0.45",
    "sparse_infill_density": "20%",
    "sparse_infill_pattern": "rectilinear",
    "infill_direction": "0",
    "top_surface_pattern": "alignedrectilinear",
    "bottom_surface_pattern": "alignedrectilinear",
    "internal_solid_infill_pattern": "alignedrectilinear",
    "top_shell_layers": "5",
    "bottom_shell_layers": "5",
    "wall_sequence": "inner-outer-inner wall",
    "precise_outer_wall": "1",
    "xy_hole_compensation": "0.08",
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

FILAMENT_RECIPES: dict[str, dict[str, Any]] = {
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
                "; filament start gcode - Maru60 NG1 X2D PET-CF recipe\n"
                "M190 S100 ; uniform 100C PEI bed\n"
                "G4 P600000 ; 10-min thermal bed soak\n"
                "M106 P2 S0 ; aux fan OFF\n"
            ],
        },
    },
    "placf": {
        "leaf": "Bambu PLA-CF @BBL X2D 0.4 nozzle",
        "color": "#4D5054",
        "max_m620_temp": 260,
        "overrides": {
            "nozzle_temperature": ["230"],
            "nozzle_temperature_initial_layer": ["230"],
            "textured_plate_temp_initial_layer": ["55"],
            "textured_plate_temp": ["55"],
            "additional_cooling_fan_speed": ["0"],
            "close_fan_the_first_x_layers": ["4"],
            "filament_start_gcode": [
                "; filament start gcode - Maru60 NG1 X2D PLA-CF recipe\n"
                "M190 S55 ; uniform 55C PEI bed\n"
                "G4 P600000 ; 10-min thermal bed soak\n"
                "M106 P2 S0 ; aux fan OFF\n"
            ],
        },
    },
}

_PROFILE_INDEX: dict[tuple[Path, str], dict[str, dict[str, Any]]] = {}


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
    """Resolve official Bambu Studio X2D inherits + include chains for single-nozzle NG1 printing."""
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
    proc.update(PROC_NG1_SYM)
    proc["curr_bed_type"] = "Textured PEI Plate"
    proc["version"] = "02.09.00.89"
    proc["from"] = "system"
    proc["instantiation"] = "true"
    proc["name"] = f"maru60-ng1-{filament_key}"
    proc["print_settings_id"] = f"maru60-ng1-{filament_key}"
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


def audit_gcode_3mf(gcode_3mf: Path, *, max_m620_temp_limit: int) -> dict[str, Any]:
    """Run strict X2D single-plate G-code safety & bridge audit."""
    with zipfile.ZipFile(gcode_3mf) as zf:
        gc_txt = zf.read("Metadata/plate_1.gcode").decode("utf-8", "ignore")
        info = zf.read("Metadata/slice_info.config").decode("utf-8", "ignore")

    tool, layer, feat = 0, 0, "?"
    lx = ly = None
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
    prev_pts: set[tuple[int, int]] = set()
    cur_pts: set[tuple[int, int]] = set()
    max_ext_br = 0.0
    max_int_br = 0.0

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
                steps = max(1, int(seg / 2.5))
                for si in range(steps + 1):
                    t = si / steps
                    cur_pts.add((int((lx + (nx - lx) * t) / 5.0), int((ly + (ny - ly) * t) / 5.0)))
                if feat == "Bridge":
                    cx_g, cy_g = int(((lx + nx) * 0.5) / 5.0), int(((ly + ny) * 0.5) / 5.0)
                    backed = any((cx_g + dx, cy_g + dy) in prev_pts for dx in (-1, 0, 1) for dy in (-1, 0, 1))
                    if not backed and seg > max_ext_br:
                        max_ext_br = seg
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

    aud = {
        "layers": layer,
        "printer_model_id": meta.get("printer_model_id"),
        "outside": meta.get("outside"),
        "prediction_s": pred_s,
        "prediction_h": round(pred_s / 3600.0, 2),
        "weight_g": round(wt_g, 2),
        "support_and_tower_g": round(wt_g * (e_sup_tower / e_total), 2),
        "filaments": [{"id": int(i), "type": t, "used_g": float(g)} for i, t, g in fil],
        "toolchanges": toolchanges,
        "l1_t1_e": round(l1_t1, 4),
        "t0_box": t0_box,
        "scarf_z_moves": scarf_z_moves,
        "l1_true_overlaps": true_overlaps,
        "max_external_bridge_mm": round(max_ext_br, 2),
        "max_internal_bridge_mm": round(max_int_br, 2),
        "max_m620_temp": max_m620_temp,
        "aux_fan_off": "M106 P2 S0" in gc_txt,
        "bed_soak_10m": "G4 P600000" in gc_txt,
    }

    assert aud["outside"] == "false", aud
    assert aud["printer_model_id"] == "N6", aud
    assert aud["support_and_tower_g"] == 0.0, aud
    assert aud["toolchanges"] == 0, aud
    assert aud["l1_t1_e"] == 0.0, aud
    assert aud["scarf_z_moves"] == 0, aud
    assert aud["l1_true_overlaps"] == 0, aud
    assert aud["aux_fan_off"] and aud["bed_soak_10m"], aud
    assert aud["max_m620_temp"] <= max_m620_temp_limit, aud
    assert t0_box is not None and t0_box[0] >= 20.5 and t0_box[2] <= 250.5, aud
    assert t0_box[1] >= 4.0 and t0_box[3] <= 252.0, aud
    assert aud["max_external_bridge_mm"] <= 16.5, aud
    return aud


def slice_ng1_x2d(
    *,
    input_3mf: Path,
    out_dir: Path,
    filament: str = "petcf",
    write_audit_to: Path | None = None,
    studio_bin: Path = DEFAULT_STUDIO,
    bbl_root: Path = DEFAULT_BBL_ROOT,
) -> dict[str, Any]:
    """Slice single-plate NG1 3MF using stock-first Bambu Studio CLI and verify G-code."""
    assert studio_bin.exists(), f"Bambu Studio CLI not found at {studio_bin} (pass --studio or BAMBU_STUDIO_BIN)"
    assert bbl_root.exists(), f"Bambu Studio BBL profiles not found at {bbl_root} (pass --bbl-root or BAMBU_BBL_PROFILES)"

    sdir = out_dir / f"slice-{filament}"
    sdir.mkdir(parents=True, exist_ok=True)
    datadir = out_dir / ".bambu-datadir"

    paths = flatten_x2d_profiles(sdir / "profiles", filament, bbl_root=bbl_root)
    out_fname = f"maru60-bottomcase-ng1-1plate-{filament}.gcode.3mf"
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
    aud["filament_recipe"] = filament
    aud["filament_profile"] = FILAMENT_RECIPES[filament]["leaf"]
    aud["process_overrides"] = PROC_NG1_SYM
    aud["slice_wall_s"] = round(time.time() - t0, 1)
    aud["warning"] = rj["sliced_plates"][0].get("warning_message", "")

    (sdir / f"slice-audit-{filament}.json").write_text(json.dumps(aud, indent=2) + "\n")
    if write_audit_to is not None:
        write_audit_to.parent.mkdir(parents=True, exist_ok=True)
        write_audit_to.write_text(json.dumps(aud, indent=2) + "\n")
    return aud


def main() -> None:
    parser = argparse.ArgumentParser(description="Slice & audit Maru60 NG1 single-plate 3MF on Bambu Lab X2D.")
    parser.add_argument("--filament", choices=sorted(FILAMENT_RECIPES), default="petcf")
    parser.add_argument(
        "--input-3mf",
        type=Path,
        default=DEFAULT_BUILD_DIR / "maru60-bottomcase-ng1-1plate.3mf",
        help="Input single-plate painted 3MF",
    )
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_BUILD_DIR, help="Output directory (gitignored)")
    parser.add_argument(
        "--publish-audit",
        action="store_true",
        help="Write slim JSON audit summary into models/bottomcase-ng1-triplespar-petcf/",
    )
    parser.add_argument(
        "--studio",
        type=Path,
        default=DEFAULT_STUDIO,
        help="Path to bambu-studio CLI binary (or set BAMBU_STUDIO_BIN)",
    )
    parser.add_argument(
        "--bbl-root",
        type=Path,
        default=DEFAULT_BBL_ROOT,
        help="Path to Bambu Studio resources/profiles/BBL directory (or set BAMBU_BBL_PROFILES)",
    )
    args = parser.parse_args()

    audit_dst = PUBLISH_DIR / f"slice-audit-{args.filament}.json" if args.publish_audit else None
    aud = slice_ng1_x2d(
        input_3mf=args.input_3mf,
        out_dir=args.out_dir,
        filament=args.filament,
        write_audit_to=audit_dst,
        studio_bin=args.studio,
        bbl_root=args.bbl_root,
    )
    print(
        f"[PASS X2D {args.filament.upper()}] {aud['prediction_h']:.2f} h | {aud['weight_g']:.1f} g | "
        f"sup={aud['support_and_tower_g']:.1f} g | TC={aud['toolchanges']} | "
        f"X=[{aud['t0_box'][0]}..{aud['t0_box'][2]}] Y=[{aud['t0_box'][1]}..{aud['t0_box'][3]}] | "
        f"ext_br={aud['max_external_bridge_mm']} mm | int_br={aud['max_internal_bridge_mm']} mm | L1_ov=0"
    )


if __name__ == "__main__":
    main()
