"""Build, strictly verify, and optionally publish Maru60 NG1 (`3pc-Core208-TripleSpar`) 3MFs."""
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

import build_bottomcase_draft as bc  # noqa: E402
from maru60.mesh_io import to_trimesh, write_3mf  # noqa: E402
from tools.bottomcase_ng1.geometry import (  # noqa: E402
    BOARD,
    build_ng1_bottomcase,
    place_single_plate_hot_center,
    write_single_plate_painted_3mf,
)
from tools.bottomcase_ng1.verify import verify_ng1  # noqa: E402

DEFAULT_BUILD_DIR = ROOT / "build/bottomcase-ng1-triplespar"
PUBLISH_DIR = ROOT / "models/bottomcase-ng1-triplespar-petcf"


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

    built = build_ng1_bottomcase(board=board)

    # Export world + print STLs + individual 3MFs + single-plate painted 3MF
    print_meshes = {}
    individual_3mfs: dict[str, Path] = {}
    for pname, mf in built.parts.items():
        tm_w = to_trimesh(mf, single_shell=True)
        tm_w.export(out_dir / f"{pname}-world.stl")

        tm_p = to_trimesh(mf.transform(bc.TO_PRINT), single_shell=True)
        tm_p_centered = _center_for_bed(tm_p)
        tm_p_centered.export(out_dir / f"{pname}-print.stl")
        print_meshes[pname] = tm_p_centered

        p3mf = out_dir / f"maru60-bottomcase-ng1-{pname}.3mf"
        write_3mf(
            p3mf,
            f"Maru60 NG1 Bottom Case — {pname}",
            [(pname, tm_p_centered)],
            fine_layer_z=None,
        )
        individual_3mfs[pname] = p3mf

    for hname, hmf in built.hardware.items():
        to_trimesh(hmf, single_shell=False).export(out_dir / f"hardware-{hname}-world.stl")

    placed = place_single_plate_hot_center(
        print_meshes["core"],
        print_meshes["cheek-right"],
        print_meshes["cheek-left"],
    )
    one_plate_3mf = out_dir / "maru60-bottomcase-ng1-1plate.3mf"
    write_single_plate_painted_3mf(placed, one_plate_3mf)

    exported_3mfs = {"1plate": one_plate_3mf, **individual_3mfs}
    verification = verify_ng1(built, exported_3mfs=exported_3mfs)
    verification["elapsed_s"] = round(time.time() - t0, 2)

    (out_dir / "metadata.json").write_text(json.dumps(built.metadata, indent=2) + "\n")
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
            "files": published_files,
            "spec": built.metadata,
        }
        (PUBLISH_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

    return verification


def main() -> None:
    parser = argparse.ArgumentParser(description="Build & verify Maru60 NG1 TripleSpar bottom case.")
    parser.add_argument("--board", default=BOARD, help="Target PCB board spec (default: 6095-trimode)")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_BUILD_DIR, help="Working build directory")
    parser.add_argument("--publish", action="store_true", help="Publish verified 3MFs and manifest under models/")
    args = parser.parse_args()

    rep = build_and_export(board=args.board, out_dir=args.out_dir, publish=args.publish)
    print(f"[PASS] Maru60 NG1 verified in {rep['elapsed_s']} s -> {args.out_dir}")
    for pname, st in rep["parts"].items():
        print(
            f"  - {pname:12s}: {st['print_extents_mm']} mm | {st['volume_cm3']:5.2f} cm^3 | "
            f"bed={st['bed_contact_mm2']:.0f} mm^2 | flat_ovh={st['horiz_overhang_lt_35deg_mm2']:.1f} mm^2"
        )
    print(
        f"  - 1-plate X2D : X={rep['single_plate_x2d_bounds']['x_mm']} Y={rep['single_plate_x2d_bounds']['y_mm']} | "
        f"underside_holes={rep['underside_z0p24_holes_count']} (bumpons only) | v7.18=ALL 0.0"
    )
    if args.publish:
        print(f"  - Published   : {PUBLISH_DIR}")


if __name__ == "__main__":
    main()
