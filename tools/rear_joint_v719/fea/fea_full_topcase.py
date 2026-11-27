"""Full-Topcase (298.5 x 197.8 x 20.1 mm) Graded-Grid 3D Orthotropic Nonlinear-Contact FEA
comparing ALL 4 generations WITH the complete 80 mm palmrest + 3 front dovetails + side bezels assembled!

Graded tensor-product Hex8 mesh:
  - Fine resolution in the rear joint zone (X=20..66, Y=186..198: ~1.5 x 1.2 x 1.6 mm)
  - Medium resolution at the 3 front dovetails (X=-8..10, Y=18..82: ~2.5 x 4.0 mm)
  - Coarse resolution on outer palmrest & left/right wings (captures full portal-frame stiffness cleanly!)
  - Strict frictionless unilateral normal contact (mu=0, ZERO fake tangential glue) at BOTH front dovetails AND rear joint!
  - 304 Stainless Steel LUBAN BL strike plate bolted at exact CANOT insert cylinders (plus Gap-3 M2 bolt for kama_bolt).

4 Full-Topcase Physical Load Cases (same for v7.17, v7.18, Gooseneck, Kama-Bolt):
  1. full_pull_x      : Whole topcase pulled apart (-Fx = 50 N ≈ 5.1 kgf on Left wing, Right wing clamped)
                        -> Direct test of palmrest load-sharing + rear seam opening!
  2. full_torsion_x   : Whole topcase twisted (±Mx = 1.50 N·m twisting Left wing vs Right wing)
                        -> Tests full-frame wringing stiffness & rear joint stress!
  3. rear_local_push  : Local rear-bezel sideways flex (+Fy = 30 N at rear bezel X=20..32, Right & front clamped)
                        -> Tests local rear bezel stiffness inside the assembled frame!
  4. rear_ball_pulloff: Rear ball-catch pull-off (+Fz = 30 N lifting left-rear X=20..44 while Right & front catches held)
                        -> Tests rear seam Z-step pop-open when pulling the topcase off the bottomcase!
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
import shapely.geometry as sg
from shapely import contains_xy

ROOT = Path("/home/minpeter/github.com/minpeter/maru60")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_topcase_draft as bt  # noqa: E402
from maru60 import mesh_io  # noqa: E402
from tools.rear_joint_v719.joints import KAMA_BOLT_SPEC, build_full_topcase_v719  # noqa: E402
from tools.rear_joint_v719.verify_v719 import build_exact_luban_bl_strike  # noqa: E402
import fea_sim  # noqa: E402
import run_legacy_fea as leg  # noqa: E402

OUT_DIR = Path(__file__).resolve().parents[1] / "results"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def make_graded_axes() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build tensor-product graded grid edges (xe, ye, ze) covering the full 298.5 x 197.8 x 20.1 mm topcase."""
    xe = np.unique(np.concatenate([
        np.linspace(-149.25, -14.0, 12),     # Left wing (~12 mm)
        np.linspace(-14.0, 12.0, 12),        # 3 Front dovetails (~2.3 mm)
        np.linspace(12.0, 22.0, 4),          # Transition
        np.linspace(22.0, 66.0, 29),         # Rear joint FINE (~1.57 mm)
        np.linspace(66.0, 149.25, 10),       # Right wing (~9 mm)
    ]))
    ye = np.unique(np.concatenate([
        np.linspace(0.0, 18.0, 3),           # Front lip
        np.linspace(18.0, 82.0, 14),         # Palmrest & 3 front dovetails (~4.9 mm)
        np.linspace(82.0, 186.5, 9),         # Side rails (~13 mm)
        np.array([186.5, 187.8, 189.1, 190.4, 191.7, 193.0, 194.2, 194.92, 196.34, 197.77]),  # Rear bezel FINE (~1.3 mm + exact skirt/lap edges!)
    ]))
    ze = np.unique(np.concatenate([
        np.array([0.0, 1.8, 3.4, 5.0, 6.4, 8.0, 9.69, 12.5, 15.5, 18.0, 20.12]),
    ]))
    return xe, ye, ze


def hex8_ke_and_B0_brick(hx: float, hy: float, hz: float, D: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    gp = [-1.0 / math.sqrt(3.0), 1.0 / math.sqrt(3.0)]
    xi_n = np.array([-1, 1, 1, -1, -1, 1, 1, -1], dtype=np.float64)
    et_n = np.array([-1, -1, 1, 1, -1, -1, 1, 1], dtype=np.float64)
    ze_n = np.array([-1, -1, -1, -1, 1, 1, 1, 1], dtype=np.float64)

    def B_at(xi: float, et: float, ze: float) -> np.ndarray:
        dN_dx = 0.125 * xi_n * (1.0 + et_n * et) * (1.0 + ze_n * ze) * (2.0 / hx)
        dN_dy = 0.125 * (1.0 + xi_n * xi) * et_n * (1.0 + ze_n * ze) * (2.0 / hy)
        dN_dz = 0.125 * (1.0 + xi_n * xi) * (1.0 + et_n * et) * ze_n * (2.0 / hz)
        B = np.zeros((6, 24), dtype=np.float64)
        for a in range(8):
            c = 3 * a
            B[0, c] = dN_dx[a]
            B[1, c + 1] = dN_dy[a]
            B[2, c + 2] = dN_dz[a]
            B[3, c] = dN_dy[a]
            B[3, c + 1] = dN_dx[a]
            B[4, c + 1] = dN_dz[a]
            B[4, c + 2] = dN_dy[a]
            B[5, c] = dN_dz[a]
            B[5, c + 2] = dN_dx[a]
        return B

    Ke = np.zeros((24, 24), dtype=np.float64)
    detJ = (hx * hy * hz) / 8.0
    for xi in gp:
        for et in gp:
            for ze in gp:
                B = B_at(xi, et, ze)
                Ke += (B.T @ D @ B) * detJ
    return Ke, B_at(0.0, 0.0, 0.0)


def voxelize_graded(mf, xe: np.ndarray, ye: np.ndarray, ze: np.ndarray) -> np.ndarray:
    xc = 0.5 * (xe[:-1] + xe[1:])
    yc = 0.5 * (ye[:-1] + ye[1:])
    zc = 0.5 * (ze[:-1] + ze[1:])
    occ = np.zeros((len(xc), len(yc), len(zc)), dtype=bool)
    xx, yy = np.meshgrid(xc, yc, indexing="ij")
    for k, zval in enumerate(zc):
        sl = mesh_io.slice_material(mf, float(zval))
        if not sl.is_empty:
            occ[:, :, k] = contains_xy(sl, xx, yy)
    return occ


def build_graded_part(occ: np.ndarray, xe: np.ndarray, ye: np.ndarray, ze: np.ndarray, node_offset: int):
    ix, iy, iz = np.nonzero(occ)
    ne = len(ix)
    nx, ny, nz = occ.shape
    dx = np.array([0, 1, 1, 0, 0, 1, 1, 0], dtype=np.int32)
    dy = np.array([0, 0, 1, 1, 0, 0, 1, 1], dtype=np.int32)
    dz = np.array([0, 0, 0, 0, 1, 1, 1, 1], dtype=np.int32)
    gx = ix[:, None] + dx[None, :]
    gy = iy[:, None] + dy[None, :]
    gz = iz[:, None] + dz[None, :]
    flat = gx * ((ny + 1) * (nz + 1)) + gy * (nz + 1) + gz
    uniq, inv = np.unique(flat.ravel(), return_inverse=True)
    elems = inv.reshape(ne, 8).astype(np.int32) + node_offset
    ugz = uniq % (nz + 1)
    rem = uniq // (nz + 1)
    ugy = rem % (ny + 1)
    ugx = rem // (ny + 1)
    coords = np.column_stack([xe[ugx], ye[ugy], ze[ugz]]).astype(np.float64)
    gmap = {(int(a), int(b), int(c)): node_offset + idx for idx, (a, b, c) in enumerate(zip(ugx, ugy, ugz))}
    return coords, elems, (ix, iy, iz), gmap


def assemble_graded_K(parts_info, xe, ye, ze, n_nodes: int) -> tuple[sparse.csc_matrix, dict]:
    """Assemble global K for graded bricks, caching Ke & B0 by (hx, hy, hz, mat_key)."""
    dxe, dye, dze = np.diff(xe), np.diff(ye), np.diff(ze)
    ii, jj = np.meshgrid(np.arange(24), np.arange(24), indexing="ij")
    ii_f, jj_f = ii.ravel(), jj.ravel()
    ke_cache: dict[tuple, tuple[np.ndarray, np.ndarray]] = {}
    rows_all, cols_all, vals_all = [], [], []

    for elems, (ix, iy, iz), D_mat, mkey in parts_info:
        if len(elems) == 0:
            continue
        edofs = np.empty((len(elems), 24), dtype=np.int32)
        for a in range(8):
            edofs[:, 3 * a] = 3 * elems[:, a]
            edofs[:, 3 * a + 1] = 3 * elems[:, a] + 1
            edofs[:, 3 * a + 2] = 3 * elems[:, a] + 2
        # Group elements by rounded brick dimensions
        hx_a = np.round(dxe[ix], 4)
        hy_a = np.round(dye[iy], 4)
        hz_a = np.round(dze[iz], 4)
        keys = list(zip(hx_a, hy_a, hz_a))
        groups: dict[tuple, list[int]] = {}
        for eidx, k in enumerate(keys):
            groups.setdefault(k, []).append(eidx)
        for (hx, hy, hz), idxs in groups.items():
            ck = (mkey, hx, hy, hz)
            if ck not in ke_cache:
                ke_cache[ck] = hex8_ke_and_B0_brick(hx, hy, hz, D_mat)
            Ke, _ = ke_cache[ck]
            idx_arr = np.array(idxs, dtype=np.int32)
            sub = edofs[idx_arr]
            rows_all.append(sub[:, ii_f].ravel())
            cols_all.append(sub[:, jj_f].ravel())
            vals_all.append(np.broadcast_to(Ke.ravel()[None, :], (len(idx_arr), 576)).ravel())
    K = sparse.coo_matrix((np.concatenate(vals_all), (np.concatenate(rows_all), np.concatenate(cols_all))),
                          shape=(3 * n_nodes, 3 * n_nodes)).tocsc()
    return K, ke_cache


def compute_graded_stresses(u, coords, elems, ijk, xe, ye, ze, D_mat, mkey, ke_cache):
    dxe, dye, dze = np.diff(xe), np.diff(ye), np.diff(ze)
    ix, iy, iz = ijk
    ne = len(elems)
    vm = np.zeros(ne, dtype=np.float64)
    z_peel = np.zeros(ne, dtype=np.float64)
    edofs = np.empty((ne, 24), dtype=np.int32)
    for a in range(8):
        edofs[:, 3 * a] = 3 * elems[:, a]
        edofs[:, 3 * a + 1] = 3 * elems[:, a] + 1
        edofs[:, 3 * a + 2] = 3 * elems[:, a] + 2
    hx_a, hy_a, hz_a = np.round(dxe[ix], 4), np.round(dye[iy], 4), np.round(dze[iz], 4)
    groups: dict[tuple, list[int]] = {}
    for eidx, k in enumerate(zip(hx_a, hy_a, hz_a)):
        groups.setdefault(k, []).append(eidx)
    for (hx, hy, hz), idxs in groups.items():
        _, B0 = ke_cache[(mkey, hx, hy, hz)]
        idx_arr = np.array(idxs, dtype=np.int32)
        sig = u[edofs[idx_arr]] @ (D_mat @ B0).T
        sxx, syy, szz, sxy, syz, sxz = sig.T
        vm[idx_arr] = np.sqrt(0.5 * ((sxx - syy) ** 2 + (syy - szz) ** 2 + (szz - sxx) ** 2) + 3.0 * (sxy ** 2 + syz ** 2 + sxz ** 2))
        z_peel[idx_arr] = np.maximum(0.0, szz)
    centers = coords[elems].mean(axis=1)
    return vm, z_peel, centers


def run_full_topcase_fea(label: str, left_mf, right_mf, strike_mf, has_gap3_bolt: bool = False) -> dict[str, Any]:
    t0 = time.time()
    xe, ye, ze = make_graded_axes()
    occ_l = voxelize_graded(left_mf, xe, ye, ze)
    occ_r = voxelize_graded(right_mf, xe, ye, ze)
    occ_s = voxelize_graded(strike_mf, xe, ye, ze)

    coords_l, elems_l, ijk_l, gmap_l = build_graded_part(occ_l, xe, ye, ze, 0)
    off_r = len(coords_l)
    coords_r, elems_r, ijk_r, gmap_r = build_graded_part(occ_r, xe, ye, ze, off_r)
    off_s = off_r + len(coords_r)
    coords_s, elems_s, ijk_s, _ = build_graded_part(occ_s, xe, ye, ze, off_s)

    coords = np.vstack([coords_l, coords_r, coords_s])
    n_nodes = len(coords)
    n_dofs = 3 * n_nodes

    D_pla = fea_sim.orthotropic_D(2600.0, 2000.0, 0.35, 0.35, 950.0, 780.0)
    D_stl = fea_sim.orthotropic_D(193000.0, 193000.0, 0.29, 0.29, 74800.0, 74800.0)
    K_base, ke_cache = assemble_graded_K(
        [(elems_l, ijk_l, D_pla, "pla"), (elems_r, ijk_r, D_pla, "pla"), (elems_s, ijk_s, D_stl, "stl")],
        xe, ye, ze, n_nodes,
    )

    # Bolt ties at BL steel strike (and Gap 3 for kama_bolt)
    k_bolt = 1.5e4
    bolt_springs: list[tuple[int, int, float]] = []

    def tie_bolt(bx: float, by: float, owner_c: np.ndarray, owner_off: int, z_omax: float = 5.4,
                 targ_c: np.ndarray = coords_s, targ_off: int = off_s, z_tmin: float = 4.6, z_tmax: float = 7.6):
        d_o = np.hypot(owner_c[:, 0] - bx, owner_c[:, 1] - by)
        idx_o = np.nonzero((d_o <= 2.6) & (owner_c[:, 2] >= 1.5) & (owner_c[:, 2] <= z_omax))[0]
        d_t = np.hypot(targ_c[:, 0] - bx, targ_c[:, 1] - by)
        idx_t = np.nonzero((d_t <= 2.6) & (targ_c[:, 2] >= z_tmin) & (targ_c[:, 2] <= z_tmax))[0]
        if len(idx_o) == 0 or len(idx_t) == 0:
            return
        for it in idx_t:
            dists = np.linalg.norm(owner_c[idx_o] - targ_c[it], axis=1)
            for io in idx_o[np.argsort(dists)[:2]]:
                na, nb = owner_off + int(io), targ_off + int(it)
                for ax in range(3):
                    bolt_springs.append((3 * na + ax, 3 * nb + ax, k_bolt))

    d_bl_l_in_L = np.hypot(coords_l[:, 0] - 47.60, coords_l[:, 1] - 190.95)
    if np.any((d_bl_l_in_L <= 2.6) & (coords_l[:, 2] <= 5.4)):
        tie_bolt(47.60, 190.95, coords_l, 0)
    else:
        tie_bolt(47.60, 190.95, coords_r, off_r)
    tie_bolt(58.60, 190.95, coords_r, off_r)

    if has_gap3_bolt:
        tie_bolt(KAMA_BOLT_SPEC["bolt_x"], KAMA_BOLT_SPEC["bolt_y"], coords_r, off_r, z_omax=5.4,
                 targ_c=coords_l, targ_off=0, z_tmin=4.8, z_tmax=8.4)

    # Also model front-dovetail compression-rib press-fit lightly? NO! Keep pure frictionless unilateral contact
    # across BOTH the 3 front dovetails AND the rear joint so 100% of load sharing comes from true geometry!
    contact_pairs = fea_sim.find_contact_pairs(occ_l, occ_r, gmap_l, gmap_r, max_gap_voxels=0)
    k_cont = 8.0e3
    K_tied = K_base + fea_sim.add_spring_matrix(n_dofs, bolt_springs) + sparse.eye(n_dofs, format="csc") * 1e-3

    # Nodes for seam-opening measurements right across each design's actual rear seam X!
    sx_probe = 53.1 if label == "v717_prev" else (28.0 if label == "v718_printing" else 33.0)
    rear_l_probe = np.nonzero((coords_l[:, 0] >= sx_probe - 10.0) & (coords_l[:, 0] <= sx_probe - 0.5) & (coords_l[:, 1] >= 187.0))[0]
    rear_r_probe = off_r + np.nonzero((coords_r[:, 0] >= sx_probe + 0.5) & (coords_r[:, 0] <= sx_probe + 10.5) & (coords_r[:, 1] >= 187.0))[0]

    def solve_case(fixed_nodes: np.ndarray, f_vec: np.ndarray) -> tuple[np.ndarray, int, int]:
        fixed_dofs = np.concatenate([3 * fixed_nodes, 3 * fixed_nodes + 1, 3 * fixed_nodes + 2])
        free_mask = np.ones(n_dofs, dtype=bool)
        free_mask[fixed_dofs] = False
        free_dofs = np.nonzero(free_mask)[0]

        active = np.ones(len(contact_pairs), dtype=bool)
        u = np.zeros(n_dofs, dtype=np.float64)
        for it in range(7):
            c_springs = []
            for idx_p, is_on in enumerate(active):
                if is_on:
                    nl, nr, ax, _ = contact_pairs[idx_p]
                    c_springs.append((3 * nl + ax, 3 * nr + ax, k_cont))
            K_tot = K_tied + fea_sim.add_spring_matrix(n_dofs, c_springs)
            K_ff = K_tot[free_dofs, :][:, free_dofs].tocsc()
            u_f = spsolve(K_ff, f_vec[free_dofs])
            u = np.zeros(n_dofs, dtype=np.float64)
            u[free_dofs] = u_f

            new_active = np.zeros(len(contact_pairs), dtype=bool)
            for idx_p, (nl, nr, ax, sign) in enumerate(contact_pairs):
                pen = (u[3 * nl + ax] - u[3 * nr + ax]) * sign
                if pen > 1e-7:
                    new_active[idx_p] = True
            if np.array_equal(new_active, active):
                return u, it + 1, int(active.sum())
            active = new_active
        return u, 7, int(active.sum())

    # Define 4 realistic FULL-TOPCASE load cases!
    right_wing_clamp = off_r + np.nonzero(coords_r[:, 0] >= 132.0)[0]
    left_wing_load = np.nonzero(coords_l[:, 0] <= -132.0)[0]
    # For local rear tests inside the assembled full topcase: clamp Right half rear/wing (X >= 68) + front palmrest outer feet (Y <= 25)!
    local_clamp = np.unique(np.concatenate([
        off_r + np.nonzero(coords_r[:, 0] >= 68.0)[0],
        np.nonzero(coords_l[:, 1] <= 22.0)[0],
        off_r + np.nonzero(coords_r[:, 1] <= 22.0)[0],
    ]))
    rear_left_load = np.nonzero((coords_l[:, 0] >= 16.0) & (coords_l[:, 0] <= 31.0) & (coords_l[:, 1] >= 187.0))[0]

    case_specs = [
        ("full_pull_x", "① 전체 상판 좌우 인장 (-Fx = 50 N, 팜레스트 결합)"),
        ("full_torsion_x", "② 전체 상판 좌우 비틀림 (+Mx = 1.5 N·m)"),
        ("rear_local_bend_y", "③ 결합 상태 후면 수평 굽힘 (+Fy = 30 N)"),
        ("rear_ball_pulloff", "④ 결합 상태 후면 볼캐치 탈착 (+Fz = 30 N)"),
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
        else:
            raise ValueError(cname)

        u, iters, n_act = solve_case(fixed, f)
        print(f"  [FULL/{label}] {cname}: iters={iters} contacts={n_act}/{len(contact_pairs)}", flush=True)

        vm_l, zp_l, ctr_l = compute_graded_stresses(u, coords, elems_l, ijk_l, xe, ye, ze, D_pla, "pla", ke_cache)
        vm_r, zp_r, ctr_r = compute_graded_stresses(u, coords, elems_r, ijk_r, xe, ye, ze, D_pla, "pla", ke_cache)

        # Measure stresses SPECIFICALLY in the rear joint region (X = 20..65, Y >= 186)!
        m_rl = (ctr_l[:, 0] >= 20.0) & (ctr_l[:, 0] <= 65.0) & (ctr_l[:, 1] >= 186.0)
        m_rr = (ctr_r[:, 0] >= 20.0) & (ctr_r[:, 0] <= 65.0) & (ctr_r[:, 1] >= 186.0)
        rear_vm = np.concatenate([vm_l[m_rl], vm_r[m_rr]])
        rear_zp = np.concatenate([zp_l[m_rl], zp_r[m_rr]])
        # Also front palmrest dovetail stress (X = -12..12, Y = 15..85) to see how much load the palmrest takes!
        m_fl = (ctr_l[:, 0] >= -12.0) & (ctr_l[:, 0] <= 12.0) & (ctr_l[:, 1] >= 15.0) & (ctr_l[:, 1] <= 85.0)
        m_fr = (ctr_r[:, 0] >= -12.0) & (ctr_r[:, 0] <= 12.0) & (ctr_r[:, 1] >= 15.0) & (ctr_r[:, 1] <= 85.0)
        front_vm = np.concatenate([vm_l[m_fl], vm_r[m_fr]])

        u3 = u.reshape(-1, 3)
        # Rear seam relative opening/step between Left(X=22..32) and Right(X=33..43)!
        rel_xyz = u3[rear_l_probe].mean(axis=0) - u3[rear_r_probe].mean(axis=0)
        rear_gap_x = float(max(0.0, -rel_xyz[0]))
        rear_step_z = float(abs(rel_xyz[2]))
        rear_shift_y = float(abs(rel_xyz[1]))
        rear_rel_tot = float(np.linalg.norm(rel_xyz))
        load_disp = float(np.max(np.linalg.norm(u3[probe_load], axis=1)))

        rvm_p99 = float(np.percentile(rear_vm, 99.0))
        rzp_p99 = float(np.percentile(rear_zp, 99.0))
        fvm_p99 = float(np.percentile(front_vm, 99.0))
        sf_rear = min(32.0 / max(rvm_p99, 1e-3), 16.0 / max(rzp_p99, 1e-3))

        results[cname] = {
            "desc": desc,
            "load_point_disp_mm": round(load_disp, 3),
            "rear_seam_rel_mm": round(rear_rel_tot, 3),
            "rear_gap_x_mm": round(rear_gap_x, 3),
            "rear_step_z_mm": round(rear_step_z, 3),
            "rear_shift_y_mm": round(rear_shift_y, 3),
            "rear_vm_p99_mpa": round(rvm_p99, 2),
            "rear_zp_p99_mpa": round(rzp_p99, 2),
            "front_palmrest_vm_p99_mpa": round(fvm_p99, 2),
            "rear_sf": round(sf_rear, 2),
        }
        saved_fields[cname] = (u3, vm_l, vm_r, ctr_l, ctr_r, elems_l, elems_r)

    return {
        "label": label,
        "elements": {"left": len(elems_l), "right": len(elems_r), "strike": len(elems_s)},
        "contact_pairs_total": len(contact_pairs),
        "solve_seconds": round(time.time() - t0, 1),
        "cases": results,
        "_saved_fields": saved_fields,
    }


def plot_full_topcase_4panel(key: str, title_prefix: str, res: dict, out_png: Path):
    """Plot top-down 3D perspective of the ENTIRE 298.5x197.8 mm topcase showing palmrest + rear joint stress!"""
    saved = res["_saved_fields"]
    plt.style.use("dark_background")
    fig, axes = plt.subplots(2, 2, figsize=(10.6, 6.2), subplot_kw={"projection": "3d"}, facecolor="#0d1117")
    fig.subplots_adjust(left=0.01, right=0.91, top=0.91, bottom=0.03, wspace=0.03, hspace=0.16)

    order = [
        ("full_pull_x", "1. Full Pull (-Fx=50N w/ Palmrest)", 25.0),
        ("full_torsion_x", "2. Full Torsion (+Mx=1.5N*m)", 4.0),
        ("rear_local_bend_y", "3. Rear Local Bend (+Fy=30N)", 12.0),
        ("rear_ball_pulloff", "4. Rear Ball-Catch Pull-Off (+Fz=30N)", 12.0),
    ]
    cmap = plt.get_cmap("turbo")
    vmax = 10.0
    sc_last = None

    for ax, (cname, title, base_scale) in zip(axes.ravel(), order):
        ax.set_facecolor("#0d1117")
        u3, vm_l, vm_r, ctr_l, ctr_r, el, er = saved[cname]
        rep = res["cases"][cname]
        scale_u = min(base_scale, 14.0 / max(rep["load_point_disp_mm"], 0.1))
        def_l = ctr_l + scale_u * u3[el].mean(axis=1)
        def_r = ctr_r + scale_u * u3[er].mean(axis=1)
        pts = np.vstack([def_l, def_r])
        vals = np.concatenate([vm_l, vm_r])
        idx = np.argsort(vals)
        pts, vals = pts[idx], vals[idx]

        sc_last = ax.scatter(
            pts[:, 0], pts[:, 1], pts[:, 2],
            c=np.clip(vals, 0.0, vmax), cmap=cmap, vmin=0.0, vmax=vmax,
            s=5.5, alpha=0.88, linewidths=0,
        )
        ax.set_title(
            f"[{title_prefix}] {title}\nRear Seam dR {rep['rear_seam_rel_mm']:.3f}mm (dZ {rep['rear_step_z_mm']:.3f}) | Rear {rep['rear_vm_p99_mpa']:.2f}MPa | Palm {rep['front_palmrest_vm_p99_mpa']:.2f}MPa",
            fontsize=8.3, color="#f1f5f9", pad=3, fontweight="bold",
        )
        ax.view_init(elev=38, azim=-72)
        ax.set_xlim(-155, 155)
        ax.set_ylim(-5, 208)
        ax.set_zlim(-10, 35)
        ax.set_box_aspect((300, 200, 65))
        ax.set_xticks([-150, 0, 53, 150])
        ax.set_yticks([0, 80, 195])
        ax.set_zticks([0, 20])
        ax.tick_params(labelsize=6.8, colors="#94a3b8")
        for pane in (ax.xaxis.pane, ax.yaxis.pane, ax.zaxis.pane):
            pane.set_facecolor((0.07, 0.09, 0.13, 0.85))
            pane.set_edgecolor((0.20, 0.26, 0.34, 0.5))
        ax.grid(True, color="#1e293b", linewidth=0.4)

    cbar_ax = fig.add_axes([0.925, 0.14, 0.018, 0.72])
    cb = fig.colorbar(sc_last, cax=cbar_ax)
    cb.set_label("Von Mises Stress (MPa)  [Full Topcase]", fontsize=8.5, color="#e2e8f0")
    cb.ax.tick_params(labelsize=8, colors="#e2e8f0")

    fig.savefig(out_png, dpi=150, facecolor="#0d1117")
    plt.close(fig)
    print(f"SAVED FULL PLOT {key}: {out_png}", flush=True)


def main():
    strike_bl = build_exact_luban_bl_strike()
    l17, r17 = leg.load_v717_halves()
    l18, r18 = leg.load_v718_halves()
    gl, gr, _ = build_full_topcase_v719("gooseneck")
    kl, kr, _ = build_full_topcase_v719("kama_bolt")

    configs = [
        ("v717_prev", "v7.17 Prev", l17, r17, False),
        ("v718_printing", "v7.18 Printing", l18, r18, False),
        ("gooseneck", "v7.19 Gooseneck", gl, gr, False),
        ("kama_bolt", "v7.19 Kama-Bolt", kl, kr, True),
    ]
    combined = {}
    for key, title, lmf, rmf, g3b in configs:
        print(f"=== Running FULL-TOPCASE FEA (w/ Palmrest + 3 Front Dovetails): {key} ===", flush=True)
        res = run_full_topcase_fea(key, lmf, rmf, strike_bl, has_gap3_bolt=g3b)
        plot_full_topcase_4panel(key, title, res, OUT_DIR / f"full_{key}_4cases.png")
        combined[key] = {k: v for k, v in res.items() if k != "_saved_fields"}

    (OUT_DIR / "fea_full_4way.json").write_text(json.dumps(combined, indent=2, ensure_ascii=False) + "\n")
    for name, d in combined.items():
        print(f"\n=== FULL TOPCASE: {name} (elems={d['elements']}, t={d['solve_seconds']}s) ===")
        for cn, cv in d["cases"].items():
            print(
                f"  {cn:18s} rear_dR={cv['rear_seam_rel_mm']:6.3f} (dX={cv['rear_gap_x_mm']:.3f} dZ={cv['rear_step_z_mm']:.3f}) "
                f"rear_vm={cv['rear_vm_p99_mpa']:5.2f} palm_vm={cv['front_palmrest_vm_p99_mpa']:5.2f} rear_SF={cv['rear_sf']:5.2f}x"
            )


if __name__ == "__main__":
    main()
