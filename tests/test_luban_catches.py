"""Public generator contract: the LUBAN catch option changes only the four catch sites."""
import unittest

import manifold3d as md

import build_bottomcase_draft as bottom
import build_topcase_draft as top
import rule60_spec as spec


def solid(m):
    return [p for p in m.decompose() if p.volume() > 1e-3]


class LubanCatchOptionTest(unittest.TestCase):
    def test_strike_seats_open_into_the_keycap_opening(self):
        # Physical coupon failure: an inner 1.3 mm lip blocked the strike.
        # Probe an 18 mm strike's path from its seat into the case interior,
        # independently of the pocket outline used by the generator.
        for inserts in (False, True):
            halves = top.build_halves("6095-trimode", luban_catches=True, inserts=inserts)
            case = halves[0] + halves[1]
            for name, sx, sy in top.strike_centers_p(luban=True):
                with self.subTest(inserts=inserts, site=name):
                    x, y = top.pw(sx, sy)
                    inward_y = top.pw(sx, 101.60 if name.startswith("B") else 6.25)[1]
                    y0, y1 = sorted((y, inward_y))
                    insertion_path = md.Manifold.cube([18.6, y1 - y0, 1.28]).translate(
                        [x - 9.3, y0, 5.01])
                    self.assertLess((case ^ insertion_path).volume(), 0.001,
                                    "Inner ledge blocks the strike above its 5.00 mm seat")
                    # The metal still rests on a solid floor, including beside both screws.
                    for dx in (-8.0, 8.0):
                        seat = md.Manifold.cube([0.4, 6.0, 0.4]).translate([x + dx - 0.2, y - 3.0, 4.59])
                        self.assertLess((seat - case).volume(), 0.001)

    def test_changes_stay_inside_the_catch_sites(self):
        board = spec.default_board()
        sites = md.Manifold()
        for _, sx, sy in top.strike_centers_p():
            x, y = top.pw(sx, sy)
            sites += md.Manifold.cube([40.0, 18.0, 21.0]).translate([x - 20.0, y - 9.0, 0.0])
        stock = [*top.build_halves(board), bottom.build(board)[0]]
        luban = [*top.build_halves(board, luban_catches=True), bottom.build(board, luban_catches=True)[0]]
        for before, after in zip(stock, luban):
            changes = solid(before - after) + solid(after - before)
            self.assertTrue(changes)
            for piece in changes:
                self.assertLess((piece - sites).volume(), 1e-3)

    def test_defaults_to_self_tapping_and_combines_with_inserts(self):
        board = spec.default_board()
        top_self = top.build_halves(board, luban_catches=True)
        top_ins = top.build_halves(board, luban_catches=True, inserts=True)
        bot_self, rep_self = bottom.build(board, luban_catches=True)
        bot_ins, rep_ins = bottom.build(board, luban_catches=True, inserts=True)
        self.assertFalse(rep_self["inserts"])
        self.assertTrue(rep_ins["inserts"])
        self.assertEqual(rep_self["luban32"]["bore_d"], bottom.PILOT_D)
        self.assertEqual(rep_ins["luban32"]["bore_d"], top.CANOT_INSERT["hole_d"])
        for s_half, i_half in zip(top_self, top_ins):
            self.assertGreater(s_half.volume() - i_half.volume(), 25.0)
        self.assertGreater(bot_self.volume() - bot_ins.volume(), 30.0)

    def test_dedicated_rounded_pocket_removes_stock_mushroom_lobes(self):
        # Verify all 4 LUBAN32 pockets have the clean 23.6 mm width without stock CNC mushroom lobes (X +/- 13.5..14.8).
        halves = top.build_halves("6095-trimode", luban_catches=True, inserts=True)
        case = halves[0] + halves[1]
        for name, sx, sy in top.strike_centers_p(luban=True):
            wx, wy = top.pw(sx, sy)
            skirt_sign = 1.0 if name.startswith("B") else -1.0
            # Inside pocket at X +/- 11.0 (barrel clearance): must be empty above Z_p = 5.00
            for dx in (-11.0, 11.0):
                clear_probe = md.Manifold.cube([0.4, 2.0, 3.0]).translate([wx + dx - 0.2, wy - 1.0, 5.2])
                self.assertLess((case ^ clear_probe).volume(), 0.001, (name, dx))
            # Outside dedicated 23.6 mm pocket at X +/- 13.5 near skirt wall (where stock mushroom lobes lived): solid!
            y_lobe = wy + skirt_sign * (top.LUBAN_POCKET_HALF_W - 1.2)
            for dx in (-13.5, 13.5):
                wall_probe = md.Manifold.cube([0.6, 0.8, 3.0]).translate([wx + dx - 0.3, y_lobe - 0.4, 6.2])
                self.assertLess((wall_probe - case).volume(), 0.001, (name, dx))

    def test_back_dovetail_and_half_lap_lock_x_and_preserve_bl(self):
        left, right = top.build_halves("6095-trimode", luban_catches=True, inserts=True)
        back_box = md.Manifold.cube([40.0, 30.0, 25.0]).translate([15.0, 180.0, -1.0])
        pull = float((left.translate([-1.0, 0.0, 0.0]) ^ right ^ back_box).volume())
        self.assertGreater(pull, 5.0, "Back-seam hook dovetail must mechanically resist X separation")
        # Both BL inserts lie wholly in RightHalf.
        _, bl_sx, bl_sy = next(s for s in top.strike_centers_p(luban=True) if s[0] == "BL")
        bl_x, bl_y = top.pw(bl_sx, bl_sy)
        for dx in (-5.5, 5.5):
            ring = (md.Manifold.cylinder(2.0, 2.5, circular_segments=48)
                    - md.Manifold.cylinder(2.2, 1.7, circular_segments=48)).translate([bl_x + dx, bl_y, 2.5])
            self.assertLess((ring - right).volume(), 0.001, dx)
            self.assertLess((ring ^ left).volume(), 0.001, dx)

    def test_rejects_other_catch_options(self):
        with self.assertRaises(ValueError):
            top.build_halves(spec.default_board(), luban_catches=True, catch_inserts=True)
        with self.assertRaises(ValueError):
            bottom.build(spec.default_board(), luban_catches=True, catch_inserts=True)


if __name__ == '__main__':
    unittest.main()
