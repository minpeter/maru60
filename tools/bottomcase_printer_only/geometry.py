"""CAD generator for Maru60 100% 3D-printer-only bottom case (`3pc-Core208-PrinterOnly`).

Architecture summary (zero extra hardware, zero glue, zero supports, 1-plate Bambu Lab X2D):
  - 3-piece symmetric transverse split at `X = +-104.0 mm`:
      * `core` (208.0 mm monolithic center) carries ALL 4 LUBAN 32 mm ball catches
        (`|X| <= 69.85 mm`), 100% of the spacebar span, and the optional 5th center bumpon
        with zero seam cuts in high-load zones.
      * `cheek-left` & `cheek-right` (42.2 mm each) complete the 292.4 mm width so all
        11 printed parts (3 housing modules + 4 Chigiri keys + 2 Z-lock keys + 2 Z-lock plugs)
        fit on ONE Bambu Lab X2D 256x256 plate at 0-deg parity.
  - Positive 6-DOF dry printed interlock across each `X = +-104.0` seam:
      1. Twin ramped blind-underside 35-deg sliding dovetails (`Y_w = 108.0` and `Y_w = 138.0`):
         46.4-deg self-supporting ramps above a 0.80 mm solid PEI floor, R0.50 head fillets,
         and uniform 0.10 mm Euclidean normal flank clearance -> straight hairline underside
         seam, zero overhangs, and positive compression stop under typing load.
      2. Front & rear rail vertical ramped alignment splines (`Y_w = 88.0` and `Y_w = 191.2`):
         self-supporting 47.2-deg vertical guides locking both long rail walls flush in Y.
      3. X-sliding 45-deg trapezoidal Z-lock key + tapered retention filler plug (`Y_w = 122.3`):
         drops into a core entry window (`|X| in [76.6..95.0]`), slides outward across `|X| = 104.0`
         (`|X| in [95.0..113.0]`, 9.0 mm in core + 9.0 mm in cheek, `Z' = 2.40..5.20 mm` above
         2.28 mm unbroken PEI floor), and is captured against back-out by a drop-in 1:16 tapered
         filler plug. Positively retains both cheeks in `-Z'` against gasket push & top-case lift
         while maintaining 0.0 mm^2 <45-deg overhangs!
      4. Twin 1:14 (4.09-deg) tapered butterfly ("Chigiri") locking wedge keys (`Y_w = 167.0`,
         `X in [+-94.0..+-114.0]`, `Z' = 1.40 mm` unbroken PEI floor, `1.60 mm` stroke reserve):
         drop vertically from the open cavity to pull Core and Cheeks tight along X before
         bottoming (`+0.06 / +0.02 / -0.02 mm` grades), bridging rear bending/shear next to
         the rear bumpons. Printed flat on PEI so continuous extrusion spans straight across seams.
  - 5-foot 3M SJ5012 bumpon layout (all already-owned parts):
      * 4 stock corners (`X = +-130.0`, depth `1.50 mm`, 0.000 mm 7-foot coplanarity with v7.18 wrist rest).
      * Optional 5th center `3M SJ5012` pocket at `(X = 0.0, Y_w = 96.15)` collinear with the
        front bumpon row and wrist-rest center bumpon, recessed `1.80 mm` (`0.30 mm` nominal /
        `0.32 mm` 2-layer touch-stop at 0.16 mm layers; leave empty by default and install only
        if midspan flex is felt).
  - 48.5-deg tray-bottom-hugging chamfered lower skirt below `tray_bottom_plane()` -> `0.0 g`
    support and zero front-outer cheek overhang ledge.
  - Expanded X2D calibration coupon covering front rail spline, front dovetail, Z-lock channel +
    entry window + filler plug, rear 1:14 Chigiri pocket, rear rail spline, and 1 real CANOT M2
    insert bore test lug alongside all 3 Chigiri key grades, 1 Z-lock key, and 1 Z-lock plug.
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
BUMPON_CENTER_TOUCHSTOP_MM = 0.30      # +0.30 mm nominal (+0.32 mm / 2 layers @ 0.16 mm) -> 1.80 mm depth (default empty)
BUMPON_CENTER_D = round(BUMPON_D + BUMPON_CENTER_TOUCHSTOP_MM, 3)  # 1.80 mm

# Symmetric 3-piece split planes (208.0 mm monolithic core + 2x 42.2 mm cheeks)
SEAM_X_ABS = 104.0

# 47/48.5-degree self-supporting tray-bottom-hugging chamfered lower skirt (0.0 g support on X2D)
SKIRT_CHAMFER_DEG = 47.0
SKIRT_SIDE_HUG_DEG = 48.5
SKIRT_BED_X_HALF = 141.70
SKIRT_BED_Y_REAR_PRINT = -184.60

# Twin floor ramped blind-underside 35-deg sliding dovetails (core = male tongue, cheeks = female sockets)
DOVETAIL_Z_STOP = 0.80         # Solid unbroken cheek PEI floor under socket (straight bottom seam)
DOVETAIL_Z_CLEAR = 0.14        # Vertical ramp clearance -> 0.097 mm true normal clearance on 46.4-deg ramp
DOVETAIL_Z_TONGUE = round(DOVETAIL_Z_STOP + DOVETAIL_Z_CLEAR, 3)  # 0.94 mm
DOVETAIL_RAMP_SLOPE = 1.05     # 46.4 deg above horizontal -> 100% self-supporting
DOVETAIL_FLANK_DEG = 35.0      # Crisp 35-deg dovetail flank (prevents shallow-angle X-slip)
DOVETAIL_TIP_FILLET_R = 0.50   # R0.50 head corner fillet (eliminates slicer corner bulge)
DOVETAIL_XY_CLEAR = 0.10       # Exact uniform Euclidean normal clearance across flanks, corners, and tip

FLOOR_DOVETAILS: tuple[dict[str, float], ...] = (
    {
        "name": "front-dovetail",
        "yw": 108.0,
        "neck_half": 4.00,
        "head_half": round(4.00 + 3.00 * math.tan(math.radians(DOVETAIL_FLANK_DEG)), 3),  # 6.101 mm
        "proj": 3.00,
        "land": 0.00,
    },
    {
        "name": "mid-dovetail",
        "yw": 138.0,
        "neck_half": 4.40,
        "head_half": round(4.40 + 4.50 * math.tan(math.radians(DOVETAIL_FLANK_DEG)), 3),  # 7.551 mm
        "proj": 4.50,
        "land": 0.00,
    },
)

# X-sliding 45-deg trapezoidal Z-lock key + tapered retention filler plug @ Y_w = 122.3
# Locks cheeks positively in -Z' (against gasket push & top-case lift) with 0.0 mm^2 <45-deg overhangs!
ZLOCK_SPEC: dict[str, float] = {
    "yw": 122.3,
    "key_len": 18.00,           # Seated |X| in [95.0..113.0] -> 9.0 mm in core + 9.0 mm in cheek
    "seat_x_in": 95.00,         # Inner end of seated Z-lock key (at |X| = 95.0)
    "seat_x_out": 113.00,       # Outer end of seated Z-lock key (at |X| = 113.0)
    "slot_x_out": 113.30,       # Blind stop wall inside cheek (+0.30 mm end clearance)
    "entry_x_in": 76.60,        # Inner end of open-top core drop-in window (18.40 mm long)
    "entry_x_out": 95.00,       # Transition plane from open-top entry window to 45-deg slot
    "z_key_bot": 2.40,          # Seated key bottom Z' (0.12 mm above 2.28 mm solid PEI floor)
    "z_key_top": 5.20,          # Seated key top Z' (height = 2.80 mm; >= 0.54 mm below cavity floor)
    "slot_z_bot": 2.28,         # Unbroken 2.28 mm solid PEI floor below channel & entry window
    "w_bot_half": 5.40,         # Key bottom half-width (10.80 mm total; 45-deg slopes to 5.20 mm top)
    "w_top_half": 2.60,         # Key top half-width (5.40 - 2.80 = 2.60 mm -> exact 45.0 deg slopes)
    "normal_clear": 0.12,       # Uniform 0.12 mm normal clearance on 45-deg slopes & bottom
    "chamfer_bot": 0.32,        # 2-layer 45-deg anti-elephant-foot bottom chamfer on key & plug
    "entry_taper_ratio": 16.0,  # 1:16 outward draft on entry window walls (self-locks retention plug!)
    "plug_x_in": 76.85,         # Seated filler plug |X| in [76.85..94.80] (17.95 mm long; 0.20 mm gap to key)
    "plug_x_out": 94.80,
    "plug_z_bot": 2.40,         # Filler plug Z' in [2.40..5.40] (h = 3.00 mm; below cavity floor & PCB+0.8)
    "plug_z_top": 5.40,
    "plug_xy_clear": 0.02,      # Snug 1:16 tapered press-fit clearance at nominal Z' = 2.40 (blocks key back-out)
}

# Front & rear rail vertical ramped alignment splines (same -Z' drop axis as floor dovetails)
RAIL_SPLINES: tuple[dict[str, float], ...] = (
    {
        "name": "front-rail-spline",
        "yp_min": -89.40,
        "yp_max": -86.60,
        "z_ramp_start": 1.60,
        "z_top": 25.00,
        "proj": 2.40,
        "xy_clear": 0.12,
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
        "xy_clear": 0.12,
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
    "end_half": 6.20,         # 12.40 mm flared wings -> 45-deg butterfly shoulders
    "corner_r": 1.00,         # Rounded corners eliminate slicer bulge & stress risers
    "taper_ratio": 14.0,      # 1:14 (4.09 deg) self-locking Morse taper (tan 4.09 = 0.071 << mu_PLA ~0.25)
    "pocket_floor_z": 1.40,   # 1.40 mm unbroken solid PEI floor -> 1.60 mm stroke reserve before bottoming!
    "key_seated_z0": 3.00,    # Nominal reference Z' (1.60 mm stroke closes 0.114 mm/wall before floor contact)
    "key_height": 6.80,       # Nominal seated top Z' = 9.80 mm (1.20 mm below floor, 2.50 mm below PCB+0.8)
    "chamfer_bot": 0.48,      # 3-layer 45 deg bottom lead-in & anti-elephant-foot chamfer
    "mark_depth": 0.48,       # 3-layer crisp debossed size symbol on top face
}

# Three key clearance grades (per-wall XY clearance relative to pocket at nominal z_ref = 3.00 mm)
# All three grades wedge solidly against pocket walls well before bottoming on the 1.40 mm floor:
#   loose (+0.06 mm) -> contacts at -0.84 mm drop (0.76 mm reserve)
#   nom   (+0.02 mm) -> contacts at -0.28 mm drop (1.32 mm reserve)
#   tight (-0.02 mm) -> contacts at +0.28 mm proud (1.88 mm reserve, top Z'=10.08 still 2.22 mm below PCB+0.8)
KEY_GRADES: dict[str, dict[str, Any]] = {
    "loose": {"symbol": "-", "clear_mm": 0.06, "label": "Loose (- / +0.06 mm @ ref, locks -0.84 mm)"},
    "nom":   {"symbol": "0", "clear_mm": 0.02, "label": "Nominal (0 / +0.02 mm @ ref, locks -0.28 mm)"},
    "tight": {"symbol": "+", "clear_mm": -0.02, "label": "Tight (+ / -0.02 mm @ ref, locks +0.28 mm proud)"},
}

# Expanded X2D calibration coupon crops around X = +104.0 + FL outer CANOT M2 insert bore
COUPON_BOUNDS_WORLD: dict[str, dict[str, float]] = {
    "front_seam": {"x_min": 72.0, "x_max": 118.0, "yw_min": 82.0, "yw_max": 130.5},
    "rear_seam":  {"x_min": 90.0, "x_max": 116.5, "yw_min": 156.0, "yw_max": 196.5},
    "canot_lug":  {"x_min": 59.5, "x_max": 71.0,  "yw_min": 81.5,  "yw_max": 92.5},
}


@dataclass
class PrinterOnlyBuildResult:
    parts: dict[str, md.Manifold]
    keys_seated: dict[str, md.Manifold]
    key_variants_local: dict[str, md.Manifold]
    zlock_key_local: md.Manifold
    zlock_plug_local: md.Manifold
    metadata: dict[str, Any]


@dataclass
class CouponBuildResult:
    parts: dict[str, md.Manifold]
    keys_local: dict[str, md.Manifold]
    zlock_key_local: md.Manifold
    zlock_plug_local: md.Manifold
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
    """Replace sharp lower overhang ledges below `tray_bottom_plane()` with 47/48.5-deg self-supporting chamfers.

    Unions the classic 47-deg lower bed skirt with 48.5-deg tray-bottom-hugging side chamfer planes
    anchored along `tray_bottom_plane()` at `|X| = x_rim`, eliminating the shallow 6.2-deg cheek
    front-outer shelf (`93.9 mm^2 -> ~3 mm^2`) with 0.000 mm^3 top-case interference.
    """
    rail_poly_w = orient(bc.plate_box(*bc.RIM_P, r=bc.RIM_CORNER_R).buffer(-0.02, quad_segs=24))
    sub_skirt_w = bc.prism(rail_poly_w, bc.TRAY_BOTTOM_ZP - 0.05, bc.desk_zp(bc.Y_BACK) + 3.0)
    sub_skirt_p = sub_skirt_w.transform(bc.TO_PRINT).trim_by_plane([0.0, 0.0, 1.0], 0.0)

    ang = math.radians(SKIRT_CHAMFER_DEG)
    ca, sa = math.cos(ang), math.sin(ang)
    d2 = math.sqrt(0.5)
    c_off_r = (-sa * d2) * (+140.5) + (sa * d2) * (-183.4)
    c_off_l = (+sa * d2) * (-140.5) + (sa * d2) * (-183.4)

    base_skirt_p = sub_skirt_p.trim_by_plane([-sa, 0.0, ca], -sa * SKIRT_BED_X_HALF)
    base_skirt_p = base_skirt_p.trim_by_plane([+sa, 0.0, ca], -sa * SKIRT_BED_X_HALF)
    base_skirt_p = base_skirt_p.trim_by_plane([0.0, +sa, ca], sa * SKIRT_BED_Y_REAR_PRINT)
    base_skirt_p = base_skirt_p.trim_by_plane([-sa * d2, +sa * d2, ca], c_off_r)
    base_skirt_p = base_skirt_p.trim_by_plane([+sa * d2, +sa * d2, ca], c_off_l)

    # Side tray-bottom-hugging 48.5-deg planes anchored along exact tray_bottom_plane() at |X| = x_rim
    p_f = bc.TO_PRINT @ np.array([0.0, bc.Y_FRONT, bc.desk_zp(bc.Y_FRONT), 1.0])
    p_b = bc.TO_PRINT @ np.array([0.0, bc.Y_BACK, bc.TRAY_BOTTOM_ZP, 1.0])
    slope_tb = float((p_b[2] - p_f[2]) / (p_b[1] - p_f[1]))
    z0_tb = float(p_f[2] - slope_tb * p_f[1])
    x_rim_min, _, x_rim_max, _ = rail_poly_w.bounds

    t_hug = math.tan(math.radians(SKIRT_SIDE_HUG_DEG))
    n_r = np.array([-t_hug, -slope_tb, 1.0])
    nr_len = float(np.linalg.norm(n_r))
    n_l = np.array([+t_hug, -slope_tb, 1.0])
    nl_len = float(np.linalg.norm(n_l))

    hug_p = sub_skirt_p.trim_by_plane((n_r / nr_len).tolist(), (z0_tb - t_hug * x_rim_max) / nr_len)
    hug_p = hug_p.trim_by_plane((n_l / nl_len).tolist(), (z0_tb + t_hug * x_rim_min) / nl_len)
    hug_p = hug_p.trim_by_plane([0.0, +sa, ca], sa * SKIRT_BED_Y_REAR_PRINT)
    hug_p = hug_p.trim_by_plane([-sa * d2, +sa * d2, ca], c_off_r)
    hug_p = hug_p.trim_by_plane([+sa * d2, +sa * d2, ca], c_off_l)

    # Keep strictly below tray_bottom_plane() (+0.05 mm upward overlap into tray for clean boolean union)
    n_tb, d_tb = bc.tray_bottom_plane()
    sub_skirt_w_clean = (base_skirt_p + hug_p).transform(bc.FROM_PRINT).trim_by_plane(
        [-n_tb[0], -n_tb[1], -n_tb[2]],
        -d_tb - 0.05,
    )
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


def make_zlock_key_local() -> md.Manifold:
    """Build one X-sliding 45-deg trapezoidal Z-lock key in local print frame (`X in [-L/2..+L/2], Z in [0..h]`).

    Printed flat on PEI so continuous longitudinal X-extrusion spans straight across `X = +-104.0`.
    45-deg upper side slopes require 0.0 g support and positively capture the cheek against `-Z'` pull.
    """
    zs = ZLOCK_SPEC
    L = zs["key_len"]
    wb = zs["w_bot_half"]
    wt = zs["w_top_half"]
    h = round(zs["z_key_top"] - zs["z_key_bot"], 4)  # 2.80 mm
    cb = zs["chamfer_bot"]                           # 0.32 mm anti-elephant-foot bottom chamfer

    # Cross-section in (Y, Z) extruded along X = [-L/2..+L/2]:
    # Exact 45-deg upper slopes along |y| = wb - z, with 45-deg bottom anti-elephant-foot bevel
    # meeting the upper slope cleanly at (wb - cb, cb) so normal clearance stays exact everywhere.
    cb_k = min(cb, 0.24)
    yz_pts = [
        [-(wb - 2.0 * cb_k), 0.0],
        [+(wb - 2.0 * cb_k), 0.0],
        [+(wb - cb_k), cb_k],
        [+wt, h],
        [-wt, h],
        [-(wb - cb_k), cb_k],
    ]
    # Extrude in local XY then map (x_cs -> Y, y_cs -> Z, extrude -> X) via rotation
    prism_z = md.Manifold.extrude(_ccw_cs(yz_pts), L).translate([0.0, 0.0, -L / 2.0])
    # Map (X_old, Y_old, Z_old) -> (Z_old, X_old, Y_old)
    rot_mat = [
        [0.0, 0.0, 1.0, 0.0],
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
    ]
    key = prism_z.transform(rot_mat)
    # Small 0.45 mm end-edge chamfers on +-X ends for effortless blind-slot entry
    for sx in (-1.0, +1.0):
        key = key.trim_by_plane([-sx * math.sqrt(0.5), 0.0, -math.sqrt(0.5)], -math.sqrt(0.5) * (L / 2.0 + h - 0.45))
        key = key.trim_by_plane([-sx * math.sqrt(0.5), 0.0, +math.sqrt(0.5)], -math.sqrt(0.5) * (L / 2.0 - 0.35))
    return key


def make_zlock_plug_local() -> md.Manifold:
    """Build one 1:16 tapered Z-lock retention filler plug in local print frame (`Z in [0..h_plug]`).

    Drops vertically into the vacated core entry window (`|X| in [76.85..94.70]`) to physically block
    the Z-lock key from sliding back out, with a 1:16 Y-taper so it stays seated even upside down.
    """
    zs = ZLOCK_SPEC
    lp = round(zs["plug_x_out"] - zs["plug_x_in"], 4)  # 17.85 mm
    hp = round(zs["plug_z_top"] - zs["plug_z_bot"], 4)  # 3.00 mm
    taper = zs["entry_taper_ratio"]                     # 16.0
    cb = zs["chamfer_bot"]
    c_norm = zs["normal_clear"]
    # Entry window half-width at slot_z_bot (2.28): w_bot_half + normal_clear*sqrt(2) + (z_key_bot - slot_z_bot)
    w_entry_bot = zs["w_bot_half"] + c_norm * math.sqrt(2.0) + (zs["z_key_bot"] - zs["slot_z_bot"])
    dz_ref = zs["plug_z_bot"] - zs["slot_z_bot"]
    # Plug half-width at z_local = 0 (world Z' = plug_z_bot): entry width at plug_z_bot minus plug_xy_clear
    w0 = w_entry_bot + dz_ref / taper - zs["plug_xy_clear"]
    w_top = w0 + hp / taper
    w_cb = w0 + cb / taper

    yz_pts = [
        [-(w0 - cb), 0.0],
        [+(w0 - cb), 0.0],
        [+w_cb, cb],
        [+w_top, hp],
        [-w_top, hp],
        [-w_cb, cb],
    ]
    prism_z = md.Manifold.extrude(_ccw_cs(yz_pts), lp).translate([0.0, 0.0, -lp / 2.0])
    rot_mat = [
        [0.0, 0.0, 1.0, 0.0],
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
    ]
    plug = prism_z.transform(rot_mat)
    # Bottom anti-elephant-foot end chamfer + top fingernail/hex-key pry bevel on one end
    for sx in (-1.0, +1.0):
        plug = plug.trim_by_plane([-sx * math.sqrt(0.5), 0.0, +math.sqrt(0.5)], -math.sqrt(0.5) * (lp / 2.0 - cb))
    pry = (
        md.Manifold.cube([2.0, 4.4, 2.0])
        .rotate([0.0, 45.0, 0.0])
        .translate([lp / 2.0 - 0.65, -2.2, hp - 0.80])
    )
    return plug - pry


def make_zlock_channel_and_entry_print(outward_sign: float) -> md.Manifold:
    """Build the self-supporting 45-deg trapezoidal Z-lock slot + open-top 1:16 entry window in print frame.

    `outward_sign = +1.0` for +104 seam (`core` entry `[76.6..95.0]`, slot `[95.0..113.3]`);
    `outward_sign = -1.0` for -104 seam (mirrored about X = 0).
    Zero overhangs steeper than 45 deg: the 45-deg slot opens straight up at `+-w_top_slot` above `z_key_top`,
    and the entry window flares outward at 1:16 (`86.4 deg` above horizontal).
    """
    zs = ZLOCK_SPEC
    s = outward_sign
    yc = bc.print_y(zs["yw"])
    z_bot = zs["slot_z_bot"]         # 2.28 mm (unbroken PEI floor underneath!)
    z_top_slope = zs["z_key_top"]    # 5.20 mm
    z_open = 18.0                    # Straight vertical exit through cavity floor
    c_norm = zs["normal_clear"]      # 0.12 mm perpendicular to 45-deg walls
    h_off = c_norm * math.sqrt(2.0)  # horizontal offset at constant Z for 0.12 mm normal clearance

    w_bot_slot = zs["w_bot_half"] + h_off + (zs["z_key_bot"] - z_bot)  # ~5.690 mm
    w_top_slot = zs["w_top_half"] + h_off                              # ~2.770 mm

    # 1. 45-deg trapezoidal channel spanning |X| in [entry_x_out - 0.5 .. slot_x_out] (open straight up above z_top_slope)
    x_s0 = min(s * (zs["entry_x_out"] - 0.5), s * zs["slot_x_out"])
    x_s1 = max(s * (zs["entry_x_out"] - 0.5), s * zs["slot_x_out"])
    slot_yz = [
        [-w_bot_slot, z_bot],
        [+w_bot_slot, z_bot],
        [+w_top_slot, z_top_slope],
        [+w_top_slot, z_open],
        [-w_top_slot, z_open],
        [-w_top_slot, z_top_slope],
    ]
    slot_len = x_s1 - x_s0
    slot_p = md.Manifold.extrude(_ccw_cs(slot_yz), slot_len)
    rot_mat = [
        [0.0, 0.0, 1.0, x_s0],
        [1.0, 0.0, 0.0, yc],
        [0.0, 1.0, 0.0, 0.0],
    ]
    slot = slot_p.transform(rot_mat)

    # 2. Open-top 1:16 tapered core drop-in entry window spanning |X| in [entry_x_in .. entry_x_out]
    x_e0 = min(s * zs["entry_x_in"], s * zs["entry_x_out"])
    x_e1 = max(s * zs["entry_x_in"], s * zs["entry_x_out"])
    taper = zs["entry_taper_ratio"]
    w_entry_top = w_bot_slot + (z_open - z_bot) / taper
    entry_yz = [
        [-w_bot_slot, z_bot],
        [+w_bot_slot, z_bot],
        [+w_entry_top, z_open],
        [-w_entry_top, z_open],
    ]
    entry_p = md.Manifold.extrude(_ccw_cs(entry_yz), x_e1 - x_e0)
    rot_e = [
        [0.0, 0.0, 1.0, x_e0],
        [1.0, 0.0, 0.0, yc],
        [0.0, 1.0, 0.0, 0.0],
    ]
    entry = entry_p.transform(rot_e)

    return slot + entry


def _ramped_dovetail_pair_print(
    seam_x: float,
    outward_sign: float,
    dt: dict[str, float],
) -> tuple[md.Manifold, md.Manifold]:
    """Build male tongue (added to core) and female socket cut (subtracted from cheek) in print frame.

    Uses 35-deg locking flanks, R0.50 rounded head corners, and an exact uniform Euclidean
    `DOVETAIL_XY_CLEAR` (`0.10 mm`) normal offset for the socket across flanks, corners, and tip.
    """
    nh = dt["neck_half"]
    hh = dt["head_half"]
    proj = dt["proj"]
    land = dt["land"]
    yc = bc.print_y(dt["yw"])
    s = outward_sign
    r_tip = DOVETAIL_TIP_FILLET_R

    # Build tongue polygon extending into core (-1.6 mm) so outer head rounding leaves the neck crisp,
    # then clip cleanly at seam_x - s * 0.6 for core boolean union.
    t_raw = orient(
        sg.Polygon([
            (seam_x - s * 1.6, yc - nh),
            (seam_x, yc - nh),
            (seam_x + s * proj, yc - hh),
            (seam_x + s * proj, yc + hh),
            (seam_x, yc + nh),
            (seam_x - s * 1.6, yc + nh),
        ]),
        sign=1.0,
    )
    # Round convex head corners to R0.50 while keeping neck at u=0 crisp
    t_fil = t_raw.buffer(-r_tip, join_style=2).buffer(r_tip, quad_segs=12)
    clip_x0 = min(seam_x - s * 0.6, seam_x + s * (proj + 2.0))
    clip_x1 = max(seam_x - s * 0.6, seam_x + s * (proj + 2.0))
    t_poly = orient(t_fil.intersection(sg.box(clip_x0, yc - hh - 2.0, clip_x1, yc + hh + 2.0)), sign=1.0)

    # Exact uniform Euclidean normal clearance (+0.10 mm perpendicular everywhere on flanks, R0.50 corners, and tip!)
    s_poly = orient(t_poly.buffer(DOVETAIL_XY_CLEAR, join_style=1, quad_segs=12), sign=1.0)

    # Vertical prism extruded above floor; then trim undersides along self-supporting 46.4-deg ramps
    tongue_raw = bc.prism(t_poly, DOVETAIL_Z_TONGUE, 22.0)
    socket_raw = bc.prism(s_poly, DOVETAIL_Z_STOP, 22.0)

    slope = DOVETAIL_RAMP_SLOPE
    n_len = math.hypot(slope, 1.0)
    nx_t = (-s * slope) / n_len
    nz_t = 1.0 / n_len
    off_t = (DOVETAIL_Z_TONGUE - slope * (land + s * seam_x)) / n_len
    tongue = tongue_raw.trim_by_plane([nx_t, 0.0, nz_t], off_t)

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

    # 2x tapered 1:14 Chigiri butterfly pockets + 2x 45-deg Z-lock channels/windows + subtle V-groove reveals
    seam_cuts: list[md.Manifold] = []
    for sx, sign in ((+SEAM_X_ABS, +1.0), (-SEAM_X_ABS, -1.0)):
        seam_cuts.append(bc.from_print(make_chigiri_pocket_print(sx)))
        seam_cuts.append(bc.from_print(make_zlock_channel_and_entry_print(sign)))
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

    # Add twin ramped blind-underside 35-deg dovetails + front/rear rail vertical splines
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

    # Build all 3 Chigiri key grades + Z-lock key + Z-lock retention filler plug (local print frame & seated world frame)
    key_variants_local = {g: make_chigiri_key_local(g) for g in KEY_GRADES}
    zlock_key_local = make_zlock_key_local()
    zlock_plug_local = make_zlock_plug_local()

    yp_ch = bc.print_y(CHIGIRI_SPEC["yw"])
    z_seat = CHIGIRI_SPEC["key_seated_z0"]
    key_default = key_variants_local[default_key_grade]

    zs = ZLOCK_SPEC
    yp_zl = bc.print_y(zs["yw"])
    xc_zlock = 0.5 * (zs["seat_x_in"] + zs["seat_x_out"])   # 104.0 mm (symmetric 9 mm core + 9 mm cheek)
    xc_plug = 0.5 * (zs["plug_x_in"] + zs["plug_x_out"])    # 85.775 mm

    keys_seated = {
        "chigiri-left": bc.from_print(key_default.translate([+SEAM_X_ABS, yp_ch, z_seat])),
        "chigiri-right": bc.from_print(key_default.translate([-SEAM_X_ABS, yp_ch, z_seat])),
        "zlock-left": bc.from_print(zlock_key_local.translate([+xc_zlock, yp_zl, zs["z_key_bot"]])),
        "zlock-right": bc.from_print(zlock_key_local.translate([-xc_zlock, yp_zl, zs["z_key_bot"]])),
        "zlock-plug-left": bc.from_print(zlock_plug_local.translate([+xc_plug, yp_zl, zs["plug_z_bot"]])),
        "zlock-plug-right": bc.from_print(zlock_plug_local.rotate([0.0, 0.0, 180.0]).translate([-xc_plug, yp_zl, zs["plug_z_bot"]])),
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
        "skirt_side_hug_deg": SKIRT_SIDE_HUG_DEG,
        "bumpons_world": [
            {
                "x_mm": round(bx, 3),
                "y_mm": round(by, 3),
                "depth_mm": d,
                "role": "optional-center-touchstop-default-empty" if bx == 0.0 else "corner",
            }
            for bx, by, d in all_bumpon_centres_world()
        ],
        "bumpon_pocket_d_mm": top.POCKET_D,
        "bumpon_corner_depth_mm": BUMPON_D,
        "bumpon_center_depth_mm": BUMPON_CENTER_D,
        "bumpon_center_touchstop_mm": BUMPON_CENTER_TOUCHSTOP_MM,
        "floor_dovetails": list(FLOOR_DOVETAILS),
        "dovetail_flank_deg": DOVETAIL_FLANK_DEG,
        "dovetail_tip_fillet_r_mm": DOVETAIL_TIP_FILLET_R,
        "dovetail_normal_xy_clear_mm": DOVETAIL_XY_CLEAR,
        "zlock_trapezoidal_key": dict(ZLOCK_SPEC),
        "rail_splines": list(RAIL_SPLINES),
        "chigiri_wedge_key": {**CHIGIRI_SPEC, "default_grade": default_key_grade, "grades": KEY_GRADES},
        "xform_to_print": bc.TO_PRINT.tolist(),
    }

    return PrinterOnlyBuildResult(
        parts={"core": core_w, "cheek-left": cheek_left_w, "cheek-right": cheek_right_w},
        keys_seated=keys_seated,
        key_variants_local=key_variants_local,
        zlock_key_local=zlock_key_local,
        zlock_plug_local=zlock_plug_local,
        metadata=metadata,
    )


def build_fit_coupon(built: PrinterOnlyBuildResult) -> CouponBuildResult:
    """Extract an expanded X2D dry-fit calibration coupon from exact `X = +104.0` seam & CANOT bore zones.

    Contains:
      - `coupon-front-core` + `coupon-front-cheek`: front rail spline + front 35-deg ramped dovetail
        (`Y_w = 108.0`) + complete 45-deg Z-lock channel & tapered drop-in entry window (`Y_w = 122.3`).
      - `coupon-rear-core` + `coupon-rear-cheek`: 1:14 tapered Chigiri pocket (`Y_w = 167.0`) +
        rear rail alignment spline (`Y_w = 191.2`).
      - `coupon-canot-lug`: 1 real volcano-relieved `CANOT M2 OD3.5xL3` insert bore from `FL` catch.
      - All 3 labeled Chigiri wedge keys (`-`, `0`, `+`), 1x Z-lock key, and 1x Z-lock filler plug.
    """
    core_p = built.parts["core"].transform(bc.TO_PRINT)
    cheek_p = built.parts["cheek-left"].transform(bc.TO_PRINT)

    def _crop(part_p: md.Manifold, b: dict[str, float]) -> md.Manifold:
        yp_lo = min(bc.print_y(b["yw_min"]), bc.print_y(b["yw_max"]))
        yp_hi = max(bc.print_y(b["yw_min"]), bc.print_y(b["yw_max"]))
        return part_p ^ _box(b["x_min"], yp_lo, b["x_max"], yp_hi, -5.0, 40.0)

    bf = COUPON_BOUNDS_WORLD["front_seam"]
    br = COUPON_BOUNDS_WORLD["rear_seam"]
    bc_lug = COUPON_BOUNDS_WORLD["canot_lug"]

    return CouponBuildResult(
        parts={
            "coupon-front-core": bc.from_print(_crop(core_p, bf)),
            "coupon-front-cheek": bc.from_print(_crop(cheek_p, bf)),
            "coupon-rear-core": bc.from_print(_crop(core_p, br)),
            "coupon-rear-cheek": bc.from_print(_crop(cheek_p, br)),
            "coupon-canot-lug": bc.from_print(_crop(core_p, bc_lug)),
        },
        keys_local=dict(built.key_variants_local),
        zlock_key_local=built.zlock_key_local,
        zlock_plug_local=built.zlock_plug_local,
        metadata={
            "purpose": "Expanded X2D dry-fit coupon (front/rear splines, 35-deg dovetail, Z-lock+plug, 1:14 Chigiri 3-grades, CANOT M2 bore)",
            "seam_x_mm": +SEAM_X_ABS,
            "crops_world_mm": COUPON_BOUNDS_WORLD,
            "included_features": [
                "Front rail alignment spline + Y_w=108.0 35-deg ramped blind dovetail (0.10 mm normal clear, R0.50 head fillet)",
                "Y_w=122.3 X-sliding 45-deg trapezoidal Z-lock channel, open-top 1:16 entry window, Z-lock key & filler plug",
                "Y_w=167.0 1:14 tapered Chigiri butterfly pocket (1.40 mm solid PEI floor, 1.60 mm stroke reserve) + rear rail spline",
                "Real FL-catch CANOT M2 OD3.5xL3 volcano-relieved heat-set insert test lug",
                "3x labeled Chigiri wedge keys: '-' (+0.06 mm), '0' (+0.02 mm), '+' (-0.02 mm)",
            ],
        },
    )


def _bed_seam_spec(
    mesh_placed: trimesh.Trimesh,
    mesh_orig_print: trimesh.Trimesh,
    seam_defs: list[tuple[float, float]],
) -> dict[str, Any]:
    """Compute exact bed-space seam wall planes and joinery exclusion zones for `paint_seam`."""
    tx = float(mesh_placed.bounds[0][0] - mesh_orig_print.bounds[0][0])
    ty = float(mesh_placed.bounds[0][1] - mesh_orig_print.bounds[0][1])
    seams_bed = [(sx + tx, n_sign) for sx, n_sign in seam_defs]
    # Exact bed-space Y centers of joinery features where Z-seams are strictly blocked
    yp_ch = bc.print_y(CHIGIRI_SPEC["yw"]) + ty
    yp_zl = bc.print_y(ZLOCK_SPEC["yw"]) + ty
    yp_dts = [bc.print_y(dt["yw"]) + ty for dt in FLOOR_DOVETAILS]
    return {
        "seams_bed": seams_bed,
        "yp_chigiri": yp_ch,
        "yp_zlock": yp_zl,
        "yp_dovetails": yp_dts,
        "block_all_outer": True,
    }


def place_single_plate_hot_center(
    core_tm: trimesh.Trimesh,
    cheek_right_tm: trimesh.Trimesh,
    cheek_left_tm: trimesh.Trimesh,
    key_nom_tm: trimesh.Trimesh,
    key_tight_tm: trimesh.Trimesh,
    zlock_key_tm: trimesh.Trimesh,
    zlock_plug_tm: trimesh.Trimesh,
    *,
    y_gap: float = 10.0,
    x_gap: float = 13.0,
    x_center: float = 135.5,
    bed_y: float = 256.0,
    core_orig_print: trimesh.Trimesh | None = None,
    cheek_right_orig_print: trimesh.Trimesh | None = None,
    cheek_left_orig_print: trimesh.Trimesh | None = None,
) -> list[tuple[str, trimesh.Trimesh, dict[str, Any] | None]]:
    """Arrange all 11 parts (Core + 2 Cheeks + 4 Chigiri + 2 Z-Lock Keys + 2 Z-Lock Plugs) on ONE X2D plate.

    All 3 housing parts keep identical 0-deg rotation so Textured PEI grain & cooling fan sheen
    match across both `X = +-104.0` seams. Keys and Z-locks nest cleanly in two columns between cheeks.
    """
    core_h = float(core_tm.bounds[1][1] - core_tm.bounds[0][1])
    cheek_h = max(
        float(cheek_right_tm.bounds[1][1] - cheek_right_tm.bounds[0][1]),
        float(cheek_left_tm.bounds[1][1] - cheek_left_tm.bounds[0][1]),
    )
    tot_h = core_h + y_gap + cheek_h
    y_row0 = (bed_y - tot_h) / 2.0
    y_row1 = y_row0 + core_h + y_gap

    placed: list[tuple[str, trimesh.Trimesh, dict[str, Any] | None]] = []

    def _put(
        name: str,
        m: trimesh.Trimesh,
        x_left: float,
        y_bot: float,
        orig_p: trimesh.Trimesh | None = None,
        seam_defs: list[tuple[float, float]] | None = None,
    ) -> None:
        mc = m.copy()
        (x0, y0, z0), _ = mc.bounds
        mc.apply_translation([x_left - x0, y_bot - y0, -z0])
        spec_s = _bed_seam_spec(mc, orig_p, seam_defs) if (orig_p is not None and seam_defs) else None
        placed.append((name, mc, spec_s))

    # Row 0: Core centered at x_center (BOTH -104 and +104 flat seam faces enforced!)
    core_w = float(core_tm.bounds[1][0] - core_tm.bounds[0][0])
    _put(
        "Core",
        core_tm,
        x_center - core_w / 2.0,
        y_row0,
        core_orig_print or core_tm,
        [(-SEAM_X_ABS, -1.0), (+SEAM_X_ABS, +1.0)],
    )

    # Row 1: CheekRight | Col A (4x Chigiri keys) | Col B (2x Z-Lock keys + 2x Z-Lock plugs) | CheekLeft
    w_cr = float(cheek_right_tm.bounds[1][0] - cheek_right_tm.bounds[0][0])
    w_cl = float(cheek_left_tm.bounds[1][0] - cheek_left_tm.bounds[0][0])
    w_ch = float(key_nom_tm.bounds[1][0] - key_nom_tm.bounds[0][0])
    h_ch = float(key_nom_tm.bounds[1][1] - key_nom_tm.bounds[0][1])
    w_zl = max(
        float(zlock_key_tm.bounds[1][0] - zlock_key_tm.bounds[0][0]),
        float(zlock_plug_tm.bounds[1][0] - zlock_plug_tm.bounds[0][0]),
    )
    h_zlk = float(zlock_key_tm.bounds[1][1] - zlock_key_tm.bounds[0][1])
    h_zlp = float(zlock_plug_tm.bounds[1][1] - zlock_plug_tm.bounds[0][1])

    row1_w = w_cr + x_gap + w_ch + x_gap + w_zl + x_gap + w_cl
    x_cr = x_center - row1_w / 2.0
    x_ch = x_cr + w_cr + x_gap
    x_zl = x_ch + w_ch + x_gap
    x_cl = x_zl + w_zl + x_gap

    _put("CheekRight", cheek_right_tm, x_cr, y_row1, cheek_right_orig_print or cheek_right_tm, [(-SEAM_X_ABS, +1.0)])
    _put("CheekLeft", cheek_left_tm, x_cl, y_row1, cheek_left_orig_print or cheek_left_tm, [(+SEAM_X_ABS, -1.0)])

    # Column A: 4x Chigiri keys (2x Nom '0' + 2x Tight '+')
    key_gap_y = 10.5
    ch_seq = [
        ("ChigiriNom_1", key_nom_tm),
        ("ChigiriNom_2", key_nom_tm),
        ("ChigiriTight_1", key_tight_tm),
        ("ChigiriTight_2", key_tight_tm),
    ]
    ch_stack_h = len(ch_seq) * h_ch + (len(ch_seq) - 1) * key_gap_y
    yk = y_row1 + (cheek_h - ch_stack_h) / 2.0
    for kname, km in ch_seq:
        _put(kname, km, x_ch, yk)
        yk += h_ch + key_gap_y

    # Column B: 2x Z-Lock keys + 2x Z-Lock retention plugs
    zl_seq = [
        ("ZLockKey_1", zlock_key_tm, h_zlk),
        ("ZLockKey_2", zlock_key_tm, h_zlk),
        ("ZLockPlug_1", zlock_plug_tm, h_zlp),
        ("ZLockPlug_2", zlock_plug_tm, h_zlp),
    ]
    zl_stack_h = sum(h for _, _, h in zl_seq) + (len(zl_seq) - 1) * key_gap_y
    yz = y_row1 + (cheek_h - zl_stack_h) / 2.0
    for zname, zm, zh in zl_seq:
        _put(zname, zm, x_zl, yz)
        yz += zh + key_gap_y

    return placed


def place_coupon_plate_hot_center(
    coupon_parts_print: dict[str, trimesh.Trimesh],
    keys_tm: dict[str, trimesh.Trimesh],
    zlock_key_tm: trimesh.Trimesh,
    zlock_plug_tm: trimesh.Trimesh,
    *,
    x_center: float = 135.5,
    y_center: float = 128.0,
) -> list[tuple[str, trimesh.Trimesh, dict[str, Any] | None]]:
    """Arrange the expanded calibration coupon (4 seam stubs + CANOT lug + 3 Chigiri + Z-lock + plug) in X2D hot center."""
    gap = 11.5
    fc = coupon_parts_print["coupon-front-core"]
    fch = coupon_parts_print["coupon-front-cheek"]
    rc = coupon_parts_print["coupon-rear-core"]
    rch = coupon_parts_print["coupon-rear-cheek"]
    lug = coupon_parts_print["coupon-canot-lug"]

    def _wh(m: trimesh.Trimesh) -> tuple[float, float]:
        return float(m.bounds[1][0] - m.bounds[0][0]), float(m.bounds[1][1] - m.bounds[0][1])

    w_fc, h_fc = _wh(fc)
    w_fch, h_fch = _wh(fch)
    w_rc, h_rc = _wh(rc)
    w_rch, h_rch = _wh(rch)
    w_lug, h_lug = _wh(lug)
    w_ch, h_ch = _wh(keys_tm["nom"])
    w_zlk, h_zlk = _wh(zlock_key_tm)
    w_zlp, h_zlp = _wh(zlock_plug_tm)

    # Row 0: FrontCore | FrontCheek | RearCore | RearCheek | CanotLug
    row0_items = [
        ("CouponFrontCore", fc, w_fc, [(+SEAM_X_ABS, +1.0)]),
        ("CouponFrontCheek", fch, w_fch, [(+SEAM_X_ABS, -1.0)]),
        ("CouponRearCore", rc, w_rc, [(+SEAM_X_ABS, +1.0)]),
        ("CouponRearCheek", rch, w_rch, [(+SEAM_X_ABS, -1.0)]),
        ("CouponCanotLug", lug, w_lug, None),
    ]
    row0_w = sum(w for _, _, w, _ in row0_items) + (len(row0_items) - 1) * gap
    row0_h = max(h_fc, h_fch, h_rc, h_rch, h_lug)

    # Row 1: KeyLoose | KeyNom | KeyTight | ZLockKey | ZLockPlug
    row1_items = [
        ("KeyLoose", keys_tm["loose"], w_ch),
        ("KeyNom", keys_tm["nom"], w_ch),
        ("KeyTight", keys_tm["tight"], w_ch),
        ("CouponZLockKey", zlock_key_tm, w_zlk),
        ("CouponZLockPlug", zlock_plug_tm, w_zlp),
    ]
    row1_w = sum(w for _, _, w in row1_items) + (len(row1_items) - 1) * gap
    row1_h = max(h_ch, h_zlk, h_zlp)

    tot_h = row0_h + gap + row1_h
    y0 = y_center - tot_h / 2.0
    y1 = y0 + row0_h + gap

    placed: list[tuple[str, trimesh.Trimesh, dict[str, Any] | None]] = []

    def _put(
        name: str,
        m: trimesh.Trimesh,
        xl: float,
        yb: float,
        seam_defs: list[tuple[float, float]] | None = None,
    ) -> None:
        mc = m.copy()
        (mx0, my0, mz0), _ = mc.bounds
        mc.apply_translation([xl - mx0, yb - my0, -mz0])
        spec_s = _bed_seam_spec(mc, m, seam_defs) if seam_defs else None
        placed.append((name, mc, spec_s))

    x_cur = x_center - row0_w / 2.0
    for name, m, w, sdefs in row0_items:
        _put(name, m, x_cur, y0, sdefs)
        x_cur += w + gap

    x_cur = x_center - row1_w / 2.0
    for name, m, w in row1_items:
        _put(name, m, x_cur, y1, None)
        x_cur += w + gap

    return placed


def write_single_object_painted_3mf(
    placed_parts: list[tuple[str, trimesh.Trimesh, dict[str, Any] | None]],
    out_3mf: Path,
    *,
    title: str = "Maru60 3pc-Core208-PrinterOnly (1-Plate X2D)",
    obj_name: str = "Maru60_PrinterOnly_SinglePlate",
) -> None:
    """Write a single-object `<object id="1">` 3MF with exact bed-space seam painting (prevents L1 brim overlap).

    Enforces `paint_seam="4"` STRICTLY on flat vertical mating seam walls (`|x - sx_bed| < 0.25 mm`,
    `nx * n_sign > 0.95`), and blocks `paint_seam="8"` on ALL outer visible exterior walls AND ALL
    joinery faces (dovetail tongues/sockets, Chigiri pockets, Z-lock channels, and rail splines).
    """
    v_lines: list[str] = []
    t_lines: list[str] = []
    v_off = 0

    for _, mesh, seam_spec in placed_parts:
        verts, faces = mesh.vertices, mesh.faces
        tc, tn = mesh.triangles_center, mesh.face_normals
        (x0, y0, _), (x1, y1, _) = mesh.bounds
        v_lines.extend(f'     <vertex x="{v[0]:.5f}" y="{v[1]:.5f}" z="{v[2]:.5f}"/>' for v in verts)
        for idx, f in enumerate(faces):
            attr = ""
            if isinstance(seam_spec, dict) and seam_spec.get("seams_bed"):
                cx, cy, _ = tc[idx]
                nx, _, nz = tn[idx]
                seams_bed = seam_spec["seams_bed"]

                # Enforce paint_seam="4" on ALL clean flat vertical mating seam triangles (|x - sx| < 0.20, normal || +-X)
                # By geometry, protruding dovetails/splines (|x-sx|>0.20), Chigiri curves (nx!=+-1), and Z-lock walls
                # (normal || +-Y) NEVER satisfy this predicate, so every joinery face is cleanly excluded!
                is_flat_seam = (
                    abs(nz) < 0.25
                    and (y0 + 1.5 < cy < y1 - 1.5)
                    and any(
                        abs(cx - sx_b) < 0.20 and (nx * n_sign) > 0.95
                        for sx_b, n_sign in seams_bed
                    )
                )

                # Block Z-seams on all non-flat joinery faces (dovetails, Chigiri, Z-lock, rail splines) & exterior walls
                near_any_seam = any(abs(cx - sx_b) < 11.5 for sx_b, _ in seams_bed)
                in_chigiri = abs(cy - seam_spec["yp_chigiri"]) < 9.5 and near_any_seam
                in_zlock = abs(cy - seam_spec["yp_zlock"]) < 8.0 and any(abs(cx - sx_b) < 28.0 for sx_b, _ in seams_bed)
                in_dovetail = any(abs(cy - yd) < 9.5 for yd in seam_spec["yp_dovetails"]) and any(
                    abs(cx - sx_b) < 6.0 for sx_b, _ in seams_bed
                )
                in_spline = (cy < y0 + 7.0 or cy > y1 - 7.0) and any(
                    abs(cx - sx_b) < 4.0 for sx_b, _ in seams_bed
                )

                # Block Z-seams on outer visible exterior perimeter walls (front, rear, outer cheek X)
                is_outer_x_min = (cx < x0 + 0.85) and not any(abs(x0 - sx_b) < 1.0 for sx_b, _ in seams_bed)
                is_outer_x_max = (cx > x1 - 0.85) and not any(abs(x1 - sx_b) < 1.0 for sx_b, _ in seams_bed)
                is_outer_vis = abs(nz) < 0.80 and (
                    cy < y0 + 0.85 or cy > y1 - 0.85 or is_outer_x_min or is_outer_x_max
                )

                if is_flat_seam:
                    attr = ' paint_seam="4"'
                elif is_outer_vis or in_chigiri or in_zlock or in_dovetail or in_spline:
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
