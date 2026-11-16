"""Export corrected, verified bottom shell and exact centred mounting axes for rendering."""
from pathlib import Path
import hashlib
import json
import sys
import trimesh

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
sys.path.insert(0,str(ROOT))
from maru60.provenance import require_verified
from maru60.frames import pw

SRC=ROOT/'build/6095-trimode/canot-inserts/no-battery-bay/bottomcase'
TOP=ROOT/'build/6095-trimode/canot-inserts/topcase'
require_verified(SRC,(TOP,))
report=json.loads((SRC/'draft-report.json').read_text())
parts=[];hashes={}
for name in ['bottom-left','bottom-right']:
    p=SRC/f'{name}-world.stl';m=trimesh.load_mesh(p)
    assert m.is_watertight
    parts.append({'name':name,'vertices':m.vertices.tolist(),'faces':m.faces.tolist()})
    hashes[str(p.relative_to(ROOT))]=hashlib.sha256(p.read_bytes()).hexdigest()
(OUT/'shell-meshes.json').write_text(json.dumps(parts))
rim=report['plate_frame']['rim'];sites=[]
for s in report['catches']:
    sx,sy=s['strike_p'];cx,cy=pw(sx,sy)
    outside_p=rim[3] if s['skirt']>0 else rim[1]
    _,outside_y=pw(sx,outside_p)
    hole_y=s['screws_p'][0][1]
    edge=abs(outside_p-hole_y)
    sites.append({
        'name':s['name'],'body_reference_xy':[cx,cy],
        'skirt':s['skirt'],'outer_y':outside_y,
        'pilots':s['pilots'],'center_to_outer_face_mm':round(edge,3),
        'preinsert_bore_edge_to_outer_face_mm':round(edge-1.6,3),
        'nominal_insert_od_edge_to_outer_face_mm':round(edge-1.75,3),
        'screw_row_outward_offset_mm':round(abs(hole_y-sy),3),
        'screw_pitch_mm':round(abs(s['screws_p'][1][0]-s['screws_p'][0][0]),3),
    })
data={'board':report['board'],'catches':'stock','inserts':report['inserts'],
      'z_p':report['z_p'],'sites':sites,
      'nominal_body_envelope_mm':[31.8,6.7,7.7],
      'hardware_note':'Body envelope is photo-derived. Centred stock screw row confirmed by owner, 2026-11-15; pitch remains photo-derived.',
      'revision':'20261115-stock-centered','unchanged_from_verified_exports':True,'input_sha256':hashes}
(OUT/'geometry.json').write_text(json.dumps(data,indent=2))
print(json.dumps([{'site':s['name'],'center_to_edge':s['center_to_outer_face_mm'],'bore_wall':s['preinsert_bore_edge_to_outer_face_mm'],'insert_wall':s['nominal_insert_od_edge_to_outer_face_mm']} for s in sites],indent=2))
