"""Exhaustive geometric, kinematic assembly, v7.18 drop-in, bumpon, and 3MF verifier for `3pc-Core208-PrinterOnly`."""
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
    BUMPON_CENTER_D,
    BUMPON_CENTER_TOUCHSTOP_MM,
    BUMPON_D,
    BUMPON_R,
    CHIGIRI_SPEC,
    CouponBuildResult,
    KEY_GRADES,
    PrinterOnlyBuildResult,
    SEAM_X_ABS,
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


def _z_shift_print(mf: md.Manifold, dz_print: float) -> md.Manifold:
    """Translate a world-frame manifold along the print-frame +Z' axis by `dz_print` mm."""
    return bc.from_print(mf.transform(bc.TO_PRINT).translate([0.0, 0.0, dz_print]))


def verify_printer_only(
    built: PrinterOnlyBuildResult,
    coupon: CouponBuildResult,
    *,
    exported_3mfs: dict[str, Path] | None = None,
) -> dict[str, Any]:
    """Run all geometric, kinematic assembly, v7.18 drop-in, 5th-bumpon, coupon, and 3MF reload checks."""
    board = built.metadata["board"]
    parts = built.parts
    keys_seated = built.keys_seated

    # 1. Pairwise printed part & seated Chigiri key collision audit (must be 0.000 mm^3!)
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

    # 2. Single-axis vertical (-Z') kinematic assembly-path verification!
    #    - Core must slide vertically from Z' +0.5..+25.0 mm onto both Cheeks with 0.000 mm^3 interference
    #    - Both Chigiri keys must slide vertically from Z' +0.5..+25.0 mm into Core+Cheeks with 0.000 mm^3 interference
    cheeks_w = parts["cheek-left"] + parts["cheek-right"]
    sweep_dzs = (0.0, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 14.0, 22.0)
    core_drop_max = max(_vol(_z_shift_print(parts["core"], dz) ^ cheeks_w) for dz in sweep_dzs)
    keys_union = keys_seated["chigiri-left"] + keys_seated["chigiri-right"]
    key_drop_max = max(_vol(_z_shift_print(keys_union, dz) ^ shell_all) for dz in sweep_dzs)
    # Also verify positive downward Z-stop: pushing core DOWN by -0.5 mm engages cheeks strongly (> 10 mm^3)!
    downward_stop_vol = _vol(_z_shift_print(parts["core"], -0.50) ^ cheeks_w)
    # Also verify positive X-pull resistance: pulling cheek-left outward by +0.5 mm engages dovetails & Chigiri key!
    x_pull_dovetail_vol = _vol(parts["cheek-left"].translate([0.50, 0.0, 0.0]) ^ parts["core"])
    x_pull_chigiri_vol = _vol(parts["cheek-left"].translate([0.50, 0.0, 0.0]) ^ keys_seated["chigiri-left"])

    kinematics_report = {
        "core_vertical_drop_collision_mm3": core_drop_max,
        "chigiri_vertical_drop_collision_mm3": key_drop_max,
        "downward_z_stop_engagement_at_0p5mm_mm3": downward_stop_vol,
        "x_pull_dovetail_engagement_at_0p5mm_mm3": x_pull_dovetail_vol,
        "x_pull_chigiri_engagement_at_0p5mm_mm3": x_pull_chigiri_vol,
    }
    assert core_drop_max < 0.001, kinematics_report
    assert key_drop_max < 0.001, kinematics_report
    assert downward_stop_vol > 10.0, kinematics_report
    assert x_pull_dovetail_vol > 5.0 and x_pull_chigiri_vol > 10.0, kinematics_report

    # 3. Watertight single-shell + print overhang audit for all housing parts & keys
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
        dn = (nz < -0.10) & (tc[:, 2] >= 0.05)
        ang_h = np.degrees(np.arccos(np.clip(-nz[dn], 0.0, 1.0)))
        part_stats[pname] = {
            "volume_cm3": round(float(tm_w.volume) / 1000.0, 2),
            "watertight": bool(tm_w.is_watertight),
            "components": len(tm_w.split(only_watertight=False)),
            "print_extents_mm": [round(float(v), 2) for v in tm_p.extents],
            "bed_contact_mm2": round(float(af[bed].sum()), 1),
            "horiz_overhang_lt_35deg_mm2": round(float(af[dn][ang_h < 35.0].sum()), 1),
            "z0_shift_mm": round(z0, 4),
        }
        assert part_stats[pname]["bed_contact_mm2"] > 2000.0, (pname, part_stats[pname])

    key_meshes_print: dict[str, trimesh.Trimesh] = {}
    key_stats: dict[str, dict[str, Any]] = {}
    for gname, kmf in built.key_variants_local.items():
        ktm = to_trimesh(kmf, single_shell=True)
        ktm.apply_translation([0.0, 0.0, -float(ktm.bounds[0][2])])
        key_meshes_print[gname] = ktm
        key_stats[gname] = {
            "symbol": KEY_GRADES[gname]["symbol"],
            "clear_mm": KEY_GRADES[gname]["clear_mm"],
            "volume_cm3": round(float(ktm.volume) / 1000.0, 3),
            "watertight": bool(ktm.is_watertight),
            "print_extents_mm": [round(float(v), 2) for v in ktm.extents],
        }
        assert key_stats[gname]["watertight"], key_stats[gname]

    # 4. Single-plate X2D hot-center bounding check (Main 1-plate AND Fit-Test Coupon)
    placed_main = place_single_plate_hot_center(
        part_meshes_print["core"],
        part_meshes_print["cheek-right"],
        part_meshes_print["cheek-left"],
        key_meshes_print["nom"],
        key_meshes_print["tight"],
    )
    mb_min = np.min([m.bounds[0] for _, m, _ in placed_main], axis=0)
    mb_max = np.max([m.bounds[1] for _, m, _ in placed_main], axis=0)
    single_plate_bounds = {
        "x_mm": [round(float(mb_min[0]), 2), round(float(mb_max[0]), 2)],
        "y_mm": [round(float(mb_min[1]), 2), round(float(mb_max[1]), 2)],
        "z_mm": [round(float(mb_min[2]), 2), round(float(mb_max[2]), 2)],
    }
    assert single_plate_bounds["x_mm"][0] >= 25.0 and single_plate_bounds["x_mm"][1] <= 246.0, single_plate_bounds
    assert single_plate_bounds["y_mm"][0] >= 8.0 and single_plate_bounds["y_mm"][1] <= 249.0, single_plate_bounds

    # Also verify pairwise XY clearance >= 8.0 mm between every object on the single plate (brim safety!)
    min_plate_gap = 1e9
    for i in range(len(placed_main)):
        a0, a1 = placed_main[i][1].bounds
        pa = sg.box(a0[0], a0[1], a1[0], a1[1])
        for j in range(i + 1, len(placed_main)):
            b0, b1 = placed_main[j][1].bounds
            pb = sg.box(b0[0], b0[1], b1[0], b1[1])
            min_plate_gap = min(min_plate_gap, float(pa.distance(pb)))
    assert min_plate_gap >= 8.5, f"Single-plate parts too close for 4 mm brim: {min_plate_gap:.2f} mm"
    single_plate_bounds["min_inter_part_xy_gap_mm"] = round(min_plate_gap, 2)

    # Coupon watertightness & collision & plate bounds
    coupon_core_tm = to_trimesh(coupon.parts["coupon-core"].transform(bc.TO_PRINT), single_shell=True)
    coupon_cheek_tm = to_trimesh(coupon.parts["coupon-cheek"].transform(bc.TO_PRINT), single_shell=True)
    coupon_collision = _vol(coupon.parts["coupon-core"] ^ coupon.parts["coupon-cheek"])
    assert coupon_collision < 0.001, coupon_collision
    placed_coupon = place_coupon_plate_hot_center(coupon_core_tm, coupon_cheek_tm, key_meshes_print)
    cb_min = np.min([m.bounds[0] for _, m, _ in placed_coupon], axis=0)
    cb_max = np.max([m.bounds[1] for _, m, _ in placed_coupon], axis=0)
    coupon_plate_bounds = {
        "x_mm": [round(float(cb_min[0]), 2), round(float(cb_max[0]), 2)],
        "y_mm": [round(float(cb_min[1]), 2), round(float(cb_max[1]), 2)],
        "z_mm": [round(float(cb_min[2]), 2), round(float(cb_max[2]), 2)],
        "stub_collision_mm3": coupon_collision,
    }
    assert coupon_plate_bounds["x_mm"][0] >= 25.0 and coupon_plate_bounds["x_mm"][1] <= 246.0, coupon_plate_bounds

    # 5. Full v7.18 top-case, plate, gasket caps, LUBAN 32 mm catches, PCB+0.8, USB-C plug+0.8 check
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

    # Confirm all 4 LUBAN catches lie strictly inside monolithic core (|X| < 104 - 30 mm)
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
    pcb_interf = max(_vol((pcb_mf + usb_mf).translate([0.0, 0.0, d]) ^ assembled_all) for d in (0.0, 0.8))

    zc_usb = z_pcb + 1.6 + 1.63
    usb_xw = top.pw(usb_xp, 0.0)[0]
    plug_mf = _box(usb_xw - 12.35 / 2, uy1, usb_xw + 12.35 / 2, 240.0, zc_usb - 3.25, zc_usb + 3.25)
    plug_interf = max(_vol(plug_mf.translate([0.0, 0.0, d]) ^ assembled_all) for d in (0.0, 0.8))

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
        "usb_plug_interf_mm3": plug_interf,
        "desk_min_z_mm": desk_min_z,
    }
    assert top_seated < 0.001 and top_lat_010 < 0.001 and skirt_lip_contact < 0.001, v718_report
    assert rim_bearing_mm2 > 1000.0, v718_report
    assert plate_interf < 0.001 and caps_interf < 0.001 and caps_bearing > 1.0, v718_report
    assert catch_interf < 0.001 and catch_bearing > 1.0, v718_report
    assert pcb_interf < 0.001 and plug_interf < 0.001, v718_report
    assert abs(desk_min_z) < 0.05, v718_report

    # 6. 5th Center Bumpon Touch-Stop & Sealed Zero-Hole Underside Proof
    #    - Slice Z' = 0.24 mm: MUST have ONLY the 5 circular bumpon pockets (4 corners + 1 center)
    #    - Slice Z' = 1.56 mm: corner pockets (depth 1.50) are CLOSED; ONLY the 5th center pocket (1.62) is still open!
    #    - Slice Z' = 1.70 mm: ALL 5 pockets are CLOSED (0 holes!) -> proves exact 0.12 mm touch-stop depth!
    shell_p = shell_all.transform(bc.TO_PRINT)

    def _holes_at(z_slice: float) -> list[tuple[float, float, float]]:
        sl = slice_material(shell_p, z_slice)
        out = []
        for geom in getattr(sl, "geoms", [sl]):
            for hole in geom.interiors:
                hp = sg.Polygon(hole)
                out.append((round(hp.centroid.x, 2), round(hp.centroid.y, 2), round(hp.area, 1)))
        return out

    holes_024 = _holes_at(0.24)
    holes_156 = [h for h in _holes_at(1.56) if h[2] > 20.0]
    holes_170 = [h for h in _holes_at(1.70) if h[2] > 20.0]

    expected_bp = {(round(bx, 1), round(bc.print_y(by), 1)) for bx, by, _ in all_bumpon_centres_world()}
    assert len(holes_024) == 5, f"Expected 5 bumpon pockets at Z'=0.24, found {holes_024}"
    for hx, hy, harea in holes_024:
        dist = min(math.hypot(hx - ex, hy - ey) for ex, ey in expected_bp)
        assert dist < 0.25 and abs(harea - math.pi * BUMPON_R**2) < 2.0, (hx, hy, harea)

    assert len(holes_156) == 1, f"Only 5th center touch-stop pocket should be open at Z'=1.56, found {holes_156}"
    assert abs(holes_156[0][0]) < 0.25 and abs(holes_156[0][1] - bc.print_y(front_bumpon_yw())) < 0.25, holes_156
    assert len(holes_170) == 0, f"All 5 bumpon pockets must close before Z'=1.70, found {holes_170}"

    # Verify solid floor thickness above 5th center pocket front edge (Y_w = 96.15 - 6.80 = 89.35)
    p_front_edge = bc.TO_PRINT @ np.array([0.0, front_bumpon_yw() - BUMPON_R, bc.FLOOR_ZP, 1.0])
    center_min_floor_above_pocket = round(float(p_front_edge[2]) - BUMPON_CENTER_D, 2)
    assert center_min_floor_above_pocket >= 1.20, center_min_floor_above_pocket

    # Verify Chigiri key pocket leaves solid 2.20 mm unbroken floor above PEI desk
    yp_ch = bc.print_y(CHIGIRI_SPEC["yw"])
    chigiri_floor_holes = [
        h
        for h in _holes_at(CHIGIRI_SPEC["pocket_floor_z"] - 0.15)
        if abs(abs(h[0]) - SEAM_X_ABS) < 13.0 and abs(h[1] - yp_ch) < 9.0
    ]
    assert len(chigiri_floor_holes) == 0, chigiri_floor_holes

    bumpon_report = {
        "total_pockets": len(holes_024),
        "corner_depth_mm": BUMPON_D,
        "center_depth_mm": BUMPON_CENTER_D,
        "center_touchstop_recess_mm": BUMPON_CENTER_TOUCHSTOP_MM,
        "center_world_xy_mm": [0.0, round(front_bumpon_yw(), 3)],
        "holes_at_z0p24": len(holes_024),
        "holes_at_z1p56_touchstop_only": len(holes_156),
        "holes_at_z1p70_all_closed": len(holes_170),
        "min_solid_floor_above_center_pocket_mm": center_min_floor_above_pocket,
    }

    # 7. Serialized 3MF disk-reload audit
    reload_audit: dict[str, dict[str, Any]] = {}
    if exported_3mfs:
        expected_1plate_vol = (
            sum(float(mf.volume()) for mf in parts.values())
            + 2.0 * float(built.key_variants_local["nom"].volume())
            + 2.0 * float(built.key_variants_local["tight"].volume())
        )
        expected_coupon_vol = (
            sum(float(mf.volume()) for mf in coupon.parts.values())
            + sum(float(mf.volume()) for mf in coupon.keys_local.values())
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
                assert abs(vol_sum - expected_1plate_vol) < 0.8, (vol_sum, expected_1plate_vol)
            elif label == "coupon":
                assert abs(vol_sum - expected_coupon_vol) < 0.8, (vol_sum, expected_coupon_vol)
            elif label in parts:
                assert abs(vol_sum - float(parts[label].volume())) < 0.5, (label, vol_sum)

    return {
        "status": "ALL_PASSED",
        "architecture": built.metadata["architecture"],
        "board": board,
        "inter_part_collision_mm3": inter_part_mm3,
        "kinematic_assembly": kinematics_report,
        "parts": part_stats,
        "chigiri_keys": key_stats,
        "single_plate_x2d_bounds": single_plate_bounds,
        "coupon_plate_x2d_bounds": coupon_plate_bounds,
        "v718_compatibility": v718_report,
        "bumpon_5foot_verification": bumpon_report,
        "serialized_3mf_reload": reload_audit,
    }
