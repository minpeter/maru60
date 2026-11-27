"""Build a compact 2-piece Bambu X2D fit & strength test coupon for the Council-approved `gooseneck` v7.19 rear joint.

Crops the EXACT verified full-topcase geometry (`X = 18.0..68.0`, `Y = 184.5..197.77`, `Z = 0..20.01`) so the
50 mm wide coupon includes:
  - Complete Gap 3 10-deg hammerhead + 45-deg X-scarf + R0.80 root fillet + R1.0/R2.0 haunch
  - Complete 20.10 mm full-thickness 2.85 mm outer rear skirt overlap
  - Complete BL LUBAN 18x7.2x2.0 mm strike pocket + BOTH CANOT M2 OD3.5/L3 bores (X=47.60, 58.60)
  - Complete blind 45-deg BL stub tenon under 1.80 mm unbroken RightHalf top skin + Layer-1 0.20 mm chamfer

Places both halves side-by-side on a single X2D print plate centered at (128, 128) with `LUBAN_FINE_LAYER_Z`
(4.80..10.00 mm @ 0.10 mm) embedded, then reloads the serialized 3MF to assert watertightness & bed bounds.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys
import zipfile

import numpy as np
import shapely.geometry as sg
import trimesh

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import build_topcase_draft as bt  # noqa: E402
from maru60 import mesh_io  # noqa: E402
from tools.rear_joint_v719.joints import build_full_topcase_v719  # noqa: E402

OUT_DIR = Path("/tmp/v719_candidates/gooseneck/coupon")
CROP_X0, CROP_X1 = 18.0, 68.0
CROP_Y0, CROP_Y1 = 184.5, 200.0
PLATE_GAP_Y = 14.0  # Comfortable separation between Left & Right coupon halves on X2D bed


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    left, right, spec_d = build_full_topcase_v719("gooseneck")

    crop = bt.prism_xy(sg.box(CROP_X0, CROP_Y0, CROP_X1, CROP_Y1), -1.0, 25.0)
    cl_mf = left ^ crop
    cr_mf = right ^ crop

    # Verify exact 0.000 mm^3 seated overlap & single shell on the cropped coupon halves
    assert len(cl_mf.decompose()) == 1, f"CouponLeft not single shell: {len(cl_mf.decompose())}"
    assert len(cr_mf.decompose()) == 1, f"CouponRight not single shell: {len(cr_mf.decompose())}"
    seated_ov = float((cl_mf ^ cr_mf).volume())
    assert seated_ov < 1e-4, f"Coupon seated overlap: {seated_ov}"

    tm_l = mesh_io.to_trimesh(cl_mf, single_shell=True)
    tm_r = mesh_io.to_trimesh(cr_mf, single_shell=True)

    # Also export world-assembled pair for CAD/preview reference
    world_3mf = OUT_DIR / "coupon-gooseneck-world.3mf"
    mesh_io.write_3mf(
        world_3mf,
        "Maru60 v7.19 Gooseneck Rear-Joint Fit Coupon (World Assembled)",
        [("CouponLeft", tm_l), ("CouponRight", tm_r)],
        fine_layer_z=bt.LUBAN_FINE_LAYER_Z,
    )

    # Place side-by-side in Y on a single X2D 256x256 bed centered at (128, 128), Z_min = 0
    pl_l = tm_l.copy()
    pl_r = tm_r.copy()
    ext_l = pl_l.bounds[1] - pl_l.bounds[0]
    ext_r = pl_r.bounds[1] - pl_r.bounds[0]
    total_y = ext_l[1] + PLATE_GAP_Y + ext_r[1]

    # Left half at lower Y, Right half at higher Y, both X-centered on 128.0
    pl_l.apply_translation([
        128.0 - (pl_l.bounds[0][0] + pl_l.bounds[1][0]) / 2.0,
        (128.0 - total_y / 2.0) - pl_l.bounds[0][1],
        -pl_l.bounds[0][2],
    ])
    pl_r.apply_translation([
        128.0 - (pl_r.bounds[0][0] + pl_r.bounds[1][0]) / 2.0,
        (128.0 + total_y / 2.0) - pl_r.bounds[1][1],
        -pl_r.bounds[0][2],
    ])

    plate_3mf = OUT_DIR / "maru60-v719-gooseneck-coupon-plate.3mf"
    mesh_io.write_3mf(
        plate_3mf,
        "Maru60 v7.19 Gooseneck Rear-Joint Fit Coupon (X2D Single Plate)",
        [("CouponLeft", pl_l), ("CouponRight", pl_r)],
        fine_layer_z=bt.LUBAN_FINE_LAYER_Z,
    )

    # Reload serialized plate 3MF from disk and verify watertightness, separation, bed bounds, & fine-layer XML
    with zipfile.ZipFile(plate_3mf, "r") as zf:
        xml_txt = zf.read("Metadata/layer_config_ranges.xml").decode("utf-8")
        assert f'min_z="{bt.LUBAN_FINE_LAYER_Z[0]}"' in xml_txt and f'max_z="{bt.LUBAN_FINE_LAYER_Z[1]}"' in xml_txt

    loaded = trimesh.load(str(plate_3mf), force="scene")
    parts_info = {}
    total_vol_mm3 = 0.0
    for name, gm in loaded.geometry.items():
        m = gm.copy()
        m.merge_vertices(digits_vertex=6)
        nondeg = int(np.sum(~m.nondegenerate_faces(height=1e-8)))
        shells = len(m.split(only_watertight=False))
        assert m.is_watertight and m.is_winding_consistent
        assert shells == 1 and nondeg == 0
        b0, b1 = m.bounds[0], m.bounds[1]
        assert b0[0] >= 10.0 and b0[1] >= 10.0 and b0[2] >= -0.01
        assert b1[0] <= 246.0 and b1[1] <= 246.0 and b1[2] <= 21.0
        total_vol_mm3 += float(m.volume)
        parts_info[name] = {
            "watertight": True,
            "shells": shells,
            "degenerate_faces": nondeg,
            "volume_mm3": round(float(m.volume), 1),
            "extents_mm": [round(float(v), 2) for v in (b1 - b0)],
            "plate_min_mm": [round(float(v), 2) for v in b0],
            "plate_max_mm": [round(float(v), 2) for v in b1],
        }

    # Estimated PLA Matte mass (~1.24 g/cm^3 * ~0.72 effective density for 4 walls + 25% gyroid)
    est_pla_g = round((total_vol_mm3 / 1000.0) * 1.24 * 0.72, 1)
    summary = {
        "status": "COUPON_READY",
        "plate_3mf": str(plate_3mf),
        "world_3mf": str(world_3mf),
        "crop_x_mm": [CROP_X0, CROP_X1],
        "crop_y_mm": [CROP_Y0, round(float(bt.WRIST_D + bt.CASE_D), 2)],
        "flank_clear_mm": spec_d["flank_clear"],
        "l1_chamfer_mm": spec_d["l1_chamfer"],
        "fine_layer_z": list(bt.LUBAN_FINE_LAYER_Z),
        "seated_overlap_mm3": round(seated_ov, 6),
        "total_solid_volume_mm3": round(total_vol_mm3, 1),
        "estimated_pla_g": est_pla_g,
        "parts": parts_info,
    }
    (OUT_DIR / "coupon-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
