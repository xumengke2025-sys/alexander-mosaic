"""本地脚手架的生成与消隐、相向枪阵和战象碰撞。"""
from math import radians, sin, cos, pi
import re
import numpy as np
import bpy
from mathutils import Vector, Quaternion
from 展映共用 import local_frame
from 展映场务 import keys,visible,solids,remove_curves,fcurves
from 展映雕像返修 import find
from 展映战阵 import clip
from 缓歌复剪 import ease,track
import 游戏骨架 as game

def native(s,rig,name,a,b,blend=0,repeat=False,rate=1.,phase=0):
    action=next((ac for ac in bpy.data.actions if ac.name==name and ac.get('source_clip')==name),None)
    if action is None:action=game.action(name)[0]
    fa,fb=local_frame(s,a),local_frame(s,b)
    end=(fb-fa)*rate+phase if repeat else action.frame_range[1]
    return clip(rig,name,fa,fb,phase,end,repeat,blend)

def replace_after(s,ob,path,t,marks):
    f=local_frame(s,t)
    for fc in fcurves(ob):
        if fc.data_path==path:
            for pt in reversed(list(fc.keyframe_points)):
                if pt.co.x>=f:fc.keyframe_points.remove(pt,fast=True)
            fc.update()
    keys(s,ob,path,marks)

SCAFFOLD_LABELS=('倾架','斜撑榫','过梁','滑车木绞轮','绷紧的双兜索','滑车引绳')
CREWS=('展映立像 · 牵索工匠 1','展映立像 · 牵索工匠 2','展映 · 扶送长木 -1','展映 · 扶送长木 1')

def scaffold_parts(scene):
    return [o for o in scene.objects if o.type=='MESH' and
            any(o.name.startswith('展映立像 · '+label) for label in SCAFFOLD_LABELS)]

def scaffold(s):
    # Take the assembled pose and dimensions from the local working blend.
    # All eleven original mesh datablocks survive, including the Rome II wheel.
    from 展映场务 import retired
    s.frame_set(local_frame(s,27.0))
    dg=bpy.context.evaluated_depsgraph_get()
    rods=scaffold_parts(s)
    assert len(rods)==11
    figure=find(s,'亚历山大与布西发拉斯')
    courses=[find(s,'须弥座第%d层'%i) for i in (1,2,3)]
    objects=[figure,*courses,*rods]
    rest={o:o.evaluated_get(dg).matrix_basis.copy() for o in objects}
    for root in CREWS:
        for ob in solids(s.objects[root]):retired(ob)
    for ob in objects:
        remove_curves(ob,{'location','rotation_euler','rotation_quaternion','scale',
                          'delta_location','delta_rotation_euler','delta_scale'})
        ob.matrix_basis=rest[ob]

    # Each footing stays on its own seat while the existing stone courses form.
    for i,ob in enumerate(courses):
        a,b=[(22.48,23.08),(22.98,23.45),(23.32,23.73)][i]
        loc=ob.location.copy();size=ob.scale.copy()
        bottom=min(v.co.z for v in ob.data.vertices)*size.z
        keys(s,ob,'location',[(a,(loc.x,loc.y,loc.z+bottom)),(b,loc)])
        keys(s,ob,'scale',[(a,(size.x,size.y,0)),(b,size)])
        visible(s,ob,a,40.88)
    visible(s,figure,23.86,40.88)

    schedule=[
        ('倾架 1 木柱 -1',23.67,25.10),('倾架 1 木柱 +1',23.90,25.24),
        ('倾架 2 木柱 -1',23.81,25.14),('倾架 2 木柱 +1',23.99,25.28),
        ('斜撑榫 0',24.58,25.67),('斜撑榫 1',24.76,25.83),
        ('展映立像 · 过梁',25.18,26.02),('滑车木绞轮',25.53,26.30),
        ('绷紧的双兜索 1',25.70,26.40),('绷紧的双兜索 2',25.73,26.46),
        ('滑车引绳',25.82,26.50)]
    for label,a,b in schedule:
        ob=find(s,label);scale=rest[ob].to_scale()
        if '木绞轮' in label:
            # The complete casting takes shape on its axle without rotating.
            keys(s,ob,'scale',[(a,(0,0,0)),(b,scale)])
        else:
            # Local Z follows the member from its socket to its opposite end.
            # Ease the diameter in before the full length comes into view.
            c=a+(b-a)*.29
            keys(s,ob,'scale',[(a,(0,0,0)),(c,(scale.x,scale.y,scale.z*.19)),(b,scale)])
        visible(s,ob,a,33.16)
        ob['原架构件']=True
        ob['缓歌版装配矩阵']=np.asarray(rest[ob]).ravel().tolist()
    return rods,figure

def scaffold_light(s,key,rods,figure):
    from 展映场务 import object_in
    # Preserve the primary's animated power as a dependency of the three
    # co-located emitters. Their powers sum to the original at every subframe.
    control=object_in(s.collection,'脚手架 · 光照过渡')
    control.empty_display_size=.12
    power_path='["主光总功率"]'
    source_power=fcurves(key.data).find('energy')
    assert not source_power.modifiers
    control['主光总功率']=float(source_power.evaluate(1))
    control.keyframe_insert(data_path=power_path,frame=1)
    curve=fcurves(control).find(power_path)
    curve.keyframe_points.clear()
    curve.keyframe_points.add(len(source_power.keyframe_points))
    for dest,src in zip(curve.keyframe_points,source_power.keyframe_points):
        dest.co=src.co;dest.interpolation=src.interpolation
        dest.handle_left_type=src.handle_left_type;dest.handle_right_type=src.handle_right_type
        dest.handle_left=src.handle_left;dest.handle_right=src.handle_right
    curve.extrapolation=source_power.extrapolation;curve.update()
    assert max(abs(curve.evaluate(f)-source_power.evaluate(f)) for f in range(1,s.frame_end+1))<.01
    for field,marks in (
            ('骑像显出前',[(21.66,0),(22.45,1),(24.54,1),(27.00,0)]),
            ('架影隐去',[(27.96,0),(32.92,1),(33.48,1),(34.55,0)])):
        path='["'+field+'"]'
        for t,w in marks:
            control[field]=float(w);control.keyframe_insert(data_path=path,frame=local_frame(s,t))
        for pt in fcurves(control).find(path).keyframe_points:
            pt.interpolation='BEZIER';pt.handle_left_type=pt.handle_right_type='AUTO_CLAMPED'

    def lamp_without(name,excluded):
        lamp=object_in(s.collection,name,key.data.copy())
        c=lamp.constraints.new('COPY_TRANSFORMS');c.target=key
        lamp.light_linking.receiver_collection=key.light_linking.receiver_collection
        pool=bpy.data.collections.new(name+' · 遮光物')
        for ob in key.light_linking.blocker_collection.objects:
            if ob not in excluded:pool.objects.link(ob)
        lamp.light_linking.blocker_collection=pool
        return lamp

    before=lamp_without('架内 · 骑像显出前的光',set(solids(figure)))
    after=lamp_without('架内 · 透过木架的光',set(rods))
    sources=[('power',power_path),('before','["骑像显出前"]'),('after','["架影隐去"]')]
    for lamp,expression in ((key,'power*(1-before-after)'),(before,'power*before'),(after,'power*after')):
        remove_curves(lamp.data,{'energy'})
        drv=lamp.data.driver_add('energy').driver
        for name,path in sources:
            v=drv.variables.new();v.name=name;v.type='SINGLE_PROP';target=v.targets[0]
            target.id_type='OBJECT';target.id=control;target.data_path=path
        drv.expression=expression

def weather(s):
    # Shift the entire family (pre-crack curve, slab, airborne grains, impact
    # dust and settled pile) together. The baked trajectories keep their speed.
    ids=set();zfirst={1:36.6,2:38.75};source={1:27,2:36.1}
    for ob in s.objects:
        m=re.search(r'脱落石壳 Z([12]) · (\d{3})',ob.name)
        if not m:continue
        z=int(m[1]);parent=s.objects[m.group(0)]
        old_a=local_frame(s,source[z])
        # Individual release offsets keep the old spatial ordering.

        base=parent.get('原脱落帧',parent['脱落帧'])
        shift=local_frame(s,zfirst[z])-old_a+round((base-old_a)*.22)
        for owner in (ob,ob.data):
            if owner is None or not owner.animation_data or not owner.animation_data.action:continue
            ad=owner.animation_data
            k=(ad.action.as_pointer(),ad.action_slot_handle)
            if k in ids:continue
            ids.add(k)
            for fc in fcurves(owner):
                for p in fc.keyframe_points:
                    p.co.x+=shift;p.handle_left.x+=shift;p.handle_right.x+=shift
                fc.update()
        if '脱落帧' in ob:
            ob['原脱落帧']=ob['脱落帧'];ob['脱落帧']+=shift
        if '首次碰撞帧' in ob:ob['首次碰撞帧']+=shift
    stones=[o for o in s.objects if '脱落帧' in o]
    s['展映·各区首末脱落帧']=[v for z in range(1,7) for v in
                  (min(o['脱落帧'] for o in stones if o['历史缺失区']==z),
                   max(o['脱落帧'] for o in stones if o['历史缺失区']==z))]
    s['展映·末次接触帧']=max(o['首次碰撞帧'] for o in s.objects if '首次碰撞帧' in o)

def opposing(s):
    hero=None
    for row in range(4):
        for file in range(6):
            q=6*row+file
            root=s.objects[f'展映 · 枪阵 {row+1}排{file+1}列']
            rig=next(o for o in root.children if o.type=='ARMATURE')
            aim=s.objects[f'展映 · 枪轴 · {q:02d}']
            left=row>=2
            root['进场侧']='左' if left else '右'
            root['剧情']='相向进场 · 刺击后收枪'
            j=(row%2)*.045+(file%3)*.055
            def angle(v):
                return Vector(((1 if left else -1)*cos(radians(v)),(.012*(file-2)),sin(radians(v)))).to_track_quat('X','Z')
            if left:
                root.rotation_euler.z=radians(87+file%3)
                # Allied left infantry use the far lane; the elephant crosses
                # the nearer course and exposes the first right-hand file.
                y=-.61-(file%3)*.31-(file//3)*.18-(row-2)*.09
                x=-1.05-.47*(row-2)-.24*(file//3)
                track(s,root,'location',[(t,(xx,y+dy,0)) for t,xx,dy in [
                      (40.65,-6.0-.32*(row-2),0),(41.23+j,-4.9-.3*(row-2),0),
                      (42.30+j,x-1.25,0),(43.05+j,x-.08,0),(43.76+j,x,0),
                      (44.42+j,x+.04,-.02),(45.48+j,x-.37,.09),
                      (46.54+j,x-1.1,.20),(48.8+j,-6.,.27)]])
                for tr in list(rig.animation_data.nla_tracks):rig.animation_data.nla_tracks.remove(tr)
                native(s,rig,'sps_stand_to_pike_ready',40.62,42.93+j)
                native(s,rig,'pike_ready_line1_walk_1',42.70,49.0,4,True,.55,q%5)
                keys(s,s.objects[f'展映 · 盾面 · {q:02d}'],'rotation_euler',
                     [(41,(radians(8),radians(-9),radians(32+q%9)))])
                track(s,aim,'rotation_quaternion',[(t,angle(v)) for t,v in
                      [(40.72,79),(41.25,78),(42.20+j,52),(43.03+j,13),
                       (43.60+j,8),(44.32+j,12),(45.0+j,20),(47,44)]])
            else:
                # The collision frame and the existing fractured props keep
                # their authored world transforms after both sides have jabbed.
                fc=[f for f in fcurves(aim) if f.data_path=='rotation_quaternion']
                for f in fc:
                    for p in reversed(list(f.keyframe_points)):
                        if p.co.x<local_frame(s,43.64):f.keyframe_points.remove(p,fast=True)
                    f.update()
                keys(s,aim,'rotation_quaternion',[(40.6,angle(79-row*3)),(41.26,angle(77-row*3)),
                     (42.17+j,angle(48-row*2)),(42.98+j,angle(15+row*2)),(43.48+j,angle(10+row*3))])
            a=42.84+j+(0 if left else .12)
            st=native(s,rig,'pike_ready_line_1_thrust_'+str(1+q%4),a,a+.88,4)
            st.blend_out=4
            sign=1 if left else -1
            pulses=[(a,0),(a+.40,.17),(a+.81,0)]
            if left:
                st=native(s,rig,'pike_ready_line_1_thrust_'+str(1+(q+2)%4),a+1.04,a+1.97,4)
                st.blend_out=5
                pulses.extend([(a+1.04,0),(a+1.50,.20),(a+1.98,0)])
            keys(s,root,'delta_location',[(t,(sign*v,0,0)) for t,v in pulses])
            if row==0 and file==5:hero=(root,rig,q)
    return hero



def thrown(s,hero,stage):
    from 展映验收 import evaluated_surface
    root,rig,q=hero
    body=next(o for o in solids(root) if o.get('source')=='roman_skin1_shape1')
    armour=next(o for o in solids(root) if o.get('source')=='hellenic_bronze_cuirass_a')
    tusk=next(o for o in solids(s.objects['叙利亚战象']) if o.get('source')=='tusks_syrian_a')
    def worldverts(ob,dg):
        e=ob.evaluated_get(dg)
        m=np.array(e.matrix_world)
        vs=np.empty(len(e.data.vertices)*3,dtype='f')
        e.data.vertices.foreach_get('co',vs)
        return vs.reshape(-1,3)@m[:3,:3].T+m[:3,3]
    # Sample the rising tusk against this performer's actual armoured torso.
    # The few centimetres of adjustment, if needed, are in the entry approach.
    hits=[]
    for f in range(local_frame(s,44.04),local_frame(s,44.37)+1):
        s.frame_set(f);dg=bpy.context.evaluated_depsgraph_get()
        surf=evaluated_surface([armour],dg)
        overlaps=len(surf.overlap(evaluated_surface([tusk],dg)))
        best=None
        for p in worldverts(tusk,dg):
            if not .61<p[2]<1.34:continue
            point,_,_,d=surf.find_nearest(Vector(p))
            if point is not None and (best is None or d<best[0]):best=(d,Vector(p)-point)
        if best:hits.append((0 if overlaps else 1,best[0],f,best[1],overlaps))
    assert hits
    _,gap,hit,delta,old_pairs=min(hits,key=lambda h:(h[0],h[1]))
    t=10+(hit-1)/24
    if not old_pairs:
        # Place the mark inside the tip, preserving the planted sole vertically.
        delta.z=0
        if delta.length>.004:delta*=1+.013/delta.length
        assert delta.length<.52,(gap,delta)
        keys(s,root,'delta_location',[(43.98,(0,0,0)),(t,delta)])
    s.frame_set(hit);dg=bpy.context.evaluated_depsgraph_get()
    pairs=len(evaluated_surface([armour,body],dg).overlap(evaluated_surface([tusk],dg)))
    assert pairs>0,('象牙与枪兵未接触',hit,gap,delta)
    pelvis=rig.evaluated_get(dg).matrix_world@rig.evaluated_get(dg).pose.bones['bn_spine'].matrix.translation
    start_root=root.location.copy()
    old_min=worldverts(body,dg)[:,2].min()
    pike=s.objects[f'展映 · 萨里沙 · {q:02d}'];drop=pike.evaluated_get(dg).matrix_world.copy()
    shield=s.objects[f'展映 · 持盾 · {q:02d}']
    st=native(s,rig,'sps_knockdown_b2_fd',t,t+1.32,3)
    st.extrapolation='HOLD_FORWARD'
    for c in shield.constraints:
        if c.type=='COPY_ROTATION':keys(s,c,'influence',[(t,1),(t+.30,.67),(t+.52,0)])
    # Reproject the native fall onto one continuous ground-to-air trajectory.
    # Time zero and the final resting orientation come from the game rig.
    touchdown=hit+26;last=touchdown+20
    replace_after(s,root,'location',t,[(t,start_root)])
    marks=[]
    for f in range(hit,last+1):
        s.frame_set(f);dg=bpy.context.evaluated_depsgraph_get()
        r=rig.evaluated_get(dg)
        p=r.matrix_world@r.pose.bones['bn_spine'].matrix.translation
        u=min(1,(f-hit)/(touchdown-hit))
        settle=ease(touchdown,last,f)
        path=pelvis+Vector((1.67*u+.13*settle,-.17*u-.02*settle,0))
        low=float(worldverts(body,dg)[:,2].min())
        lift=4*1.22*u*(1-u)
        floor=(1-u)*old_min+u*.006 + lift + .055*sin(pi*settle)
        desired=start_root+Vector((path.x-p.x,path.y-p.y,floor-low))
        marks.append((10+(f-1)/24,desired))
    replace_after(s,root,'location',t,marks)
    for o in solids(root):
        visible(s,o,40.53,51.45)
    visible(s,pike,40.53,t-1/24)
    free=stage.obj('象前松手的萨里沙',pike.data)
    free.rotation_mode='QUATERNION'
    orig=drop.to_translation();initial=drop.to_quaternion();free.scale=drop.to_scale()
    final=Vector((-.96,.22,.012)).to_track_quat('X','Z')
    final.make_compatible(initial)
    verts=np.asarray([v.co for v in free.data.vertices])*np.asarray(free.scale)
    for n in range(30):
        u=min(1,n/22)
        rot=initial.slerp(final,ease(0,1,u))
        off=Vector((.82*u,-.19*u,.25*4*u*(1-u)-1.6*u*u))
        pos=orig+off
        pos.z=max(pos.z,.012-float((verts@np.array(rot.to_matrix()).T)[:,2].min()))
        free.location=pos;free.rotation_quaternion=rot
        for path in ('location','rotation_quaternion'):free.keyframe_insert(data_path=path,frame=hit+n)
    visible(s,free,t,51.45)
    root['象牙接触正文帧']=hit;root['触地正文帧']=touchdown;root['接触相交面片对']=pairs
    print('TOSS',root.name,t,hit,touchdown,pairs,flush=True)
    return root
