"""Bake a light stencil from the local Rome II coffer, torcs and diadems."""
from pathlib import Path
import sys,math,random,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from 共用 import *
import bpy,numpy as np
from mathutils import Vector
from PIL import Image
bpy.ops.wm.read_factory_settings(use_empty=True)
configure()
s=bpy.context.scene
def material(name,rgb,metal,rough):
    m=bpy.data.materials.new(name);m.diffuse_color=(*rgb,1);m.use_nodes=True
    b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*rgb,1);b.inputs['Metallic'].default_value=metal
    b.inputs['Roughness'].default_value=rough
    return m
wood=material('乌木',(.045,.020,.009),.07,.62)
gold=material('磨金',(.76,.44,.12),.85,.32)
silver=material('银',(.65,.73,.80),.9,.27)
def solid(name,mat,xyz,scale,angles):
    with np.load(LIB/(name+'.npz')) as z:v=z['v'].copy();faces=z['t']
    v[:,:2]-=(v[:,:2].max(0)+v[:,:2].min(0))/2;v[:,2]-=v[:,2].min()
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(v.tolist(),[],faces.tolist());mesh.update()
    o=bpy.data.objects.new(name,mesh);s.collection.objects.link(o);mesh.materials.append(mat)
    o.location=xyz;o.scale=scale;o.rotation_euler=tuple(math.radians(n) for n in angles)
    return o
r=random.Random(306)
for i,(x,metal) in enumerate([(-.47,gold),(.43,silver)]):
    h=.30-.07*i
    solid('crate_piece01_destruct01',wood,(x,.08,0),(1.04,.83,h/.90),(0,0,0))
    for j in range(16):
        row,col=divmod(j,4)
        solid(('briton_torc_a_gold' if not i else 'briton_torc_b_silver') if j%3 else ('circlet_gold_01' if not i else 'circlet_silver_01'),
              metal,(x+(col-1.5)*.158+r.uniform(-.03,.03),.02+(row-1.5)*.13,h+(.046 if j%3==0 else .009)),
              (1.15,1.15,1.15),(r.uniform(-19,19),r.uniform(-13,13),r.uniform(-87,87)))
def point(o,target):o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
for p,w,color,width in [((-1.8,-1.7,2.6),120,(1,.84,.62),1.6),((1.7,.4,1.9),185,(.79,.88,1),1.1)]:
    l=bpy.data.lights.new('擦光','AREA');o=bpy.data.objects.new('擦光',l);s.collection.objects.link(o)
    o.location=p;point(o,(0,0,.24));l.energy=w;l.color=color;l.size=width
cam=bpy.data.cameras.new('器物');o=bpy.data.objects.new('器物',cam);s.collection.objects.link(o)
o.location=(.32,-3.5,1.80);point(o,(0,0,.20));cam.type='ORTHO';cam.ortho_scale=2.20;s.camera=o
s.render.engine='CYCLES';s.cycles.device='GPU';s.cycles.samples=48
s.render.film_transparent=True;s.render.resolution_x=1100;s.render.resolution_y=500;s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA'
tmp=RT/'tmp'/'金银器反光.png';s.render.filepath=str(tmp);bpy.ops.render.render(write_still=True)
with Image.open(tmp) as im:im.load();assert im.size==(1100,500)
os.replace(tmp,MEDIA/'金银器反光.png')
