"""缓歌版的分场修改和全片摄影。用 Blender 读回本版可直接重做非渲染核对。"""
from pathlib import Path
import sys,json,hashlib
import bpy
import numpy as np
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0,str(Path(__file__).resolve().parent))
from 共用 import ROOT,RT,TMP,CHECK,digest
from 缓歌复剪 import prop,solids
from 展映共用 import local_frame,master_frame
from 展映战阵器物 import Stage
from 展映封装 import save_json
import 加冕与灯塔 as court
import 撤架与对垒 as staging
import 复排光影 as photo

BASE=ROOT/'壁画铁影·好了歌（缓歌加冕版）.blend'
OUTPUT=ROOT/'壁画铁影·好了歌（双阵与灯塔）.blend'

def marks(edit,s,hero):
    cues=[(15.20,'仪车入光 · 花雨已起'),(17.2,'今宵红灯 · 双枝桂冠与街旁欢庆'),
          (20.13,'举臂应和 · 花雨不断'),(23.2,'金满箱 银满箱 · 台基与架影'),
          (23.67,'本地木架自地面成形'),(27,'原位骑像完整显现'),(27.96,'固定架影渐隐'),
          (29.2,'两鬓成霜 · 初雪承在铜像上'),(32.92,'架影隐尽 · 留看积雪'),
          (36.6,'风雪间奏 · 首区石层风化'),(41.2,'乱哄哄 · 左右枪阵相向'),(43.35,'两军刺击收枪'),
          (10+(hero['象牙接触正文帧']-1)/24,'战象扬首 · 前排离地'),(50.2,'反认他乡 · 法罗斯灯塔与双冠'),
          (65.2,'作嫁衣裳 · 军团举鹰')]
    for t,name in cues:
        f=master_frame(edit,t)
        for m in list(edit.timeline_markers):
            if m.frame==f:edit.timeline_markers.remove(m)
        edit.timeline_markers.new(name,frame=f)
    for strip in edit.sequence_editor.strips:
        if strip.type=='SOUND' and strip.channel!=1 and master_frame(edit,23.2)<=strip.frame_final_start<master_frame(edit,36):
            if any(sound in strip.name for sound in ('行军','木杆','石裂')):
                strip.mute=True
    s['复排']='双枝桂冠、十二人应和、本地木架自行成形与隐去、左右对垒、战象掀起枪兵、法罗斯远景、军团野战鹰旗'

def build(s,intro,edit):
    assert Path(bpy.data.filepath).resolve()==BASE
    for sc in (s,intro,edit):sc.render.filepath=str(RT/'frames'/'双阵与灯塔')+'/'
    for sc in (intro,s):
        bpy.context.window.scene=sc
        photo.room(sc)
    photo.surfaces();photo.bier(s)
    stage=Stage(s,prop(s,'展映 · 古代投影主灯'));stage.coll.name='复排 · 两军与城市仪仗'
    print('BUILD_WREATH',flush=True)
    court.laurels(s,stage);court.cheers(s,stage);court.petals(s,stage)
    print('BUILD_TIMBER',flush=True)
    rods,figure=staging.scaffold(s);staging.weather(s)
    print('BUILD_RANKS',flush=True)
    unit=staging.opposing(s);hero=staging.thrown(s,unit,stage)
    print('BUILD_PHAROS_AQUILA',flush=True)
    court.egypt(s,stage);court.aquila(s,stage)
    staging.scaffold_light(s,stage.light,rods,figure)
    marks(edit,s,hero)
    for sc in (s,intro,edit):sc.frame_set(1)
    bpy.context.window.scene=edit;bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT),compress=True)
    print('SAVED',OUTPUT,flush=True)

def audit_scaffold(s,key,vertices):
    rods=staging.scaffold_parts(s)
    assert len(rods)==11 and all(o['原架构件'] for o in rods)
    # Compare vertex positions and the complete ordered face loops to the source
    # blend on disk, independently of the objects saved by the build script.
    def mesh_digest(mesh):
        sha=hashlib.sha256()
        for elems,attr,n,kind in ((mesh.vertices,'co',3,'f4'),(mesh.loops,'vertex_index',1,'i4'),
                                  (mesh.polygons,'loop_total',1,'i4')):
            raw=np.empty(len(elems)*n,dtype=kind);elems.foreach_get(attr,raw);sha.update(raw.tobytes())
        return sha.digest()
    names=[o.data.name for o in rods]
    with bpy.data.libraries.load(str(BASE),link=False) as (src,dst):
        assert set(names)<=set(src.meshes)
        dst.meshes=names
    assert all(mesh_digest(o.data)==mesh_digest(original) for o,original in zip(rods,dst.meshes))
    before=s.objects['架内 · 骑像显出前的光'];after=s.objects['架内 · 透过木架的光']
    bronze=prop(s,'亚历山大与布西发拉斯')
    assert bronze.name in key.light_linking.blocker_collection.objects and bronze.name in after.light_linking.blocker_collection.objects
    assert bronze.name not in before.light_linking.blocker_collection.objects
    assert all(o.name in key.light_linking.blocker_collection.objects and o.name in before.light_linking.blocker_collection.objects
               and o.name not in after.light_linking.blocker_collection.objects for o in rods)
    assert before.light_linking.receiver_collection==after.light_linking.receiver_collection==key.light_linking.receiver_collection
    crew=[ob for root in staging.CREWS for ob in solids(s.objects[root])]
    piers=[o for o in s.objects if o.type=='MESH' and o.name.startswith(('希腊凹槽立柱','柱座'))]
    reference=s.objects['脚手架 · 光照过渡']
    clearance=100.;pier_clearance=100.;power_error=0;poses={};fades=[];reveals=[]
    for f in range(local_frame(s,22),local_frame(s,36)+1):
        s.frame_set(f);dg=bpy.context.evaluated_depsgraph_get()
        assert all(o.evaluated_get(dg).hide_render for o in crew)
        lights=[lamp.evaluated_get(dg) for lamp in (key,before,after)]
        for lamp in lights[1:]:
            assert np.max(abs(np.asarray(lights[0].matrix_world)-np.asarray(lamp.matrix_world)))<1e-5
            for field in ('temperature','spot_size','shadow_soft_size'):
                assert abs(getattr(lights[0].data,field)-getattr(lamp.data,field))<1e-4
        total=reference.evaluated_get(dg)['主光总功率']
        assert total>0
        main,pre,post=(lamp.data.energy for lamp in lights)
        power_error=max(power_error,abs(main+pre+post-total)/total)
        if local_frame(s,24.54)<=f<=local_frame(s,27):
            reveals.append((main+post)/total)
        if local_frame(s,27.96)<=f<=local_frame(s,32.92):
            fades.append((main+pre)/total)
        if local_frame(s,23.86)<=f:
            basis=np.asarray(bronze.evaluated_get(dg).matrix_world)
            assert np.allclose(poses.setdefault('bronze',basis.copy()),basis,atol=1e-5)
        bounds=[]
        for pier in piers:
            pts=vertices(pier,dg);bounds.append((pts.min(0),pts.max(0)))
        for ob in rods:
            ev=ob.evaluated_get(dg)
            if ev.hide_render:continue
            # During formation each part grows at its original socket. Once
            # complete the entire assembled pose holds even as its shadow clears.
            assembled=np.asarray(ob['缓歌版装配矩阵']).reshape(4,4)
            assert np.max(abs(np.asarray(ev.location)-assembled[:3,3]))<1e-4
            if f>=local_frame(s,26.50):
                assert np.max(abs(np.asarray(ev.matrix_basis)-assembled))<2e-4
            pts=vertices(ob,dg);lo,hi=pts.min(0),pts.max(0)
            clearance=min(clearance,float(-hi[1]))
            for a,b in bounds:
                pier_clearance=min(pier_clearance,float(np.linalg.norm(np.maximum(0,np.maximum(a-hi,lo-b)))))
    assert reveals[0]<.001 and reveals[-1]>.999 and np.diff(reveals).min()>=-1e-6 and np.diff(reveals).max()<.04
    assert fades[0]>.999 and fades[-1]<.001 and np.diff(fades).max()<=1e-6 and -np.diff(fades).min()<.035
    assert power_error<1e-5 and len(piers)==4 and clearance>1 and pier_clearance>.15
    first=min(o['脱落帧'] for o in s.objects if '脱落帧' in o)
    return {'底本':BASE.name,'与底本网格一致的构件数':len(rods),'滑轮来源':next(o['游戏包'] for o in rods if '木绞轮' in o.name),
            '操作工可见数':0,'生长起止秒':[23.67,26.5],'骑像原位显出秒':[24.54,27.0],'架影渐退秒':[27.96,32.92],
            '退影单帧遮光占比最大变化':round(float(-np.diff(fades).min()),4),'总光功率相对偏差上限':round(power_error,8),
            '距壁面最小间距米':round(clearance,3),'两侧柱身和柱座净距下限米':round(pier_clearance,3),
            '最早墙片松脱秒':round(10+(first-1)/24,3),'架影隐尽到首个可见细裂间隔秒':round((first-14-local_frame(s,32.92))/24,3)}

def audit(s,intro,edit):
    bpy.context.window.scene=s
    def frame(sec):
        s.frame_set(local_frame(s,sec));return bpy.context.evaluated_depsgraph_get()
    def vertices(ob,dg):
        e=ob.evaluated_get(dg);m=np.array(e.matrix_world)
        vs=np.empty(len(e.data.vertices)*3,dtype='f');e.data.vertices.foreach_get('co',vs)
        return vs.reshape(-1,3)@m[:3,:3].T+m[:3,3]
    def palm(rig,side,dg):
        r=rig.evaluated_get(dg);h=r.pose.bones['bn_'+side+'hand']
        fingers=[b.matrix.translation for b in r.pose.bones if b.name.startswith(h.name) and b.name.endswith('1')]
        return r.matrix_world@h.matrix.translation.lerp(sum(fingers,Vector())/len(fingers),.8)
    key=prop(s,'展映 · 古代投影主灯')
    def screen(points,dg):
        cam=s.camera.evaluated_get(dg)
        return np.array([world_to_camera_view(s,cam,Vector(p))[:2] for p in points])
    def shadow(ob,dg,include_floor=False):
        light=np.array(key.evaluated_get(dg).matrix_world.translation);v=vertices(ob,dg)
        direction=v-light
        hit=-light[1]/direction[:,1]
        if include_floor:
            floor=np.divide(.004-light[2],direction[:,2],where=direction[:,2]<0,out=np.full(len(v),np.inf))
            hit=np.minimum(hit,floor)
        return screen(light+direction*hit[:,None],dg)
    report={}
    soundtrack=next(st for st in edit.sequence_editor.strips if st.type=='SOUND' and st.channel==1)
    assert soundtrack.sound.packed_file and (soundtrack.frame_final_start,soundtrack.frame_final_end)==(1,1837)
    assert edit.frame_start==1 and edit.frame_end==1836 and edit.render.fps/edit.render.fps_base==24
    picture=sorted((st for st in edit.sequence_editor.strips if st.type=='SCENE' and not st.mute),
                   key=lambda st:st.frame_final_start)
    assert [(st.scene,st.frame_final_start,st.frame_final_end) for st in picture]==[(intro,1,241),(s,241,1837)]
    work_sounds=[st for st in edit.sequence_editor.strips if st.type=='SOUND' and st.channel!=1
                 and master_frame(edit,23.2)<=st.frame_final_start<master_frame(edit,36)
                 and any(sound in st.name for sound in ('行军','木杆','石裂'))]
    assert all(st.mute for st in work_sounds)
    report['总剪辑']={'帧数':1836,'秒':76.5,'帧率':edit.render.fps,'原唱':soundtrack.sound.name,
                     '自行生架至雪满期间静音的旧动作音效':[st.name for st in work_sounds]}
    joins=[];light_joins=[]
    for sc,f in ((intro,240),(s,1)):
        bpy.context.window.scene=sc;sc.frame_set(f);dg=bpy.context.evaluated_depsgraph_get()
        c=sc.camera.evaluated_get(dg);joins.append(np.r_[np.array(c.matrix_world).ravel(),c.data.lens])
        graze=prop(sc,'掠墙光').light_linking.receiver_collection.objects
        assert prop(sc,'庞贝斑驳底坯层').name in graze
        assert any('脱落石壳' in o.name and not o.evaluated_get(dg).hide_render for o in graze)
        assert any('磨损石板' in o.name for o in graze) and not any('凹槽立柱' in o.name for o in graze)
        beam=prop(sc,'展映 · 古代投影主灯').evaluated_get(dg)
        light_joins.append((beam.matrix_world.translation.copy(),beam.matrix_world.to_quaternion(),beam.data.temperature))
    assert np.max(abs(joins[1]-joins[0]))<1e-4
    loc_a,rot_a,temp_a=light_joins[0];loc_b,rot_b,temp_b=light_joins[1]
    assert (loc_a-loc_b).length<.035 and rot_a.rotation_difference(rot_b).angle<.006 and abs(temp_a-temp_b)<5
    cc=[]
    for t in (22.1,25,28.9,32.3,35.0,39.7):
        d=frame(t);cam=s.camera.evaluated_get(d);cc.append(np.r_[np.array(cam.matrix_world).ravel(),cam.data.lens])
    assert np.ptp(cc,axis=0).max()<1e-4
    d=frame(14)
    viewport=screen([(-3,0,.18),(3,0,.18),(-3,0,3.91),(3,0,3.91)],d)
    feet=[];lamp=np.array(key.evaluated_get(d).matrix_world.translation)
    for body in solids(s.objects['王柩 · 六肩承重'].parent):
        if body.get('source')!='roman_skin1_shape1' or body.evaluated_get(d).hide_render:continue
        assert body.visible_shadow and not body.visible_camera and body.name in key.light_linking.blocker_collection.objects
        positions=vertices(body,d);sole=positions[np.argmin(positions[:,2])];feet.append(sole)
        # The ray through each planted sole meets the floor before it can
        # reach the wall. Rays through the same bearer's head reach the wall.
        z=lamp[2]+(positions[:,2]-lamp[2])*(-lamp[1]/(positions[:,1]-lamp[1]))
        assert z.min()<0 and z.max()>.8
    foot_uv=screen(feet,d)
    assert len(feet)==6 and np.min(foot_uv[:,1])>.08 and np.all((foot_uv>0)&(foot_uv<1))
    report['送葬摄影']={'画布宽度占比':round(float(np.ptp(viewport[:,0])),3),
                      '壁画底沿距画底比例':round(float(np.min(viewport[:,1])),3),
                      '14秒六名抬棺者落脚点距画底比例':[round(float(x),3) for x in (foot_uv[:,1].min(),foot_uv[:,1].max())],
                      '主光锥角度':round(float(np.rad2deg(key.evaluated_get(d).data.spot_size)),1),'雕像定机':True}
    head=s.objects['继位者'];hair=next(o for o in solids(head) if o.get('source')=='roman_hair_grey_01')
    crown=s.objects['trecc_laurel_hd_01_pilos_v1'];giver=next(o for o in s.objects['执冠人'].children if o.type=='ARMATURE')
    d=frame(20.12);w=np.ptp(vertices(crown,d)[:,0]);hw=np.ptp(vertices(hair,d)[:,0]);ratio=w/hw
    e=[]
    for t in np.arange(17.35,19.97,.15):
        d=frame(float(t))
        for side in ('left','right'):
            anchor=s.objects['授冠 · '+side].evaluated_get(d).matrix_world.translation;e.append((palm(giver,side,d)-anchor).length)
    count=5+sum('身份' in o for o in s.objects)
    d=frame(18.88)
    crown_gap=shadow(crown,d)[:,1].min()-shadow(hair,d)[:,1].max()
    petals=[o for o in s.objects if '开始飘落秒' in o];air=[];in_view=[]
    for f in range(local_frame(s,17.2),local_frame(s,23.2)+1):
        t=10+(f-1)/24;s.frame_set(f);dg=bpy.context.evaluated_depsgraph_get()
        falling=[o for o in petals if o['开始飘落秒']<=t<o['落地秒']]
        air.append(len(falling))
        uv=screen([o.evaluated_get(dg).matrix_world.translation for o in falling if o.visible_camera],dg)
        in_view.append(int(np.all((uv>0)&(uv<1),axis=1).sum()))
    last_petal=max(petals,key=lambda p:p['落地秒'])
    assert last_petal.get('落在台基') and last_petal.visible_shadow
    d=frame(last_petal['落地秒']);lip=vertices(prop(s,'须弥座第3层'),d)
    resting=last_petal.evaluated_get(d).matrix_world.translation
    assert lip[:,0].min()<resting.x<lip[:,0].max() and 0<resting.y-lip[:,1].min()<.12
    assert abs(resting.z-lip[:,2].max())<.006
    report['加冕']={'冠宽米':round(float(w),3),'头发宽米':round(float(hw),3),'冠头宽度比':round(float(ratio),3),
                  '托冠留缝占画高':round(float(crown_gap),4),'托冠双掌最大偏差米':round(max(e),6),
                  '观礼人数':count,'花瓣数':len(petals),'整句每帧最少在落花瓣':min(air),'画幅内最少在落花瓣':min(in_view),
                  '收尾花瓣落在台基前沿秒':round(last_petal['落地秒'],2)}
    assert 1.01<ratio<1.34 and crown_gap>.001 and max(e)<.036 and count==12 and min(air)>=4 and min(in_view)>0,report['加冕']
    report['脚手架']=audit_scaffold(s,key,vertices)
    report['墙面']={'六区首末松脱秒':[round(10+(v-1)/24,3) for v in s['展映·各区首末脱落帧']],
                  '最后一块碎片首次碰地秒':round(10+(s['展映·末次接触帧']-1)/24,3)}
    bronze=prop(s,'亚历山大与布西发拉斯')
    snow=prop(s,'松雪外层')
    assert snow.parent==bronze and bronze.visible_shadow and not bronze.visible_camera
    heights=[];sculpture=[]
    for t in (29.,30.75,32.25,34.88,36.):
        dg=frame(t);heights.append(float(vertices(snow,dg)[:,2].max()))
        sculpture.append(np.array(bronze.evaluated_get(dg).matrix_world))
    snow_rise=heights[-1]-heights[0]
    assert np.all(np.diff(heights)>0) and snow_rise>.045 and np.ptp(sculpture,axis=0).max()<1e-4
    report['骑像积雪']={'检查时段秒':[29,36],'铜像位姿固定':True,'雪壳最高点升高米':round(snow_rise,3)}
    hero=next(h for h in s.objects if '象牙接触正文帧' in h)
    body=next(o for o in solids(hero) if o.get('source')=='roman_skin1_shape1')
    hit=hero['象牙接触正文帧'];end=hero['触地正文帧'];height=[];endmin=None
    for f in range(hit,end+8):
        s.frame_set(f);dg=bpy.context.evaluated_depsgraph_get();z=vertices(body,dg)[:,2].min()
        height.append(float(z))
        if f==end:endmin=z
    ranks=[o for o in s.objects if '进场侧' in o]
    opposing={}
    for side in ('左','右'):
        d=frame(43.52);r=[h for h in ranks if h['进场侧']==side]
        vec=[o for h in r for o in solids(h) if '萨里沙 · ' in o.name and o.parent_type=='BONE']
        dirs=[(o.evaluated_get(d).matrix_world.to_quaternion()@Vector((1,0,0))).x for o in vec]
        assert len(r)==len(dirs)==12 and min((1 if side=='左' else -1)*n for n in dirs)>.75
        opposing[side]=len(r)
    report['对垒']={'两阵人数':opposing,'象牙接触秒':10+(hit-1)/24,'相交面片对':hero['接触相交面片对'],
                 '腾空时人体最低点峰值米':round(max(height),3),'落地帧皮肤最低点米':round(float(endmin),4)}
    assert max(height)>1.1 and -.015<endmin<.025
    alt=s.objects['缓歌 · 廊口借光'];d=frame(55.3)
    tower=prop(s,'法罗斯灯塔');crown2=prop(s,'异乡 · 埃及双王冠')
    tw=shadow(tower,d,True);roy=shadow(crown2,d)
    assert tower.name in alt.light_linking.blocker_collection.objects and tower.name not in key.light_linking.blocker_collection.objects
    assert all(o.evaluated_get(d).hide_render for o in solids(s.objects['展映 · 棕榈 · 植株']))
    assert np.all((tw>.01)&(tw<.98)) and np.all((roy>0)&(roy<1))
    assert np.min(tw[:,0])>np.max(roy[:,0])+.08
    report['埃及']={'灯塔游戏原模':tower['来源'],'灯塔与双冠投影间隔占画宽':round(float(tw[:,0].min()-roy[:,0].max()),3),
                  '双冠高度米':round(float(np.ptp(vertices(crown2,d)[:,2])),3)}
    eagle=s.objects['帝国 · 展翼金鹰铸件']
    carrier=next(o for o in s.objects if o.get('settled') is not None and any('旗手' in m for m in solids(o)))
    rig=next(o for o in carrier.children if o.type=='ARMATURE')
    pila=[o for h in s.objects if h.get('settled') is not None for o in solids(h) if o.get('source')=='roman_pilum_heavy']
    axes={}
    for f in range(local_frame(s,59.2),local_frame(s,65.2)+1):
        s.frame_set(f);dg=bpy.context.evaluated_depsgraph_get()
        for p in pila:
            ev=p.evaluated_get(dg)
            if not ev.hide_render:
                axis=ev.matrix_world.to_quaternion()@Vector((1,0,0))
                axes.setdefault(p.name,[]).append(axis.normalized())
    swing=max(axis.angle(row[0]) for row in axes.values() for axis in row)
    assert np.rad2deg(swing)<.5
    report['军列行进']={'持标枪人数':len(axes),'59.2至65.2秒标枪轴最大转角度':round(float(np.rad2deg(swing)),4)}
    dif=[];margin=[];held=None;err=[]
    for f in range(local_frame(s,56.8),local_frame(s,72.1)+1):
        s.frame_set(f);dg=bpy.context.evaluated_depsgraph_get()
        err.append((palm(rig,'right',dg)-s.objects['鹰旗 · 掌纹落处'].evaluated_get(dg).matrix_world.translation).length)
        if not local_frame(s,64.85)<=f<=local_frame(s,68.1):continue
        bb=shadow(eagle,dg);x0,y0=bb.min(0);x1,y1=bb.max(0)
        margin.append(min(x0,y0,1-x1,1-y1))
        for p in pila:
            if p.evaluated_get(dg).hide_render:continue
            pp=shadow(p,dg);pp=pp[pp[:,1]>=y0-.015]
            if len(pp):dif.append(max(pp[:,0].min()-x1,x0-pp[:,0].max()))
        if f>=local_frame(s,67):held=(x1-x0,1-y1)
    report['鹰旗']={'原模':eagle['来源'],'举稳鹰徽占画宽':round(float(held[0]),3),'举稳顶边留白比例':round(float(held[1]),3),
                  '举旗期间各标枪到鹰徽横向最小净空比例':round(float(min(dif)),4),
                  '掌杆核对帧数':len(err),'掌心至杆握点最大偏差米':round(max(err),6)}
    assert min(margin)>.045 and min(dif)>.003 and max(err)<.005,report['鹰旗']
    report['工程SHA256']=digest(OUTPUT);report['核对方式']='从保存的 Blender 工程求值，本轮未渲染'
    save_json(CHECK/'双阵与灯塔·工程核对.json',report)
    print(json.dumps(report,ensure_ascii=False),flush=True)

if __name__=='__main__':
    bpy.context.preferences.filepaths.temporary_directory=str(TMP)
    s=bpy.data.scenes['壁画与铁影'];intro=bpy.data.scenes['序曲 · 完整壁画'];edit=bpy.data.scenes['总剪辑']
    if Path(bpy.data.filepath).resolve()==BASE:build(s,intro,edit)
    elif Path(bpy.data.filepath).resolve()==OUTPUT:audit(s,intro,edit)
    else:raise ValueError(bpy.data.filepath)
