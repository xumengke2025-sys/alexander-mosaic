"""Battle through the breach: full geometry, blind casting, debris and mounted native clips."""
from math import sin,cos,pi,radians
import random
import numpy as np,bpy,bmesh
from mathutils import Vector,Quaternion,Matrix
from 展映战阵器物 import curve,visible,native_poses,action_poses
from 展映战阵素材 import OUT
from 慢歌走位 import curves_for,local_keys
import 游戏骨架 as rigs

def legacy_off(stage):
    s=stage.scene
    old=[o for o in s.objects if '方阵排' in o]
    # Six soldiers also carry the bier earlier. Preserve every earlier visibility key.
    for h in old:
        for o in h.children_recursive:
            if o.type!='MESH':continue
            for path in ('hide_render','hide_viewport'):
                local_keys(o,path,[(stage.f(36),True),(s.frame_end,True)],stage.f(36),s.frame_end)
                fc=next((f for f in curves_for(o) if f.data_path==path),None)
                if fc:
                    for k in fc.keyframe_points:
                        if k.co.x>=stage.f(36):k.interpolation='CONSTANT'
    for o in s.objects['异乡 · 跪伏'].children_recursive:
        if o.type=='MESH':
            for p in ('hide_render','hide_viewport'):
                local_keys(o,p,[(1,True),(s.frame_end,True)],1,s.frame_end)
    detached=s.objects['坠骑 · 离鞍轨迹']
    for o in [*detached.children_recursive,*[x for x in s.objects if x.get('source')=='roman_pilum_heavy' and x.parent is None]]:
        if o.type=='MESH':
            for p in ('hide_render','hide_viewport'):
                local_keys(o,p,[(stage.f(50.04),True),(s.frame_end,True)],stage.f(50.04),s.frame_end)
            stage.cast(o)
    for h in s.objects:
        if h.type=='EMPTY' and h.name.startswith('战马与伙伴骑兵'):
            for o in h.children_recursive:
                if o.type=='MESH':stage.cast(o)
            # Physically pass the lip of the breach, then gallop out past the pillars.
            # The detached rider retains the travelling origin authored on the same source clock.
            old_end=stage.f(50);dg=bpy.context.evaluated_depsgraph_get()
            s.frame_set(old_end);s.view_layers[0].update();now=h.evaluated_get(dg).location.copy()
            local_keys(h,'location',[(old_end,now),(old_end+15,(6.7,now.y,0))],old_end,old_end+35)

def clip(rig,source,start,end,at0,at1,repeat=False,blend=0):
    action=next((a for a in bpy.data.actions if a.name==source and a.get('source_clip')==source),None)
    if action is None: action,slot,duration=rigs.action(source)
    else:slot=action.slots[0]
    tra=rig.animation_data_create().nla_tracks.new()
    bpy.context.view_layer.update();st=tra.strips.new(source,int(start),action)
    if st.action_slot_handle!=slot.handle:st.action_slot_handle=slot.handle
    st.frame_end=end+1;st.extrapolation='NOTHING';st.blend_in=blend
    st.use_animated_time=True;st.use_animated_time_cyclic=repeat
    for f,t in ((start,at0),(end,at1)):
        st.strip_time=t;st.keyframe_insert(data_path='strip_time',frame=f)
    for fc in st.fcurves:
        for k in fc.keyframe_points:k.interpolation='BEZIER';k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'
    return st

def handparent(ob,rig,side):
    bone='bn_'+side+'hand';b=rig.data.bones[bone]
    ob.parent=rig;ob.parent_type='BONE';ob.parent_bone=bone
    ob.location=(0,-b.length+.042,0)

def bisect(data,normal,at,keep_positive):
    bm=bmesh.new();bm.from_mesh(data)
    cut=bmesh.ops.bisect_plane(bm,geom=[*bm.verts,*bm.edges,*bm.faces],dist=.00002,
                plane_co=at,plane_no=normal,clear_inner=keep_positive,clear_outer=not keep_positive)
    edges=[e for e in cut['geom_cut'] if isinstance(e,bmesh.types.BMEdge) and e.is_valid]
    if edges:bmesh.ops.holes_fill(bm,edges=edges)
    m=bpy.data.meshes.new('撞裂 · 断口');bm.to_mesh(m);bm.free();m.update();return m

def split_contact(stage,original,hit,exit_time,shield=False):
    scene=stage.scene;scene.frame_set(hit);scene.view_layers[0].update();dg=bpy.context.evaluated_depsgraph_get()
    matrix=original.evaluated_get(dg).matrix_world.copy();source=original.data
    normal,at=((1,0,.50),(.025,0,0)) if shield else ((1,0,.035),(.96,0,0))
    rear=stage.obj('裂盾 · 留手' if shield else '断矛 · 留柄',bisect(source,normal,at,False))
    rear.parent=original;stage.cast(rear)
    visible(rear,hit,exit_time)
    # The original becomes invisible; the held portion continues to inherit the actual wrist transform.
    for p in ('hide_render','hide_viewport'):
        setattr(original,p,True);original.keyframe_insert(data_path=p,frame=hit)
    front=stage.obj('裂盾 · 飞片' if shield else '折矛 · 飞梢',bisect(source,normal,at,True))
    points=np.array([v.co[:] for v in front.data.vertices]);center=Vector((points.min(0)+points.max(0))*.5)
    for v in front.data.vertices:v.co-=center
    front.matrix_world=matrix@Matrix.Translation(center);p0=front.location.copy();q0=front.rotation_euler.to_quaternion()
    stage.cast(front);visible(front,hit,exit_time)
    rng=random.Random(hit+(37 if shield else 0));roll=Vector((.33,.94,.18)).normalized()
    qland=Quaternion((0,0,1),rng.uniform(-.48,.48))
    if shield:qland=qland@Quaternion((1,0,0),radians(85))
    vx=rng.uniform(.95,1.85);vy=rng.uniform(-.55,.35);vz=rng.uniform(1.,1.8)
    fps=stage.scene.render.fps/stage.scene.render.fps_base
    land=(vz+(vz*vz+19.62*max(0,p0.z-.055))**.5)/9.81
    frames=max(4,round(land*fps));front.rotation_mode='QUATERNION'
    for j in range(frames+1):
        t=land*j/frames
        front.location=(p0.x+vx*t,p0.y+vy*t,max(.035,p0.z+vz*t-4.905*t*t))
        orient=(Quaternion(roll,2*pi*j/frames)@q0).slerp(qland,min(1,(j/frames)**4))
        if j:orient.make_compatible(prev)
        prev=orient.copy();front.rotation_quaternion=orient
        front.keyframe_insert(data_path='location',frame=hit+j);front.keyframe_insert(data_path='rotation_quaternion',frame=hit+j)
    front['碰撞正文帧']=hit;front['实物断面']=True
    return front

def pikes(stage):
    scene=stage.scene;items=[]
    for row in range(4):
        for file in range(6):
            q=row*6+file
            h,a=stage.actor('枪阵 %d排%d列'%(row+1,file+1),['roman_skin1_shape1','hellenic_tunic1','hellenic_bronze_cuirass_a','hellenic_thracian_1'])
            zsize=.79+.025*((row+2*file)%4);h.scale=(zsize,)*3;h.rotation_euler.z=radians(-88+file%3)
            x=1.12+.39*row+.075*(file%2);y=-1.25-.255*file-.03*row
            hit=44.06+.15*row+.095*file;breaking=row<2 and file in (1,3,4)
            d=(file-.5)*.035
            path=[(40.50,(5.6+.28*row,y,0)),(41.25+d,(4.10+.25*row,y,0)),
                  (42.54+d,(x+.73,y,0)),(43.72,(x,y,0)),(hit,(x-.16,y,0))]
            if breaking:
                path.extend([(hit+.25,(x+.25,y-.12,.23)),(hit+.74,(x+.60,y-.21,0)),
                             (47.05,(x+.81,y-.25,0)),(49.4,(x+4.9,y-.40,0))])
            else:
                path.extend([(hit+.69,(x+.52,y+.08*(file-2),0)),(46.65,(x+1.5,y+.11*(file-2),0)),
                             (48.65+.10*row,(x+5.0,y+.11*(file-2),0))])
            stage.mark(h,'location',path)
            for o in a.children:stage.show(o,40.53,49.79)
            ready='sps_stand_to_pike_ready' if row<2 else 'sps_stand_to_pike_ready_line2'
            clip(a,ready,stage.f(40.6),stage.f(43.45),0,rigs.action(ready)[2])
            walk='pike_ready_line1_walk_1' if row<2 else 'pike_ready_line2_walk_1'
            clip(a,walk,stage.f(43.05),stage.f(hit+.14),q%9,30+q%9,True,5)
            if breaking:
                reaction='sps_knockdown_b2_fd' if file==3 else 'sps_knockback_b_1'
                st=clip(a,reaction,stage.f(hit-.06),stage.f(hit+1.22),0,rigs.action(reaction)[2],False,2)
                st.extrapolation='HOLD_FORWARD'
            else:clip(a,walk,stage.f(hit),stage.f(49.8),q%7,100+q%7,True,2)
            p=stage.native('hellenic_longpike_01','萨里沙 · %02d'%q,offset=(.83,0,0),stretch=(.73,1.20,1.20))
            handparent(p,a,'right');stage.show(p,40.53,49.79)
            guide=stage.obj('枪轴 · %02d'%q);guide.rotation_mode='QUATERNION'
            def axis(deg):return Vector((-cos(radians(deg)),.014*(file-2),sin(radians(deg)))).to_track_quat('X','Z')
            stage.mark(guide,'rotation_quaternion',[(40.5,axis(79-row*3)),(41.36+d,axis(75-row*3)),
                           (42.53+d,axis(40-row*3)),(43.7,axis(11+row*4)),(hit,axis(9+row*4)),
                           (hit+.43,axis(23+q%11)),(47.0,axis(38+row*6))])
            c=p.constraints.new('COPY_ROTATION');c.target=guide
            shield=stage.native('hellenic_pikemen_shield_silver','持盾 · %02d'%q)
            handparent(shield,a,'left');stage.show(shield,40.53,49.79)
            guide=stage.obj('盾面 · %02d'%q);guide.rotation_euler=(radians(9),radians(14+q%5),radians(-36+q%12))
            c=shield.constraints.new('COPY_ROTATION');c.target=guide
            if breaking:items.append((p,stage.f(hit),False))
            if row==0 and file in (1,3):items.append((shield,stage.f(hit+.05),True))
    for o,tick,shield in items:split_contact(stage,o,tick,stage.f(49.25),shield)

def open_tower(elephant):
    # Keep the game mesh's decorated rim, bottom rails, corner posts and skin
    # weights. Through-openings in both pairs of walls admit the actual key light.
    tower=next(o for o in elephant.children_recursive if o.get('source')=='elephant_syrian_tower_a')
    tower.data=tower.data.copy()
    bm=bmesh.new();bm.from_mesh(tower.data)
    xl,xr=-.64,.64
    yf,yb=-.81,.29
    bottom,top=3.74,4.63
    for dim,edges in enumerate(((xl,xr), (yf,yb), (bottom,top))):
        axis=[0,0,0];axis[dim]=1
        for v in edges:
            pos=[0,0,0];pos[dim]=v
            bmesh.ops.bisect_plane(bm,geom=[*bm.verts,*bm.edges,*bm.faces],dist=.00001,plane_co=pos,plane_no=axis)
    opened=[]
    for face in bm.faces:
        x,y,z=face.calc_center_median()
        if bottom<z<top and (xl<x<xr or yf<y<yb):opened.append(face)
    tower['开窗移去面数']=len(opened)
    bmesh.ops.delete(bm,geom=opened,context='FACES')
    bm.to_mesh(tower.data);bm.free();tower.data.update()


def archers(stage,elephant):
    scene=stage.scene;graph=bpy.context.evaluated_depsgraph_get()
    rig=next(o for o in elephant.children if o.type=='ARMATURE' and o.data.name=='elephant')
    rigs.decode('rome_man_game')
    old=rigs.D;rigs.D=OUT
    try:nn,parents,poses=native_poses('arc_ready_fire_ready_left')
    finally:rigs.D=old
    for j in range(2):
        h,a=stage.actor('象楼弓手 '+str(j+1),['roman_skin1_shape1','hellenic_tunic1','hellenic_boeotian'])
        h.parent=rig;h.parent_type='BONE';h.parent_bone='bn_spine1'
        bone=rig.data.bones[h.parent_bone]
        mount=Matrix.Translation((-.20+.39*j,-.63+.78*j,3.70+.09*j))@Matrix.Rotation(radians(25 if not j else -8),4,'Z')
        tail=bone.matrix_local@Matrix.Translation((0,bone.length,0))
        h.matrix_basis=tail.inverted()@mount@Matrix.Diagonal((.85,.85,.85,1))
        for o in a.children:stage.show(o,41.7,48.7)
        frames=np.arange(stage.f(42.05),stage.f(47.95)+1,2)
        # Preserve one native draw, release and gather cycle per volley.
        sampled=[poses[int((f-frames[0]+7*j)%27/27*(len(poses)-1))] for f in frames]
        action_poses(a,'射雕手 · 拉弓与还原 '+str(j+1),nn,parents,sampled,frames)
        bow=stage.native('roman_bow','象楼弓 '+str(j));handparent(bow,a,'left');bow.rotation_euler.y=radians(76)
        stage.show(bow,41.7,48.7)
        for count,start in enumerate((43.20,44.32,45.48,46.60)):
            first=stage.f(start+.24*j);scene.frame_set(first);scene.view_layers[0].update();rr=a.evaluated_get(graph)
            hand=rr.matrix_world@rr.pose.bones['bn_lefthand'].matrix.translation
            owner=stage.native('eastern_arrow','俯射箭 '+str(j)+'-'+str(count),offset=(.386,0,0),stretch=(.88,1.27,1.27))
            owner.rotation_mode='QUATERNION'
            landing=Vector((1.58+.38*count,-1.63-.36*j-.12*count,.032));duration=.60+.05*j
            g=7.2;velocity=(landing-hand)/duration+Vector((0,0,.5*g*duration))
            total=round(duration*scene.render.fps/scene.render.fps_base)
            for k in range(total+1):
                t=duration*k/total;owner.location=hand+velocity*t+Vector((0,0,-.5*g*t*t))
                owner.rotation_quaternion=(velocity+Vector((0,0,-g*t))).to_track_quat('X','Z')
                owner.keyframe_insert(data_path='location',frame=first+k);owner.keyframe_insert(data_path='rotation_quaternion',frame=first+k)
            visible(owner,first,stage.f(50.02))

def build(stage):
    scene=stage.scene;legacy_off(stage)
    elephant=scene.objects['叙利亚战象'];elephant.scale=(.61,)*3
    local_keys(elephant,'location',[(stage.f(t),(x,y,0)) for t,x,y in
            [(41.35,-7.6,-2.91),(42.47,-4.45,-2.68),(43.22,-2.45,-2.25),(44.02,-.92,-2.05),
             (44.66,-.15,-2.05),(45.33,.40,-2.05),(46.03,1.23,-2.18),(46.73,2.25,-2.42),
             (47.5,3.58,-2.62),(48.9,8.0,-2.72)]],stage.f(40),scene.frame_end)
    for o in elephant.children_recursive:
        if o.type=='MESH':stage.cast(o);visible(o,stage.f(41.65),stage.f(48.93))
    open_tower(elephant);pikes(stage);archers(stage,elephant)
