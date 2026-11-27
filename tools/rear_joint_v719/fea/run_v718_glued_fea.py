"""Full-Topcase 3D Orthotropic FEA with Realistic Cyanoacrylate (CA / 순접) Cohesive-Zone & Brittle Debonding
on the user's printed Maru60 v7.18 topcase!

Physics:
  - Uses the EXACT same graded Hex8 mesh, orthotropic PLA Matte (Exy=2600, Ez=2000 MPa; XY 32 MPa, Z-delam 16 MPa),
    304 Steel LUBAN strike plate, and 4 full-topcase load cases as `fea_full_topcase.py` (100% apples-to-apples!).
  - Adds a realistic CA adhesive cohesive layer (E_ca = 2000 MPa, G_ca = 800 MPa, t_ca = 0.12 mm) using true
    per-pair tributary area A_pair on every mating seam face (front 3 dovetails + rear scarf/lap/wall).
  - Iterative brittle cohesive debonding: any bond node exceeding
      FI = sqrt( (max(0, sigma_n)/sigma_peel)^2 + (tau_t/tau_shear)^2 ) > 1.0
    fractures irreversibly into pure frictionless unilateral compression contact (catches zipper-peel failure!).
  - Evaluates BOTH:
      1) Normal CA bond on PLA Matte: sigma_peel = 8.0 MPa, tau_shear = 10.0 MPa
      2) Conservative / aged / 50%-wetting CA bond: sigma_peel = 4.0 MPa, tau_shear = 5.0 MPa
  - Also runs a 5th extreme abuse test: 90 N (~9.2 kgf) hard yank at the rear ball-catch!
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys
import time
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve

ROOT = Path("/home/minpeter/github.com/minpeter/maru60")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import fea_full_topcase as fft
import fea_sim
import run_legacy_fea as leg
from tools.rear_joint_v719.verify_v719 import build_exact_luban_bl_strike

OUT_DIR = Path(__file__).resolve().parents[1] / "results"


def find_glued_pairs_with_area(occ_l: np.ndarray, occ_r: np.ndarray,
                               gmap_l: dict, gmap_r: dict,
                               xe: np.ndarray, ye: np.ndarray, ze: np.ndarray):
    """Find every shared mating node pair between Left and Right AND its exact tributary interface area (mm^2)."""
    nx, ny, nz = occ_l.shape
    dxe, dye, dze = np.diff(xe), np.diff(ye), np.diff(ze)
    # Accumulate area per (nl, nr, ax, sign)
    pair_area: dict[tuple[int, int, int, int], float] = {}

    def add_face(i: int, j: int, k: int, ax: int, sign: int, face_area: float, corners: list[tuple[int, int, int]]):
        # Distribute face_area equally across the 4 shared nodes of the voxel face
        a_node = 0.25 * face_area
        for gx, gy, gz in corners:
            nl = gmap_l.get((gx, gy, gz))
            nr = gmap_r.get((gx, gy, gz))
            if nl is not None and nr is not None:
                key = (nl, nr, ax, sign)
                pair_area[key] = pair_area.get(key, 0.0) + a_node

    # Check all 3 axes where occ_l and occ_r are adjacent across a shared voxel face
    for i in range(nx):
        for j in range(ny):
            for k in range(nz):
                if not occ_l[i, j, k]:
                    continue
                # +X / -X neighbor
                if i + 1 < nx and occ_r[i + 1, j, k]:
                    fa = float(dye[j] * dze[k])
                    add_face(i, j, k, 0, +1, fa, [(i+1, j, k), (i+1, j+1, k), (i+1, j, k+1), (i+1, j+1, k+1)])
                if i - 1 >= 0 and occ_r[i - 1, j, k]:
                    fa = float(dye[j] * dze[k])
                    add_face(i, j, k, 0, -1, fa, [(i, j, k), (i, j+1, k), (i, j, k+1), (i, j+1, k+1)])
                # +Y / -Y neighbor
                if j + 1 < ny and occ_r[i, j + 1, k]:
                    fa = float(dxe[i] * dze[k])
                    add_face(i, j, k, 1, +1, fa, [(i, j+1, k), (i+1, j+1, k), (i, j+1, k+1), (i+1, j+1, k+1)])
                if j - 1 >= 0 and occ_r[i, j - 1, k]:
                    fa = float(dxe[i] * dze[k])
                    add_face(i, j, k, 1, -1, fa, [(i, j, k), (i+1, j, k), (i, j, k+1), (i+1, j, k+1)])
                # +Z / -Z neighbor
                if k + 1 < nz and occ_r[i, j, k + 1]:
                    fa = float(dxe[i] * dye[j])
                    add_face(i, j, k, 2, +1, fa, [(i, j, k+1), (i+1, j, k+1), (i, j+1, k+1), (i+1, j+1, k+1)])
                if k - 1 >= 0 and occ_r[i, j, k - 1]:
                    fa = float(dxe[i] * dye[j])
                    add_face(i, j, k, 2, -1, fa, [(i, j, k), (i+1, j, k), (i, j+1, k), (i+1, j+1, k)])

    pairs = []
    for (nl, nr, ax, sign), area in pair_area.items():
        pairs.append((nl, nr, ax, sign, area))
    return pairs


def run_glued_fea(label: str, left_mf, right_mf, strike_mf,
                  sigma_peel: float = 8.0, tau_shear: float = 10.0,
                  e_ca: float = 2000.0, g_ca: float = 800.0, t_ca: float = 0.12) -> dict[str, Any]:
    t0 = time.time()
    xe, ye, ze = fft.make_graded_axes()
    occ_l = fft.voxelize_graded(left_mf, xe, ye, ze)
    occ_r = fft.voxelize_graded(right_mf, xe, ye, ze)
    occ_s = fft.voxelize_graded(strike_mf, xe, ye, ze)

    coords_l, elems_l, ijk_l, gmap_l = fft.build_graded_part(occ_l, xe, ye, ze, 0)
    off_r = len(coords_l)
    coords_r, elems_r, ijk_r, gmap_r = fft.build_graded_part(occ_r, xe, ye, ze, off_r)
    off_s = off_r + len(coords_r)
    coords_s, elems_s, ijk_s, _ = fft.build_graded_part(occ_s, xe, ye, ze, off_s)

    coords = np.vstack([coords_l, coords_r, coords_s])
    n_nodes = len(coords)
    n_dofs = 3 * n_nodes

    D_pla = fea_sim.orthotropic_D(2600.0, 2000.0, 0.35, 0.35, 950.0, 780.0)
    D_stl = fea_sim.orthotropic_D(193000.0, 193000.0, 0.29, 0.29, 74800.0, 74800.0)
    K_base, ke_cache = fft.assemble_graded_K(
        [(elems_l, ijk_l, D_pla, "pla"), (elems_r, ijk_r, D_pla, "pla"), (elems_s, ijk_s, D_stl, "stl")],
        xe, ye, ze, n_nodes,
    )

    # Bolt ties at BL steel strike
    k_bolt = 1.5e4
    bolt_springs: list[tuple[int, int, float]] = []

    def tie_bolt(bx: float, by: float, owner_c: np.ndarray, owner_off: int):
        d_o = np.hypot(owner_c[:, 0] - bx, owner_c[:, 1] - by)
        idx_o = np.nonzero((d_o <= 2.6) & (owner_c[:, 2] >= 1.5) & (owner_c[:, 2] <= 5.4))[0]
        d_t = np.hypot(coords_s[:, 0] - bx, coords_s[:, 1] - by)
        idx_t = np.nonzero((d_t <= 2.6) & (coords_s[:, 2] >= 4.6) & (coords_s[:, 2] <= 7.6))[0]
        for it in idx_t:
            dists = np.linalg.norm(owner_c[idx_o] - coords_s[it], axis=1)
            for io in idx_o[np.argsort(dists)[:2]]:
                na, nb = owner_off + int(io), off_s + int(it)
                for ax in range(3):
                    bolt_springs.append((3 * na + ax, 3 * nb + ax, k_bolt))

    d_bl_l_in_L = np.hypot(coords_l[:, 0] - 47.60, coords_l[:, 1] - 190.95)
    if np.any((d_bl_l_in_L <= 2.6) & (coords_l[:, 2] <= 5.4)):
        tie_bolt(47.60, 190.95, coords_l, 0)
    else:
        tie_bolt(47.60, 190.95, coords_r, off_r)
    tie_bolt(58.60, 190.95, coords_r, off_r)

    glued_pairs = find_glued_pairs_with_area(occ_l, occ_r, gmap_l, gmap_r, xe, ye, ze)
    rear_bond_area = sum(a for nl, nr, ax, sign, a in glued_pairs if coords[nl, 1] >= 186.0)
    front_bond_area = sum(a for nl, nr, ax, sign, a in glued_pairs if coords[nl, 1] < 186.0)
    print(f"[{label}] Glued pairs={len(glued_pairs)} | Rear bond area={rear_bond_area:.1f} mm^2 | Front bond area={front_bond_area:.1f} mm^2", flush=True)

    K_tied = K_base + fea_sim.add_spring_matrix(n_dofs, bolt_springs) + sparse.eye(n_dofs, format="csc") * 1e-3
    k_cont_fallback = 8.0e3

    sx_probe = 28.0
    rear_l_probe = np.nonzero((coords_l[:, 0] >= sx_probe - 10.0) & (coords_l[:, 0] <= sx_probe - 0.5) & (coords_l[:, 1] >= 187.0))[0]
    rear_r_probe = off_r + np.nonzero((coords_r[:, 0] >= sx_probe + 0.5) & (coords_r[:, 0] <= sx_probe + 10.5) & (coords_r[:, 1] >= 187.0))[0]

    def solve_cohesive_case(fixed_nodes: np.ndarray, f_vec: np.ndarray):
        fixed_dofs = np.concatenate([3 * fixed_nodes, 3 * fixed_nodes + 1, 3 * fixed_nodes + 2])
        free_mask = np.ones(n_dofs, dtype=bool)
        free_mask[fixed_dofs] = False
        free_dofs = np.nonzero(free_mask)[0]

        intact = np.ones(len(glued_pairs), dtype=bool)
        comp_active = np.ones(len(glued_pairs), dtype=bool)
        u = np.zeros(n_dofs, dtype=np.float64)

        for it in range(8):
            springs = []
            for idx_p, (nl, nr, ax, sign, area) in enumerate(glued_pairs):
                if intact[idx_p]:
                    kn = min((e_ca / t_ca) * area, 2.5e4)
                    kt = min((g_ca / t_ca) * area, 1.2e4)
                    for d_ax in range(3):
                        kval = kn if d_ax == ax else kt
                        springs.append((3 * nl + d_ax, 3 * nr + d_ax, kval))
                elif comp_active[idx_p]:
                    springs.append((3 * nl + ax, 3 * nr + ax, k_cont_fallback))

            K_tot = K_tied + fea_sim.add_spring_matrix(n_dofs, springs)
            K_ff = K_tot[free_dofs, :][:, free_dofs].tocsc()
            u_f = spsolve(K_ff, f_vec[free_dofs])
            u = np.zeros(n_dofs, dtype=np.float64)
            u[free_dofs] = u_f

            # Compute CA cohesive stresses & check brittle debonding!
            new_intact = intact.copy()
            new_comp = np.zeros(len(glued_pairs), dtype=bool)
            for idx_p, (nl, nr, ax, sign, area) in enumerate(glued_pairs):
                du = u[3 * nl: 3 * nl + 3] - u[3 * nr: 3 * nr + 3]
                # sign=+1 means L is on -ax side of R, so pen = du[ax]*sign > 0 is compression, < 0 is tension (peel)
                gap_n = -du[ax] * sign
                if intact[idx_p]:
                    kn = min((e_ca / t_ca) * area, 2.5e4)
                    kt = min((g_ca / t_ca) * area, 1.2e4)
                    sig_n = max(0.0, (kn * gap_n) / max(area, 1e-4))
                    shear_axes = [a for a in range(3) if a != ax]
                    tau_t = math.hypot(kt * du[shear_axes[0]], kt * du[shear_axes[1]]) / max(area, 1e-4)
                    fi = math.hypot(sig_n / sigma_peel, tau_t / tau_shear)
                    if fi > 1.0:
                        new_intact[idx_p] = False
                        if gap_n < -1e-7:
                            new_comp[idx_p] = True
                else:
                    if gap_n < -1e-7:
                        new_comp[idx_p] = True

            if np.array_equal(new_intact, intact) and np.array_equal(new_comp, comp_active):
                break
            intact = new_intact
            comp_active = new_comp

        # Final adhesive stress audit on intact pairs (rear vs front)
        rear_peel, rear_shear, rear_fi = [], [], []
        front_fi = []
        debond_rear = 0
        debond_front = 0
        for idx_p, (nl, nr, ax, sign, area) in enumerate(glued_pairs):
            is_rear = coords[nl, 1] >= 186.0
            if not intact[idx_p]:
                if is_rear: debond_rear += 1
                else: debond_front += 1
                continue
            du = u[3 * nl: 3 * nl + 3] - u[3 * nr: 3 * nr + 3]
            gap_n = -du[ax] * sign
            kn = min((e_ca / t_ca) * area, 2.5e4)
            kt = min((g_ca / t_ca) * area, 1.2e4)
            sig_n = max(0.0, (kn * gap_n) / max(area, 1e-4))
            shear_axes = [a for a in range(3) if a != ax]
            tau_t = math.hypot(kt * du[shear_axes[0]], kt * du[shear_axes[1]]) / max(area, 1e-4)
            fi = math.hypot(sig_n / sigma_peel, tau_t / tau_shear)
            if is_rear:
                rear_peel.append(sig_n); rear_shear.append(tau_t); rear_fi.append(fi)
            else:
                front_fi.append(fi)

        n_rear_tot = sum(1 for nl, *_ in glued_pairs if coords[nl, 1] >= 186.0)
        n_front_tot = len(glued_pairs) - n_rear_tot
        bond_stats = {
            "rear_debonded_pairs": f"{debond_rear}/{n_rear_tot}",
            "front_debonded_pairs": f"{debond_front}/{n_front_tot}",
            "rear_ca_peel_p98_mpa": round(float(np.percentile(rear_peel, 98.0)) if rear_peel else 0.0, 2),
            "rear_ca_shear_p98_mpa": round(float(np.percentile(rear_shear, 98.0)) if rear_shear else 0.0, 2),
            "rear_ca_sf_p98": round(float(1.0 / max(np.percentile(rear_fi, 98.0), 1e-3)) if rear_fi else 0.0, 2),
            "front_ca_sf_p98": round(float(1.0 / max(np.percentile(front_fi, 98.0), 1e-3)) if front_fi else 0.0, 2),
        }
        return u, it + 1, bond_stats

    right_wing_clamp = off_r + np.nonzero(coords_r[:, 0] >= 132.0)[0]
    left_wing_load = np.nonzero(coords_l[:, 0] <= -132.0)[0]
    local_clamp = np.unique(np.concatenate([
        off_r + np.nonzero(coords_r[:, 0] >= 68.0)[0],
        np.nonzero(coords_l[:, 1] <= 22.0)[0],
        off_r + np.nonzero(coords_r[:, 1] <= 22.0)[0],
    ]))
    rear_left_load = np.nonzero((coords_l[:, 0] >= 16.0) & (coords_l[:, 0] <= 31.0) & (coords_l[:, 1] >= 187.0))[0]

    case_specs = [
        ("full_pull_x", "① 전체 상판 좌우 인장 (-Fx = 50 N)"),
        ("full_torsion_x", "② 전체 상판 좌우 비틀림 (+Mx = 1.5 N·m)"),
        ("rear_local_bend_y", "③ 후면 수평 굽힘 (+Fy = 30 N)"),
        ("rear_ball_pulloff", "④ 후면 볼캐치 탈착 (+Fz = 30 N)"),
        ("rear_ball_yank_90n", "⑤ 극한 과부하 탈착 (+Fz = 90 N ≈ 9.2 kgf)"),
    ]

    results = {}
    saved_fields = {}
    for cname, desc in case_specs:
        f = np.zeros(n_dofs, dtype=np.float64)
        if cname == "full_pull_x":
            fixed = right_wing_clamp
            f[3 * left_wing_load] = -50.0 / len(left_wing_load)
            probe_load = left_wing_load
        elif cname == "full_torsion_x":
            fixed = right_wing_clamp
            lc = coords_l[left_wing_load]
            yc, zc = float(lc[:, 1].mean()), float(lc[:, 2].mean())
            dy, dz = lc[:, 1] - yc, lc[:, 2] - zc
            r2 = float(np.sum(dy * dy + dz * dz))
            f[3 * left_wing_load + 1] = -(1500.0 / r2) * dz
            f[3 * left_wing_load + 2] = +(1500.0 / r2) * dy
            probe_load = left_wing_load
        elif cname == "rear_local_bend_y":
            fixed = local_clamp
            f[3 * rear_left_load + 1] = +30.0 / len(rear_left_load)
            probe_load = rear_left_load
        elif cname == "rear_ball_pulloff":
            fixed = local_clamp
            f[3 * rear_left_load + 2] = +30.0 / len(rear_left_load)
            probe_load = rear_left_load
        elif cname == "rear_ball_yank_90n":
            fixed = local_clamp
            f[3 * rear_left_load + 2] = +90.0 / len(rear_left_load)
            probe_load = rear_left_load

        u, iters, bstats = solve_cohesive_case(fixed, f)
        vm_l, zp_l, ctr_l = fft.compute_graded_stresses(u, coords, elems_l, ijk_l, xe, ye, ze, D_pla, "pla", ke_cache)
        vm_r, zp_r, ctr_r = fft.compute_graded_stresses(u, coords, elems_r, ijk_r, xe, ye, ze, D_pla, "pla", ke_cache)

        m_rl = (ctr_l[:, 0] >= 20.0) & (ctr_l[:, 0] <= 65.0) & (ctr_l[:, 1] >= 186.0)
        m_rr = (ctr_r[:, 0] >= 20.0) & (ctr_r[:, 0] <= 65.0) & (ctr_r[:, 1] >= 186.0)
        rear_vm = np.concatenate([vm_l[m_rl], vm_r[m_rr]])
        rear_zp = np.concatenate([zp_l[m_rl], zp_r[m_rr]])
        m_fl = (ctr_l[:, 0] >= -12.0) & (ctr_l[:, 0] <= 12.0) & (ctr_l[:, 1] >= 15.0) & (ctr_l[:, 1] <= 85.0)
        m_fr = (ctr_r[:, 0] >= -12.0) & (ctr_r[:, 0] <= 12.0) & (ctr_r[:, 1] >= 15.0) & (ctr_r[:, 1] <= 85.0)
        front_vm = np.concatenate([vm_l[m_fl], vm_r[m_fr]])

        u3 = u.reshape(-1, 3)
        rel_xyz = u3[rear_l_probe].mean(axis=0) - u3[rear_r_probe].mean(axis=0)
        rvm_p99 = float(np.percentile(rear_vm, 99.0))
        rzp_p99 = float(np.percentile(rear_zp, 99.0))
        fvm_p99 = float(np.percentile(front_vm, 99.0))
        pla_sf = min(32.0 / max(rvm_p99, 1e-3), 16.0 / max(rzp_p99, 1e-3))

        results[cname] = {
            "desc": desc,
            "iters": iters,
            "load_point_disp_mm": round(float(np.max(np.linalg.norm(u3[probe_load], axis=1))), 3),
            "rear_seam_rel_mm": round(float(np.linalg.norm(rel_xyz)), 3),
            "rear_gap_x_mm": round(float(max(0.0, -rel_xyz[0])), 3),
            "rear_step_z_mm": round(float(abs(rel_xyz[2])), 3),
            "rear_shift_y_mm": round(float(abs(rel_xyz[1])), 3),
            "rear_vm_p99_mpa": round(rvm_p99, 2),
            "rear_zp_p99_mpa": round(rzp_p99, 2),
            "front_palmrest_vm_p99_mpa": round(fvm_p99, 2),
            "rear_pla_sf": round(pla_sf, 2),
            **bstats,
        }
        if cname != "rear_ball_yank_90n":
            saved_fields[cname] = (u3, vm_l, vm_r, ctr_l, ctr_r, elems_l, elems_r)
        print(
            f"  [{label}] {cname:18s} dR={results[cname]['rear_seam_rel_mm']:.3f} (dZ={results[cname]['rear_step_z_mm']:.3f}) "
            f"PLA_SF={pla_sf:.2f}x | CA_SF={bstats['rear_ca_sf_p98']:.2f}x | peel={bstats['rear_ca_peel_p98_mpa']:.2f} "
            f"shear={bstats['rear_ca_shear_p98_mpa']:.2f} | debond_R={bstats['rear_debonded_pairs']}",
            flush=True,
        )

    return {
        "label": label,
        "rear_bond_area_mm2": round(rear_bond_area, 1),
        "front_bond_area_mm2": round(front_bond_area, 1),
        "ca_strength_mpa": {"peel": sigma_peel, "shear": tau_shear},
        "solve_seconds": round(time.time() - t0, 1),
        "cases": results,
        "_saved_fields": saved_fields,
    }


def main():
    strike_bl = build_exact_luban_bl_strike()
    l18, r18 = leg.load_v718_halves()

    res_std = run_glued_fea("v718_ca_normal", l18, r18, strike_bl, sigma_peel=8.0, tau_shear=10.0)
    res_weak = run_glued_fea("v718_ca_weak", l18, r18, strike_bl, sigma_peel=4.0, tau_shear=5.0)

    # Plot 4-panel stress map for v7.18 + CA (normal)!
    fft.plot_full_topcase_4panel("v718_glued", "v7.18 + CA Glue", res_std, OUT_DIR / "full_v718_glued_4cases.png")

    out = {
        "v718_ca_normal": {k: v for k, v in res_std.items() if k != "_saved_fields"},
        "v718_ca_weak": {k: v for k, v in res_weak.items() if k != "_saved_fields"},
    }
    (OUT_DIR / "fea_v718_glued.json").write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    print("DONE_GLUED_FEA ->", OUT_DIR / "fea_v718_glued.json")


if __name__ == "__main__":
    main()
