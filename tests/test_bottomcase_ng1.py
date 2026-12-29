"""Regression tests for the NG1 (3pc-Core208-TripleSpar) zero-glue bottom case."""
from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

import trimesh

from tools.bottomcase_ng1.geometry import build_ng1_bottomcase
from tools.bottomcase_ng1.verify import verify_ng1

ROOT = Path(__file__).resolve().parents[1]
PUBLISHED_DIR = ROOT / "models/bottomcase-ng1-triplespar-petcf"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class BottomCaseNG1Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.built = build_ng1_bottomcase()
        cls.report = verify_ng1(cls.built)

    def test_v718_drop_in_compatibility_and_zero_interference(self) -> None:
        v = self.report["v718_compatibility"]
        self.assertEqual(self.report["status"], "ALL_PASSED")
        self.assertEqual(v["top_seated_mm3"], 0.0)
        self.assertEqual(v["top_lateral_0p10_mm3"], 0.0)
        self.assertGreater(v["rim_bearing_mm2"], 1000.0)
        self.assertEqual(v["skirt_lip_contact_mm3"], 0.0)
        self.assertEqual(v["plate_interf_mm3"], 0.0)
        self.assertEqual(v["caps_interf_mm3"], 0.0)
        self.assertGreater(v["caps_bearing_mm3"], 1.0)
        self.assertEqual(v["catch_interf_mm3"], 0.0)
        self.assertGreater(v["catch_bearing_mm3"], 1.0)
        self.assertEqual(v["pcb_interf_mm3"], 0.0)
        self.assertEqual(v["usb_plug_interf_mm3"], 0.0)

    def test_zero_hole_stealth_underside_and_watertight_single_shells(self) -> None:
        self.assertEqual(self.report["underside_z0p24_holes_count"], 4)
        for pname in ("core", "cheek-left", "cheek-right"):
            st = self.report["parts"][pname]
            self.assertTrue(st["watertight"], pname)
            self.assertEqual(st["components"], 1, pname)
            self.assertGreater(st["bed_contact_mm2"], 2000.0, pname)

    def test_all_steel_bars_clamps_and_tie_bolts_clear_shell_pcb_usb_bumpons(self) -> None:
        expected_hw = {
            "front-bar-272x8x4",
            "mgn9-250",
            "rear-bar-270x25x5",
            "clamp-bolts-and-washers",
            "clamp-din562-nuts",
            "seam-tie-bolts-m3",
            "seam-din562-m3-nuts",
        }
        self.assertEqual(set(self.report["hardware_checks"]), expected_hw)
        for hname, chk in self.report["hardware_checks"].items():
            for metric, val in chk.items():
                self.assertEqual(val, 0.0, f"{hname}.{metric} = {val}")

        for cname, eng in self.report["clamp_engagement"].items():
            self.assertGreaterEqual(eng["washer_bar_bite_mm"], 0.75, cname)
            self.assertEqual(eng["din562_slide_path_hit_mm3"], 0.0, cname)

        for key, hit in self.report["tie_bolt_insertion_paths"].items():
            self.assertEqual(hit, 0.0, key)

    def test_single_plate_x2d_safe_envelope(self) -> None:
        b = self.report["single_plate_x2d_bounds"]
        self.assertGreaterEqual(b["x_mm"][0], 25.0)
        self.assertLessEqual(b["x_mm"][1], 246.0)
        self.assertGreaterEqual(b["y_mm"][0], 8.0)
        self.assertLessEqual(b["y_mm"][1], 249.0)

    def test_published_3mf_package_matches_live_build_and_manifest(self) -> None:
        manifest_path = PUBLISHED_DIR / "manifest.json"
        self.assertTrue(manifest_path.exists(), f"Missing {manifest_path}")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["verification_status"], "ALL_PASSED")

        expected_total_vol = sum(float(mf.volume()) for mf in self.built.parts.values())
        for fname, info in manifest["files"].items():
            fpath = PUBLISHED_DIR / fname
            self.assertTrue(fpath.exists(), fname)
            self.assertEqual(_sha256(fpath), info["sha256"], fname)
            loaded = trimesh.load(fpath, force="scene")
            geoms = loaded.dump(concatenate=False) if isinstance(loaded, trimesh.Scene) else [loaded]
            self.assertTrue(all(g.is_watertight for g in geoms), fname)
            vol = sum(float(g.volume) for g in geoms)
            role = info["role"]
            if role == "1plate":
                self.assertAlmostEqual(vol, expected_total_vol, delta=0.5)
            else:
                self.assertAlmostEqual(vol, float(self.built.parts[role].volume()), delta=0.5)


if __name__ == "__main__":
    unittest.main()
