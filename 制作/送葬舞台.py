"""Local LOD0 meshes, native armatures and contact targets for the procession."""
import json
from pathlib import Path
from functools import lru_cache
from math import radians
import bpy
import numpy as np
from mathutils import Vector
from 共用 import ASSET, LIB
import 游戏骨架 as rigio

shot=bpy.data.scenes['壁画与铁影']
army=bpy.data.collections['04 · 画外军阵投影']
stage=bpy.data.collections['01 · 石室、沙地与底坯']
keylight=bpy.data.objects['主投影 · 行营火与霜天']
ext=ASSET/'送葬到列阵'
source=json.loads((ext/'来源.json').read_text('utf8'))
old=json.loads((LIB/'manifest.json').read_text('utf8'))
rigio.armature=lambda name:bpy.data.armatures[name]

def key(ob,field,frame,value,linear=False):
    setattr(ob,field,value)
    ob.keyframe_insert(data_path=field,frame=frame,group='游行')
    if linear:
        for fc in ob.animation_data.action.fcurves:
            if fc.data_path==field:
                for k in fc.keyframe_points:
                    if abs(k.co.x-frame)<.01:k.interpolation='LINEAR'

def group(name):
    if name in shot.collection.children:return shot.collection.children[name]
    c=bpy.data.collections.new(name);shot.collection.children.link(c)
    return c
actors=group('07 · 送葬与继位')
relics=group('08 · 纪念与落花')
def obj(name,data=None,coll=actors):
    o=bpy.data.objects.new(name,data);coll.objects.link(o);return o
def curves(o):
    return o.animation_data.action.fcurves if o.animation_data and o.animation_data.action else ()
def clear_vis(o):
    if o.animation_data and o.animation_data.action:
        if o.animation_data.action.users>1:o.animation_data.action=o.animation_data.action.copy()
        for fc in list(curves(o)):
            if fc.data_path in ('hide_render','hide_viewport'):curves(o).remove(fc)
def visible(o,periods):
    clear_vis(o)
    for f,v in [(1,True)]+[(f,v) for a,b in periods for f,v in [(a,False),(b+1,True)]]:
        for field in ['hide_render','hide_viewport']:key(o,field,f,v)
def shadow(o):
    for attr in ['camera','diffuse','glossy','transmission','volume_scatter']:setattr(o,'visible_'+attr,False)
    o.visible_shadow=True
    for lamp in [keylight,bpy.data.objects['罗马日光 · 铁鹰投影']]:
        col=lamp.light_linking.blocker_collection
        if o.name not in col.objects:col.objects.link(o)
def material(name,color,rough,metal=0):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    b=m.node_tree.nodes['Principled BSDF'];b.inputs['Base Color'].default_value=(*color,1)
    b.inputs['Roughness'].default_value=rough;b.inputs['Metallic'].default_value=metal
    return m
@lru_cache(None)
def data(name):
    d=np.load((ext if name in source else LIB)/(name+'.npz'))
    return {k:d[k] for k in d.files}
@lru_cache(None)
def geometry(name):
    d=data(name);m=bpy.data.meshes.new('游行 · '+name)
    m.from_pydata(d['v'].tolist(),[],d['t'].tolist());m.update()
    ids=np.empty(len(m.loops),dtype='i');m.loops.foreach_get('vertex_index',ids)
    uv=m.uv_layers.new();uv.data.foreach_set('uv',np.ascontiguousarray(d['uv'][ids]).ravel())
    m.polygons.foreach_set('use_smooth',np.ones(len(m.polygons),dtype=bool))
    m.normals_split_custom_set_from_vertices(d['n'].tolist())
    if name=='trecc_feather_hd_01':
        mat=material('盔羽 · 原生羽缘',(.12,.10,.06),.82)
        nt=mat.node_tree
        im=nt.nodes.new('ShaderNodeTexImage')
        im.image=bpy.data.images.load(str(ext/source[name]['materials'][0]['0']['file']),check_existing=True)
        nt.links.new(im.outputs['Alpha'],nt.nodes['Principled BSDF'].inputs['Alpha']);m.materials.append(mat)
    return m
def model(name,coll=actors,cast=True):
    o=obj(name,geometry(name),coll);o['source']=name
    if cast:shadow(o)
    return o
def skin(a,name,periods):
    o=model(name);o.parent=a
    info=(source if name in source else old)[name]
    names=rigio.decode(info['skeleton'])[1];parents=rigio.decode(info['skeleton'])[2]
    d=data(name);idx=d['bone_indices'];weights=d['bone_weights']
    for i in np.unique(idx[weights>0]):
        j=i
        while names[j] not in a.data.bones:j=parents[j];assert j>=0
        g=o.vertex_groups.get(names[j]) or o.vertex_groups.new(name=names[j])
        rows,cols=np.where((idx==i)&(weights>0))
        for r,c in zip(rows,cols):g.add([int(r)],float(weights[r,c]),'ADD')
    mod=o.modifiers.new('游戏权重','ARMATURE');mod.object=a
    visible(o,periods);return o
def actor(name,sk,wardrobe,lo,hi,size=1):
    h=obj(name);h.scale=(size,)*3
    a=obj(name+' · 原生骨架',bpy.data.armatures[sk]);a.parent=h
    for part in wardrobe:skin(a,part,[(lo,hi)])
    return h,a
def paths(h,marks,linear=True):
    for f,x,y,z,deg in marks:
        key(h,'location',f,(x,y,z),linear);key(h,'rotation_euler',f,(0,0,radians(deg)))
def add_clip(a,name,lo,hi,speed=1,phase=0,loop=True,fade=0):
    action,slot,end=rigio.action(name)
    tr=a.animation_data_create().nla_tracks.new();tr.name='游行 · '+name
    bpy.context.view_layer.update()
    st=tr.strips.new(name,int(lo),action)
    if st.action_slot_handle!=slot.handle:st.action_slot_handle=slot.handle
    st.extrapolation='NOTHING';st.frame_end=hi+1;st.use_animated_time=True;st.use_animated_time_cyclic=loop
    st.blend_in=fade
    for f,t in [(lo,phase*end),(hi+1,phase*end+((hi+1-lo)*speed if loop else end))]:
        st.strip_time=t;st.keyframe_insert(data_path='strip_time',frame=f)
    for fc in st.fcurves:
        for k in fc.keyframe_points:k.interpolation='LINEAR'
    return st
def attach(o,a,bone,local):
    # Blender bone parenting uses the tail as origin.
    o.parent=a;o.parent_type='BONE';o.parent_bone=bone
    o.location=Vector(local)-Vector((0,a.data.bones[bone].length,0))
def point(name,parent,loc):
    o=obj(name);o.parent=parent;o.location=loc;return o
def ik(a,side,target,keys):
    # Constrain the wrist origin (forearm tail in game space is a separate joint).
    hand=a.pose.bones['bn_'+side+'hand']
    c=hand.constraints.new('IK');c.name='承重与授冠 · '+side;c.target=target
    # CA inserts arm-roll and forearm-roll joints between the anatomical joints.
    c.chain_count=5;c.use_tail=False;c.use_stretch=False
    for b in [hand,a.pose.bones['bn_'+side+'forearm'],a.pose.bones['bn_'+side+'arm']]:b.ik_stretch=0
    for f,w in keys:c.influence=w;c.keyframe_insert(data_path='influence',frame=f)
    return c
def rig_of(h):return next(o for o in h.children if o.type=='ARMATURE')
def mesh_children(h):return [o for o in h.children_recursive if o.type=='MESH']
def remove_tree(h):
    for o in reversed(h.children_recursive):bpy.data.objects.remove(o,do_unlink=True)
    bpy.data.objects.remove(h,do_unlink=True)

def seat_palms(rigs,first,last,step):
    # Solve the two anatomical segments explicitly. CA's intervening roll bones
    # keep their game rotations; the opaque palm, not an arbitrary bone tail,
    # is the point which must meet the wooden rail or wreath.
    jobs=[]
    for rig in rigs:
        for side in ('left','right'):
            hand=rig.pose.bones['bn_'+side+'hand']
            con=next((c for c in hand.constraints if c.name.startswith('承重与授冠')),None)
            if con is None:continue
            anchor=con.target
            con.mute=True
            fingers=[b.name for b in rig.pose.bones if b.name.startswith(hand.name) and b.name.endswith('1')]
            jobs.append((rig,side,anchor,fingers,{}))
    def palm(ev,side,fingers):
        wrist=ev.pose.bones['bn_'+side+'hand'].matrix.translation
        return wrist.lerp(sum((ev.pose.bones[n].matrix.translation for n in fingers),Vector())/len(fingers),.8) if fingers else wrist
    times=sorted(set(range(first,last+1,step))|{last})
    graph=bpy.context.evaluated_depsgraph_get()
    misses=[]
    for f in times:
        shot.frame_set(f);bpy.context.view_layer.update()
        for rig,side,anchor,fingers,samples in jobs:
            ev=rig.evaluated_get(graph)
            upper=ev.pose.bones['bn_'+side+'arm'];fore=ev.pose.bones['bn_'+side+'forearm']
            s=upper.matrix.translation;e=fore.matrix.translation;g=palm(ev,side,fingers)
            target=ev.matrix_world.inverted_safe()@anchor.evaluated_get(graph).matrix_world.translation
            delta=target-s;axis=delta.normalized()
            u=(e-s).length;v=(g-e).length;distance=min(u+v-.00005,max(abs(u-v)+.00005,delta.length))
            misses.append(max(0,delta.length-distance)*ev.matrix_world.to_scale().x)
            along=(u*u-v*v+distance*distance)/(2*distance)
            pole=(e-s)-axis*(e-s).dot(axis)
            if pole.length<.012:pole=Vector((1 if side=='right' else -1,.5,-.35)).cross(axis)
            elbow=s+axis*along+pole.normalized()*max(0,u*u-along*along)**.5
            q1=(e-s).rotation_difference(elbow-s)
            q2=(g-e).rotation_difference(q1.inverted()@(s+axis*distance-elbow))
            for bone,q in [(upper,q1),(fore,q2)]:
                m=q.to_matrix().to_4x4()@bone.matrix;m.translation=bone.matrix.translation
                local=ev.convert_space(pose_bone=bone,matrix=m,from_space='POSE',to_space='LOCAL')
                vals=samples.setdefault(bone.name,[])
                rot=local.to_quaternion()
                if vals and rot.dot(vals[-1])<0:rot.negate()
                vals.append(rot)
    for rig in rigs:
        action=bpy.data.actions.new('原生步态 · 掌面接触 '+rig.name)
        slot=action.slots.new('OBJECT',rig.name)
        bag=action.layers.new('双骨接触').strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
        xs=np.array(times)-first
        for actor,side,anchor,fingers,samples in jobs:
            if actor!=rig:continue
            for name,vals in samples.items():
                rigio.curves(bag,'pose.bones["'+name+'"].rotation_quaternion',np.array(vals),xs,(1,0,0,0))
        track=rig.animation_data.nla_tracks.new();bpy.context.view_layer.update()
        strip=track.strips.new('承托',first,action)
        if strip.action_slot_handle!=slot.handle:strip.action_slot_handle=slot.handle
        strip.extrapolation='NOTHING'
        if first>1:strip.blend_in=6;strip.blend_out=8
    errors=[]
    for f in times:
        if first>1 and (f<first+7 or f>last-9):continue
        shot.frame_set(f);bpy.context.view_layer.update()
        for rig,side,anchor,fingers,samples in jobs:
            ev=rig.evaluated_get(graph)
            g=ev.matrix_world@palm(ev,side,fingers)
            errors.append((g-anchor.evaluated_get(graph).matrix_world.translation).length)
    print('PALM_DISTANCE_METRES',first,last,'median',np.median(errors),'p95',np.percentile(errors,95),'max',max(errors),'reach95',np.percentile(misses,95),flush=True)

def empty_on_head(name,a,offset):
    p=a.data.bones['bn_head']
    local=p.matrix_local.inverted()@Vector(offset)
    o=obj(name);attach(o,a,'bn_head',local);return o
