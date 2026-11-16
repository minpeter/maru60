"""Stock mounting screws follow the owner's centred hardware, independently of pocket relief geometry."""
import unittest
from contextlib import nullcontext
from unittest.mock import patch

import manifold3d as md

import build_bottomcase_draft as bottom
import build_topcase_draft as top


class StockCatchAlignmentTest(unittest.TestCase):
    def test_relief_geometry_cannot_move_stock_mounting_axes(self):
        expected = {
            "BL": [(77.10, 105.55), (102.60, 105.55)],
            "BR": [(183.95, 105.40), (209.45, 105.40)],
            "FL": [(77.47, 2.24), (102.97, 2.24)],
            "FR": [(183.53, 2.24), (209.03, 2.24)],
        }
        for changes in ({}, {"STRIKE_POCKET_HALF_W": 4.0, "STRIKE_LOBE_R": 1.5,
                             "STRIKE_LOBE_REACH": 5.0, "STRIKE_PLATE_HALF_LEN": 11.0}):
            with patch.multiple(top, **changes) if changes else nullcontext():
                for name, sx, sy in top.strike_centers_p():
                    self.assertEqual(top.catch_screw_axes_p(sx, sy), expected[name])

    def test_real_bores_are_centred_for_pilots_and_inserts(self):
        # Probe the real solid at independently specified hardware axes, not the returned screw coordinates.
        for inserts, radius in ((False, 0.82), (True, 1.57)):
            with self.subTest(inserts=inserts):
                solid, _ = bottom.build("6095-trimode", battery_bay=False, inserts=inserts)
                for name, sx, sy in top.strike_centers_p():
                    for dx in (-12.75, 12.75):
                        x, y = top.pw(sx + dx, sy)
                        probe = md.Manifold.cylinder(3.0, radius, circular_segments=96).translate(
                            [x, y, bottom.CATCH_FLOOR_ZP + 0.02])
                        self.assertLess((solid ^ probe).volume(), 0.001, name)
                        # The outer crescent of the former hole must now be filled, not left as a slot.
                        old_y = y + (1.575 if sy > 50 else -1.575)
                        outer_y = old_y + (0.5 if sy > 50 else -0.5)
                        witness = md.Manifold.cylinder(1.0, 0.15, circular_segments=32).translate(
                            [x, outer_y, bottom.CATCH_FLOOR_ZP + 0.1])
                        self.assertLess((witness - solid).volume(), 0.001, name)


if __name__ == "__main__":
    unittest.main()
