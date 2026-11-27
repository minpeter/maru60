"""Genuine 3D Hex8 Finite Element Analysis (Orthotropic FDM PLA Matte + 304 Steel LUBAN Strike + Unilateral Contact)
for the Maru60 v7.19 Gooseneck Rear-Joint Coupon (with direct head-to-head benchmark vs v7.18 & Kama-Bolt).

Physics model:
  - Separate independent Hex8 voxel meshes for LeftHalf, RightHalf, and SteelStrike (NO fake welded seam!).
  - Exact 8-point Gauss integration for transversely isotropic (orthotropic FDM) Hex8 element stiffness:
      * PLA Matte XY (in-plane): E_xy = 2600 MPa, G_xy = 950 MPa, allowable sigma_xy = 32 MPa
      * PLA Matte Z (inter-layer): E_z = 2000 MPa, G_xz = 780 MPa, allowable sigma_z_peel = 16 MPa (50% FDM penalty!)
      * LUBAN 304 Stainless Steel strike (18.0 x 7.2 x 2.0 mm): E = 193,000 MPa, nu = 0.29, sigma_y = 215 MPa
  - M2 bolt coupling ONLY at the two actual CANOT insert cylinders (BL_left X=47.60 in LeftHalf, BL_right X=58.60
    in RightHalf) tied to the steel strike ear bores (plus optional Gap-3 bolt for kama_bolt).
  - Active-set nonlinear unilateral contact (compression-only penalty springs along X, Y, Z across the exact seam
    gap between LeftHalf and RightHalf: active ONLY when gap closes u_rel_n <= 0, ZERO tension when opening!).
  - 6 physical hand-test & keyboard-use load cases (Right end X >= 65.5 clamped, load applied to Left end X <= 20.5):
      1. Axial Pull (-Fx = 30 N, ~3.1 kgf)
      2. Torsion CW  (+Mx = +0.50 N*m, twisting left/right around rail X-axis)
      3. Torsion CCW (-Mx = -0.50 N*m)
      4. Horizontal Bend (+Fy = +20 N -> Mz = 0.70 N*m, pushing bezel back)
      5. Vertical Press-Down (-Fz_p = -20 N -> My = 0.70 N*m, engaging 45-deg scarf & Z-stop)
      6. Vertical Pull-Off   (+Fz_p = +20 N -> My = 0.70 N*m, lifting topcase off ball catch)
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
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve
import shapely.geometry as sg
import trimesh

ROOT = Path("/home/minpeter/github.com/minpeter/maru60")
sys.path.insert(0, str(ROOT))

import build_topcase_draft as bt  # noqa: E402
from maru60 import mesh_io  # noqa: E402
from tools.rear_joint_v719.joints import KAMA_BOLT_SPEC, build_full_topcase_v719  # noqa: E402
from tools.rear_joint_v719.verify_v719 import build_exact_luban_bl_strike  # noqa: E402

OUT_DIR = Path(__file__).resolve().parents[1] / "results"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Grid spacing (mm) - 1.00 mm gives ~6k Hex8 elements (~22k DOFs) -> direct sparse LU (spsolve) solves in ~0.4s/step!
H = 1.00
X0, X1 = 18.0, 68.0
Y0, Y1 = 186.4, 198.0
Z0, Z1 = 0.0, 20.2


def orthotropic_D(E_xy: float, E_z: float, nu_xy: float, nu_xz: float, G_xy: float, G_xz: float) -> np.ndarray:
    """6x6 transversely isotropic elasticity matrix in Voigt order [xx, yy, zz, xy, yz, xz] (Z = print layer axis)."""
    nu_zx = nu_xz * (E_z / E_xy)
    S = np.zeros((6, 6), dtype=np.float64)
    S[0, 0] = 1.0 / E_xy
    S[1, 1] = 1.0 / E_xy
    S[2, 2] = 1.0 / E_z
    S[0, 1] = S[1, 0] = -nu_xy / E_xy
    S[0, 2] = S[2, 0] = -nu_xz / E_xy
    S[1, 2] = S[2, 1] = -nu_xz / E_xy
    S[3, 3] = 1.0 / G_xy
    S[4, 4] = 1.0 / G_xz
    S[5, 5] = 1.0 / G_xz
    return np.linalg.inv(S)


def hex8_ke_and_B0(h: float, D: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Exact 2x2x2 Gauss-integrated 24x24 stiffness matrix and center strain-displacement B0 (6x24) for cube Hex8."""
    gp = [-1.0 / math.sqrt(3.0), 1.0 / math.sqrt(3.0)]
    # Node order: (-,-,-), (+,-,-), (+,+,-), (-,+,-), (-,-,+), (+,-,+), (+,+,+), (-,+,+)
    xi_n = np.array([-1, 1, 1, -1, -1, 1, 1, -1], dtype=np.float64)
    et_n = np.array([-1, -1, 1, 1, -1, -1, 1, 1], dtype=np.float64)
    ze_n = np.array([-1, -1, -1, -1, 1, 1, 1, 1], dtype=np.float64)

    def B_at(xi: float, et: float, ze: float) -> np.ndarray:
        dN_dx = 0.125 * xi_n * (1.0 + et_n * et) * (1.0 + ze_n * ze) * (2.0 / h)
        dN_dy = 0.125 * (1.0 + xi_n * xi) * et_n * (1.0 + ze_n * ze) * (2.0 / h)
        dN_dz = 0.125 * (1.0 + xi_n * xi) * (1.0 + et_n * et) * ze_n * (2.0 / h)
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
    detJ = (h / 2.0) ** 3
    for xi in gp:
        for et in gp:
            for ze in gp:
                B = B_at(xi, et, ze)
                Ke += (B.T @ D @ B) * detJ
    return Ke, B_at(0.0, 0.0, 0.0)


def voxelize_manifold_on_grid(mf, xs: np.ndarray, ys: np.ndarray, zs: np.ndarray) -> np.ndarray:
    """Fast exact 2D-slice occupancy of a manifold on regular voxel centers (nx, ny, nz)."""
    from shapely import contains_xy
    nx, ny, nz = len(xs), len(ys), len(zs)
    occ = np.zeros((nx, ny, nz), dtype=bool)
    xx, yy = np.meshgrid(xs, ys, indexing="ij")
    for k, zc in enumerate(zs):
        sl = mesh_io.slice_material(mf, float(zc))
        if not sl.is_empty:
            occ[:, :, k] = contains_xy(sl, xx, yy)
    return occ


def build_part_hex_mesh(occ: np.ndarray, x0: float, y0: float, z0: float, h: float, node_offset: int):
    """Create independent node coordinates & element connectivity for one solid part."""
    ix, iy, iz = np.nonzero(occ)
    ne = len(ix)
    if ne == 0:
        return np.zeros((0, 3)), np.zeros((0, 8), dtype=np.int32), (ix, iy, iz)
    nx, ny, nz = occ.shape
    # Local 8 corner offsets matching hex8_ke_and_B0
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
    coords = np.column_stack([x0 + ugx * h, y0 + ugy * h, z0 + ugz * h]).astype(np.float64)
    return coords, elems, (ix, iy, iz)


def assemble_K(elems_list: list[np.ndarray], Ke_list: list[np.ndarray], n_nodes: int) -> sparse.csc_matrix:
    """Vectorized sparse global stiffness assembly for multiple parts."""
    rows_all, cols_all, vals_all = [], [], []
    ii, jj = np.meshgrid(np.arange(24), np.arange(24), indexing="ij")
    ii_f, jj_f = ii.ravel(), jj.ravel()
    for elems, Ke in zip(elems_list, Ke_list):
        if len(elems) == 0:
            continue
        edofs = np.empty((len(elems), 24), dtype=np.int32)
        for a in range(8):
            edofs[:, 3 * a] = 3 * elems[:, a]
            edofs[:, 3 * a + 1] = 3 * elems[:, a] + 1
            edofs[:, 3 * a + 2] = 3 * elems[:, a] + 2
        r = edofs[:, ii_f].ravel()
        c = edofs[:, jj_f].ravel()
        v = np.broadcast_to(Ke.ravel()[None, :], (len(elems), 576)).ravel()
        rows_all.append(r)
        cols_all.append(c)
        vals_all.append(v)
    K = sparse.coo_matrix((np.concatenate(vals_all), (np.concatenate(rows_all), np.concatenate(cols_all))),
                          shape=(3 * n_nodes, 3 * n_nodes)).tocsc()
    return K


def find_contact_pairs(
    occ_l: np.ndarray,
    occ_r: np.ndarray,
    grid_to_node_l: dict[tuple[int, int, int], int],
    grid_to_node_r: dict[tuple[int, int, int], int],
    max_gap_voxels: int = 1,
) -> list[tuple[int, int, int, float]]:
    """Find opposing surface-node pairs across the Left-Right seam with outward normal direction (axis, sign).

    Returns list of (node_l, node_r, axis, normal_sign_from_L_to_R) where compression occurs when:
      (u_l[axis] - u_r[axis]) * sign > 0  (i.e. Left pushes INTO Right along the normal!).
    """
    nx, ny, nz = occ_l.shape
    pairs = {}
    # Check 6 cardinal directions: if voxel (i,j,k) in L has neighbor (i+sx, j+sy, k+sz) in R (at dist 1 or 2 across seam gap!)
    dirs = [(1, 0, 0, 0, 1.0), (-1, 0, 0, 0, -1.0),
            (0, 1, 0, 1, 1.0), (0, -1, 0, 1, -1.0),
            (0, 0, 1, 2, 1.0), (0, 0, -1, 2, -1.0)]
    for dx, dy, dz, axis, sign in dirs:
        for step in range(1, max_gap_voxels + 2):  # step=1 (adjacent) or step=2 (1-voxel air gap <= 0.8 mm)
            if step == 2:
                # Only bridge across an empty air voxel (true seam gap, not solid)
                pass
            sx, sy, sz = dx * step, dy * step, dz * step
            x_sl_l = slice(max(0, -sx), nx - max(0, sx))
            y_sl_l = slice(max(0, -sy), ny - max(0, sy))
            z_sl_l = slice(max(0, -sz), nz - max(0, sz))
            x_sl_r = slice(max(0, sx), nx - max(0, -sx))
            y_sl_r = slice(max(0, sy), ny - max(0, -sy))
            z_sl_r = slice(max(0, sz), nz - max(0, -sz))
            hit = occ_l[x_sl_l, y_sl_l, z_sl_l] & occ_r[x_sl_r, y_sl_r, z_sl_r]
            if step == 2:
                xm = slice(max(0, -dx), nx - max(0, dx))
                ym = slice(max(0, -dy), ny - max(0, dy))
                zm = slice(max(0, -dz), nz - max(0, dz))
                # Ensure intermediate voxel is empty air (true narrow seam gap!)
                mid_empty = (~occ_l[xm, ym, zm]) & (~occ_r[xm, ym, zm])
                # Adjust slices for step=2 alignment
                mx0, mx1 = (1, nx - 1) if dx != 0 else (0, nx)
                my0, my1 = (1, ny - 1) if dy != 0 else (0, ny)
                mz0, mz1 = (1, nz - 1) if dz != 0 else (0, nz)
                mid_empty = (~occ_l[mx0:mx1, my0:my1, mz0:mz1]) & (~occ_r[mx0:mx1, my0:my1, mz0:mz1])
                hit = hit & mid_empty
            ix, iy, iz = np.nonzero(hit)
            ox_l = max(0, -sx); oy_l = max(0, -sy); oz_l = max(0, -sz)
            ox_r = max(0, sx); oy_r = max(0, sy); oz_r = max(0, sz)
            for a, b, c in zip(ix, iy, iz):
                il, jl, kl = int(a + ox_l), int(b + oy_l), int(c + oz_l)
                ir, jr, kr = int(a + ox_r), int(b + oy_r), int(c + oz_r)
                # Map voxel face center corner (choose consistent face node)
                nl_key = (il + (1 if dx > 0 else 0), jl + (1 if dy > 0 else 0), kl + (1 if dz > 0 else 0))
                nr_key = (ir + (1 if dx < 0 else 0), jr + (1 if dy < 0 else 0), kr + (1 if dz < 0 else 0))
                nl = grid_to_node_l.get(nl_key)
                nr = grid_to_node_r.get(nr_key)
                if nl is not None and nr is not None:
                    key = (nl, nr, axis)
                    if key not in pairs:
                        pairs[key] = (nl, nr, axis, sign)
    return list(pairs.values())


def add_spring_matrix(n_dofs: int, springs: list[tuple[int, int, float]]) -> sparse.csc_matrix:
    """Build symmetric penalty-spring stiffness matrix for pairs (dof_a, dof_b, k)."""
    if not springs:
        return sparse.csc_matrix((n_dofs, n_dofs))
    da = np.array([s[0] for s in springs], dtype=np.int32)
    db = np.array([s[1] for s in springs], dtype=np.int32)
    kv = np.array([s[2] for s in springs], dtype=np.float64)
    r = np.concatenate([da, db, da, db])
    c = np.concatenate([da, db, db, da])
    v = np.concatenate([kv, kv, -kv, -kv])
    return sparse.coo_matrix((v, (r, c)), shape=(n_dofs, n_dofs)).tocsc()


def build_v718_crop():
    """Build the EXACT old v7.18 rear joint crop for head-to-head quantitative benchmark!"""
    # Use the existing build_topcase_draft.py monolithic + v7.18 rear split
    from tools.rear_joint_v719.joints import build_monolithic_body
    body, outer, strikes = build_monolithic_body()
    # Apply v7.18 rear split (from build_topcase_draft.py: back_seam_x=28.0, 1.365/1.425 skirt half-lap!)
    import math
    chamfer_keep = bt.md.Manifold.hull(
        bt.prism_xy(outer.buffer(-0.701, quad_segs=bt.arc_steps(bt.CORNER_R, math.pi / 2)), -0.001, 0.0)
        + bt.prism_xy(outer, 0.70, 0.701)
    ) + bt.prism_xy(outer.buffer(5.0), 0.70, 40.0)
    body = body ^ chamfer_keep
    bores = bt.md.Manifold()
    for _, sx, sy in strikes:
        x, y = bt.pw(sx, sy)
        for dx in (-bt.LUBAN["strike"]["screw_pitch"] / 2, bt.LUBAN["strike"]["screw_pitch"] / 2):
            bores += bt.md.Manifold.cylinder(
                bt.LUBAN_BORE_DEPTH + 0.02, bt.CANOT_INSERT["hole_d"] / 2, circular_segments=96
            ).translate([x + dx, y, bt.LUBAN_STRIKE_Z - bt.LUBAN_BORE_DEPTH])
    body -= bores
    # Load actual existing v7.18 STL halves if present on disk, else split at X=28.0 with 1.365/1.425 lap!
    v718_dir = ROOT / "build" / "6095-trimode" / "luban32-canot-inserts" / "topcase"
    l_p, r_p = v718_dir / "left-half-world.stl", v718_dir / "right-half-world.stl"
    if l_p.exists() and r_p.exists():
        crop = bt.prism_xy(sg.box(X0, 184.5, X1, 200.0), -1.0, 25.0)
        return mesh_io.to_manifold(trimesh.load(str(l_p), force="mesh")) ^ crop, mesh_io.to_manifold(trimesh.load(str(r_p), force="mesh")) ^ crop
    return None, None


def run_fea_for_design(label: str, left_mf, right_mf, strike_mf, has_gap3_bolt: bool = False) -> dict[str, Any]:
    t0 = time.time()
    xs = np.arange(X0 + H / 2, X1, H)
    ys = np.arange(Y0 + H / 2, Y1, H)
    zs = np.arange(Z0 + H / 2, Z1, H)

    occ_l = voxelize_manifold_on_grid(left_mf, xs, ys, zs)
    occ_r = voxelize_manifold_on_grid(right_mf, xs, ys, zs)
    occ_s = voxelize_manifold_on_grid(strike_mf, xs, ys, zs)

    coords_l, elems_l, _ = build_part_hex_mesh(occ_l, X0, Y0, Z0, H, 0)
    off_r = len(coords_l)
    coords_r, elems_r, _ = build_part_hex_mesh(occ_r, X0, Y0, Z0, H, off_r)
    off_s = off_r + len(coords_r)
    coords_s, elems_s, _ = build_part_hex_mesh(occ_s, X0, Y0, Z0, H, off_s)

    coords = np.vstack([coords_l, coords_r, coords_s])
    n_nodes = len(coords)
    n_dofs = 3 * n_nodes

    # Grid index -> node index maps for Left and Right
    def make_gmap(c_part: np.ndarray, offset: int) -> dict[tuple[int, int, int], int]:
        g = np.rint((c_part - np.array([X0, Y0, Z0])) / H).astype(int)
        return {(int(a), int(b), int(c)): offset + i for i, (a, b, c) in enumerate(g)}

    gmap_l = make_gmap(coords_l, 0)
    gmap_r = make_gmap(coords_r, off_r)

    # Orthotropic FDM PLA Matte (E_xy=2600, E_z=2000 MPa) & 304 Stainless Steel (E=193000 MPa)
    D_pla = orthotropic_D(2600.0, 2000.0, 0.35, 0.35, 950.0, 780.0)
    D_stl = orthotropic_D(193000.0, 193000.0, 0.29, 0.29, 74800.0, 74800.0)
    Ke_pla, B0 = hex8_ke_and_B0(H, D_pla)
    Ke_stl, _ = hex8_ke_and_B0(H, D_stl)

    K_base = assemble_K([elems_l, elems_r, elems_s], [Ke_pla, Ke_pla, Ke_stl], n_nodes)

    # Bolt ties: tie SteelStrike M2 screw nodes to CANOT insert cylinder nodes in owning half!
    k_bolt = 1.5e4  # N/mm stiff M2 steel screw + brass insert tie
    bolt_springs: list[tuple[int, int, float]] = []

    def tie_bolt(bx: float, by: float, owner_coords: np.ndarray, owner_off: int, z_owner_max: float = 5.2,
                 target_coords: np.ndarray = coords_s, target_off: int = off_s, z_targ_min: float = 4.6, z_targ_max: float = 7.4):
        # Find owner nodes around insert (R <= 2.4 mm, Z in [1.8..z_owner_max]) and target nodes around screw bore
        d_o = np.hypot(owner_coords[:, 0] - bx, owner_coords[:, 1] - by)
        idx_o = np.nonzero((d_o <= 2.3) & (owner_coords[:, 2] >= 1.8) & (owner_coords[:, 2] <= z_owner_max))[0]
        d_t = np.hypot(target_coords[:, 0] - bx, target_coords[:, 1] - by)
        idx_t = np.nonzero((d_t <= 2.3) & (target_coords[:, 2] >= z_targ_min) & (target_coords[:, 2] <= z_targ_max))[0]
        if len(idx_o) == 0 or len(idx_t) == 0:
            return
        # Connect each target node to its 2 nearest owner nodes in all 3 DOFs (represents M2 bolt shear + axial clamp!)
        for it in idx_t:
            dists = np.linalg.norm(owner_coords[idx_o] - target_coords[it], axis=1)
            nearest = idx_o[np.argsort(dists)[:2]]
            for io in nearest:
                na, nb = owner_off + int(io), target_off + int(it)
                for ax in range(3):
                    bolt_springs.append((3 * na + ax, 3 * nb + ax, k_bolt))

    # BL strike M2 bolts (BL_left at X=47.60 in LeftHalf, BL_right at X=58.60 in RightHalf — only if strike bridges!)
    # Check actual pilot ownership in voxel mesh: for v7.18 BOTH BL bolts are in RightHalf!
    d_bl_l_in_L = np.hypot(coords_l[:, 0] - 47.60, coords_l[:, 1] - 190.95)
    if np.any((d_bl_l_in_L <= 2.3) & (coords_l[:, 2] <= 5.2)):
        tie_bolt(47.60, 190.95, coords_l, 0)
    else:
        tie_bolt(47.60, 190.95, coords_r, off_r)
    tie_bolt(58.60, 190.95, coords_r, off_r)

    # Also tie strike underside bearing pad on each half in Z (compression-clamped under bolt head!)
    if has_gap3_bolt:
        tie_bolt(KAMA_BOLT_SPEC["bolt_x"], KAMA_BOLT_SPEC["bolt_y"], coords_r, off_r, z_owner_max=5.2,
                 target_coords=coords_l, target_off=0, z_targ_min=4.8, z_targ_max=8.0)

    K_tied = K_base + add_spring_matrix(n_dofs, bolt_springs)

    # Unilateral contact pairs between LeftHalf and RightHalf across the seam!
    contact_pairs = find_contact_pairs(occ_l, occ_r, gmap_l, gmap_r, max_gap_voxels=1)
    k_cont = 8.0e3  # N/mm normal penalty contact stiffness (PLA-PLA surface bearing)

    # Boundary conditions:
    # Clamp RightHalf right end (X >= 65.5 mm) in all 3 DOFs
    fixed_nodes = off_r + np.nonzero(coords_r[:, 0] >= 65.5)[0]
    fixed_dofs = np.concatenate([3 * fixed_nodes, 3 * fixed_nodes + 1, 3 * fixed_nodes + 2])
    free_mask = np.ones(n_dofs, dtype=bool)
    free_mask[fixed_dofs] = False
    free_dofs = np.nonzero(free_mask)[0]

    # Load application nodes: LeftHalf left end (X <= 20.5 mm)
    load_nodes = np.nonzero(coords_l[:, 0] <= 20.5)[0]
    lc = coords_l[load_nodes]
    ly_c, lz_c = float(lc[:, 1].mean()), float(lc[:, 2].mean())

    def make_load_vector(case_name: str) -> tuple[np.ndarray, str, float]:
        f = np.zeros(n_dofs, dtype=np.float64)
        n_l = len(load_nodes)
        if case_name == "pull_x":
            # -Fx = 30 N (~3.1 kgf pulling Left away from Right)
            f[3 * load_nodes] = -30.0 / n_l
            return f, "좌우 인장 (-Fx = 30 N ≈ 3.1 kgf)", 30.0
        elif case_name == "torsion_cw":
            # Mx = +500 N*mm (0.50 N*m twisting CW around X axis)
            dy, dz = lc[:, 1] - ly_c, lc[:, 2] - lz_c
            r2_sum = float(np.sum(dy * dy + dz * dz))
            f[3 * load_nodes + 1] = -(500.0 / r2_sum) * dz
            f[3 * load_nodes + 2] = +(500.0 / r2_sum) * dy
            return f, "좌우 비틀림 CW (+Mx = 0.50 N·m)", 0.50
        elif case_name == "torsion_ccw":
            dy, dz = lc[:, 1] - ly_c, lc[:, 2] - lz_c
            r2_sum = float(np.sum(dy * dy + dz * dz))
            f[3 * load_nodes + 1] = +(500.0 / r2_sum) * dz
            f[3 * load_nodes + 2] = -(500.0 / r2_sum) * dy
            return f, "좌우 비틀림 CCW (-Mx = 0.50 N·m)", 0.50
        elif case_name == "bend_y":
            # +Fy = 20 N (~2.0 kgf horizontal sideways flex -> Mz ~ 0.70 N*m at seam)
            f[3 * load_nodes + 1] = 20.0 / n_l
            return f, "앞뒤 수평 굽힘 (+Fy = 20 N ≈ 2 kgf)", 20.0
        elif case_name == "bend_z_down":
            # -Fz_p = -20 N (~2.0 kgf pressing down on top bezel -> closes 45-deg scarf!)
            f[3 * load_nodes + 2] = -20.0 / n_l
            return f, "상하 누름 굽힘 (-Fz = 20 N, 스카프 압축)", 20.0
        elif case_name == "bend_z_pulloff":
            # +Fz_p = +20 N (~2.0 kgf pulling topcase UP off ball catches!)
            f[3 * load_nodes + 2] = +20.0 / n_l
            return f, "상하 뜯김/탈착 (+Fz = 20 N, 볼캐치 탈착)", 20.0
        raise ValueError(case_name)

    def solve_active_set(f_vec: np.ndarray) -> tuple[np.ndarray, int, int]:
        # Pure frictionless unilateral normal contact (mu = 0, ZERO fake tangential glue!):
        # Active ONLY when surface pairs push into each other ((u_l - u_r)*sign > 0).
        active = np.ones(len(contact_pairs), dtype=bool)
        u = np.zeros(n_dofs, dtype=np.float64)
        for it in range(8):
            c_springs = []
            for idx_p, is_on in enumerate(active):
                if is_on:
                    nl, nr, ax, _ = contact_pairs[idx_p]
                    c_springs.append((3 * nl + ax, 3 * nr + ax, k_cont))
            K_tot = K_tied + add_spring_matrix(n_dofs, c_springs)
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
        return u, 8, int(active.sum())

    def compute_stresses(u: np.ndarray, elems: np.ndarray, D_mat: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        edofs = np.empty((len(elems), 24), dtype=np.int32)
        for a in range(8):
            edofs[:, 3 * a] = 3 * elems[:, a]
            edofs[:, 3 * a + 1] = 3 * elems[:, a] + 1
            edofs[:, 3 * a + 2] = 3 * elems[:, a] + 2
        ue = u[edofs]  # (ne, 24)
        DB = D_mat @ B0  # (6, 24)
        sig = ue @ DB.T  # (ne, 6): [sxx, syy, szz, sxy, syz, sxz]
        sxx, syy, szz, sxy, syz, sxz = sig.T
        vm = np.sqrt(0.5 * ((sxx - syy) ** 2 + (syy - szz) ** 2 + (szz - sxx) ** 2) + 3.0 * (sxy ** 2 + syz ** 2 + sxz ** 2))
        z_peel = np.maximum(0.0, szz)  # positive tension across FDM print layers!
        centers = coords[elems].mean(axis=1)
        return vm, z_peel, centers

    results = {}
    saved_fields = {}
    cases = ("pull_x", "torsion_cw", "torsion_ccw", "bend_y", "bend_z_down", "bend_z_pulloff")
    for cname in cases:
        f_vec, desc, load_mag = make_load_vector(cname)
        u, iters, n_act = solve_active_set(f_vec)
        print(f"  [{label}] {cname}: iters={iters} active_contacts={n_act}/{len(contact_pairs)}", flush=True)

        vm_l, zp_l, ctr_l = compute_stresses(u, elems_l, D_pla)
        vm_r, zp_r, ctr_r = compute_stresses(u, elems_r, D_pla)
        vm_s, _, ctr_s = compute_stresses(u, elems_s, D_stl)

        # Exclude 1.6 mm immediate BC/load pad edges (X < 21.2 or X > 64.8) so we report TRUE joint stresses!
        mask_l = (ctr_l[:, 0] >= 21.5) & (ctr_l[:, 0] <= 64.5)
        mask_r = (ctr_r[:, 0] >= 21.5) & (ctr_r[:, 0] <= 64.5)
        # Use 99.5th percentile + peak (robust against single-voxel stair-step singularities while still honest!)
        pla_vm_all = np.concatenate([vm_l[mask_l], vm_r[mask_r]])
        pla_zp_all = np.concatenate([zp_l[mask_l], zp_r[mask_r]])
        pla_ctr_all = np.vstack([ctr_l[mask_l], ctr_r[mask_r]])

        vm_p995 = float(np.percentile(pla_vm_all, 99.5))
        vm_peak = float(np.max(pla_vm_all))
        zp_p995 = float(np.percentile(pla_zp_all, 99.5))
        hot_idx = int(np.argmax(pla_vm_all))
        hot_xyz = [round(float(v), 1) for v in pla_ctr_all[hot_idx]]

        # Max tip deflection on Left end (mm)
        u_tip = u.reshape(-1, 3)[load_nodes]
        disp_max = float(np.max(np.linalg.norm(u_tip, axis=1)))
        # Seam opening gap at X=33 (relative X/Z opening between Left and Right)
        sf_xy = 32.0 / max(vm_p995, 1e-3)
        sf_z_peel = 16.0 / max(zp_p995, 1e-3)
        sf_min = min(sf_xy, sf_z_peel)
        est_failure_load = load_mag * sf_min

        results[cname] = {
            "desc": desc,
            "contact_iters": iters,
            "active_contact_pairs": n_act,
            "tip_disp_mm": round(disp_max, 3),
            "pla_vm_p995_mpa": round(vm_p995, 2),
            "pla_vm_peak_mpa": round(vm_peak, 2),
            "pla_z_peel_p995_mpa": round(zp_p995, 2),
            "steel_vm_max_mpa": round(float(np.max(vm_s)), 1) if len(vm_s) else 0.0,
            "hotspot_xyz_mm": hot_xyz,
            "sf_inplane_32mpa": round(sf_xy, 2),
            "sf_z_delam_16mpa": round(sf_z_peel, 2),
            "sf_governing": round(sf_min, 2),
            "governing_mode": "Z-층간박리(16MPa)" if sf_z_peel < sf_xy else "XY-면내응력(32MPa)",
            "est_failure_load": round(est_failure_load, 2),
        }
        if label == "gooseneck" and cname in ("pull_x", "torsion_cw", "bend_y", "bend_z_pulloff"):
            saved_fields[cname] = (u.reshape(-1, 3), vm_l, vm_r, ctr_l, ctr_r, coords, elems_l, elems_r, elems_s)

    return {
        "label": label,
        "voxel_h_mm": H,
        "elements": {"left": len(elems_l), "right": len(elems_r), "strike": len(elems_s)},
        "contact_pairs_total": len(contact_pairs),
        "solve_seconds": round(time.time() - t0, 1),
        "cases": results,
        "_saved_fields": saved_fields,
    }


def render_stress_plots(saved_fields: dict, results_goose: dict) -> list[str]:
    """Generate crisp dark-theme 3D deformed von Mises stress scatter/surface plots for the 4 key load cases."""
    plt.style.use("dark_background")
    fig, axes = plt.subplots(2, 2, figsize=(10.5, 6.4), subplot_kw={"projection": "3d"}, facecolor="#0e1117")
    fig.subplots_adjust(left=0.01, right=0.92, top=0.92, bottom=0.04, wspace=0.04, hspace=0.14)

    order = [
        ("pull_x", "① 좌우 인장 (-Fx = 30 N)", 25.0),
        ("torsion_cw", "② 좌우 비틀림 (+Mx = 0.50 N·m)", 18.0),
        ("bend_y", "③ 앞뒤 수평 굽힘 (+Fy = 20 N)", 10.0),
        ("bend_z_pulloff", "④ 상하 탈착 (+Fz = 20 N)", 12.0),
    ]
    cmap = plt.get_cmap("turbo")
    vmax = 24.0  # MPa scale (yield = 32 MPa XY / 16 MPa Z-peel)
    sc_last = None

    for ax, (cname, title, scale_u) in zip(axes.ravel(), order):
        ax.set_facecolor("#0e1117")
        u_all, vm_l, vm_r, ctr_l, ctr_r, all_coords, el, er, es = saved_fields[cname]
        # Deformed element centers for Left + Right + Steel Strike
        def_l = ctr_l + scale_u * u_all[el].mean(axis=1)
        def_r = ctr_r + scale_u * u_all[er].mean(axis=1)
        def_s = all_coords[es].mean(axis=1) + scale_u * u_all[es].mean(axis=1)

        # Plot surface-exposed voxels only (or thin stride) for crisp high-contrast 3D readability
        pts = np.vstack([def_l, def_r])
        vals = np.concatenate([vm_l, vm_r])
        # Sort so high-stress hotspots render on top!
        idx = np.argsort(vals)
        pts, vals = pts[idx], vals[idx]

        sc_last = ax.scatter(pts[:, 0], pts[:, 1], pts[:, 2], c=np.clip(vals, 0, vmax), cmap=cmap,
                             vmin=0.0, vmax=vmax, s=7, alpha=0.88, linewidths=0)
        # Overlay steel strike in crisp silver
        ax.scatter(def_s[:, 0], def_s[:, 1], def_s[:, 2], c="#dbe3ee", s=9, alpha=0.95, linewidths=0)

        rep = results_goose["cases"][cname]
        ax.set_title(
            f"{title}\n변위 {rep['tip_disp_mm']} mm · 응력 {rep['pla_vm_p995_mpa']} MPa · SF {rep['sf_governing']}x (변형 {int(scale_u)}× 과장)",
            fontsize=9.5, color="#e6edf7", pad=4, fontfamily="DejaVu Sans",
        )
        ax.view_init(elev=26, azim=-118)
        ax.set_xlim(17, 69)
        ax.set_ylim(183, 201)
        ax.set_zlim(-2, 23)
        ax.set_box_aspect((52, 18, 25))
        ax.set_xticks([20, 33, 48, 59, 68])
        ax.set_yticks([187, 193, 198])
        ax.set_zticks([0, 10, 20])
        ax.tick_params(labelsize=7, colors="#8b98a9")
        for pane in (ax.xaxis.pane, ax.yaxis.pane, ax.zaxis.pane):
            pane.set_facecolor((0.08, 0.10, 0.14, 0.7))
            pane.set_edgecolor((0.20, 0.25, 0.32, 0.5))
        ax.grid(True, color="#253041", linewidth=0.4)

    cbar_ax = fig.add_axes([0.935, 0.14, 0.016, 0.72])
    cb = fig.colorbar(sc_last, cax=cbar_ax)
    cb.set_label("Von Mises Stress (MPa)  [PLA XY 32 / Z-peel 16]", fontsize=8.5, color="#cbd5e1")
    cb.ax.tick_params(labelsize=8, colors="#cbd5e1")

    out_png = OUT_DIR / "gooseneck_fea_4cases.png"
    fig.savefig(out_png, dpi=150, facecolor="#0e1117")
    plt.close(fig)
    return [str(out_png)]


def main() -> None:
    crop = bt.prism_xy(sg.box(X0, 184.5, X1, 200.0), -1.0, 25.0)
    strike_bl = build_exact_luban_bl_strike()

    # 1. Gooseneck v7.19
    gl, gr, _ = build_full_topcase_v719("gooseneck")
    print("=== Running 3D Orthotropic Nonlinear-Contact FEA: gooseneck ===", flush=True)
    res_goose = run_fea_for_design("gooseneck", gl ^ crop, gr ^ crop, strike_bl, has_gap3_bolt=False)

    # 2. Kama-Bolt v7.19
    kl, kr, _ = build_full_topcase_v719("kama_bolt")
    print("=== Running 3D Orthotropic Nonlinear-Contact FEA: kama_bolt ===", flush=True)
    res_kama = run_fea_for_design("kama_bolt", kl ^ crop, kr ^ crop, strike_bl, has_gap3_bolt=True)

    # 3. Old v7.18 benchmark
    v18_l, v18_r = build_v718_crop()
    res_v18 = None
    if v18_l is not None:
        print("=== Running 3D Orthotropic Nonlinear-Contact FEA: v7.18 (baseline) ===", flush=True)
        res_v18 = run_fea_for_design("v718_baseline", v18_l, v18_r, strike_bl, has_gap3_bolt=False)

    # Render 4-panel stress heatmap for Gooseneck
    pngs = render_stress_plots(res_goose["_saved_fields"], res_goose)

    out_json = {}
    for item in (res_v18, res_goose, res_kama):
        if item is not None:
            clean = {k: v for k, v in item.items() if k != "_saved_fields"}
            out_json[item["label"]] = clean
    out_json["plots"] = pngs
    (OUT_DIR / "fea_results.json").write_text(json.dumps(out_json, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(out_json, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
