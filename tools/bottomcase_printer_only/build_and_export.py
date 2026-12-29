"""Build, strictly verify, and optionally publish Maru60 `3pc-Core208-PrinterOnly` 3MFs & expanded fit coupon."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import build_bottomcase_draft as bc
from maru60.mesh_io import to_trimesh, write_3mf
from tools.bottomcase_printer_only.geometry import (
    BOARD,
    KEY_GRADES,
    PLUG_GRADES,
    _hardware_seam_spec,
    build_fit_coupon,
    build_printer_only_bottomcase,
    place_coupon_plate_hot_center,
    place_single_plate_hot_center,
    write_single_object_painted_3mf,
)
from tools.bottomcase_printer_only.verify import verify_printer_only

DEFAULT_BUILD_DIR = ROOT / "build/bottomcase-3pc-core208-printer-only"
PUBLISH_DIR = ROOT / "models/bottomcase-3pc-core208-printer-only"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _center_for_bed(tm):
    m = tm.copy()
    (x0, y0, z0), (x1, y1, _) = m.bounds
    m.apply_translation([bc.BED / 2.0 - (x0 + x1) / 2.0, bc.BED / 2.0 - (y0 + y1) / 2.0, -z0])
    return m


def build_and_export(
    *,
    board: str = BOARD,
    out_dir: Path = DEFAULT_BUILD_DIR,
    publish: bool = False,
) -> dict[str, Any]:
    t0 = time.time()
    out_dir.mkdir(parents=True, exist_ok=True)

    built = build_printer_only_bottomcase(board=board)
    coupon = build_fit_coupon(built)

    # Export world + print STLs + individual 3MFs (keep unshifted TO_PRINT meshes for exact seam-plane painting!)
    orig_print_meshes = {}
    print_meshes_centered = {}
    individual_3mfs: dict[str, Path] = {}
    for pname, mf in built.parts.items():
        tm_w = to_trimesh(mf, single_shell=True)
        tm_w.export(out_dir / f"{pname}-world.stl")

        tm_p = to_trimesh(mf.transform(bc.TO_PRINT), single_shell=True)
        tm_p.apply_translation([0.0, 0.0, -float(tm_p.bounds[0][2])])
        orig_print_meshes[pname] = tm_p

        tm_p_centered = _center_for_bed(tm_p)
        tm_p_centered.export(out_dir / f"{pname}-print.stl")
        print_meshes_centered[pname] = tm_p_centered

        p3mf = out_dir / f"maru60-bottomcase-3pc-{pname}.3mf"
        write_3mf(
            p3mf,
            f"Maru60 3pc-Core208-PrinterOnly Bottom Case — {pname}",
            [(pname, tm_p_centered)],
            fine_layer_z=None,
        )
        individual_3mfs[pname] = p3mf

    # Export seated world-frame Chigiri + Z-lock + filler plug STLs
    for kname, kmf in built.keys_seated.items():
        to_trimesh(kmf, single_shell=True).export(out_dir / f"{kname}-world.stl")

    # Export local print-frame hardware STLs + standalone replacement pack (3 Chigiri + Z-lock key + 3 Z-lock plugs)
    key_meshes_print = {}
    zlock_key_tm = to_trimesh(built.zlock_key_local, single_shell=True)
    zlock_key_tm.apply_translation([0.0, 0.0, -float(zlock_key_tm.bounds[0][2])])
    zlock_key_tm.export(out_dir / "zlock-key-print.stl")

    zlock_plugs_print = {}
    for grade in ("loose", "nom", "tight"):
        ptm = to_trimesh(built.zlock_plug_variants_local[grade], single_shell=True)
        ptm.apply_translation([0.0, 0.0, -float(ptm.bounds[0][2])])
        zlock_plugs_print[grade] = ptm
        ptm.export(out_dir / f"zlock-plug-{grade}-print.stl")
    zlock_plugs_print["nom"].export(out_dir / "zlock-plug-print.stl")

    pack_items: list[tuple[str, Any, str]] = []
    for grade in ("loose", "nom", "tight"):
        ktm = to_trimesh(built.key_variants_local[grade], single_shell=True)
        ktm.apply_translation([0.0, 0.0, -float(ktm.bounds[0][2])])
        key_meshes_print[grade] = ktm
        ktm.export(out_dir / f"chigiri-key-{grade}-print.stl")
        pack_items.append((f"Chigiri_{grade}", ktm, "chigiri"))
    pack_items.append(("ZLock_Key", zlock_key_tm, "zlock_key"))
    for grade in ("loose", "nom", "tight"):
        pack_items.append((f"ZLock_Plug_{grade}", zlock_plugs_print[grade], "zlock_plug"))

    gap_pack = 11.5
    widths = [float(m.bounds[1][0] - m.bounds[0][0]) for _, m, _ in pack_items]
    tot_w = sum(widths) + (len(pack_items) - 1) * gap_pack
    xk = 135.5 - tot_w / 2.0
    key_pack_placed = []
    for (pname_k, km, hkind), wk in zip(pack_items, widths):
        kc = km.copy()
        (kx0, ky0, kz0), (_, ky1, _) = kc.bounds
        kc.apply_translation([xk - kx0, 128.0 - (ky0 + ky1) / 2.0, -kz0])
        key_pack_placed.append((pname_k, kc, _hardware_seam_spec(kc, hkind)))
        xk += wk + gap_pack

    key_pack_3mf = out_dir / "maru60-bottomcase-3pc-chigiri-keys-pack.3mf"
    write_single_object_painted_3mf(
        key_pack_placed,
        key_pack_3mf,
        title="Maru60 3pc-Core208-PrinterOnly — Replacement Hardware Pack (Chigiri -, 0, + & Z-Lock Key + Plugs -, 0, +)",
        obj_name="Maru60_PrinterOnly_HardwarePack",
    )

    # Export single-plate painted 3MF (all 13 parts: Core + 2 Cheeks + 4 Chigiri + 2 Z-Lock Keys + 4 Z-Lock Plugs 0/+)
    placed_main = place_single_plate_hot_center(
        orig_print_meshes["core"],
        orig_print_meshes["cheek-right"],
        orig_print_meshes["cheek-left"],
        key_meshes_print["nom"],
        key_meshes_print["tight"],
        zlock_key_tm,
        zlock_plugs_print["nom"],
        zlock_plugs_print["tight"],
        core_orig_print=orig_print_meshes["core"],
        cheek_right_orig_print=orig_print_meshes["cheek-right"],
        cheek_left_orig_print=orig_print_meshes["cheek-left"],
    )
    one_plate_3mf = out_dir / "maru60-bottomcase-3pc-1plate.3mf"
    write_single_object_painted_3mf(placed_main, one_plate_3mf)

    # Export expanded 12-part calibration coupon 3MF (front+mid dovetails, Z-lock+3 plugs, Chigiri+3 keys, USB-C, CANOT lug)
    coupon_meshes_print = {}
    for cname, cmf in coupon.parts.items():
        ctm = to_trimesh(cmf.transform(bc.TO_PRINT), single_shell=True)
        ctm.apply_translation([0.0, 0.0, -float(ctm.bounds[0][2])])
        ctm.export(out_dir / f"{cname}-print.stl")
        coupon_meshes_print[cname] = ctm
    placed_coupon = place_coupon_plate_hot_center(coupon_meshes_print, key_meshes_print, zlock_key_tm, zlock_plugs_print)
    coupon_3mf = out_dir / "maru60-bottomcase-3pc-coupon.3mf"
    write_single_object_painted_3mf(
        placed_coupon,
        coupon_3mf,
        title="Maru60 3pc-Core208-PrinterOnly — Expanded Dry-Fit, Z-Lock, Chigiri & CANOT Calibration Coupon",
        obj_name="Maru60_PrinterOnly_FitCoupon",
    )

    exported_3mfs = {
        "1plate": one_plate_3mf,
        "coupon": coupon_3mf,
        "chigiri-keys-pack": key_pack_3mf,
        **individual_3mfs,
    }
    verification = verify_printer_only(built, coupon, exported_3mfs=exported_3mfs)
    verification["elapsed_s"] = round(time.time() - t0, 2)

    (out_dir / "metadata.json").write_text(json.dumps(built.metadata, indent=2) + "\n")
    (out_dir / "coupon-metadata.json").write_text(json.dumps(coupon.metadata, indent=2) + "\n")
    (out_dir / "verification.json").write_text(json.dumps(verification, indent=2) + "\n")

    if publish:
        PUBLISH_DIR.mkdir(parents=True, exist_ok=True)
        published_files: dict[str, dict[str, Any]] = {}
        for label, src in exported_3mfs.items():
            dst = PUBLISH_DIR / src.name
            dst.write_bytes(src.read_bytes())
            published_files[src.name] = {
                "role": label,
                "bytes": dst.stat().st_size,
                "sha256": _sha256(dst),
            }
        (PUBLISH_DIR / "verification.json").write_text(json.dumps(verification, indent=2) + "\n")
        manifest = {
            "architecture": built.metadata["architecture"],
            "board": board,
            "compatible_topcase": built.metadata["compatible_topcase"],
            "default_filament": built.metadata["default_filament"],
            "verification_status": verification["status"],
            "key_grades": KEY_GRADES,
            "plug_grades": PLUG_GRADES,
            "files": published_files,
            "spec": built.metadata,
            "coupon": coupon.metadata,
        }
        (PUBLISH_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

    return verification


def main() -> None:
    parser = argparse.ArgumentParser(description="Build & verify Maru60 3pc-Core208-PrinterOnly bottom case.")
    parser.add_argument("--board", default=BOARD, help="Target PCB board spec (default: 6095-trimode)")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_BUILD_DIR, help="Working build directory")
    parser.add_argument("--publish", action="store_true", help="Publish verified 3MFs and manifest under models/")
    args = parser.parse_args()

    rep = build_and_export(board=args.board, out_dir=args.out_dir, publish=args.publish)
    print(f"[PASS] Maru60 3pc-Core208-PrinterOnly verified in {rep['elapsed_s']} s -> {args.out_dir}")
    for pname, st in rep["parts"].items():
        print(
            f"  - {pname:12s}: {st['print_extents_mm']} mm | {st['volume_cm3']:5.2f} cm^3 | "
            f"bed={st['bed_contact_mm2']:.0f} mm^2 | non_stock_ovh<35={st['horiz_overhang_lt_35deg_non_stock_mm2']:.1f} mm^2"
        )
    print(
        f"  - 1-plate X2D : {rep['single_plate_x2d_bounds']['part_count']} parts | "
        f"X={rep['single_plate_x2d_bounds']['x_mm']} Y={rep['single_plate_x2d_bounds']['y_mm']} "
        f"(min_gap={rep['single_plate_x2d_bounds']['min_inter_part_xy_gap_mm']} mm)"
    )
    print(
        f"  - Coupon X2D  : {rep['coupon_plate_x2d_bounds']['part_count']} parts | "
        f"X={rep['coupon_plate_x2d_bounds']['x_mm']} Y={rep['coupon_plate_x2d_bounds']['y_mm']} "
        f"(min_gap={rep['coupon_plate_x2d_bounds']['min_inter_part_xy_gap_mm']} mm)"
    )
    bp = rep["bumpon_5foot_verification"]
    print(
        f"  - 5-Foot BP   : {bp['total_pockets']} pockets (corners={bp['corner_depth_mm']} mm, "
        f"center={bp['center_depth_mm']} mm / +{bp['center_touchstop_recess_mm']} mm default-empty, "
        f"min_floor_above={bp['min_solid_floor_above_center_pocket_mm']} mm)"
    )
    kin = rep["kinematic_assembly"]
    dt = rep["dovetail_normal_clearance_mm"]
    cw = rep["chigiri_wedge_tightening"]
    cb = rep["canot_m2_bores"]
    print(
        f"  - Z-Lock & 6DOF: cheek-Z' lock L/R={kin['cheek_left_neg_z_retention_at_0p5mm_mm3']}/{kin['cheek_right_neg_z_retention_at_0p5mm_mm3']} mm^3 | "
        f"plug_stop={kin['zlock_backout_plug_stop_at_0p6mm_mm3']} mm^3 | "
        f"dovetail_clear={dt}"
    )
    print(
        f"  - Chigiri/CANOT: stroke={cw['stroke_reserve_mm']} mm, nom@-0.5mm core/cheek="
        f"{cw['nom_pressed_0p50mm_core_engagement_mm3']}/{cw['nom_pressed_0p50mm_cheek_engagement_mm3']} mm^3 | "
        f"CANOT={cb['found_deep_slice_zp18p8']}/8 d={cb['measured_diameter_range_mm']} mm"
    )
    if args.publish:
        print(f"  - Published   : {PUBLISH_DIR}")


if __name__ == "__main__":
    main()
