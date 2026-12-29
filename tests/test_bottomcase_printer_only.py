"""Regression tests for Maru60 100% 3D-printer-only bottom case (`3pc-Core208-PrinterOnly`)."""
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
    KEY_GRADES,
    SEAM_X_ABS,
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

    def test_single_axis_vertical_kinematic_assembly_and_positive_locks(self) -> None:
        for pair, vol in self.report["inter_part_collision_mm3"].items():
            self.assertEqual(vol, 0.0, f"Seated collision in {pair}: {vol}")
        kin = self.report["kinematic_assembly"]
        self.assertEqual(kin["core_vertical_drop_collision_mm3"], 0.0)
        self.assertEqual(kin["chigiri_vertical_drop_collision_mm3"], 0.0)
        self.assertGreater(kin["downward_z_stop_engagement_at_0p5mm_mm3"], 10.0)
        self.assertGreater(kin["x_pull_dovetail_engagement_at_0p5mm_mm3"], 5.0)
        self.assertGreater(kin["x_pull_chigiri_engagement_at_0p5mm_mm3"], 10.0)

    def test_five_foot_bumpon_layout_and_0p12mm_touchstop_recess(self) -> None:
        bp = self.report["bumpon_5foot_verification"]
        self.assertEqual(bp["total_pockets"], 5)
        self.assertEqual(bp["holes_at_z0p24"], 5)
        self.assertEqual(bp["holes_at_z1p56_touchstop_only"], 1)
        self.assertEqual(bp["holes_at_z1p70_all_closed"], 0)
        self.assertAlmostEqual(bp["corner_depth_mm"], BUMPON_D, places=3)
        self.assertAlmostEqual(bp["center_depth_mm"], BUMPON_CENTER_D, places=3)
        self.assertAlmostEqual(bp["center_touchstop_recess_mm"], BUMPON_CENTER_TOUCHSTOP_MM, places=3)
        self.assertEqual(bp["center_world_xy_mm"][0], 0.0)
        self.assertGreaterEqual(bp["min_solid_floor_above_center_pocket_mm"], 1.20)

    def test_single_plate_and_coupon_fit_x2d_hot_center_envelope(self) -> None:
        b = self.report["single_plate_x2d_bounds"]
        self.assertGreaterEqual(b["x_mm"][0], 25.0)
        self.assertLessEqual(b["x_mm"][1], 246.0)
        self.assertGreaterEqual(b["y_mm"][0], 8.0)
        self.assertLessEqual(b["y_mm"][1], 249.0)
        self.assertGreaterEqual(b["min_inter_part_xy_gap_mm"], 8.5)

        cb = self.report["coupon_plate_x2d_bounds"]
        self.assertEqual(cb["stub_collision_mm3"], 0.0)
        self.assertGreaterEqual(cb["x_mm"][0], 25.0)
        self.assertLessEqual(cb["x_mm"][1], 246.0)

    def test_chigiri_key_grades_and_zero_extra_hardware_metadata(self) -> None:
        meta = self.built.metadata
        self.assertEqual(meta["extra_hardware_skus"], 0)
        self.assertFalse(meta["glue_required"])
        self.assertFalse(meta["supports_required"])
        self.assertEqual(meta["seams_x_mm"], [-SEAM_X_ABS, +SEAM_X_ABS])
        self.assertEqual(set(self.report["chigiri_keys"].keys()), set(KEY_GRADES.keys()))
        self.assertAlmostEqual(CHIGIRI_SPEC["taper_ratio"], 14.0, places=3)

    def test_export_and_3mf_reload_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rep = build_and_export(out_dir=Path(tmp), publish=False)
            self.assertEqual(rep["status"], "ALL_PASSED")
            reloads = rep["serialized_3mf_reload"]
            for label in ("1plate", "coupon", "chigiri-keys-pack", "core", "cheek-left", "cheek-right"):
                self.assertIn(label, reloads)
                self.assertTrue(reloads[label]["watertight"])

    def test_published_models_manifest_and_x2d_slice_audits(self) -> None:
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
            self.assertEqual(aud["scarf_z_moves"], 0)
            self.assertTrue(aud["aux_fan_off"])
            self.assertGreaterEqual(aud["t0_box"][0], 20.5)
            self.assertLessEqual(aud["t0_box"][2], 250.5)
            self.assertLessEqual(aud["max_external_bridge_mm"], 16.5)


if __name__ == "__main__":
    unittest.main()
