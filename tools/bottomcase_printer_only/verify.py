"""Exhaustive geometric, 6-DOF kinematic assembly, v7.18 drop-in, CANOT bore, dovetail clearance, and 3MF verifier."""
from __future__ import annotations

import json
import math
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
from maru60.frames import PlateFrame, plate_gas_world
from maru60.mesh_io import slice_material, to_trimesh

from .geometry import (
    BASE_LAND_Z_MM,
    BUMPON_CENTER_D,
    BUMPON_CENTER_TOUCHSTOP_MM,
    BUMPON_D,
    BUMPON_R,
    CHIGIRI_SPEC,
    CouponBuildResult,
    DOVETAIL_XY_CLEAR,
    FLOOR_DOVETAILS,
    KEY_GRADES,
    PLUG_GRADES,
    PrinterOnlyBuildResult,
    RAIL_SPLINES,
    SEAM_RELIEF_DEPTH_MM,
    SEAM_RELIEF_YW,
    SEAM_X_ABS,
    USB_BRIDGE_BOTTOM_ZP_PO,
    USB_ROOF_CORBEL_MM,
    USB_ROOF_PRINT_ZP,
    ZLOCK_SPEC,
    all_bumpon_centres_world,
    front_bumpon_yw,
    place_coupon_plate_hot_center,
    place_single_plate_hot_center,
)

ROOT = Path(__file__).resolve().parents[2]


def _box(x0: float, y0: float, x1: float, y1: float, z0: float, z1: float) -> md.Manifold:
    return md.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def _vol(m: md.Manifold) -> float:
    v = round(float(m.volume()), 4)
    return 0.0 if v == 0.0 else v


def _shift_print(mf: md.Manifold, dx_p: float = 0.0, dy_p: float = 0.0, dz_p: float = 0.0) -> md.Manifold:
    """Translate a world-frame manifold in print-frame coordinates `(dx_p, dy_p, dz_p)`."""
    return bc.from_print(mf.transform(bc.TO_PRINT).translate([dx_p, dy_p, dz_p]))


def _measure_dovetail_normal_clearances(core_p: md.Manifold, cheek_l_p: md.Manifold) -> dict[str, float]:
    """Directly measure exact 2D Euclidean normal clearance between core dovetail tongues and cheek sockets."""
    out: dict[str, float] = {}
    for dt in FLOOR_DOVETAILS:
        # Slice strictly above each dovetail's 46.4-deg underside ramp top and below cavity floor
        z_slice = 4.45 if dt["name"] == "front-dovetail" else 6.50
        sl_core = slice_material(core_p, z_slice)
        sl_cheek = slice_material(cheek_l_p, z_slice)
        yc = bc.print_y(dt["yw"])
        # Crop strictly past X = +104.25 so only the protruding tongue flanks, R0.50 corners, and tip are measured
        probe_box = sg.box(SEAM_X_ABS + 0.25, yc - dt["head_half"] - 1.5, SEAM_X_ABS + dt["proj"] + 1.5, yc + dt["head_half"] + 1.5)
        tongue_2d = sl_core.intersection(probe_box)
        socket_surround = sl_cheek.intersection(
            sg.box(SEAM_X_ABS + 0.05, yc - dt["head_half"] - 2.5, SEAM_X_ABS + dt["proj"] + 3.0, yc + dt["head_half"] + 2.5)
        )
        assert not tongue_2d.is_empty and not socket_surround.is_empty, (dt["name"], tongue_2d.is_empty, socket_surround.is_empty)
        min_dist = round(float(tongue_2d.distance(socket_surround)), 4)
        out[dt["name"]] = min_dist
    return out


def _audit_canot_m2_bores(core_w: md.Manifold) -> dict[str, Any]:
    """Verify all 8 LUBAN CANOT M2 heat-set insert bores exist with target diameter and >= 2.8 mm depth."""
    catch_floor = top.LUBAN_CATCH_Z  # 16.00
    target_d = float(top.CANOT_INSERT["hole_d"])  # 3.20 mm
    expected_screws = [bc.pw(sx, sy) for site in bc.catch_sites_p(luban=True) for sx, sy in site["screws_p"]]

    def _find_bores_at_zp(zp: float) -> list[tuple[float, float, float]]:
        sl = slice_material(core_w, zp)
        bores: list[tuple[float, float, float]] = []
        for geom in getattr(sl, "geoms", [sl]):
            for hole in geom.interiors:
                hp = sg.Polygon(hole)
                eq_d = 2.0 * math.sqrt(hp.area / math.pi)
                if 2.0 <= eq_d <= 4.5:
                    bores.append((round(hp.centroid.x, 3), round(hp.centroid.y, 3), round(eq_d, 3)))
        return bores

    bores_top = _find_bores_at_zp(catch_floor + 0.90)     # Z_p = 16.90
    bores_deep = _find_bores_at_zp(catch_floor + 2.80)    # Z_p = 18.80
    bores_below = _find_bores_at_zp(catch_floor + 3.75)   # Z_p = 19.75 (below sealed sump!)

    matched_top: list[float] = []
    matched_deep: list[float] = []
    for ex, ey in expected_screws:
        t_hits = [d for bx, by, d in bores_top if math.hypot(bx - ex, by - ey) < 0.15]
        d_hits = [d for bx, by, d in bores_deep if math.hypot(bx - ex, by - ey) < 0.15]
        assert len(t_hits) == 1, f"Missing/duplicate CANOT bore at ({ex:.2f}, {ey:.2f}) top slice: {bores_top}"
        assert len(d_hits) == 1, f"Shallow/missing CANOT bore at ({ex:.2f}, {ey:.2f}) deep slice: {bores_deep}"
        matched_top.append(t_hits[0])
        matched_deep.append(d_hits[0])

    # Confirm sealed bottom floor below all 8 bores
    below_near = [
        (bx, by, d)
        for bx, by, d in bores_below
        if any(math.hypot(bx - ex, by - ey) < 0.30 for ex, ey in expected_screws)
    ]
    assert len(below_near) == 0, f"CANOT bore pierced through bottom floor: {below_near}"

    min_d = round(min(matched_top + matched_deep), 3)
    max_d = round(max(matched_top + matched_deep), 3)
    assert abs(min_d - target_d) <= 0.12 and abs(max_d - target_d) <= 0.12, (min_d, max_d, target_d)

    return {
        "expected_count": len(expected_screws),
        "found_top_slice_zp16p9": len(matched_top),
        "found_deep_slice_zp18p8": len(matched_deep),
        "pierced_floor_zp19p75": len(below_near),
        "target_diameter_mm": target_d,
        "measured_diameter_range_mm": [min_d, max_d],
    }


def _non_stock_overhang_lt35(tm_p: trimesh.Trimesh, *, bumpons_print: list[tuple[float, float]]) -> tuple[float, float]:
    """Return `(total_lt35_mm2, non_bumpon_non_usb_lt35_mm2)` in print frame."""
    nz = tm_p.face_normals[:, 2]
    tc = tm_p.triangles_center
    af = tm_p.area_faces
    dn = (nz < -0.10) & (tc[:, 2] >= 0.05)
    ang_h = np.degrees(np.arccos(np.clip(-nz[dn], 0.0, 1.0)))
    mask_lt35 = ang_h < 35.0
    total_lt35 = float(af[dn][mask_lt35].sum())

    pts = tc[dn][mask_lt35]
    areas = af[dn][mask_lt35]
    if len(pts) == 0:
        return 0.0, 0.0

    # Known stock features that self-bridge by design: 5 circular bumpon ceilings + 6095-trimode USB-C roof
    in_bumpon = np.zeros(len(pts), dtype=bool)
    for bx, byp in bumpons_print:
        in_bumpon |= (np.hypot(pts[:, 0] - bx, pts[:, 1] - byp) <= BUMPON_R + 0.35) & (pts[:, 2] <= BUMPON_CENTER_D + 0.20)
    in_usb = (pts[:, 0] >= 115.0) & (pts[:, 0] <= 143.0) & (pts[:, 1] <= -183.0) & (pts[:, 2] >= 15.0)
    non_stock = float(areas[~(in_bumpon | in_usb)].sum())
    return round(total_lt35, 2), round(non_stock, 2)


def verify_printer_only(
    built: PrinterOnlyBuildResult,
    coupon: CouponBuildResult,
    *,
    exported_3mfs: dict[str, Path] | None = None,
) -> dict[str, Any]:
    """Run all geometric, 6-DOF kinematic, Z-lock, Chigiri wedge, dovetail, CANOT, overhang, v7.18, and 3MF checks."""
    board = built.metadata["board"]
    parts = built.parts
    keys_seated = built.keys_seated

    # 1. Pairwise seated collision audit across ALL 9 parts (3 shell + 2 Chigiri + 2 Z-lock + 2 Z-lock plugs)
    all_seated = {**parts, **keys_seated}
    snames = list(all_seated.keys())
    inter_part_mm3: dict[str, float] = {}
    for i in range(len(snames)):
        for j in range(i + 1, len(snames)):
            iv = _vol(all_seated[snames[i]] ^ all_seated[snames[j]])
            inter_part_mm3[f"{snames[i]}_vs_{snames[j]}"] = iv
            assert iv < 0.001, f"Seated parts collide ({snames[i]} vs {snames[j]}): {iv} mm^3"

    shell_all = md.Manifold.batch_boolean(list(parts.values()), md.OpType.Add)
    assembled_all = md.Manifold.batch_boolean(list(all_seated.values()), md.OpType.Add)
    core_p = parts["core"].transform(bc.TO_PRINT)
    cheek_l_p = parts["cheek-left"].transform(bc.TO_PRINT)

    # 2. Complete 6-DOF Kinematic Assembly & Positive Retention Verification
    cheeks_w = parts["cheek-left"] + parts["cheek-right"]
    sweep_dzs = (0.0, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 14.0, 22.0)

    # 2a. Core vertical drop onto cheeks + Chigiri vertical drop into shell
    core_drop_max = max(_vol(_shift_print(parts["core"], dz_p=dz) ^ cheeks_w) for dz in sweep_dzs)
    chigiri_union = keys_seated["chigiri-left"] + keys_seated["chigiri-right"]
    chigiri_drop_max = max(_vol(_shift_print(chigiri_union, dz_p=dz) ^ shell_all) for dz in sweep_dzs)

    # 2b. Z-lock 3-stage installation path (P0-1): drop in entry window -> X-slide across seam -> drop filler plug
    zs = ZLOCK_SPEC
    xc_seat = 0.5 * (zs["seat_x_in"] + zs["seat_x_out"])    # 104.0
    xc_entry = 0.5 * (zs["entry_x_in"] + zs["entry_x_out"])  # 85.8
    slide_dist = xc_seat - xc_entry                          # 18.2 mm
    zlock_l_at_entry = _shift_print(keys_seated["zlock-left"], dx_p=-slide_dist)
    zlock_entry_drop_max = max(_vol(_shift_print(zlock_l_at_entry, dz_p=dz) ^ shell_all) for dz in (0.0, 0.5, 1.5, 3.0, 6.0, 12.0, 20.0))
    zlock_slide_max = max(
        _vol(_shift_print(zlock_l_at_entry, dx_p=dx) ^ shell_all)
        for dx in (0.0, 2.0, 5.0, 9.0, 13.0, 16.0, slide_dist)
    )
    zlock_keys_union = keys_seated["zlock-left"] + keys_seated["zlock-right"]
    plug_union = keys_seated["zlock-plug-left"] + keys_seated["zlock-plug-right"]
    zlock_plug_drop_max = max(
        _vol(_shift_print(plug_union, dz_p=dz) ^ (shell_all + zlock_keys_union))
        for dz in (0.0, 0.5, 1.5, 3.0, 6.0, 12.0, 20.0)
    )

    # 2c. Positive Cheek -Z' Vertical Retention + Z-Lock 3-Grade Filler Plugs Real Wedging Before Bottoming
    cheek_l_neg_z_lock = _vol(_shift_print(parts["cheek-left"], dz_p=-0.50) ^ keys_seated["zlock-left"])
    cheek_r_neg_z_lock = _vol(_shift_print(parts["cheek-right"], dz_p=-0.50) ^ keys_seated["zlock-right"])
    zlock_core_pos_z_lock = _vol(_shift_print(keys_seated["zlock-left"], dz_p=+0.50) ^ parts["core"])
    zlock_core_neg_z_lock = _vol(_shift_print(keys_seated["zlock-left"], dz_p=-0.50) ^ parts["core"])
    zlock_backout_plug_stop = _vol(_shift_print(keys_seated["zlock-left"], dx_p=-0.60) ^ keys_seated["zlock-plug-left"])

    plug_stroke_reserve = round(zs["plug_z_bot"] - zs["slot_z_bot"], 4)
    plug_taper = float(zs["entry_taper_ratio"])
    plug_grades_audit: dict[str, dict[str, float]] = {}
    for pgname, pgspec in PLUG_GRADES.items():
        pdrop = round(float(pgspec["clear_mm"]) * plug_taper, 3)
        pres = round(plug_stroke_reserve - pdrop, 3)
        plug_grades_audit[pgname] = {
            "clear_mm": float(pgspec["clear_mm"]),
            "drop_to_wall_contact_mm": pdrop,
            "remaining_stroke_before_floor_mm": pres,
        }
        assert pdrop <= 0.65 * plug_stroke_reserve + 1e-6, (
            f"Z-lock plug grade {pgname} bottoms before wedging: drop={pdrop} > 0.65*{plug_stroke_reserve}"
        )
    plug_drop_to_contact = plug_grades_audit["nom"]["drop_to_wall_contact_mm"]

    plug_pressed = _shift_print(keys_seated["zlock-plug-left"], dz_p=-0.30)
    plug_side_band_w = bc.from_print(
        _box(zs["entry_x_in"] - 2.0, bc.print_y(zs["yw"]) - 12.0, zs["entry_x_out"] + 1.0, bc.print_y(zs["yw"]) + 12.0, zs["slot_z_bot"] + 0.08, 10.0)
    )
    plug_floor_band_w = bc.from_print(
        _box(zs["entry_x_in"] - 2.0, bc.print_y(zs["yw"]) - 12.0, zs["entry_x_out"] + 1.0, bc.print_y(zs["yw"]) + 12.0, 0.0, zs["slot_z_bot"] + 0.08)
    )
    plug_pressed_side_wedge = _vol((plug_pressed ^ parts["core"]) ^ plug_side_band_w)
    plug_pressed_floor_hit = _vol((plug_pressed ^ parts["core"]) ^ plug_floor_band_w)
    assert plug_pressed_side_wedge > 0.5, f"Z-lock plug failed to wedge entry side walls at -0.30 mm: {plug_pressed_side_wedge}"
    assert plug_pressed_floor_hit < 0.001, f"Z-lock plug hit floor prematurely at -0.30 mm: {plug_pressed_floor_hit}"

    # 2d. Positive Downward Core Z-stop + X-pull Dovetail & Chigiri locks
    downward_stop_vol = _vol(_shift_print(parts["core"], dz_p=-0.50) ^ cheeks_w)
    x_pull_dovetail_vol = _vol(_shift_print(parts["cheek-left"], dx_p=+0.50) ^ parts["core"])
    x_pull_chigiri_vol = _vol(_shift_print(parts["cheek-left"], dx_p=+0.50) ^ keys_seated["chigiri-left"])

    # 2e. Positive Front & Rear Rail Spline Y-lock & FULL-Z Layer-by-Layer Socket Wall / Zero-Sliver Audit (P1-5)
    front_rail_box_p = _box(SEAM_X_ABS - 5.0, -93.0, SEAM_X_ABS + 5.0, -83.5, 0.0, 30.0)
    rear_rail_box_p = _box(SEAM_X_ABS - 5.0, -196.0, SEAM_X_ABS + 5.0, -187.0, 0.0, 30.0)
    core_front_rail = core_p ^ front_rail_box_p
    core_rear_rail = core_p ^ rear_rail_box_p
    cheek_front_rail = cheek_l_p ^ front_rail_box_p
    cheek_rear_rail = cheek_l_p ^ rear_rail_box_p
    rail_spline_y_locks = {
        "front_plus_y_mm3": _vol(cheek_front_rail.translate([0.0, +0.50, 0.0]) ^ core_front_rail),
        "front_minus_y_mm3": _vol(cheek_front_rail.translate([0.0, -0.50, 0.0]) ^ core_front_rail),
        "rear_plus_y_mm3": _vol(cheek_rear_rail.translate([0.0, +0.50, 0.0]) ^ core_rear_rail),
        "rear_minus_y_mm3": _vol(cheek_rear_rail.translate([0.0, -0.50, 0.0]) ^ core_rear_rail),
    }

    # Scan EVERY exact Bambu Studio 0.16 mm slice midplane from ramp onset (includes L11-19!) up to the
    # last full rail layer below the sloped top-rim staircase (front L67 z<=10.60, rear L138 z<=22.00),
    # probing directly AT the V-groove apex (SEAM_X_ABS + 0.001)!
    rail_spline_min_walls: dict[str, dict[str, Any]] = {}
    spline_z_scan_max = {"front-rail-spline": 10.60, "rear-rail-spline": 22.00}
    for sp in RAIL_SPLINES:
        min_lo, min_hi = 99.0, 99.0
        min_outer_vgroove = 99.0
        sliver_hits: list[tuple[float, float, str]] = []
        z_start_scan = sp["z_ramp_start"] + 0.05
        z_end_scan = spline_z_scan_max[sp["name"]]
        # Exact Bambu Studio midplanes: L_k_mid = 0.20 + (k - 1)*0.16 - 0.08
        k_lo = max(2, int(math.ceil((z_start_scan - 0.12) / 0.16)) + 1)
        k_hi = int(math.floor((z_end_scan - 0.12) / 0.16)) + 1
        for k in range(k_lo, k_hi + 1):
            z_mid = round(0.20 + (k - 1) * 0.16 - 0.08, 4)
            sl = slice_material(cheek_l_p, z_mid)
            if sl.is_empty:
                continue
            for x_probe in (SEAM_X_ABS + 0.001, SEAM_X_ABS + 0.50, SEAM_X_ABS + 1.50, SEAM_X_ABS + 2.20):
                # Scan strictly across the rail thickness (not 8 mm out into the sloped cavity floor!)
                ln = sg.LineString([(x_probe, sp["yp_min"] - 3.6), (x_probe, sp["yp_max"] + 3.6)])
                inter = sl.intersection(ln)
                segs = [g for g in (inter.geoms if hasattr(inter, "geoms") else [inter]) if not g.is_empty and g.length > 0.02]
                # Select ONLY the wall directly bounding the socket on each side (not the distant cavity floor!)
                lo = [g.length for g in segs if abs(g.bounds[3] - sp["yp_min"]) <= 0.30]
                hi = [g.length for g in segs if abs(g.bounds[1] - sp["yp_max"]) <= 0.30]
                if lo:
                    ml = min(lo)
                    if x_probe <= SEAM_X_ABS + 0.05 and sp["name"] == "rear-rail-spline":
                        min_outer_vgroove = min(min_outer_vgroove, ml)
                    else:
                        min_lo = min(min_lo, ml)
                    if ml < 1.20:
                        sliver_hits.append((z_mid, round(ml, 3), f"lo@x={x_probe:.2f}"))
                if hi:
                    mh = min(hi)
                    if x_probe <= SEAM_X_ABS + 0.05 and sp["name"] == "front-rail-spline":
                        min_outer_vgroove = min(min_outer_vgroove, mh)
                    else:
                        min_hi = min(min_hi, mh)
                    if mh < 1.20:
                        sliver_hits.append((z_mid, round(mh, 3), f"hi@x={x_probe:.2f}"))
        rail_spline_min_walls[sp["name"]] = {
            "scan_z_mm": [round(z_start_scan, 2), round(z_end_scan, 2)],
            "min_lo_mm": round(min_lo, 3),
            "min_hi_mm": round(min_hi, 3),
            "min_at_vgroove_apex_mm": round(min_outer_vgroove, 3),
            "sliver_hits_lt_1p2mm": len(sliver_hits),
        }
        assert not sliver_hits, f"Rail spline <1.20 mm sliver detected in {sp['name']}: {sliver_hits}"
        assert min_lo >= 1.20 and min_hi >= 1.20 and min_outer_vgroove >= 1.20, (
            f"Thin spline socket wall in {sp['name']}: {rail_spline_min_walls[sp['name']]}"
        )

    # Exact LUBAN catch pocket & body X-clearance from Z-lock entry window (`entry_x_in`)
    luban_max_pocket_x = max(
        max(abs(bc.pw(site["notch_p"][0], site["notch_p"][1])[0]), abs(bc.pw(site["notch_p"][2], site["notch_p"][3])[0]))
        for site in bc.catch_sites_p(luban=True)
    )
    luban_max_body_x = max(
        abs(top.pw(sxp, syp)[0]) + top.LUBAN["catch"]["length"] / 2.0
        for _, sxp, syp in top.strike_centers_p(luban=True)
    )
    zlock_luban_pocket_clear_mm = round(float(zs["entry_x_in"]) - luban_max_pocket_x, 3)
    zlock_luban_body_clear_mm = round(float(zs["entry_x_in"]) - luban_max_body_x, 3)

    kinematics_report = {
        "core_vertical_drop_collision_mm3": core_drop_max,
        "chigiri_vertical_drop_collision_mm3": chigiri_drop_max,
        "zlock_entry_drop_collision_mm3": zlock_entry_drop_max,
        "zlock_x_slide_collision_mm3": zlock_slide_max,
        "zlock_plug_drop_collision_mm3": zlock_plug_drop_max,
        "zlock_entry_luban_pocket_clear_mm": zlock_luban_pocket_clear_mm,
        "zlock_entry_luban_body_clear_mm": zlock_luban_body_clear_mm,
        "cheek_left_neg_z_retention_at_0p5mm_mm3": cheek_l_neg_z_lock,
        "cheek_right_neg_z_retention_at_0p5mm_mm3": cheek_r_neg_z_lock,
        "zlock_in_core_pos_z_at_0p5mm_mm3": zlock_core_pos_z_lock,
        "zlock_in_core_neg_z_at_0p5mm_mm3": zlock_core_neg_z_lock,
        "zlock_backout_plug_stop_at_0p6mm_mm3": zlock_backout_plug_stop,
        "zlock_plug_stroke_reserve_mm": plug_stroke_reserve,
        "zlock_plug_drop_to_contact_mm": plug_drop_to_contact,
        "zlock_plug_grades": plug_grades_audit,
        "zlock_plug_pressed_0p30mm_side_wedge_mm3": plug_pressed_side_wedge,
        "zlock_plug_pressed_0p30mm_floor_hit_mm3": plug_pressed_floor_hit,
        "downward_z_stop_engagement_at_0p5mm_mm3": downward_stop_vol,
        "x_pull_dovetail_engagement_at_0p5mm_mm3": x_pull_dovetail_vol,
        "x_pull_chigiri_engagement_at_0p5mm_mm3": x_pull_chigiri_vol,
        "rail_spline_y_locks": rail_spline_y_locks,
        "rail_spline_min_socket_walls_mm": rail_spline_min_walls,
    }
    assert core_drop_max < 0.001, kinematics_report
    assert chigiri_drop_max < 0.001, kinematics_report
    assert zlock_entry_drop_max < 0.001 and zlock_slide_max < 0.001 and zlock_plug_drop_max < 0.001, kinematics_report
    assert cheek_l_neg_z_lock > 10.0 and cheek_r_neg_z_lock > 10.0, kinematics_report
    assert zlock_core_pos_z_lock > 10.0 and zlock_core_neg_z_lock > 10.0, kinematics_report
    assert zlock_backout_plug_stop > 4.0, kinematics_report
    assert downward_stop_vol > 10.0, kinematics_report
    assert x_pull_dovetail_vol > 5.0 and x_pull_chigiri_vol > 10.0, kinematics_report
    for rkey, rvol in rail_spline_y_locks.items():
        assert rvol > 3.0, f"Rail spline Y-lock failed ({rkey}={rvol}): {rail_spline_y_locks}"

    # 3. Exact Dovetail Normal Flank Clearance Audit (P1-2 + P1-5)
    dovetail_normal_clear = _measure_dovetail_normal_clearances(core_p, cheek_l_p)
    for dt_name, clr in dovetail_normal_clear.items():
        assert 0.085 <= clr <= 0.115, f"Dovetail {dt_name} normal clearance out of [0.085..0.115]: {clr} mm (target {DOVETAIL_XY_CLEAR})"

    # 4. Chigiri Real Wedge Tightening Before Bottoming Audit (P0-2 + P1-5)
    stroke_reserve = round(CHIGIRI_SPEC["key_seated_z0"] - CHIGIRI_SPEC["pocket_floor_z"], 4)
    taper = float(CHIGIRI_SPEC["taper_ratio"])
    grade_contact_drops: dict[str, dict[str, float]] = {}
    for gname, gspec in KEY_GRADES.items():
        drop_to_contact = round(float(gspec["clear_mm"]) * taper, 3)
        reserve_after_contact = round(stroke_reserve - drop_to_contact, 3)
        grade_contact_drops[gname] = {
            "clear_mm": float(gspec["clear_mm"]),
            "drop_to_wall_contact_mm": drop_to_contact,
            "remaining_stroke_before_floor_mm": reserve_after_contact,
        }
        assert drop_to_contact <= 0.60 * stroke_reserve + 1e-6, (
            f"Chigiri grade {gname} bottoms before real wedging: drop={drop_to_contact} > 0.60*{stroke_reserve}"
        )

    # Direct manifold3d proof: pressing 'nom' key down -0.50 mm (Z'=2.50, still 1.02 mm above 1.48 mm floor!)
    # engages ONLY the inward-pulling 45-deg shoulders & Y walls, with 0.000 mm^3 outer end-wall push-apart (P1-B)!
    yp_ch_v = bc.print_y(CHIGIRI_SPEC["yw"])
    nom_pressed = _shift_print(keys_seated["chigiri-left"], dz_p=-0.50)
    nom_wedge_core = _vol(nom_pressed ^ parts["core"])
    nom_wedge_cheek = _vol(nom_pressed ^ parts["cheek-left"])
    floor_slab_w = bc.from_print(
        _box(SEAM_X_ABS - 15.0, yp_ch_v - 12.0, SEAM_X_ABS + 15.0, yp_ch_v + 12.0, 0.0, CHIGIRI_SPEC["pocket_floor_z"] + 0.20)
    )
    nom_floor_hit = _vol(nom_pressed ^ floor_slab_w)
    # P1-B: verify 0.000 mm^3 collision on outer +-X end walls (|x - seam| > 9.40 mm) even at full -1.20 mm press!
    nom_full_press = _shift_print(keys_seated["chigiri-left"], dz_p=-1.20)
    outer_end_zone_cheek_w = bc.from_print(
        _box(SEAM_X_ABS + 9.40, yp_ch_v - 10.0, SEAM_X_ABS + 14.0, yp_ch_v + 10.0, 1.50, 12.0)
    )
    outer_end_zone_core_w = bc.from_print(
        _box(SEAM_X_ABS - 14.0, yp_ch_v - 10.0, SEAM_X_ABS - 9.40, yp_ch_v + 10.0, 1.50, 12.0)
    )
    outer_end_push_cheek = _vol((nom_full_press ^ parts["cheek-left"]) ^ outer_end_zone_cheek_w)
    outer_end_push_core = _vol((nom_full_press ^ parts["core"]) ^ outer_end_zone_core_w)
    assert outer_end_push_cheek < 0.001 and outer_end_push_core < 0.001, (
        f"Chigiri outer +-X end walls collided (pushing seam apart!): cheek={outer_end_push_cheek}, core={outer_end_push_core}"
    )

    # Compute exact inward-clamping vs outward-pushing X-force projection AND pure +-Y flank contact length on Z'=5.5 mm!
    sl_key_55 = slice_material(nom_pressed.transform(bc.TO_PRINT), 5.5)
    sl_cheek_55 = slice_material(cheek_l_p, 5.5)
    k_poly = orient(max(sl_key_55.geoms, key=lambda g: g.area) if hasattr(sl_key_55, "geoms") else sl_key_55, sign=1.0)
    k_coords = np.asarray(k_poly.exterior.coords)
    fx_inward_pull_mm = 0.0
    fx_outward_push_mm = 0.0
    contact_shoulder_len_mm = 0.0
    contact_pure_y_flank_len_mm = 0.0
    for i in range(len(k_coords) - 1):
        p0, p1 = k_coords[i], k_coords[i + 1]
        mid = 0.5 * (p0 + p1)
        if mid[0] <= SEAM_X_ABS + 0.05:
            continue
        if sl_cheek_55.contains(sg.Point(mid)):
            dx_e, dy_e = float(p1[0] - p0[0]), float(p1[1] - p0[1])
            seg_l = math.hypot(dx_e, dy_e)
            if seg_l < 1e-9:
                continue
            # CCW polygon -> outward normal (+dy, -dx)/L is the force direction exerted BY key ON +X cheek!
            nx_out = dy_e / seg_l
            if nx_out < -1e-6:
                fx_inward_pull_mm += (-nx_out) * seg_l
                contact_shoulder_len_mm += seg_l
            elif nx_out > 1e-6:
                fx_outward_push_mm += (+nx_out) * seg_l
            else:
                contact_pure_y_flank_len_mm += seg_l
    pull_ratio = round(fx_inward_pull_mm / max(1e-9, fx_inward_pull_mm + fx_outward_push_mm), 4)
    assert fx_inward_pull_mm > 5.0 and pull_ratio >= 0.95, (
        f"Chigiri clamping direction not inward-pulling: pull={fx_inward_pull_mm:.3f}, push={fx_outward_push_mm:.3f}, ratio={pull_ratio}"
    )
    assert nom_wedge_core > 1.0 and nom_wedge_cheek > 1.0, (nom_wedge_core, nom_wedge_cheek)
    assert nom_floor_hit < 0.001, f"Pressed nom key hit pocket floor prematurely: {nom_floor_hit}"

    chigiri_wedge_report = {
        "pocket_floor_z_mm": CHIGIRI_SPEC["pocket_floor_z"],
        "pocket_end_relief_mm": CHIGIRI_SPEC["pocket_end_relief_mm"],
        "key_seated_z0_mm": CHIGIRI_SPEC["key_seated_z0"],
        "stroke_reserve_mm": stroke_reserve,
        "grades": grade_contact_drops,
        "nom_pressed_0p50mm_core_engagement_mm3": nom_wedge_core,
        "nom_pressed_0p50mm_cheek_engagement_mm3": nom_wedge_cheek,
        "nom_pressed_0p50mm_floor_hit_mm3": nom_floor_hit,
        "full_press_1p20mm_outer_end_push_cheek_mm3": outer_end_push_cheek,
        "full_press_1p20mm_outer_end_push_core_mm3": outer_end_push_core,
        "clamping_force_inward_pull_x_mm": round(fx_inward_pull_mm, 3),
        "clamping_force_outward_push_x_mm": round(fx_outward_push_mm, 4),
        "clamping_inward_pull_ratio": pull_ratio,
        "contact_shoulder_len_at_z5p5_mm": round(contact_shoulder_len_mm, 2),
        "contact_pure_y_flank_len_at_z5p5_mm": round(contact_pure_y_flank_len_mm, 2),
    }

    # 5. Watertight single-shell + Hard Non-Bumpon/Non-USB Overhang Audit (P1-1 + P1-5)
    bumpons_print = [(bx, bc.print_y(by)) for bx, by, _ in all_bumpon_centres_world()]
    overhang_caps = {"core": 25.0, "cheek-left": 10.0, "cheek-right": 10.0}
    part_meshes_print: dict[str, trimesh.Trimesh] = {}
    part_stats: dict[str, dict[str, Any]] = {}
    for pname, mf in parts.items():
        tm_w = to_trimesh(mf, single_shell=True)
        tm_p = to_trimesh(mf.transform(bc.TO_PRINT), single_shell=True)
        z0 = float(tm_p.bounds[0][2])
        tm_p.apply_translation([0.0, 0.0, -z0])
        part_meshes_print[pname] = tm_p

        nz = tm_p.face_normals[:, 2]
        tc = tm_p.triangles_center
        af = tm_p.area_faces
        bed = (nz < -0.95) & (tc[:, 2] < 0.05)
        tot_lt35, non_stock_lt35 = _non_stock_overhang_lt35(tm_p, bumpons_print=bumpons_print)
        part_stats[pname] = {
            "volume_cm3": round(float(tm_w.volume) / 1000.0, 2),
            "watertight": bool(tm_w.is_watertight),
            "components": len(tm_w.split(only_watertight=False)),
            "print_extents_mm": [round(float(v), 2) for v in tm_p.extents],
            "bed_contact_mm2": round(float(af[bed].sum()), 1),
            "horiz_overhang_lt_35deg_total_mm2": tot_lt35,
            "horiz_overhang_lt_35deg_non_stock_mm2": non_stock_lt35,
            "z0_shift_mm": round(z0, 4),
        }
        assert part_stats[pname]["bed_contact_mm2"] > 2000.0, (pname, part_stats[pname])
        assert non_stock_lt35 <= overhang_caps[pname], (
            f"{pname} non-bumpon/non-USB <35-deg overhang {non_stock_lt35} mm^2 exceeds {overhang_caps[pname]} mm^2"
        )

    # 6. CANOT M2 Insert Bore Existence, Diameter & Depth Audit (P1-5)
    canot_report = _audit_canot_m2_bores(parts["core"])

    # 7. Hardware meshes (3 Chigiri grades + Z-lock key + 3 Z-lock plug grades) & P1-C L2 vertical base-land proof!
    def _l2_outward_growth_mm2(mf_p: md.Manifold) -> float:
        s1 = slice_material(mf_p, 0.10)
        s2 = slice_material(mf_p, 0.28)
        diff = s2.difference(s1.buffer(0.02))
        return round(float(diff.area), 4)

    base_land_growth_mm2: dict[str, float] = {}
    for pname, mf in parts.items():
        mp = mf.transform(bc.TO_PRINT)
        mp = mp.translate([0.0, 0.0, -float(mp.bounding_box()[2])])
        g = _l2_outward_growth_mm2(mp)
        base_land_growth_mm2[pname] = g
        assert g < 0.05, f"P1-C violation: {pname} flares outward between L1(0.10) and L2(0.28): {g} mm^2"

    key_meshes_print: dict[str, trimesh.Trimesh] = {}
    key_stats: dict[str, dict[str, Any]] = {}
    for gname, kmf in built.key_variants_local.items():
        ktm = to_trimesh(kmf, single_shell=True)
        ktm.apply_translation([0.0, 0.0, -float(ktm.bounds[0][2])])
        key_meshes_print[gname] = ktm
        g_l2 = _l2_outward_growth_mm2(kmf)
        base_land_growth_mm2[f"chigiri-{gname}"] = g_l2
        assert g_l2 < 0.05, f"P1-C violation: chigiri-{gname} flares outward at L2: {g_l2} mm^2"
        key_stats[gname] = {
            "symbol": KEY_GRADES[gname]["symbol"],
            "clear_mm": KEY_GRADES[gname]["clear_mm"],
            "volume_cm3": round(float(ktm.volume) / 1000.0, 3),
            "watertight": bool(ktm.is_watertight),
            "print_extents_mm": [round(float(v), 2) for v in ktm.extents],
        }
        assert key_stats[gname]["watertight"], key_stats[gname]

    zlock_key_tm = to_trimesh(built.zlock_key_local, single_shell=True)
    zlock_key_tm.apply_translation([0.0, 0.0, -float(zlock_key_tm.bounds[0][2])])
    g_zlk = _l2_outward_growth_mm2(built.zlock_key_local)
    base_land_growth_mm2["zlock-key"] = g_zlk
    assert g_zlk < 0.05, f"P1-C violation: zlock-key flares outward at L2: {g_zlk} mm^2"

    zlock_plugs_print: dict[str, trimesh.Trimesh] = {}
    zlock_plug_stats: dict[str, dict[str, Any]] = {}
    for gname, pmf in built.zlock_plug_variants_local.items():
        ptm = to_trimesh(pmf, single_shell=True)
        ptm.apply_translation([0.0, 0.0, -float(ptm.bounds[0][2])])
        zlock_plugs_print[gname] = ptm
        g_zlp = _l2_outward_growth_mm2(pmf)
        base_land_growth_mm2[f"zlock-plug-{gname}"] = g_zlp
        assert g_zlp < 0.05, f"P1-C violation: zlock-plug-{gname} flares outward at L2: {g_zlp} mm^2"
        zlock_plug_stats[gname] = {
            "symbol": PLUG_GRADES[gname]["symbol"],
            "clear_mm": PLUG_GRADES[gname]["clear_mm"],
            "volume_cm3": round(float(ptm.volume) / 1000.0, 3),
            "watertight": bool(ptm.is_watertight),
            "print_extents_mm": [round(float(v), 2) for v in ptm.extents],
        }
        assert zlock_plug_stats[gname]["watertight"], zlock_plug_stats[gname]

    zlock_stats = {
        "zlock_key": {
            "volume_cm3": round(float(zlock_key_tm.volume) / 1000.0, 3),
            "watertight": bool(zlock_key_tm.is_watertight),
            "print_extents_mm": [round(float(v), 2) for v in zlock_key_tm.extents],
        },
        "zlock_plug": zlock_plug_stats["nom"],
        "zlock_plug_grades": zlock_plug_stats,
        "base_land_z_mm": BASE_LAND_Z_MM,
        "l2_outward_growth_mm2": base_land_growth_mm2,
    }
    assert zlock_stats["zlock_key"]["watertight"], zlock_stats

    # P2-1 Mutation guards: verify Z-lock top grip notches, distinct 3-grade Chigiri & plug meshes, and staggered seam troughs!
    zlk_h = float(zlock_key_tm.extents[2])
    sl_zlk_top = slice_material(built.zlock_key_local, zlk_h - 0.30)
    zlk_top_islands = [g for g in (sl_zlk_top.geoms if hasattr(sl_zlk_top, "geoms") else [sl_zlk_top]) if g.area > 1.0]
    assert len(zlk_top_islands) >= 3, f"P2-1 FAIL: Z-lock key dual top pull-back grip notches missing (top islands={len(zlk_top_islands)})"

    for label_g, variants in (("chigiri", built.key_variants_local), ("zlock-plug", built.zlock_plug_variants_local)):
        gkeys = list(variants.keys())
        for i in range(len(gkeys)):
            for j in range(i + 1, len(gkeys)):
                a, b = variants[gkeys[i]], variants[gkeys[j]]
                sym_diff = float((a - b).volume()) + float((b - a).volume())
                assert sym_diff > 2.0, f"P2-1 FAIL: {label_g} grades {gkeys[i]} vs {gkeys[j]} not distinct (sym_diff={sym_diff:.2f} mm^3)"

    min_trough_stagger = min(
        abs(yc - yk) for yc in SEAM_RELIEF_YW["core"] for yk in SEAM_RELIEF_YW["cheek"]
    )
    assert min_trough_stagger >= 3.0, f"P2-1 FAIL: Core/Cheek seam relief troughs overlap (min stagger={min_trough_stagger:.2f} mm)"
    sl_core_z2 = slice_material(core_p, 2.0)
    sl_cheek_z2 = slice_material(cheek_l_p, 2.0)
    for yw_c in SEAM_RELIEF_YW["core"]:
        yp_c = bc.print_y(yw_c)
        assert not sl_core_z2.contains(sg.Point(SEAM_X_ABS - 0.25, yp_c)), f"Core seam trough missing at Y_w={yw_c}"
        assert sl_cheek_z2.contains(sg.Point(SEAM_X_ABS + 0.25, yp_c)), f"Cheek unexpectedly recessed at Core trough Y_w={yw_c}"
    for yw_k in SEAM_RELIEF_YW["cheek"]:
        yp_k = bc.print_y(yw_k)
        assert not sl_cheek_z2.contains(sg.Point(SEAM_X_ABS + 0.25, yp_k)), f"Cheek seam trough missing at Y_w={yw_k}"
        assert sl_core_z2.contains(sg.Point(SEAM_X_ABS - 0.25, yp_k)), f"Core unexpectedly recessed at Cheek trough Y_w={yw_k}"

    # 8. Single-plate (13 parts) & Expanded Coupon (12 parts) X2D hot-center bounding + gap checks
    placed_main = place_single_plate_hot_center(
        part_meshes_print["core"],
        part_meshes_print["cheek-right"],
        part_meshes_print["cheek-left"],
        key_meshes_print["nom"],
        key_meshes_print["tight"],
        zlock_key_tm,
        zlock_plugs_print["nom"],
        zlock_plugs_print["tight"],
    )
    mb_min = np.min([m.bounds[0] for _, m, _ in placed_main], axis=0)
    mb_max = np.max([m.bounds[1] for _, m, _ in placed_main], axis=0)

    def _min_xy_gap(placed_list: list[tuple[str, trimesh.Trimesh, Any]]) -> float:
        mg = 1e9
        for i in range(len(placed_list)):
            a0, a1 = placed_list[i][1].bounds
            pa = sg.box(a0[0], a0[1], a1[0], a1[1])
            for j in range(i + 1, len(placed_list)):
                b0, b1 = placed_list[j][1].bounds
                pb = sg.box(b0[0], b0[1], b1[0], b1[1])
                mg = min(mg, float(pa.distance(pb)))
        return round(mg, 2)

    min_plate_gap = _min_xy_gap(placed_main)
    single_plate_bounds = {
        "part_count": len(placed_main),
        "x_mm": [round(float(mb_min[0]), 2), round(float(mb_max[0]), 2)],
        "y_mm": [round(float(mb_min[1]), 2), round(float(mb_max[1]), 2)],
        "z_mm": [round(float(mb_min[2]), 2), round(float(mb_max[2]), 2)],
        "min_inter_part_xy_gap_mm": min_plate_gap,
    }
    assert single_plate_bounds["x_mm"][0] >= 25.0 and single_plate_bounds["x_mm"][1] <= 246.0, single_plate_bounds
    assert single_plate_bounds["y_mm"][0] >= 8.0 and single_plate_bounds["y_mm"][1] <= 249.0, single_plate_bounds
    assert min_plate_gap >= 8.5, f"Single-plate parts too close for 4 mm brim: {min_plate_gap:.2f} mm"

    # Expanded coupon watertightness, pairwise stub collision, and X2D bounds
    coupon_meshes_print: dict[str, trimesh.Trimesh] = {}
    for cname, cmf in coupon.parts.items():
        ctm = to_trimesh(cmf.transform(bc.TO_PRINT), single_shell=True)
        ctm.apply_translation([0.0, 0.0, -float(ctm.bounds[0][2])])
        coupon_meshes_print[cname] = ctm
    coupon_front_coll = _vol(coupon.parts["coupon-front-core"] ^ coupon.parts["coupon-front-cheek"])
    coupon_rear_coll = _vol(coupon.parts["coupon-rear-core"] ^ coupon.parts["coupon-rear-cheek"])
    assert coupon_front_coll < 0.001 and coupon_rear_coll < 0.001, (coupon_front_coll, coupon_rear_coll)

    # P2-1 Mutation guards: verify coupon explicitly contains BOTH mid-dovetail (Y_w=138) AND full-depth USB-C roof arch!
    cfc_p = coupon.parts["coupon-front-core"].transform(bc.TO_PRINT)
    crc_p = coupon.parts["coupon-rear-cheek"].transform(bc.TO_PRINT)
    mid_dt_yp = bc.print_y(FLOOR_DOVETAILS[1]["yw"])
    mid_dt_coupon_area = float(
        slice_material(cfc_p, 6.50).intersection(sg.box(SEAM_X_ABS + 0.25, mid_dt_yp - 9.0, SEAM_X_ABS + 6.0, mid_dt_yp + 9.0)).area
    )
    assert mid_dt_coupon_area > 35.0, f"P2-1 FAIL: mid-dovetail (Y_w=138) missing from coupon-front-core (area={mid_dt_coupon_area:.1f})"
    usb_x_chk, usb_w_chk = top.usb_notch_print(board)
    usb_roof_coupon_area = float(
        slice_material(crc_p, USB_ROOF_PRINT_ZP + 0.40)
        .intersection(sg.box(usb_x_chk - usb_w_chk / 2.0 + 1.0, -196.0, usb_x_chk + usb_w_chk / 2.0 - 1.0, -187.0))
        .area
    )
    assert usb_roof_coupon_area > 50.0, f"P2-1 FAIL: USB-C roof bridge missing from coupon-rear-cheek (area={usb_roof_coupon_area:.1f})"

    placed_coupon = place_coupon_plate_hot_center(coupon_meshes_print, key_meshes_print, zlock_key_tm, zlock_plugs_print)
    cb_min = np.min([m.bounds[0] for _, m, _ in placed_coupon], axis=0)
    cb_max = np.max([m.bounds[1] for _, m, _ in placed_coupon], axis=0)
    min_coupon_gap = _min_xy_gap(placed_coupon)
    coupon_plate_bounds = {
        "part_count": len(placed_coupon),
        "x_mm": [round(float(cb_min[0]), 2), round(float(cb_max[0]), 2)],
        "y_mm": [round(float(cb_min[1]), 2), round(float(cb_max[1]), 2)],
        "z_mm": [round(float(cb_min[2]), 2), round(float(cb_max[2]), 2)],
        "min_inter_part_xy_gap_mm": min_coupon_gap,
        "front_stub_collision_mm3": coupon_front_coll,
        "rear_stub_collision_mm3": coupon_rear_coll,
    }
    assert coupon_plate_bounds["x_mm"][0] >= 25.0 and coupon_plate_bounds["x_mm"][1] <= 246.0, coupon_plate_bounds
    assert coupon_plate_bounds["y_mm"][0] >= 8.0 and coupon_plate_bounds["y_mm"][1] <= 249.0, coupon_plate_bounds
    assert min_coupon_gap >= 8.5, coupon_plate_bounds

    # 9. Full v7.18 top-case, plate, gasket caps, LUBAN 32 mm catches, PCB+0.8, USB-C plug+0.8 check
    top_left, top_right = top.build_halves(board, luban_catches=True, inserts=True)
    top_mf = top_left + top_right

    top_seated = _vol(assembled_all ^ top_mf)
    top_lat_010 = max(
        _vol(assembled_all.translate([d if ax == "x" else 0.0, d if ax == "y" else 0.0, 0.0]) ^ top_mf)
        for ax in ("x", "y")
        for d in (-0.10, 0.10)
    )
    lifted = assembled_all.translate([0.0, 0.0, -0.05]) ^ top_mf
    rim_bearing_mm2 = round(_vol(lifted) / 0.05, 1)
    skirt_lip_contact = _vol(lifted ^ _box(-200.0, 0.0, 200.0, 250.0, top.SKIRT_H - 1.0, top.SKIRT_H + 1.0))

    plate_t = spec.value("plate.thickness")
    upper_seat = top.Z_GASKET
    seat_gap = round(bc.CAP_SEAT_ZP - upper_seat, 6)
    seated_plate_z = round(upper_seat + (seat_gap - plate_t) / 2.0, 6)
    plate_frame = PlateFrame(top.DX_PW, top.DY_PW, -1.0)
    plate_mf = md.CrossSection([plate_gas_world(plate_frame)]).extrude(plate_t).translate([0.0, 0.0, top.Z_PLATE])
    plate_interf = max(
        _vol(plate_mf.translate([0.0, 0.0, d]) ^ assembled_all)
        for d in (0.0, 0.5, 1.0, seated_plate_z - top.Z_PLATE)
    )

    caps_plan = [orient(sg.Polygon([top.pw(x, y) for x, y in pts])) for pts in spec.gasket_outlines_plate()]
    z_flange = seated_plate_z + plate_t
    flange = bc.CAP_SEAT_ZP - z_flange
    caps_mf = md.Manifold.batch_boolean(
        [
            md.CrossSection([np.asarray(r.exterior.coords[:-1], dtype=np.float64)])
            .extrude(flange - 0.01)
            .translate([0.0, 0.0, z_flange])
            for r in caps_plan
        ],
        md.OpType.Add,
    )
    caps_interf = _vol(caps_mf ^ assembled_all)
    caps_bearing = _vol(caps_mf.translate([0.0, 0.0, 0.10]) ^ assembled_all)

    luban = top.LUBAN
    z_strike = top.LUBAN_STRIKE_Z
    z_sp = z_strike + luban["strike"]["thickness"]
    catch_floor = top.LUBAN_CATCH_Z
    catch_top = catch_floor - 9.0
    cb = luban["catch"]
    strikes, catches = md.Manifold(), md.Manifold()
    for _, sxp, syp in top.strike_centers_p(luban=True):
        x, y = top.pw(sxp, syp)
        strikes += _box(
            x - luban["strike"]["length"] / 2,
            y - luban["strike"]["width"] / 2,
            x + luban["strike"]["length"] / 2,
            y + luban["strike"]["width"] / 2,
            z_strike + 0.01,
            z_sp,
        )
        hw, hl, bl = cb["width"] / 2, cb["length"] / 2, cb["barrel_length"] / 2
        catches += _box(x - bl, y - hw, x + bl, y + hw, catch_top, catch_floor - 0.01)
        catches += _box(x - hl, y - hw, x + hl, y + hw, catch_floor - cb["ear_thickness"], catch_floor - 0.01)
    catch_interf = _vol((strikes + catches) ^ assembled_all)
    catch_bearing = _vol(catches.translate([0.0, 0.0, 0.05]) ^ assembled_all)

    for site in bc.catch_sites_p(luban=True):
        nx0, ny0, nx1, ny1 = site["notch_p"]
        xs = [bc.pw(nx0, ny0)[0], bc.pw(nx1, ny1)[0]]
        assert max(abs(v) for v in xs) < SEAM_X_ABS - 30.0, (site["name"], xs)

    fr = json.loads((ROOT / "spec/boards.json").read_text())["frames"]["pcb_to_plate"]
    pcb_x0, pcb_y0, pcb_y1 = fr["dx"], fr["y0"] - 94.6, fr["y0"]
    z_pcb = top.Z_PLATE + 5.0
    usb_xp = spec.usb_centre_plate_x(board)
    (wx0, wy0), (wx1, wy1) = top.pw(pcb_x0 + 285.0, pcb_y0), top.pw(pcb_x0, pcb_y1)
    (ux0, uy0), (ux1, uy1) = top.pw(usb_xp + 4.5, pcb_y1 - 7.4), top.pw(usb_xp - 4.5, pcb_y1 + 0.6)
    pcb_mf = _box(wx0, wy0, wx1, wy1, z_pcb, z_pcb + 1.6) + _box(
        wx0 + 1.0, wy0 + 1.0, wx1 - 1.0, wy1 - 1.0, z_pcb, z_pcb + 3.6
    )
    usb_mf = _box(ux0, uy0, ux1, uy1, z_pcb + 1.6, z_pcb + 1.6 + 3.26)
    # Also verify Tight (+) Chigiri key (+0.28 mm proud) AND Tight (+) Z-lock plug (+0.36 mm proud) clear PCB + 0.8 mm!
    tight_proud_w = bc.from_print(
        built.key_variants_local["tight"].translate(
            [+SEAM_X_ABS, bc.print_y(CHIGIRI_SPEC["yw"]), CHIGIRI_SPEC["key_seated_z0"] + 0.28]
        )
    )
    xc_plug_v = 0.5 * (zs["plug_x_in"] + zs["plug_x_out"])
    plug_tight_proud_w = bc.from_print(
        built.zlock_plug_variants_local["tight"].translate(
            [+xc_plug_v, bc.print_y(zs["yw"]), zs["plug_z_bot"] + 0.36]
        )
    )
    pcb_interf = max(
        _vol((pcb_mf + usb_mf).translate([0.0, 0.0, d]) ^ (assembled_all + tight_proud_w + plug_tight_proud_w))
        for d in (0.0, 0.8)
    )
    # Direct honest measurement of Tight (+) Chigiri proud clearance to PCB + 0.8 mm (in world Z)
    pcb_bot_z_at_chigiri = z_pcb + 3.6 + 0.8
    tight_proud_min_z_world = float(tight_proud_w.bounding_box()[2])
    chigiri_tight_proud_pcb08_clear_mm = round(tight_proud_min_z_world - pcb_bot_z_at_chigiri, 3)

    zc_usb = z_pcb + 1.6 + 1.63
    usb_xw = top.pw(usb_xp, 0.0)[0]
    plug_mf = _box(usb_xw - 12.35 / 2, uy1, usb_xw + 12.35 / 2, 240.0, zc_usb - 3.25, zc_usb + 3.25)
    # Check both upward (-0.45, -0.35 mm toward print-horizontal corbelled roof) AND downward (+0.8 mm) plug clearance!
    plug_interf = max(_vol(plug_mf.translate([0.0, 0.0, d]) ^ assembled_all) for d in (-0.45, -0.35, 0.0, 0.8))
    # Direct exact unrounded binary-search vertical clearance between USB-C cable plug (12.35x6.50 mm) and corbelled roof (P2-2)
    lo_u, hi_u = 0.0, 2.5
    for _ in range(22):
        mid_u = 0.5 * (lo_u + hi_u)
        if float((plug_mf.translate([0.0, 0.0, -mid_u]) ^ assembled_all).volume()) > 1e-6:
            hi_u = mid_u
        else:
            lo_u = mid_u
    usb_plug_corbel_vert_clear_mm = round(lo_u, 3)

    # Direct exact 3D shortest distance between USB-C plug top/edges and cheek-left rear wall (P2-2)
    tm_cl_w = to_trimesh(parts["cheek-left"], single_shell=True)
    xs_u = np.linspace(usb_xw - 12.35 / 2.0, usb_xw + 12.35 / 2.0, 61)
    ys_u = np.linspace(186.0, 196.5, 106)
    Xu, Yu = np.meshgrid(xs_u, ys_u)
    pts_u = np.column_stack([Xu.ravel(), Yu.ravel(), np.full(Xu.size, zc_usb - 3.25)])
    _, dists_u, _ = tm_cl_w.nearest.on_surface(pts_u)
    usb_plug_3d_min_clear_mm = round(float(dists_u.min()), 3)
    assert usb_plug_corbel_vert_clear_mm >= 0.44 and usb_plug_3d_min_clear_mm >= 0.44, (
        usb_plug_corbel_vert_clear_mm,
        usb_plug_3d_min_clear_mm,
    )

    # Flat ceiling clearance at outer rear wall (Y_BACK) via exact TO_PRINT inverse
    m4_inv = np.linalg.inv(np.vstack([bc.TO_PRINT, [0.0, 0.0, 0.0, 1.0]]))
    usb_ceil_zw_outer = float((m4_inv @ np.array([usb_xw, -194.71, USB_ROOF_PRINT_ZP, 1.0]))[2])
    usb_plug_z0 = zc_usb - 3.25
    usb_plug_flat_roof_clear_mm = round(usb_plug_z0 - usb_ceil_zw_outer, 3)

    # P2-1 Mutation guard: verify USB-C upper-corner corbels actually narrow the opening near USB_ROOF_PRINT_ZP!
    usb_x_c, usb_w_c = top.usb_notch_print(board)
    sl_usb_low = slice_material(cheek_l_p, USB_ROOF_PRINT_ZP - USB_ROOF_CORBEL_MM - 0.50)
    sl_usb_hi = slice_material(cheek_l_p, USB_ROOF_PRINT_ZP - 0.15)
    usb_line = sg.LineString([(usb_x_c - usb_w_c / 2.0 - 1.0, -191.5), (usb_x_c + usb_w_c / 2.0 + 1.0, -191.5)])
    gap_low = usb_line.length - float(sl_usb_low.intersection(usb_line).length)
    gap_hi = usb_line.length - float(sl_usb_hi.intersection(usb_line).length)
    assert USB_ROOF_CORBEL_MM >= 0.80 and (gap_low - gap_hi) >= 1.40, (
        f"P2-1 FAIL: USB-C corbel missing or shrunk (gap_low={gap_low:.2f}, gap_hi={gap_hi:.2f})"
    )

    # P2-1 proof: verify USB-C outlet lower lip feather tip (<0.6 mm) has been chamfered cleanly away!
    tm_cl_p_chk = to_trimesh(cheek_l_p, single_shell=True)
    usb_lip_tip_locs, _, _ = tm_cl_p_chk.ray.intersects_location(
        np.array([[usb_xw, -195.45, -1.0]]), np.array([[0.0, 0.0, 1.0]])
    )
    usb_lip_feather_hits = [float(z) for z in usb_lip_tip_locs[:, 2] if z < 15.0] if len(usb_lip_tip_locs) else []
    assert len(usb_lip_feather_hits) == 0, f"Unchamfered USB-C lower feather lip remains at Yp=-195.45: {usb_lip_feather_hits}"

    desk_min_z = round(float(assembled_all.transform(bc.TO_PRINT).bounding_box()[2]), 4)

    v718_report = {
        "top_seated_mm3": top_seated,
        "top_lateral_0p10_mm3": top_lat_010,
        "rim_bearing_mm2": rim_bearing_mm2,
        "skirt_lip_contact_mm3": skirt_lip_contact,
        "plate_interf_mm3": plate_interf,
        "caps_interf_mm3": caps_interf,
        "caps_bearing_mm3": caps_bearing,
        "catch_interf_mm3": catch_interf,
        "catch_bearing_mm3": catch_bearing,
        "pcb_interf_mm3": pcb_interf,
        "chigiri_tight_proud_pcb08_clear_mm": chigiri_tight_proud_pcb08_clear_mm,
        "usb_plug_interf_mm3": plug_interf,
        "usb_plug_flat_roof_clear_mm": usb_plug_flat_roof_clear_mm,
        "usb_plug_corbel_vert_clear_mm": usb_plug_corbel_vert_clear_mm,
        "usb_plug_3d_min_clear_mm": usb_plug_3d_min_clear_mm,
        "usb_roof_corbel_narrowing_mm": round(gap_low - gap_hi, 3),
        "desk_min_z_mm": desk_min_z,
    }
    assert top_seated < 0.001 and top_lat_010 < 0.001 and skirt_lip_contact < 0.001, v718_report
    assert rim_bearing_mm2 > 1000.0, v718_report
    assert plate_interf < 0.001 and caps_interf < 0.001 and caps_bearing > 1.0, v718_report
    assert catch_interf < 0.001 and catch_bearing > 1.0, v718_report
    assert pcb_interf < 0.001 and plug_interf < 0.001, v718_report
    assert abs(desk_min_z) < 0.05, v718_report

    # 10. 5th Center Bumpon (1.80 mm depth, default-empty touch-stop) & Unbroken Underside Floor Proof
    shell_p = shell_all.transform(bc.TO_PRINT)

    def _holes_at(z_slice: float) -> list[tuple[float, float, float]]:
        sl = slice_material(shell_p, z_slice)
        out = []
        for geom in getattr(sl, "geoms", [sl]):
            for hole in geom.interiors:
                hp = sg.Polygon(hole)
                out.append((round(hp.centroid.x, 2), round(hp.centroid.y, 2), round(hp.area, 1)))
        return out

    yp_ch = bc.print_y(CHIGIRI_SPEC["yw"])
    yp_zl = bc.print_y(ZLOCK_SPEC["yw"])

    def _bumpon_holes_at(z_slice: float) -> list[tuple[float, float, float]]:
        # Filter out intentional interior joinery pockets (Chigiri starts at Z'=1.48, Z-lock starts at Z'=1.64)
        return [
            h
            for h in _holes_at(z_slice)
            if h[2] > 20.0
            and not (abs(abs(h[0]) - SEAM_X_ABS) < 2.0 and abs(h[1] - yp_ch) < 2.0)
            and not (70.0 < abs(h[0]) < 120.0 and abs(h[1] - yp_zl) < 5.0)
        ]

    holes_024_all = _holes_at(0.24)
    # Exclude only the intentional staggered Z-seam relief troughs (0.40 x 2.0 mm, area ~0.6 mm^2) on |X|=104
    seam_trough_holes_024 = [h for h in holes_024_all if abs(abs(h[0]) - SEAM_X_ABS) < 0.6 and h[2] < 2.0]
    holes_024 = [h for h in holes_024_all if h not in seam_trough_holes_024]
    holes_156 = _bumpon_holes_at(1.56)
    holes_186 = _bumpon_holes_at(1.86)

    expected_bp = {(round(bx, 1), round(bc.print_y(by), 1)) for bx, by, _ in all_bumpon_centres_world()}
    assert len(holes_024) == 5, f"Expected 5 bumpon pockets at Z'=0.24, found {holes_024}"
    for hx, hy, harea in holes_024:
        dist = min(math.hypot(hx - ex, hy - ey) for ex, ey in expected_bp)
        assert dist < 0.25 and abs(harea - math.pi * BUMPON_R**2) < 2.0, (hx, hy, harea)

    assert len(holes_156) == 1, f"Only 5th center pocket should be open at Z'=1.56, found {holes_156}"
    assert abs(holes_156[0][0]) < 0.25 and abs(holes_156[0][1] - bc.print_y(front_bumpon_yw())) < 0.25, holes_156
    assert len(holes_186) == 0, f"All 5 bumpon pockets must close before Z'=1.86, found {holes_186}"

    p_front_edge = bc.TO_PRINT @ np.array([0.0, front_bumpon_yw() - BUMPON_R, bc.FLOOR_ZP, 1.0])
    center_min_floor_above_pocket = round(float(p_front_edge[2]) - BUMPON_CENTER_D, 3)
    assert center_min_floor_above_pocket >= 1.05, center_min_floor_above_pocket

    # Verify solid unbroken PEI floors below BOTH Chigiri pocket (1.48 mm) AND Z-lock channel (1.64 mm)
    chigiri_floor_holes = [
        h
        for h in _holes_at(CHIGIRI_SPEC["pocket_floor_z"] - 0.15)
        if abs(abs(h[0]) - SEAM_X_ABS) < 13.0 and abs(h[1] - yp_ch) < 9.0
    ]
    assert len(chigiri_floor_holes) == 0, chigiri_floor_holes

    yp_zl = bc.print_y(ZLOCK_SPEC["yw"])
    zlock_floor_holes = [
        h
        for h in _holes_at(ZLOCK_SPEC["slot_z_bot"] - 0.15)
        if 70.0 < abs(h[0]) < 120.0 and abs(h[1] - yp_zl) < 8.0
    ]
    assert len(zlock_floor_holes) == 0, zlock_floor_holes

    bumpon_report = {
        "total_pockets": len(holes_024),
        "corner_depth_mm": BUMPON_D,
        "center_depth_mm": BUMPON_CENTER_D,
        "center_touchstop_recess_mm": BUMPON_CENTER_TOUCHSTOP_MM,
        "center_default_state": "empty_optional",
        "center_world_xy_mm": [0.0, round(front_bumpon_yw(), 3)],
        "holes_at_z0p24": len(holes_024),
        "holes_at_z1p56_touchstop_only": len(holes_156),
        "holes_at_z1p86_all_closed": len(holes_186),
        "min_solid_floor_above_center_pocket_mm": center_min_floor_above_pocket,
    }

    # 11. Serialized 3MF disk-reload audit
    reload_audit: dict[str, dict[str, Any]] = {}
    if exported_3mfs:
        expected_1plate_vol = (
            sum(float(mf.volume()) for mf in parts.values())
            + 2.0 * float(built.key_variants_local["nom"].volume())
            + 2.0 * float(built.key_variants_local["tight"].volume())
            + 2.0 * float(built.zlock_key_local.volume())
            + 2.0 * float(built.zlock_plug_variants_local["nom"].volume())
            + 2.0 * float(built.zlock_plug_variants_local["tight"].volume())
        )
        expected_coupon_vol = (
            sum(float(mf.volume()) for mf in coupon.parts.values())
            + sum(float(mf.volume()) for mf in coupon.keys_local.values())
            + float(coupon.zlock_key_local.volume())
            + sum(float(mf.volume()) for mf in coupon.zlock_plug_variants_local.values())
        )
        expected_pack_vol = (
            sum(float(mf.volume()) for mf in built.key_variants_local.values())
            + float(built.zlock_key_local.volume())
            + sum(float(mf.volume()) for mf in built.zlock_plug_variants_local.values())
        )
        for label, path in exported_3mfs.items():
            loaded = trimesh.load(path, force="scene")
            geoms = loaded.dump(concatenate=False) if isinstance(loaded, trimesh.Scene) else [loaded]
            vol_sum = sum(float(g.volume) for g in geoms)
            wt_all = all(bool(g.is_watertight) for g in geoms)
            reload_audit[label] = {
                "file": path.name,
                "size_kb": round(path.stat().st_size / 1024.0, 1),
                "mesh_count": len(geoms),
                "watertight": wt_all,
                "volume_cm3": round(vol_sum / 1000.0, 2),
            }
            assert wt_all, f"Reloaded 3MF {path} is NOT watertight!"
            if label == "1plate":
                assert abs(vol_sum - expected_1plate_vol) < 1.0, (vol_sum, expected_1plate_vol)
            elif label == "coupon":
                assert abs(vol_sum - expected_coupon_vol) < 1.0, (vol_sum, expected_coupon_vol)
            elif label == "chigiri-keys-pack":
                assert abs(vol_sum - expected_pack_vol) < 0.8, (vol_sum, expected_pack_vol)
            elif label in parts:
                assert abs(vol_sum - float(parts[label].volume())) < 0.5, (label, vol_sum)

    return {
        "status": "ALL_PASSED",
        "architecture": built.metadata["architecture"],
        "board": board,
        "inter_part_collision_mm3": inter_part_mm3,
        "kinematic_assembly": kinematics_report,
        "dovetail_normal_clearance_mm": dovetail_normal_clear,
        "chigiri_wedge_tightening": chigiri_wedge_report,
        "canot_m2_bores": canot_report,
        "parts": part_stats,
        "chigiri_keys": key_stats,
        "zlock_hardware": zlock_stats,
        "single_plate_x2d_bounds": single_plate_bounds,
        "coupon_plate_x2d_bounds": coupon_plate_bounds,
        "v718_compatibility": v718_report,
        "bumpon_5foot_verification": bumpon_report,
        "serialized_3mf_reload": reload_audit,
    }
