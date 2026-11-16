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

    def test_rejects_other_catch_options(self):
        with self.assertRaises(ValueError):
            top.build_halves(spec.default_board(), luban_catches=True, catch_inserts=True)
        with self.assertRaises(ValueError):
            bottom.build(spec.default_board(), luban_catches=True, catch_inserts=True)


if __name__ == '__main__':
    unittest.main()
