"""Compare exact exported v7.16 halves with the frozen physical-build-02 pair."""
from pathlib import Path
import json
import sys

import manifold3d as md
import trimesh

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]
sys.path.insert(0,str(ROOT))
from maru60.mesh_io import to_manifold

def load(path):
    scene=trimesh.load_scene(path)
    parts={}
    for node in scene.graph.nodes_geometry:
        transform,key=scene.graph[node]
        mesh=scene.geometry[key].copy()
        mesh.apply_transform(transform)
        parts[node]=to_manifold(mesh)
    return parts
def delta(a,b):
    return float((a-b).volume()+(b-a).volume())
def box(x0,y0,z0,x1,y1,z1):
    return md.Manifold.cube([x1-x0,y1-y0,z1-z0]).translate([x0,y0,z0])

old=load(OUT.parent/'v7_15_6095_stock_inserts/geometry/halves-world.3mf')
new=load(OUT/'geometry/halves-world.3mf')
allowed=box(-2.901,75.499,3.999,3.101,82.801,20.011)
changes={}
lower_joints={}
for name in ('LeftHalf','RightHalf'):
    added=new[name]-old[name]
    removed=old[name]-new[name]
    outside=(added-allowed).volume()+(removed-allowed).volume()
    assert outside<1e-3,(name,outside)
    changes[name]={'added_mm3':float(added.volume()),'removed_mm3':float(removed.volume()),
                   'outside_front_joint_end_mm3':float(outside)}
    for yc in (23.5,50.0):
        region=box(-7,yc-8,-.1,7,yc+8,25)
        volume=delta(old[name]^region,new[name]^region)
        assert volume<1e-3,(name,yc,volume)
        lower_joints[f'{name}-Y{yc}']=volume

before=old['LeftHalf']+old['RightHalf']
after=new['LeftHalf']+new['RightHalf']
interfaces=box(-160,82.801,-1,160,210,35)
skin=box(-160,-1,-.1,160,200,3.999)
interface_delta=delta(before^interfaces,after^interfaces)
skin_delta=delta(before^skin,after^skin)
assert max(interface_delta,skin_delta)<1e-3,(interface_delta,skin_delta)
end=box(-2.8,82,10.2,3,82.75,19.9)
owners={}
for label,parts in [('before',old),('after',new)]:
    owners[label]={name:float((part^end).volume()/end.volume()) for name,part in parts.items()}
assert owners['before']['RightHalf']>.999
assert owners['after']['LeftHalf']>.999 and owners['after']['RightHalf']<1e-6
top=json.loads((OUT/'geometry/verification.json').read_text())
bottom=json.loads((OUT/'bottom-verification.json').read_text())
assert top['status']==bottom['status']=='ALL_PASSED'
assert bottom['gasket']['seat_spacing_mm']==4.8
report={
    'status':'ALL_PASSED','before':'v7.15-centred-joint-axis','after':'v7.16-blue-front-joint-end',
    'former_socket_end_min_thickness_mm':.9,
    'front_joint_end_world_y':82.8,'former_head_end_world_y':81.9,
    'part_changes':changes,'other_two_joints_difference_mm3':lower_joints,
    'keyboard_interface_difference_mm3':interface_delta,'visible_top_skin_difference_mm3':skin_delta,
    'end_wall_owner_fraction':owners,'lower_gasket_gap_mm':bottom['gasket']['seat_spacing_mm'],
    'top_verification':'geometry/verification.json','bottom_verification':'bottom-verification.json',
}
(OUT/'change-audit.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
