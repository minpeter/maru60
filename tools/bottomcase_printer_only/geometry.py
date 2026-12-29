"""CAD generator for Maru60 100% 3D-printer-only bottom case (`3pc-Core208-PrinterOnly`).

Architecture summary (zero extra hardware, zero glue, zero supports, 1-plate Bambu Lab X2D):
  - 3-piece symmetric transverse split at `X = +-104.0 mm`:
      * `core` (208.0 mm monolithic center) carries ALL 4 LUBAN 32 mm ball catches
        (`|X| <= 69.85 mm`), 100% of the spacebar span, and the optional 5th center bumpon
        with zero seam cuts in high-load zones.
      * `cheek-left` & `cheek-right` (42.05 mm each) complete the 292.1 mm width so all
        13 printed parts (3 housing modules + 4 Chigiri keys + 2 Z-lock keys + 4 Z-lock plugs)
        fit on ONE Bambu Lab X2D 256x256 plate at 0-deg parity.
  - Positive 6-DOF dry printed interlock across each `X = +-104.0` seam:
      1. Twin ramped blind-underside 35-deg sliding dovetails (`Y_w = 108.0` and `Y_w = 138.0`):
         46.4-deg self-supporting ramps above a 0.80 mm solid PEI floor, R0.50 head fillets,
         and uniform 0.10 mm Euclidean normal flank clearance -> straight hairline underside
         seam, zero overhangs, and positive compression stop under typing load.
      2. Front & rear rail vertical ramped alignment splines (`Y_w = 88.0` and `Y_w = 191.2`):
         self-supporting 47.2-deg vertical guides locking both long rail walls flush in Y.
      3. X-sliding 45-deg trapezoidal Z-lock key + 1:12 tapered retention filler plug (`Y_w = 122.3`):
         drops into a core entry window (`|X| in [76.0..95.0]`), slides outward across `|X| = 104.0`
         (`|X| in [95.0..113.0]`, 9.0 mm in core + 9.0 mm in cheek, `Z' = 1.76..4.56 mm` above a
         100% solid 1.64 mm / 10-layer unbroken PEI floor), and is captured against back-out by a
         drop-in 1:12 tapered filler plug (`-`, `0`, `+` grades; 0.96 mm stroke reserve). Includes
         dual top pull-back grip notches on the Z-lock key and a 1.4 mm stepped pry pocket on the
         plug for clean disassembly with a small hex key.
      4. Twin 1:14 (4.09-deg) tapered butterfly ("Chigiri") locking wedge keys (`Y_w = 167.0`,
         `X in [+-94.0..+-114.0]`, `Z' = 1.48 mm` exact 9-layer unbroken solid PEI floor, `1.52 mm`
         stroke reserve): outer `+-X` pocket end walls are relieved `+0.45 mm` so the 45-deg
         butterfly locking shoulders and `+-Y` flank walls contact while outer `+-X` end walls stay
         clear (`0.000 mm^3` outer end-wall push-apart, pulling Core and Cheeks strictly INWARD).
  - 5-foot 3M SJ5012 bumpon layout (all already-owned parts):
      * 4 stock corners (`X = +-130.0`, depth `1.50 mm`, 0.000 mm 7-foot coplanarity with v7.18 wrist rest).
      * Optional 5th center `3M SJ5012` pocket at `(X = 0.0, Y_w = 96.15)` collinear with the
        front bumpon row and wrist-rest center bumpon, recessed `1.80 mm` (`0.30 mm` nominal /
        `0.32 mm` 2-layer touch-stop at 0.16 mm layers; leave empty by default and install only
        if midspan flex is felt).
  - 47/48.5-deg tray-bottom-hugging chamfered lower skirt starting above a `0.36 mm` (2-layer)
    vertical base land -> `0.0 g` support, zero front-outer cheek overhang ledge, and `0.00 mm`
    bead-level Layer-2 outer wall overlap onto Layer-1 brim.
  - Staggered `0.40 mm`-deep recessed Z-seam relief troughs on `X = +-104.0` (non-overlapping Y
    for Core vs Cheeks) + inner cavity-wall seam painting -> `0` opposing Core/Cheek Z-seams on
    the mating plane, `0` exterior seams, and `0` joinery/shoulder seams on keys & plugs.
  - Expanded X2D calibration coupon covering front rail spline, front AND mid 35-deg dovetails,
    Z-lock channel + entry window + 3 filler plug grades (`-`, `0`, `+`), rear 1:14 pulling
    Chigiri pocket + 3 key grades (`-`, `0`, `+`), rear rail spline, full-depth corbelled USB-C
    bridge, and 1 real CANOT M2 insert bore test lug.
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

# Symmetric 3-piece split planes (208.0 mm monolithic core + 2x 42.05 mm cheeks)
SEAM_X_ABS = 104.0

# 47/48.5-degree self-supporting tray-bottom-hugging chamfered lower skirt above a 0.36 mm (L1+L2) vertical base land
SKIRT_CHAMFER_DEG = 47.0
SKIRT_SIDE_HUG_DEG = 48.5
SKIRT_BED_X_HALF = 141.70
SKIRT_BED_Y_REAR_PRINT = -184.60
BASE_LAND_Z_MM = 0.36  # Exact L1 (0.20) + L2 (0.16) vertical land -> 0.00 mm bead-level L2 brim overlap!

# Staggered recessed Z-seam relief troughs on X = +-104.0 (0.40 mm deep x 2.0 mm wide, non-overlapping Y!)
# Core and Cheek seams sit >= 4.0 mm apart in Y and 0.40 mm recessed below the flush mating plane.
SEAM_RELIEF_DEPTH_MM = 0.40
SEAM_RELIEF_HALF_W_MM = 1.00
SEAM_RELIEF_YW: dict[str, tuple[float, ...]] = {
    "core":  (98.5, 155.5, 179.0),
    "cheek": (94.5, 151.0, 183.0),
}
VGROOVE_HALF_W_MM = 0.25  # Crisp 0.25 mm V-groove shadow reveal preserving >= 1.90 mm rail spline outer wall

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

# X-sliding 45-deg trapezoidal Z-lock key + 1:12 tapered retention filler plug @ Y_w = 122.3
# Locks cheeks positively in -Z' against gasket push & top-case lift with 0.0 mm^2 <45-deg overhangs!
# slot_z_bot = 1.64 mm (exact L10 = 0.20 + 9*0.16) -> 100% solid 10-layer PEI floor (0 sparse infill layers!),
# thicker cheek roof above Z-lock (+0.64 mm), and 0.96 mm filler plug stroke reserve (double Wave 3!).
ZLOCK_SPEC: dict[str, float] = {
    "yw": 122.3,
    "key_len": 18.00,           # Seated |X| in [95.0..113.0] -> 9.0 mm in core + 9.0 mm in cheek
    "seat_x_in": 95.00,         # Inner end of seated Z-lock key (at |X| = 95.0)
    "seat_x_out": 113.00,       # Outer end of seated Z-lock key (at |X| = 113.0)
    "slot_x_out": 113.30,       # Blind stop wall inside cheek (+0.30 mm end clearance)
    "entry_x_in": 76.00,        # Inner end of open-top core drop-in window (19.00 mm long -> 1.0 mm lead-in; clears LUBAN pocket by 6.15 mm / body by 6.45 mm)
    "entry_x_out": 95.00,       # Transition plane from open-top entry window to 45-deg slot
    "z_key_bot": 1.76,          # Seated key bottom Z' (0.12 mm above 1.64 mm solid 10-layer PEI floor)
    "z_key_top": 4.56,          # Seated key top Z' (height = 2.80 mm; >= 1.77 mm below cavity floor)
    "slot_z_bot": 1.64,         # Exact Layer 10 (0.20 + 9*0.16) -> 100% solid 10-layer PEI floor (zero sparse infill!)
    "w_bot_half": 5.40,         # Key bottom half-width (10.80 mm total; 45-deg slopes to 5.20 mm top)
    "w_top_half": 2.60,         # Key top half-width (5.40 - 2.80 = 2.60 mm -> exact 45.0 deg slopes)
    "normal_clear": 0.12,       # Uniform 0.12 mm normal clearance on 45-deg slopes & bottom
    "chamfer_bot": 0.32,        # 2-layer 45-deg lead-in bevel starting ABOVE 0.36 mm vertical base land on plug
    "entry_taper_ratio": 12.0,  # 1:12 (4.76 deg) self-locking Morse draft on entry window walls
    "plug_x_in": 76.25,         # Seated filler plug |X| in [76.25..94.80] (18.55 mm long; 0.20 mm gap to key)
    "plug_x_out": 94.80,
    "plug_z_bot": 2.60,         # 0.96 mm stroke reserve above 1.64 mm solid floor -> closes 0.080 mm/wall before bottoming!
    "plug_z_top": 5.48,         # h = 2.88 mm (0.85 mm below cavity floor 6.33 mm; 2.14 mm below PCB+0.8)
    "plug_xy_clear": 0.01,      # Nominal grade '0' gap @ Z'=2.60 -> contacts side walls at -0.12 mm (0.84 mm reserve left!)
    "mark_depth": 0.48,         # 3-layer debossed grade mark on filler plug top face
}

# Three Z-lock filler plug clearance grades (+-0.04 mm spread around nominal; all wedge well before 0.96 mm stroke!)
PLUG_GRADES: dict[str, dict[str, Any]] = {
    "loose": {"symbol": "-", "clear_mm": 0.05, "label": "Loose (- / +0.05 mm @ ref, locks -0.60 mm, 0.36 mm reserve)"},
    "nom":   {"symbol": "0", "clear_mm": 0.01, "label": "Nominal (0 / +0.01 mm @ ref, locks -0.12 mm, 0.84 mm reserve)"},
    "tight": {"symbol": "+", "clear_mm": -0.03, "label": "Tight (+ / -0.03 mm @ ref, locks +0.36 mm proud, 1.32 mm reserve)"},
}

# Front & rear rail vertical ramped alignment splines:
# - Core tongues terminate cleanly at exact layer boundaries BELOW CAP_SEAT_ZP (z_tongue_top = 9.16 / 19.88 mm)
# - Rear spline Y at [-192.05..-189.70] clears CAP_SEAT_ZP inner wall cleanly at L128 (0 sliver!)
#   while maintaining >= 1.65 mm outer rail wall thickness even at the V-groove apex.
RAIL_SPLINES: tuple[dict[str, float], ...] = (
    {
        "name": "front-rail-spline",
        "yp_min": -88.67,
        "yp_max": -86.27,
        "z_ramp_start": 1.60,
        "z_tongue_top": 9.16,   # Exact Layer 57 below CAP_SEAT_ZP -> crisp flat tongue top, zero slivers
        "z_top": 25.00,         # Open-top cheek socket for 0.000 mm^3 core -Z' vertical drop
        "proj": 2.40,
        "tip_taper": 0.12,
        "xy_clear": 0.12,
        "z_clear": 0.12,
        "ramp_slope": 1.08,     # 47.2 deg -> self-supporting
    },
    {
        "name": "rear-rail-spline",
        "yp_min": -192.05,
        "yp_max": -189.70,
        "z_ramp_start": 11.60,
        "z_tongue_top": 19.88,  # Exact Layer 124 below CAP_SEAT_ZP -> crisp flat tongue top, zero Z'=20.52 sliver!
        "z_top": 25.00,         # Open-top cheek socket for 0.000 mm^3 core -Z' vertical drop
        "proj": 2.40,
        "tip_taper": 0.12,
        "xy_clear": 0.12,
        "z_clear": 0.12,
        "ramp_slope": 1.08,     # 47.2 deg -> self-supporting
    },
)

# USB-C printability hardening (P1-D + P2-1 + Wave 5 P1-1):
# - Print-horizontal bridge ceiling at Z_p = 20.04 mm (exact Layer 125 = 0.20 + 124*0.16!) so the first
#   bridging layer is Layer 126 (z_mid = 20.12 mm), strictly BELOW cap[3]'s cutout notch on the left pillar.
#   Paired with `bridge_angle = "0"` and `top_one_wall_type = "not apply"`, EVERY Overhang wall (10/10) and
#   Bridge infill strand runs straight pillar-to-pillar along X with ZERO mid-air U-turns and ZERO 250 mm/s Gap infill!
# - Full-depth 1.00 mm x 45-deg upper-corner corbels across `usb_open_y .. Y_BACK` (12.75 mm flat ceiling >
#   12.35 mm USB plug width -> zero corbel encroachment; 0.469 mm exact vertical & 3D shortest plug clearance;
#   1.58..2.31 mm / 10-14 solid layers bridge thickness).
# - 45-deg lower outlet lip chamfer (starting at print Yp=-194.20) eliminates 0.06..0.33 mm feather knife-edge.
USB_BRIDGE_BOTTOM_ZP_PO = 11.55
USB_ROOF_PRINT_ZP = 20.04
USB_ROOF_CORBEL_MM = 1.00
USB_LIP_CHAMFER_YP_START = -194.20

# 1:14 (4.09 deg) tapered 45-deg stepped butterfly ("Chigiri") locking wedge key @ Y_w = 167.0
# P1-B: pocket outer +-X end walls are relieved +0.45 mm so ONLY the 45-deg locking shoulders contact on press-in,
# pulling Core and Cheeks strictly INWARD toward each other (zero outward end-wall push-apart!).
# P2-3: pocket_floor_z = 1.48 mm aligns to exact Layer 9 (0.20 + 8*0.16) -> 100% solid 9-layer floor, 1.52 mm stroke reserve.
CHIGIRI_SPEC: dict[str, float] = {
    "yw": 167.0,
    "half_len": 10.00,            # Key X spans [seam-10.0..seam+10.0] = 20.0 mm
    "pocket_end_relief_mm": 0.45, # Pocket X spans +-10.45 mm (0.45 mm end relief -> pure inward shoulder clamping!)
    "waist_half": 3.00,           # 6.00 mm solid waist spanning X = +-104.0
    "waist_half_len": 3.20,       # Flat neck across |u| <= 3.20 mm, then crisp 45-deg locking shoulders!
    "end_half": 6.20,             # 12.40 mm flared wings -> 45-deg butterfly shoulders
    "corner_r": 1.00,             # Rounded corners eliminate slicer bulge & stress risers
    "taper_ratio": 14.0,          # 1:14 (4.09 deg) self-locking Morse taper (tan 4.09 = 0.071 << mu_PLA ~0.25)
    "pocket_floor_z": 1.48,       # Exact Layer 9 (0.20 + 8*0.16) solid PEI floor -> 1.52 mm stroke reserve before bottoming!
    "key_seated_z0": 3.00,        # Nominal reference Z' (1.52 mm stroke closes 0.109 mm/wall before floor contact)
    "key_height": 6.80,           # Nominal seated top Z' = 9.80 mm (clears PCB+0.8 by ~1.66 mm even at '+' +0.28 mm proud)
    "chamfer_bot": 0.36,          # 45-deg lead-in flare starting ABOVE 0.36 mm vertical base land (0.00 mm L2 brim overlap!)
    "mark_depth": 0.48,           # 3-layer crisp debossed size symbol on top face
}

# Three key clearance grades (per-wall XY clearance relative to pocket at nominal z_ref = 3.00 mm)
# All three grades wedge solidly against the 45-deg pulling shoulders well before bottoming on the 1.48 mm floor:
#   loose (+0.06 mm) -> contacts at -0.84 mm drop (0.68 mm reserve)
#   nom   (+0.02 mm) -> contacts at -0.28 mm drop (1.24 mm reserve)
#   tight (-0.02 mm) -> contacts at +0.28 mm proud (1.80 mm reserve, clears PCB+0.8 by ~1.66 mm)
KEY_GRADES: dict[str, dict[str, Any]] = {
    "loose": {"symbol": "-", "clear_mm": 0.06, "label": "Loose (- / +0.06 mm @ ref, locks -0.84 mm)"},
    "nom":   {"symbol": "0", "clear_mm": 0.02, "label": "Nominal (0 / +0.02 mm @ ref, locks -0.28 mm)"},
    "tight": {"symbol": "+", "clear_mm": -0.02, "label": "Tight (+ / -0.02 mm @ ref, locks +0.28 mm proud)"},
}

# Expanded X2D calibration coupon crops around X = +104.0 + FL outer CANOT M2 insert bore + real USB-C bridge
# Front seam now spans Y_w = 82..149 mm so it tests BOTH front (108) AND mid (138) 35-deg dovetails + Z-lock!
COUPON_BOUNDS_WORLD: dict[str, dict[str, float]] = {
    "front_seam": {"x_min": 70.0, "x_max": 118.0, "yw_min": 82.0, "yw_max": 149.0},
    "rear_seam":  {"x_min": 89.0, "x_max": 136.0, "yw_min": 156.0, "yw_max": 196.5},
    "canot_lug":  {"x_min": 59.5, "x_max": 71.0,  "yw_min": 81.5,  "yw_max": 92.5},
}


@dataclass
class PrinterOnlyBuildResult:
    parts: dict[str, md.Manifold]
    keys_seated: dict[str, md.Manifold]
    key_variants_local: dict[str, md.Manifold]
    zlock_key_local: md.Manifold
    zlock_plug_local: md.Manifold
    zlock_plug_variants_local: dict[str, md.Manifold]
    metadata: dict[str, Any]


@dataclass
class CouponBuildResult:
    parts: dict[str, md.Manifold]
    keys_local: dict[str, md.Manifold]
    zlock_key_local: md.Manifold
    zlock_plug_local: md.Manifold
    zlock_plug_variants_local: dict[str, md.Manifold]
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

    # Hardened v7.18 6095-trimode USB-C slot, pocket, rail notch, and 45-deg corbelled arch bridge (P2-2)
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
    usb_bridge_bot = USB_BRIDGE_BOTTOM_ZP_PO
    cuts.append(bc.prism(rail_notch, usb_bridge_bot, bc.USB_TUNNEL_FLOOR_ZP))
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
    # P1-D + Wave 5 P1-1: Print-horizontal USB-C arch ceiling at exact Layer 125 (`Z_p = 20.04 mm`) with unbroken
    # full-depth 1.00 mm x 45-deg self-supporting upper-corner corbels across `usb_open_y .. Y_BACK` -> Layer 126
    # bridges strictly below cap[3] with 100% straight pillar-to-pillar Overhang wall & X-Bridge strands (0 U-turns!).
    c_corb = USB_ROOF_CORBEL_MM
    zp_ceil = USB_ROOF_PRINT_ZP
    ux0, ux1 = usb_x - usb_w / 2, usb_x + usb_w / 2
    arch_p = orient(
        sg.Polygon([
            (ux0 + c_corb, zp_ceil),
            (ux1 - c_corb, zp_ceil),
            (ux1, zp_ceil - c_corb),
            (ux1, 9.0),
            (ux0, 9.0),
            (ux0, zp_ceil - c_corb),
        ]),
        sign=1.0,
    )
    arch_coords = [[float(x), float(z)] for x, z in list(arch_p.exterior.coords)[:-1]]
    opening_p = md.Manifold.extrude(md.CrossSection([arch_coords]), 14.0).rotate([90, 0, 0]).translate([0.0, -185.0, 0.0])
    bridge_p = (
        md.Manifold.cube([usb_w + 1.6, 14.0, 23.5 - (zp_ceil - c_corb - 0.5)])
        .translate([ux0 - 0.8, -199.0, zp_ceil - c_corb - 0.5])
        - opening_p
    )
    bridge = bc.from_print(bridge_p) ^ bc.prism(
        sg.box(ux0 - 0.8, usb_open_y, ux1 + 0.8, bc.Y_BACK),
        bc.Z_RIM_TOP,
        22.0,
    )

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
    """Replace sharp lower overhang ledges below `tray_bottom_plane()` with 47/48.5-deg chamfers above a 0.36 mm vertical land.

    P1-C: Starting all lower skirt chamfers at `Z' = BASE_LAND_Z_MM` (`0.36 mm` = exact L1 + L2) keeps the
    Layer-1 and Layer-2 outer perimeter strictly vertical so Layer-2 outer walls NEVER step out over Layer-1's
    brim (`0.00 mm` bead-level L2-over-brim overlap across Core, CheekLeft, and CheekRight).
    """
    from maru60.mesh_io import slice_material

    z_land = BASE_LAND_Z_MM
    rail_poly_w = orient(bc.plate_box(*bc.RIM_P, r=bc.RIM_CORNER_R).buffer(-0.02, quad_segs=24))
    sub_skirt_w = bc.prism(rail_poly_w, bc.TRAY_BOTTOM_ZP - 0.05, bc.desk_zp(bc.Y_BACK) + 3.0)
    sub_skirt_p = sub_skirt_w.transform(bc.TO_PRINT).trim_by_plane([0.0, 0.0, 1.0], 0.0)

    ang = math.radians(SKIRT_CHAMFER_DEG)
    ca, sa = math.cos(ang), math.sin(ang)
    d2 = math.sqrt(0.5)
    # Shift chamfer planes up by +z_land along Z' so chamfers begin cleanly at Z' = 0.36 mm!
    c_off_r = (-sa * d2) * (+140.5) + (sa * d2) * (-183.4) + ca * z_land
    c_off_l = (+sa * d2) * (-140.5) + (sa * d2) * (-183.4) + ca * z_land

    base_skirt_p = sub_skirt_p.trim_by_plane([-sa, 0.0, ca], -sa * SKIRT_BED_X_HALF + ca * z_land)
    base_skirt_p = base_skirt_p.trim_by_plane([+sa, 0.0, ca], -sa * SKIRT_BED_X_HALF + ca * z_land)
    base_skirt_p = base_skirt_p.trim_by_plane([0.0, +sa, ca], sa * SKIRT_BED_Y_REAR_PRINT + ca * z_land)
    base_skirt_p = base_skirt_p.trim_by_plane([-sa * d2, +sa * d2, ca], c_off_r)
    base_skirt_p = base_skirt_p.trim_by_plane([+sa * d2, +sa * d2, ca], c_off_l)

    # Side tray-bottom-hugging 48.5-deg planes anchored along tray_bottom_plane() at |X| = x_rim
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
    hug_p = hug_p.trim_by_plane([0.0, +sa, ca], sa * SKIRT_BED_Y_REAR_PRINT + ca * z_land)
    hug_p = hug_p.trim_by_plane([-sa * d2, +sa * d2, ca], c_off_r)
    hug_p = hug_p.trim_by_plane([+sa * d2, +sa * d2, ca], c_off_l)

    # Keep strictly below tray_bottom_plane() (+0.05 mm upward overlap into tray for clean boolean union)
    n_tb, d_tb = bc.tray_bottom_plane()
    sub_skirt_w_clean = (base_skirt_p + hug_p).transform(bc.FROM_PRINT).trim_by_plane(
        [-n_tb[0], -n_tb[1], -n_tb[2]],
        -d_tb - 0.05,
    )
    combined_p = (body_w + sub_skirt_w_clean).transform(bc.TO_PRINT)

    # Replace the bottom z_land (0..0.36 mm) with a strictly vertical extrusion of the exact Z' = 0.36 mm cross-section!
    # Also intersect with Z' = 0.01 cross-section? No: at Z' = 0.36, the footprint is slightly wider only on the
    # 47/48.5-deg chamfered rear/side skirt, while front edge (Y_FRONT tilted 6 deg) is slightly inward -> taking
    # the exact Z' = z_land + 0.02 slice makes L1 and L2 100% identical & vertical on ALL 4 sides (rear, sides, AND front)!
    sl_land = slice_material(combined_p, z_land + 0.02)
    land_polys = [orient(g, sign=1.0) for g in (sl_land.geoms if hasattr(sl_land, "geoms") else [sl_land]) if g.area > 1.0]
    assert len(land_polys) == 1, f"Expected single base land polygon at Z'={z_land}: got {len(land_polys)}"
    # Extrude vertical land from Z' = 0.00 to z_land + 0.04 and join with upper body clipped at Z' = z_land
    land_cs = _ccw_cs([[float(x), float(y)] for x, y in list(land_polys[0].exterior.coords)[:-1]])
    land_prism_p = md.Manifold.extrude(land_cs, z_land + 0.04)
    upper_p = combined_p.trim_by_plane([0.0, 0.0, 1.0], z_land)
    return (
        (upper_p + land_prism_p)
        .trim_by_plane([0.0, 0.0, 1.0], 0.001)
        .transform(bc.FROM_PRINT)
    )


def _chigiri_base_poly(*, half_len_extra: float = 0.0) -> sg.Polygon:
    """Canonical 2D 45-deg stepped butterfly ("Chigiri") outline centered at (0, 0) with print-friendly fillets.

    Pass `half_len_extra > 0` for the pocket so ONLY the outer `+-X` end walls are relieved outward while
    the 45-deg butterfly locking shoulders (`|x| in [3.20..6.40]`) and waist remain identical -> 100% inward pull!
    """
    L = CHIGIRI_SPEC["half_len"] + half_len_extra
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
    """Sample a closed CCW polygon boundary at uniform arc-length fractions starting at exact `(x_max, 0.0)`."""
    ring = orient(poly, sign=1.0).exterior
    # Anchor arc-length parameter s=0 at the exact +X ray intersection (y=0, x>0) -> zero loft twist!
    hit = ring.intersection(sg.LineString([(0.0, 0.0), (100.0, 0.0)]))
    if hit.geom_type == "Point":
        p_start = hit
    else:
        p_start = sg.Point(float(poly.bounds[2]), 0.0)
    s0 = float(ring.project(p_start))
    total_len = float(ring.length)
    pts = np.array(
        [ring.interpolate((s0 + i / n_pts * total_len) % total_len).coords[0] for i in range(n_pts)],
        dtype=np.float64,
    )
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
    """Tapered 1:14 open-top Chigiri butterfly pocket in print frame centered at `(seam_x, print_y(167.0))`.

    P1-B: Uses the exact same `_chigiri_base_poly(0.0)` loft parameterization as the key for bit-exact
    45-deg locking shoulder parity (0.000 mm^3 seated collision), then unions two clean non-coplanar
    1:14 tapered outer end-relief pockets (`|x| in [7.50..10.45]`, `+0.05 mm` Y relief) so pressing the
    key engages ONLY the inward-pulling 45-deg locking shoulders and waist (`100%` inward clamping pull,
    `0.000 mm^3` outer end-wall push-apart!).
    """
    base_poly = _chigiri_base_poly(half_len_extra=0.0)
    z_floor = CHIGIRI_SPEC["pocket_floor_z"]
    z_ref = CHIGIRI_SPEC["key_seated_z0"]
    h_key = CHIGIRI_SPEC["key_height"]
    c_bot = CHIGIRI_SPEC["chamfer_bot"]
    taper = CHIGIRI_SPEC["taper_ratio"]
    relief = CHIGIRI_SPEC["pocket_end_relief_mm"]
    L = CHIGIRI_SPEC["half_len"]
    we = CHIGIRI_SPEC["end_half"]
    r = CHIGIRI_SPEC["corner_r"]

    z_knots = [z_floor, z_ref, z_ref + BASE_LAND_Z_MM + c_bot, z_ref + h_key * 0.5, z_ref + h_key, z_ref + h_key + 3.0, 18.0]
    sections = [(z, (z - z_ref) / taper) for z in z_knots]
    pocket_exact = _loft_offset_poly(base_poly, sections, n_pts=160)

    # Non-coplanar 1:14 tapered outer end-relief pockets (+0.45 mm in X, +0.05 mm in Y, centered at +-xc_cap)
    # Strictly outside the 45-deg shoulders (|x| >= 7.60 > fl=6.40) and non-coplanar with pocket_exact -> clean manifold!
    x_in = 7.60
    x_out = L + relief  # 10.45 mm
    xc_cap = 0.5 * (x_in + x_out)
    hx_cap = 0.5 * (x_out - x_in)
    cap_base = orient(
        sg.box(-hx_cap, -(we + 0.05), +hx_cap, +(we + 0.05)).buffer(-r, join_style=2).buffer(r, quad_segs=10),
        sign=1.0,
    )
    cap_sections = [(z - 0.005 if i == 0 else z + 0.01 if i == len(z_knots) - 1 else z, (z - z_ref) / taper) for i, z in enumerate(z_knots)]
    cap_loft = _loft_offset_poly(cap_base, cap_sections, n_pts=96)
    pocket = pocket_exact + cap_loft.translate([+xc_cap, 0.0, 0.0]) + cap_loft.translate([-xc_cap, 0.0, 0.0])
    yp_c = bc.print_y(CHIGIRI_SPEC["yw"])
    return pocket.translate([seam_x, yp_c, 0.0])


def make_chigiri_key_local(grade: str) -> md.Manifold:
    """Build one tapered Chigiri butterfly locking key in its print frame (`Z in [0, key_height]`).

    Includes:
      - P1-C: 0.36 mm (L1+L2) vertical inset base land (`0.00 mm` L2 brim overlap!), followed by a
        45-deg self-supporting lead-in flare (`Z = 0.36..0.72 mm`) onto the 1:14 Morse taper wall
      - P2-2: Crisp 2.2 x 4.0 x 1.60 mm stepped end pry pocket (zero knife-edge; lift with small hex key)
      - 3-layer debossed grade symbol (`-`, `0`, `+`) on the top face
    """
    spec_g = KEY_GRADES[grade]
    clear = float(spec_g["clear_mm"])
    h_key = CHIGIRI_SPEC["key_height"]
    taper = CHIGIRI_SPEC["taper_ratio"]
    z_land = BASE_LAND_Z_MM
    c_bot = CHIGIRI_SPEC["chamfer_bot"]
    z_flare_top = round(z_land + c_bot, 4)  # 0.72 mm
    off_flare_top = (z_flare_top / taper) - clear
    off_base = off_flare_top - c_bot        # exact 45-deg upward flare from Z=0.36 to Z=0.72!

    base_poly = _chigiri_base_poly(half_len_extra=0.0)
    sections = [
        (0.0, off_base),
        (z_land, off_base),
        (z_flare_top, off_flare_top),
        (h_key * 0.5, (h_key * 0.5 / taper) - clear),
        (h_key, (h_key / taper) - clear),
    ]
    key = _loft_offset_poly(base_poly, sections, n_pts=160)

    # Top-face debossed grade mark (`-`, `0`, `+`) + P2-2 clean stepped pry pocket at +X end (no razor lip!)
    mark = _debossed_grade_mark(spec_g["symbol"], h_key, CHIGIRI_SPEC["mark_depth"])
    L = CHIGIRI_SPEC["half_len"]
    pry_step = _box(L - 1.90, -2.00, L + 1.50, +2.00, h_key - 1.60, h_key + 0.50)
    return key - mark - pry_step


def make_zlock_key_local() -> md.Manifold:
    """Build one X-sliding 45-deg trapezoidal Z-lock key in local print frame (`X in [-L/2..+L/2], Z in [0..h]`).

    P1-C: Pure inward-tapering 45-deg trapezoid starting directly from Z=0 (`w_bot = 5.40 -> w_top = 2.60`)
    with vertical +-X ends at Z=0..0.36 so L2 stays strictly INSIDE L1 (`0.00 mm` L2 brim overlap!).
    P2-1: Dual transverse top pull-back grip notches (`1.60 x 0.85 mm`) accessible through the open top slot
    so a small hex key / flathead slides the key back 18 mm into the entry window cleanly for disassembly.
    """
    zs = ZLOCK_SPEC
    L = zs["key_len"]
    wb = zs["w_bot_half"]
    wt = zs["w_top_half"]
    h = round(zs["z_key_top"] - zs["z_key_bot"], 4)  # 2.80 mm

    # Pure inward-tapering 45-deg trapezoid (L2 width < L1 width -> zero brim overhang!)
    yz_pts = [
        [-wb, 0.0],
        [+wb, 0.0],
        [+wt, h],
        [-wt, h],
    ]
    prism_z = md.Manifold.extrude(_ccw_cs(yz_pts), L).translate([0.0, 0.0, -L / 2.0])
    rot_mat = [
        [0.0, 0.0, 1.0, 0.0],
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
    ]
    key = prism_z.transform(rot_mat)
    # Upper-edge 0.45 mm end-entry chamfers only (no bottom undercut -> zero L2 brim overhang!)
    for sx in (-1.0, +1.0):
        key = key.trim_by_plane([-sx * math.sqrt(0.5), 0.0, -math.sqrt(0.5)], -math.sqrt(0.5) * (L / 2.0 + h - 0.45))

    # P2-1: Two crisp transverse pull-back grip notches across the exposed top face (x = -4.2 and +0.5 mm)
    grip_cuts = [
        _box(xg - 0.80, -wb - 1.0, xg + 0.80, +wb + 1.0, h - 0.85, h + 0.50)
        for xg in (-4.2, +0.5)
    ]
    return key - md.Manifold.batch_boolean(grip_cuts, md.OpType.Add)


def make_zlock_plug_local(grade: str = "nom") -> md.Manifold:
    """Build one 1:12 tapered Z-lock retention filler plug (`-`, `0`, `+`) in local print frame (`Z in [0..h_plug]`).

    Drops vertically into the vacated core entry window (`|X| in [76.25..94.80]`) to physically block
    the Z-lock key from sliding back out, with a 1:12 Morse Y-taper and 0.96 mm stroke reserve.
    P1-C: 0.36 mm vertical inset base land (`0.00 mm` L2 brim overlap!), then 45-deg flare onto the 1:12 wall.
    P2-2: Crisp 2.2 x 4.4 x 1.40 mm stepped end pry pocket (zero knife-edge) + debossed `-`/`0`/`+` grade mark.
    """
    zs = ZLOCK_SPEC
    spec_p = PLUG_GRADES[grade]
    clear_mm = float(spec_p["clear_mm"])
    lp = round(zs["plug_x_out"] - zs["plug_x_in"], 4)  # 18.55 mm
    hp = round(zs["plug_z_top"] - zs["plug_z_bot"], 4)  # 2.88 mm
    taper = zs["entry_taper_ratio"]                     # 12.0
    z_land = BASE_LAND_Z_MM
    cb = zs["chamfer_bot"]                              # 0.32 mm
    z_flare_top = round(z_land + cb, 4)                 # 0.68 mm
    c_norm = zs["normal_clear"]

    # Entry window half-width at slot_z_bot (1.64): w_bot_half + normal_clear*sqrt(2) + (z_key_bot - slot_z_bot)
    w_entry_bot = zs["w_bot_half"] + c_norm * math.sqrt(2.0) + (zs["z_key_bot"] - zs["slot_z_bot"])
    dz_ref = zs["plug_z_bot"] - zs["slot_z_bot"]        # 0.96 mm
    w0 = w_entry_bot + dz_ref / taper - clear_mm
    w_flare_top = w0 + z_flare_top / taper
    w_base = w_flare_top - cb                           # exact 45-deg upward flare from Z=0.36 to Z=0.68!
    w_top = w0 + hp / taper

    yz_pts = [
        [-w_base, 0.0],
        [+w_base, 0.0],
        [+w_base, z_land],
        [+w_flare_top, z_flare_top],
        [+w_top, hp],
        [-w_top, hp],
        [-w_flare_top, z_flare_top],
        [-w_base, z_land],
    ]
    prism_z = md.Manifold.extrude(_ccw_cs(yz_pts), lp).translate([0.0, 0.0, -lp / 2.0])
    rot_mat = [
        [0.0, 0.0, 1.0, 0.0],
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
    ]
    plug = prism_z.transform(rot_mat)
    # P2-2: Crisp 2.2 x 4.4 x 1.40 mm open-end stepped pry pocket at +X end + debossed `-`/`0`/`+` grade mark
    pry_step = _box(lp / 2.0 - 2.20, -2.20, lp / 2.0 + 1.00, +2.20, hp - 1.40, hp + 0.50)
    mark = _debossed_grade_mark(spec_p["symbol"], hp, zs["mark_depth"]).translate([-1.5, 0.0, 0.0])
    return plug - pry_step - mark


def make_zlock_channel_and_entry_print(outward_sign: float) -> md.Manifold:
    """Build the self-supporting 45-deg trapezoidal Z-lock slot + open-top 1:12 entry window in print frame.

    `outward_sign = +1.0` for +104 seam (`core` entry `[76.0..95.0]`, slot `[95.0..113.3]`);
    `outward_sign = -1.0` for -104 seam (mirrored about X = 0).
    Zero overhangs steeper than 45 deg: the 45-deg slot opens straight up at `+-w_top_slot` above `z_key_top`,
    and the entry window flares outward at 1:12 (`85.2 deg` above horizontal).
    """
    zs = ZLOCK_SPEC
    s = outward_sign
    yc = bc.print_y(zs["yw"])
    z_bot = zs["slot_z_bot"]         # 1.64 mm (exact Layer 10 -> 100% solid 10-layer PEI floor!)
    z_top_slope = zs["z_key_top"]    # 4.56 mm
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

    # 2. Open-top 1:12 tapered core drop-in entry window spanning |X| in [entry_x_in .. entry_x_out]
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

    # Slightly trapezoidal tip for smooth self-centering vertical drop-in without slivering CAP_SEAT_ZP
    tt = float(sp.get("tip_taper", 0.15))
    t_poly = orient(
        sg.Polygon([
            (seam_x - s * 0.6, yp0),
            (seam_x, yp0),
            (seam_x + s * proj, yp0 + tt),
            (seam_x + s * proj, yp1 - tt),
            (seam_x, yp1),
            (seam_x - s * 0.6, yp1),
        ]),
        sign=1.0,
    )
    s_poly = orient(
        sg.Polygon([
            (seam_x - s * 0.6, yp0 - c_xy),
            (seam_x, yp0 - c_xy),
            (seam_x + s * (proj + c_xy), yp0 + tt - c_xy),
            (seam_x + s * (proj + c_xy), yp1 - tt + c_xy),
            (seam_x, yp1 + c_xy),
            (seam_x - s * 0.6, yp1 + c_xy),
        ]),
        sign=1.0,
    )

    # Open top socket so core drops vertically (-Z') straight down into cheek with 0.000 mm^3 collision!
    # Core tongue terminates cleanly at `z_tongue_top` (exact layer boundary below CAP_SEAT_ZP) -> zero slivers!
    z_tongue_top = float(sp.get("z_tongue_top", z_top))
    tongue_raw = bc.prism(t_poly, z_start, z_tongue_top)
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


def make_print_seam_relief_trough(
    seam_x: float,
    recess_dir_x: float,
    yw_center: float,
    z0: float = -1.0,
    z1: float = 18.0,
) -> md.Manifold:
    """Create a 45-deg-beveled vertical Z-seam relief trough recessed `0.40 mm` behind `X = +-104.0` in print frame.

    `recess_dir_x` points INTO the part being relieved (`-1.0` for Core at +104, `+1.0` for CheekLeft at +104).
    """
    yc = bc.print_y(yw_center)
    d = SEAM_RELIEF_DEPTH_MM
    hw = SEAM_RELIEF_HALF_W_MM
    fb = hw - d  # flat recessed floor half-width (0.60 mm -> 1.20 mm flat floor, 2.00 mm mouth, 45-deg flanks)
    r = recess_dir_x
    pts = [
        [seam_x - r * 0.50, yc - hw - 0.50],
        [seam_x, yc - hw],
        [seam_x + r * d, yc - fb],
        [seam_x + r * d, yc + fb],
        [seam_x, yc + hw],
        [seam_x - r * 0.50, yc + hw + 0.50],
    ]
    return md.Manifold.extrude(_ccw_cs(pts), z1 - z0).translate([0.0, 0.0, z0])


def build_printer_only_bottomcase(
    *,
    board: str = BOARD,
    default_key_grade: str = "nom",
    default_plug_grade: str = "nom",
) -> PrinterOnlyBuildResult:
    """Build complete `3pc-Core208-PrinterOnly` bottom case & locking keys in world coordinates."""
    assert default_key_grade in KEY_GRADES, default_key_grade
    assert default_plug_grade in PLUG_GRADES, default_plug_grade

    raw = build_hardened_unsplit_body(board=board, add_ccs_stops=True)
    skirted = build_47deg_chamfered_skirt(raw)

    # P2-1: Remove 0.06..0.33 mm feather knife-edge on USB-C lower outlet lip with an upward-facing
    # 45-deg chamfer in print frame (0.0 mm^2 overhang; meets 47-deg rear skirt cleanly at a blunt 92-deg corner).
    usb_x, usb_w = top.usb_notch_print(board)
    y0_lip = USB_LIP_CHAMFER_YP_START
    z0_lip = 12.04
    lip_yz = [
        [y0_lip, z0_lip],
        [y0_lip - 2.2, z0_lip - 2.2],
        [y0_lip - 2.2, z0_lip + 1.5],
        [y0_lip, z0_lip + 1.5],
    ]
    lip_prism = md.Manifold.extrude(_ccw_cs(lip_yz), usb_w + 0.04)
    lip_cut_p = lip_prism.transform([
        [0.0, 0.0, 1.0, usb_x - usb_w / 2.0 - 0.02],
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
    ])
    skirted = skirted - bc.from_print(lip_cut_p)

    # 5x 3M SJ5012 bumpon pockets: 4 stock corners (1.50 mm) + 5th center (0, 96.15) at 1.80 mm (0.30 mm touch-stop, default empty)
    bp_cuts = [
        bc.from_print(
            md.Manifold.cylinder(depth + 0.6, BUMPON_R, BUMPON_R, 64).translate([bx, bc.print_y(by), -0.6])
        )
        for bx, by, depth in all_bumpon_centres_world()
    ]

    # 2x tapered 1:14 pulling Chigiri pockets + 2x 45-deg Z-lock channels/windows + crisp 0.25 mm V-groove reveals
    seam_cuts: list[md.Manifold] = []
    for sx, sign in ((+SEAM_X_ABS, +1.0), (-SEAM_X_ABS, -1.0)):
        seam_cuts.append(bc.from_print(make_chigiri_pocket_print(sx)))
        seam_cuts.append(bc.from_print(make_zlock_channel_and_entry_print(sign)))
        seam_cuts.append(
            make_world_vertical_vgroove(
                sx, bc.Y_FRONT, +1.0, VGROOVE_HALF_W_MM, bc.Z_RIM_TOP - 1.0, bc.desk_zp(bc.Y_FRONT) + 1.0
            )
        )
        seam_cuts.append(
            make_world_vertical_vgroove(
                sx, bc.Y_BACK, -1.0, VGROOVE_HALF_W_MM, bc.Z_RIM_TOP - 1.0, bc.TRAY_BOTTOM_ZP + 1.0
            )
        )

    mono_w = skirted - md.Manifold.batch_boolean(bp_cuts + seam_cuts, md.OpType.Add)

    core_w = mono_w ^ _box(-SEAM_X_ABS, -50.0, +SEAM_X_ABS, 300.0, -5.0, 45.0)
    cheek_left_w = mono_w ^ _box(+SEAM_X_ABS, -50.0, +300.0, 300.0, -5.0, 45.0)
    cheek_right_w = mono_w ^ _box(-300.0, -50.0, -SEAM_X_ABS, 300.0, -5.0, 45.0)

    # Add twin ramped blind-underside 35-deg dovetails + front/rear rail vertical splines
    # AND carve P1-A staggered 0.40 mm deep Z-seam relief troughs at non-overlapping Y locations!
    core_adds_w: list[md.Manifold] = []
    core_cuts_w: list[md.Manifold] = []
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
        for yw_c in SEAM_RELIEF_YW["core"]:
            core_cuts_w.append(bc.from_print(make_print_seam_relief_trough(sx, -sign, yw_c)))
        for yw_k in SEAM_RELIEF_YW["cheek"]:
            cheek_cuts.append(bc.from_print(make_print_seam_relief_trough(sx, +sign, yw_k)))

    core_w = (core_w + md.Manifold.batch_boolean(core_adds_w, md.OpType.Add)) - md.Manifold.batch_boolean(core_cuts_w, md.OpType.Add)
    cheek_left_w = cheek_left_w - md.Manifold.batch_boolean(left_cuts_w, md.OpType.Add)
    cheek_right_w = cheek_right_w - md.Manifold.batch_boolean(right_cuts_w, md.OpType.Add)

    # Build all 3 Chigiri key grades + Z-lock key + all 3 Z-lock filler plug grades (local print frame & seated world frame)
    key_variants_local = {g: make_chigiri_key_local(g) for g in KEY_GRADES}
    zlock_key_local = make_zlock_key_local()
    zlock_plug_variants_local = {g: make_zlock_plug_local(g) for g in PLUG_GRADES}
    zlock_plug_local = zlock_plug_variants_local[default_plug_grade]

    yp_ch = bc.print_y(CHIGIRI_SPEC["yw"])
    z_seat = CHIGIRI_SPEC["key_seated_z0"]
    key_default = key_variants_local[default_key_grade]

    zs = ZLOCK_SPEC
    yp_zl = bc.print_y(zs["yw"])
    xc_zlock = 0.5 * (zs["seat_x_in"] + zs["seat_x_out"])   # 104.0 mm (symmetric 9 mm core + 9 mm cheek)
    xc_plug = 0.5 * (zs["plug_x_in"] + zs["plug_x_out"])    # 85.525 mm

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
        "has_battery_bay": False,
        "has_weight_plate_recess": False,
        "base_land_z_mm": BASE_LAND_Z_MM,
        "seam_relief_depth_mm": SEAM_RELIEF_DEPTH_MM,
        "seam_relief_yw": {k: list(v) for k, v in SEAM_RELIEF_YW.items()},
        "vgroove_half_w_mm": VGROOVE_HALF_W_MM,
        "usb_bridge_bottom_zp_mm": USB_BRIDGE_BOTTOM_ZP_PO,
        "usb_roof_corbel_mm": USB_ROOF_CORBEL_MM,
        "usb_roof_corbel_full_depth": True,
        "usb_lower_lip_chamfered": True,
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
        "zlock_trapezoidal_key": {**ZLOCK_SPEC, "default_plug_grade": default_plug_grade, "plug_grades": PLUG_GRADES},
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
        zlock_plug_variants_local=zlock_plug_variants_local,
        metadata=metadata,
    )


def build_fit_coupon(built: PrinterOnlyBuildResult) -> CouponBuildResult:
    """Extract an expanded X2D dry-fit calibration coupon from exact `X = +104.0` seam & CANOT bore zones.

    Contains:
      - `coupon-front-core` + `coupon-front-cheek`: front rail spline + front 35-deg dovetail (`Y_w = 108.0`)
        + complete 45-deg Z-lock channel & 1:12 entry window (`Y_w = 122.3`) + mid 35-deg dovetail (`Y_w = 138.0`).
      - `coupon-rear-core` + `coupon-rear-cheek`: 1:14 pulling Chigiri pocket (`Y_w = 167.0`) +
        rear rail alignment spline (`Y_w = 191.2`) + full-depth corbelled USB-C bridge & chamfered lip.
      - `coupon-canot-lug`: 1 real volcano-relieved `CANOT M2 OD3.5xL3` insert bore from `FL` catch.
      - All 3 Chigiri wedge keys (`-`, `0`, `+`), 1x Z-lock key (with pull-back grip), and all 3 Z-lock plugs (`-`, `0`, `+`).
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
        zlock_plug_variants_local=dict(built.zlock_plug_variants_local),
        metadata={
            "purpose": "Expanded X2D dry-fit coupon (front/rear splines, front+mid 35-deg dovetails, Z-lock+3 plug grades, 1:14 pulling Chigiri 3 grades, USB-C bridge, CANOT M2 bore)",
            "seam_x_mm": +SEAM_X_ABS,
            "crops_world_mm": COUPON_BOUNDS_WORLD,
            "included_features": [
                "Front rail spline + BOTH front (Y_w=108.0) & mid (Y_w=138.0) 35-deg ramped blind dovetails (0.10 mm normal clear, R0.50 fillet)",
                "Y_w=122.3 X-sliding 45-deg trapezoidal Z-lock channel (1.64 mm solid 10-layer floor), 1:12 entry window, Z-lock key with top pull-back grip notches & 3 plug grades ('-', '0', '+')",
                "Y_w=167.0 1:14 pulling Chigiri butterfly pocket (+0.45 mm end relief, 1.48 mm exact L9 solid floor, 1.52 mm stroke reserve) + rear rail spline",
                "Full-depth 45-deg corbelled 6095-trimode USB-C bridge & chamfered lower outlet lip on CouponRearCheek for live plug fit test",
                "Real FL-catch CANOT M2 OD3.5xL3 volcano-relieved heat-set insert test lug",
                "3x Chigiri wedge keys ('-', '0', '+') + 1x Z-lock key + 3x Z-lock filler plugs ('-', '0', '+') (12 parts total)",
            ],
        },
    )


def _bed_seam_spec(
    mesh_placed: trimesh.Trimesh,
    mesh_orig_print: trimesh.Trimesh,
    seam_defs: list[tuple[float, float]],
    *,
    role: str,
) -> dict[str, Any]:
    """Compute exact bed-space staggered seam relief troughs, inner cavity walls, & joinery exclusion zones."""
    tx = float(mesh_placed.bounds[0][0] - mesh_orig_print.bounds[0][0])
    ty = float(mesh_placed.bounds[0][1] - mesh_orig_print.bounds[0][1])
    seams_bed = [(sx + tx, n_sign) for sx, n_sign in seam_defs]
    yp_ch = bc.print_y(CHIGIRI_SPEC["yw"]) + ty
    yp_zl = bc.print_y(ZLOCK_SPEC["yw"]) + ty
    yp_dts = [bc.print_y(dt["yw"]) + ty for dt in FLOOR_DOVETAILS]
    relief_ys_bed = [bc.print_y(yw) + ty for yw in SEAM_RELIEF_YW[role]]
    # Inner cavity rail ledge Y_p coordinates (for non-mating interior Z-seam placement on upper rail layers!)
    yp_front_ledge = bc.print_y(bc.pw(0.0, bc.LEDGE_FRONT_P)[1]) + ty
    yp_back_ledge = bc.print_y(bc.pw(0.0, bc.LEDGE_BACK_P)[1]) + ty
    return {
        "kind": "housing",
        "role": role,
        "seams_bed": seams_bed,
        "relief_ys_bed": relief_ys_bed,
        "yp_chigiri": yp_ch,
        "yp_zlock": yp_zl,
        "yp_dovetails": yp_dts,
        "yp_front_ledge": yp_front_ledge,
        "yp_back_ledge": yp_back_ledge,
    }


def _hardware_seam_spec(mesh_placed: trimesh.Trimesh, kind: str) -> dict[str, Any]:
    """Compute exact bed-space seam painting spec for Chigiri keys, Z-lock keys, and Z-lock filler plugs."""
    (x0, y0, _), (x1, y1, _) = mesh_placed.bounds
    return {
        "kind": kind,
        "xc": 0.5 * (x0 + x1),
        "yc": 0.5 * (y0 + y1),
        "half_x": 0.5 * (x1 - x0),
        "half_y": 0.5 * (y1 - y0),
    }


def place_single_plate_hot_center(
    core_tm: trimesh.Trimesh,
    cheek_right_tm: trimesh.Trimesh,
    cheek_left_tm: trimesh.Trimesh,
    key_nom_tm: trimesh.Trimesh,
    key_tight_tm: trimesh.Trimesh,
    zlock_key_tm: trimesh.Trimesh,
    zlock_plug_nom_tm: trimesh.Trimesh,
    zlock_plug_tight_tm: trimesh.Trimesh | None = None,
    *,
    y_gap: float = 10.0,
    x_gap: float = 12.0,
    x_center: float = 135.5,
    bed_y: float = 256.0,
    core_orig_print: trimesh.Trimesh | None = None,
    cheek_right_orig_print: trimesh.Trimesh | None = None,
    cheek_left_orig_print: trimesh.Trimesh | None = None,
) -> list[tuple[str, trimesh.Trimesh, dict[str, Any] | None]]:
    """Arrange all 13 parts (Core + 2 Cheeks + 4 Chigiri + 2 Z-Lock Keys + 4 Z-Lock Plugs `0`/`+`) on ONE X2D plate.

    All 3 housing parts keep identical 0-deg rotation so Textured PEI grain & cooling fan sheen
    match across both `X = +-104.0` seams. Hardware parts nest in 3 clean columns between cheeks.
    """
    plug_tight = zlock_plug_tight_tm if zlock_plug_tight_tm is not None else zlock_plug_nom_tm
    core_h = float(core_tm.bounds[1][1] - core_tm.bounds[0][1])
    cheek_h = max(
        float(cheek_right_tm.bounds[1][1] - cheek_right_tm.bounds[0][1]),
        float(cheek_left_tm.bounds[1][1] - cheek_left_tm.bounds[0][1]),
    )
    tot_h = core_h + y_gap + cheek_h
    y_row0 = (bed_y - tot_h) / 2.0
    y_row1 = y_row0 + core_h + y_gap

    placed: list[tuple[str, trimesh.Trimesh, dict[str, Any] | None]] = []

    def _put_housing(
        name: str,
        m: trimesh.Trimesh,
        x_left: float,
        y_bot: float,
        orig_p: trimesh.Trimesh,
        seam_defs: list[tuple[float, float]],
        role: str,
    ) -> None:
        mc = m.copy()
        (x0, y0, z0), _ = mc.bounds
        mc.apply_translation([x_left - x0, y_bot - y0, -z0])
        placed.append((name, mc, _bed_seam_spec(mc, orig_p, seam_defs, role=role)))

    def _put_hw(name: str, m: trimesh.Trimesh, x_left: float, y_bot: float, kind: str) -> None:
        mc = m.copy()
        (x0, y0, z0), _ = mc.bounds
        mc.apply_translation([x_left - x0, y_bot - y0, -z0])
        placed.append((name, mc, _hardware_seam_spec(mc, kind)))

    # Row 0: Core centered at x_center
    core_w = float(core_tm.bounds[1][0] - core_tm.bounds[0][0])
    _put_housing(
        "Core",
        core_tm,
        x_center - core_w / 2.0,
        y_row0,
        core_orig_print or core_tm,
        [(-SEAM_X_ABS, -1.0), (+SEAM_X_ABS, +1.0)],
        "core",
    )

    # Row 1: CheekRight | Col A (4x Chigiri 0/+) | Col B (2x Z-Lock Key + 2x Plug 0) | Col C (2x Plug +) | CheekLeft
    w_cr = float(cheek_right_tm.bounds[1][0] - cheek_right_tm.bounds[0][0])
    w_cl = float(cheek_left_tm.bounds[1][0] - cheek_left_tm.bounds[0][0])
    w_ch = float(key_nom_tm.bounds[1][0] - key_nom_tm.bounds[0][0])
    h_ch = float(key_nom_tm.bounds[1][1] - key_nom_tm.bounds[0][1])
    w_zlk = max(
        float(zlock_key_tm.bounds[1][0] - zlock_key_tm.bounds[0][0]),
        float(zlock_plug_nom_tm.bounds[1][0] - zlock_plug_nom_tm.bounds[0][0]),
    )
    w_zlp = float(plug_tight.bounds[1][0] - plug_tight.bounds[0][0])
    h_zlk = float(zlock_key_tm.bounds[1][1] - zlock_key_tm.bounds[0][1])
    h_zlp = float(zlock_plug_nom_tm.bounds[1][1] - zlock_plug_nom_tm.bounds[0][1])

    row1_w = w_cr + x_gap + w_ch + x_gap + w_zlk + x_gap + w_zlp + x_gap + w_cl
    x_cr = x_center - row1_w / 2.0
    x_ch = x_cr + w_cr + x_gap
    x_zlb = x_ch + w_ch + x_gap
    x_zlc = x_zlb + w_zlk + x_gap
    x_cl = x_zlc + w_zlp + x_gap

    _put_housing("CheekRight", cheek_right_tm, x_cr, y_row1, cheek_right_orig_print or cheek_right_tm, [(-SEAM_X_ABS, +1.0)], "cheek")
    _put_housing("CheekLeft", cheek_left_tm, x_cl, y_row1, cheek_left_orig_print or cheek_left_tm, [(+SEAM_X_ABS, -1.0)], "cheek")

    key_gap_y = 11.0
    # Column A: 4x Chigiri keys (2x Nom '0' + 2x Tight '+')
    ch_seq = [
        ("ChigiriNom_1", key_nom_tm),
        ("ChigiriNom_2", key_nom_tm),
        ("ChigiriTight_1", key_tight_tm),
        ("ChigiriTight_2", key_tight_tm),
    ]
    ch_stack_h = len(ch_seq) * h_ch + (len(ch_seq) - 1) * key_gap_y
    yk = y_row1 + (cheek_h - ch_stack_h) / 2.0
    for kname, km in ch_seq:
        _put_hw(kname, km, x_ch, yk, "chigiri")
        yk += h_ch + key_gap_y

    # Column B: 2x Z-Lock keys + 2x Z-Lock nominal plugs ('0')
    zlb_seq = [
        ("ZLockKey_1", zlock_key_tm, h_zlk, "zlock_key"),
        ("ZLockKey_2", zlock_key_tm, h_zlk, "zlock_key"),
        ("ZLockPlugNom_1", zlock_plug_nom_tm, h_zlp, "zlock_plug"),
        ("ZLockPlugNom_2", zlock_plug_nom_tm, h_zlp, "zlock_plug"),
    ]
    zlb_stack_h = sum(h for _, _, h, _ in zlb_seq) + (len(zlb_seq) - 1) * key_gap_y
    yz = y_row1 + (cheek_h - zlb_stack_h) / 2.0
    for zname, zm, zh, zkind in zlb_seq:
        _put_hw(zname, zm, x_zlb, yz, zkind)
        yz += zh + key_gap_y

    # Column C: 2x Z-Lock tight plugs ('+')
    zlc_seq = [
        ("ZLockPlugTight_1", plug_tight, h_zlp, "zlock_plug"),
        ("ZLockPlugTight_2", plug_tight, h_zlp, "zlock_plug"),
    ]
    zlc_stack_h = sum(h for _, _, h, _ in zlc_seq) + (len(zlc_seq) - 1) * key_gap_y
    yzc = y_row1 + (cheek_h - zlc_stack_h) / 2.0
    for zname, zm, zh, zkind in zlc_seq:
        _put_hw(zname, zm, x_zlc, yzc, zkind)
        yzc += zh + key_gap_y

    return placed


def place_coupon_plate_hot_center(
    coupon_parts_print: dict[str, trimesh.Trimesh],
    keys_tm: dict[str, trimesh.Trimesh],
    zlock_key_tm: trimesh.Trimesh,
    zlock_plugs_tm: dict[str, trimesh.Trimesh] | trimesh.Trimesh,
    *,
    x_center: float = 135.5,
    y_center: float = 128.0,
) -> list[tuple[str, trimesh.Trimesh, dict[str, Any] | None]]:
    """Arrange the expanded 12-part calibration coupon (4 seam stubs + CANOT lug + 3 Chigiri + Z-lock + 3 Plugs) in X2D hot center."""
    gap = 11.5
    if isinstance(zlock_plugs_tm, dict):
        plugs_dict = zlock_plugs_tm
    else:
        plugs_dict = {"loose": zlock_plugs_tm, "nom": zlock_plugs_tm, "tight": zlock_plugs_tm}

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
    w_zlp, h_zlp = _wh(plugs_dict["nom"])

    # Row 0: FrontCore | FrontCheek | RearCore | RearCheek | CanotLug
    row0_items = [
        ("CouponFrontCore", fc, w_fc, [(+SEAM_X_ABS, +1.0)], "core"),
        ("CouponFrontCheek", fch, w_fch, [(+SEAM_X_ABS, -1.0)], "cheek"),
        ("CouponRearCore", rc, w_rc, [(+SEAM_X_ABS, +1.0)], "core"),
        ("CouponRearCheek", rch, w_rch, [(+SEAM_X_ABS, -1.0)], "cheek"),
        ("CouponCanotLug", lug, w_lug, None, None),
    ]
    row0_w = sum(w for _, _, w, _, _ in row0_items) + (len(row0_items) - 1) * gap
    row0_h = max(h_fc, h_fch, h_rc, h_rch, h_lug)

    # Row 1: KeyLoose | KeyNom | KeyTight | ZLockKey | PlugLoose | PlugNom | PlugTight
    row1_items = [
        ("KeyLoose", keys_tm["loose"], w_ch, "chigiri"),
        ("KeyNom", keys_tm["nom"], w_ch, "chigiri"),
        ("KeyTight", keys_tm["tight"], w_ch, "chigiri"),
        ("CouponZLockKey", zlock_key_tm, w_zlk, "zlock_key"),
        ("PlugLoose", plugs_dict["loose"], w_zlp, "zlock_plug"),
        ("PlugNom", plugs_dict["nom"], w_zlp, "zlock_plug"),
        ("PlugTight", plugs_dict["tight"], w_zlp, "zlock_plug"),
    ]
    row1_w = sum(w for _, _, w, _ in row1_items) + (len(row1_items) - 1) * gap
    row1_h = max(h_ch, h_zlk, h_zlp)

    tot_h = row0_h + gap + row1_h
    y0 = y_center - tot_h / 2.0
    y1 = y0 + row0_h + gap

    placed: list[tuple[str, trimesh.Trimesh, dict[str, Any] | None]] = []

    x_cur = x_center - row0_w / 2.0
    for name, m, w, sdefs, role in row0_items:
        mc = m.copy()
        (mx0, my0, mz0), _ = mc.bounds
        mc.apply_translation([x_cur - mx0, y0 - my0, -mz0])
        spec_s = _bed_seam_spec(mc, m, sdefs, role=role) if (sdefs and role) else None
        placed.append((name, mc, spec_s))
        x_cur += w + gap

    x_cur = x_center - row1_w / 2.0
    for name, m, w, hkind in row1_items:
        mc = m.copy()
        (mx0, my0, mz0), _ = mc.bounds
        mc.apply_translation([x_cur - mx0, y1 - my0, -mz0])
        placed.append((name, mc, _hardware_seam_spec(mc, hkind)))
        x_cur += w + gap

    return placed


def write_single_object_painted_3mf(
    placed_parts: list[tuple[str, trimesh.Trimesh, dict[str, Any] | None]],
    out_3mf: Path,
    *,
    title: str = "Maru60 3pc-Core208-PrinterOnly (1-Plate X2D)",
    obj_name: str = "Maru60_PrinterOnly_SinglePlate",
) -> None:
    """Write a single-object `<object id="1">` 3MF with strict bed-space seam painting (P1-A + P2-5).

    - Housing (`Core`, `CheekLeft`, `CheekRight`, Coupon stubs):
        * Enforces `paint_seam="4"` ONLY inside the staggered 0.40 mm deep recessed seam relief troughs
          (Core vs Cheek >= 4.0 mm apart in Y) AND on non-mating interior cavity rail walls (>= 3.0 mm from
          `X = +-104.0`).
        * Blocks `paint_seam="8"` on ALL flush `X = +-104.0` mating faces, ALL outer visible exterior walls,
          and ALL joinery faces (dovetails, Chigiri pockets, Z-lock channels/windows, rail splines).
    - Hardware (`chigiri`, `zlock_key`, `zlock_plug`):
        * Enforces `paint_seam="4"` strictly on non-contacting flat `-X` (or `+-X`) end faces.
        * Blocks `paint_seam="8"` on all Chigiri 45-deg shoulders/waist, Z-lock 45-deg slopes, and Z-lock
          plug tapered `+-Y` wedge walls & corners.
    """
    v_lines: list[str] = []
    t_lines: list[str] = []
    v_off = 0

    for _, mesh, seam_spec in placed_parts:
        verts, faces = mesh.vertices, mesh.faces
        tc, tn = mesh.triangles_center, mesh.face_normals
        (x0, y0, _), (x1, y1, _) = mesh.bounds
        v_lines.extend(f'     <vertex x="{v[0]:.5f}" y="{v[1]:.5f}" z="{v[2]:.5f}"/>' for v in verts)
        kind = seam_spec.get("kind") if isinstance(seam_spec, dict) else None

        for idx, f in enumerate(faces):
            attr = ""
            if kind == "housing":
                cx, cy, _ = tc[idx]
                nx, ny, nz = tn[idx]
                seams_bed = seam_spec["seams_bed"]
                relief_ys = seam_spec["relief_ys_bed"]

                # 1. Recessed 0.40 mm staggered relief trough floor -> ENFORCE paint_seam="4"
                in_relief_trough = (
                    abs(nz) < 0.25
                    and any(abs(cy - ry) < (SEAM_RELIEF_HALF_W_MM - 0.15) for ry in relief_ys)
                    and any(
                        abs(cx - (sx_b - n_sign * SEAM_RELIEF_DEPTH_MM)) < 0.18 and (nx * n_sign) > 0.70
                        for sx_b, n_sign in seams_bed
                    )
                )

                # 2. Inner cavity-facing rail vertical walls (non-mating, invisible inside cavity, >= 3.0 mm from seam!)
                far_from_seam = all(abs(cx - sx_b) >= 3.0 for sx_b, _ in seams_bed)
                far_from_outer = (cy > y0 + 2.5 and cy < y1 - 2.5)
                in_front_cavity_wall = (
                    abs(nz) < 0.25 and ny < -0.90 and abs(cy - seam_spec["yp_front_ledge"]) < 1.8 and far_from_seam and far_from_outer
                )
                in_rear_cavity_wall = (
                    abs(nz) < 0.25 and ny > +0.90 and abs(cy - seam_spec["yp_back_ledge"]) < 1.8 and far_from_seam and far_from_outer
                )

                # 2b. Sloped 6-deg interior cavity floor (`FLOOR_ZP`, normal ~(0, +0.105, +0.995)):
                # Only intersects contours along the hidden interior cavity step edge (pulling tiny dovetail top-cap
                # closing loops on L27/L46-47 cleanly off the flush X=+-104 mating plane to their inner cavity corner!).
                in_sloped_cavity_floor = (nz > 0.98 and ny > 0.08 and abs(nx) < 0.05)

                # 3. Flush X = +-104.0 mating seam plane -> BLOCK paint_seam="8" (P1-A: zero flush seam blobs!)
                is_flush_mating_seam = (
                    abs(nz) < 0.30
                    and any(
                        abs(cx - sx_b) < 0.20 and (nx * n_sign) > 0.85
                        for sx_b, n_sign in seams_bed
                    )
                )

                # 4. All joinery faces & outer visible exterior walls -> BLOCK paint_seam="8"
                near_any_seam = any(abs(cx - sx_b) < 12.0 for sx_b, _ in seams_bed)
                in_chigiri = abs(cy - seam_spec["yp_chigiri"]) < 9.5 and near_any_seam
                in_zlock = abs(cy - seam_spec["yp_zlock"]) < 8.0 and any(abs(cx - sx_b) < 28.5 for sx_b, _ in seams_bed)
                in_dovetail = any(abs(cy - yd) < 11.0 for yd in seam_spec["yp_dovetails"]) and any(
                    abs(cx - sx_b) < 6.5 for sx_b, _ in seams_bed
                )
                in_spline = (cy < y0 + 7.0 or cy > y1 - 7.0) and any(
                    abs(cx - sx_b) < 4.0 for sx_b, _ in seams_bed
                )
                is_outer_x_min = (cx < x0 + 0.85) and not any(abs(x0 - sx_b) < 1.0 for sx_b, _ in seams_bed)
                is_outer_x_max = (cx > x1 - 0.85) and not any(abs(x1 - sx_b) < 1.0 for sx_b, _ in seams_bed)
                is_outer_vis = abs(nz) < 0.80 and (
                    cy < y0 + 0.85 or cy > y1 - 0.85 or is_outer_x_min or is_outer_x_max
                )

                if in_relief_trough or in_front_cavity_wall or in_rear_cavity_wall or in_sloped_cavity_floor:
                    attr = ' paint_seam="4"'
                elif is_flush_mating_seam or is_outer_vis or in_chigiri or in_zlock or in_dovetail or in_spline:
                    attr = ' paint_seam="8"'

            elif kind == "chigiri":
                cx, cy, _ = tc[idx]
                nx, _, nz = tn[idx]
                dx = cx - seam_spec["xc"]
                dy = cy - seam_spec["yc"]
                # Enforcer strictly on flat -X non-contacting end face AND its 45-deg bottom lead-in bevel (pocket relieved +0.45 mm!)
                if nx < -0.60 and dx < -(seam_spec["half_x"] - 1.8) and abs(dy) < 4.5:
                    attr = ' paint_seam="4"'
                elif abs(nz) < 0.80:
                    attr = ' paint_seam="8"'

            elif kind == "zlock_key":
                cx, cy, _ = tc[idx]
                nx, ny, nz = tn[idx]
                dx = cx - seam_spec["xc"]
                # Enforcer strictly on flat -X end face; block both 45-deg side locking slopes!
                if abs(nz) < 0.45 and nx < -0.85 and dx < -(seam_spec["half_x"] - 1.0):
                    attr = ' paint_seam="4"'
                elif abs(ny) > 0.35:
                    attr = ' paint_seam="8"'

            elif kind == "zlock_plug":
                cx, cy, _ = tc[idx]
                nx, ny, nz = tn[idx]
                dx = cx - seam_spec["xc"]
                dy = cy - seam_spec["yc"]
                # Enforcer strictly on flat center of -X end face (0.25 mm X clearance); block ALL tapered +-Y walls & corners!
                if abs(nz) < 0.45 and nx < -0.90 and dx < -(seam_spec["half_x"] - 0.8) and abs(dy) < 2.2:
                    attr = ' paint_seam="4"'
                elif abs(nz) < 0.80:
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
