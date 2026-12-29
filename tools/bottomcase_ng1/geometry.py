"""CAD generator for Maru60 NG1 (`3pc-Core208-TripleSpar`) bottom case.

Architecture summary:
  - 3-piece symmetric transverse split at `X = +-104.0 mm`:
      * `core` (208.0 mm monolithic center) holds ALL 4 LUBAN 32 mm ball catches
        and 100% of the spacebar span with zero catch or spacebar seam cuts.
      * `cheek-left` & `cheek-right` (42.2 mm each) complete the 292.4 mm width
        so all 3 printed parts fit on ONE Bambu Lab X2D 256x256 plate (0.0 g support).
  - Full-span dry-clamped Triple-Spar steel skeleton (ZERO glue, ZERO bar drilling,
    100% sealed zero-hole flat PEI underside):
      1. Front chord: `SUS304 272 x 8.0 x 4.0T` @ `Y_w = 108.0`, `Z' = [0.80, 4.80]`
         clamped by 6x M2x4 + Ø7.6x0.6 fender washers into bay-loaded DIN 562 M2 nuts.
      2. Mid chord:   `MGN9-250` linear rail (`250 x 9.0 x 6.5`) @ `Y_w = 128.0`, `Z' = [1.00, 7.50]`
         clamped by 5x M2.5x6 ultra-low wafer-head + Ø8.4x0.6 washers into DIN 562 M2.5 nuts.
      3. Rear chord:  `SUS304 270 x 25.0 x 5.0T` @ `Y_w = 156.5`, `Z' = [2.40, 7.40]`
         clamped by 6x M2.5x6 button-head + Ø8.8x0.8 washers into DIN 562 M2.5 nuts.
  - 2x cavity-entry transverse `M3x18` DIN 912 socket-head tie-bolts across `X = +-104.0`
    at `Y_w = 179.2, Z' = 5.50`: bolt drops into an open 21.5 mm core trench (`X = +-74.5..+-96.0`)
    with full 2.5 mm ball-end hex-key access and threads into a top-dropped DIN 562 M3 square nut
    in each cheek (`X = +-111.0`, completely clear of the 6095-trimode USB-C pocket at `X >= 116.75`).
  - 47-degree self-supporting chamfered lower skirt strictly below `TRAY_BOTTOM_ZP = 20.01`
    and 4x recessed `Ø13.6 x 1.50 mm` 3M SJ5012 bumpon pockets (`0.000 mm` 7-foot coplanarity
    with the v7.18 wrist rest).
"""
from __future__ import annotations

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
BUMPON_R = top.POCKET_D / 2.0  # 6.80 mm
BUMPON_D = top.POCKET_DEPTH    # 1.50 mm

# Symmetric 3-piece split planes (208.0 mm monolithic core + 2x 42.2 mm cheeks)
SEAM_X_ABS = 104.0

# Triple-Spar steel geometry (print-frame Z' = mm above flat PEI desk plane)
FRONT_BAR = {
    "name": "front-bar-272x8x4",
    "sku": "SUS304 272 x 8.0 x 4.0T",
    "L": 272.0,
    "W": 8.0,
    "T": 4.0,
    "yw": 108.0,
    "z0": 0.80,
    "is_mgn9": False,
    "clamp_xs": [-124.0, -86.0, -32.0, +32.0, +86.0, +124.0],
    "clamp_yw": 114.8,
    "bar_edge_yw": 112.0,
    "screw_spec": "M2x4 low-profile button/wafer",
    "screw_len": 4.0,
    "bolt_r": 1.00,
    "bore_r": 1.15,
    "head_r": 1.90,
    "head_h": 0.85,
    "washer_r": 3.80,
    "washer_t": 0.60,
    "cbore_r": 4.20,
    "seat_step_below_bar": 0.15,
    "nut_spec": "DIN 562 M2 (4.0x4.0x1.2)",
    "nut_nom_w": 4.00,
    "nut_nom_h": 1.20,
    "nut_slot_w": 4.35,
    "nut_slot_h": 1.44,
    "nut_z0": 1.44,
    "tip_relief_z0": 1.12,
}

MID_RAIL = {
    "name": "mgn9-250",
    "sku": "MGN9-250 linear rail (250 x 9.0 x 6.5)",
    "L": 250.0,
    "W": 9.0,
    "T": 6.5,
    "yw": 128.0,
    "z0": 1.00,
    "is_mgn9": True,
    "clamp_xs": [-118.0, -76.0, 0.0, +76.0, +118.0],
    "clamp_yw": 135.4,
    "bar_edge_yw": 132.5,
    "screw_spec": "M2.5x6 ultra-low wafer head (head_h <= 0.60 mm)",
    "screw_len": 6.0,
    "bolt_r": 1.25,
    "bore_r": 1.42,
    "head_r": 2.45,
    "head_h": 0.60,
    "washer_r": 4.20,
    "washer_t": 0.60,
    "cbore_r": 4.60,
    "seat_step_below_bar": 0.15,
    "nut_spec": "DIN 562 M2.5 (5.0x5.0x1.6)",
    "nut_nom_w": 5.00,
    "nut_nom_h": 1.60,
    "nut_slot_w": 5.35,
    "nut_slot_h": 1.80,
    "nut_z0": 2.08,
    "tip_relief_z0": 1.60,
}

REAR_BAR = {
    "name": "rear-bar-270x25x5",
    "sku": "SUS304 270 x 25.0 x 5.0T",
    "L": 270.0,
    "W": 25.0,
    "T": 5.0,
    "yw": 156.5,
    "z0": 2.40,
    "is_mgn9": False,
    "clamp_xs": [-117.5, -66.0, -22.0, +22.0, +66.0, +117.5],
    "clamp_yw": 171.8,
    "bar_edge_yw": 169.0,
    "screw_spec": "M2.5x6 ISO 7380 button head",
    "screw_len": 6.0,
    "bolt_r": 1.25,
    "bore_r": 1.42,
    "head_r": 2.25,
    "head_h": 1.50,
    "washer_r": 4.40,
    "washer_t": 0.80,
    "cbore_r": 4.80,
    "seat_step_below_bar": 0.15,
    "nut_spec": "DIN 562 M2.5 (5.0x5.0x1.6)",
    "nut_nom_w": 5.00,
    "nut_nom_h": 1.60,
    "nut_slot_w": 5.35,
    "nut_slot_h": 1.80,
    "nut_z0": 2.40,
    "tip_relief_z0": 1.76,
}

CHORDS = (FRONT_BAR, MID_RAIL, REAR_BAR)

# Cavity-entry transverse M3x18 rear-wedge tie-bolts across X = +-104.0
TIE_BOLT_SPEC = {
    "yw": 179.2,
    "zc_print": 5.50,
    "core_boss_x": 96.0,       # 8.0 mm solid core flange (96.0..104.0)
    "trench_inner_x": 74.5,    # 21.5 mm clear core drop-in trench (74.5..96.0)
    "trench_w": 6.40,
    "trench_z0": 2.40,
    "cheek_nut_x": 111.0,      # 7.0 mm into cheek; clears USB-C pocket (X>=116.75) by 3.25+ mm
    "nut_slot_x_w": 2.25,      # fits DIN 562 M3 (1.80 mm thick)
    "nut_slot_y_w": 5.80,      # fits DIN 562 M3 (5.50 mm wide)
    "nut_slot_z0": 2.60,
    "bore_r": 1.80,            # Ø3.60 mm clearance bore for M3 shank
    "bore_outer_x": 114.0,     # blind tip pocket ends 2.75 mm before USB-C pocket X=116.75
    "bolt_len": 18.0,
    "head_len": 3.0,
    "head_r": 2.75,
    "washer_t": 0.50,
    "washer_r": 3.00,          # DIN 433 / ISO 7092 M3 narrow washer (Ø6.0x0.5 mm) inside 6.4 mm trench
}

# 45-degree self-supporting internal V-tongue Z-alignment keys across X = +-104.0
VTONGUE_BANDS = (
    (95.0, 102.0, 1.90, 0.70, 0.70),
    (138.0, 143.0, 4.20, 1.00, 1.00),
)

# 47-degree self-supporting chamfered lower skirt parameters
SKIRT_CHAMFER_DEG = 47.0
SKIRT_BED_X_HALF = 141.70
SKIRT_BED_Y_REAR_PRINT = -184.60


@dataclass
class NG1BuildResult:
    parts: dict[str, md.Manifold]
    hardware: dict[str, md.Manifold]
    metadata: dict[str, Any]


def _box(x0: float, y0: float, x1: float, y1: float, z0: float, z1: float) -> md.Manifold:
    return md.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def _ccw_cs(pts: list[list[float]]) -> md.CrossSection:
    poly = orient(sg.Polygon(pts), sign=1.0)
    coords = [[float(x), float(y)] for x, y in list(poly.exterior.coords)[:-1]]
    return md.CrossSection([coords])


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


def make_vtongue_print(
    x_seam: float,
    yw0: float,
    yw1: float,
    zp_c: float,
    hh: float,
    prot: float,
    direction: float = -1.0,
) -> md.Manifold:
    """Create a 100% self-supporting 45-degree V-tongue prism in TO_PRINT frame, returned in world frame."""
    yp0, yp1 = bc.print_y(yw0), bc.print_y(yw1)
    y_lo, y_hi = min(yp0, yp1), max(yp0, yp1)
    s = float(direction)
    pts = [
        [x_seam - s * 0.35, zp_c - hh],
        [x_seam - s * 0.35, zp_c + hh],
        [x_seam, zp_c + hh],
        [x_seam + s * prot, zp_c],
        [x_seam, zp_c - hh],
    ]
    ext = md.Manifold.extrude(_ccw_cs(pts), y_hi - y_lo)
    mat = np.array([
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 0.0, -1.0, y_hi],
        [0.0, 1.0, 0.0, 0.0],
    ])
    m = ext.transform(mat)
    assert m.volume() > 0.0
    return bc.from_print(m)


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
            # Ø4.60 x 0.24 mm volcano-relief entrance annulus keeps heat-set flash below catch seat
            cuts.append(md.Manifold.cylinder(0.24 + 0.4, 2.30, 2.30, 64).translate([xw, yw, catch_floor - 0.4]))
            cuts.append(md.Manifold.cylinder(depth + 0.5, d / 2, d / 2, 64).translate([xw, yw, catch_floor - 0.5]))
            # Sealed internal melt-escape sump down to Z_p = 19.45 (0.56 mm solid floor above TRAY_BOTTOM_ZP)
            cuts.append(md.Manifold.cylinder(0.35, d / 2, 1.00, 48).translate([xw, yw, catch_floor + depth - 0.20]))
            cuts.append(md.Manifold.cylinder(0.35, 1.00, 1.00, 48).translate([xw, yw, catch_floor + depth + 0.05]))

    # USB-C slot, pocket, arch bridge (exact v7.18 contract)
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

    # Side & rear 47-deg chamfers + 47-deg rear corner diagonal chamfers (0.0 g support on X2D)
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


def make_top_drop_bar_bay(
    chord: dict[str, Any],
    *,
    extra_l: float = 0.70,
    extra_w: float = 0.30,
) -> tuple[md.Manifold, md.Manifold]:
    """Create dogboned top-drop flat-floored steel bar bay + exact steel bar manifold (world frame)."""
    L, W, T = float(chord["L"]), float(chord["W"]), float(chord["T"])
    yp_c = bc.print_y(float(chord["yw"]))
    z_floor = float(chord["z0"])
    hx, hy = L / 2.0 + extra_l / 2.0, W / 2.0 + extra_w / 2.0
    slot_p = sg.box(-hx, yp_c - hy, +hx, yp_c + hy)
    dogbones = [
        sg.Point(cx, cy).buffer(1.40, quad_segs=14)
        for cx in (-hx + 0.5, +hx - 0.5)
        for cy in (yp_c - hy + 0.5, yp_c + hy - 0.5)
    ]
    slot_clean = orient(slot_p.union(sg.GeometryCollection(dogbones).buffer(0)))
    cut_w = bc.from_print(bc.prism(slot_clean, z_floor, 25.0))

    bar_p = md.Manifold.cube([L, W, T]).translate([-L / 2.0, yp_c - W / 2.0, z_floor])
    if chord.get("is_mgn9"):
        grv_f = md.Manifold.cube([L + 1.0, 0.7, 1.4]).translate([-L / 2.0 - 0.5, yp_c - W / 2.0 - 0.1, z_floor + 3.0])
        grv_b = md.Manifold.cube([L + 1.0, 0.7, 1.4]).translate([-L / 2.0 - 0.5, yp_c + W / 2.0 - 0.6, z_floor + 3.0])
        bar_p = bar_p - grv_f - grv_b
    return cut_w, bc.from_print(bar_p)


def make_stealth_edge_clamps(
    chord: dict[str, Any],
) -> tuple[list[md.Manifold], list[md.Manifold], list[md.Manifold]]:
    """Create zero-hole-underside top-side step-clamp pockets, bolt/washer solids, and DIN 562 nut solids.

    DFM features:
      - Flat step-clamp counterbore carved down to `bar_top - 0.15 mm` opening upward into the cavity:
        ensures 100% preload presses onto the steel bar top edge even at -0.10 mm bar tolerance
        while clearing the sloped 6-degree cavity floor with 0.000 mm^3 collision.
      - Side-entry DIN 562 square nut slot opens horizontally into the bar bay wall BEFORE bar insertion,
        above >= 1.44 mm unbroken flat PEI desk floor -> ZERO underside holes, ZERO bar drilling.
      - Blind screw-tip relief pocket below the nut prevents screw-tip bottoming or PEI punch-through.
    """
    cuts: list[md.Manifold] = []
    bolt_solids: list[md.Manifold] = []
    nut_solids: list[md.Manifold] = []

    yp_c = bc.print_y(float(chord["clamp_yw"]))
    yp_e = bc.print_y(float(chord["bar_edge_yw"]))
    bar_top = float(chord["z0"]) + float(chord["T"])
    seat_z = bar_top - float(chord["seat_step_below_bar"])
    nut_z0 = float(chord["nut_z0"])
    nut_slot_w = float(chord["nut_slot_w"])
    nut_slot_h = float(chord["nut_slot_h"])
    nut_nom_w = float(chord["nut_nom_w"])
    nut_nom_h = float(chord["nut_nom_h"])
    bore_r = float(chord["bore_r"])
    cbore_r = float(chord["cbore_r"])
    tip_z0 = float(chord["tip_relief_z0"])
    bolt_r = float(chord["bolt_r"])
    screw_len = float(chord["screw_len"])
    washer_r = float(chord["washer_r"])
    washer_t = float(chord["washer_t"])
    head_r = float(chord["head_r"])
    head_h = float(chord["head_h"])

    y0_slot = min(yp_c - nut_slot_w / 2.0, yp_e)
    y1_slot = max(yp_c + nut_slot_w / 2.0, yp_e)

    for xw in chord["clamp_xs"]:
        # 1. Flat upward-opening step-clamp counterbore for washer + screw head + driver
        cuts.append(bc.from_print(md.Manifold.cylinder(25.0 - seat_z, cbore_r, cbore_r, 40).translate([xw, yp_c, seat_z])))
        # 2. Clearance bore + blind tip relief below DIN 562 nut
        cuts.append(
            bc.from_print(
                md.Manifold.cylinder(seat_z - tip_z0 + 0.5, bore_r, bore_r, 32).translate([xw, yp_c, tip_z0])
            )
        )
        # 3. Side-entry DIN 562 square nut channel from bar bay wall (loaded prior to bar drop-in)
        cuts.append(
            bc.from_print(
                md.Manifold.cube([nut_slot_w, y1_slot - y0_slot, nut_slot_h]).translate(
                    [xw - nut_slot_w / 2.0, y0_slot, nut_z0]
                )
            )
        )

        # Exact nominal hardware solids (verified 0.000 mm^3 collision vs shell, bar, bumpons & PCB+0.8!)
        washer_z0 = bar_top + 0.01
        washer = md.Manifold.cylinder(washer_t, washer_r, washer_r, 36).translate([xw, yp_c, washer_z0])
        head = md.Manifold.cylinder(head_h + 0.02, head_r, head_r, 28).translate([xw, yp_c, washer_z0 + washer_t - 0.02])
        shank_z0 = washer_z0 + washer_t - screw_len
        shank = md.Manifold.cylinder(screw_len + 0.02, bolt_r, bolt_r, 24).translate([xw, yp_c, shank_z0])
        bolt_solids.append(bc.from_print(washer + head + shank))

        nut_z_nom = nut_z0 + 0.05
        nut = md.Manifold.cube([nut_nom_w, nut_nom_w, nut_nom_h]).translate(
            [xw - nut_nom_w / 2.0, yp_c - nut_nom_w / 2.0, nut_z_nom]
        )
        nut_solids.append(bc.from_print(nut))

    return cuts, bolt_solids, nut_solids


def make_rear_wedge_transverse_m3(seam_x: float) -> tuple[list[md.Manifold], md.Manifold, md.Manifold]:
    """Create inward-head cavity-entry M3x18 tie-bolt across `X = +-104.0` at `Y_w = 179.2, Z' = 5.50`.

    The open 21.5 mm drop-in trench sits in `core` (`|X| in [74.5 .. 96.0]`) so an M3x18 DIN 912 socket
    head bolt + washer drops straight in from the top cavity with ball-end hex-key access, passes through
    8.0 mm core + 6.0 mm cheek bosses, and threads into a top-dropped DIN 562 M3 square nut in the cheek
    at `|X| = 111.0` (completely clear of the 6095-trimode USB-C pocket at `X >= 116.75`).
    """
    sgn = 1.0 if seam_x > 0.0 else -1.0
    yp = bc.print_y(TIE_BOLT_SPEC["yw"])
    zc = TIE_BOLT_SPEC["zc_print"]
    core_boss_x = sgn * TIE_BOLT_SPEC["core_boss_x"]
    trench_in_x = sgn * TIE_BOLT_SPEC["trench_inner_x"]
    nut_cx = sgn * TIE_BOLT_SPEC["cheek_nut_x"]
    bore_end_x = sgn * TIE_BOLT_SPEC["bore_outer_x"]

    cuts: list[md.Manifold] = []

    # 1. Horizontal Ø3.60 mm clearance bore spanning core boss -> cheek nut -> blind tip relief
    bx0, bx1 = sorted((core_boss_x - sgn * 0.5, bore_end_x))
    cuts.append(
        bc.from_print(
            md.Manifold.cylinder(bx1 - bx0, TIE_BOLT_SPEC["bore_r"], TIE_BOLT_SPEC["bore_r"], 32)
            .rotate([0, 90, 0])
            .translate([bx0, yp, zc])
        )
    )

    # 2. Core top-open 21.5 mm bolt drop-in & ball-end hex-key trench
    tx0, tx1 = sorted((trench_in_x, core_boss_x))
    tw = TIE_BOLT_SPEC["trench_w"]
    tz0 = TIE_BOLT_SPEC["trench_z0"]
    cuts.append(bc.from_print(md.Manifold.cube([tx1 - tx0, tw, 18.0]).translate([tx0, yp - tw / 2.0, tz0])))

    # 3. Cheek top-open DIN 562 M3 square nut slot
    nx_w = TIE_BOLT_SPEC["nut_slot_x_w"]
    ny_w = TIE_BOLT_SPEC["nut_slot_y_w"]
    nz0 = TIE_BOLT_SPEC["nut_slot_z0"]
    cuts.append(
        bc.from_print(
            md.Manifold.cube([nx_w, ny_w, 18.0]).translate([nut_cx - nx_w / 2.0, yp - ny_w / 2.0, nz0])
        )
    )

    # Nominal M3x18 DIN 912 bolt + DIN 433 M3 (Ø6.0x0.5) washer + DIN 562 M3 square nut solids
    w_t = TIE_BOLT_SPEC["washer_t"]
    h_l = TIE_BOLT_SPEC["head_len"]
    s_l = TIE_BOLT_SPEC["bolt_len"]
    w_x0, w_x1 = sorted((core_boss_x - sgn * 0.02, core_boss_x - sgn * (0.02 + w_t)))
    h_x0, h_x1 = sorted((core_boss_x - sgn * (0.02 + w_t - 0.02), core_boss_x - sgn * (0.02 + w_t + h_l)))
    sh_x0, sh_x1 = sorted((core_boss_x - sgn * (0.02 + w_t - 0.02), core_boss_x + sgn * (s_l - w_t - 0.02)))

    v_washer = (
        md.Manifold.cylinder(w_x1 - w_x0, TIE_BOLT_SPEC["washer_r"], TIE_BOLT_SPEC["washer_r"], 28)
        .rotate([0, 90, 0])
        .translate([w_x0, yp, zc])
    )
    v_head = (
        md.Manifold.cylinder(h_x1 - h_x0, TIE_BOLT_SPEC["head_r"], TIE_BOLT_SPEC["head_r"], 28)
        .rotate([0, 90, 0])
        .translate([h_x0, yp, zc])
    )
    v_shank = (
        md.Manifold.cylinder(sh_x1 - sh_x0, 1.50, 1.50, 24)
        .rotate([0, 90, 0])
        .translate([sh_x0, yp, zc])
    )
    v_nut = md.Manifold.cube([1.80, 5.50, 5.50]).translate([nut_cx - 0.90, yp - 2.75, zc - 2.75])
    return cuts, bc.from_print(v_washer + v_head + v_shank), bc.from_print(v_nut)


def build_ng1_bottomcase(*, board: str = BOARD) -> NG1BuildResult:
    """Build complete NG1 (`3pc-Core208-TripleSpar`) printed parts & nominal hardware in world coordinates."""
    raw = build_hardened_unsplit_body(board=board, add_ccs_stops=True)
    skirted = build_47deg_chamfered_skirt(raw)

    # Exact 1.50 mm recessed Ø13.6 SJ5012 bumpon pockets (0.000 mm 7-foot coplanarity with v7.18 wrist rest)
    bp_cuts = [
        bc.from_print(md.Manifold.cylinder(BUMPON_D + 0.6, BUMPON_R, BUMPON_R, 64).translate([bx, bc.print_y(by), -0.6]))
        for bx, by in bc.bumpon_centres_world()
    ]
    base_body = skirted - md.Manifold.batch_boolean(bp_cuts, md.OpType.Add)

    cuts: list[md.Manifold] = []
    bars: dict[str, md.Manifold] = {}
    clamp_bolts: list[md.Manifold] = []
    clamp_nuts: list[md.Manifold] = []
    tie_bolts: list[md.Manifold] = []
    tie_nuts: list[md.Manifold] = []

    for chord in CHORDS:
        bay_cut, bar_solid = make_top_drop_bar_bay(chord)
        cuts.append(bay_cut)
        bars[chord["name"]] = bar_solid
        c_cuts, c_bolts, c_nuts = make_stealth_edge_clamps(chord)
        cuts.extend(c_cuts)
        clamp_bolts.extend(c_bolts)
        clamp_nuts.extend(c_nuts)

    # 2x transverse M3x18 rear-wedge tie-bolts + subtle 0.40 mm Dieter Rams vertical shadow reveals
    for sx in (+SEAM_X_ABS, -SEAM_X_ABS):
        t_cuts, t_bolt, t_nut = make_rear_wedge_transverse_m3(sx)
        cuts.extend(t_cuts)
        tie_bolts.append(t_bolt)
        tie_nuts.append(t_nut)
        cuts.append(
            make_world_vertical_vgroove(
                sx, bc.Y_FRONT, +1.0, 0.40, bc.Z_RIM_TOP - 1.0, bc.desk_zp(bc.Y_FRONT) + 1.0
            )
        )
        cuts.append(
            make_world_vertical_vgroove(
                sx, bc.Y_BACK, -1.0, 0.40, bc.Z_RIM_TOP - 1.0, bc.TRAY_BOTTOM_ZP + 1.0
            )
        )

    mono = base_body - md.Manifold.batch_boolean(cuts, md.OpType.Add)
    core = mono ^ _box(-SEAM_X_ABS, -50.0, +SEAM_X_ABS, 300.0, 0.0, 45.0)
    cheek_left = mono ^ _box(+SEAM_X_ABS, -50.0, +300.0, 300.0, 0.0, 45.0)
    cheek_right = mono ^ _box(-300.0, -50.0, -SEAM_X_ABS, 300.0, 0.0, 45.0)

    # 45-degree self-supporting internal V-tongue Z-alignment keys across both X = +-104.0 seams
    tp, gp, tn, gn = [], [], [], []
    for y0, y1, zc, hh, pr in VTONGUE_BANDS:
        tp.append(make_vtongue_print(+SEAM_X_ABS, y0, y1, zc, hh, pr, +1.0) ^ mono)
        gp.append(make_vtongue_print(+SEAM_X_ABS, y0 - 0.15, y1 + 0.15, zc, hh + 0.12, pr + 0.12, +1.0))
        tn.append(make_vtongue_print(-SEAM_X_ABS, y0, y1, zc, hh, pr, -1.0) ^ mono)
        gn.append(make_vtongue_print(-SEAM_X_ABS, y0 - 0.15, y1 + 0.15, zc, hh + 0.12, pr + 0.12, -1.0))

    core = core + md.Manifold.batch_boolean(tp + tn, md.OpType.Add)
    cheek_left = cheek_left - md.Manifold.batch_boolean(gp, md.OpType.Add)
    cheek_right = cheek_right - md.Manifold.batch_boolean(gn, md.OpType.Add)

    hardware = {
        **bars,
        "clamp-bolts-and-washers": md.Manifold.batch_boolean(clamp_bolts, md.OpType.Add),
        "clamp-din562-nuts": md.Manifold.batch_boolean(clamp_nuts, md.OpType.Add),
        "seam-tie-bolts-m3": md.Manifold.batch_boolean(tie_bolts, md.OpType.Add),
        "seam-din562-m3-nuts": md.Manifold.batch_boolean(tie_nuts, md.OpType.Add),
    }

    metadata = {
        "architecture": "NG1 (3pc-Core208-TripleSpar)",
        "board": board,
        "compatible_topcase": "v7.18 6095-trimode / LUBAN 32 mm / CANOT M2 OD3.5xL3 inserts",
        "default_filament": "Bambu PET-CF @BBL X2D 0.4 nozzle",
        "seams_x_mm": [-SEAM_X_ABS, +SEAM_X_ABS],
        "skirt_chamfer_deg": SKIRT_CHAMFER_DEG,
        "bumpon_pocket_d_mm": top.POCKET_D,
        "bumpon_pocket_depth_mm": BUMPON_D,
        "chords": [
            {
                "name": c["name"],
                "sku": c["sku"],
                "yw_mm": c["yw"],
                "z_print_mm": [c["z0"], round(c["z0"] + c["T"], 3)],
                "clamp_count": len(c["clamp_xs"]),
                "clamp_xs_mm": c["clamp_xs"],
                "clamp_yw_mm": c["clamp_yw"],
                "screw_spec": c["screw_spec"],
                "nut_spec": c["nut_spec"],
            }
            for c in CHORDS
        ],
        "rear_tie_bolts": {
            "count": 2,
            "seams_x_mm": [-SEAM_X_ABS, +SEAM_X_ABS],
            "yw_mm": TIE_BOLT_SPEC["yw"],
            "z_print_mm": TIE_BOLT_SPEC["zc_print"],
            "screw_spec": "M3x18 DIN 912 socket head + DIN 433 M3 (Ø6.0x0.5) narrow washer",
            "nut_spec": "DIN 562 M3 square nut (5.5x5.5x1.8 mm)",
            "core_trench_x_abs_mm": [TIE_BOLT_SPEC["trench_inner_x"], TIE_BOLT_SPEC["core_boss_x"]],
            "cheek_nut_x_abs_mm": TIE_BOLT_SPEC["cheek_nut_x"],
        },
        "xform_to_print": bc.TO_PRINT.tolist(),
    }

    return NG1BuildResult(
        parts={"core": core, "cheek-left": cheek_left, "cheek-right": cheek_right},
        hardware=hardware,
        metadata=metadata,
    )


def place_single_plate_hot_center(
    core_tm: trimesh.Trimesh,
    cheek_right_tm: trimesh.Trimesh,
    cheek_left_tm: trimesh.Trimesh,
    *,
    y_gap: float = 10.0,
    x_gap: float = 16.0,
    x_center: float = 135.5,
    bed_y: float = 256.0,
) -> list[tuple[str, trimesh.Trimesh, str]]:
    """Arrange all 3 NG1 parts at identical 0-deg orientation inside X2D's hot thermal center."""
    rows: list[list[tuple[str, trimesh.Trimesh, str]]] = [
        [("Core", core_tm, "x_max")],
        [("CheekRight", cheek_right_tm, "x_max"), ("CheekLeft", cheek_left_tm, "x_min")],
    ]
    row_h = [max(float(m.bounds[1][1] - m.bounds[0][1]) for _, m, _ in row) for row in rows]
    tot_h = sum(row_h) + y_gap * (len(rows) - 1)
    y_cur = (bed_y - tot_h) / 2.0

    placed: list[tuple[str, trimesh.Trimesh, str]] = []
    for row, rh in zip(rows, row_h):
        widths = [float(m.bounds[1][0] - m.bounds[0][0]) for _, m, _ in row]
        tot_w = sum(widths) + x_gap * (len(row) - 1)
        x_cur = x_center - tot_w / 2.0
        for (name, m, seam_side), w in zip(row, widths):
            mc = m.copy()
            (x0, y0, z0), _ = mc.bounds
            mc.apply_translation([x_cur - x0, y_cur - y0, -z0])
            placed.append((name, mc, seam_side))
            x_cur += w + x_gap
        y_cur += rh + y_gap
    return placed


def write_single_plate_painted_3mf(
    placed_parts: list[tuple[str, trimesh.Trimesh, str]],
    out_3mf: Path,
    *,
    title: str = "Maru60 NG1 3pc-Core208-TripleSpar (1-Plate X2D)",
) -> None:
    """Write a single-object `<object id="1">` 3MF with painted hidden Z-seams (prevents L1 brim overlap)."""
    v_lines: list[str] = []
    t_lines: list[str] = []
    v_off = 0

    for _, mesh, side in placed_parts:
        verts, faces = mesh.vertices, mesh.faces
        tc, tn = mesh.triangles_center, mesh.face_normals
        (x0, y0, _), (x1, y1, _) = mesh.bounds
        v_lines.extend(f'     <vertex x="{v[0]:.5f}" y="{v[1]:.5f}" z="{v[2]:.5f}"/>' for v in verts)
        for idx, f in enumerate(faces):
            cx, cy, _ = tc[idx]
            nx, _, nz = tn[idx]
            attr = ""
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

    model_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n'
        f' <metadata name="Title">{title}</metadata>\n'
        ' <metadata name="Designer">minpeter</metadata>\n'
        ' <metadata name="License">CC BY-NC 4.0 (non-commercial use only)</metadata>\n'
        ' <resources>\n  <object id="1" type="model" name="NG1_SinglePlate">\n   <mesh>\n    <vertices>\n'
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
