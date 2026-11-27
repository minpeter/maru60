"""Run the EXACT same 3D Orthotropic Nonlinear-Contact FEA on BOTH legacy versions:
  - `v7.17` (previous frozen release: models/final-6095-luban32-inserts-20261117/maru60-top-{left,right}.3mf)
  - `v7.18` (currently printing on X2D: build/6095-trimode/luban32-canot-inserts/topcase/halves-world.3mf)
Generates 1:1 matched 0..12 MPa 4-panel 3D stress heatmaps and merges all 4 generations into `fea_4way.json`.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import shapely.geometry as sg
import trimesh

ROOT = Path("/home/minpeter/github.com/minpeter/maru60")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_topcase_draft as bt  # noqa: E402
from maru60 import mesh_io  # noqa: E402
from tools.rear_joint_v719.verify_v719 import build_exact_luban_bl_strike  # noqa: E402
import fea_sim  # noqa: E402

OUT_DIR = Path(__file__).resolve().parents[1] / "results"


def load_v718_halves():
    sc = trimesh.load(str(ROOT / "build/6095-trimode/luban32-canot-inserts/topcase/halves-world.3mf"), force="scene")
    l_tm = next(g for k, g in sc.geometry.items() if "Left" in k)
    r_tm = next(g for k, g in sc.geometry.items() if "Right" in k)
    return mesh_io.to_manifold(l_tm), mesh_io.to_manifold(r_tm)


def load_v717_halves():
    sc_l = trimesh.load(str(ROOT / "models/final-6095-luban32-inserts-20261117/maru60-top-left.3mf"), force="scene")
    sc_r = trimesh.load(str(ROOT / "models/final-6095-luban32-inserts-20261117/maru60-top-right.3mf"), force="scene")
    l_tm = next(iter(sc_l.geometry.values())).copy()
    r_tm = next(iter(sc_r.geometry.values())).copy()
    l_tm.apply_translation([-149.25 - l_tm.bounds[0][0], -l_tm.bounds[0][1], -l_tm.bounds[0][2]])
    r_tm.apply_translation([+149.25 - r_tm.bounds[1][0], -r_tm.bounds[0][1], -r_tm.bounds[0][2]])
    return mesh_io.to_manifold(l_tm), mesh_io.to_manifold(r_tm)


def plot_4panel(tag: str, title_prefix: str, res: dict, out_png: Path):
    saved = res["_saved_fields"]
    plt.style.use("dark_background")
    fig, axes = plt.subplots(2, 2, figsize=(10.6, 6.2), subplot_kw={"projection": "3d"}, facecolor="#0d1117")
    fig.subplots_adjust(left=0.01, right=0.91, top=0.91, bottom=0.03, wspace=0.03, hspace=0.16)

    order = [
        ("pull_x", "1. Axial Pull (-Fx = 30 N / 3.1 kgf)", 35.0),
        ("torsion_cw", "2. Torsion CW (+Mx = 0.50 N*m)", 14.0),
        ("bend_y", "3. Horizontal Bend (+Fy = 20 N / 2.0 kgf)", 12.0),
        ("bend_z_pulloff", "4. Ball-Catch Pull-Off (+Fz = 20 N)", 18.0),
    ]
    cmap = plt.get_cmap("turbo")
    vmax = 12.0
    sc_last = None

    for ax, (cname, title, base_scale) in zip(axes.ravel(), order):
        ax.set_facecolor("#0d1117")
        u_all, vm_l, vm_r, ctr_l, ctr_r, all_coords, el, er, es = saved[cname]
        rep = res["cases"][cname]
        # Clamp visual exaggeration if a weak joint deflects hugely (> 4 mm -> cap visual displacement to 8 mm so it stays in frame!)
        disp = max(rep["tip_disp_mm"], 1e-4)
        scale_u = min(base_scale, 8.0 / disp)
        def_l = ctr_l + scale_u * u_all[el].mean(axis=1)
        def_r = ctr_r + scale_u * u_all[er].mean(axis=1)
        def_s = all_coords[es].mean(axis=1) + scale_u * u_all[es].mean(axis=1)

        pts = np.vstack([def_l, def_r])
        vals = np.concatenate([vm_l, vm_r])
        idx = np.argsort(vals)
        pts, vals = pts[idx], vals[idx]

        sc_last = ax.scatter(
            pts[:, 0], pts[:, 1], pts[:, 2],
            c=np.clip(vals, 0.0, vmax), cmap=cmap, vmin=0.0, vmax=vmax,
            s=11, alpha=0.92, linewidths=0,
        )
        ax.scatter(def_s[:, 0], def_s[:, 1], def_s[:, 2], c="#e2e8f0", s=13, alpha=0.98, linewidths=0)

        disp_str = f"{disp:.2f} mm" if disp < 50 else "OPEN/POP!"
        sf_str = f"{rep['sf_governing']:.2f}x" if disp < 50 else "FAIL"
        ax.set_title(
            f"[{title_prefix}] {title}\nDisp {disp_str} | p99.5 {rep['pla_vm_p995_mpa']:.2f} MPa | SF {sf_str} ({scale_u:.1f}x disp)",
            fontsize=8.9, color="#f1f5f9", pad=4, fontweight="bold",
        )
        ax.view_init(elev=25, azim=-118)
        ax.set_xlim(17, 69)
        ax.set_ylim(184, 200)
        ax.set_zlim(-2, 22)
        ax.set_box_aspect((52, 16, 24))
        ax.set_xticks([20, 33, 48, 59, 68])
        ax.set_yticks([187, 193, 198])
        ax.set_zticks([0, 10, 20])
        ax.tick_params(labelsize=7, colors="#94a3b8")
        for pane in (ax.xaxis.pane, ax.yaxis.pane, ax.zaxis.pane):
            pane.set_facecolor((0.07, 0.09, 0.13, 0.85))
            pane.set_edgecolor((0.20, 0.26, 0.34, 0.5))
        ax.grid(True, color="#1e293b", linewidth=0.45)

    cbar_ax = fig.add_axes([0.925, 0.14, 0.018, 0.72])
    cb = fig.colorbar(sc_last, cax=cbar_ax)
    cb.set_label("Von Mises Stress (MPa)  [PLA XY 32 / Z-peel 16]", fontsize=8.5, color="#e2e8f0")
    cb.ax.tick_params(labelsize=8, colors="#e2e8f0")

    fig.savefig(out_png, dpi=150, facecolor="#0d1117")
    plt.close(fig)
    print(f"SAVED {tag}: {out_png}", flush=True)


def run_with_tiny_stab(label: str, l_mf, r_mf, strike_mf):
    """Run fea_sim with tiny 1e-3 N/mm global diagonal regularization so even an unbolted pop-open joint solves cleanly."""
    orig_add = fea_sim.add_spring_matrix

    def add_stab(n_dofs, springs):
        M = orig_add(n_dofs, springs)
        # Tiny 1e-3 N/mm stabilization (10^-7 of PLA stiffness) to prevent NaN if LeftHalf separates completely!
        return M + fea_sim.sparse.eye(n_dofs, format="csc") * 1e-3

    fea_sim.add_spring_matrix = add_stab
    try:
        # Pass label="gooseneck" internally so _saved_fields are captured, then rename!
        res = fea_sim.run_fea_for_design("gooseneck", l_mf, r_mf, strike_mf, has_gap3_bolt=False)
        res["label"] = label
        return res
    finally:
        fea_sim.add_spring_matrix = orig_add


def main():
    crop = bt.prism_xy(sg.box(fea_sim.X0, 184.5, fea_sim.X1, 200.0), -1.0, 25.0)
    strike_bl = build_exact_luban_bl_strike()

    l17, r17 = load_v717_halves()
    print("=== Running 3D FEA: v7.17 (Previous BL straight split) ===", flush=True)
    res17 = run_with_tiny_stab("v717_prev", l17 ^ crop, r17 ^ crop, strike_bl)
    plot_4panel("v717", "v7.17 Prev", res17, OUT_DIR / "v717_fea_4cases_clean.png")

    l18, r18 = load_v718_halves()
    print("=== Running 3D FEA: v7.18 (Currently Printing) ===", flush=True)
    res18 = run_with_tiny_stab("v718_printing", l18 ^ crop, r18 ^ crop, strike_bl)
    plot_4panel("v718", "v7.18 Printing", res18, OUT_DIR / "v718_fea_4cases_clean.png")

    prev = json.loads((OUT_DIR / "fea_results.json").read_text())
    combined = {
        "v717_prev": {k: v for k, v in res17.items() if k != "_saved_fields"},
        "v718_printing": {k: v for k, v in res18.items() if k != "_saved_fields"},
        "gooseneck": prev["gooseneck"],
        "kama_bolt": prev["kama_bolt"],
    }
    (OUT_DIR / "fea_4way.json").write_text(json.dumps(combined, indent=2, ensure_ascii=False) + "\n")
    for name, d in combined.items():
        print(f"\n--- {name} ---")
        for cn, cv in d["cases"].items():
            print(f"  {cn:15s} disp={cv['tip_disp_mm']:7.3f} mm  vm={cv['pla_vm_p995_mpa']:6.2f} MPa  zp={cv['pla_z_peel_p995_mpa']:5.2f}  SF={cv['sf_governing']:6.2f}x  mode={cv['governing_mode']}")


if __name__ == "__main__":
    main()
