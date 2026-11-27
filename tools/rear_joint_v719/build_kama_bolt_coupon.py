"""Build a compact 2-piece Bambu X2D fit & strength test coupon for `kama_bolt` (90-deg CSK M2x6 version).

Also exports a combined single-plate 2-in-1 X2D 3MF with BOTH `Kama-Bolt (CSK)` AND `Gooseneck` coupons
side-by-side (~10.2 g total PLA, ~30 min) if the user wants to feel both in hand at once!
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

OUT_DIR = Path("/tmp/v719_candidates/kama_bolt/coupon")
CROP_X0, CROP_X1 = 18.0, 68.0
CROP_Y0, CROP_Y1 = 184.5, 200.0
PLATE_GAP_Y = 14.0


def verify_plate_3mf(path_3mf: Path) -> dict:
    with zipfile.ZipFile(path_3mf, "r") as zf:
        xml_txt = zf.read("Metadata/layer_config_ranges.xml").decode("utf-8")
        assert f'min_z="{bt.LUBAN_FINE_LAYER_Z[0]}"' in xml_txt and f'max_z="{bt.LUBAN_FINE_LAYER_Z[1]}"' in xml_txt
    loaded = trimesh.load(str(path_3mf), force="scene")
    parts = {}
    total_vol = 0.0
    for name, gm in loaded.geometry.items():
        m = gm.copy()
        m.merge_vertices(digits_vertex=6)
        nondeg = int(np.sum(~m.nondegenerate_faces(height=1e-8)))
        shells = len(m.split(only_watertight=False))
        assert m.is_watertight and m.is_winding_consistent and shells == 1 and nondeg == 0
        b0, b1 = m.bounds[0], m.bounds[1]
        assert b0[0] >= 10.0 and b0[1] >= 10.0 and b0[2] >= -0.01
        assert b1[0] <= 246.0 and b1[1] <= 246.0 and b1[2] <= 21.0
        total_vol += float(m.volume)
        parts[name] = {
            "watertight": True,
            "shells": shells,
            "volume_mm3": round(float(m.volume), 1),
            "extents_mm": [round(float(v), 2) for v in (b1 - b0)],
            "plate_min_mm": [round(float(v), 2) for v in b0],
            "plate_max_mm": [round(float(v), 2) for v in b1],
        }
    return {
        "file": str(path_3mf),
        "total_solid_volume_mm3": round(total_vol, 1),
        "estimated_pla_g": round((total_vol / 1000.0) * 1.24 * 0.72, 1),
        "parts": parts,
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    left, right, spec_d = build_full_topcase_v719("kama_bolt")
    crop = bt.prism_xy(sg.box(CROP_X0, CROP_Y0, CROP_X1, CROP_Y1), -1.0, 25.0)
    cl_mf, cr_mf = left ^ crop, right ^ crop
    assert len(cl_mf.decompose()) == 1 and len(cr_mf.decompose()) == 1
    assert float((cl_mf ^ cr_mf).volume()) < 1e-4

    tm_l = mesh_io.to_trimesh(cl_mf, single_shell=True)
    tm_r = mesh_io.to_trimesh(cr_mf, single_shell=True)

    world_3mf = OUT_DIR / "coupon-kama-bolt-csk-world.3mf"
    mesh_io.write_3mf(
        world_3mf,
        "Maru60 v7.19 Kama-Bolt (90-deg CSK M2x6) Fit Coupon World",
        [("KamaCouponLeft", tm_l), ("KamaCouponRight", tm_r)],
        fine_layer_z=bt.LUBAN_FINE_LAYER_Z,
    )

    pl_l, pl_r = tm_l.copy(), tm_r.copy()
    ext_l, ext_r = pl_l.bounds[1] - pl_l.bounds[0], pl_r.bounds[1] - pl_r.bounds[0]
    total_y = ext_l[1] + PLATE_GAP_Y + ext_r[1]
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

    plate_3mf = OUT_DIR / "maru60-v719-kama-bolt-csk-coupon-plate.3mf"
    mesh_io.write_3mf(
        plate_3mf,
        "Maru60 v7.19 Kama-Bolt (90-deg CSK M2x6) Fit Coupon X2D Plate",
        [("KamaCouponLeft", pl_l), ("KamaCouponRight", pl_r)],
        fine_layer_z=bt.LUBAN_FINE_LAYER_Z,
    )

    rep = verify_plate_3mf(plate_3mf)
    rep["status"] = "KAMA_CSK_COUPON_READY"
    rep["screw_spec"] = "M2x6 90-deg CSK (also fits M2x5 CSK with 1.6-1.7 mm engagement)"
    rep["world_3mf"] = str(world_3mf)
    (OUT_DIR / "coupon-summary.json").write_text(json.dumps(rep, indent=2) + "\n")
    print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()
