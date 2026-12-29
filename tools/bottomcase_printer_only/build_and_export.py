"""Build, strictly verify, and optionally publish Maru60 `3pc-Core208-PrinterOnly` 3MFs & fit coupon."""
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

    # Export world + print STLs + individual 3MFs
    print_meshes = {}
    individual_3mfs: dict[str, Path] = {}
    for pname, mf in built.parts.items():
        tm_w = to_trimesh(mf, single_shell=True)
        tm_w.export(out_dir / f"{pname}-world.stl")

        tm_p = to_trimesh(mf.transform(bc.TO_PRINT), single_shell=True)
        tm_p_centered = _center_for_bed(tm_p)
        tm_p_centered.export(out_dir / f"{pname}-print.stl")
        print_meshes[pname] = tm_p_centered

        p3mf = out_dir / f"maru60-bottomcase-3pc-{pname}.3mf"
        write_3mf(
            p3mf,
            f"Maru60 3pc-Core208-PrinterOnly Bottom Case — {pname}",
            [(pname, tm_p_centered)],
            fine_layer_z=None,
        )
        individual_3mfs[pname] = p3mf

    # Export seated world-frame Chigiri keys + standalone 3-grade key pack 3MF
    for kname, kmf in built.keys_seated.items():
        to_trimesh(kmf, single_shell=True).export(out_dir / f"{kname}-world.stl")

    key_meshes_print = {}
    key_pack_placed = []
    xk = 135.5 - 36.0
    for grade in ("loose", "nom", "tight"):
        ktm = to_trimesh(built.key_variants_local[grade], single_shell=True)
        ktm.apply_translation([0.0, 0.0, -float(ktm.bounds[0][2])])
        key_meshes_print[grade] = ktm
        ktm.export(out_dir / f"chigiri-key-{grade}-print.stl")
        kc = ktm.copy()
        (kx0, ky0, kz0), (kx1, ky1, _) = kc.bounds
        kc.apply_translation([xk - (kx0 + kx1) / 2.0, 128.0 - (ky0 + ky1) / 2.0, -kz0])
        key_pack_placed.append((f"Chigiri_{grade}", kc, "none"))
        xk += 36.0

    key_pack_3mf = out_dir / "maru60-bottomcase-3pc-chigiri-keys-pack.3mf"
    write_single_object_painted_3mf(
        key_pack_placed,
        key_pack_3mf,
        title="Maru60 3pc-Core208-PrinterOnly — Chigiri Wedge Keys (-, 0, +)",
        obj_name="Maru60_ChigiriKeys_3Grades",
    )

    # Export single-plate painted 3MF (Core + 2 Cheeks + 2x Nom '0' + 2x Tight '+' keys)
    placed_main = place_single_plate_hot_center(
        print_meshes["core"],
        print_meshes["cheek-right"],
        print_meshes["cheek-left"],
        key_meshes_print["nom"],
        key_meshes_print["tight"],
    )
    one_plate_3mf = out_dir / "maru60-bottomcase-3pc-1plate.3mf"
    write_single_object_painted_3mf(placed_main, one_plate_3mf)

    # Export ~1 h / 20 g fit-test coupon 3MF (CoreStub + CheekStub + all 3 key grades)
    coupon_core_tm = to_trimesh(coupon.parts["coupon-core"].transform(bc.TO_PRINT), single_shell=True)
    coupon_cheek_tm = to_trimesh(coupon.parts["coupon-cheek"].transform(bc.TO_PRINT), single_shell=True)
    coupon_core_tm.export(out_dir / "coupon-core-print.stl")
    coupon_cheek_tm.export(out_dir / "coupon-cheek-print.stl")
    placed_coupon = place_coupon_plate_hot_center(coupon_core_tm, coupon_cheek_tm, key_meshes_print)
    coupon_3mf = out_dir / "maru60-bottomcase-3pc-coupon.3mf"
    write_single_object_painted_3mf(
        placed_coupon,
        coupon_3mf,
        title="Maru60 3pc-Core208-PrinterOnly — Dry-Fit & Chigiri Key Calibration Coupon",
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
            f"bed={st['bed_contact_mm2']:.0f} mm^2 | flat_ovh={st['horiz_overhang_lt_35deg_mm2']:.1f} mm^2"
        )
    print(
        f"  - 1-plate X2D : X={rep['single_plate_x2d_bounds']['x_mm']} Y={rep['single_plate_x2d_bounds']['y_mm']} "
        f"(min_gap={rep['single_plate_x2d_bounds']['min_inter_part_xy_gap_mm']} mm)"
    )
    print(
        f"  - Coupon X2D  : X={rep['coupon_plate_x2d_bounds']['x_mm']} Y={rep['coupon_plate_x2d_bounds']['y_mm']}"
    )
    bp = rep["bumpon_5foot_verification"]
    print(
        f"  - 5-Foot BP   : {bp['total_pockets']} pockets (corners={bp['corner_depth_mm']} mm, "
        f"center={bp['center_depth_mm']} mm / +{bp['center_touchstop_recess_mm']} mm touch-stop, "
        f"min_floor_above={bp['min_solid_floor_above_center_pocket_mm']} mm)"
    )
    kin = rep["kinematic_assembly"]
    print(
        f"  - Kinematics  : drop_core={kin['core_vertical_drop_collision_mm3']} | "
        f"drop_keys={kin['chigiri_vertical_drop_collision_mm3']} | "
        f"z_stop={kin['downward_z_stop_engagement_at_0p5mm_mm3']} mm^3 | "
        f"x_lock(dt/ch)={kin['x_pull_dovetail_engagement_at_0p5mm_mm3']}/{kin['x_pull_chigiri_engagement_at_0p5mm_mm3']} mm^3"
    )
    if args.publish:
        print(f"  - Published   : {PUBLISH_DIR}")


if __name__ == "__main__":
    main()
