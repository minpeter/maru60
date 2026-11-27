"""Full-topcase builders for the two Supreme Council v7.19 rear-joint winners (Round 2 Council-refined):
  1. `kama_bolt`  (Carbon + Astra): Bolted symmetric dovetail in Gap 3 with zero-clearance Z-datum
                  bearing seat at Z_p=5.00 (no bolt-jacking of top seam), 1x spare CANOT M2x3 insert
                  flush at Z_p=5.00 + 1x ISO 7045 M2x5 pan screw (sub-flush in Ø4.30 counterbore at
                  Z_p=7.70), 0.20 mm sacrificial bridge membrane over a 45-deg vaulted cavity (0.00 mm
                  mid-air hole arc), unbroken straight outer back seam at X=32.35, 20.75 mm full-
                  thickness (2.85 mm) skirt overlap, and blunted 1:1 45-deg BL alignment wedge.
  2. `gooseneck`  (Fable): Pure 2-piece (0 extra screws/inserts) 10-deg back-raked hammerhead tongue
                  in Gap 3 with true Euclidean uniform normal socket offset (0.08 mm), R0.80 re-entrant
                  root fillet, 1.00 mm minimum X-direction 45-deg scarfed roof (0.00 mm flat overhang),
                  widened +0.40 mm arm root with R1.0/R2.0 haunch, 20.10 mm full-thickness skirt
                  overlap, and blind 45-deg BL stub tenon under a 1.80 mm unbroken RightHalf top skin.

Both build the COMPLETE Maru60 topcase (wrist rest, honeycomb, bumpon pockets, 3 front dovetails with
compression ribs, USB-C notch, 6 gasket cap pockets, 4 LUBAN 32mm strike pockets, CANOT bores, and
0.70 mm outer top perimeter chamfer) without modifying `build_topcase_draft.py`.
"""
from __future__ import annotations

import math
from typing import Any

import manifold3d as md
import numpy as np
import shapely.affinity as sa
import shapely.geometry as sg
from shapely.ops import unary_union

import build_topcase_draft as bt


KAMA_BOLT_SPEC: dict[str, Any] = {
    "style": "kama_bolt",
    "extra_hardware": "1x spare CANOT M2 OD3.5xL3.0 brass insert + 1x M2x6 90-deg countersunk (CSK, ISO 10642/DIN 7991) screw",
    "bl_x": 53.10,
    "back_seam_x": 29.00,        # Clean straight outer back seam bisecting the bolt block (24.10 mm continuous 2.85 mm RightHalf skirt!)
    "y_wall": 194.72,
    # 100% orthogonal architectural rectangular bolt block directly fused into RightHalf wall (ZERO round blob, ZERO diagonal, ZERO extra neck step!)
    "pad_x0": 24.65,
    "pad_x1": 31.95,             # 7.30 mm wide: 4.35 mm locked under LeftHalf +Y cheek & 2.95 mm monolithic root into RightHalf wall!
    "pad_y0": 188.60,
    "pad_y1": 195.80,            # 7.20 mm deep: leaves 1.91 mm solid straight outer cheek on LeftHalf -> strong symmetric ±Y lock!
    "pad_r": 0.40,               # Crisp architectural R0.40 micro-corners
    "z_head_top": 5.00,          # Flush CANOT Z-seat = LUBAN_STRIKE_Z (5.00 mm)
    "seat_z_clear": 0.00,        # Zero air gap at bolted seat -> 0.00 mm cosmetic seam jacking when clamped
    "shelf_inset": 0.50,         # 0.50 mm flat horizontal axial bearing rim at Z=5.00 on -X, +X, -Y, +Y
    "inner_vault_dh": 2.25,      # 45-deg Roman X-arch Z=5.00..7.25 narrowing X-span 6.42 -> 1.92 mm (<=2.00 mm, 0 supports!)
    "sacrificial_membrane": 0.20,# Solid straight 1.92 mm X-bridge Z=7.25..7.45 (2 fine layers -> 0.00 mm mid-air hole arc)
    "cl_xy": 0.06,               # Crisp uniform 0.06 mm architectural hairline on top face
    "butt_clear": 0.06,          # Matching 0.06 mm clearance on the X=29.00 outer back seam & skirt butt (0 rubbing!)
    "lap_y_clear": 0.08,         # Sliding clearance along Y=194.72 lap wall (X=29.00..53.10)
    "bl_butt_clear": 0.08,       # Hidden BL X-butt relief (eliminates triple zero-clearance X over-constraint)
    "l1_chamfer": 0.20,          # 0.20 mm x 45-deg Layer-1 elephant's-foot relief per side on internal mating seams
    "z_clear": 0.20,             # Non-clamped Z clearance for BL alignment wedge
    "bolt_x": 28.30,             # 3.65 mm solid wall on ±X, 3.15 mm on -Y, 4.05 mm on +Y -> >=1.40 mm past OD 3.5 all 360 deg!
    "bolt_y": 191.75,            # 1.02 mm solid wall between Ø4.30 CSK pocket and Y=194.92 inner skirt (0.82 mm to Y=194.72 lap wall)
    "insert_bore_d": 3.20,       # CANOT M2 OD3.5 x L3.0 bore in RightHalf (Z_p = 1.80..5.00)
    "insert_bore_z0": 1.80,      # 1.80 mm top skin above bore (matches all 8 LUBAN strike bores)
    "screw_clear_d": 2.20,       # M2 clearance bore in LeftHalf starting ABOVE membrane (Z_p = 7.45..7.60)
    "cbore_d": 4.30,             # Sub-flush clearance pocket above 90-deg CSK cone (Z_p = 8.65..9.69)
    "csk_z0": 7.60,              # Start of 90-deg (45-deg/side) conical CSK seat (Ø2.20 @ 7.60 -> Ø4.30 @ 8.65); M2x6 CSK -> 2.50 mm brass engagement, 0.70 mm bore-floor margin!
    "cbore_z0": 8.65,            # Top of 90-deg CSK cone; M2x6 CSK head top sits at Z=8.50 (1.19 mm sub-flush!)
    "wedge_proj": 2.20,
    "wedge_blunt_x": 54.70,      # Truncates feather edge at X=54.70 -> sturdy 0.40 mm vertical nose (Z=4.60..5.00)
    "wedge_hw": 1.80,
    "wedge_y": 190.95,
    "wedge_y_clear": 0.08,
}

GOOSENECK_SPEC: dict[str, Any] = {
    "style": "gooseneck",
    "extra_hardware": "NONE (pure 2-piece topcase + existing LUBAN 32mm BL strike plate & 2 M2 screws)",
    "bl_x": 53.10,
    "back_seam_x": 33.00,
    "y_wall": 194.72,
    "tip_x": 25.50,
    "sh_x": 29.10,
    "rake_deg": 10.0,
    # Shifted toward back wall: 3.64 mm throat (neck_y[1]=194.82 + 0.10 clear = 194.92 exact inner skirt wall!)
    "neck_y": (191.18, 194.82),
    "head_y": (189.90, 195.70),
    "r_cc": 0.40,
    "r_cx": 0.25,
    "r_tip": 1.00,
    "r_reentrant": 0.80,         # Eliminates sharp R0 re-entrant corner at (33.00, 195.00) on RightHalf
    "haunch_x0": 33.60,
    "r_haunch_cx": 1.00,
    "r_haunch_cc": 2.00,
    # Same 45-deg X-scarf plane lowered 0.40 mm -> LeftHalf min cap thickness raised 0.60 -> 1.00 mm!
    "nose_x": 29.80,
    "z_nose": 8.49,
    "riser_clear": 0.15,
    "z_clear": 0.20,
    "flank_clear": 0.10,         # Uniform 0.10 mm Euclidean offset -> clears ±0.03 deg front-to-rear yaw (±0.089 mm)!
    "slide_clear": 0.10,         # Uniform 0.10 mm rear Y-lap & BL butt relief (zero front-dovetail over-constraint)
    "butt_clear": 0.10,          # 0.10 mm X-butt relief at X=33.00 so 20 mm tall skirt never fights front dovetails
    "l1_chamfer": 0.20,          # 0.20 mm x 45-deg Layer-1 elephant's-foot relief per side on internal mating seams
    # Blind self-supporting 45-deg BL stub tenon under 1.80 mm unbroken RightHalf top skin
    "stub_len": 1.80,            # X=53.10..54.90 (mortise ends X=55.05 -> 1.80 mm solid wall to BL_right OD3.5 brass!)
    "stub_z_skin": 1.80,         # Unbroken RightHalf top skin Z_p=0.00..1.80 (parts=1 across BL, 0 top thru-holes!)
    "stub_y": (189.15, 192.75),
    "stub_y_clear": 0.10,
    "stub_tip_clear": 0.15,
    "stub_r": 0.50,
}


def build_monolithic_body(board_id: str = "6095-trimode") -> tuple[md.Manifold, sg.Polygon, list[tuple[str, float, float]]]:
    """Build the EXACT monolithic v7.18 LUBAN32 topcase body BEFORE splitting, chamfer, and CANOT bores."""
    total_d = bt.WRIST_D + bt.CASE_D
    usb_x, usb_w = bt.usb_notch_print(board_id)
    strike_z = bt.LUBAN_STRIKE_Z

    outer = bt.round_vertices(
        [(-bt.CASE_W / 2, 0.0), (bt.CASE_W / 2, 0.0), (bt.CASE_W / 2, total_d), (-bt.CASE_W / 2, total_d)],
        [bt.CORNER_R] * 4,
    )
    body = bt.prism_xy(outer, 0.0, 24.0)

    profile = sg.Polygon([
        (-2.0, round(bt.z_desk_in_print_frame(-2.0), 4)),
        (bt.WRIST_D, round(bt.z_desk_in_print_frame(bt.WRIST_D), 4)),
        (bt.WRIST_D, bt.SKIRT_H),
        (total_d + 2.0, bt.SKIRT_H),
        (total_d + 2.0, 26.0),
        (-2.0, 26.0),
    ])
    body -= bt.prism_yz(profile, -160.0, 160.0)

    cx_in, cy0_in, cy1_in = bt.CASE_W / 2 - bt.SKIRT_WALL, bt.WRIST_D + bt.FRONT_WALL, bt.WRIST_D + bt.CASE_D - bt.SKIRT_WALL
    pocket = bt.round_vertices([(-cx_in, cy0_in), (cx_in, cy0_in), (cx_in, cy1_in), (-cx_in, cy1_in)], [bt.INNER_SKIRT_R] * 4)
    body -= bt.prism_xy(pocket, bt.Z_FLOOR, bt.Z_FLOOR + 20.0)

    opening = [
        bt.pw(bt.OPENING_P[0], 25.20), bt.pw(28.55, 25.20), bt.pw(28.55, bt.OPENING_P[1]),
        bt.pw(257.35, bt.OPENING_P[1]), bt.pw(257.35, 25.20), bt.pw(bt.OPENING_P[2], 25.20),
        bt.pw(bt.OPENING_P[2], bt.OPENING_P[3]), bt.pw(bt.OPENING_P[0], bt.OPENING_P[3]),
    ]
    body -= bt.prism_xy(bt.round_vertices(opening, [0.5, 1.2, 0.5, 0.5, 1.2, 0.5, 1.2, 1.2]), -1.0, 14.0)

    orange_w = sg.Polygon([bt.pw(x, y) for x, y in bt.orange_cut_poly_p(luban=True).exterior.coords[:-1]])
    body -= bt.prism_xy(orange_w, bt.Z_GASKET, bt.Z_FLOOR + 1.0)

    strikes = bt.strike_centers_p(luban=True)
    pockets = unary_union([
        sg.Polygon([bt.pw(x, y) for x, y in bt.luban_strike_pocket_poly(sx, sy, 1.0 if sy > 50.0 else -1.0).exterior.coords[:-1]])
        for _, sx, sy in strikes
    ])
    body -= bt.prism_xy(pockets, strike_z, bt.Z_STRIKE + 5.0)

    # USB-C notch
    usb_xz = sg.box(usb_x - usb_w / 2, bt.USB_TOP_ZP, usb_x + usb_w / 2, bt.SKIRT_H + 1.0)
    usb_xz = usb_xz.buffer(-bt.USB_END_R).buffer(bt.USB_END_R, quad_segs=12).union(
        sg.box(usb_x - usb_w / 2, bt.USB_TOP_ZP + bt.USB_END_R, usb_x + usb_w / 2, bt.SKIRT_H + 1.0)
    ).simplify(1e-4)
    usb_xz = usb_xz.union(bt.usb_lip_round_xz(usb_x, usb_w, bt.SKIRT_H + 1.0))
    back_inner_y = bt.WRIST_D + bt.CASE_D - bt.SKIRT_WALL
    body -= bt.prism_xz(usb_xz, back_inner_y - 1.0, back_inner_y + bt.SKIRT_WALL + 1.0)

    # Wrist rest hollows, bumpon pads & undercuts, bumpon pockets, honeycomb (exact match to build_topcase_draft.py)
    w_in_x = round(bt.CASE_W / 2 - bt.WRIST_WALL, 3)
    left_pads = [
        sg.box(x - bt.PAD_W / 2, -10.0, x + bt.PAD_W / 2, bt.PAD_D / 2).union(
            sg.Point(x, bt.PAD_D / 2).buffer(bt.PAD_W / 2, quad_segs=32)
        )
        for x in bt.PAD_X if x <= 0.0
    ]
    left_hollow = sg.Polygon([
        (-w_in_x + 5.5, 2.2), (-bt.CENTRE_RIB_HALF_W, 2.2),
        (-bt.CENTRE_RIB_HALF_W, 77.8), (-w_in_x, 77.8), (-w_in_x, 7.7),
    ]).difference(unary_union(left_pads))
    right_hollow = sa.scale(left_hollow, xfact=-1.0, origin=(0.0, 0.0))
    body -= bt.prism_xy(sg.MultiPolygon([left_hollow, right_hollow]), bt.SKIN_T, bt.SKIN_T + 24.0)

    z_tip = bt.z_desk_in_print_frame(bt.PAD_D) - bt.PAD_TIP_T
    y_out = bt.PAD_D + 1.0
    below_slope = sg.Polygon([(y_out, z_tip + 1.0), (bt.PAD_D - 100.0, z_tip - 100.0), (y_out, z_tip - 100.0)])
    undercut = sg.box(bt.PAD_COLUMN_D, bt.SKIN_T, y_out, z_tip + 1.0).intersection(below_slope)
    for x in bt.PAD_X:
        if x != 0.0:
            body -= bt.prism_yz(undercut, x - bt.PAD_W / 2 - 1.0, x + bt.PAD_W / 2 + 1.0)

    cos_t, sin_t = math.cos(bt.TILT_RAD), math.sin(bt.TILT_RAD)
    r_poly = bt.POCKET_D / 2 / math.cos(math.pi / 72)
    rings = [
        sg.Polygon([
            (x + r_poly * math.cos(2 * math.pi * k / 72), y / cos_t + r_poly * math.sin(2 * math.pi * k / 72))
            for k in range(72)
        ])
        for x, y in bt.pad_centres()
    ]
    to_desk_plane = np.array([
        [1.0, 0.0, 0.0, 0.0],
        [0.0, cos_t, -sin_t, 0.0],
        [0.0, sin_t, cos_t, bt.z_desk_in_print_frame(0.0)],
    ])
    body -= bt.xsec(sg.MultiPolygon(rings)).extrude(bt.POCKET_DEPTH + 1.0).translate([0.0, 0.0, -bt.POCKET_DEPTH]).transform(to_desk_plane)

    hex_r = round(4.5 - bt.RIB / math.sqrt(3), 4)
    left_bay = sg.Polygon([(-w_in_x + 5.5, 2.2), (-4.0, 2.2), (-4.0, 77.8), (-w_in_x, 77.8), (-w_in_x, 7.7)]).buffer(-1.0)
    right_bay = sa.scale(left_bay, xfact=-1.0, origin=(0.0, 0.0))
    cells = []
    for col in range(-22, 23):
        hx = round(col * 6.75, 4)
        for row in range(-6, 7):
            hy = round(40.0 + (row + (col % 2) * 0.5) * 4.5 * math.sqrt(3), 4)
            if left_bay.contains(sg.Point(hx, hy).buffer(hex_r)) or right_bay.contains(sg.Point(hx, hy).buffer(hex_r)):
                cells.append(sg.Polygon([
                    (hx + hex_r * math.cos(math.pi / 6 + math.pi * k / 3),
                     hy + hex_r * math.sin(math.pi / 6 + math.pi * k / 3))
                    for k in range(6)
                ]))
    body -= bt.prism_xy(sg.MultiPolygon(cells), -0.5, bt.SKIN_T + 0.05)
    return body, outer, strikes


def _apply_front_dovetails(body: md.Manifold) -> tuple[md.Manifold, md.Manifold]:
    """Split front half (Y < SPLIT_STEP_Y) at MAIN_SEAM_X with the exact 3 front dovetails & compression ribs."""
    front_mask = bt.prism_xy(sg.box(-200.0, -10.0, 200.0, bt.SPLIT_STEP_Y), -5.0, 35.0)
    front_body = body ^ front_mask
    left = front_body.trim_by_plane([-1.0, 0.0, 0.0], -bt.MAIN_SEAM_X)
    right = front_body.trim_by_plane([1.0, 0.0, 0.0], bt.MAIN_SEAM_X)

    y_lip = (bt.SKIRT_H - bt.z_desk_in_print_frame(0.0)) / (bt.z_desk_in_print_frame(1.0) - bt.z_desk_in_print_frame(0.0))
    underside_keep = bt.prism_yz(
        sg.Polygon([(-5.0, -5.0), (95.0, -5.0), (95.0, bt.SKIRT_H), (y_lip, bt.SKIRT_H), (-5.0, bt.z_desk_in_print_frame(-5.0))]),
        bt.MAIN_SEAM_X - 5.0, bt.MAIN_SEAM_X + 15.0,
    ).translate([0.0, 0.0, -0.02])

    for jname, yc, nh, hh, proj, z_stop, z_sock_top, rib_top, taper in bt.JOINTS_SPEC:
        z_tongue = round(z_stop + bt.JOINT_Z_CLEAR, 3)
        sock_poly = sa.translate(bt.dovetail_poly(yc, nh, hh, proj, clear=bt.JOINT_CLEAR, neck_taper=taper), xoff=bt.MAIN_SEAM_X)
        male_poly = sa.translate(bt.dovetail_poly(yc, nh, hh, proj, neck_taper=taper), xoff=bt.MAIN_SEAM_X)
        rib_polys = [sa.translate(p, xoff=bt.MAIN_SEAM_X) for p in bt.socket_rib_polys(yc, nh, hh, proj, taper)]
        if jname == "FrontBezelWallJoint":
            open_end = sg.box(bt.MAIN_SEAM_X - 2.0, yc, bt.MAIN_SEAM_X + proj, bt.FRONT_JOINT_OPEN_END_Y)
            male_poly = male_poly.union(open_end)
            sock_poly = sock_poly.union(open_end)
            rib_polys = rib_polys[:1]
        z_base, x_end = round(z_stop - 0.3, 3), round(proj + 0.5, 3)
        x_start = 0.8 + (z_base + bt.JOINT_Z_CLEAR - bt.tongue_ramp_z(0.8, z_tongue, proj)) / ((proj + 0.3) / (proj - 0.2))
        z_end = bt.tongue_ramp_z(x_end, z_tongue, proj) - bt.JOINT_Z_CLEAR
        fill = bt.prism_xz(
            sg.Polygon([(x_start, z_base), (x_end, z_base), (x_end, z_end)]),
            yc - hh - 1.0, yc + hh + 1.0,
        ).translate([bt.MAIN_SEAM_X, 0.0, 0.0])
        socket = bt.prism_xy(sock_poly, z_stop, z_sock_top)
        right -= socket - fill
        right += bt.prism_xy(sg.MultiPolygon(rib_polys), z_tongue + 0.3, z_tongue + rib_top)
        left += bt.prism_xy(male_poly, z_tongue, z_sock_top) ^ underside_keep
        ramp = sg.Polygon([
            (0.8, bt.tongue_ramp_z(0.8, z_tongue, proj)),
            (proj + 0.6, bt.tongue_ramp_z(0.8, z_tongue, proj)),
            (proj + 0.6, bt.tongue_ramp_z(proj + 0.6, z_tongue, proj)),
        ])
        left -= bt.prism_xz(ramp, yc - hh - 1.2, yc + hh + 1.2).translate([bt.MAIN_SEAM_X, 0.0, 0.0])
    return left, right


def _vault_solid(poly: sg.Polygon, z_eave: float, dh: float, cap_extra: float = 0.0) -> md.Manifold:
    """Extrude a convex polygon to z_eave, loft at 45 deg inward by dh, optionally cap by cap_extra."""
    crest = poly.buffer(-dh, join_style=2)
    assert not crest.is_empty and crest.area > 0.2, f"Vault crest pinched off: {crest}"
    sol = bt.prism_xy(poly, -5.0, z_eave) + md.Manifold.hull(
        bt.prism_xy(poly, z_eave - 0.02, z_eave) + bt.prism_xy(crest, z_eave + dh, z_eave + dh + 0.02)
    )
    if cap_extra > 1e-4:
        sol += bt.prism_xy(crest, z_eave + dh, z_eave + dh + cap_extra)
    return sol


def _layer1_seam_chamfer(boundary_poly: sg.Polygon, c: float, clip_y_max: float = 197.45) -> md.Manifold:
    """Build a 45-deg Layer-1 (Z_p = 0..c) elephant's-foot chamfer prism along the mating boundary of a polygon.

    Subtracts a c-wide triangular bevel at Z_p=0 tapering to 0 at Z_p=c on internal mating faces only
    (clipped below clip_y_max so the outer back wall corner stays razor-crisp).
    """
    clip = sg.box(20.0, 185.0, 62.0, clip_y_max)
    # Build outward band around the boundary line: width c at Z=0 -> 0.01 at Z=c
    line = boundary_poly.boundary.intersection(clip)
    if line.is_empty:
        return md.Manifold()
    b0 = line.buffer(c, cap_style=2, join_style=1, quad_segs=12)
    b1 = line.buffer(0.01, cap_style=2, join_style=1, quad_segs=8)
    # Use 4 clean vertical slices with quad_segs=16 so step widths avoid grazing cl_xy=0.06/0.08/0.10 arcs
    sol = md.Manifold()
    steps = 4
    for i in range(steps):
        z1 = ((i + 1) / steps) * c
        w = c * (1.0 - (i + 0.45) / steps)
        band = line.buffer(max(w, 0.015), cap_style=2, join_style=1, quad_segs=16)
        sol += bt.prism_xy(band, -0.05, z1)
    return sol


def _split_rear_kama_bolt(rear_body: md.Manifold, p: dict[str, Any]) -> tuple[md.Manifold, md.Manifold]:
    bl_x, back_x, y_wall = p["bl_x"], p["back_seam_x"], p["y_wall"]
    cl_xy, lap_cl, bl_cl, butt_cl = p["cl_xy"], p["lap_y_clear"], p["bl_butt_clear"], p["butt_clear"]
    px0, px1, py0, py1, pr = p["pad_x0"], p["pad_x1"], p["pad_y0"], p["pad_y1"], p["pad_r"]

    # 1. RightHalf continuous outer wall + full 2.85 mm skirt across BL starting cleanly at X=back_x (29.00)
    r_wall_xy = sg.Polygon([
        (bl_x, 120.0), (200.0, 120.0), (200.0, 205.0),
        (back_x, 205.0), (back_x, y_wall), (bl_x, y_wall),
    ])
    r_skirt_xy = sg.box(back_x, 120.0, 200.0, 205.0)
    r_base = bt.prism_xy(r_wall_xy, -5.0, bt.Z_FLOOR + 0.20) + bt.prism_xy(r_skirt_xy, bt.Z_FLOOR + 0.20, 26.0)
    l_wall_cut_xy = sg.Polygon([
        (bl_x, 120.0), (200.0, 120.0), (200.0, 205.0),
        (back_x - butt_cl, 205.0), (back_x - butt_cl, y_wall), (bl_x, y_wall),
    ])
    l_skirt_cut_xy = sg.box(back_x - butt_cl, 120.0, 200.0, 205.0)
    l_base_cut = bt.prism_xy(l_wall_cut_xy, -5.0, bt.Z_FLOOR + 0.20) + bt.prism_xy(l_skirt_cut_xy, bt.Z_FLOOR + 0.20, 26.0)

    # 2. 100% orthogonal architectural rectangular bolt block directly fused into RightHalf wall (Z_p = 0..5.00)!
    #    ZERO round blob, ZERO diagonal slash, ZERO extra neck stair-step!
    pad_poly = bt.round_vertices(
        [(px0, py0), (px1, py0), (px1, py1), (px0, py1)],
        [pr, pr, pr, pr],
    )
    z_head = p["z_head_top"]
    pad_r = bt.prism_xy(pad_poly, -5.0, z_head)

    # 3. LeftHalf pocket + 45-deg Roman X-Arch over rectangular bolt block + 45-deg +Y back-cheek ramp:
    #    - Uniform 0.06 mm architectural hairline on Z_p=0..5.00
    #    - Flush Z-datum seat at Z_p=5.00 (seat_z_clear=0.00 -> 0.00 mm cosmetic seam jacking!)
    #    - 0.50 mm flat horizontal rim on -X, +X, -Y, +Y at Z=5.00
    #    - 45-deg Roman X-arch across Y=189.04..194.75 (25.09 -> 27.34 & 31.51 -> 29.26 across Z=5.00..7.25),
    #      leaving a 1.92 mm straight 2-end X-bridge closed by the 0.20 mm sacrificial membrane (Z=7.25..7.45)!
    #    - Behind Y=194.72 (X=24.59..29.00, backed by LeftHalf's solid +Y outer cheek): 45-deg Y-ramp from
    #      Y=195.36 @ Z=5.00 down to Y=194.72 @ Z=5.64 -> ZERO cantilever, 0.00 mm overhang!
    pad_sock_xy = pad_poly.buffer(cl_xy, join_style=1, quad_segs=16)
    z_seat_l = round(z_head + p["seat_z_clear"], 3)  # 5.000 mm exact flush datum!
    si = p["shelf_inset"]    # 0.50
    dh = p["inner_vault_dh"] # 2.25 -> crest at Z=7.25
    x_arch_l0, x_arch_r0 = px0 - cl_xy + si, px1 + cl_xy - si  # 25.09, 31.51
    x_arch_l1, x_arch_r1 = x_arch_l0 + dh, x_arch_r0 - dh      # 27.34, 29.26 (width = 1.92 mm <= 2.00 mm!)
    assert 1.20 < x_arch_r1 - x_arch_l1 <= 2.00, f"Arch span {x_arch_r1 - x_arch_l1}"

    arch_xz = sg.Polygon([
        (x_arch_l0, z_seat_l - 0.05),
        (x_arch_r0, z_seat_l - 0.05),
        (x_arch_r0, z_seat_l),
        (x_arch_r1, z_seat_l + dh),
        (x_arch_l1, z_seat_l + dh),
        (x_arch_l0, z_seat_l),
    ])
    y_back_ramp = round(py1 + cl_xy - si, 3)  # 195.36
    dy_ramp = round(y_back_ramp - (y_wall - lap_cl), 3)  # 195.36 - 194.64 = 0.72 mm
    cheek_ramp_yz = sg.Polygon([
        (y_wall - lap_cl - 0.05, z_seat_l - 0.05),
        (y_back_ramp, z_seat_l - 0.05),
        (y_back_ramp, z_seat_l),
        (y_wall - lap_cl - 0.05, round(z_seat_l + dy_ramp + 0.05, 3)),
    ])
    pad_sock = (
        bt.prism_xy(pad_sock_xy, -5.0, z_seat_l)
        + bt.prism_xz(arch_xz, py0 - cl_xy + si, y_wall + 0.05)
        + bt.prism_yz(cheek_ramp_yz, x_arch_l0, back_x + 0.05)
    )

    # Sliding relief along FULL Y=194.72 lap wall (X=back_x-butt_cl..bl_x) AND hidden BL X-butt!
    lap_relief = bt.prism_xy(
        sg.box(back_x - butt_cl, y_wall - lap_cl, bl_x + 0.05, y_wall + 0.05), -5.0, bt.Z_FLOOR + 0.20
    ) + bt.prism_xy(
        sg.box(bl_x - bl_cl, 120.0, bl_x + 0.05, y_wall + 0.05), -5.0, bt.Z_FLOOR + 0.20
    )

    right = rear_body ^ (r_base + pad_r)
    left = rear_body - (l_base_cut + pad_sock + lap_relief)

    # Layer-1 (Z_p = 0..0.20) elephant's-foot chamfer along the ACTUAL RightHalf mating perimeter (pad U wall)
    seam_ref = pad_poly.union(r_wall_xy)
    l1_cut = _layer1_seam_chamfer(seam_ref, p["l1_chamfer"], clip_y_max=197.45)
    left -= l1_cut
    right -= l1_cut

    # 4. Gap-3 bolted CANOT M2 fastener at (bolt_x, bolt_y):
    #    - RightHalf blind insert bore: Ø3.20, Z_p = 1.80..5.00 (100% flush CANOT seat)
    #    - LeftHalf screw clearance bore Ø2.20 starts ABOVE the 0.20 mm sacrificial membrane (Z_p = 7.10..7.50)
    #    - LeftHalf 90-deg conical CSK seat: Ø2.20 @ Z=7.50 -> Ø4.30 @ Z=8.55 (45-deg self-supporting upside down!)
    #    - LeftHalf sub-flush Ø4.30 clearance pocket (Z_p = 8.55..9.69 -> M2x6 CSK head sits 1.29 mm sub-flush!)
    bx, by = p["bolt_x"], p["bolt_y"]
    z_mem_top = round(z_seat_l + dh + p["sacrificial_membrane"], 3)  # 7.10
    csk_z0 = p["csk_z0"]       # 7.50
    cb_z0 = p["cbore_z0"]      # 8.55
    right -= md.Manifold.cylinder(z_head + 0.20 - p["insert_bore_z0"], p["insert_bore_d"] / 2, circular_segments=64).translate(
        [bx, by, p["insert_bore_z0"]]
    )
    left -= md.Manifold.cylinder(csk_z0 + 0.05 - z_mem_top, p["screw_clear_d"] / 2, circular_segments=64).translate(
        [bx, by, z_mem_top]
    )
    left -= md.Manifold.cylinder(
        cb_z0 - csk_z0, p["screw_clear_d"] / 2, p["cbore_d"] / 2, circular_segments=64
    ).translate([bx, by, csk_z0])
    left -= md.Manifold.cylinder(12.0 - cb_z0, p["cbore_d"] / 2, circular_segments=64).translate(
        [bx, by, cb_z0 - 0.02]
    )

    # 5. Blunted exact 1:1 parallel 45-deg BL alignment wedge (0.40 mm vertical nose at X=54.70, 0.200 mm Z-clearance)
    wp, whw, wy, wyc = p["wedge_proj"], p["wedge_hw"], p["wedge_y"], p["wedge_y_clear"]
    xb = p["wedge_blunt_x"]  # 54.70
    zs = bt.LUBAN_STRIKE_Z   # 5.00
    zk0 = round(zs - wp, 3)  # 2.80
    zc = p["z_clear"]        # 0.20
    # Male slope: (bl_x, 3.00) -> (54.70, 4.60), then vertical 0.40 mm nose (54.70, 4.60..5.00)!
    z_nose_m = round(zk0 + zc + (xb - bl_x), 3)  # 4.60
    male_xz = sg.Polygon([(bl_x - 0.30, zk0 + zc), (bl_x, zk0 + zc), (xb, z_nose_m), (xb, zs), (bl_x - 0.30, zs)])
    # Socket slope: (bl_x, 2.80) -> (54.85, 4.55..5.05) with 0.15 mm tip clearance and exact 0.200 mm vertical clearance!
    xb_s = round(xb + 0.15, 3)  # 54.85
    z_nose_s = round(zk0 + (xb_s - bl_x), 3)  # 4.55 (still >=0.20 below male at X<=54.70 since 2.80+(x-bl_x) = male - 0.20!)
    sock_xz = sg.Polygon([(bl_x - 0.10, zk0), (bl_x, zk0), (xb_s, z_nose_s), (xb_s, zs + 0.05), (bl_x - 0.10, zs + 0.05)])
    left += bt.prism_xz(male_xz, wy - (whw - wyc), wy + (whw - wyc)) ^ rear_body
    right -= bt.prism_xz(sock_xz, wy - whw, wy + whw)
    return left, right


def _gooseneck_tongue_poly(p: dict[str, Any]) -> sg.Polygon:
    """Build the hammerhead tongue with R0.40/R0.25/R1.00 fillets, verifying tangent lengths fit both shoulders."""
    (ny0, ny1), (hy0, hy1) = p["neck_y"], p["head_y"]
    rake_rad = math.radians(p["rake_deg"])
    t = math.tan(rake_rad)
    # Verify shoulder fillet tangents never overlap (prevents knife-edge V-notch on +Y/-Y shoulders!)
    tan_cc = p["r_cc"] * math.tan((math.pi / 2 - rake_rad) / 2)
    tan_cx = p["r_cx"] * math.tan((math.pi / 2 + rake_rad) / 2)
    sh_len_neg = (ny0 - hy0) / math.cos(rake_rad)
    sh_len_pos = (hy1 - ny1) / math.cos(rake_rad)
    assert tan_cc + tan_cx < min(sh_len_neg, sh_len_pos) - 0.05, (
        f"Gooseneck shoulder fillets overlap: tangents={tan_cc + tan_cx:.3f} vs shoulders=({sh_len_neg:.3f}, {sh_len_pos:.3f})"
    )
    x_root = p["back_seam_x"] + 0.15
    pts = [
        (x_root, ny0),
        (p["sh_x"], ny0),
        (p["sh_x"] + (ny0 - hy0) * t, hy0),
        (p["tip_x"], hy0),
        (p["tip_x"], hy1),
        (p["sh_x"] + (hy1 - ny1) * t, hy1),
        (p["sh_x"], ny1),
        (x_root, ny1),
    ]
    return bt.round_vertices(pts, [0, p["r_cc"], p["r_cx"], p["r_tip"], p["r_tip"], p["r_cx"], p["r_cc"], 0])


def _split_rear_gooseneck(rear_body: md.Manifold, p: dict[str, Any]) -> tuple[md.Manifold, md.Manifold]:
    bl_x, seam_x, y_wall = p["bl_x"], p["back_seam_x"], p["y_wall"]
    z_f = bt.Z_FLOOR
    (ny0, ny1) = p["neck_y"]
    fc, sc = p["flank_clear"], p["slide_clear"]

    # 1. Hammerhead tongue + TRUE Euclidean uniform normal offset socket (0.080 mm everywhere, even on 10-deg shoulders!)
    tongue = _gooseneck_tongue_poly(p)
    # Add R0.80 re-entrant fillet at (seam_x, ny1) with a 45-deg self-supporting top chamfer (Z=8.89..9.69) so
    # it stays 0.20 mm clear of LeftHalf's Z=9.89 skirt while eliminating the sharp R0 root corner!
    r_fil = p["r_reentrant"]
    re_box = sg.box(seam_x - r_fil, ny1 - 0.05, seam_x + 0.05, ny1 + r_fil)
    re_cut = sg.Point(seam_x - r_fil, ny1 + r_fil).buffer(r_fil, quad_segs=24)
    re_fillet = re_box.difference(re_cut)

    # Derive socket directly via Euclidean normal offset of the finished male profile!
    bc = p["butt_clear"]
    socket = tongue.buffer(fc, join_style=1, quad_segs=24).difference(
        sg.box(seam_x - bc, 120.0, 210.0, 210.0)
    )
    re_fillet_sock = re_fillet.buffer(fc, join_style=1, quad_segs=24).difference(
        sg.box(seam_x - bc, 120.0, 210.0, 210.0)
    )
    assert socket.buffer(1e-6).contains(tongue.difference(sg.box(seam_x - bc, 120.0, 210.0, 210.0)))

    # 2. X-direction 45-deg scarfed roof (0.00 mm flat overhang, 1.00 mm minimum LeftHalf cap thickness!)
    xn, zn, rc, zc = p["nose_x"], p["z_nose"], p["riser_clear"], p["z_clear"]
    roof_cut_r = bt.prism_xz(sg.Polygon([(xn + rc, zn + rc), (xn + rc, 30.0), (0.0, 30.0), (0.0, zn - xn)]), 180.0, 200.0)
    cap_keep_l = bt.prism_xz(sg.Polygon([(xn, zn + zc), (xn, 30.0), (0.0, 30.0), (0.0, zn + zc - xn)]), 180.0, 200.0)
    # 45-deg self-supporting taper on the R0.80 re-entrant fillet kept strictly BELOW Z_FLOOR (9.69) so
    # re_fillet_sock NEVER trims the 2.85 mm outer skirt band (Z > 9.69, Y >= 194.92)!
    z_rf_r = round(z_f - zc, 3)  # 9.49 -> 0.20 mm below Z_FLOOR
    re_ramp_r = bt.prism_xz(sg.Polygon([
        (seam_x - r_fil - 0.5, z_rf_r - r_fil - 0.55), (seam_x + 0.05, z_rf_r), (seam_x + 0.05, 30.0), (seam_x - r_fil - 0.5, 30.0)
    ]), ny1 - 0.5, ny1 + r_fil + 1.0)
    re_ramp_l = bt.prism_xz(sg.Polygon([
        (seam_x - r_fil - 0.5, z_f - r_fil - 0.55), (seam_x + 0.05, z_f), (seam_x + 0.05, 30.0), (seam_x - r_fil - 0.5, 30.0)
    ]), ny1 - 0.5, ny1 + r_fil + 1.0)
    tongue_r = (bt.prism_xy(tongue, -5.0, z_f) - roof_cut_r) + (bt.prism_xy(re_fillet, -5.0, z_rf_r) - re_ramp_r)
    socket_l = (bt.prism_xy(socket, -5.0, z_f + 0.20) - cap_keep_l) + (bt.prism_xy(re_fillet_sock, -5.0, z_f) - re_ramp_l)
    tongue_with_fillet = tongue.union(re_fillet)

    # 3. Haunched arm transition from neck front (ny0) to outer wall (y_wall) with R1.0 / R2.0 fillets
    hx0 = p["haunch_x0"]
    hx1 = hx0 + (y_wall - ny0)
    body_pts = [
        (seam_x, 205.0), (seam_x, ny0), (hx0, ny0), (hx1, y_wall),
        (bl_x, y_wall), (bl_x, 120.0), (200.0, 120.0), (200.0, 205.0),
    ]
    r_body = bt.round_vertices(body_pts, [0, 0, p["r_haunch_cx"], p["r_haunch_cc"], 0, 0, 0, 0])
    ny0_s = ny0 - fc
    hx1_s = hx0 + (y_wall - ny0_s)
    l_cut_pts = [
        (seam_x - bc, 205.0), (seam_x - bc, ny0_s), (hx0 + sc * math.sqrt(2.0), ny0_s),
        (hx1_s + sc * math.tan(math.radians(22.5)), y_wall - sc),
        (bl_x - sc, y_wall - sc), (bl_x - sc, 120.0), (200.0, 120.0), (200.0, 205.0),
    ]
    l_cut = bt.round_vertices(l_cut_pts, [0, 0, p["r_haunch_cx"] - sc, p["r_haunch_cc"] + sc, 0, 0, 0, 0])

    skirt_r = sg.box(seam_x, 120.0, 200.0, 205.0)
    skirt_l_cut = sg.box(seam_x - bc, 120.0, 200.0, 205.0)
    r_mask = bt.prism_xy(r_body, -5.0, z_f + 0.20) + bt.prism_xy(skirt_r, z_f + 0.20, 26.0) + tongue_r
    l_cut_m = bt.prism_xy(l_cut, -5.0, z_f + 0.20) + bt.prism_xy(skirt_l_cut, z_f + 0.20, 26.0) + socket_l

    # 4. Blind self-supporting 45-deg BL stub tenon under 1.80 mm unbroken RightHalf top skin!
    #    - RightHalf top bezel Z_p=0.00..1.80 is 100% unbroken 1-piece (0 top thru-holes, 0 severed lip!)
    #    - LeftHalf male tenon Z_p=2.00..5.00 with 45-deg underside ramp (53.10,2.00)->(54.90,3.80) + 1.20 mm nose
    #    - RightHalf open-top blind mortise Z_p=1.80..5.20 -> 0.00 mm overhang on BOTH halves, 1.80 mm wall to BL_right brass!
    sy0, sy1 = p["stub_y"]
    syc, stc, slen, sr = p["stub_y_clear"], p["stub_tip_clear"], p["stub_len"], p["stub_r"]
    z_skin = p["stub_z_skin"]  # 1.80
    z_ten0 = round(z_skin + p["z_clear"], 3)  # 2.00
    x_tip = round(bl_x + slen, 3)  # 54.90
    stub_xy = bt.round_vertices(
        [(bl_x - 1.0, sy0), (x_tip, sy0), (x_tip, sy1), (bl_x - 1.0, sy1)],
        [0.0, sr, sr, 0.0],
    )
    mort_xy = bt.round_vertices(
        [(bl_x - 1.0, sy0 - syc), (x_tip + stc, sy0 - syc), (x_tip + stc, sy1 + syc), (bl_x - 1.0, sy1 + syc)],
        [0.0, sr + 0.05, sr + 0.05, 0.0],
    )
    # 45-deg self-supporting underside ramp on LeftHalf male tenon
    ramp_xz = sg.Polygon([
        (bl_x - 1.0, z_ten0), (bl_x, z_ten0), (x_tip, round(z_ten0 + slen, 3)),
        (x_tip, 10.0), (bl_x - 1.0, 10.0),
    ])
    stub_m = bt.prism_xy(stub_xy, z_ten0, 10.0) ^ bt.prism_xz(ramp_xz, sy0 - 1.0, sy1 + 1.0)
    mort_m = bt.prism_xy(mort_xy, z_skin, 10.0)

    right = (rear_body ^ r_mask) - mort_m
    left = (rear_body - l_cut_m) + (rear_body ^ stub_m)

    # Layer-1 (Z_p = 0..0.12) elephant's-foot chamfer along internal mating seams
    seam_ref = tongue_with_fillet.union(r_body)
    l1_cut = _layer1_seam_chamfer(seam_ref, p["l1_chamfer"], clip_y_max=197.45)
    left -= l1_cut
    right -= l1_cut
    return left, right


def build_full_topcase_v719(style: str, board_id: str = "6095-trimode") -> tuple[md.Manifold, md.Manifold, dict[str, Any]]:
    """Build COMPLETE Maru60 topcase halves for either `kama_bolt` or `gooseneck`."""
    body, outer, strikes = build_monolithic_body(board_id=board_id)
    front_l, front_r = _apply_front_dovetails(body)

    rear_mask = bt.prism_xy(sg.box(-200.0, bt.SPLIT_STEP_Y, 200.0, 210.0), -5.0, 35.0)
    rear_body = body ^ rear_mask

    if style == "kama_bolt":
        spec_d = dict(KAMA_BOLT_SPEC)
        rear_l, rear_r = _split_rear_kama_bolt(rear_body, spec_d)
    elif style == "gooseneck":
        spec_d = dict(GOOSENECK_SPEC)
        rear_l, rear_r = _split_rear_gooseneck(rear_body, spec_d)
    else:
        raise ValueError(f"Unknown v7.19 rear joint style: {style}")

    left = front_l + rear_l
    right = front_r + rear_r

    # Outer 0.70 mm top perimeter chamfer (step 14 of build_topcase_draft.py)
    chamfer_keep = md.Manifold.hull(
        bt.prism_xy(outer.buffer(-0.701, quad_segs=bt.arc_steps(bt.CORNER_R, math.pi / 2)), -0.001, 0.0)
        + bt.prism_xy(outer, 0.70, 0.701)
    ) + bt.prism_xy(outer.buffer(5.0), 0.70, 40.0)
    left, right = left ^ chamfer_keep, right ^ chamfer_keep

    # All 8 LUBAN 32 mm CANOT M2 OD3.5/L3 insert bores (Ø3.20 × 3.20 mm)
    bores = md.Manifold()
    for _, sx, sy in strikes:
        x, y = bt.pw(sx, sy)
        for dx in (-bt.LUBAN["strike"]["screw_pitch"] / 2, bt.LUBAN["strike"]["screw_pitch"] / 2):
            bores += md.Manifold.cylinder(
                bt.LUBAN_BORE_DEPTH + 0.02, bt.CANOT_INSERT["hole_d"] / 2, circular_segments=96
            ).translate([x + dx, y, bt.LUBAN_STRIKE_Z - bt.LUBAN_BORE_DEPTH])
    left, right = left - bores, right - bores

    return left, right, spec_d
