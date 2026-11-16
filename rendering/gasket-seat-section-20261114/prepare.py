"""Exact local cutaway of the accepted v7.15 upper and current 6095 lower CAD.

Only intersects existing geometry with a viewing box. No design edits or
explosion offsets; both bodies remain in the assembled print coordinate frame.
"""
from pathlib import Path
import hashlib
import json
import sys

import manifold3d as md
import numpy as np
import trimesh

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path.insert(0, str(ROOT))
import build_bottomcase_draft as bottom
import build_topcase_draft as top
from maru60.mesh_io import to_trimesh

SOURCE = ROOT / 'rendering/v7_15_6095_stock_inserts/geometry/halves-world.3mf'
scene = trimesh.load_scene(SOURCE)
upper = []
for name in scene.graph.nodes_geometry:
    transform, key = scene.graph[name]
    mesh = scene.geometry[key].copy()
    mesh.apply_transform(transform)
    mf = md.Manifold(md.Mesh64(np.asarray(mesh.vertices, dtype=np.float64),
                              np.asarray(mesh.faces, dtype=np.uint64)))
    assert mf.status() == md.Error.NoError
    upper.append(mf)
upper = md.Manifold.batch_boolean(upper, md.OpType.Add)
lower, report = bottom.build('6095-trimode', battery_bay=False, inserts=True)

y_cut = top.WING_MID_Y_P[0] + top.DY_PW
clip = md.Manifold.cube([62, 7.0, 17.0]).translate([74, y_cut, 0])
parts = []
for name, body in [('Upper', upper), ('Lower', lower)]:
    cut = body ^ clip
    mesh = to_trimesh(cut)
    parts.append({'name': name, 'vertices': mesh.vertices.tolist(), 'faces': mesh.faces.tolist()})

# Verify the actual intersected exported meshes have horizontal contact faces.
for part, z in [(parts[0], top.Z_GASKET), (parts[1], bottom.CAP_SEAT_ZP)]:
    vertices = np.asarray(part['vertices'])
    faces = np.asarray(part['faces'])
    planes = np.all(np.isclose(vertices[faces, 2], z, atol=1e-5), axis=1)
    assert np.count_nonzero(planes) >= 2, (part['name'], z)
assert round(bottom.CAP_SEAT_ZP - top.Z_GASKET, 2) == 4.44
assert bottom.Z_RIM_TOP == top.Z_FLOOR

(OUT / 'section-meshes.json').write_text(json.dumps(parts))
(OUT / 'geometry-receipt.json').write_text(json.dumps({
    'upper_version': 'v7.15-centred-joint-axis',
    'upper_source': str(SOURCE.relative_to(ROOT)),
    'upper_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
    'lower_source': 'build_bottomcase_draft.build(6095-trimode, battery_bay=False, inserts=True)',
    'lower_source_sha256': hashlib.sha256((ROOT / 'build_bottomcase_draft.py').read_bytes()).hexdigest(),
    'assembly_offsets_mm': [0, 0, 0],
    'view_clip_world_mm': [[74, y_cut, 0], [136, y_cut + 7, 17]],
    'upper_seat_z': top.Z_GASKET,
    'mating_z': top.Z_FLOOR,
    'lower_seat_z': bottom.CAP_SEAT_ZP,
    'gap_mm': round(bottom.CAP_SEAT_ZP - top.Z_GASKET, 2),
    'omitted': ['plate', 'gasket caps', 'PCB', 'ball-catch hardware'],
}, indent=2))
print('Prepared exact assembled cutaway: 4.44 mm, Y cut', y_cut)
