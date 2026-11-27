"""Build, export (production watertight `maru60.mesh_io` + `LUBAN_FINE_LAYER_Z`), and run the
Round 2 Council-hardened verification suite for BOTH v7.19 candidates (`kama_bolt` and `gooseneck`).

Exports into `/tmp/v719_candidates/{kama_bolt,gooseneck}/` (does NOT overwrite live v7.18 build dir):
  - `halves-world.3mf` (watertight single-shell halves with LUBAN_FINE_LAYER_Z = (4.80, 10.00))
  - `maru60-hhkb-left-plate.3mf`, `maru60-hhkb-right-plate.3mf` (X2D print-bed centered!)
  - `rear_left.stl`, `rear_right.stl`, `strike_bl.stl`, `inserts.stl`, `screws.stl` (unified spec hardware)
  - `spec.json`, `verification.json`
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys

import manifold3d as md
import shapely.geometry as sg

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import build_topcase_draft as bt  # noqa: E402
from maru60 import mesh_io  # noqa: E402
from tools.rear_joint_v719.joints import build_full_topcase_v719, build_monolithic_body  # noqa: E402
from tools.rear_joint_v719.verify_v719 import (  # noqa: E402
    build_exact_luban_bl_strike,
    make_canot_insert,
    make_csk_strike_screw,
    make_iso7045_pan_screw,
    verify_full_topcase,
)

OUT_ROOT = Path("/tmp/v719_candidates")


def export_stl(mf: md.Manifold, path: Path) -> None:
    mesh_io.to_trimesh(mf, single_shell=False).export(str(path))


def center_for_plate(tm):
    """Place half at Bambu X2D 256x256 bed center (128, 128), Z_min = 0 (matches build_topcase_draft.py:837)."""
    m = tm.copy()
    c = (m.bounds[0] + m.bounds[1]) / 2.0
    m.apply_translation([128.0 - c[0], 128.0 - c[1], -m.bounds[0][2]])
    return m


def build_chamfered_monolithic_ref() -> md.Manifold:
    body, outer, _ = build_monolithic_body()
    chamfer_keep = md.Manifold.hull(
        bt.prism_xy(outer.buffer(-0.701, quad_segs=bt.arc_steps(bt.CORNER_R, math.pi / 2)), -0.001, 0.0)
        + bt.prism_xy(outer, 0.70, 0.701)
    ) + bt.prism_xy(outer.buffer(5.0), 0.70, 40.0)
    return body ^ chamfer_keep


def main() -> None:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    strike_bl = build_exact_luban_bl_strike()
    mono_ref = build_chamfered_monolithic_ref()
    summary = {}

    for style in ("kama_bolt", "gooseneck"):
        print(f"=== Building & verifying FULL topcase (Round 2): {style} ===", flush=True)
        left, right, spec_d = build_full_topcase_v719(style)

        sdir = OUT_ROOT / style
        sdir.mkdir(parents=True, exist_ok=True)

        # Production watertight export via maru60.mesh_io.to_trimesh(..., single_shell=True) + LUBAN_FINE_LAYER_Z!
        tm_l = mesh_io.to_trimesh(left, single_shell=True)
        tm_r = mesh_io.to_trimesh(right, single_shell=True)
        world_3mf = sdir / "halves-world.3mf"
        mesh_io.write_3mf(
            world_3mf,
            f"Maru60 v7.19 {style} full topcase halves",
            [("LeftHalf", tm_l), ("RightHalf", tm_r)],
            fine_layer_z=bt.LUBAN_FINE_LAYER_Z,
        )
        left_plate_3mf = sdir / "maru60-hhkb-left-plate.3mf"
        right_plate_3mf = sdir / "maru60-hhkb-right-plate.3mf"
        mesh_io.write_3mf(
            left_plate_3mf,
            f"Maru60 v7.19 {style} LeftHalf X2D plate",
            [("LeftHalf", center_for_plate(tm_l))],
            fine_layer_z=bt.LUBAN_FINE_LAYER_Z,
        )
        mesh_io.write_3mf(
            right_plate_3mf,
            f"Maru60 v7.19 {style} RightHalf X2D plate",
            [("RightHalf", center_for_plate(tm_r))],
            fine_layer_z=bt.LUBAN_FINE_LAYER_Z,
        )

        # Verify AFTER serializing (reloads world_3mf AND both X2D plate 3MFs from disk!)
        report = verify_full_topcase(left, right, spec_d, mono_ref, world_3mf, [left_plate_3mf, right_plate_3mf])

        # Macro rear STLs (X=5..90, Y=178..200) + unified spec hardware STLs
        crop = bt.prism_xy(sg.box(5.0, 178.0, 90.0, 200.0), -1.0, 25.0)
        export_stl(left ^ crop, sdir / "rear_left.stl")
        export_stl(right ^ crop, sdir / "rear_right.stl")
        export_stl(strike_bl, sdir / "strike_bl.stl")

        # All CANOT inserts consistently seated flush at Z_p = 2.00..5.00; BL screws bear cleanly on flat Z=7.00 steel ears!
        inserts = make_canot_insert(53.10 - 5.5, 190.95, 5.00, 3.0) + make_canot_insert(53.10 + 5.5, 190.95, 5.00, 3.0)
        screws = make_iso7045_pan_screw(53.10 - 5.5, 190.95, 7.00, 4.0) + make_iso7045_pan_screw(53.10 + 5.5, 190.95, 7.00, 4.0)
        if style == "kama_bolt":
            bx, by = spec_d["bolt_x"], spec_d["bolt_y"]
            inserts += make_canot_insert(bx, by, spec_d["z_head_top"], 3.0)
            z_csk_top = round(spec_d["csk_z0"] + (2.00 - spec_d["screw_clear_d"] / 2.0), 3)
            screws += make_csk_strike_screw(bx, by, z_csk_top, 6.0)

        export_stl(inserts, sdir / "inserts.stl")
        export_stl(screws, sdir / "screws.stl")

        (sdir / "spec.json").write_text(json.dumps(spec_d, indent=2) + "\n")
        (sdir / "verification.json").write_text(json.dumps(report, indent=2) + "\n")
        summary[style] = report
        print(json.dumps({
            "status": report["status"],
            "serialized_3mf_reload": report["serialized_3mf_reload"],
            "kinematics_91step": report["kinematics_91step"],
            "z_stop_suite3b": report["z_stop_suite3b"],
            "six_dof_rear_locks": report["six_dof_rear_locks"],
            "exterior_back_wall_gouge_mm2": report["exterior_back_wall_gouge_mm2"],
            "fine_section_minima_dx0p10": report["fine_section_minima_dx0p10"],
            "kama_bolt_screw_3d_audit": report["kama_bolt_screw_3d_audit"],
            "printability_suite5_hardened": report["printability_suite5_hardened"],
            "independent_virtual_gauges": report["independent_virtual_gauges"],
        }, indent=2), flush=True)

    (OUT_ROOT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print("ALL ROUND 2 CANDIDATES BUILT & HARDENED-VERIFIED ->", OUT_ROOT / "summary.json")


if __name__ == "__main__":
    main()
