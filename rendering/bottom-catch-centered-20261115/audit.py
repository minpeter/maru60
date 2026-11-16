"""Compare verified exports to the archived pre-fix pair; archive corrected manufacturing files."""
from pathlib import Path
import hashlib
import json
import shutil
import sys
import zipfile

import manifold3d as md
import trimesh

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path.insert(0, str(ROOT))
from maru60.frames import pw
from maru60.mesh_io import to_manifold
from maru60.provenance import require_verified

TOP = ROOT / 'build/6095-trimode/canot-inserts/topcase'
BOT = TOP.parent / 'no-battery-bay/bottomcase'
require_verified(TOP)
require_verified(BOT, (TOP,))
for name, digest in json.loads((OUT / 'before-sha256.json').read_text()).items():
    assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
old = json.loads((OUT / 'before/bottomcase/draft-report.json').read_text())
new = json.loads((BOT / 'draft-report.json').read_text())
assert old['z_p'] == new['z_p']
assert old['plate_frame'] == new['plate_frame']
assert old['split'] == new['split']
assert new['catch_mount_revision'] == '20261115-stock-centered'
seat = new['z_p']['catch_floor']

def mesh(path):
    return to_manifold(trimesh.load_mesh(path))

allowed = md.Manifold()
sites = []
for a, b in zip(old['catches'], new['catches']):
    assert a['name'] == b['name'] and a['strike_p'] == b['strike_p'] and a['notch_p'] == b['notch_p']
    sx, sy = b['strike_p']
    for p, q in zip(a['pilots'], b['pilots']):
        assert p['depth'] == q['depth'] and p['diameter'] == q['diameter']
        assert abs(p['world'][0] - q['world'][0]) < 1e-6
        assert abs(q['world'][1] - p['world'][1] + b['skirt'] * 1.575) < 1e-6
        for pilot in (p, q):
            allowed += md.Manifold.cylinder(pilot['depth'] + 0.02, pilot['diameter'] / 2 + 0.01,
                                            circular_segments=96).translate([*pilot['world'], seat - 0.01])
    assert all(abs(y - sy) < 1e-6 for x, y in b['screws_p'])
    assert abs(b['screws_p'][1][0] - b['screws_p'][0][0] - 25.5) < 1e-6
    edge = abs(new['plate_frame']['rim'][3 if b['skirt'] > 0 else 1] - sy)
    sites.append({'name': b['name'], 'row_offset_mm': 0.0, 'move_inward_mm': 1.575,
                  'center_to_outer_face_mm': round(edge, 3),
                  'bore_edge_to_outer_face_mm': round(edge - 1.6, 3),
                  'insert_od_edge_to_outer_face_mm': round(edge - 1.75, 3)})

parts = []
old_solid, new_solid = md.Manifold(), md.Manifold()
for name in ('bottom-left', 'bottom-right'):
    a = mesh(OUT / 'before/bottomcase' / f'{name}-world.stl')
    b = mesh(BOT / f'{name}-world.stl')
    added, removed = b - a, a - b
    outside = (added - allowed).volume() + (removed - allowed).volume()
    assert outside < 0.001, (name, outside)
    assert added.volume() > 10 and removed.volume() > 10
    parts.append({'part': name, 'added_mm3': added.volume(), 'removed_mm3': removed.volume(),
                  'changes_outside_old_and_new_bores_mm3': outside})
    old_solid += a
    new_solid += b
upper = []
for name in ('left-half', 'right-half'):
    a = mesh(OUT / 'before/topcase' / f'{name}-print.stl')
    b = mesh(TOP / f'{name}-print.stl')
    difference = (a - b).volume() + (b - a).volume()
    assert difference < 0.001, (name, difference)
    upper.append({'part': name, 'difference_mm3': difference})

# Negative control: the new independent mesh probes must reject the pre-fix holes even if a report says centred.
probes = []
for c in new['catches']:
    sx, sy = c['strike_p']
    for dx in (-12.75, 12.75):
        x, y = pw(sx + dx, sy)
        probe = md.Manifold.cylinder(3.51, 1.57, circular_segments=96).translate([x, y, seat + 0.02])
        blocked_before, blocked_after = (probe ^ old_solid).volume(), (probe ^ new_solid).volume()
        assert blocked_before > 5 and blocked_after < 0.001, (c['name'], blocked_before, blocked_after)
        probes.append({'site': c['name'], 'blocked_before_mm3': blocked_before, 'blocked_after_mm3': blocked_after})

for label, source in (('topcase', TOP), ('bottomcase', BOT)):
    dest = OUT / 'after' / label
    dest.mkdir(parents=True, exist_ok=True)
    for p in source.iterdir():
        if p.is_file() and p.suffix in ('.stl', '.3mf', '.json', '.log'):
            shutil.copy2(p, dest / p.name)
for name in ('build_topcase_draft.py', 'build_bottomcase_draft.py', 'verify_topcase.py',
             'verify_bottomcase.py', 'spec/rule60-v3.json', 'tests/test_stock_catch_alignment.py'):
    target = OUT / 'after/source' / name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / name, target)

print_dir = OUT / 'print'
print_dir.mkdir(exist_ok=True)
for side in ('left', 'right', 'fit-coupon'):
    shutil.copy2(BOT / f'maru60-hhkb-bottomcase-{side}.3mf',
                 print_dir / f'maru60-bottom-centered-6095-stock-inserts-{side}.3mf')
(print_dir / 'README.txt').write_text('''하판 볼캐치 나사 중앙 정렬 수정 — 2026-11-15
6095 tri-mode / 정품 Rule 60 V3 볼캐치 / CANOT M2 OD3.5 L3 / 배터리 홈 없음
나사 8개를 각 볼캐치·걸쇠 중심선으로 1.575 mm 안쪽 이동. 간격 25.50 mm 유지.
가스켓 홈 전체 높이 4.80 mm, 볼캐치 받침 깊이 5.61 mm 유지.
left/right는 출력 방향으로 배치된 하판 좌우 파일. 크기 100% 유지.
USB 브리지 지붕은 서포트가 필요한 기존 형상. 재료·프린터 프로필은 슬라이서에서 선택.
fit-coupon은 전체 하판이 아닌 선택적 부분 형상 확인용 파일.
상판은 기존 v7.16과 동일한 형상이며 이번 변경으로 상판을 다시 출력할 필요는 없음.
기존 하판 파일과 구분하여 사용. 실물 제작 회차는 아직 지정되지 않았음.
CAD 검증 통과는 실제 조립·열삽입·강도 시험을 대체하지 않음.
''')
manifest = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in print_dir.iterdir() if p.is_file() and p.name != 'manifest.json'}
(print_dir / 'manifest.json').write_text(json.dumps({'revision': '20261115-stock-centered', 'files': manifest}, indent=2) + '\n')
with zipfile.ZipFile(OUT / 'maru60-bottom-centered-6095-stock-inserts.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
    for p in sorted(print_dir.iterdir()):
        archive.write(p, p.name)
result = {'status': 'ALL_PASSED', 'confirmation': 'Owner confirms stock screw row is centred, 2026-11-15',
          'sites': sites, 'parts': parts, 'upper': upper, 'centered_bore_negative_control': probes,
          'gasket_gap_mm': 4.8, 'catch_seat_depth_mm': 5.61, 'pitch_mm': 25.5,
          'frozen_print02_unchanged': True,
          'outputs': {str(p.relative_to(OUT)): hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in [*print_dir.iterdir(), OUT / 'maru60-bottom-centered-6095-stock-inserts.zip']}}
(OUT / 'change-audit.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
