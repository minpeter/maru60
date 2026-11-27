"""Honest frictionless unilateral-contact (ZERO fake tangential glue!) 4-generation 3D Orthotropic FEA:
  1. v7.17 (Previous frozen BL straight split + steel strike bridge)
  2. v7.18 (Currently printing: X=28 plastic hook + 1.37 mm thin skirt half-lap, BL unbridged)
  3. v7.19 Gooseneck (Pure 2-piece hammerhead + 45-deg scarf + 2.85 mm skirt + BL strike bridge + blind stub)
  4. v7.19 Kama-Bolt (Symmetric bolted dovetail + Gap 3 M2x5 bolt + 2.85 mm skirt + BL strike bridge)
"""
from __future__ import annotations

import json
from pathlib import Path
import sys

import shapely.geometry as sg

ROOT = Path("/home/minpeter/github.com/minpeter/maru60")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_topcase_draft as bt  # noqa: E402
from tools.rear_joint_v719.joints import build_full_topcase_v719  # noqa: E402
from tools.rear_joint_v719.verify_v719 import build_exact_luban_bl_strike  # noqa: E402
import fea_sim  # noqa: E402
import run_legacy_fea as leg  # noqa: E402

OUT_DIR = Path(__file__).resolve().parents[1] / "results"


def main():
    crop = bt.prism_xy(sg.box(fea_sim.X0, 184.5, fea_sim.X1, 200.0), -1.0, 25.0)
    strike_bl = build_exact_luban_bl_strike()

    l17, r17 = leg.load_v717_halves()
    l18, r18 = leg.load_v718_halves()
    gl, gr, _ = build_full_topcase_v719("gooseneck")
    kl, kr, _ = build_full_topcase_v719("kama_bolt")

    configs = [
        ("v717_prev", "v7.17 Prev", l17 ^ crop, r17 ^ crop, False),
        ("v718_printing", "v7.18 Printing", l18 ^ crop, r18 ^ crop, False),
        ("gooseneck", "v7.19 Gooseneck", gl ^ crop, gr ^ crop, False),
        ("kama_bolt", "v7.19 Kama-Bolt", kl ^ crop, kr ^ crop, True),
    ]

    orig_add = fea_sim.add_spring_matrix
    def add_stab(n_dofs, springs):
        return orig_add(n_dofs, springs) + fea_sim.sparse.eye(n_dofs, format="csc") * 1e-3
    fea_sim.add_spring_matrix = add_stab

    combined = {}
    try:
        for key, title, lmf, rmf, g3bolt in configs:
            print(f"=== Running HONEST frictionless FEA: {key} ===", flush=True)
            res = fea_sim.run_fea_for_design("gooseneck", lmf, rmf, strike_bl, has_gap3_bolt=g3bolt)
            res["label"] = key
            leg.plot_4panel(key, title, res, OUT_DIR / f"{key}_honest_4cases.png")
            combined[key] = {k: v for k, v in res.items() if k != "_saved_fields"}
    finally:
        fea_sim.add_spring_matrix = orig_add

    (OUT_DIR / "fea_4way_honest.json").write_text(json.dumps(combined, indent=2, ensure_ascii=False) + "\n")
    for name, d in combined.items():
        print(f"\n=== {name} ===")
        for cn, cv in d["cases"].items():
            print(f"  {cn:15s} disp={cv['tip_disp_mm']:8.3f} mm  vm={cv['pla_vm_p995_mpa']:6.2f} MPa  zp={cv['pla_z_peel_p995_mpa']:5.2f}  SF={cv['sf_governing']:6.2f}x  mode={cv['governing_mode']}")


if __name__ == "__main__":
    main()
