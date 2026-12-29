"""CAD generator for Maru60 100% 3D-printer-only bottom case (`3pc-Core208-PrinterOnly`).

Architecture summary (zero extra hardware, zero glue, zero supports, 1-plate Bambu Lab X2D):
  - 3-piece symmetric transverse split at `X = +-104.0 mm`:
      * `core` (208.0 mm monolithic center) carries ALL 4 LUBAN 32 mm ball catches
        (`|X| <= 69.85 mm`), 100% of the spacebar span, and the optional 5th center bumpon
        with zero seam cuts in high-load zones.
      * `cheek-left` & `cheek-right` (42.2 mm each) complete the 292.4 mm width so all
        printed parts + locking keys fit on ONE Bambu Lab X2D 256x256 plate at 0-deg parity.
  - Unified single-axis vertical (`-Z'`) 100% printed dry joinery across each `X = +-104.0` seam:
      1. Twin ramped blind-underside sliding dovetails (`Y_w = 108.0` and `Y_w = 138.0`):
         46.4-deg self-supporting ramps above a 0.80 mm solid PEI floor -> straight hairline
         underside seam, zero overhangs, and positive compression stop under typing load.
      2. Front & rear rail vertical ramped alignment splines (`Y_w = 86.5` and `Y_w = 190.5`):
         self-supporting 47-deg vertical guides keeping both long rail walls flush in Y.
      3. Twin 1:14 (4.1-deg) tapered butterfly ("Chigiri") locking wedge keys (`Y_w = 167.0`,
         `X in [+-94.0..+-114.0]`, `Z' = 2.20..9.80 mm` above 2.20 mm solid PEI floor):
         drop vertically from the open cavity to pull Core and Cheeks tight along X, bridge
         rear bending/shear next to the rear bumpons, and self-lock in Z via Morse-angle friction.
         Printed flat on PEI so continuous extrusion paths span straight across `X = +-104.0`.
  - 5-foot 3M SJ5012 bumpon layout (all already-owned parts):
      * 4 stock corners (`X = +-130.0`, depth `1.50 mm`, 0.000 mm 7-foot coplanarity with v7.18 wrist rest).
      * Optional 5th center `3M SJ5012` pocket at `(X = 0.0, Y_w = 96.15)` collinear with the
        front bumpon row and wrist-rest center bumpon, recessed `1.62 mm` (`0.12 mm` touch-stop:
        zero 4-foot rock at rest, engages immediately under typing to cut span 260 -> 130 mm).
  - 47-degree self-supporting chamfered lower skirt below `TRAY_BOTTOM_ZP = 20.01` -> `0.0 g` support.
  - ~1 h / 20 g X2D fit-test coupon extracting a real `X = +104.0` seam slice (`CoreStub` +
    `CheekStub` with full-size `Y_w = 138.0` ramped dovetail + `Y_w = 167.0` tapered Chigiri
    pocket) plus all 3 labeled key tolerance grades (`-` loose, `0` nominal, `+` tight).
"""
from __future__ import annotations

import html
import math
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import manifold3d as md
import numpy as np
import shapely.geometry as sg
from shapely.geometry.polygon import orient
import trimesh

import build_bottomcase_draft as bc
import build_topcase_draft as top
import rule60_spec as spec

BOARD = "6095-trimode"

# Exact v7.18 wrist-rest bumpon pocket spec (1.50 mm depth -> 2.00 mm SJ5012 protrusion)
BUMPON_R = top.POCKET_D / 2.0          # 6.80 mm
BUMPON_D = top.POCKET_DEPTH            # 1.50 mm
BUMPON_CENTER_TOUCHSTOP_MM = 0.12      # +0.12 mm recessed touch-stop -> 1.62 mm total pocket depth
BUMPON_CENTER_D = round(BUMPON_D + BUMPON_CENTER_TOUCHSTOP_MM, 3)  # 1.62 mm

# Symmetric 3-piece split planes (208.0 mm monolithic core + 2x 42.2 mm cheeks)
SEAM_X_ABS = 104.0

# 47-degree self-supporting chamfered lower skirt parameters (0.0 g support on X2D)
SKIRT_CHAMFER_DEG = 47.0
SKIRT_BED_X_HALF = 141.70
SKIRT_BED_Y_REAR_PRINT = -184.60

# Twin floor ramped blind-underside sliding dovetails (core = male tongue, cheeks = female sockets)
DOVETAIL_Z_STOP = 0.80         # Solid unbroken cheek PEI floor under socket (straight bottom seam)
DOVETAIL_Z_CLEAR = 0.08        # Dry-fit vertical ramp clearance (tight, zero glue gap)
DOVETAIL_Z_TONGUE = round(DOVETAIL_Z_STOP + DOVETAIL_Z_CLEAR, 3)  # 0.88 mm
DOVETAIL_RAMP_SLOPE = 1.05     # 46.4 deg above horizontal -> 100% self-supporting
DOVETAIL_XY_CLEAR = 0.14       # Hand-push snug dry XY clearance per wall (Chigiri wedge locks X)

FLOOR_DOVETAILS: tuple[dict[str, float], ...] = (
    {
        "name": "front-dovetail",
        "yw": 108.0,
        "neck_half": 4.00,
        "head_half": 5.40,
        "proj": 3.00,
        "land": 0.64,
    },
    {
        "name": "mid-dovetail",
        "yw": 138.0,
        "neck_half": 4.40,
        "head_half": 6.50,
        "proj": 4.50,
        "land": 0.80,
    },
)

# Front & rear rail vertical ramped alignment splines (same -Z' drop axis as floor dovetails)
RAIL_SPLINES: tuple[dict[str, float], ...] = (
    {
        "name": "front-rail-spline",
        "yp_min": -89.40,
        "yp_max": -86.60,
        "z_ramp_start": 1.60,
        "z_top": 25.00,
        "proj": 2.40,
        "xy_clear": 0.14,
        "z_clear": 0.12,
        "ramp_slope": 1.08,  # 47.2 deg -> self-supporting
    },
    {
        "name": "rear-rail-spline",
        "yp_min": -192.80,
        "yp_max": -189.60,
        "z_ramp_start": 11.60,
        "z_top": 25.00,
        "proj": 2.40,
        "xy_clear": 0.14,
        "z_clear": 0.12,
        "ramp_slope": 1.08,  # 47.2 deg -> self-supporting
    },
)

# 1:14 (4.09 deg) tapered 45-deg stepped butterfly ("Chigiri") locking wedge key @ Y_w = 167.0
CHIGIRI_SPEC: dict[str, float] = {
    "yw": 167.0,
    "half_len": 10.00,        # X spans [seam-10.0 .. seam+10.0] = 20.0 mm (clears USB >= 2.75 mm, bumpon >= 9.2 mm)
    "waist_half": 3.00,       # 6.00 mm solid waist spanning X = +-104.0
    "waist_half_len": 3.20,   # Flat neck across |u| <= 3.20 mm, then crisp 45-deg locking shoulders!
    "end_half": 6.20,         # 12.40 mm flared wings -> 45-deg butterfly shoulders (3x tighter X-lock!)
    "corner_r": 1.00,         # Rounded corners eliminate slicer bulge & stress risers
    "taper_ratio": 14.0,      # 1:14 (4.09 deg) self-locking Morse taper (tan 4.09 = 0.071 << mu_PLA ~0.25)
    "pocket_floor_z": 2.20,   # 2.20 mm unbroken solid PEI desk floor below pocket (zero underside holes)
    "key_seated_z0": 3.00,    # 0.80 mm downward stroke reserve before bottoming
    "key_height": 6.80,       # Nominal seated top Z' = 9.80 mm (0.55+ mm below cavity floor, 1.84+ mm below PCB+0.8)
    "chamfer_bot": 0.48,      # 3-layer 45 deg bottom lead-in & anti-elephant-foot chamfer
    "mark_depth": 0.48,       # 3-layer crisp debossed size symbol on top face
}

# Three key clearance grades (per-wall XY clearance relative to pocket at seated Z')
KEY_GRADES: dict[str, dict[str, Any]] = {
    "loose": {"symbol": "-", "clear_mm": 0.18, "label": "Loose (- / 0.18 mm)"},
    "nom":   {"symbol": "0", "clear_mm": 0.12, "label": "Nominal (0 / 0.12 mm)"},
    "tight": {"symbol": "+", "clear_mm": 0.06, "label": "Tight (+ / 0.06 mm)"},
}

# Fit-test coupon crop around X = +104.0 seam (real mid dovetail + real Chigiri pocket!)
COUPON_BOUNDS_WORLD: dict[str, float] = {
    "x_min": 86.0,
    "x_max": 122.0,
    "yw_min": 128.0,
    "yw_max": 177.0,
}


@dataclass
class PrinterOnlyBuildResult:
    parts: dict[str, md.Manifold]
    keys_seated: dict[str, md.Manifold]
    key_variants_local: dict[str, md.Manifold]
    metadata: dict[str, Any]


@dataclass
class CouponBuildResult:
    parts: dict[str, md.Manifold]
    keys_local: dict[str, md.Manifold]
    metadata: dict[str, Any]


def _box(x0: float, y0: float, x1: float, y1: float, z0: float, z1: float) -> md.Manifold:
    return md.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def _ccw_cs(pts: list[list[float]] | np.ndarray) -> md.CrossSection:
    poly = orient(sg.Polygon(pts), sign=1.0)
    coords = [[float(x), float(y)] for x, y in list(poly.exterior.coords)[:-1]]
    return md.CrossSection([coords])


def front_bumpon_yw() -> float:
    """Exact world-Y coordinate of the stock v7.18 front corner bumpon row."""
    ys = sorted(by for _, by in bc.bumpon_centres_world() if by < 130.0)
    assert len(ys) == 2 and abs(ys[0] - ys[1]) < 1e-6, ys
    return float(ys[0])


def all_bumpon_centres_world() -> list[tuple[float, float, float]]:
    """Return all 5 bumpon pockets: (world_x, world_y, pocket_depth_mm)."""
    out = [(float(bx), float(by), float(BUMPON_D)) for bx, by in bc.bumpon_centres_world()]
    out.append((0.0, front_bumpon_yw(), float(BUMPON_CENTER_D)))
    return out


def make_world_vertical_vgroove(
    x_seam: float,
    y_face: float,
    inward_sign: float,
    half_w: float,
    z0: float,
    z1: float,
) -> md.Manifold:
    """Create a 45-degree vertical V-groove shadow reveal on front/rear exterior wall."""
    s = inward_sign
    pts = [
        [x_seam, y_face - s * (half_w + 0.5)],
        [x_seam + half_w + 0.5, y_face - s * 0.5],
        [x_seam + half_w, y_face],
        [x_seam, y_face + s * half_w],
        [x_seam - half_w, y_face],
        [x_seam - half_w - 0.5, y_face - s * 0.5],
    ]
    return md.Manifold.extrude(_ccw_cs(pts), z1 - z0).translate([0.0, 0.0, z0])


def build_hardened_unsplit_body(*, board: str = BOARD, add_ccs_stops: bool = True) -> md.Manifold:
    """Build v7.18-compatible unsplit bottom body with volcano-relieved LUBAN CANOT bores + CCS stops."""
    catch_floor = top.LUBAN_CATCH_Z  # 16.00
    rim = bc.plate_box(*bc.RIM_P, r=bc.RIM_CORNER_R)
    tray = bc.prism(rim, bc.Z_RIM_TOP, bc.desk_zp(bc.Y_FRONT) + 1.0).trim_by_plane(*bc.tray_bottom_plane())
    base_w = bc.base_body().trim_by_plane([0.0, bc.SIN, -bc.COS], -bc.DESK_A * bc.COS)
    body = tray + base_w

    cuts = [
        bc.prism(
            bc.plate_box(bc.RIM_P[0] - 1.0, bc.LEDGE_FRONT_P, bc.RIM_P[2] + 1.0, bc.LEDGE_BACK_P),
            bc.Z_RIM_TOP - 1.0,
            bc.FLOOR_ZP,
        )
    ]
    cap_cuts = [
        bc.prism(bc.plate_to_world(p), bc.Z_RIM_TOP - 1.0, bc.CAP_SEAT_ZP)
        for p in bc.cap_recesses_p()
    ]

    # 4x LUBAN 32 mm catch pockets + 8x CANOT M2 OD3.5xL3 bores with volcano flash relief + sealed sump
    for site in bc.catch_sites_p(luban=True):
        cuts.append(bc.prism(bc.plate_box(*site["notch_p"]), bc.Z_RIM_TOP - 1.0, catch_floor))
        for xp, yp in site["screws_p"]:
            xw, yw = bc.pw(xp, yp)
            d = top.CANOT_INSERT["hole_d"]  # 3.20 mm
            depth = 3.15                    # Z_p = 16.00..19.15
            cuts.append(md.Manifold.cylinder(0.24 + 0.4, 2.30, 2.30, 64).translate([xw, yw, catch_floor - 0.4]))
            cuts.append(md.Manifold.cylinder(depth + 0.5, d / 2, d / 2, 64).translate([xw, yw, catch_floor - 0.5]))
            cuts.append(md.Manifold.cylinder(0.35, d / 2, 1.00, 48).translate([xw, yw, catch_floor + depth - 0.20]))
            cuts.append(md.Manifold.cylinder(0.35, 1.00, 1.00, 48).translate([xw, yw, catch_floor + depth + 0.05]))

    # Exact v7.18 6095-trimode USB-C slot, pocket, rail notch, and flush arch bridge
    usb_x, usb_w = top.usb_notch_print(board)
    usb_y0, usb_y1 = bc.pw(0.0, bc.LEDGE_BACK_P - 1.0)[1], bc.pw(0.0, bc.RIM_P[3] + 1.0)[1]
    usb_open_y = usb_y0 + 1.0
    px0, px1 = usb_x - bc.USB_PORT_POCKET_W / 2, usb_x + bc.USB_PORT_POCKET_W / 2
    py0 = usb_open_y + bc.USB_RAIL_NOTCH_D - bc.USB_PORT_POCKET_L
    inner_relief = (
        sg.box(px0, py0, px1, usb_open_y)
        .buffer(-bc.USB_PORT_POCKET_R)
        .buffer(bc.USB_PORT_POCKET_R, quad_segs=16)
        .union(sg.box(px0, py0 + bc.USB_PORT_POCKET_R, px1, usb_open_y))
    )
    cuts.append(bc.prism(inner_relief, bc.FLOOR_ZP - 0.01, bc.FLOOR_ZP + bc.USB_PORT_POCKET_DEPTH))
    tool_y = usb_open_y + bc.USB_RAIL_NOTCH_D - bc.USB_PORT_POCKET_R
    rail_notch = sg.LineString(
        [(px0 + bc.USB_PORT_POCKET_R, tool_y), (px1 - bc.USB_PORT_POCKET_R, tool_y)]
    ).buffer(bc.USB_PORT_POCKET_R, quad_segs=16)
    cuts.append(bc.prism(rail_notch, bc.USB_BRIDGE_BOTTOM_ZP, bc.USB_TUNNEL_FLOOR_ZP))
    cuts.append(
        bc.prism(
            sg.box(usb_x - usb_w / 2, usb_open_y - 0.1, usb_x + usb_w / 2, usb_y1),
            bc.Z_RIM_TOP - 1.0,
            bc.USB_TUNNEL_FLOOR_ZP,
        )
    )
    cuts.append(
        top.prism_xz(
            top.usb_lip_round_xz(usb_x, usb_w, bc.TRAY_BOTTOM_ZP + 1.0),
            bc.Y_BACK - bc.BACK_LEDGE_W + 0.3,
            usb_y1,
        )
    )
    arch_box = sg.box(usb_x - usb_w / 2, bc.USB_BRIDGE_BOTTOM_ZP, usb_x + usb_w / 2, bc.USB_TUNNEL_FLOOR_ZP)
    arch_opening = (
        arch_box.buffer(-top.USB_END_R)
        .buffer(top.USB_END_R, quad_segs=12)
        .union(
            sg.box(
                usb_x - usb_w / 2,
                bc.USB_BRIDGE_BOTTOM_ZP + top.USB_END_R,
                usb_x + usb_w / 2,
                bc.USB_TUNNEL_FLOOR_ZP,
            )
        )
        .simplify(1e-4)
    )
    bridge = bc.prism(
        sg.box(usb_x - usb_w / 2 - 0.8, usb_open_y, usb_x + usb_w / 2 + 0.8, bc.Y_BACK),
        bc.Z_RIM_TOP,
        bc.USB_BRIDGE_BOTTOM_ZP + top.USB_END_R + 0.1,
    )
    bridge -= top.prism_xz(arch_opening, usb_open_y - 0.1, bc.Y_BACK + 0.1)
    bridge -= bc.prism(rail_notch, bc.USB_BRIDGE_BOTTOM_ZP, bc.USB_BRIDGE_BOTTOM_ZP + top.USB_END_R + 0.2)

    body = body - md.Manifold.batch_boolean(cuts, md.OpType.Add)
    body += bridge
    body = body - md.Manifold.batch_boolean(cap_cuts, md.OpType.Add)

    if add_ccs_stops:
        ccs_adds = []
        for tabs, y_mid in ((top.FRONT_TABS_P, top.WING_MID_Y_P[0]), (top.BACK_TABS_P, top.WING_MID_Y_P[1])):
            for xl, xr in tabs:
                for xp in (xl - bc.CAP_REACH + 0.70, xr + bc.CAP_REACH - 0.70):
                    xw, yw = bc.pw(xp, y_mid)
                    ccs_adds.append(md.Manifold.cylinder(0.45, 0.55, 0.55, 24).translate([xw, yw, bc.CAP_SEAT_ZP - 0.40]))
        caps_plan = [orient(sg.Polygon([top.pw(x, y) for x, y in pts])).buffer(0.15) for pts in spec.gasket_outlines_plate()]
        caps_keepout = md.Manifold.batch_boolean(
            [bc.prism(p, bc.Z_RIM_TOP, bc.CAP_SEAT_ZP + 0.5) for p in caps_plan],
            md.OpType.Add,
        )
        ccs_clean = md.Manifold.batch_boolean(ccs_adds, md.OpType.Add) - caps_keepout
        if ccs_clean.volume() > 0.1:
            body += ccs_clean

    return body


def build_47deg_chamfered_skirt(body_w: md.Manifold) -> md.Manifold:
    """Replace sharp 90-deg lower overhang ledges below `TRAY_BOTTOM_ZP = 20.01` with 47-deg self-supporting chamfers."""
    rail_poly_w = orient(bc.plate_box(*bc.RIM_P, r=bc.RIM_CORNER_R).buffer(-0.02, quad_segs=24))
    sub_skirt_w = bc.prism(rail_poly_w, bc.TRAY_BOTTOM_ZP - 0.05, bc.desk_zp(bc.Y_BACK) + 3.0)
    sub_skirt_p = sub_skirt_w.transform(bc.TO_PRINT).trim_by_plane([0.0, 0.0, 1.0], 0.0)

    ang = math.radians(SKIRT_CHAMFER_DEG)
    ca, sa = math.cos(ang), math.sin(ang)

    sub_skirt_p = sub_skirt_p.trim_by_plane([-sa, 0.0, ca], -sa * SKIRT_BED_X_HALF)
    sub_skirt_p = sub_skirt_p.trim_by_plane([+sa, 0.0, ca], -sa * SKIRT_BED_X_HALF)
    sub_skirt_p = sub_skirt_p.trim_by_plane([0.0, +sa, ca], sa * SKIRT_BED_Y_REAR_PRINT)

    d2 = math.sqrt(0.5)
    c_off_r = (-sa * d2) * (+140.5) + (sa * d2) * (-183.4)
    c_off_l = (+sa * d2) * (-140.5) + (sa * d2) * (-183.4)
    sub_skirt_p = sub_skirt_p.trim_by_plane([-sa * d2, +sa * d2, ca], c_off_r)
    sub_skirt_p = sub_skirt_p.trim_by_plane([+sa * d2, +sa * d2, ca], c_off_l)

    sub_skirt_w_clean = sub_skirt_p.transform(bc.FROM_PRINT).trim_by_plane([0.0, 0.0, 1.0], bc.TRAY_BOTTOM_ZP - 0.05)
    return (
        (body_w + sub_skirt_w_clean)
        .transform(bc.TO_PRINT)
        .trim_by_plane([0.0, 0.0, 1.0], 0.001)
        .transform(bc.FROM_PRINT)
    )


def _chigiri_base_poly() -> sg.Polygon:
    """Canonical 2D 45-deg stepped butterfly ("Chigiri") outline centered at (0, 0) with print-friendly fillets."""
    L = CHIGIRI_SPEC["half_len"]
    wl = CHIGIRI_SPEC["waist_half_len"]
    ww = CHIGIRI_SPEC["waist_half"]
    we = CHIGIRI_SPEC["end_half"]
    fl = wl + (we - ww)  # exact 45-deg shoulder transition (3.20 + 3.20 = 6.40 mm)
    r = CHIGIRI_SPEC["corner_r"]
    raw = sg.Polygon([
        (-L, -we),
        (-fl, -we),
        (-wl, -ww),
        (+wl, -ww),
        (+fl, -we),
        (+L, -we),
        (+L, +we),
        (+fl, +we),
        (+wl, +ww),
        (-wl, +ww),
        (-fl, +we),
        (-L, +we),
    ])
    smooth = raw.buffer(-r, join_style=2).buffer(r, quad_segs=12)
    smooth = smooth.buffer(+r * 0.60, join_style=2).buffer(-r * 0.60, quad_segs=12)
    assert smooth.geom_type == "Polygon" and not smooth.interiors
    return orient(smooth, sign=1.0)


def _sample_ring(poly: sg.Polygon, n_pts: int = 128) -> np.ndarray:
    """Sample a closed CCW polygon boundary at uniform arc-length fractions starting from (+L, 0)."""
    ring = orient(poly, sign=1.0).exterior
    coords = np.asarray(ring.coords[:-1], dtype=np.float64)
    # Rotate starting vertex to closest point to (+max_x, 0) for consistent vertex-to-vertex lofting
    angles = np.arctan2(coords[:, 1], coords[:, 0])
    start_idx = int(np.argmin(np.abs(angles)))
    ordered = np.vstack([coords[start_idx:], coords[:start_idx], coords[start_idx : start_idx + 1]])
    ls = sg.LineString(ordered)
    total_len = ls.length
    pts = np.array([ls.interpolate(i / n_pts * total_len).coords[0] for i in range(n_pts)], dtype=np.float64)
    return pts


def _loft_offset_poly(
    base_poly: sg.Polygon,
    sections: list[tuple[float, float]],
    n_pts: int = 128,
) -> md.Manifold:
    """Build an exact watertight ruled-surface loft from `(z, radial_offset)` pairs of `base_poly`."""
    rings_2d = []
    zs = []
    for z_val, offset in sections:
        p = base_poly.buffer(offset, quad_segs=12) if abs(offset) > 1e-9 else base_poly
        assert p.geom_type == "Polygon" and not p.interiors, (z_val, offset, p.geom_type)
        rings_2d.append(_sample_ring(p, n_pts))
        zs.append(float(z_val))

    n_sec = len(sections)
    verts_list: list[np.ndarray] = []
    for k in range(n_sec):
        r2 = rings_2d[k]
        zcol = np.full((n_pts, 1), zs[k], dtype=np.float64)
        verts_list.append(np.hstack([r2, zcol]))
    # Bottom and top centroid vertices for clean fan caps (base_poly is star-shaped around (0, 0)!)
    bot_center_idx = n_sec * n_pts
    top_center_idx = bot_center_idx + 1
    verts_list.append(np.array([[0.0, 0.0, zs[0]], [0.0, 0.0, zs[-1]]], dtype=np.float64))
    verts = np.vstack(verts_list)

    faces: list[list[int]] = []
    # Side quads between consecutive sections (CCW outward)
    for k in range(n_sec - 1):
        b0 = k * n_pts
        b1 = (k + 1) * n_pts
        for i in range(n_pts):
            j = (i + 1) % n_pts
            faces.append([b0 + i, b0 + j, b1 + j])
            faces.append([b0 + i, b1 + j, b1 + i])
    # Bottom cap (normal -Z)
    for i in range(n_pts):
        j = (i + 1) % n_pts
        faces.append([bot_center_idx, j, i])
    # Top cap (normal +Z)
    top_base = (n_sec - 1) * n_pts
    for i in range(n_pts):
        j = (i + 1) % n_pts
        faces.append([top_center_idx, top_base + i, top_base + j])

    tm = trimesh.Trimesh(vertices=verts, faces=np.asarray(faces, dtype=np.int32), process=False)
    tm.fix_normals()
    assert tm.is_watertight and tm.volume > 0.0, (tm.is_watertight, tm.volume)
    mesh = md.Mesh64(
        vert_properties=np.asarray(tm.vertices, dtype=np.float64),
        tri_verts=np.asarray(tm.faces, dtype=np.uint32),
    )
    mf = md.Manifold(mesh)
    assert mf.volume() > 0.0
    return mf


def _debossed_grade_mark(symbol: str, z_top: float, depth: float) -> md.Manifold:
    """Create crisp 3-layer debossed symbol (`-`, `0`, `+`) centered on top face of a Chigiri key."""
    z0 = z_top - depth
    h = depth + 0.30
    if symbol == "-":
        return _box(-2.0, -0.45, +2.0, +0.45, z0, z0 + h)
    if symbol == "+":
        return _box(-2.0, -0.42, +2.0, +0.42, z0, z0 + h) + _box(-0.42, -2.0, +0.42, +2.0, z0, z0 + h)
    if symbol == "0":
        outer = md.Manifold.cylinder(h, 1.95, 1.95, 36).translate([0.0, 0.0, z0])
        inner = md.Manifold.cylinder(h + 0.4, 1.05, 1.05, 36).translate([0.0, 0.0, z0 - 0.2])
        return outer - inner
    raise ValueError(f"Unknown key grade symbol: {symbol}")


def make_chigiri_pocket_print(seam_x: float) -> md.Manifold:
    """Tapered 1:14 open-top Chigiri butterfly pocket in print frame centered at `(seam_x, print_y(167.0))`."""
    base_poly = _chigiri_base_poly()
    z_floor = CHIGIRI_SPEC["pocket_floor_z"]
    z_ref = CHIGIRI_SPEC["key_seated_z0"]
    h_key = CHIGIRI_SPEC["key_height"]
    c_bot = CHIGIRI_SPEC["chamfer_bot"]
    taper = CHIGIRI_SPEC["taper_ratio"]
    z_knots = [z_floor, z_ref, z_ref + c_bot, z_ref + h_key * 0.5, z_ref + h_key, z_ref + h_key + 3.0, 18.0]
    sections = [(z, (z - z_ref) / taper) for z in z_knots]
    pocket = _loft_offset_poly(base_poly, sections, n_pts=160)
    yp_c = bc.print_y(CHIGIRI_SPEC["yw"])
    return pocket.translate([seam_x, yp_c, 0.0])


def make_chigiri_key_local(grade: str) -> md.Manifold:
    """Build one tapered Chigiri butterfly locking key in its print frame (`Z in [0, key_height]`).

    Includes:
      - 0.48 mm x 45-deg bottom lead-in / anti-elephant-foot chamfer for effortless insertion
      - Exact 1:14 self-locking vertical taper matching `make_chigiri_pocket_print` minus per-wall clearance
      - Small 1.8 mm end pry-bevel + debossed grade symbol (`-`, `0`, `+`) on the top face
    """
    spec_g = KEY_GRADES[grade]
    clear = float(spec_g["clear_mm"])
    h_key = CHIGIRI_SPEC["key_height"]
    taper = CHIGIRI_SPEC["taper_ratio"]
    c_bot = CHIGIRI_SPEC["chamfer_bot"]

    base_poly = _chigiri_base_poly()
    sections = [
        (0.0, -clear - c_bot),
        (c_bot, (c_bot / taper) - clear),
        (h_key * 0.5, (h_key * 0.5 / taper) - clear),
        (h_key, (h_key / taper) - clear),
    ]
    key = _loft_offset_poly(base_poly, sections, n_pts=160)

    # Subtle top-face debossed grade mark (`-`, `0`, `+`) + shallow thumb-pry bevel at +X end
    mark = _debossed_grade_mark(spec_g["symbol"], h_key, CHIGIRI_SPEC["mark_depth"])
    pry_notch = (
        md.Manifold.cube([2.2, 3.6, 2.2])
        .rotate([0.0, 45.0, 0.0])
        .translate([CHIGIRI_SPEC["half_len"] - 0.75, -1.8, h_key - 0.85])
    )
    return key - mark - pry_notch


def _ramped_dovetail_pair_print(
    seam_x: float,
    outward_sign: float,
    dt: dict[str, float],
) -> tuple[md.Manifold, md.Manifold]:
    """Build male tongue (added to core) and female socket cut (subtracted from cheek) in print frame.

    `outward_sign = +1.0` for +104 (tongue projects into +X cheek-left);
    `outward_sign = -1.0` for -104 (tongue projects into -X cheek-right).
    """
    nh = dt["neck_half"]
    hh = dt["head_half"]
    proj = dt["proj"]
    land = dt["land"]
    yc = bc.print_y(dt["yw"])
    s = outward_sign

    # 2D dovetail tongue in print XY (starts slightly inside core u=-0.6 for clean boolean union)
    t_poly = orient(
        sg.Polygon([
            (seam_x - s * 0.6, yc - nh),
            (seam_x, yc - nh),
            (seam_x + s * proj, yc - hh),
            (seam_x + s * proj, yc + hh),
            (seam_x, yc + nh),
            (seam_x - s * 0.6, yc + nh),
        ]),
        sign=1.0,
    )
    # 2D socket expanded outward by DOVETAIL_XY_CLEAR (and slightly behind seam_x for clean cut)
    c = DOVETAIL_XY_CLEAR
    s_poly = orient(
        sg.Polygon([
            (seam_x - s * 0.6, yc - (nh + c)),
            (seam_x, yc - (nh + c)),
            (seam_x + s * (proj + c), yc - (hh + c)),
            (seam_x + s * (proj + c), yc + (hh + c)),
            (seam_x, yc + (nh + c)),
            (seam_x - s * 0.6, yc + (nh + c)),
        ]),
        sign=1.0,
    )

    # Vertical prism extruded above floor; then trim undersides along self-supporting 46.4-deg ramps
    tongue_raw = bc.prism(t_poly, DOVETAIL_Z_TONGUE, 22.0)
    socket_raw = bc.prism(s_poly, DOVETAIL_Z_STOP, 22.0)

    # Under-tongue ramp plane: keep Z' >= Z_TONGUE + SLOPE * (u - land), where u = s * (x - seam_x)
    # => (-s * SLOPE) * x + 1.0 * z >= Z_TONGUE - SLOPE * (land + s * seam_x)
    slope = DOVETAIL_RAMP_SLOPE
    n_len = math.hypot(slope, 1.0)
    nx_t = (-s * slope) / n_len
    nz_t = 1.0 / n_len
    off_t = (DOVETAIL_Z_TONGUE - slope * (land + s * seam_x)) / n_len
    tongue = tongue_raw.trim_by_plane([nx_t, 0.0, nz_t], off_t)

    # Socket floor ramp sits lower by DOVETAIL_Z_CLEAR -> keeps 0.80 mm blind PEI underside + 0.08 mm ramp gap
    off_s = (DOVETAIL_Z_STOP - slope * (land + s * seam_x)) / n_len
    socket = socket_raw.trim_by_plane([nx_t, 0.0, nz_t], off_s)
    return tongue, socket


def _rail_vertical_spline_pair_print(
    seam_x: float,
    outward_sign: float,
    sp: dict[str, float],
) -> tuple[md.Manifold, md.Manifold]:
    """Build self-supporting 47-deg ramped vertical rail alignment spline (core male -> cheek female)."""
    s = outward_sign
    yp0, yp1 = sp["yp_min"], sp["yp_max"]
    z_start = sp["z_ramp_start"]
    z_top = sp["z_top"]
    proj = sp["proj"]
    c_xy = sp["xy_clear"]
    c_z = sp["z_clear"]
    slope = sp["ramp_slope"]

    # Slightly trapezoidal tip (0.35 mm narrower at tip) for smooth self-centering vertical drop-in
    t_poly = orient(
        sg.Polygon([
            (seam_x - s * 0.6, yp0),
            (seam_x, yp0),
            (seam_x + s * proj, yp0 + 0.35),
            (seam_x + s * proj, yp1 - 0.35),
            (seam_x, yp1),
            (seam_x - s * 0.6, yp1),
        ]),
        sign=1.0,
    )
    s_poly = orient(
        sg.Polygon([
            (seam_x - s * 0.6, yp0 - c_xy),
            (seam_x, yp0 - c_xy),
            (seam_x + s * (proj + c_xy), yp0 + 0.35 - c_xy),
            (seam_x + s * (proj + c_xy), yp1 - 0.35 + c_xy),
            (seam_x, yp1 + c_xy),
            (seam_x - s * 0.6, yp1 + c_xy),
        ]),
        sign=1.0,
    )

    # Open top so core drops vertically (-Z') straight down into cheek with 0.000 mm^3 collision!
    tongue_raw = bc.prism(t_poly, z_start, z_top)
    socket_raw = bc.prism(s_poly, z_start - c_z, z_top + 2.0)

    n_len = math.hypot(slope, 1.0)
    nx = (-s * slope) / n_len
    nz = 1.0 / n_len
    off_t = (z_start - slope * (s * seam_x)) / n_len
    off_s = ((z_start - c_z) - slope * (s * seam_x)) / n_len
    return (
        tongue_raw.trim_by_plane([nx, 0.0, nz], off_t),
        socket_raw.trim_by_plane([nx, 0.0, nz], off_s),
    )


def build_printer_only_bottomcase(
    *,
    board: str = BOARD,
    default_key_grade: str = "nom",
) -> PrinterOnlyBuildResult:
    """Build complete `3pc-Core208-PrinterOnly` bottom case & locking keys in world coordinates."""
    assert default_key_grade in KEY_GRADES, default_key_grade

    raw = build_hardened_unsplit_body(board=board, add_ccs_stops=True)
    skirted = build_47deg_chamfered_skirt(raw)

    # 5x 3M SJ5012 bumpon pockets: 4 stock corners (1.50 mm) + 5th center (0, 96.15) at 1.62 mm (0.12 mm touch-stop)
    bp_cuts = [
        bc.from_print(
            md.Manifold.cylinder(depth + 0.6, BUMPON_R, BUMPON_R, 64).translate([bx, bc.print_y(by), -0.6])
        )
        for bx, by, depth in all_bumpon_centres_world()
    ]

    # 2x tapered 1:14 Chigiri butterfly wedge pockets + subtle 0.35 mm vertical seam shadow reveals
    seam_cuts: list[md.Manifold] = []
    for sx in (+SEAM_X_ABS, -SEAM_X_ABS):
        seam_cuts.append(bc.from_print(make_chigiri_pocket_print(sx)))
        seam_cuts.append(
            make_world_vertical_vgroove(
                sx, bc.Y_FRONT, +1.0, 0.35, bc.Z_RIM_TOP - 1.0, bc.desk_zp(bc.Y_FRONT) + 1.0
            )
        )
        seam_cuts.append(
            make_world_vertical_vgroove(
                sx, bc.Y_BACK, -1.0, 0.35, bc.Z_RIM_TOP - 1.0, bc.TRAY_BOTTOM_ZP + 1.0
            )
        )

    mono_w = skirted - md.Manifold.batch_boolean(bp_cuts + seam_cuts, md.OpType.Add)

    core_w = mono_w ^ _box(-SEAM_X_ABS, -50.0, +SEAM_X_ABS, 300.0, -5.0, 45.0)
    cheek_left_w = mono_w ^ _box(+SEAM_X_ABS, -50.0, +300.0, 300.0, -5.0, 45.0)
    cheek_right_w = mono_w ^ _box(-300.0, -50.0, -SEAM_X_ABS, 300.0, -5.0, 45.0)

    # Add twin ramped blind-underside floor dovetails + front/rear rail vertical splines (unified -Z' assembly)
    core_adds_w: list[md.Manifold] = []
    left_cuts_w: list[md.Manifold] = []
    right_cuts_w: list[md.Manifold] = []

    for sx, sign, cheek_cuts in ((+SEAM_X_ABS, +1.0, left_cuts_w), (-SEAM_X_ABS, -1.0, right_cuts_w)):
        for dt in FLOOR_DOVETAILS:
            t_p, s_p = _ramped_dovetail_pair_print(sx, sign, dt)
            core_adds_w.append(bc.from_print(t_p) ^ mono_w)
            cheek_cuts.append(bc.from_print(s_p))
        for sp in RAIL_SPLINES:
            t_p, s_p = _rail_vertical_spline_pair_print(sx, sign, sp)
            core_adds_w.append(bc.from_print(t_p) ^ mono_w)
            cheek_cuts.append(bc.from_print(s_p))

    core_w = core_w + md.Manifold.batch_boolean(core_adds_w, md.OpType.Add)
    cheek_left_w = cheek_left_w - md.Manifold.batch_boolean(left_cuts_w, md.OpType.Add)
    cheek_right_w = cheek_right_w - md.Manifold.batch_boolean(right_cuts_w, md.OpType.Add)

    # Build all 3 Chigiri key grades (in local print frame) + seated world-frame default pair
    key_variants_local = {g: make_chigiri_key_local(g) for g in KEY_GRADES}
    yp_ch = bc.print_y(CHIGIRI_SPEC["yw"])
    z_seat = CHIGIRI_SPEC["key_seated_z0"]
    key_default = key_variants_local[default_key_grade]
    keys_seated = {
        "chigiri-left": bc.from_print(key_default.translate([+SEAM_X_ABS, yp_ch, z_seat])),
        "chigiri-right": bc.from_print(key_default.translate([-SEAM_X_ABS, yp_ch, z_seat])),
    }

    metadata = {
        "architecture": "3pc-Core208-PrinterOnly",
        "board": board,
        "compatible_topcase": "v7.18 6095-trimode / LUBAN 32 mm / CANOT M2 OD3.5xL3 inserts",
        "extra_hardware_skus": 0,
        "glue_required": False,
        "supports_required": False,
        "default_filament": "Bambu PLA Matte @BBL X2D 0.4 nozzle",
        "optional_filament": "Bambu PET-CF @BBL X2D 0.4 nozzle",
        "seams_x_mm": [-SEAM_X_ABS, +SEAM_X_ABS],
        "skirt_chamfer_deg": SKIRT_CHAMFER_DEG,
        "bumpons_world": [
            {"x_mm": round(bx, 3), "y_mm": round(by, 3), "depth_mm": d, "role": "center-touchstop" if bx == 0.0 else "corner"}
            for bx, by, d in all_bumpon_centres_world()
        ],
        "bumpon_pocket_d_mm": top.POCKET_D,
        "bumpon_corner_depth_mm": BUMPON_D,
        "bumpon_center_depth_mm": BUMPON_CENTER_D,
        "bumpon_center_touchstop_mm": BUMPON_CENTER_TOUCHSTOP_MM,
        "floor_dovetails": list(FLOOR_DOVETAILS),
        "rail_splines": list(RAIL_SPLINES),
        "chigiri_wedge_key": {**CHIGIRI_SPEC, "default_grade": default_key_grade, "grades": KEY_GRADES},
        "xform_to_print": bc.TO_PRINT.tolist(),
    }

    return PrinterOnlyBuildResult(
        parts={"core": core_w, "cheek-left": cheek_left_w, "cheek-right": cheek_right_w},
        keys_seated=keys_seated,
        key_variants_local=key_variants_local,
        metadata=metadata,
    )


def build_fit_coupon(built: PrinterOnlyBuildResult) -> CouponBuildResult:
    """Extract a ~1 h / 20 g X2D dry-fit calibration coupon from the exact `X = +104.0` seam.

    Contains:
      - `coupon-core`: exact crop of `core` (`X in [86..104]`, `Y_w in [128..177]`) carrying the
        full-size `Y_w = 138.0` ramped dovetail tongue and inner half of the `1:14` Chigiri pocket.
      - `coupon-cheek`: exact crop of `cheek-left` (`X in [104..122]`, `Y_w in [128..177]`) carrying
        the matching blind-underside dovetail socket and outer half of the `1:14` Chigiri pocket.
      - All 3 labeled Chigiri wedge keys (`-` loose, `0` nominal, `+` tight) to dial in exact dry lock.
    """
    cb = COUPON_BOUNDS_WORLD
    yp_lo = min(bc.print_y(cb["yw_min"]), bc.print_y(cb["yw_max"]))
    yp_hi = max(bc.print_y(cb["yw_min"]), bc.print_y(cb["yw_max"]))
    crop_p = _box(cb["x_min"], yp_lo, cb["x_max"], yp_hi, -5.0, 40.0)

    core_stub_p = built.parts["core"].transform(bc.TO_PRINT) ^ crop_p
    cheek_stub_p = built.parts["cheek-left"].transform(bc.TO_PRINT) ^ crop_p

    # Gentle 0.40 mm chamfer around outer perimeter isn't needed; exact geometry matches the full case 1:1
    return CouponBuildResult(
        parts={
            "coupon-core": bc.from_print(core_stub_p),
            "coupon-cheek": bc.from_print(cheek_stub_p),
        },
        keys_local=dict(built.key_variants_local),
        metadata={
            "purpose": "~1 h / 20 g X2D dry dovetail + 3-grade Chigiri wedge key calibration coupon",
            "seam_x_mm": +SEAM_X_ABS,
            "crop_world_mm": cb,
            "included_features": [
                "Full-size Y_w=138.0 ramped blind-underside sliding dovetail (0.14 mm XY / 0.08 mm Z clear)",
                "Full-size Y_w=167.0 1:14 tapered Chigiri butterfly pocket (2.20 mm solid PEI floor)",
                "3x labeled Chigiri wedge keys: '-' (0.18 mm), '0' (0.12 mm), '+' (0.06 mm)",
            ],
        },
    )


def place_single_plate_hot_center(
    core_tm: trimesh.Trimesh,
    cheek_right_tm: trimesh.Trimesh,
    cheek_left_tm: trimesh.Trimesh,
    key_nom_tm: trimesh.Trimesh,
    key_tight_tm: trimesh.Trimesh,
    *,
    y_gap: float = 10.0,
    x_gap: float = 14.0,
    x_center: float = 135.5,
    bed_y: float = 256.0,
) -> list[tuple[str, trimesh.Trimesh, str]]:
    """Arrange Core + 2 Cheeks + 4 Chigiri Keys (2x Nominal '0' + 2x Tight '+') on ONE X2D plate.

    All 3 housing parts keep identical 0-deg rotation so Textured PEI grain & cooling fan sheen
    match across both `X = +-104.0` seams. Keys nest cleanly between CheekRight and CheekLeft.
    """
    core_h = float(core_tm.bounds[1][1] - core_tm.bounds[0][1])
    cheek_h = max(
        float(cheek_right_tm.bounds[1][1] - cheek_right_tm.bounds[0][1]),
        float(cheek_left_tm.bounds[1][1] - cheek_left_tm.bounds[0][1]),
    )
    tot_h = core_h + y_gap + cheek_h
    y_row0 = (bed_y - tot_h) / 2.0
    y_row1 = y_row0 + core_h + y_gap

    placed: list[tuple[str, trimesh.Trimesh, str]] = []

    def _put(name: str, m: trimesh.Trimesh, x_left: float, y_bot: float, seam_side: str) -> None:
        mc = m.copy()
        (x0, y0, z0), _ = mc.bounds
        mc.apply_translation([x_left - x0, y_bot - y0, -z0])
        placed.append((name, mc, seam_side))

    # Row 0: Core centered at x_center
    core_w = float(core_tm.bounds[1][0] - core_tm.bounds[0][0])
    _put("Core", core_tm, x_center - core_w / 2.0, y_row0, "x_max")

    # Row 1: CheekRight | 4-key column (2x Nom '0', 2x Tight '+') | CheekLeft
    w_cr = float(cheek_right_tm.bounds[1][0] - cheek_right_tm.bounds[0][0])
    w_cl = float(cheek_left_tm.bounds[1][0] - cheek_left_tm.bounds[0][0])
    w_key = float(key_nom_tm.bounds[1][0] - key_nom_tm.bounds[0][0])
    h_key = float(key_nom_tm.bounds[1][1] - key_nom_tm.bounds[0][1])

    row1_w = w_cr + x_gap + w_key + x_gap + w_cl
    x_cr = x_center - row1_w / 2.0
    x_key = x_cr + w_cr + x_gap
    x_cl = x_key + w_key + x_gap

    _put("CheekRight", cheek_right_tm, x_cr, y_row1, "x_max")
    _put("CheekLeft", cheek_left_tm, x_cl, y_row1, "x_min")

    # Stack 4 Chigiri keys vertically inside the center column (spacing 10 mm -> brim-safe!)
    key_gap_y = 10.0
    keys_seq = [
        ("ChigiriNom_1", key_nom_tm),
        ("ChigiriNom_2", key_nom_tm),
        ("ChigiriTight_1", key_tight_tm),
        ("ChigiriTight_2", key_tight_tm),
    ]
    stack_h = len(keys_seq) * h_key + (len(keys_seq) - 1) * key_gap_y
    yk = y_row1 + (cheek_h - stack_h) / 2.0
    for kname, km in keys_seq:
        _put(kname, km, x_key, yk, "none")
        yk += h_key + key_gap_y

    return placed


def place_coupon_plate_hot_center(
    core_stub_tm: trimesh.Trimesh,
    cheek_stub_tm: trimesh.Trimesh,
    keys_tm: dict[str, trimesh.Trimesh],
    *,
    x_center: float = 135.5,
    y_center: float = 128.0,
) -> list[tuple[str, trimesh.Trimesh, str]]:
    """Arrange the ~1 h fit-test coupon (2 seam stubs + 3 labeled keys) in X2D hot center."""
    gap = 12.0
    w_core = float(core_stub_tm.bounds[1][0] - core_stub_tm.bounds[0][0])
    w_cheek = float(cheek_stub_tm.bounds[1][0] - cheek_stub_tm.bounds[0][0])
    h_stub = max(
        float(core_stub_tm.bounds[1][1] - core_stub_tm.bounds[0][1]),
        float(cheek_stub_tm.bounds[1][1] - cheek_stub_tm.bounds[0][1]),
    )
    w_key = float(keys_tm["nom"].bounds[1][0] - keys_tm["nom"].bounds[0][0])
    h_key = float(keys_tm["nom"].bounds[1][1] - keys_tm["nom"].bounds[0][1])

    row0_w = w_core + gap + w_cheek
    row1_w = 3 * w_key + 2 * gap
    tot_h = h_stub + gap + h_key
    y0 = y_center - tot_h / 2.0
    y1 = y0 + h_stub + gap

    placed: list[tuple[str, trimesh.Trimesh, str]] = []

    def _put(name: str, m: trimesh.Trimesh, xl: float, yb: float, side: str) -> None:
        mc = m.copy()
        (mx0, my0, mz0), _ = mc.bounds
        mc.apply_translation([xl - mx0, yb - my0, -mz0])
        placed.append((name, mc, side))

    x_stub = x_center - row0_w / 2.0
    _put("CouponCore", core_stub_tm, x_stub, y0, "x_max")
    _put("CouponCheek", cheek_stub_tm, x_stub + w_core + gap, y0, "x_min")

    xk = x_center - row1_w / 2.0
    for grade, label in (("loose", "KeyLoose"), ("nom", "KeyNom"), ("tight", "KeyTight")):
        _put(label, keys_tm[grade], xk, y1, "none")
        xk += w_key + gap

    return placed


def write_single_object_painted_3mf(
    placed_parts: list[tuple[str, trimesh.Trimesh, str]],
    out_3mf: Path,
    *,
    title: str = "Maru60 3pc-Core208-PrinterOnly (1-Plate X2D)",
    obj_name: str = "Maru60_PrinterOnly_SinglePlate",
) -> None:
    """Write a single-object `<object id="1">` 3MF with hidden seam painting (prevents L1 brim overlap)."""
    v_lines: list[str] = []
    t_lines: list[str] = []
    v_off = 0

    for _, mesh, side in placed_parts:
        verts, faces = mesh.vertices, mesh.faces
        tc, tn = mesh.triangles_center, mesh.face_normals
        (x0, y0, _), (x1, y1, _) = mesh.bounds
        v_lines.extend(f'     <vertex x="{v[0]:.5f}" y="{v[1]:.5f}" z="{v[2]:.5f}"/>' for v in verts)
        for idx, f in enumerate(faces):
            attr = ""
            if side in ("x_min", "x_max"):
                cx, cy, _ = tc[idx]
                nx, _, nz = tn[idx]
                is_seam_wall = (
                    (side == "x_min" and cx < x0 + 2.2 and nx < -0.50)
                    or (side == "x_max" and cx > x1 - 2.2 and nx > 0.50)
                )
                is_outer_vis = (
                    abs(nz) < 0.80
                    and not is_seam_wall
                    and (
                        cy < y0 + 0.85
                        or cy > y1 - 0.85
                        or (side == "x_min" and cx > x1 - 0.85)
                        or (side == "x_max" and cx < x0 + 0.85)
                    )
                )
                if is_seam_wall:
                    attr = ' paint_seam="4"'
                elif is_outer_vis:
                    attr = ' paint_seam="8"'
            t_lines.append(
                f'     <triangle v1="{f[0] + v_off}" v2="{f[1] + v_off}" v3="{f[2] + v_off}"{attr}/>'
            )
        v_off += len(verts)

    safe_title = html.escape(title, quote=True)
    safe_obj = html.escape(obj_name, quote=True)
    model_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n'
        f' <metadata name="Title">{safe_title}</metadata>\n'
        ' <metadata name="Designer">minpeter</metadata>\n'
        ' <metadata name="License">CC BY-NC 4.0 (non-commercial use only)</metadata>\n'
        f' <resources>\n  <object id="1" type="model" name="{safe_obj}">\n   <mesh>\n    <vertices>\n'
        + "\n".join(v_lines)
        + "\n    </vertices>\n    <triangles>\n"
        + "\n".join(t_lines)
        + "\n    </triangles>\n   </mesh>\n  </object>\n </resources>\n"
        ' <build>\n  <item objectid="1"/>\n </build>\n</model>\n'
    )
    with zipfile.ZipFile(out_3mf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>',
        )
        zf.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>',
        )
        zf.writestr("3D/3dmodel.model", model_xml)
