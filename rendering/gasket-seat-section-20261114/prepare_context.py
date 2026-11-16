"""Prepare intact assembly and one local explanatory cutaway, preserving CAD placement."""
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
from maru60.mesh_io import to_trimesh

source = ROOT / 'rendering/v7_15_6095_stock_inserts/geometry/halves-world.3mf'
scene = trimesh.load_scene(source)
parts = []
for name in scene.graph.nodes_geometry:
    matrix, key = scene.graph[name]
    mesh = scene.geometry[key].copy()
    mesh.apply_transform(matrix)
    mf = md.Manifold(md.Mesh64(np.array(mesh.vertices, dtype=np.float64),
                              np.array(mesh.faces, dtype=np.uint64)))
    assert mf.status() == md.Error.NoError
    parts.append((name, 'Upper', mf))

lower, report = bottom.build('6095-trimode', battery_bay=False, inserts=True)
left, right = bottom.split(lower)
parts += [('LowerLeft', 'Lower', left), ('LowerRight', 'Lower', right)]

# Remove one front-facing viewing channel to expose precisely the same Y plane
# as the previous local section. All other housing geometry remains intact.
cutbox = md.Manifold.cube([62, 88.57, 70]).translate([74, -1, -10])
data = []
for name, role, mf in parts:
    for mode, body in [('intact', mf), ('cutaway', mf - cutbox)]:
        mesh = to_trimesh(body)
        data.append({'name': name, 'role': role, 'mode': mode,
                     'vertices': mesh.vertices.tolist(), 'faces': mesh.faces.tolist()})
(OUT / 'context-meshes.json').write_text(json.dumps(data))
(OUT / 'context-geometry-receipt.json').write_text(json.dumps({
    'upper_source': str(source.relative_to(ROOT)),
    'upper_sha256': hashlib.sha256(source.read_bytes()).hexdigest(),
    'lower': 'current 6095-trimode, no battery bay, CANOT inserts, stock catches',
    'assembly_displacements_mm': [0, 0, 0],
    'explanatory_cut_box_mm': [[74, -1, -10], [136, 87.57, 60]],
    'focus': 'front gasket recess at X 82.88..126.98, behind wrist rest',
    'omitted_for_visibility': ['PCB', 'plate', 'gaskets', 'catch hardware', 'insert hardware'],
    'design_changes': False,
}, indent=2))
print('Prepared full assembly, intact and local cutaway:', len(data), 'meshes')
