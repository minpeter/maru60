"""Read-only sensitivity probe of nominal catch envelopes against the upper shell.

No hardware force model, print-error estimate, or inference of photo dimensions.
The current upper has the same keyboard interfaces as the archived v7.15 upper.
"""
import sys
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import manifold3d as md
import trimesh
import build_topcase_draft as top
import build_bottomcase_draft as bottom
from maru60.mesh_io import to_manifold

OUT = Path(__file__).resolve().parent
mesh_path = ROOT / 'rendering/v7_15_6095_stock_inserts/geometry/halves-world.3mf'
scene = trimesh.load(mesh_path, force='scene')
upper = md.Manifold.batch_boolean([to_manifold(m) for m in scene.dump(concatenate=False)], md.OpType.Add)

def box(x0, y0, x1, y1, z0, z1):
    return md.Manifold.cube([x1-x0, y1-y0, z1-z0]).translate([x0,y0,z0])

rows = []
for name, xp, yp in top.strike_centers_p():
    x,y = top.pw(xp,yp)
    # Same conservative barrel envelope as verify_bottomcase, upper protruding band.
    barrel = box(x-10.6,y-3.35,x+10.6,y+3.35,7.60,9.68)
    data = {'site':name, 'nominal_overlap_mm3': round((barrel ^ upper).volume(),6)}
    for side, sign in [('toward_skirt',1 if yp>50 else -1),('toward_interior',-1 if yp>50 else 1)]:
        data[side] = {f'{v:.3f}':round((barrel.translate([0,sign*v,0]) ^ upper).volume(),6)
                      for v in [0.20,0.25,0.275,0.30,0.35,0.40]}
    rows.append(data)
result = {
    'purpose':'nominal sensitivity only; not measured print deviations',
    'upper_mesh':str(mesh_path.relative_to(ROOT)),
    'upper_sha256':hashlib.sha256(mesh_path.read_bytes()).hexdigest(),
    'catch_envelope_source':'verify_bottomcase.py, stock photo-derived dimensions',
    'catch_protruding_band_zp_mm':[7.60,9.68],
    'pocket_width_mm':7.25,'catch_width_mm':6.7,
    'centered_planar_half_gap_mm':round((7.25-6.7)/2,3),
    'housing_straight_wall_clearance_per_side_mm':round(bottom.RIM_P[0]-top.INNER_P[0],3),
    'metal_vertical_gap_nominal_mm':0.60,
    'sites': rows,
}
(OUT/'clearance-probe.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
