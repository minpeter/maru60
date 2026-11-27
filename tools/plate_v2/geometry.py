"""Pure 2D geometry builders for the Maru60 v2.1 HHKB PCB-mount FR4 plate.

Council Round 1 fixes applied:
1. 2.25U LShift & Enter: replaced 243-vertex buffered polygon (which had fragile 1.04 x 0.50 mm FR4 teeth)
   with an exact 24-vertex analytical bulged-arc contour (flush Y = +/-7.00 mm waist matching Ai03 Polaris /
   Keycult No.1/60, exact R0.55 mm G02/G03 arcs, zero micro-segments, >= 3.05 mm web to all neighbors).
2. 7U Spacebar separated solo slots: widened from 7.50 x 16.00 (-7.0..+9.0) to 7.80 x 17.30 (-7.8..+9.5)
   with exact R0.55 mm arcs for extra Geon Designer / modern screw-in housing margin under 1.60 mm FR4,
   while preserving 2.30 mm front rail, 2.55 mm rear web to R4, and two 46.25 mm solid FR4 bridges.
3. Gasket tab copper pullback: pulled 2-layer copper pour out of all 6 protruding gasket tabs (keeping copper
   inside main plate body Y in [6.07, 101.42]), removing ~0.07-0.10 mm of copper thickness inside the
   silicone gasket cap slots, and simplified copper boundaries (0.01 mm) to eliminate micro-segments.
4. Winding normalization: outer contour CCW, all 62 cutouts CW (with exact bulge-sign reversal).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

import build_plate as bp
import rule60_spec as spec

# Core dimensional constants (mm)
SWITCH_SIZE = 14.00
SWITCH_CORNER_R = 0.50

STAB_7U_OFFSET = 57.150
STAB_7U_WIDTH = 7.80
STAB_7U_Y_SOUTH = -7.80
STAB_7U_Y_NORTH = 9.50
STAB_7U_CORNER_R = 0.55

STAB_2U_OFFSET = 11.938
STAB_2U_WIDTH = 7.80
STAB_2U_Y_SOUTH = -9.00
STAB_2U_Y_NORTH = 9.00
STAB_2U_CORNER_R = 0.55

# Main plate body Y bounds (excluding the 6 protruding gasket tabs at Y < 5.57 and Y > 101.92)
MAIN_BODY_Y_MIN = 5.57
MAIN_BODY_Y_MAX = 101.92

COPPER_PULLBACK = 0.50
COPPER_SIMPLIFY_TOL = 0.01
MIN_COPPER_ISLAND_MM2 = 1.0


@dataclass(frozen=True)
class PlateGeometry:
    outer_verts: list[list[float]]
    outer_poly: Polygon
    cutout_verts: list[list[list[float]]]
    cutout_polys: list[Polygon]
    plate_poly: Polygon
    copper_poly: Any
    closed_blocker_boxes: list[list[float]]
    key_centers: dict[str, tuple[float, float]]


def reverse_bulge_loop(verts: list[list[float]]) -> list[list[float]]:
    """Reverse a closed [x, y, bulge] loop while preserving exact arc geometry."""
    n = len(verts)
    out = []
    # In forward loop, bulge[k] belongs to edge verts[k] -> verts[(k+1)%n].
    # In reversed loop, edge verts[k] -> verts[(k-1)%n] carries -bulge[(k-1)%n].
    for idx in range(n - 1, -1, -1):
        prev_idx = (idx - 1) % n
        b = -verts[prev_idx][2]
        if abs(b) < 1e-12:
            b = 0.0
        out.append([verts[idx][0], verts[idx][1], round(b, 6)])
    return out


def ensure_loop_winding(verts: list[list[float]], ccw: bool) -> list[list[float]]:
    """Return loop oriented CCW (ccw=True) or CW (ccw=False) with exact bulge signs."""
    pts = spec.verts_points(verts, 32)
    signed_area = 0.5 * sum(
        pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
        for i in range(len(pts))
    )
    is_ccw = signed_area > 0
    return list(verts) if is_ccw == ccw else reverse_bulge_loop(verts)


def rounded_rect_verts(cx: float, cy: float, w: float, h: float, r: float, ccw: bool = False) -> list[list[float]]:
    """Return [x, y, bulge] vertices for an axis-aligned rounded rectangle with exact G02/G03 arcs."""
    hw, hh = w / 2.0, h / 2.0
    assert 0.0 < r < min(hw, hh), f"Invalid corner radius {r} for {w}x{h}"
    b = round(math.tan(math.pi / 8.0), 6)  # 90-degree CCW arc
    x0, x1 = cx - hw, cx + hw
    y0, y1 = cy - hh, cy + hh
    ccw_loop = [
        [round(x0 + r, 4), round(y0, 4), 0.0],
        [round(x1 - r, 4), round(y0, 4), b],
        [round(x1, 4), round(y0 + r, 4), 0.0],
        [round(x1, 4), round(y1 - r, 4), b],
        [round(x1 - r, 4), round(y1, 4), 0.0],
        [round(x0 + r, 4), round(y1, 4), b],
        [round(x0, 4), round(y1 - r, 4), 0.0],
        [round(x0, 4), round(y0 + r, 4), b],
    ]
    return ccw_loop if ccw else reverse_bulge_loop(ccw_loop)


def build_2u_pcb_mount_cutout(cx: float, cy: float) -> tuple[list[list[float]], Polygon]:
    """Build an exact 24-vertex analytical bulged-arc 2.25U PCB-mount cutout (H-bone shape).

    Matches the Ai03 Polaris / Keycult No.1/60 flush-waist topology:
    - Center waist (X in [-x_in, +x_in], x_in = 8.038 mm): flush Y = [-7.00, +7.00]
      -> exact 14.00 mm North/South switch clip retention, ZERO fragile 0.50 mm FR4 teeth.
    - Left & Right stabilizer lobes (X in [+/-8.038, +/-15.838], width 7.80 mm):
      symmetric Y = [-9.00, +9.00] (18.00 mm tall -> clears both North-wire and South-wire PCBs).
    - All 8 concave-plate corners (outer lobe corners) have exact R = 0.55 mm arcs (> 0.50 mm bit radius).
    - The 4 convex-plate step transitions at (+/-8.038, +/-7.00) have exact R = 0.30 mm stress-relief arcs
      (leaving a 15.48 mm flat Y = +/-7.00 clip shelf across the 14.00 mm switch).
    """
    x_out = STAB_2U_OFFSET + STAB_2U_WIDTH / 2.0  # 15.838
    x_in = STAB_2U_OFFSET - STAB_2U_WIDTH / 2.0   # 8.038
    y_sw = SWITCH_SIZE / 2.0                       # 7.000
    y_hi = STAB_2U_Y_NORTH                         # 9.000
    y_lo = STAB_2U_Y_SOUTH                         # -9.000
    r = STAB_2U_CORNER_R                           # 0.550 (concave plate / convex cutout corner)
    rc = 0.300                                     # convex plate / concave cutout relief

    b_ccw = round(math.tan(math.pi / 8.0), 6)      # +90 deg CCW arc
    b_cw = -b_ccw                                  # -90 deg CW arc

    # Trace CCW around the symmetric H-shaped cutout (relative to (cx, cy)):
    rel_ccw = [
        # Bottom waist left -> right (Y = -y_sw)
        (-x_in + rc, -y_sw, 0.0),
        (x_in - rc, -y_sw, b_cw),
        # Step down to right lobe bottom (X = +x_in)
        (x_in, -y_sw - rc, 0.0),
        (x_in, y_lo + r, b_ccw),
        # Right lobe bottom (Y = y_lo)
        (x_in + r, y_lo, 0.0),
        (x_out - r, y_lo, b_ccw),
        # Right lobe outer edge (X = +x_out)
        (x_out, y_lo + r, 0.0),
        (x_out, y_hi - r, b_ccw),
        # Right lobe top (Y = y_hi)
        (x_out - r, y_hi, 0.0),
        (x_in + r, y_hi, b_ccw),
        # Step down to top waist (X = +x_in)
        (x_in, y_hi - r, 0.0),
        (x_in, y_sw + rc, b_cw),
        # Top waist right -> left (Y = +y_sw)
        (x_in - rc, y_sw, 0.0),
        (-x_in + rc, y_sw, b_cw),
        # Step up to left lobe top (X = -x_in)
        (-x_in, y_sw + rc, 0.0),
        (-x_in, y_hi - r, b_ccw),
        # Left lobe top (Y = y_hi)
        (-x_in - r, y_hi, 0.0),
        (-x_out + r, y_hi, b_ccw),
        # Left lobe outer edge (X = -x_out)
        (-x_out, y_hi - r, 0.0),
        (-x_out, y_lo + r, b_ccw),
        # Left lobe bottom (Y = y_lo)
        (-x_out + r, y_lo, 0.0),
        (-x_in - r, y_lo, b_ccw),
        # Step up to bottom waist (X = -x_in)
        (-x_in, y_lo + r, 0.0),
        (-x_in, -y_sw - rc, b_cw),
    ]
    abs_ccw = [[round(cx + dx, 4), round(cy + dy, 4), bulge] for dx, dy, bulge in rel_ccw]
    abs_cw = reverse_bulge_loop(abs_ccw)
    poly = Polygon(spec.verts_points(abs_cw, 32))
    assert poly.is_valid and poly.geom_type == "Polygon"
    return abs_cw, poly


def prune_small_copper(copper: Any, min_area: float = MIN_COPPER_ISLAND_MM2) -> Any:
    geoms = list(copper.geoms) if hasattr(copper, "geoms") else [copper]
    kept = [g for g in geoms if g.area >= min_area]
    assert kept, "All copper islands were pruned"
    return unary_union(kept)


def build_v2_plate_geometry() -> PlateGeometry:
    """Assemble the complete Maru60 v2.1 HHKB PCB-mount FR4 plate geometry."""
    rec = spec.outline("plate_gas_hhkb")
    # Outer loop normalized CCW (with exact bulge signs preserved)
    outer_verts = ensure_loop_winding([list(v) for v in rec["verts"]], ccw=True)
    outer_poly = Polygon(spec.verts_points(outer_verts, 48))

    stock_verts = [list(c) for c in rec["cutouts"]]
    stock_polys = [Polygon(spec.verts_points(c, 48)) for c in stock_verts]
    keys = bp.hhkb_keys()
    assert len(keys) == 60

    ex, ey = spec.point("esc_switch_centre")
    U = bp.U
    key_centers = {
        "esc": (ex, ey),
        "lshift_2p25u": (ex - U / 2.0 + 1.125 * U, ey - 3.0 * U),
        "enter_2p25u": (ex - U / 2.0 + 13.875 * U, ey - 2.0 * U),
        "space_7u": (ex - U / 2.0 + 7.500 * U, ey - 4.0 * U),
    }

    used_indices: set[int] = set()
    for kx, ky, _ in keys:
        hits = [i for i, p in enumerate(stock_polys) if p.contains(Point(kx, ky))]
        assert len(hits) == 1, f"Key ({kx:.2f},{ky:.2f}) matched {hits}"
        used_indices.add(hits[0])

    spare_indices = sorted(set(range(len(stock_polys))) - used_indices)
    assert len(spare_indices) == 2, f"Expected 2 spare blocker cutouts, found {spare_indices}"
    closed_blocker_boxes = [[round(v, 2) for v in stock_polys[i].bounds] for i in spare_indices]

    idx_lshift = next(i for i, p in enumerate(stock_polys) if p.contains(Point(*key_centers["lshift_2p25u"])))
    idx_enter = next(i for i, p in enumerate(stock_polys) if p.contains(Point(*key_centers["enter_2p25u"])))
    idx_space = next(i for i, p in enumerate(stock_polys) if p.contains(Point(*key_centers["space_7u"])))

    cutout_verts: list[list[list[float]]] = []
    cutout_polys: list[Polygon] = []

    for i in range(len(stock_verts)):
        if i in spare_indices:
            continue
        elif i == idx_lshift:
            v, p = build_2u_pcb_mount_cutout(*key_centers["lshift_2p25u"])
            cutout_verts.append(v)
            cutout_polys.append(p)
        elif i == idx_enter:
            v, p = build_2u_pcb_mount_cutout(*key_centers["enter_2p25u"])
            cutout_verts.append(v)
            cutout_polys.append(p)
        elif i == idx_space:
            scx, scy = key_centers["space_7u"]
            # 1) Standalone 14.00 x 14.00 mm (R0.50) center switch (CW)
            sw_v = rounded_rect_verts(scx, scy, SWITCH_SIZE, SWITCH_SIZE, SWITCH_CORNER_R, ccw=False)
            cutout_verts.append(sw_v)
            cutout_polys.append(Polygon(spec.verts_points(sw_v, 32)))
            # 2) Left & Right independent 7.80 x 17.30 mm (Y = [-7.80, +9.50], R0.55) PCB-mount stab slots (CW)
            stab_h = STAB_7U_Y_NORTH - STAB_7U_Y_SOUTH
            stab_cy = scy + (STAB_7U_Y_NORTH + STAB_7U_Y_SOUTH) / 2.0
            for side in (-1.0, 1.0):
                st_v = rounded_rect_verts(
                    scx + side * STAB_7U_OFFSET, stab_cy, STAB_7U_WIDTH, stab_h, STAB_7U_CORNER_R, ccw=False
                )
                cutout_verts.append(st_v)
                cutout_polys.append(Polygon(spec.verts_points(st_v, 32)))
        else:
            # Normalize stock cutout winding to CW with exact bulge-sign preservation
            cw_v = ensure_loop_winding(stock_verts[i], ccw=False)
            cutout_verts.append(cw_v)
            cutout_polys.append(Polygon(spec.verts_points(cw_v, 48)))

    assert len(cutout_polys) == 62, f"Expected 62 cutouts (60 switches + 2 solo 7u stabs), got {len(cutout_polys)}"

    plate_poly = outer_poly.difference(unary_union(cutout_polys))
    assert plate_poly.geom_type == "Polygon" and plate_poly.is_valid

    # Pull copper pour back 0.50 mm from every routed edge AND keep copper completely OUT of the 6 protruding
    # gasket tabs (Y < MAIN_BODY_Y_MIN or Y > MAIN_BODY_Y_MAX) so gasket cap slots see bare FR4+mask thickness.
    main_body_keep = box(-10.0, MAIN_BODY_Y_MIN + COPPER_PULLBACK, 300.0, MAIN_BODY_Y_MAX - COPPER_PULLBACK)
    # Extra 0.015 mm buffer margin before simplification guarantees >= 0.500 mm pullback even after chord simplification
    copper_raw = plate_poly.buffer(-(COPPER_PULLBACK + 0.015), quad_segs=12).intersection(main_body_keep)
    copper_simplified = copper_raw.simplify(COPPER_SIMPLIFY_TOL, preserve_topology=True)
    copper_poly = prune_small_copper(copper_simplified)

    return PlateGeometry(
        outer_verts=outer_verts,
        outer_poly=outer_poly,
        cutout_verts=cutout_verts,
        cutout_polys=cutout_polys,
        plate_poly=plate_poly,
        copper_poly=copper_poly,
        closed_blocker_boxes=closed_blocker_boxes,
        key_centers=key_centers,
    )
