"""Projection, collision, court pantomime and the two connecting effects on the song clock."""
from math import sin,cos,pi,radians
import random
import numpy as np
import bpy
from mathutils import Vector
from 展映战阵器物 import Stage
from 展映战阵素材 import extract,OUT
import 游戏骨架 as rigs
import 展映战阵
import 展映王座

def crows(stage):
    old=rigs.D;rigs.D=OUT
    try:
        sk,names,parents,local,hz=rigs.decode('bird_cycle')
        worlds=rigs.B@rigs.world(local,parents)@rigs.B.T
        mats=worlds@np.linalg.inv(rigs.bind(sk))
    finally:rigs.D=old
    with stage.source('crow_flying') as d:
        vv=d['v'];ff=d['t'];bi=d['bone_indices'];weights=d['bone_weights']
    # The RMV2 stores quantised weights whose sum can be below unity.
    # Normalise exactly as Blender's armature modifier does for these vertices.
    weight_sum=weights.sum(axis=1,keepdims=True)
    assert weight_sum.min()>.49 and len(np.unique(bi[weights>0]))>=6,'鸟翼缺少蒙皮'
    weights=weights/weight_sum
    vv=np.column_stack((vv,np.ones(len(vv))))
    deform=np.zeros((len(mats),len(vv),3))
    for k in range(4):
        deform+=weights[None,:,k,None]*np.einsum('fvij,vj->fvi',mats[:,bi[:,k],:3,:],vv)
    # Find the native wing beat closing nearest to its initial position.
    period=min(range(9,43),key=lambda t:np.mean((deform[t]-deform[0])**2))
    views=[];rng=random.Random(554)
    for phase in range(5):
        proto=stage.mesh('渡鸦 · 原包蒙皮 '+str(phase),deform[0].tolist(),ff.tolist())
        proto.shape_key_add(name='原生飞姿')
        keys=[]
        for sample in range(period):
            key=proto.shape_key_add(name='扑翼 '+str(sample+1))
            key.data.foreach_set('co',deform[sample].astype('f').ravel());keys.append(key)
        fps=stage.scene.render.fps/stage.scene.render.fps_base
        for k,key in enumerate(keys):
            f0=stage.f(38)+round((k-phase)*fps/hz)
            for j in range(-1,15):
                f=f0+j*period*fps/hz
                for tick,weight in ((f-fps/hz,0),(f,1),(f+fps/hz,0)):
                    key.value=weight;key.keyframe_insert(data_path='value',frame=tick)
        mesh=proto.data;mesh.use_fake_user=True;bpy.data.objects.remove(proto,do_unlink=True);views.append(mesh)
    for j in range(20):
        mob=stage.obj('渡鸦 · 翻翼 '+str(j+1),views[j%5]);distance=rng.uniform(-5.75,-3.64)
        near=j<17;start=39.05+.066*j if near else 43.34+(j-17)*1.21
        span=rng.uniform(1.07,1.42) if near else 3.3
        scale=rng.uniform(.145,.24) if near else .13
        mob.scale=(scale,)*3
        h=rng.uniform(1.63,2.34) if near else 2.84+rng.uniform(-.14,.14)
        x0=-4.72 if near or j%2 else 4.65;sign=1 if x0<0 else -1
        stage.mark(mob,'location',[(start,(x0,distance,h-.19)),(start+.37*span,(x0*.29,distance+.10,h+.10)),
              (start+.69*span,(-x0*.29,distance+.19,h+.20)),(start+span,(-x0,distance+.32,h+.04))])
        stage.mark(mob,'rotation_euler',[(start,(radians(4),radians(-14),radians(70*sign))),
                    (start+.43*span,(radians(-7),radians(18),radians(93*sign))),
                    (start+span,(radians(2),radians(-6),radians(77*sign)))])
        stage.show(mob,start,start+span);mob['来源动作']='fauna_bird / bird_cycle'

def plume_material(stage):
    mat=bpy.data.materials.new('战烟转炉烟 · 非均匀体密度');mat.use_nodes=True
    nodes=mat.node_tree.nodes;nodes.clear();link=mat.node_tree.links.new
    out=nodes.new('ShaderNodeOutputMaterial');v=nodes.new('ShaderNodeVolumePrincipled')
    v.inputs['Color'].default_value=(.21,.195,.18,1);v.inputs['Anisotropy'].default_value=.18
    co=nodes.new('ShaderNodeTexCoord');noise=nodes.new('ShaderNodeTexNoise');noise.noise_dimensions='4D'
    noise.inputs['Scale'].default_value=3.1;noise.inputs['Detail'].default_value=3.2
    noise.inputs['Roughness'].default_value=.68;link(co.outputs['Generated'],noise.inputs['Vector'])
    for f,w in [(1,0),(1596,7.2)]:
        noise.inputs['W'].default_value=w;noise.inputs['W'].keyframe_insert(data_path='default_value',frame=f)
    radial=nodes.new('ShaderNodeVectorMath');radial.operation='DISTANCE';radial.inputs[1].default_value=(.5,.5,.5)
    link(co.outputs['Generated'],radial.inputs[0])
    ramp=nodes.new('ShaderNodeMapRange');ramp.clamp=True;ramp.interpolation_type='SMOOTHERSTEP'
    ramp.inputs['From Min'].default_value=.12;ramp.inputs['From Max'].default_value=.49
    ramp.inputs['To Min'].default_value=1;ramp.inputs['To Max'].default_value=0;link(radial.outputs['Value'],ramp.inputs['Value'])
    dens=nodes.new('ShaderNodeMapRange');dens.clamp=True;dens.interpolation_type='SMOOTHERSTEP'
    dens.inputs['From Min'].default_value=.26;dens.inputs['From Max'].default_value=.75
    dens.inputs['To Min'].default_value=.004
    for sec,amount in ((49.08,1.9),(49.88,2.8),(50.08,2.6),(50.54,.52),(50.94,.16),(58.1,.16)):
        dens.inputs['To Max'].default_value=amount
        dens.inputs['To Max'].keyframe_insert(data_path='default_value',frame=stage.f(sec))
    link(noise.outputs['Fac'],dens.inputs['Value'])
    multiply=nodes.new('ShaderNodeMath');multiply.operation='MULTIPLY';link(ramp.outputs[0],multiply.inputs[0])
    link(dens.outputs[0],multiply.inputs[1]);link(multiply.outputs[0],v.inputs['Density']);link(v.outputs['Volume'],out.inputs['Volume'])
    return mat

def smoke(stage):
    rng=random.Random(761);material=plume_material(stage)
    verts=[(x,y,z) for z in (-1,1) for y in (-1,1) for x in (-1,1)]
    faces=[(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)]
    mesh=bpy.data.meshes.new('体积边界');mesh.from_pydata(verts,[],faces);mesh.materials.append(material)
    for i in range(11):
        o=stage.obj('硝烟与熏香 · 连续涡团 '+str(i+1),mesh)
        for ray in ('camera','diffuse','glossy','transmission','volume_scatter','shadow'):
            setattr(o,'visible_'+ray,True)
        receivers=stage.light.light_linking.receiver_collection
        if receivers and o.name not in receivers.objects:receivers.objects.link(o)
        h=i/10;phase=rng.uniform(0,6.28);x=-3.5+6.4*h
        centre=(x,-3.0+rng.uniform(-.55,.45),1.1+1.24*sin(i*.92)**2)
        land=49.10+.052*i
        sx=rng.uniform(.9,1.5);sz=rng.uniform(.94,1.52)
        stage.mark(o,'scale',[(land,(.012,)*3),(49.83+.02*h,(sx,.70,sz)),(50.08,(sx,.75,sz)),
            (50.52,(.38,.22,.63)),(51.04,(.071+h*.059,.055+h*.045,.25+h*.14)),
            (57.8,(.076+h*.046,.047+h*.056,.24)),(59.,(.018,.018,.03))])
        route=[(land,(x-1.0,centre[1],.2+h*.30)),(49.92,centre),
               (50.39,(1.28+(x-1.28)*.29,-1.72,.92+1.55*h))]
        for sec in np.arange(50.96,59.6,.39):
            shift=float(np.clip((sec-58.2)/1.35,0,1));shift=shift*shift*(3-2*shift)
            route.append((float(sec),(1.28-7.5*shift+.09*h*sin(sec*2.8+phase),-1.60+.06*h*cos(sec*3+phase),1.51+1.02*h+.045*sin(sec*2+phase))))
        stage.mark(o,'location',route);stage.show(o,land,59.54)
    ember=bpy.data.materials.new('炭星 · 微弱自光');ember.use_nodes=True
    bs=ember.node_tree.nodes['Principled BSDF'];bs.inputs['Emission Color'].default_value=(1,.13,.018,1)
    bs.inputs['Emission Strength'].default_value=2.0
    m=bpy.data.meshes.new('有厚度的灰烬');m.from_pydata([(-.7,0,0),(.7,0,0),(0,.5,0),(0,0,1.4)],
            [],[(0,1,2),(0,3,1),(1,3,2),(2,3,0)]);m.materials.append(ember)
    for j in range(64):
        o=stage.obj('战火余烬 '+str(j+1),m);o.visible_camera=True;o.visible_shadow=False
        f=rng.uniform(40.9,49.1);d=rng.uniform(.53,1.65);x=rng.uniform(-3.3,3.1);y=rng.uniform(-4.8,-.6)
        z=rng.uniform(.10,1.12);size=rng.uniform(.003,.014);o.scale=(size,)*3
        stage.mark(o,'location',[(f,(x,y,z)),(f+d*.53,(x+.14,y+.02,z+.42)),(f+d,(x+.37,y+.10,z+.74))])
        stage.show(o,f,f+d)

def build(shot,key):
    extract();stage=Stage(shot,key)
    bpy.context.window.scene=shot
    print('EXHIBITION_BATTLE_BEGIN',flush=True)
    展映战阵.build(stage)
    print('EXHIBITION_COURT_BEGIN',flush=True)
    展映王座.theatre(stage);crows(stage);smoke(stage)
    shot['展映6/7']='实体碰撞枪阵/原包鸟/双冠与王座';shot.frame_set(1);shot.view_layers[0].update()
    print('EXHIBITION_BATTLE_COURT_OK',len(stage.coll.objects),flush=True)
    return stage.coll
