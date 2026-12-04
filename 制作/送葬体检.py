"""Check the evaluated director's cut without changing either saved scene."""
from pathlib import Path
import sys,json
import numpy as np,bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0,str(Path(__file__).resolve().parent))
from 共用 import CHECK,digest

s=bpy.data.scenes['壁画与铁影'];e=bpy.data.scenes['总剪辑'];bpy.context.window.scene=s
dg=bpy.context.evaluated_depsgraph_get()
def at(f):
    s.frame_set(f);s.view_layers[0].update();dg.update()
def ev(o):return o.evaluated_get(dg)
def check(cond,msg):
    if not cond:raise ValueError(msg)
def distance(o,side,anchor):
    a=ev(o);p=a.pose.bones['bn_'+side+'hand']
    fingers=[b for b in a.pose.bones if b.name.startswith(p.name) and b.name.endswith('1')]
    point=p.matrix.translation.lerp(sum((v.matrix.translation for v in fingers),Vector())/len(fingers),.8)
    return (a.matrix_world@point-ev(anchor).matrix_world.translation).length
at(5)
at(1)
strips=list(e.sequence_editor.strips)
prefix=e.get('前奏帧数',0)
directed=bool(s.get('导演终版'))
main=next(k for k in strips if k.type=='SCENE' and k.scene==s)
check(e.frame_end==1596+prefix and e.render.fps==24 and main.frame_final_start==prefix+1,'总剪辑与机位')
check(next(k for k in strips if k.channel==1).frame_final_end==1597+prefix,'原唱时长')
if prefix:
    pre=next(k for k in strips if k.type=='SCENE' and k.scene!=s)
    check(prefix==240 and pre.frame_final_start==1 and pre.frame_final_end==main.frame_final_start,'序曲接正文')
    intro=pre.scene
    intro.frame_set(prefix);bpy.context.window.scene=intro;bpy.context.view_layer.update()
    cam1=intro.camera.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy()
    bpy.context.window.scene=s;at(1)
    cam2=ev(s.camera).matrix_world
    check(np.max(abs(np.array(cam1)-np.array(cam2)))<.0001,'序曲出口构图跳变')
    check(all(o.type!='ARMATURE' for o in intro.objects),'序曲出现演员')
    bpy.context.window.scene=intro
    for frame in (1,2,8,44,79,120,169,216,239,240):
        intro.frame_set(frame);bpy.context.view_layer.update();graph=bpy.context.evaluated_depsgraph_get()
        active=intro.camera.evaluated_get(graph);target=intro.objects['序曲 · 视线'].evaluated_get(graph).matrix_world.translation
        axis=active.matrix_world.to_quaternion()@Vector((0,0,-1))
        gaze=(target-active.matrix_world.translation)
        check(axis.dot(gaze.normalized())>.99998 and abs(active.data.dof.focus_distance-gaze.length+.035)<.02,('特写失焦或取景偏移',frame))
    intro.frame_set(1);bpy.context.window.scene=s
    for frame in (861,862,863,864,865,1109,1110,1111,1112):
        at(frame)
        energy=ev(s.objects['主投影 · 行营火与霜天']).data.energy
        check(energy>800 if directed else energy<.01,('换幕灯位',frame,energy))

check(all(k.packed_file for k in [*bpy.data.images,*bpy.data.sounds] if k.filepath),'未打包媒体')
parts=bpy.data.collections['07 · 送葬与继位']
leader=next(o for o in parts.objects if o.get('source')=='trecc_feather_hd_01')
check(sum(o.get('source')=='trecc_feather_hd_01' for o in s.objects)==1,'双羽唯一')
vets=[]
for o in s.objects:
    if o.type!='ARMATURE':continue
    for p in o.pose.bones:
        for c in p.constraints:
            if c.type=='IK' and c.target and c.target.name.startswith('棺杠 · 掌根'):
                vets.append((o,'left' if 'left' in p.name else 'right',c.target))
check(len(vets)==6,'六位抬棺者')
palm=[];shoulder=[];heads={a.name:[] for a,_,_ in vets}
for frame in range(2,331 if directed else 169):
    at(frame);bier=ev(s.objects['王柩 · 六肩承重'])
    for a,side,anchor in vets:
        palm.append(distance(a,side,anchor))
        arm=ev(a);joint=arm.matrix_world@arm.pose.bones['bn_'+side+'arm'].matrix.translation
        heads[a.name].append(np.asarray(arm.matrix_world@arm.pose.bones['bn_head'].matrix.translation))
        local=bier.matrix_world.inverted()@joint
        shoulder.append(((local.y-(-.318 if side=='right' else .318))**2+(local.z+.02)**2)**.5)
bearer=s.objects['执冠人 · 原生骨架'];crown=next(o for o in parts.objects if o.get('source')=='trecc_laurel_hd_01_pilos_v1')
hands=[]
for f in range(165,243):
    at(f)
    for side in ['left','right']:
        c=next(c for c in bearer.pose.bones['bn_'+side+'hand'].constraints if c.type=='IK')
        hands.append(distance(bearer,side,c.target))
at(239);top=s.objects['桂冠 · 发际']
joint=lambda: ev(top).matrix_world.inverted()@ev(crown).matrix_world
ref=joint().copy();ring=[]
for f in range(240,310,2):
    at(f);ring.append(np.abs(np.array(joint())-np.array(ref)).max())
check(np.percentile(palm,95)<.035 and np.percentile(hands,95)<.022,'掌面偏离道具')
check(max(ring)<.0002,'桂冠戴稳后滑动')
leadpath=[]
for f in (range(3,331) if directed else range(585,632)):
    at(f);actor=ev(leader.parent)
    check(not ev(leader).hide_render,'老兵换组消失')
    leadpath.append(actor.matrix_world@actor.pose.bones['bn_head'].matrix.translation)
step=max((b-a).length for a,b in zip(leadpath,leadpath[1:]))
check(step<.16,'老兵入列跳位')
cam=s.camera
bounds=[]
for frame in [91,606,758,776,795,814,840,1035,1360,1550]:
    at(frame);p=[world_to_camera_view(s,cam,Vector((x,0,z))) for x in (-3,3) for z in (.18,3.91)]
    if directed and 445<=frame<=705 and '近景 · 亚历山大青铜骑像' in s.objects:
        statue=ev(s.objects['近景 · 亚历山大青铜骑像'])
        p=[world_to_camera_view(s,cam,statue.matrix_world@Vector(v)) for v in statue.bound_box]
    xs=[v.x for v in p];ys=[v.y for v in p]
    check(min(xs)>=0 and max(xs)<=1 and min(ys)>=0 and max(ys)<=1,('总景边缘',frame))
    bounds.append([frame,round(max(xs)-min(xs),3),round(max(ys)-min(ys),3)])
shells=list(bpy.data.collections['02 · 六区石壳'].objects)
chips=list(bpy.data.collections['03 · 剥落与扬尘'].objects)
release=[]
for n,f in enumerate([293 if prefix else 246,480,758,795,840,1050],1):
    shell=next(o for o in shells if o['zone']==n and o['first']==1)
    if directed:
        end=shell['释放末帧'];attr=shell.data.attributes['剥落前沿 '+str(n)]
        ticks=np.empty(len(attr.data),'i');attr.data.foreach_get('value',ticks)
        check(ticks.min()==f and ticks.max()==end and len(np.unique(ticks))>=30,('剥落间隔',n))
        remaining=[]
        for frame in (f-1,(f+end)//2,end+1):
            at(frame);r=ev(shell)
            remaining.append(0 if r.hide_render else len(r.data.polygons))
        check(remaining[0]>remaining[1]>remaining[2]==0,('实际石壳面积未递减',n,remaining))
        born=[o for o in chips if o.get('zone')==n and 'birth' in o]
        check(len(set(o['birth'] for o in born))>=10 and
              all(f<=o['birth']<=end and 0<o['land']-o['birth']<=22 for o in born),('碎屑没有随断口运动',n))
        release.append([n,f,end,len(born)])
        continue
    born=[o for o in chips if o.get('zone')==n and o.get('birth')==f]
    check(bool(born),'碎屑缺失')
    at(f-1);check(not ev(shell).hide_render and all(ev(o).hide_render for o in born),'切换前')
    at(f);check(ev(shell).hide_render and all(not ev(o).hide_render for o in born),'切换后')
    release.append([n,f,len(born)])
report={'工程SHA256':digest(Path(bpy.data.filepath)),'验证通过':True,'抬棺人数':len(vets),
        '承重掌面至杠P95毫米':round(np.percentile(palm,95)*1000,2),
        '肩关节至承重杆轴P95厘米':round(np.percentile(shoulder,95)*100,1),
        '授冠掌面至冠沿P95毫米':round(np.percentile(hands,95)*1000,2),
        ('送葬最大相邻帧头部位移米' if directed else '入列最大相邻帧头部位移米'):round(step,3),'全景抽查':bounds,'六区切换':release}
if prefix:
    projector=s.objects['主投影 · 行营火与霜天']
    check(projector.parent is None and not projector.constraints,'主灯应直接按世界坐标运动')
    ad=projector.animation_data
    channels=ad.action.layers[0].strips[0].channelbag(ad.action_slot).fcurves
    # Both transforms affect the physical emitter. Read the object's slot
    # because the data slot of the same action only contains photometry.
    positions=np.array([[sum(channels.find(path,index=i).evaluate(f)
                             for path in ('location','delta_location')) for i in range(3)]
                        for f in range(1,1597)])
    height=float(positions[:,2].min())
    speed=float(np.linalg.norm(np.diff(positions,axis=0),axis=1).max()*24)
    check(height>.15 and speed<3,('主投影穿地或疾移',height,speed))
    report['主灯最低离地米']=round(height,3)
    report['主灯最快平移米每秒']=round(speed,3)
at(1035)
kneeler=s.objects['异乡 · 跪伏']
body=ev(next(o for o in kneeler.children_recursive if o.get('source')=='roman_skin1_shape1'))
xyz=np.empty(len(body.data.vertices)*3,'f');body.data.vertices.foreach_get('co',xyz)
m=np.array(body.matrix_world)
world=xyz.reshape(-1,3)@m[:3,:3].T+m[:3,3]
origin=np.array(ev(s.objects['主投影 · 行营火与霜天']).matrix_world.translation)
z=(origin+(world-origin)*((-origin[1])/(world[:,1]-origin[1]))[:,None])[:,2]
check(z.max()>1.0,'跪伏者影像落在框底以下')
report['跪伏影顶距地米']=round(float(z.max()),3)
report['跪伏蒙皮最低点米']=round(float(world[:,2].min()),3)
check(abs(report['跪伏蒙皮最低点米'])<.006,'跪伏接地')
if directed:
    peak=max(np.linalg.norm(np.diff(v,axis=0),axis=1).max() for v in heads.values())
    check(peak<.14,('六人步态跳变',peak))
    report['六名抬棺者头部最大相邻帧位移米']=round(float(peak),4)
    spears=[o for o in s.objects if o.get('source')=='hellenic_longpike_01' and o.parent_type=='BONE']
    for frame,visible in [(490,False),(604,False),(720,False),(749,False),(750,True),(820,True)]:
        at(frame);count=sum(not ev(o).hide_render for o in spears)
        check(bool(count)==visible,('枪阵起唱',frame,count))
    report['枪阵起唱正文帧']=750
    figure=s.objects['纪念像 · 完整体'];counts=[];poses=[]
    for f in (314,340,376,405,470,620,700):
        at(f);obj=ev(figure);counts.append(len(obj.data.polygons))
        poses.append(np.array(obj.matrix_world))
    check(counts[0]==0 and counts[1]<counts[2]<counts[3]==counts[-1] and
          np.max(np.abs(np.stack(poses)-poses[-1]))<1e-5,('立像固定与增长',counts))
    report['骑像建造抽查面数']=counts
    for a,_,_ in vets:
        check(all(ev(o).hide_render for o in a.children if o.type=='MESH'),'雪中出现抬棺老兵')
    for f in (500,620,680):
        at(f);check(all(any(not ev(o).hide_render for o in s.objects if o.name.startswith(n))
                        for n in ('近雪','檐前远雪')),('两层落雪',f))
    for f in (790,815,840):
        at(f);check(ev(cam).delta_location.length<1e-7,'冲击时镜头微震')
    legion=[o for o in s.objects if 'settled' in o]
    props=[(o,root) for root in legion for o in root.children_recursive if o.get('source') in
           ('roman_pilum_heavy','roman_standard_eagle_01_lod1','roman_gladius','roman_early_scutum')]
    check(len(legion)==8 and len(props)==16,'罗马编制')
    origins={o.name:[] for o,_ in props};axes={o.name:[] for o,_ in props}
    size=[]
    for f in [1138,*range(1142,1391,4),1460]:
        at(f)
        lp=ev(s.objects['罗马日光 · 铁鹰投影']).matrix_world.translation
        size.append(np.mean([ev(root).matrix_world.to_scale().z*(-lp.y)/
                             (ev(root).matrix_world.translation.y-lp.y) for root in legion]))
        for o,root in props:
            world=ev(o).matrix_world
            origins[o.name].append(np.asarray(ev(root).matrix_world.inverted()@world.translation))
            axes[o.name].append(np.asarray(world.to_quaternion()@Vector((1,0,0))))
    wobble=max(np.linalg.norm(np.array(positions)-positions[0],axis=1).max() for positions in origins.values())
    angle=max(np.rad2deg(np.arccos(np.clip(np.array(v)@v[0],-1,1))).max() for v in axes.values())
    check(wobble<.02 and angle<.25,('盾、旗或武器脱离稳定位',wobble,angle))
    check(size[-1]/size[0]>2.2 and np.min(np.diff(size))>-.006,('罗马影子没有持续逼近',size))
    report['罗马器械最大握位变化毫米']=round(float(wobble)*1000,2)
    report['罗马器械最大轴向偏差度']=round(float(angle),3)
    report['罗马投影身高倍率']=round(float(size[-1]/size[0]),3)
    fall=s.objects['坠骑 · 离鞍轨迹']
    rider=next(o for o in fall.children if o.type=='ARMATURE')
    heights=[]
    for f in (929,945,980,1005):
        at(f);rig=ev(rider);heights.append((rig.matrix_world@rig.pose.bones['bn_spine'].matrix.translation).z)
    check(heights[0]-heights[-1]>.60 and heights[-1]<.35,('坠骑落地',heights))
    report['坠骑骨盆高度米']=[round(n,3) for n in heights]
(CHECK/('十秒序曲与终章·体检.json' if prefix else '送葬到列阵·体检.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
print(report,flush=True)
