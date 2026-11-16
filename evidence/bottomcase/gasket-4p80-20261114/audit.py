"""Check the 4.80 mm revision against the pre-change main and frozen v7.15 upper.

Run after: uv run python -m maru60.pipeline --board 6095-trimode --inserts --no-battery-bay
"""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import types

import manifold3d as md
import trimesh

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]
sys.path.insert(0,str(ROOT))
import build_bottomcase_draft as current
from maru60.mesh_io import to_manifold
from maru60.provenance import require_verified

BASE='5193353d03f712453d2a996fb2d16f109dd155e8'
source=subprocess.check_output(['git','show',BASE+':build_bottomcase_draft.py'],cwd=ROOT,text=True)
before=types.ModuleType('bottomcase_before_gasket_4p80')
before.__file__=str(ROOT/'build_bottomcase_draft.py')
exec(compile(source,before.__file__,'exec'),before.__dict__)
old_body,_=before.build('6095-trimode',battery_bay=False,inserts=True)
new_body,_=current.build('6095-trimode',battery_bay=False,inserts=True)
removed=old_body-new_body
added=new_body-old_body
assert added.volume()<1e-3
# Boolean differences can retain zero-volume coincident sheets. Measure solid
# removal only, with one connected depth increment at each of the six recesses.
pieces=[part for part in removed.decompose() if part.volume()>1e-6]
assert len(pieces)==6,len(pieces)
removed=md.Manifold.batch_boolean(pieces,md.OpType.Add)
assert abs(removed.bounding_box()[2]-10.74)<1e-6
assert abs(removed.bounding_box()[5]-11.10)<1e-6
assert abs(before.CAP_SEAT_ZP-10.74)<1e-6
assert abs(current.CAP_SEAT_ZP-11.10)<1e-6
assert abs(current.CAP_SEAT_ZP-current.top.Z_GASKET-4.8)<1e-6

# Include the existing removed thin fin beside USB, which follows the recess depth.
allowed=md.Manifold()
per_recess=[]
for index,recess in enumerate(current.cap_recesses_p(),1):
    plan=current.plate_to_world(recess)
    envelope=current.prism(plan.buffer(.8),10.739,11.101)
    allowed+=envelope
    volume=(removed ^ current.prism(plan,10.739,11.101)).volume()
    assert volume>30,(index,volume)
    per_recess.append({'recess':index,'row':'front' if index<=3 else 'back',
                       'removed_mm3':round(volume,6)})
outside=(removed-allowed).volume()
assert outside<1e-3,outside

top_dir=ROOT/'build/6095-trimode/canot-inserts/topcase'
bottom_dir=top_dir.parent/'no-battery-bay/bottomcase'
require_verified(top_dir)
require_verified(bottom_dir,(top_dir,))
def upper_solid(path):
    sc=trimesh.load_scene(path)
    return md.Manifold.batch_boolean([to_manifold(mesh) for mesh in sc.dump(concatenate=False)],md.OpType.Add)
frozen=upper_solid(ROOT/'rendering/v7_15_6095_stock_inserts/geometry/halves-world.3mf')
rebuilt=upper_solid(top_dir/'halves-world.3mf')
upper_diff=(frozen-rebuilt).volume()+(rebuilt-frozen).volume()
assert upper_diff<1e-3,upper_diff

verification=json.loads((bottom_dir/'verification.json').read_text())
assert verification['status']=='ALL_PASSED'
assert verification['gasket']['seat_spacing_mm']==4.8
assert len(verification['gasket']['individual_caps'])==12
report={
    'status':'ALL_PASSED','baseline_commit':BASE,
    'baseline_source_sha256':hashlib.sha256(source.encode()).hexdigest(),
    'current_source_sha256':hashlib.sha256((ROOT/'build_bottomcase_draft.py').read_bytes()).hexdigest(),
    'board':'6095-trimode','inserts':True,'catch_hardware':'stock','battery_bay':False,
    'upper_recess_depth_mm':3.39,'lower_recess_depth_mm':1.41,'assembled_gap_mm':4.8,
    'removed_material_z_bounds_mm':[round(v,6) for v in (removed.bounding_box()[2],removed.bounding_box()[5])],
    'removed_solid_regions':len(pieces),
    'removed_mm3':round(removed.volume(),6),'added_mm3':round(added.volume(),9),
    'changes_outside_recesses_and_usb_entry_mm3':round(outside,9),
    'per_recess':per_recess,'upper_difference_from_frozen_v7_15_mm3':round(upper_diff,9),
    'generated_files':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
        for p in [bottom_dir/'maru60-hhkb-bottomcase-left.3mf',bottom_dir/'maru60-hhkb-bottomcase-right.3mf',
                  bottom_dir/'maru60-hhkb-bottomcase-fit-coupon.3mf',bottom_dir/'verification.json']},
}
(OUT/'change-audit.json').write_text(json.dumps(report,indent=2)+'\n')
(OUT/'verification.json').write_bytes((bottom_dir/'verification.json').read_bytes())
print(json.dumps(report,indent=2))
