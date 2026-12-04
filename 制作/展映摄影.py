"""Ancient projection, gallery relight and camera negative for the delivered edit."""
from math import radians,pi,sin,cos,exp
from mathutils import Vector
import bpy
from 展映场务 import collection,object_in,keyframes,retired,fcurves
from 展映共用 import master_frame,local_frame


def clock(scene,t):
    return master_frame(scene,t) if scene.name.startswith('序曲') else local_frame(scene,t)


def keyed(scene,owner,path,marks):
    keyframes(owner,path,[(clock(scene,t),v) for t,v in marks])


def point_from(position,look):
    return (Vector(look)-Vector(position)).to_track_quat('-Z','Y').to_euler()


def beam(scene,coll,name,kind):
    data=bpy.data.lights.new(name,kind)
    ob=object_in(coll,name,data)
    data.use_temperature=True
    return ob


def camera(scene):
    cam=scene.camera
    for c in list(cam.constraints):cam.constraints.remove(c)
    cam.animation_data_clear();cam.data.animation_data_clear()
    cam.rotation_mode='XYZ';cam.delta_location=(0,0,0);cam.delta_rotation_euler=(0,0,0)
    cam.data.sensor_width=36;cam.data.dof.use_dof=True
    target=object_in(scene.collection,'展映 · 对焦石面')
    cam.data.dof.focus_object=target;cam.data.dof.aperture_blades=8
    # The two render scenes share the ten-second crossing, its lens and its tangent.
    beats=[
        (0,(-2.12,-3.92,2.83),(-1.89,0,2.49),85,3.2),
        (2.3,(-1.79,-3.97,2.81),(-1.50,0,2.49),85,3.2),
        (5.1,(-.34,-4.42,2.68),(-.45,0,2.38),85,3.4),
        (7.75,(.78,-4.83,2.78),(.60,0,2.57),85,4.0),
        (8.15,(.80,-4.90,2.79),(.59,0,2.57),83,4.2),
        (9.0,(.60,-6.13,2.82),(.41,0,2.37),65,4.8),
        (10,(.38,-7.68,2.71),(.10,0,2.01),39,5.6),
        (10.95,(.27,-8.05,2.63),(0,0,1.87),35,5.6),
        (17,(.16,-8.18,2.60),(-.04,0,1.83),35,5.6),
        (22.8,(-.08,-8.00,2.56),(0,0,1.92),36,5.6),
        (28.72,(.01,-7.84,2.65),(.04,0,1.94),38,5.2),
        (34,(.01,-7.84,2.65),(.04,0,1.94),38,5.2),
        (40.7,(.12,-8.18,2.70),(0,0,1.90),35,5.6),
        (46,(.21,-8.08,2.68),(-.08,0,1.85),37.2,5.6),
        (50,(.27,-8.00,2.65),(.04,0,1.83),40,5.6),
        (57.8,(.29,-7.78,2.60),(-.11,0,1.81),40,5.6),
        (63.8,(.19,-8.04,2.64),(0,0,1.82),37,5.6),
        (68,(.09,-8.21,2.71),(0,0,1.83),36.5,6),
        (70.6,(.07,-8.35,2.74),(0,0,1.84),36.4,6.3),
        (75.8,(0,-9.19,2.88),(0,0,1.93),36,7.1)]
    keyed(scene,cam,'location',[(t,loc) for t,loc,look,lens,stop in beats])
    keyed(scene,cam,'rotation_euler',[(t,point_from(loc,look)) for t,loc,look,lens,stop in beats])
    keyed(scene,target,'location',[(t,look) for t,loc,look,lens,stop in beats])
    keyed(scene,cam.data,'lens',[(t,lens) for t,loc,look,lens,stop in beats])
    keyed(scene,cam.data.dof,'aperture_fstop',[(t,stop) for t,loc,look,lens,stop in beats])
    if scene.name.startswith('序曲'):return
    for i in (0,1):
        fc=fcurves(cam).find('rotation_euler',index=i)
        mod=fc.modifiers.new('NOISE');mod.blend_type='ADD';mod.scale=90;mod.strength=.0018
        mod.phase=41+87*i;mod.use_restricted_range=True;mod.frame_start=local_frame(scene,11);mod.frame_end=local_frame(scene,75.5);mod.blend_in=32;mod.blend_out=60
    impulses=[(27,.018),(44,.024),(46,.022),(56,.017),(65,.015)]
    samples={1:(0,0,0)}
    for t,intensity in impulses:
        start=local_frame(scene,t)
        for k in range(13):
            v=sin(2*pi*k/7)*exp(-k/3.4)*intensity if k<12 else 0
            samples[start+k]=(.17*v,0,v)
    keyframes(cam,'delta_location',sorted(samples.items()))


def compositor(scene):
    scene.use_nodes=True;tree=scene.node_tree;tree.nodes.clear()
    def node(typ,x,y):
        n=tree.nodes.new(typ);n.location=(x,y);return n
    def join(a,out,b,inp):tree.links.new(a.outputs[out],b.inputs[inp])
    rl=node('CompositorNodeRLayers',0,160)
    glare=node('CompositorNodeGlare',200,160);glare.glare_type='FOG_GLOW';glare.quality='MEDIUM'
    glare.inputs['Strength'].default_value=.07;glare.inputs['Threshold'].default_value=.98
    join(rl,'Image',glare,'Image')
    lens=node('CompositorNodeLensdist',400,160);lens.inputs['Dispersion'].default_value=.003
    join(glare,'Image',lens,'Image')
    ellipse=node('CompositorNodeEllipseMask',220,-85);ellipse.mask_width=1.02;ellipse.mask_height=.76
    blur=node('CompositorNodeBlur',430,-90);blur.filter_type='GAUSS';blur.inputs['Size'].default_value=(115,115)
    join(ellipse,0,blur,0)
    vignette=node('CompositorNodeMixRGB',650,150);vignette.blend_type='MULTIPLY';vignette.inputs[0].default_value=.13
    join(lens,'Image',vignette,1);join(blur,'Image',vignette,2)
    texture=bpy.data.textures.new('展映 · 银盐颗粒 '+scene.name,'CLOUDS');texture.noise_scale=.006;texture.noise_depth=1
    noise=node('CompositorNodeTexture',640,-100);noise.texture=texture
    driver=noise.inputs['Offset'].driver_add('default_value',2).driver;driver.expression='frame * 0.073'
    fine=node('CompositorNodeMixRGB',870,150);fine.blend_type='SOFT_LIGHT';fine.inputs[0].default_value=.03
    join(vignette,0,fine,1);join(noise,0,fine,2)
    output=node('CompositorNodeComposite',1080,150);join(fine,0,output,'Image')


def air(scene,coll):
    old=next((o for o in scene.objects if '厅堂 · 空气微尘' in o.name),None)
    if old:retired(old)
    from 展映场务 import mesh
    vs=[(x,y,z) for z in (-.08,5.3) for y in (-6.8,.05) for x in (-4.45,4.45)]
    faces=[(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)]
    ob=mesh(coll,'展映 · 光束中的厅堂',vs,faces,shadow=False)
    m=bpy.data.materials.new('稀薄浮尘 · 散射介质');m.use_nodes=True;nt=m.node_tree;nt.nodes.clear()
    out=nt.nodes.new('ShaderNodeOutputMaterial');volume=nt.nodes.new('ShaderNodeVolumePrincipled')
    volume.inputs['Density'].default_value=.008;volume.inputs['Anisotropy'].default_value=.72
    volume.inputs['Color'].default_value=(.78,.75,.69,1)
    nt.links.new(volume.outputs['Volume'],out.inputs['Volume']);ob.data.materials.append(m)
    return volume


def drifting_dust(scene,coll):
    # Master-time trajectories keep the same particles in place across the edit.
    import random
    rng=random.Random(931)
    geom=bpy.data.meshes.new('石灰微尘 · 四面体')
    geom.from_pydata([(-.6,-.33,-.2),(.5,-.24,-.33),(0,.45,-.26),(.06,.01,.6)],[],
                     [(0,2,1),(0,1,3),(1,2,3),(2,0,3)])
    geom.materials.append(bpy.data.materials['浅米灰 · 新鲜断面'])
    for i in range(147):
        ob=object_in(coll,'展映 · 展厅慢漂微尘',geom)
        ob.visible_shadow=False
        x,y,z=rng.uniform(-3.7,3.42),rng.uniform(-2.8,-.19),rng.uniform(.2,3.98)
        radius=rng.uniform(.0025,.0080);phase=rng.random()*2*pi;speed=rng.uniform(.002,.008)
        ob.scale=(radius,)*3
        keyed(scene,ob,'location',[(t,(x+t*speed+.047*sin(t*.22+phase),y+.04*cos(t*.13+phase),
                                    z-t*.0018+.063*sin(t*.17+phase))) for t in range(0,82,3)])


def setup(scene):
    for old in [o for o in scene.objects if o.type=='LIGHT']:retired(old)
    coll=collection(scene,'展映 · 实景灯位 '+scene.name)
    key=beam(scene,coll,'展映 · 古代投影主灯 '+scene.name,'SPOT');data=key.data
    key.light_linking.blocker_collection=bpy.data.collections.new('展映 · 实体遮光物 '+scene.name)
    data.spot_size=radians(83);data.spot_blend=.66;data.use_shadow=True
    # The sun sweeps clear of the sculpture. At the museum the *same* light rises
    # above the actors while still bright enough to see the shadows migrate to the floor.
    path=[(0,(-3.6,-7.2,1.30),(-1.8,0,2.38)),(5,(-2.6,-7.5,1.33),(-.45,0,2.3)),
          (8,(-2.0,-7.65,1.34),(.5,0,2.50)),(9.8,(-2.26,-7.55,1.10),(-.30,0,1.8)),
          (10.0,(-2.24,-7.55,1.10),(-.30,0,1.8)),(10.43,(-1.83,-7.55,1.3),(-.12,0,1.85)),
          (11.05,(-.74,-7.55,1.09),(0,0,1.72)),(16.7,(-.34,-7.6,1.1),(0,0,1.77)),
          (17.55,(-.35,-7.6,1.1),(0,0,1.77)),(22,(-.36,-7.6,1.06),(0,0,1.70)),
          (23.1,(-1.00,-7.6,1.15),(0,0,1.82)),(34,(-1,-7.6,1.15),(0,0,1.82)),
          (36.2,(-2.13,-7.33,1.55),(0,0,1.65)),(38.2,(-3.10,-7.0,1.52),(0,0,1.7)),
          (39.25,(-4.02,-6.6,1.27),(.26,0,1.72)),(40.55,(-9.7,-4.4,.80),(1.5,0,1.6)),
          (40.80,(-9.7,-4.4,.80),(1.5,0,1.6)),(41.12,(-.55,-7.6,1.10),(0,0,1.75)),
          (57.86,(-.55,-7.6,1.10),(0,0,1.75)),(58.7,(1.36,-7.65,.86),(-.12,0,1.57)),
          (64.8,(.32,-7.65,.90),(-.04,0,1.70)),(68.05,(.32,-7.65,.90),(-.04,0,1.70)),
          (69.0,(.25,-7.04,2.68),(0,-.2,1.48)),(69.85,(.12,-5.78,4.86),(0,-1.07,.72)),
          (70.75,(.01,-4.37,6.8),(0,-2.46,.16)),(71.7,(0,-3.1,7.12),(0,-2.75,0))]
    keyed(scene,key,'location',[(t,p) for t,p,l in path]);keyed(scene,key,'rotation_euler',[(t,point_from(p,l)) for t,p,l in path])
    energy=[(0,2800),(6.9,3250),(9.9,2980),(10.45,3600),(11.1,3100),(16.8,3150),(17.6,2850),
            (21.7,2920),(23.3,4050),(27.5,4130),(29.3,3370),(34,3370),(38,3420),(40.5,3600),
            (41.12,3190),(48.7,3460),(50.5,2980),(56,3040),(58.55,3480),(64.8,3820),
            (68.05,3820),(69.2,3750),(69.92,2900),(70.65,1040),(71.25,0),(76.5,0)]
    keyed(scene,data,'energy',energy)
    keyed(scene,data,'temperature',[(0,4450),(8.5,4220),(11.2,2400),(16.95,2400),(18,2270),(21.8,2320),(23.3,3200),(27.9,3200),(29.5,7500),(39.7,7500),(41.25,1800),(48.8,1850),(50.6,2600),(57.8,2600),(58.8,6500),(76.5,6500)])
    keyed(scene,data,'color',[(0,(1,.97,.90)),(16.85,(1,1,1)),(17.85,(1,.57,.67)),(21.65,(1,.69,.66)),(23.3,(1,1,1)),(76.5,(1,1,1))])
    keyed(scene,data,'shadow_soft_size',[(0,.15),(11,.125),(17,.12),(22.6,.13),(27.6,.12),(29.1,.125),(34.0,.125),(38.2,.21),(40.7,.185),(41.3,.125),(49,.12),(53,.12),(57.8,.12),(58.8,.06),(68,.06),(70.7,.2)])
    if not scene.name.startswith('序曲'):
        fc=fcurves(data).find('energy')
        for a,b,strength in [(10.35,16.98,95),(41,49.6,260)]:
            mod=fc.modifiers.new('NOISE');mod.scale=2.8;mod.strength=strength;mod.blend_type='ADD';mod.use_restricted_range=True
            mod.frame_start=clock(scene,a);mod.frame_end=clock(scene,b);mod.blend_in=8;mod.blend_out=12
    fill=beam(scene,coll,'展映 · 天井漫反射 '+scene.name,'AREA');fill.location=(-1.5,-4.0,4.8)
    fill.rotation_euler=point_from(fill.location,(0,0,1.42));fill.data.size=7;fill.data.temperature=6100
    fill.data.use_shadow=False
    keyed(scene,fill.data,'energy',[(0,95),(10,68),(11,42),(16.95,38),(17.4,38),(24,51),(29.5,47),(39.7,45),(44,32),(52,34),(66,43),(70.2,55),(73.8,28),(75.0,21),(76.25,0)])
    if not scene.name.startswith('序曲'):
        for j,x in enumerate((-2.03,0,2.03)):
            lamp=beam(scene,coll,'展陈 · 轨道射灯 '+str(j+1),'SPOT')
            lamp.location=(x+.10,-1.45,5.35);lamp.rotation_euler=point_from(lamp.location,(x*.86,0,1.80))
            lamp.data.temperature=5200;lamp.data.spot_size=radians(54);lamp.data.spot_blend=.72;lamp.data.shadow_soft_size=.16
            keyed(scene,lamp.data,'energy',[(10,0),(68.35+.12*abs(j-1),0),(69.85,285),(70.9,640),(74.7,635),(75.08,623),(76.30,0),(76.5,0)])
    scene.world=scene.world.copy();scene.world.animation_data_clear()
    scene.world.node_tree.animation_data_clear();bg=next(n for n in scene.world.node_tree.nodes if n.type=='BACKGROUND')
    bg.inputs['Color'].default_value=(.37,.43,.50,1)
    keyed(scene,bg.inputs['Strength'],'default_value',[(0,.038),(65,.038),(71,.022),(75,.022),(76.25,0)])
    air(scene,coll);drifting_dust(scene,coll);camera(scene);compositor(scene)
    scene.view_settings.look='AgX - Punchy';scene.render.use_motion_blur=True;scene.render.motion_blur_shutter=.5
    return key


def link_scene(scene,key):
    pool=key.light_linking.blocker_collection
    for ob in scene.objects:
        if ob.type in ('MESH','CURVE','VOLUME','FONT','SURFACE') and ob.visible_shadow and ob.name not in pool.objects:pool.objects.link(ob)
