"""HIP GPU renders of uncut bottom case, holes and nominal hardware envelope."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import time
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

OUT=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--preview',action='store_true');args=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
data=json.loads((OUT/'geometry.json').read_text())
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene;scene.render.engine='CYCLES'
prefs=bpy.context.preferences.addons['cycles'].preferences;prefs.compute_device_type='HIP';prefs.refresh_devices()
for d in prefs.devices:d.use=d.type=='HIP'
devices=[{'name':d.name,'type':d.type,'use':d.use} for d in prefs.devices]
assert any(d['use'] and d['type']=='HIP' for d in devices),devices
scene.cycles.device='GPU';scene.cycles.samples=24 if args.preview else 128
scene.cycles.adaptive_threshold=.035 if args.preview else .012
scene.cycles.use_denoising=True;scene.cycles.denoiser='OPENIMAGEDENOISE';scene.cycles.max_bounces=6
scene.render.resolution_percentage=100;scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB'
scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast'
scene.world.use_nodes=True;bg=scene.world.node_tree.nodes['Background'];bg.inputs['Color'].default_value=(.82,.88,1,1);bg.inputs['Strength'].default_value=.30
scene.view_settings.exposure=-.30

def mat(name,color,rough=.45,metal=0):
    m=bpy.data.materials.new(name);m.use_nodes=True;n=m.node_tree.nodes['Principled BSDF'];n.inputs['Base Color'].default_value=(*color,1);n.inputs['Roughness'].default_value=rough;n.inputs['Metallic'].default_value=metal;return m
mats={'bottom-left':mat('Blue left shell',(.055,.25,.48)),
      'bottom-right':mat('Neutral right shell',(.50,.55,.60)),
      'brass':mat('CANOT nominal sleeve',(.65,.37,.08),.27,.8),
      'axis':mat('Centred screw axis green',(.015,.50,.22)),
      'reference':mat('Catch reference blue',(.02,.18,.7)),
      'edge':mat('Outer edge amber',(.95,.43,.025)),
      'hardware':mat('Nominal hardware envelope',(.13,.16,.21),.35,.5),
      'floor':mat('Studio',(.64,.66,.69),.8)}
def point(x,y,z):return Vector((x*.001,-y*.001,-z*.001))
def mesh_object(name,vertices,faces,material):
    mesh=bpy.data.meshes.new(name);mesh.from_pydata([point(*v) for v in vertices],[],faces);mesh.update()
    o=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(o);o.data.materials.append(material);return o
for part in json.loads((OUT/'shell-meshes.json').read_text()):mesh_object(part['name'],part['vertices'],part['faces'],mats[part['name']])

def tube(name,coords,material,radius=.06):
    c=bpy.data.curves.new(name,'CURVE');c.dimensions='3D';c.bevel_depth=radius*.001;c.bevel_resolution=2
    s=c.splines.new('POLY');s.points.add(len(coords)-1)
    for p,v in zip(s.points,coords):p.co=(*point(*v),1)
    o=bpy.data.objects.new(name,c);bpy.context.collection.objects.link(o);o.data.materials.append(material);return o
def sleeve(name,x,y,seat):
    n=72;verts=[]
    for z,r in [(seat-.02,1.75),(seat-.02,1.0),(seat+3,1.0),(seat+3,1.75)]:
        for i in range(n):a=2*math.pi*i/n;verts.append([x+r*math.cos(a),y+r*math.sin(a),z])
    faces=[]
    for b in range(4):
        for i in range(n):j=(i+1)%n;q=(b+1)%4;faces.append([b*n+i,q*n+i,q*n+j,b*n+j])
    return mesh_object(name,verts,faces,mats['brass'])

axes=[];guides=[];envelopes=[];seat=data['z_p']['catch_floor']
for s in data['sites']:
    cx,cy=s['body_reference_xy'];hy=s['pilots'][0]['world'][1];oy=s['outer_y'];tag=s['name']
    for i,h in enumerate(s['pilots'],1):
        x,y=h['world'];sleeve(f'Insert_{tag}_{i}',x,y,seat)
        axes.append(tube(f'Axis_{tag}_{i}',[(x,y,seat+.5),(x,y,seat-9)],mats['axis'],.075))
    # Draw inspection reference lines just above the mounting seat, not changed geometry.
    guides.append(tube(f'Row_{tag}',[(cx-17,hy,seat-.08),(cx+17,hy,seat-.08)],mats['axis'],.045))
    if abs(hy-cy)>1e-6:
        guides.append(tube(f'Ref_{tag}',[(cx-17,cy,seat-.08),(cx+17,cy,seat-.08)],mats['reference'],.045))
    guides.append(tube(f'Outside_{tag}',[(cx-18,oy,seat-.08),(cx+18,oy,seat-.08)],mats['edge'],.065))
    # Only a wire envelope: no invented screw-hole location or cast details.
    for z in [seat,seat-7.7]:
        coords=[(cx-15.9,cy-3.35,z),(cx+15.9,cy-3.35,z),(cx+15.9,cy+3.35,z),(cx-15.9,cy+3.35,z),(cx-15.9,cy-3.35,z)]
        envelopes.append(tube(f'Envelope_{tag}_{z}',coords,mats['hardware'],.065))
    for dx in [-15.9,15.9]:
        for dy in [-3.35,3.35]:envelopes.append(tube(f'Envelope_v_{tag}_{dx}_{dy}',[(cx+dx,cy+dy,seat),(cx+dx,cy+dy,seat-7.7)],mats['hardware'],.065))

bpy.ops.mesh.primitive_plane_add(size=200,location=(0,-.14,-.045));bpy.context.object.data.materials.append(mats['floor'])
bpy.ops.object.camera_add();camera=bpy.context.object;camera.data.type='ORTHO';camera.data.clip_start=.001;scene.camera=camera
focus=point(0,139,15)
for name,loc,energy,size in [('Key',(-.18,.05,.34),1.9,.30),('Fill',(.26,-.08,.25),.8,.25),('Rim',(-.10,-.38,.22),1.3,.20)]:
    bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.name=name;o.data.energy=energy;o.data.shape='DISK';o.data.size=size;o.rotation_euler=(focus-o.location).to_track_quat('-Z','Y').to_euler()

bl=next(s for s in data['sites'] if s['name']=='BL');cx,cy=bl['body_reference_xy']
views=[
 {'name':'overview','focus':[0,139,15],'offset':[70,150,270],'scale':360,'size':[2400,1650],'hardware':False,'axes':True},
 {'name':'detail','focus':[cx,cy+1,14],'offset':[8,32,70],'scale':55,'size':[2000,1450],'hardware':False,'axes':True},
 {'name':'plan','focus':[cx,cy+1.5,15.3],'offset':[0,0,100],'scale':45,'size':[2200,1400],'hardware':False,'axes':False},
 {'name':'envelope','focus':[cx,cy+1,14],'offset':[8,32,70],'scale':55,'size':[2000,1450],'hardware':True,'axes':True},
]
receipts=[]
for v in views:
    if v['name']=='envelope':continue
    if args.preview and v['name'] not in ['overview','plan']:continue
    f=point(*v['focus']);camera.location=f+Vector(tuple(a*.001 for a in v['offset']));camera.rotation_euler=(f-camera.location).to_track_quat('-Z','Y').to_euler();camera.data.ortho_scale=v['scale']*.001
    if v['name']=='plan':camera.rotation_euler.z=math.pi
    for o in envelopes:o.hide_render=not v['hardware']
    for o in axes:o.hide_render=not v['axes']
    scene.render.resolution_x=v['size'][0]//2 if args.preview else v['size'][0]
    scene.render.resolution_y=v['size'][1]//2 if args.preview else v['size'][1]
    bpy.context.view_layer.update()
    def project(x,y,z):
        q=world_to_camera_view(scene,camera,point(x,y,z));return [round(q.x*scene.render.resolution_x,3),round((1-q.y)*scene.render.resolution_y,3)]
    projection={'size':[scene.render.resolution_x,scene.render.resolution_y],'sites':{}}
    for s in data['sites']:
        bx,by=s['body_reference_xy'];hy=s['pilots'][0]['world'][1]
        projection['sites'][s['name']]={'center':project(bx,by,seat),
          'screws':[project(*h['world'],seat) for h in s['pilots']],
          'body_centerline':[project(bx-17,by,seat-.08),project(bx+17,by,seat-.08)],
          'screw_centerline':[project(bx-17,hy,seat-.08),project(bx+17,hy,seat-.08)],
          'outer_line':[project(bx-18,s['outer_y'],seat-.08),project(bx+18,s['outer_y'],seat-.08)],
          'dimension_edge':[project(bx+7,hy,seat),project(bx+7,s['outer_y'],seat)],
          'dimension_offset':[project(bx-7,by,seat),project(bx-7,hy,seat)],
          'pocket_corners':[project(bx+dx,by+dy,seat) for dx in [-19,19] for dy in [-5,6]]}
    suffix='-preview' if args.preview else '';filename=v['name']+suffix+'.png'
    (OUT/(v['name']+suffix+'-projection.json')).write_text(json.dumps(projection,indent=2))
    scene.render.filepath=str(OUT/filename);start=time.time();print('START',filename,devices,flush=True);bpy.ops.render.render(write_still=True)
    receipts.append({'image':filename,'seconds':round(time.time()-start,2),'sha256':hashlib.sha256((OUT/filename).read_bytes()).hexdigest()})
if not args.preview:bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'bottom-catch-screws.blend'))
(OUT/('preview-receipt.json' if args.preview else 'render-receipt.json')).write_text(json.dumps({'devices':devices,'backend':'HIP','device':'GPU','blender':bpy.app.version_string,'samples':scene.cycles.samples,'renders':receipts,'input_hashes':{n:hashlib.sha256((OUT/n).read_bytes()).hexdigest() for n in ['render.py','shell-meshes.json','geometry.json']}},indent=2))
print('COMPLETE',json.dumps(receipts),flush=True)
