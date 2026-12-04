"""从展映母版另存缓歌复剪。只修改舞台、动作、灯光和时间线。"""
from math import radians, sin, cos
from pathlib import Path
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

sys.path.insert(0, str(Path(__file__).resolve().parent))
from 共用 import ROOT, RT, TMP, LIB
from 展映共用 import local_frame, master_frame
from 展映场务 import caster, collection, fcurves, keyframes, keys, object_in, remove_curves, retired, solids, visible
from 展映摄影 import clock, keyed, point_from

BASE = ROOT / '壁画铁影·好了歌（展映版）.blend'
OUTPUT = ROOT / '壁画铁影·好了歌（缓歌加冕版）.blend'


def prop(scene, text):
    return next(o for o in scene.objects if text in o.name)


def track(scene, owner, path, points):
    remove_curves(owner, {path})
    keyed(scene, owner, path, points)


def ease(a, b, t):
    u = min(1, max(0, (t-a)/(b-a)))
    return u*u*(3-2*u)


def procession(s):
    # Only the wardrobe attached to these two principals and five selected
    # onlookers is restored. The bearers also have unused phalanx equipment.
    for name in ['葬幡 · 倒伏遮光', '展映 · 翻落的王冠', '展映 · 继业者之王',
                 '展映 · 持短剑继业者', '展映 · 右侧持矛者', '展映 · 环盾掠灯',
                 '展映 · 垂矛侍从', '火炬 · 过廊弧线',
                 *[f'展映 · 冲过王庭 {j}' for j in range(1, 5)]]:
        for ob in solids(s.objects[name]):
            retired(ob)

    advance = s.objects['展映 · 王柩进场']
    track(s, advance, 'location', [(10,(-.64,0,0)), (12.5,(-.12,0,0)),
          (15.4,(.54,0,0)), (18.1,(.85,0,0)), (22.8,(1.35,0,0))])
    group = s.objects['王柩 · 六肩承重'].parent
    s.frame_set(60)
    graph = bpy.context.evaluated_depsgraph_get()
    dressed = [o for o in solids(group) if not o.evaluated_get(graph).hide_render]
    for ob in dressed:
        visible(s, ob, 10, 23.5)

    cart = s.objects['拥立 · 仪车']
    track(s, cart, 'location', [(t,(x,-1.37,0)) for t,x in [
        (10,-8.8),(14.2,-5.0),(16.8,-2.1),(18.5,-.73),(19.85,-.16),
        (20.75,.28),(22.35,2.07),(23.85,4.22),(25.65,6.65),(26.8,8.2)]])
    for ob in solids(cart):
        caster(ob)
        visible(s, ob, 10, 26.8)
    # The street is stationary under the onlookers. They approach with the
    # float, plant both feet while saluting, then part to clear the centre.
    for j,yaw in enumerate((159,-148,-151,170,155),start=1):
        ob=s.objects['观礼 · '+str(j)]
        offset=ob.location.copy()
        ob.parent=None
        side=1 if j in (2,3) else -1
        stop=-.46+offset.x
        delay=.07*(j-1)
        positions=[(10,-8.8+offset.x),(14.2,-5.0+offset.x),(16.8,-2.1+offset.x),
                   (18.55+delay,stop-.16),(19.10+delay,stop),(21.10+delay,stop),
                   (21.65+delay,stop+.12*side),(23.75+delay,stop+1.89*side),
                   (26.5+delay,stop+4.75*side)]
        track(s,ob,'location',[(t,(x,-1.37+offset.y,offset.z)) for t,x in positions])
        turns=[]
        previous=85
        for t,v in [(10,85),(17.8,85),(19.2+delay,yaw),(20.8+delay,yaw),
                    (21.8+delay,86 if side==1 else -86)]:
            previous+=(v-previous+180)%360-180
            turns.append((t,(0,0,radians(previous))))
        track(s,ob,'rotation_euler',turns)
    # Let the final petal settle on the front lip of the arriving base.
    # Other petals turn slowly, land, and lose their scale over a long rest.
    petals = sorted((o for o in s.objects if o.name.startswith('游行 · 玫瑰花瓣')),key=lambda o:o.name)
    for i, ob in enumerate(petals):
        fc = fcurves(ob).find('location',index=2)
        first, last = [round(x) for x in fc.range()]
        if i == len(petals)-1:
            # Wait until the moving base has actually arrived under the petal.
            delay=local_frame(s,23.92)-last
            for curve in fcurves(ob):
                if curve.data_path in ('location','rotation_euler'):
                    for key in curve.keyframe_points:
                        key.co.x+=delay
                        key.handle_left.x+=delay
                        key.handle_right.x+=delay
                    curve.update()
            first+=delay
            last+=delay
            endpoint = Vector([fcurves(ob).find('location',index=k).evaluate(last) for k in range(3)])
            ob.delta_location = Vector((-.73,-2.04,.482))-endpoint
        scale = tuple(ob.scale)
        hold = 27.3+.03*(i%7)
        keys(s,ob,'scale',[(10+(last-1)/24,scale),(hold,scale),(hold+1.6,(.001,)*3)])
        visible(s,ob,10+(first-1)/24,hold+1.7)
    return cart


def opening(intro, shot):
    # Use a frozen copy of the actual first body-frame tessera shells. Both
    # cameras see the same UVs, joints and bevel depth before the first loss.
    bpy.context.window.scene=shot
    shot.frame_set(1)
    graph=bpy.context.evaluated_depsgraph_get()
    old_names={o.name for o in bpy.data.collections['02 · 六区石壳'].objects}
    for ob in intro.objects:
        if ob.name.removeprefix('序 · ') in old_names:
            retired(ob)
    coll=collection(intro,'序曲 · 正文首帧石层')
    ikey=prop(intro,'展映 · 古代投影主灯')
    for ob in shot.objects:
        if '历史缺失区' not in ob or '脱落帧' not in ob:
            continue
        ev=ob.evaluated_get(graph)
        if ev.hide_render:
            continue
        copy=ob.copy()
        copy.name='序曲 · '+ob.name
        copy.animation_data_clear()
        copy.matrix_world=ev.matrix_world.copy()
        coll.objects.link(copy)
        ikey.light_linking.blocker_collection.objects.link(copy)
    assert len(coll.objects)==shot['展映·实体落片数']

    # Carry a single optical move through the join, settling on the lit wall
    # before the new silhouettes enter. End tangents at the join are zero.
    for sc in (intro,shot):
        camera=sc.camera
        beats=[(0,(-2.12,-3.92,2.83),(-1.89,0,2.49),83),
               (2.3,(-1.76,-4.42,2.81),(-1.49,0,2.49),75),
               (5.3,(-.37,-5.54,2.72),(-.46,0,2.44),59),
               (7.5,(.43,-6.38,2.73),(.34,0,2.32),49),
               (9.6,(.32,-7.74,2.68),(.09,0,1.98),38.5),
               (10.2,(.32,-7.74,2.68),(.09,0,1.98),38.5),
               (11.65,(.27,-8.05,2.63),(0,0,1.87),35)]
        for owner,field,values in [(camera,'location',[(t,p) for t,p,l,n in beats]),
                (camera,'rotation_euler',[(t,point_from(p,l)) for t,p,l,n in beats]),
                (camera.data,'lens',[(t,n) for t,p,l,n in beats]),
                (camera.data.dof.focus_object,'location',[(t,l) for t,p,l,n in beats])]:
            path=field
            for fc in fcurves(owner):
                if fc.data_path!=path:
                    continue
                for k in reversed(list(fc.keyframe_points)):
                    if k.co.x<=clock(sc,11.7):
                        fc.keyframe_points.remove(k)
            if field=='lens':
                # Blender disallows high-level insertion under a LIMITS modifier.
                # Insert into the original curve, keeping the tripod lens clamp.
                curve=fcurves(owner).find('lens')
                for t,value in values:
                    point=curve.keyframe_points.insert(clock(sc,t),value,options={'FAST'})
                    point.interpolation='BEZIER'
                    point.handle_left_type=point.handle_right_type='AUTO_CLAMPED'
                curve.update()
            else:
                keyed(sc,owner,field,values)
        if sc==shot:
            for fc in fcurves(camera):
                if fc.data_path=='rotation_euler':
                    for mod in list(fc.modifiers):
                        if mod.type=='NOISE':
                            fc.modifiers.remove(mod)
            remove_curves(camera,{'delta_location'})
            camera.delta_location=(0,0,0)


def aquila(s):
    # Recover the native effigy from the camp standard. The model's two wings,
    # head and perch keep the same metric scale in all three directions.
    emblem=s.objects['帝国 · 举起军旗']
    eagle=s.objects['帝国 · 展翼金鹰铸件']
    with np.load(LIB/'roman_marchingcamp_standardeagle_piece01_destruct01.npz') as source:
        v,faces=source['v'],source['t']
        chosen=faces[np.min(v[faces,2],axis=1)>1.755]
        x,y,z=v[np.unique(chosen)].T
    assert len(x)==len(eagle.data.vertices)
    xyz=np.column_stack((1.22*y,-1.22*x,(z-1.76)*1.22+.255))
    eagle.data.vertices.foreach_set('co',xyz.astype('f').ravel())
    eagle.data.update()
    eagle.rotation_euler.z=radians(20)
    staff=s.objects['帝国 · 鹰旗杆身']
    for v in staff.data.vertices:
        v.co.z=.325 if v.co.z>0 else -.88
    staff.data.update()
    ribbons=sorted((o for o in emblem.children if '尾带' in o.name),key=lambda o:o.name)
    for i,ob in enumerate(ribbons):
        if i not in (0,4):
            retired(ob)
        else:
            ob.scale=(.63,.74,.64)
            ob.location.z=-.10
    carrier=next(h for h in s.objects if h.get('settled') is not None and any('旗手' in o for o in solids(h)))
    # The carrier's travel supplies the entire standard translation; the local
    # animation is just the hand lifting it, with the foot of the pole clear.
    follow=object_in(emblem.users_collection[0],'鹰旗 · 随旗手步伐')
    c=follow.constraints.new('COPY_LOCATION')
    c.target=carrier
    emblem.parent=follow
    track(s,emblem,'location',[(t,(-.28,-.23,z)) for t,z in
          [(56,.96),(62,.98),(64.35,1.00),(65.0,1.04),(66.15,1.28),(66.95,1.39),(72.15,1.39)]])
    track(s,emblem,'rotation_euler',[(56,(.035,-.13,-.06)),(63.5,(.025,-.09,-.03)),
          (66.7,(0,0,0)),(72.15,(0,0,0))])
    for h in (h for h in s.objects if h.get('settled') is not None):
        rig=next(o for o in h.children if o.type=='ARMATURE')
        for tr in rig.animation_data.nla_tracks:
            for strip in tr.strips:
                if 'walk' in strip.name:
                    for k in strip.fcurves.find('strip_time').keyframe_points:
                        k.interpolation='LINEAR'
        for ob in solids(h):
            if ob.get('source')=='roman_early_scutum':
                track(s,ob,'delta_location',[(57,(0,0,0)),(64.58,(0,.008,.015)),
                      (65.34,(0,-.012,-.049)),(66.15,(0,-.01,-.044)),(71.8,(0,-.01,-.044))])
    return eagle



def stage_light(intro,s,cart):
    for sc in (intro,s):
        key=prop(sc,'展映 · 古代投影主灯')
        track(sc,key.data,'color',[(0,(1,.97,.94)),(11,(1,.99,.96)),(22.8,(1,.99,.96)),(29,(1,1,1))])
        track(sc,key.data,'temperature',[(0,4450),(7.8,4170),(10.5,3750),(14,3380),(20.5,3500),
              (23.4,3350),(27.9,3200),(29.5,7500),(36.4,7500),(39.7,6100),(42.2,4370),
              (45.4,3390),(49.3,3570),(53,3730),(55.7,3830),(58.3,4720),(62.2,6250),(76.5,6500)])
    key=prop(s,'展映 · 古代投影主灯')
    # The unlit sculpture stays on its pedestal during the light handoff.
    # Remove the old 0.32-second trip across the stage.
    for field in ('location','rotation_euler'):
        for fc in fcurves(key):
            if fc.data_path!=field:
                continue
            for k in reversed(list(fc.keyframe_points)):
                if local_frame(s,36.2)<=k.co.x<=local_frame(s,64.81):
                    fc.keyframe_points.remove(k)
    path=[(36.3,(-1.45,-7.51,1.27),(0,0,1.78)),(38.5,(-2.35,-7.24,1.43),(.11,0,1.74)),
          (40.6,(-2.72,-7.12,1.36),(.18,0,1.72)),(43.5,(-.55,-7.60,1.10),(0,0,1.75)),
          (54.8,(-.55,-7.60,1.10),(0,0,1.75)),(58.6,(.14,-7.65,1.02),(-.04,0,1.70)),
          (62.8,(.42,-7.65,.92),(-.04,0,1.70)),(64.8,(.32,-7.65,.90),(-.04,0,1.70))]
    keys(s,key,'location',[(t,p) for t,p,l in path])
    keys(s,key,'rotation_euler',[(t,point_from(p,l)) for t,p,l in path])
    # The foreign throne is already at rest as the incense reveals its owner.
    # The shadow and its fixed censer leave together when the legion arrives.
    foreign=prop(s,'展映 · 王庭 · 台标')
    remove_curves(foreign,{'location'})
    foreign.location=(0,0,0)
    for ob in (o for o in s.objects if '硝烟与熏香 · 连续涡团' in o.name):
        for fc in fcurves(ob):
            if fc.data_path!='location':
                continue
            coord=fc.evaluate(local_frame(s,57.9))
            for pt in fc.keyframe_points:
                if pt.co.x>local_frame(s,57.9):
                    dy=coord-pt.co.y
                    pt.co.y+=dy
                    pt.handle_left.y+=dy
                    pt.handle_right.y+=dy
            fc.update()
    smoke=bpy.data.materials['战烟转炉烟 · 非均匀体密度'].node_tree
    density=next(n.inputs['To Max'] for n in smoke.nodes if n.type=='MAP_RANGE'
                 and n.inputs['To Min'].default_value<.01)
    for fc in fcurves(smoke):
        if fc.data_path==density.path_from_id('default_value'):
            fc.keyframe_points.clear()
    keys(s,density,'default_value',[(48.7,0),(49.15,.15),(49.8,.68),(50.35,.63),
         (50.95,.31),(51.75,.15),(57.3,.15),(59.6,.02)])
    # A few distant birds have room to cross the same wall. Their wing actions
    # remain native; their bodies never pass close enough to shutter the lamp.
    for ob in (o for o in s.objects if '渡鸦 · 翻翼' in o.name):
        j=int(ob.name.split()[-1])
        if j not in (2,8,15,19):
            retired(ob)
            continue
        t={2:36.9,8:38.0,15:39.1,19:44.8}[j]
        z=2.65+.13*(j%3)
        track(s,ob,'location',[(t,(-5.2,-1.48,z)),(t+1.6,(-.8,-1.40,z+.16)),(t+3.7,(5.3,-1.25,z+.12))])
        ob.scale=(.15,)*3
        visible(s,ob,t,t+3.7)

    data=key.data.copy()
    data.name='缓歌 · 廊口借光'
    lamp=object_in(key.users_collection[0],'缓歌 · 廊口借光',data)
    constraint=lamp.constraints.new('COPY_TRANSFORMS')
    constraint.target=key
    primary=key.light_linking.blocker_collection
    second=bpy.data.collections.new('缓歌 · 廊口光遮挡')
    lamp.light_linking.blocker_collection=second
    lamp.light_linking.receiver_collection=key.light_linking.receiver_collection
    court_meshes=set(solids(foreign))
    # These actors only stand in the incoming corridor light. All other
    # surfaces continue receiving light as the two intensities trade places.
    romans={o for h in s.objects if h.get('settled') is not None for o in solids(h)}
    romans.update(solids(s.objects['帝国 · 举起军旗']))
    riders={o for h in s.objects if h.name.startswith('战马与伙伴骑兵') and h.type=='EMPTY' for o in solids(h)}
    riders.update(solids(s.objects['坠骑 · 离鞍轨迹']))
    riders.update(o for o in s.objects if o.get('source')=='roman_pilum_heavy' and o.parent is None)
    field=[o for o in s.objects if o.name.startswith('展映 · 枪阵 ') and o.type=='EMPTY']
    warriors={o for h in field for o in solids(h)}
    warriors.update(solids(s.objects['叙利亚战象']))
    winter={o for o in s.objects if '展映立像 ·' in o.name or '附着雪壳' in o.name or '松雪外层' in o.name}
    battle_only={o for o in s.objects if o.name.startswith((
                 '展映 · 折矛 ·','展映 · 断矛 ·','展映 · 裂盾 ·'))}
    blocked=winter|warriors|romans|riders|battle_only
    for ob in list(primary.objects):
        if ob not in blocked:
            second.objects.link(ob)
        if ob in court_meshes:
            primary.objects.unlink(ob)
    for ob in solids(cart):
        if ob.name not in primary.objects:
            primary.objects.link(ob)
    for lamp_data in (key.data,data):
        # Light datablocks can share their original Blender action.
        remove_curves(lamp_data,{'energy'})
    base=[(0,2800),(8,3150),(10,2980),(13,3100),(20,3100),(23.3,4050),(27.5,4130),
          (29.3,3370),(34,3370),(39,3430),(43,3230),(48.7,3450),(51.3,2990),(56,3040),
          (60.2,3490),(64.8,3820),(68.05,3820),(69.2,3750),(69.92,2900),(70.65,1040),
          (71.25,0),(76.5,0)]
    keyed(s,key.data,'energy',base)
    total=fcurves(key.data).find('energy')
    frames=sorted(set([1,*range(1,s.frame_end+1,3),s.frame_end,
           *(local_frame(s,t) for t in (37.3,40.42,41.2,42.9,48.85,51.32,56.5,59.75,71.25))]))
    a=[];b=[]
    for f in frames:
        t=10+(f-1)/24
        mix=(ease(37.3,40.42,t)-ease(41.2,42.9,t)+ease(48.85,51.32,t)-ease(56.5,59.75,t))
        v=total.evaluate(f)
        a.append((f,v*(1-mix)))
        b.append((f,v*mix))
    for lamp_data,points in ((key.data,a),(data,b)):
        remove_curves(lamp_data,{'energy'})
        keyframes(lamp_data,'energy',points)
    # Match the end of the introduction to the first body-frame energy.
    keyed(intro,prop(intro,'展映 · 古代投影主灯').data,'energy',[(9.64,2980),(10.2,2980)])


def sound_clock(edit):
    edit.timeline_markers.clear()
    for t,text in [(0,'器乐序曲 · 看清完整壁画'),(10,'原唱引子 · 廊下第一步'),
         (11.2,'昨日黄土送白骨 · 六肩抬棺'),(17.2,'今宵红灯帐底卧鸳鸯 · 仪车拥立'),
         (19.92,'桂冠落在发际'),(20.13,'礼毕落花'),(23.2,'金满箱 银满箱 · 吊立骑像'),
         (27,'四蹄落座 · 工匠卸梁'),(29.2,'如何两鬓又成霜 · 雪积铜像'),
         (35.2,'器乐间奏 · 留看雪檐'),(41.2,'乱哄哄 · 枪阵进光'),(44,'你方唱罢 · 象入枪阵'),
         (47.2,'我登场 · 三骑过墙'),(48.67,'第三骑离鞍'),(50.2,'反认他乡是故乡 · 弃盔换冠'),
         (56.2,'甚荒唐 · 停杯回首'),(59.2,'到头来 都是为他人 · 罗马方盾逼近'),
         (65.2,'作嫁衣裳 · 扶杆举鹰'),(68.4,'尾奏 · 古光移上馆顶'),(72.5,'残画独留'),(75.1,'闭馆')]:
        edit.timeline_markers.new(text,frame=master_frame(edit,t))
    for st in edit.sequence_editor.strips:
        if st.type=='SOUND' and st.channel!=1 and st.volume>0:
            st.volume*=.60


def validate(s,intro,edit,eagle):
    strip=next(st for st in edit.sequence_editor.strips if st.type=='SOUND' and st.channel==1)
    assert strip.sound.packed_file and (strip.frame_final_start,strip.frame_final_end)==(1,1837)
    assert edit.frame_end==1836 and edit.render.fps==24
    bpy.context.window.scene=s
    key=prop(s,'展映 · 古代投影主灯')
    alt=s.objects['缓歌 · 廊口借光']
    print('SHELLS',s['展映·各区首末脱落帧'][:],flush=True)
    for t in (16.8,18.75,19.92,20.8):
        s.frame_set(local_frame(s,t))
        dg=bpy.context.evaluated_depsgraph_get()
        crown=s.objects['桂冠 · 叶尖'].evaluated_get(dg)
        head=s.objects['桂冠 · 发际'].evaluated_get(dg)
        assert not crown.hide_render and not crown.visible_camera and crown.visible_shadow
        assert all(ob.evaluated_get(dg).hide_render for ob in solids(s.objects['展映 · 继业者之王']))
        print('CROWN',t,list(crown.matrix_world.translation),list(head.matrix_world.translation),flush=True)
    s.frame_set(local_frame(s,67.4))
    dg=bpy.context.evaluated_depsgraph_get()
    eye=s.camera.evaluated_get(dg)
    light=key.evaluated_get(dg).matrix_world.translation
    ev=eagle.evaluated_get(dg)
    uvs=[]
    for vert in ev.data.vertices:
        p=ev.matrix_world@vert.co
        wall=light+(p-light)*(-light.y/(p.y-light.y))
        uvs.append(world_to_camera_view(s,eye,wall)[:2])
    uv=np.asarray(uvs)
    width=np.ptp(uv[:,0])
    print('EAGLE',width,uv.min(0).tolist(),uv.max(0).tolist(),flush=True)
    assert .085<width<.205 and np.min(uv)>.003 and np.max(uv)<.997
    for t in (16.9,17.1,21,22.5,38.5,40.85,41.2,42.7,49.7,51.5,56.5,58.5,59.8,67.4):
        s.frame_set(local_frame(s,t))
        dg=bpy.context.evaluated_depsgraph_get()
        values=[l.evaluated_get(dg).data.energy for l in (key,alt)]
        assert sum(values)>2700
        if 40.83<t<=41.20:
            assert values[0]<1
        print('STAGE_LIGHT',t,*[round(k) for k in values],flush=True)
    cameras=[]
    for stage,f in ((intro,240),(s,1)):
        bpy.context.window.scene=stage
        stage.frame_set(f)
        ev=stage.camera.evaluated_get(bpy.context.evaluated_depsgraph_get())
        cameras.append(np.r_[np.array(ev.matrix_world).ravel(),ev.data.lens])
    assert np.max(np.abs(cameras[0]-cameras[1]))<.0001, '序曲与正文机位或焦距跳变'
    poses=[]
    for t in (22.1,26,29.3,33.7,36,39.5):
        s.frame_set(local_frame(s,t))
        ev=s.camera.evaluated_get(bpy.context.evaluated_depsgraph_get())
        poses.append(np.r_[np.array(ev.matrix_world).ravel(),ev.data.lens])
    assert np.max(np.ptp(poses,axis=0))<1e-4
    assert s.objects['桂冠 · 叶尖'].name in key.light_linking.blocker_collection.objects
    print('CHECKED_SONG_CLOCK_AND_TRIPOD',flush=True)


def main():
    assert Path(bpy.data.filepath).resolve()==BASE and OUTPUT.drive.upper()=='D:'
    bpy.context.preferences.filepaths.temporary_directory=str(TMP)
    edit=bpy.data.scenes['总剪辑']
    s=bpy.data.scenes['壁画与铁影']
    intro=bpy.data.scenes['序曲 · 完整壁画']
    for sc in (intro,s,edit):
        sc.render.filepath=str(RT/'frames'/'缓歌加冕版')+'/'
    bpy.context.window.scene=s
    cart=procession(s)
    opening(intro,s)
    eagle=aquila(s)
    stage_light(intro,s,cart)
    sound_clock(edit)
    validate(s,intro,edit,eagle)
    for sc in (intro,s,edit):
        sc.frame_set(1)
    bpy.context.window.scene=edit
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT),compress=True)
    print('SAVED_REEDIT',OUTPUT,flush=True)


if __name__=='__main__':
    main()
