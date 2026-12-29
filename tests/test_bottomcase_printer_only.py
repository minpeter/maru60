"""Regression & mutation-proof tests for Maru60 100% 3D-printer-only bottom case (`3pc-Core208-PrinterOnly`)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.bottomcase_printer_only.build_and_export import PUBLISH_DIR, build_and_export
from tools.bottomcase_printer_only.geometry import (
    BUMPON_CENTER_D,
    BUMPON_CENTER_TOUCHSTOP_MM,
    BUMPON_D,
    CHIGIRI_SPEC,
    DOVETAIL_XY_CLEAR,
    KEY_GRADES,
    PLUG_GRADES,
    SEAM_X_ABS,
    ZLOCK_SPEC,
    build_fit_coupon,
    build_printer_only_bottomcase,
)
from tools.bottomcase_printer_only.verify import verify_printer_only


class BottomcasePrinterOnlyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.built = build_printer_only_bottomcase()
        cls.coupon = build_fit_coupon(cls.built)
        cls.report = verify_printer_only(cls.built, cls.coupon)

    def test_zero_interference_v718_drop_in_compatibility(self) -> None:
        self.assertEqual(self.report["status"], "ALL_PASSED")
        v718 = self.report["v718_compatibility"]
        for key in (
            "top_seated_mm3",
            "top_lateral_0p10_mm3",
            "skirt_lip_contact_mm3",
            "plate_interf_mm3",
            "caps_interf_mm3",
            "catch_interf_mm3",
            "pcb_interf_mm3",
            "usb_plug_interf_mm3",
        ):
            self.assertEqual(v718[key], 0.0, f"v7.18 interface collision in {key}: {v718[key]}")
        self.assertGreater(v718["rim_bearing_mm2"], 1000.0)
        self.assertGreater(v718["caps_bearing_mm3"], 1.0)
        self.assertGreater(v718["catch_bearing_mm3"], 1.0)
        self.assertLess(abs(v718["desk_min_z_mm"]), 0.05)

    def test_6dof_kinematics_zlock_retention_and_rail_splines(self) -> None:
        for pair, vol in self.report["inter_part_collision_mm3"].items():
            self.assertEqual(vol, 0.0, f"Seated collision in {pair}: {vol}")
        kin = self.report["kinematic_assembly"]
        self.assertEqual(kin["core_vertical_drop_collision_mm3"], 0.0)
        self.assertEqual(kin["chigiri_vertical_drop_collision_mm3"], 0.0)
        self.assertEqual(kin["zlock_entry_drop_collision_mm3"], 0.0)
        self.assertEqual(kin["zlock_x_slide_collision_mm3"], 0.0)
        self.assertEqual(kin["zlock_plug_drop_collision_mm3"], 0.0)
        # Positive -Z' cheek retention via Z-lock + filler plug back-out stop (P0-1)
        self.assertGreater(kin["cheek_left_neg_z_retention_at_0p5mm_mm3"], 10.0)
        self.assertGreater(kin["cheek_right_neg_z_retention_at_0p5mm_mm3"], 10.0)
        self.assertGreater(kin["zlock_in_core_pos_z_at_0p5mm_mm3"], 10.0)
        self.assertGreater(kin["zlock_in_core_neg_z_at_0p5mm_mm3"], 10.0)
        self.assertGreater(kin["zlock_backout_plug_stop_at_0p6mm_mm3"], 4.0)
        # Z-lock 3-grade filler plugs real self-locking wedging before bottoming (0.96 mm stroke reserve)
        self.assertGreaterEqual(kin["zlock_plug_stroke_reserve_mm"], 0.90)
        self.assertLessEqual(kin["zlock_plug_drop_to_contact_mm"], 0.50 * kin["zlock_plug_stroke_reserve_mm"] + 1e-6)
        self.assertEqual(set(kin["zlock_plug_grades"].keys()), set(PLUG_GRADES.keys()))
        self.assertGreater(kin["zlock_plug_pressed_0p30mm_side_wedge_mm3"], 0.5)
        self.assertEqual(kin["zlock_plug_pressed_0p30mm_floor_hit_mm3"], 0.0)
        # Core Z-stop, X-pull locks, and all 4 rail spline Y-locks + full-Z zero-sliver wall checks
        self.assertGreater(kin["downward_z_stop_engagement_at_0p5mm_mm3"], 10.0)
        self.assertGreater(kin["x_pull_dovetail_engagement_at_0p5mm_mm3"], 5.0)
        self.assertGreater(kin["x_pull_chigiri_engagement_at_0p5mm_mm3"], 10.0)
        for rkey, rvol in kin["rail_spline_y_locks"].items():
            self.assertGreater(rvol, 3.0, f"Weak rail spline lock {rkey}: {rvol}")
        for sp_name, walls in kin["rail_spline_min_socket_walls_mm"].items():
            self.assertEqual(walls["sliver_hits_lt_1p2mm"], 0, f"Sliver detected in {sp_name}: {walls}")
            self.assertGreaterEqual(walls["min_lo_mm"], 1.20, f"Thin spline lo wall {sp_name}: {walls}")
            self.assertGreaterEqual(walls["min_hi_mm"], 1.20, f"Thin spline hi wall {sp_name}: {walls}")
            self.assertGreaterEqual(walls["min_at_vgroove_apex_mm"], 1.20, f"Thin V-groove wall {sp_name}: {walls}")

    def test_chigiri_inward_pulling_wedge_before_bottoming_and_uniform_dovetail_clear(self) -> None:
        cw = self.report["chigiri_wedge_tightening"]
        self.assertGreaterEqual(cw["stroke_reserve_mm"], 1.5)
        self.assertEqual(cw["nom_pressed_0p50mm_floor_hit_mm3"], 0.0)
        self.assertGreater(cw["nom_pressed_0p50mm_core_engagement_mm3"], 1.0)
        self.assertGreater(cw["nom_pressed_0p50mm_cheek_engagement_mm3"], 1.0)
        # P1-B: strictly inward clamping pull (0.000 mm^3 outer end-wall push-apart, >=95% inward pull ratio!)
        self.assertEqual(cw["full_press_1p20mm_outer_end_push_cheek_mm3"], 0.0)
        self.assertEqual(cw["full_press_1p20mm_outer_end_push_core_mm3"], 0.0)
        self.assertGreater(cw["clamping_force_inward_pull_x_mm"], 5.0)
        self.assertGreaterEqual(cw["clamping_inward_pull_ratio"], 0.95)
        for gname, ginfo in cw["grades"].items():
            self.assertLessEqual(
                ginfo["drop_to_wall_contact_mm"],
                0.60 * cw["stroke_reserve_mm"] + 1e-6,
                f"Chigiri grade {gname} bottoms out too close to floor",
            )

        dt = self.report["dovetail_normal_clearance_mm"]
        for dt_name, clr in dt.items():
            self.assertGreaterEqual(clr, 0.085, f"{dt_name} normal clearance too tight: {clr}")
            self.assertLessEqual(clr, 0.115, f"{dt_name} normal clearance too loose: {clr}")
        self.assertAlmostEqual(DOVETAIL_XY_CLEAR, 0.10, places=3)

        # P1-C: zero L1->L2 outward flare across all housing and hardware parts
        for pname, g_mm2 in self.report["zlock_hardware"]["l2_outward_growth_mm2"].items():
            self.assertLess(g_mm2, 0.05, f"L2 outward flare on {pname}: {g_mm2} mm^2")

    def test_canot_m2_bores_and_clean_non_stock_overhangs(self) -> None:
        cb = self.report["canot_m2_bores"]
        self.assertEqual(cb["expected_count"], 8)
        self.assertEqual(cb["found_top_slice_zp16p9"], 8)
        self.assertEqual(cb["found_deep_slice_zp18p8"], 8)
        self.assertEqual(cb["pierced_floor_zp19p75"], 0)
        self.assertLessEqual(self.report["parts"]["core"]["horiz_overhang_lt_35deg_non_stock_mm2"], 25.0)
        self.assertLessEqual(self.report["parts"]["cheek-left"]["horiz_overhang_lt_35deg_non_stock_mm2"], 10.0)
        self.assertLessEqual(self.report["parts"]["cheek-right"]["horiz_overhang_lt_35deg_non_stock_mm2"], 10.0)

    def test_five_foot_bumpon_layout_and_1p80mm_default_empty_center_pocket(self) -> None:
        bp = self.report["bumpon_5foot_verification"]
        self.assertEqual(bp["total_pockets"], 5)
        self.assertEqual(bp["holes_at_z0p24"], 5)
        self.assertEqual(bp["holes_at_z1p56_touchstop_only"], 1)
        self.assertEqual(bp["holes_at_z1p86_all_closed"], 0)
        self.assertAlmostEqual(bp["corner_depth_mm"], BUMPON_D, places=3)
        self.assertAlmostEqual(bp["center_depth_mm"], BUMPON_CENTER_D, places=3)
        self.assertAlmostEqual(bp["center_touchstop_recess_mm"], BUMPON_CENTER_TOUCHSTOP_MM, places=3)
        self.assertEqual(bp["center_world_xy_mm"][0], 0.0)
        self.assertGreaterEqual(bp["min_solid_floor_above_center_pocket_mm"], 1.05)

    def test_single_plate_13parts_and_expanded_coupon_12parts_fit_x2d_envelope(self) -> None:
        b = self.report["single_plate_x2d_bounds"]
        self.assertEqual(b["part_count"], 13)
        self.assertGreaterEqual(b["x_mm"][0], 25.0)
        self.assertLessEqual(b["x_mm"][1], 246.0)
        self.assertGreaterEqual(b["y_mm"][0], 8.0)
        self.assertLessEqual(b["y_mm"][1], 249.0)
        self.assertGreaterEqual(b["min_inter_part_xy_gap_mm"], 8.5)

        cb = self.report["coupon_plate_x2d_bounds"]
        self.assertEqual(cb["part_count"], 12)
        self.assertEqual(cb["front_stub_collision_mm3"], 0.0)
        self.assertEqual(cb["rear_stub_collision_mm3"], 0.0)
        self.assertGreaterEqual(cb["x_mm"][0], 25.0)
        self.assertLessEqual(cb["x_mm"][1], 246.0)
        self.assertGreaterEqual(cb["min_inter_part_xy_gap_mm"], 8.5)

    def test_zero_extra_hardware_metadata_and_zlock_spec(self) -> None:
        meta = self.built.metadata
        self.assertEqual(meta["extra_hardware_skus"], 0)
        self.assertFalse(meta["glue_required"])
        self.assertFalse(meta["supports_required"])
        self.assertEqual(meta["seams_x_mm"], [-SEAM_X_ABS, +SEAM_X_ABS])
        self.assertEqual(set(self.report["chigiri_keys"].keys()), set(KEY_GRADES.keys()))
        self.assertAlmostEqual(CHIGIRI_SPEC["taper_ratio"], 14.0, places=3)
        self.assertAlmostEqual(ZLOCK_SPEC["key_len"], 18.0, places=3)

    def test_export_and_3mf_reload_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rep = build_and_export(out_dir=Path(tmp), publish=False)
            self.assertEqual(rep["status"], "ALL_PASSED")
            reloads = rep["serialized_3mf_reload"]
            for label in ("1plate", "coupon", "chigiri-keys-pack", "core", "cheek-left", "cheek-right"):
                self.assertIn(label, reloads)
                self.assertTrue(reloads[label]["watertight"])

    def test_published_models_manifest_and_honest_x2d_slice_audits(self) -> None:
        if not (PUBLISH_DIR / "manifest.json").exists():
            self.skipTest("Published models directory not present")
        manifest = json.loads((PUBLISH_DIR / "manifest.json").read_text())
        self.assertEqual(manifest["verification_status"], "ALL_PASSED")
        for fname in manifest["files"]:
            self.assertTrue((PUBLISH_DIR / fname).is_file(), f"Missing published 3MF: {fname}")

        for audit_name in (
            "slice-audit-1plate-pla-matte.json",
            "slice-audit-coupon-pla-matte.json",
            "slice-audit-1plate-petcf.json",
        ):
            apath = PUBLISH_DIR / audit_name
            self.assertTrue(apath.is_file(), f"Missing X2D slice audit: {audit_name}")
            aud = json.loads(apath.read_text())
            self.assertEqual(aud["outside"], "false")
            self.assertEqual(aud["printer_model_id"], "N6")
            self.assertEqual(aud["support_and_tower_g"], 0.0)
            self.assertEqual(aud["toolchanges"], 0)
            self.assertEqual(aud["l1_t1_e"], 0.0)
            self.assertEqual(aud["l1_true_overlaps"], 0)
            self.assertLessEqual(aud["l2_brim_overlap_mm"], 0.5)
            self.assertLessEqual(aud["l2_unbacked_overhang_mm"], 2.0)
            self.assertEqual(aud["scarf_z_moves"], 0)
            self.assertTrue(aud["aux_fan_off"])
            self.assertGreaterEqual(aud["t0_box"][0], 20.5)
            self.assertLessEqual(aud["t0_box"][2], 250.5)
            self.assertLessEqual(aud["max_external_bridge_mm"], 14.5)
            self.assertLessEqual(aud["max_overhang_wall_mm"], 14.5)
            self.assertLessEqual(aud["max_unsupported_any_feature_mm"], 14.5)
            self.assertLessEqual(aud["max_continuous_unbacked_path_mm"], 14.5)
            self.assertEqual(aud["fast_unbacked_gap_infill_count"], 0)
            self.assertEqual(aud["aux_fan_on_cmd_count"], 0)
            # Zero opposing Z-seams on flush mating planes (both 1plate AND coupon!) + clean Chigiri/Z-lock plug seams
            self.assertEqual(aud["seam_audit"]["seam_pairs_checked"], 2)
            self.assertEqual(aud["seam_audit"]["opposing_seam_pairs"], 0)
            self.assertLessEqual(aud["seam_audit"]["flush_mating_plane_seams"], 4)
            self.assertEqual(aud["seam_audit"]["chigiri_shoulder_seams"], 0)
            self.assertEqual(aud["seam_audit"]["zlock_plug_wedge_seams"], 0)
            self.assertEqual(aud["zlock_floor_sparse_infill_layers_le_1p65mm"], [])
            # Distinct CANOT bore count (8 on 1plate, 1 on coupon) + honest CONFIG_BLOCK parity + SHA-256
            want_bores = 1 if "coupon" in audit_name else 8
            self.assertEqual(aud["canot_distinct_bores"], want_bores)
            self.assertEqual(aud["config_block_verified"]["sparse_infill_pattern"], "cubic")
            self.assertEqual(aud["config_block_verified"]["enable_support"], "0")
            self.assertEqual(aud["config_block_verified"]["xy_hole_compensation"], "0")
            self.assertEqual(aud["config_block_verified"]["bridge_angle"], "0")
            self.assertEqual(aud["config_block_verified"]["top_one_wall_type"], "not apply")
            self.assertAlmostEqual(float(aud["config_block_verified"]["elefant_foot_compensation"]), 0.10, places=3)
            self.assertIsNotNone(aud["canot_gcode_physical_id_mm"])
            self.assertGreaterEqual(aud["canot_gcode_physical_id_mm"][0], 3.10)
            self.assertLessEqual(aud["canot_gcode_physical_id_mm"][1], 3.26)
            self.assertEqual(aud["input_3mf_sha256"], manifest["files"][aud["input_3mf_name"]]["sha256"])


if __name__ == "__main__":
    unittest.main()
