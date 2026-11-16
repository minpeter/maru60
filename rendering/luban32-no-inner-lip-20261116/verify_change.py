"""Compare the repair against the pre-edit generator and the actual printed coupon."""
import importlib.util
import json
from pathlib import Path
import sys

import manifold3d as md
import trimesh

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path.insert(0, str(ROOT))
import build_topcase_draft as top
from maru60.mesh_io import to_manifold

spec = importlib.util.spec_from_file_location('top_before_lip_fix', OUT / 'source-before/build_topcase_draft.py')
before = importlib.util.module_from_spec(spec)
spec.loader.exec_module(before)


def box(x0, y0, x1, y1, z0, z1):
    return md.Manifold.cube([x1-x0, y1-y0, z1-z0]).translate([x0, y0, z0])


def volume(solid):
    return max(0.0, float(solid.volume()))


def difference(a, b):
    return volume(a-b) + volume(b-a)


report = {'status': 'PASS', 'stock_difference_mm3': {}, 'luban_changes': {}, 'coupon': {},
          'physical_retest_completed': False}
allowed = md.Manifold()
for name, sx, sy in top.strike_centers_p(luban=True):
    x, y = top.pw(sx, sy)
    edge = top.pw(sx, top.OPENING_P[3]-.5 if name.startswith('B') else top.OPENING_P[1]+.5)[1]
    allowed += box(x-12.401, min(y, edge)-.001, x+12.401, max(y, edge)+.001, 4.999, 10.551)

for inserts in (False, True):
    key = 'inserts' if inserts else 'self_tapping'
    stock_old = before.build_halves('6095-trimode', inserts=inserts)
    stock_new = top.build_halves('6095-trimode', inserts=inserts)
    error = sum(difference(a, b) for a, b in zip(stock_old, stock_new))
    assert error < .001, ('stock', key, error)
    report['stock_difference_mm3'][key] = error
    old = before.build_halves('6095-trimode', inserts=inserts, luban_catches=True)
    new = top.build_halves('6095-trimode', inserts=inserts, luban_catches=True)
    removed = sum(volume(a-b) for a, b in zip(old, new))
    added = sum(volume(b-a) for a, b in zip(old, new))
    outside = sum(volume((a-b)-allowed) for a, b in zip(old, new))
    below_seat = sum(difference(a ^ box(-200, 0, 200, 220, -1, 4.999),
                                b ^ box(-200, 0, 200, 220, -1, 4.999)) for a, b in zip(old, new))
    assert added < .001 and outside < .001 and below_seat < .001
    report['luban_changes'][key] = {'removed_mm3': removed, 'added_mm3': added,
                                   'outside_pocket_openings_mm3': outside, 'below_seat_change_mm3': below_seat}

original = OUT.parent / 'luban32-fit-coupon-20261115'
for name in ('upper', 'lower'):
    a = to_manifold(trimesh.load_mesh(original / f'{name}-world.stl'))
    b = to_manifold(trimesh.load_mesh(OUT / f'{name}-world.stl'))
    removed, added = volume(a-b), volume(b-a)
    outside = volume((a-b)-allowed)
    # Binary STL coordinates have single-precision rounding.
    assert added < .002 and outside < .002
    if name == 'lower':
        assert removed < .002
    report['coupon'][name] = {'removed_mm3': removed, 'added_mm3': added, 'outside_opening_mm3': outside}

(OUT / 'change-verification.json').write_text(json.dumps(report, indent=2)+'\n')
print(json.dumps(report, indent=2))
