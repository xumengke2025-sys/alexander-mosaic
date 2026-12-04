"""全片在同一座石室里受光。两路选择性投影灯共享光轴和锥角。"""
from math import radians
import bpy
from mathutils import Vector
from 缓歌复剪 import prop
from 展映场务 import fcurves,remove_curves,object_in
from 展映摄影 import clock,keyed,point_from

def channel(scene,owner,path,marks):
    remove_curves(owner,{path})
    keyed(scene,owner,path,marks)

def camera(sc):
    # Match the two real cameras over the instrumental-to-vocal join. The
    # original fixed tripod, lens clamp and snow close view take over at 21.94.
    beats=[
        (0,(-2.02,-4.16,2.68),(-1.68,0,2.19),76,6.3),
        (2.45,(-1.86,-4.26,2.65),(-1.53,0,2.17),73,6.3),
        (5.3,(-.65,-5.28,2.61),(-.63,0,2.22),59,5.8),
        (7.5,(.30,-6.55,2.72),(.28,0,2.17),45,5.8),
        (9.67,(.26,-8.15,2.66),(.07,0,1.68),32.5,6.0),
        (10.22,(.26,-8.15,2.66),(.07,0,1.68),32.5,6.0),
        (12.6,(.18,-8.55,2.63),(.04,0,1.57),29.6,6.3),
        (17.3,(.13,-8.54,2.64),(.03,0,1.57),29.6,6.3),
        (20.8,(.10,-8.29,2.62),(.03,0,1.68),33.2,6.1),
        (22.,(.04,-8.08,2.64),(.04,0,1.90),36.3,5.6),
        (40.89,(.04,-8.08,2.64),(.04,0,1.90),36.3,5.6),
        (42.8,(.08,-8.46,2.72),(.03,0,1.61),30.9,6.3),
        (47.5,(.14,-8.51,2.70),(.09,0,1.64),31.6,6.3),
        (51.8,(.21,-8.26,2.67),(.03,0,1.74),33.7,6.1),
        (55.8,(.21,-8.23,2.67),(.03,0,1.74),33.7,6.1),
        (62.4,(.14,-8.48,2.69),(.01,0,1.63),32.0,6.3),
        (68.,(.09,-8.49,2.72),(0,0,1.66),32.0,6.3),
        (71.5,(.06,-8.66,2.75),(0,0,1.72),33.,6.8),
        (76.5,(0,-9.19,2.88),(0,0,1.86),34.2,7.1)]
    cam=sc.camera
    for owner,path,values in [(cam,'location',[(t,p) for t,p,l,n,a in beats]),
            (cam,'rotation_euler',[(t,point_from(p,l)) for t,p,l,n,a in beats]),
            (cam.data.dof.focus_object,'location',[(t,l) for t,p,l,n,a in beats])]:
        channel(sc,owner,path,values)
    for path,values in [('lens',[(t,n) for t,p,l,n,a in beats]),
                        ('dof.aperture_fstop',[(t,a) for t,p,l,n,a in beats])]:
        fc=fcurves(cam.data).find(path)
        fc.keyframe_points.clear()
        for t,v in values:
            pt=fc.keyframe_points.insert(clock(sc,t),v,options={'FAST'})
            pt.interpolation='BEZIER'
            pt.handle_left_type=pt.handle_right_type='AUTO_CLAMPED'
        fc.update()

def room(sc):
    camera(sc)
    spot=prop(sc,'展映 · 古代投影主灯')
    # Aim through a specific patch of stone. The beam leaves the outer
    # colonnade in falloff while its pool reaches the foreground paving.
    aim=[(0,(-1.36,0,2.18)),(2.45,(-1.25,0,2.19)),(5.3,(-.40,0,2.22)),
         (7.5,(.59,0,2.07)),(9.68,(.68,0,1.59)),(10.22,(.68,0,1.59)),
         (13,(.64,0,1.56)),(18,(.57,0,1.60)),(20.4,(.30,0,1.61)),
         (23,(0,0,1.82)),(36,(0,0,1.82)),(39,(.18,0,1.69)),(43.5,(.34,0,1.53)),
         (48,(.27,0,1.56)),(51.8,(.13,0,1.67)),(55.8,(.13,0,1.67)),
         (61,(.30,0,1.56)),(68.05,(.10,0,1.67))]
    before=clock(sc,68.05)
    curves=fcurves(spot)
    rot=[]
    for t,look in aim:
        f=clock(sc,t)
        pos=tuple(curves.find('location',index=i).evaluate(f) for i in range(3))
        rot.append((t,point_from(pos,look)))
    # Preserve the established climb from the wall onto the floor in the coda.
    for fc in curves:
        if fc.data_path=='rotation_euler':
            for k in reversed(list(fc.keyframe_points)):
                if k.co.x<=before:fc.keyframe_points.remove(k)
    keyed(sc,spot,'rotation_euler',rot)
    temps=[(0,4060),(7.5,3950),(11.5,3800),(20.5,3820),(26.8,3670),
           (29.7,6200),(35.8,6600),(40.7,5270),(44.4,3920),(49.0,4010),
           (54.2,3980),(59.6,4750),(64.3,5350),(76.5,5500)]
    sizes=[(0,19),(2.45,20),(5.3,30),(7.6,44),(10.2,53),(17.4,56),(23,58),
           (36,58),(43.6,61),(49,58),(54,54),(61,59),(68.1,59),(70.9,80)]
    for lamp in (spot,sc.objects.get('缓歌 · 廊口借光')):
        if lamp is None:continue
        channel(sc,lamp.data,'spot_size',[(t,radians(v)) for t,v in sizes])
        lamp.data.spot_blend=.82
        channel(sc,lamp.data,'temperature',temps)
        channel(sc,lamp.data,'color',[(0,(1,.986,.957)),(28.,(1,.992,.973)),(30,(1,1,1)),(76.5,(1,1,1))])
    fill=prop(sc,'展映 · 天井漫反射')
    channel(sc,fill.data,'energy',[(0,42),(10.2,36),(13,30),(22,32),(29,40),(36,40),(44,34),
                                  (51,35),(64,35),(69.7,51),(73.8,28),(75.0,21),(76.25,0)])
    # A broad shallow glancing source picks up individual stone edges.
    # Receiver linking keeps the fill off the foreground figures and columns.
    data=bpy.data.lights.new('掠过石缝的暖光','AREA')
    lamp=object_in(sc.collection,'掠墙光 · '+sc.name,data)
    lamp.location=(-3.85,-1.78,3.39)
    lamp.rotation_euler=point_from(lamp.location,(.14,0,1.76))
    data.shape='DISK';data.size=2.05;data.use_shadow=False;data.use_temperature=True;data.temperature=4050
    receivers=bpy.data.collections.new('掠墙光接收 · '+sc.name)
    lamp.light_linking.receiver_collection=receivers
    stone_faces={'庞贝原画 · 彩石与哑光灰浆','复原彩石 · 细釉','旧铺面 · 磨砂石灰岩'}
    for ob in sc.objects:
        if ob.type!='MESH':
            continue
        if '庞贝灰泥整墙' in ob.name or any(mat and mat.name in stone_faces for mat in ob.data.materials):
            receivers.objects.link(ob)
    keyed(sc,data,'energy',[(0,32),(7,30),(10.2,23),(23,23),(28.7,18),(30.4,7),(39,8),(44,18),
                            (54,23),(65,17),(69.7,5),(71.25,0),(76.5,0)])
    sc.view_settings.look='AgX - Medium High Contrast'
    for node in sc.node_tree.nodes:
        if node.type=='GLARE':node.inputs['Strength'].default_value=.028
        if node.type=='LENSDIST':node.inputs['Dispersion'].default_value=.00055

def surfaces():
    for name in ('复原彩石 · 细釉','庞贝原画 · 彩石与哑光灰浆'):
        nt=bpy.data.materials[name].node_tree
        tex=next(n for n in nt.nodes if n.type=='TEX_IMAGE' and n.image and 'alexander_mosaic' in n.image.name)
        bs=nt.nodes['Principled BSDF']
        previous=bs.inputs['Normal'].links[0].from_socket if bs.inputs['Normal'].is_linked else None
        b=nt.nodes.new('ShaderNodeBump');b.name='原画石缝 · 浅浮雕'
        b.inputs['Distance'].default_value=.00072;b.inputs['Strength'].default_value=.28
        if previous:nt.links.new(previous,b.inputs['Normal'])
        lum=nt.nodes.new('ShaderNodeRGBToBW');nt.links.new(tex.outputs['Color'],lum.inputs['Color'])
        nt.links.new(lum.outputs[0],b.inputs['Height']);nt.links.new(b.outputs[0],bs.inputs['Normal'])
        glaze=nt.nodes.get('釉面粗糙范围')
        if glaze:
            glaze.inputs['To Min'].default_value=.43;glaze.inputs['To Max'].default_value=.76
    # Use the existing mineral variation on the surrounding architecture. The
    # surviving portrait and reconstructed tesserae keep their own pigments.
    for name,low,high in (
            ('庞贝暗朱红 · 风化灰泥',(.043,.034,.026),(.20,.147,.095)),
            ('磨损暗金漆 · 石雕',(.029,.022,.015),(.125,.093,.056)),
            ('旧铺面 · 磨砂石灰岩',(.092,.081,.066),(.32,.282,.224))):
        nodes=bpy.data.materials[name].node_tree.nodes
        ramp=next(n.color_ramp for n in nodes if n.type=='VALTORGB')
        ramp.elements[0].color=(*low,1)
        ramp.elements[-1].color=(*high,1)

def bier(s):
    group=s.objects['展映 · 王柩进场']
    group.delta_location.y=.35
    group.delta_rotation_euler.z=radians(-9)
    canopy=s.objects['华盖 · 木架']
    canopy.scale=(.90,.91,.72)
