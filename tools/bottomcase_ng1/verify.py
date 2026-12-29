"""Rigorous geometric, v7.18 drop-in, hardware, DFM, and 3MF reload verifier for Maru60 NG1."""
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
    BOARD,
    BUMPON_D,
    BUMPON_R,
    CHORDS,
    NG1BuildResult,
    SEAM_X_ABS,
    TIE_BOLT_SPEC,
    place_single_plate_hot_center,
)

ROOT = Path(__file__).resolve().parents[2]


def _box(x0: float, y0: float, x1: float, y1: float, z0: float, z1: float) -> md.Manifold:
    return md.Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])


def _vol(m: md.Manifold) -> float:
    v = round(float(m.volume()), 4)
    return 0.0 if v == 0.0 else v


def verify_ng1(
    built: NG1BuildResult,
    *,
    exported_3mfs: dict[str, Path] | None = None,
) -> dict[str, Any]:
    """Run all geometric, v7.18 nesting, hardware clearance, assembly path, and X2D fit checks."""
    board = built.metadata["board"]
    parts = built.parts
    hardware = built.hardware

    # 1. Pairwise printed part collision + watertight single-shell audit
    pnames = list(parts.keys())
    inter_part_mm3: dict[str, float] = {}
    for i in range(len(pnames)):
        for j in range(i + 1, len(pnames)):
            iv = _vol(parts[pnames[i]] ^ parts[pnames[j]])
            inter_part_mm3[f"{pnames[i]}_vs_{pnames[j]}"] = iv
            assert iv < 0.001, f"Printed parts collide ({pnames[i]} vs {pnames[j]}): {iv} mm^3"

    shell_all = md.Manifold.batch_boolean(list(parts.values()), md.OpType.Add)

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

    # 2. Single-plate X2D hot-center bounding check (X in [20.5..250.5], Y in [8..250])
    placed = place_single_plate_hot_center(
        part_meshes_print["core"],
        part_meshes_print["cheek-right"],
        part_meshes_print["cheek-left"],
    )
    all_bmin = np.min([m.bounds[0] for _, m, _ in placed], axis=0)
    all_bmax = np.max([m.bounds[1] for _, m, _ in placed], axis=0)
    single_plate_bounds = {
        "x_mm": [round(float(all_bmin[0]), 2), round(float(all_bmax[0]), 2)],
        "y_mm": [round(float(all_bmin[1]), 2), round(float(all_bmax[1]), 2)],
        "z_mm": [round(float(all_bmin[2]), 2), round(float(all_bmax[2]), 2)],
    }
    assert single_plate_bounds["x_mm"][0] >= 25.0 and single_plate_bounds["x_mm"][1] <= 246.0, single_plate_bounds
    assert single_plate_bounds["y_mm"][0] >= 8.0 and single_plate_bounds["y_mm"][1] <= 249.0, single_plate_bounds

    # 3. Full v7.18 top-case, plate, gasket caps, LUBAN 32 mm catches, PCB+0.8, USB-C plug+0.8 check
    top_left, top_right = top.build_halves(board, luban_catches=True, inserts=True)
    top_mf = top_left + top_right

    top_seated = _vol(shell_all ^ top_mf)
    top_lat_010 = max(
        _vol(shell_all.translate([d if ax == "x" else 0.0, d if ax == "y" else 0.0, 0.0]) ^ top_mf)
        for ax in ("x", "y")
        for d in (-0.10, 0.10)
    )
    lifted = shell_all.translate([0.0, 0.0, -0.05]) ^ top_mf
    rim_bearing_mm2 = round(_vol(lifted) / 0.05, 1)
    skirt_lip_contact = _vol(lifted ^ _box(-200.0, 0.0, 200.0, 250.0, top.SKIRT_H - 1.0, top.SKIRT_H + 1.0))

    plate_t = spec.value("plate.thickness")
    upper_seat = top.Z_GASKET
    seat_gap = round(bc.CAP_SEAT_ZP - upper_seat, 6)
    seated_plate_z = round(upper_seat + (seat_gap - plate_t) / 2.0, 6)
    plate_frame = PlateFrame(top.DX_PW, top.DY_PW, -1.0)
    plate_mf = md.CrossSection([plate_gas_world(plate_frame)]).extrude(plate_t).translate([0.0, 0.0, top.Z_PLATE])
    plate_interf = max(
        _vol(plate_mf.translate([0.0, 0.0, d]) ^ shell_all)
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
    caps_interf = _vol(caps_mf ^ shell_all)
    caps_bearing = _vol(caps_mf.translate([0.0, 0.0, 0.10]) ^ shell_all)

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
    catch_interf = _vol((strikes + catches) ^ shell_all)
    catch_bearing = _vol(catches.translate([0.0, 0.0, 0.05]) ^ shell_all)

    # Confirm all 4 LUBAN catch sites lie strictly inside monolithic core (|X| < 104 mm)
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
    pcb_interf = max(_vol((pcb_mf + usb_mf).translate([0.0, 0.0, d]) ^ shell_all) for d in (0.0, 0.8))

    zc_usb = z_pcb + 1.6 + 1.63
    usb_xw = top.pw(usb_xp, 0.0)[0]
    plug_mf = _box(usb_xw - 12.35 / 2, uy1, usb_xw + 12.35 / 2, 240.0, zc_usb - 3.25, zc_usb + 3.25)
    plug_interf = max(_vol(plug_mf.translate([0.0, 0.0, d]) ^ shell_all) for d in (0.0, 0.8))

    desk_min_z = round(float(shell_all.transform(bc.TO_PRINT).bounding_box()[2]), 4)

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

    # 4. Strict 0.000 mm^3 hardware interference checks (ALL bars, ALL bolts/washers, ALL DIN 562 nuts!)
    pcb_down_08 = (pcb_mf + usb_mf).translate([0.0, 0.0, 0.8])
    plug_down_08 = plug_mf.translate([0.0, 0.0, 0.8])
    bumpon_vols = md.Manifold.batch_boolean(
        [
            bc.from_print(
                md.Manifold.cylinder(BUMPON_D + 0.05, BUMPON_R, BUMPON_R, 36).translate([bx, bc.print_y(by), -0.05])
            )
            for bx, by in bc.bumpon_centres_world()
        ],
        md.OpType.Add,
    )

    hw_checks: dict[str, dict[str, float]] = {}
    for hname, hman in hardware.items():
        v_shell = _vol(hman ^ shell_all)
        v_pcb = _vol(hman ^ pcb_down_08)
        v_bp = _vol(hman ^ bumpon_vols)
        v_usb = _vol(hman ^ plug_down_08)
        hw_checks[hname] = {
            "vs_shell_mm3": v_shell,
            "vs_pcb_down0p8_mm3": v_pcb,
            "vs_bumpon_mm3": v_bp,
            "vs_usb_plug_mm3": v_usb,
        }
        assert v_shell < 0.001, f"Hardware {hname} collides with printed shell ({v_shell} mm^3)!"
        assert v_pcb < 0.001, f"Hardware {hname} collides with PCB+0.8 ({v_pcb} mm^3)!"
        assert v_bp < 0.001, f"Hardware {hname} collides with bumpon ({v_bp} mm^3)!"
        assert v_usb < 0.001, f"Hardware {hname} collides with USB plug ({v_usb} mm^3)!"

    # Also prove clamp bolts/washers sit strictly above steel bars (0.000 mm^3 overlap) and nuts clear bars
    all_bars = md.Manifold.batch_boolean([hardware[c["name"]] for c in CHORDS], md.OpType.Add)
    assert _vol(hardware["clamp-bolts-and-washers"] ^ all_bars) < 0.001
    assert _vol(hardware["clamp-din562-nuts"] ^ all_bars) < 0.001

    # 5. Physical assembly & mechanical engagement probes
    #    5a. Every clamp washer overlaps its steel bar top face by >= 0.75 mm
    #    5b. Every DIN 562 nut has an unobstructed horizontal slide-in path from its adjacent bar bay
    clamp_engagement: dict[str, dict[str, float]] = {}
    for chord in CHORDS:
        yp_c = bc.print_y(float(chord["clamp_yw"]))
        yp_e = bc.print_y(float(chord["bar_edge_yw"]))
        dy = abs(yp_c - yp_e)
        bite_mm = round(float(chord["washer_r"]) - (dy + 0.15), 3)
        assert bite_mm >= 0.75, f"{chord['name']} washer bite too small: {bite_mm} mm"

        # Slide-in envelope for nominal DIN 562 nut from bar bay edge to seated clamp center
        nut_w = float(chord["nut_nom_w"])
        nut_h = float(chord["nut_nom_h"])
        nut_z = float(chord["nut_z0"]) + 0.05
        y_lo, y_hi = sorted((yp_c, yp_e))
        slide_vol_hit = 0.0
        for xw in chord["clamp_xs"]:
            slide_probe = bc.from_print(
                md.Manifold.cube([nut_w, (y_hi - y_lo) + nut_w / 2.0, nut_h]).translate(
                    [xw - nut_w / 2.0, y_lo - nut_w / 2.0 if yp_c < yp_e else y_lo, nut_z]
                )
            )
            slide_vol_hit = max(slide_vol_hit, _vol(slide_probe ^ shell_all))
        assert slide_vol_hit < 0.001, f"{chord['name']} DIN 562 slide-in path blocked ({slide_vol_hit} mm^3)!"
        clamp_engagement[chord["name"]] = {
            "washer_bar_bite_mm": bite_mm,
            "din562_slide_path_hit_mm3": slide_vol_hit,
        }

    #    5c. Both M3x18 rear tie-bolts drop cleanly from above into core trenches & nuts into cheek slots
    yp_t = bc.print_y(TIE_BOLT_SPEC["yw"])
    zc_t = TIE_BOLT_SPEC["zc_print"]
    tie_path_hits: dict[str, float] = {}
    for sx in (+SEAM_X_ABS, -SEAM_X_ABS):
        sgn = 1.0 if sx > 0 else -1.0
        tx0, tx1 = sorted((sgn * (TIE_BOLT_SPEC["trench_inner_x"] + 0.15), sgn * (TIE_BOLT_SPEC["core_boss_x"] - 0.15)))
        # 21.0 mm full bolt envelope (head + shank) dropping vertically from Z'=18 down to Z'=zc_t-2.75
        bolt_drop = bc.from_print(
            md.Manifold.cube([tx1 - tx0, 5.60, 14.0]).translate([tx0, yp_t - 2.80, zc_t - 2.80])
        )
        nut_cx = sgn * TIE_BOLT_SPEC["cheek_nut_x"]
        nut_drop = bc.from_print(
            md.Manifold.cube([1.85, 5.55, 14.0]).translate([nut_cx - 0.925, yp_t - 2.775, zc_t - 2.775])
        )
        hit_b = _vol(bolt_drop ^ shell_all)
        hit_n = _vol(nut_drop ^ shell_all)
        tie_path_hits[f"seam_{int(sx):+d}_bolt_drop_mm3"] = hit_b
        tie_path_hits[f"seam_{int(sx):+d}_nut_drop_mm3"] = hit_n
        assert hit_b < 0.001 and hit_n < 0.001, tie_path_hits

    # 6. 100% Sealed Zero-Hole Underside Proof: slice Z' = 0.24 mm (layer 1.5) and verify ONLY 4 holes (the 4 bumpons!)
    shell_p = shell_all.transform(bc.TO_PRINT)
    bed_slice = slice_material(shell_p, 0.24)
    bed_holes = []
    for geom in getattr(bed_slice, "geoms", [bed_slice]):
        for hole in geom.interiors:
            hp = sg.Polygon(hole)
            bed_holes.append((round(hp.centroid.x, 2), round(hp.centroid.y, 2), round(hp.area, 1)))
    assert len(bed_holes) == 4, f"Underside must have ONLY 4 bumpon pockets (zero screw holes), found {bed_holes}"
    expected_bp = {(round(bx, 1), round(bc.print_y(by), 1)) for bx, by in bc.bumpon_centres_world()}
    for hx, hy, harea in bed_holes:
        dist = min(math.hypot(hx - ex, hy - ey) for ex, ey in expected_bp)
        assert dist < 0.25 and abs(harea - math.pi * BUMPON_R**2) < 2.0, (hx, hy, harea)

    # 7. Optional serialized 3MF disk-reload audit
    reload_audit: dict[str, dict[str, Any]] = {}
    if exported_3mfs:
        expected_total_vol = sum(float(mf.volume()) for mf in parts.values())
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
                assert abs(vol_sum - expected_total_vol) < 0.5, (vol_sum, expected_total_vol)
            elif label in parts:
                assert abs(vol_sum - float(parts[label].volume())) < 0.5, (label, vol_sum)

    return {
        "status": "ALL_PASSED",
        "architecture": built.metadata["architecture"],
        "board": board,
        "inter_part_collision_mm3": inter_part_mm3,
        "parts": part_stats,
        "single_plate_x2d_bounds": single_plate_bounds,
        "v718_compatibility": v718_report,
        "hardware_checks": hw_checks,
        "clamp_engagement": clamp_engagement,
        "tie_bolt_insertion_paths": tie_path_hits,
        "underside_z0p24_holes_count": len(bed_holes),
        "serialized_3mf_reload": reload_audit,
    }
