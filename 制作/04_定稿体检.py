"""Validate the saved review project, including evaluated geometry and scene-strip camera."""
from pathlib import Path
import sys, math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from 共用 import *
import bpy
import numpy as np
from PIL import Image, ImageDraw
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view

gpu=configure()
report={'passed':False,'gpu':gpu}
out=CHECK/'定稿体检.json'
def write_report():
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
write_report()
def need(condition,detail):
    if not condition:raise ValueError(str(detail))
sc=bpy.data.scenes['壁画与铁影']
edit=bpy.data.scenes['总剪辑']
bpy.context.window.scene=sc
seq=list(edit.sequence_editor.strips)
scene_strip=next(s for s in seq if s.type=='SCENE')
cam=scene_strip.scene_camera or scene_strip.scene.camera
need(scene_strip.scene==sc and cam==sc.camera,'VSE 摄影机')
need((scene_strip.frame_final_start,scene_strip.frame_final_end,scene_strip.channel)==(1,1597,2),'VSE 画轨')
need(sorted((s.channel,s.frame_final_start) for s in seq if s.type=='SOUND')==[(1,1),(3,612),(3,750),(3,795),(3,840),(3,876),(3,1190)],'VSE 音轨')
music=next(s for s in seq if s.channel==1)
need(music.frame_final_end==1597 and music.volume==1 and all(s.type!='TEXT' for s in seq),'配乐长度/字幕')
files=[d for d in [*bpy.data.images,*bpy.data.sounds] if d.filepath]
need(all(d.packed_file for d in files),[d.name for d in files if not d.packed_file])
report['packed']=[d.name for d in files]
for s in [sc,edit]:
    need((s.frame_start,s.frame_end,s.render.fps,s.render.resolution_x,s.render.resolution_y)==(1,1596,24,1920,1080),s.name)
    need(s.render.engine=='CYCLES' and s.cycles.device=='GPU' and 24<=s.cycles.samples<=32 and s.cycles.denoiser=='OPENIMAGEDENOISE' and s.render.use_persistent_data and s.render.use_motion_blur and s.render.motion_blur_shutter==.25,s.name)
ghosts=[o for o in bpy.data.collections['04 · 画外军阵投影'].objects if o.type=='MESH']
need(ghosts and all(o.visible_shadow and not any(getattr(o,'visible_'+k) for k in ('camera','diffuse','glossy','transmission','volume_scatter')) for o in ghosts),'画外军阵射线')
report['shadow_only_meshes']=len(ghosts)
shells=list(bpy.data.collections['02 · 六区石壳'].objects)
frags=[o for o in bpy.data.collections['03 · 剥落与扬尘'].objects if 'birth' in o]
cue_frames=[246,480,758,795,840,1050,1134,1210]
base=sc.objects['壁画·庞贝斑驳底坯层']
actual=np.empty(len(base.data.vertices)*3,dtype='f')
base.data.vertices.foreach_get('co',actual)
need(abs(actual[1::3].max()-.005)<.00001 and abs(actual[1::3].min())<1e-8,'灰浆下凹 5 mm')
def textures(m):
    return {n.image.name for n in m.node_tree.nodes if n.type=='TEX_IMAGE'}
need({ART.name,LACUNA.name,'石粒.png'}<=textures(base.data.materials[0]),'底坯着色')
metadata=json.loads(DECAY_META.read_text('utf8'))
def footprint(ob):
    pic=Image.new('1',(750,466));pen=ImageDraw.Draw(pic)
    coords=np.empty(len(ob.data.vertices)*3,dtype='f');ob.data.vertices.foreach_get('co',coords)
    world=coords.reshape(-1,3)+np.array(ob.location)
    xz=np.stack(((world[:,0]+3)*750/6,(1-(world[:,2]-.18)/3.73)*466),axis=1)
    for p in ob.data.polygons:pen.polygon([tuple(xz[i]) for i in p.vertices],fill=1)
    return np.asarray(pic).copy()
sc.frame_set(1)
zones=[]
for i,meta in enumerate(metadata,1):
    ob=next(s for s in shells if s['zone']==i and s['first']==1)
    need(abs(ob.location.y+.006)<1e-7 and abs(ob.modifiers[0].thickness-.0065)<1e-7,'壳面及厚度')
    need({COMPLETE.name,'石粒.png'}<=textures(ob.data.materials[0]),'石壳微釉')
    # Rasterize actual geometry and allow a one-pixel edge discretization on the audit grid.
    a=footprint(ob)
    with Image.open(DECAY_ZONES/(meta['name']+'.png')) as im:
        b=np.asarray(im.convert('L').resize((750,466)))>127
    from PIL import ImageFilter
    border=np.asarray(Image.fromarray(b).convert('L').filter(ImageFilter.MaxFilter(5)))>0
    interior=np.asarray(Image.fromarray(b).convert('L').filter(ImageFilter.MinFilter(5)))>0
    agreement=np.sum(a&b)/np.sum(a|b)
    need(agreement>.94 and not np.any(a&~border) and not np.any(interior&~a),(i,agreement))
    zones.append({'zone':i,'mask_iou_at_8mm':round(agreement,4)})
report['zone_footprints']=zones
def world_tree(objects):
    vs=[];fs=[]
    for ob in objects:
        ev=ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        offset=len(vs);vs.extend(ev.matrix_world@v.co for v in ev.data.vertices)
        fs.extend(tuple(offset+i for i in p.vertices) for p in ev.data.polygons)
    return BVHTree.FromPolygons(vs,fs)
static=[ob for ob in bpy.data.collections['01 · 石室、沙地与底坯'].objects if ob!=base and not ob.name.startswith('厅堂')]
stage_tree=world_tree(static)
base_tree=world_tree([base])
arrow=sc.objects['eastern_arrow'];pike=sc.objects['hellenic_longpike_01'] if 'hellenic_longpike_01' in sc.objects else None
fg=[o for o in bpy.data.collections['05 · 流矢、断矛、金鹰'].objects]
pike=next(o for o in fg if o.get('source')=='hellenic_longpike_01')
eagle=next(o for o in fg if o.get('source')=='roman_standard_eagle_01_lod1')
local_trees={o:BVHTree.FromPolygons([v.co.copy() for v in o.data.vertices],[p.vertices[:] for p in o.data.polygons]) for o in fg}
min_clear=100;max_land=0;landed=0
by_birth={f:[o for o in frags if o['birth']==f] for f in cue_frames}
for zone in range(1,7):
    chips=sum(o['kind']=='薄片' and o['zone']==zone for o in frags)
    grains=sum(o['kind']=='彩石' and o['zone']==zone for o in frags)
    need(4<=chips<=8 and 45<=grains<=80,(zone,chips,grains))
for frame,objects in by_birth.items():
    chips=sum(o['kind']=='薄片' for o in objects);grains=len(objects)-chips
    need(chips>0 and grains>0,(frame,chips,grains))
    mask=Image.open(DECAY_ZONES/(metadata[objects[0]['zone']-1]['name']+'.png')).convert('L')
    sc.frame_set(frame)
    for ob in objects:
        u=(ob.location.x+3)/6;v=(ob.location.z-.18)/3.73
        px=min(mask.width-1,max(0,int(u*mask.width)));py=min(mask.height-1,max(0,int((1-v)*mask.height)))
        need(mask.getpixel((px,py))>=95,(ob.name,'出生位置'))
        dim=max((a.co-b.co).length for a in ob.data.vertices for b in ob.data.vertices)
        need(dim<=(.1201 if ob['kind']=='薄片' else .0205),(ob.name,dim))
    mask.close()
volume_bounds=sc.objects['厅堂 · 空气微尘']
import 游戏骨架 as rigio
def eval_xyz(ob):
    ev=ob.evaluated_get(bpy.context.evaluated_depsgraph_get());data=ev.data
    coords=np.empty(len(data.vertices)*3,'f');data.vertices.foreach_get('co',coords)
    m=np.array(ev.matrix_world);return coords.reshape(-1,3)@m[:3,:3].T+m[:3,3]
def screen(points):
    intrinsic=cam.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(),x=1920,y=1080)
    m=np.array(intrinsic@cam.matrix_world.inverted());h=points@m[:,:3].T+m[:,3]
    return h[:,:2]/h[:,3,None]*.5+.5
rigs=[o for o in sc.objects if o.type=='ARMATURE']
clips=set()
for rig in rigs:
    for track in rig.animation_data.nla_tracks:
        for strip in track.strips:
            clip=strip.action.get('source_clip')
            need(clip and rigio.decode(clip)[0]==rig.data.name and strip.action_slot is not None,(rig.name,clip))
            clips.add(clip)
need(clips=={'gen_breathe_idle','pike_ready_line_1_thrust_1','pike_ready_line_1_thrust_2','pike_ready_line_1_thrust_3','pike_ready_line_1_thrust_4','pike_ready_line2_walk_1','pike_ready_line3_walk_1','sps_stand_to_pike_ready_line2','sps_stand_to_pike_ready_line3','pike_ready_line_1','horse_walk','horse_gallop','horse_rider_gallop','elephant_charge_attack_01','elephant_walk','elephant_rider_walk','elephant_rider_charge','elephant_charge','elephant_rider_charge_attack_01','sps_knockdown_b2_fd','sps_knockback_b_1','sps_stand_to_pike_ready','pike_ready_line1_walk_1','sws_cr_heavy_walk_191cm','sws_raise_shield'},clips)
for sk in ('rome_man_game','elephant','horse_r2'):rigio.bind(sk)
pikes=[o for o in ghosts if o.get('source')=='hellenic_longpike_01']
roman=[o for o in sc.objects if 'row' in o]
roman_skin=[o for o in ghosts if o.get('source')=='roman_skin1_shape1' and o.parent.parent in roman]
need(len(pikes)==72 and len(roman_skin)==12 and {o['row'] for o in roman}=={0,1,2},'兵员组成')
attachments=[o for o in ghosts if o.get('source') in ('hellenic_longpike_01','hellenic_dagger','hellenic_pikemen_shield_silver','roman_early_scutum','roman_pilum_heavy','roman_gladius')]
for ob in attachments:
    need(ob.parent_type=='BONE' and ob.parent_bone in ('bn_lefthand','bn_righthand'),ob.name)
    need((ob.location+Vector((0,ob.parent.data.bones[ob.parent_bone].length,0))-Vector(ob['palm_local'])).length<.001,ob.name)
for ob in pikes:
    sources={o.get('source') for o in ob.parent.children}
    need({'roman_skin1_shape1','hellenic_tunic1','hellenic_bronze_cuirass_a','hellenic_thracian_1','hellenic_pikemen_shield_silver'}<=sources,ob.name)
skinned=[o for o in ghosts if any(m.type=='ARMATURE' for m in o.modifiers)]
for ob in skinned:
    mod=next(m for m in ob.modifiers if m.type=='ARMATURE')
    need(mod.object==ob.parent and len(ob.vertex_groups)>0 and all(g.name in ob.parent.data.bones for g in ob.vertex_groups),ob.name)
columns=[o for o in sc.objects if o.name.startswith('希腊凹槽立柱')]
need(len(columns)==2 and len([o for o in sc.objects if o.name.startswith('战争浅浮雕')])==14,'柱廊浮雕')
coltree=world_tree(columns)
ele=next(o for o in rigs if o.data.name=='elephant')
ele_parts=[o for o in ele.children if o.type=='MESH']
ele_body=next(o for o in ele_parts if o.get('source')=='elephant_syrian_v1')
rest=np.array([v.co for v in ele_body.data.vertices])
sole=(rest[:,2]<.32)&(abs(rest[:,1])<1.65)
keylight=sc.objects['主投影 · 行营火与霜天']
day=sc.objects['罗马日光 · 铁鹰投影'];need(abs(day.data.size-.015)<.000001,'鹰影面积光')
need(.395<np.ptp(eval_xyz(arrow),axis=0).max()<.415 or .395<(max(v.co.x for v in arrow.data.vertices)-min(v.co.x for v in arrow.data.vertices))*arrow.scale.x<.415,'流矢外露长度')
sandgrains=[o for o in sc.objects if 'sand_start' in o]
need(len(sandgrains)==138,'全墙落砂数量')
for light in (keylight,day):
    receiver=light.light_linking.receiver_collection
    blockers=light.light_linking.blocker_collection
    need(receiver and blockers and base.name in receiver.objects and
         all(o.name not in receiver.objects for o in [*columns,sc.objects['庞贝灰泥整墙']]) and
         all(o.name in blockers.objects for o in pikes) and sc.objects['沙地'].name in receiver.objects,
         ('舞台投影光路',light.name))
need(keylight.data.type=='SPOT' and .025<=keylight.data.shadow_soft_size<=.035,'主投影半径')
volume_y=eval_xyz(volume_bounds)[:,1]
density=next(n for n in volume_bounds.data.materials[0].node_tree.nodes if n.type=='VOLUME_SCATTER').inputs['Density'].default_value
need(density<=.001501 and volume_y.min()>=-2.201 and volume_y.max()<=-.010,'墙前薄雾')
for side in range(2):
    roots=[o.parent.parent for o in pikes[side*36:(side+1)*36]]
    need(len({(r['方阵排'],r['方阵列']) for r in roots})==36,'方阵排纵深')
actors=[o for o in sc.objects if '幕' in o]
def descendants(root):return {o.get('source') for o in root.children_recursive}
for first,last,count in [(22,162,2),(163,306,2),(307,605,1)]:
    for f in (first,(first+last)//2,last):
        sc.frame_set(f)
        group=[o for o in actors if o['first']<=f<=o['last']]
        need(len(group)==count,('歌词段落演员数',f))
        for root in group:
            parts=[o for o in root.children_recursive if o.type=='MESH']
            need(-1.61<=root.location.y<=-1.09 and all(o.get('source') for o in parts),('原生影偶',root.name))
            for rig in [o for o in root.children_recursive if o.type=='ARMATURE']:
                acts=[s.action for track in rig.animation_data.nla_tracks for s in track.strips]
                need(all(a.name==a['source_clip'] for a in acts),('原生姿势',rig.name))
        if first==22:
            need(any('chariot_cinematic' in descendants(o) for o in group) and
                 any('default_horse_a' in descendants(o) for o in group),'送别')
        if first==163:
            need(any('dk_female_eastern_head1_skin1' in descendants(o) for o in group),'灯下相伴')
        if first==307:need('roman_hair_grey_01' in descendants(group[0]),'金银到霜鬓同一人')
need('金银器反光.png' in textures(base.data.materials[0]) and sc.objects.get('霜光 · 鬓边发丝') is not None,'壁上投光')
pila=[o for o in ghosts if o.get('source')=='roman_pilum_heavy']
need(len(pila)==12,'重标枪密度')
metrics={'elephant_height':[],'foot_z':[],'shadow_clear_rays':0,'pike':{},'golden_x':None}
driver=sc.objects['驭象者 · 配对骨架']
need(driver.parent==ele.parent,'驭象者须与战象共享原生动作坐标系')
seat_refs={}
for movement in ('walk','charge','charge_attack_01'):
    parts=[]
    for name,bone in [('elephant_'+movement,'bn_head'),('elephant_rider_'+movement,'bn_spine')]:
        sk,nn,par,local,rate=rigio.decode(name)
        matrices=rigio.B@rigio.world(local,par)@rigio.B.T
        parts.append(matrices[:,nn.index(bone),:3,3])
    seat_refs['elephant_'+movement]=(parts[1]-parts[0],rate)
seat_errors=[]
impacts=[]
def revised_checks(f):
    def bounds(xs,zs):
        uv=np.array([list(world_to_camera_view(sc,cam,Vector((x,-.006,z))))[:2] for x in xs for z in zs])
        return uv.min(0),uv.max(0)
    lo,hi=bounds((-3,3),(.18,3.91))
    outer_lo,outer_hi=bounds((-3.24,3.24),(-.06,4.15))
    size=hi-lo
    need(42<=cam.data.lens<=46 and sc.render.pixel_aspect_x==sc.render.pixel_aspect_y,'中焦等比')
    if f==1:
        report['framing_policy']='原画等比，开篇局部，固定机位保留完整画框'
        # Intersect the mid-row rays with the real wall plane. The reciprocal
        # of the whole wall's projected span is inaccurate for a cropped oblique view.
        corners=sorted(cam.data.view_frame(scene=sc),key=lambda v:v.x)
        def wall_intercept(pair):
            ray=cam.matrix_world.to_3x3()@((pair[0]+pair[1])*.5)
            return cam.location+ray*(-cam.location.y/ray.y)
        visible=(wall_intercept(corners[2:]).x-wall_intercept(corners[:2]).x)/6
        need(.50<visible<.60,('入画视宽',visible))
        look=world_to_camera_view(sc,cam,Vector((-1.85,0,2.52)))
        need(.25<look.x<.60 and .35<look.y<.72,('开篇眼部',list(look)))
        report['opening_visible_wall_width_fraction']=float(visible)
    if f>=90:
        need((outer_lo>0).all() and (outer_hi<1).all(),('画框越界',f,outer_lo,outer_hi))
        need(.73<size[0]<.85 and .82<size[1]<=.92,(f,'全景覆盖',size))
        metrics.setdefault('framing',[]).append([*size,float(min(*outer_lo,*(1-outer_hi))),float(lo[1])])
        if f==90:metrics['locked_matrix']=np.array(cam.matrix_world)
        if not any(c-1<=f<=c+4 for c in (758,776,795,814,840)):
            need(np.allclose(np.array(cam.matrix_world),metrics['locked_matrix'],atol=1e-6),('总机位漂移',f))
    if f in (1260,1360,1550):
        regions=set()
        for weapon in pila:
            verts=eval_xyz(weapon)
            top=verts[np.argmax(verts[:,2])]
            grip=weapon.matrix_world.translation
            need(top[2]>grip.z+.98,('标枪低于持握点',weapon.name,f))
            regions.add(int(np.digitize(grip.x,[-1.,1.])))
        need(len(regions)==3,('缺少中段或侧翼标枪',f))
    if f in (22,163,307,606,863,887,966,1111,1182):
        projector=day if f==1182 else keylight
        clean=sc.objects[projector.name+' · 换幕底光']
        need(projector.data.energy<.01 and clean.data.energy>1,('换幕时壁画受光',f))
        need(projector.data.animation_data.action!=clean.data.animation_data.action,'换幕光曲线独立')
    if 649<=f<=729 and f%3==0:
        l=np.array(keylight.location)
        sides=[[],[]]
        for skin in front_skins:
            v=eval_xyz(skin)[::4]
            v=v[v[:,2]>.44]
            sx=l[0]+(v[:,0]-l[0])*(-l[1])/(v[:,1]-l[1])
            sides[int(skin.parent.parent['阵侧']>0)].extend([sx.min(),sx.max()])
        gap=min(sides[1])-max(sides[0])
        need(gap>2.25,('两阵身体轮廓净距',f,gap))
        metrics.setdefault('pike_gap',[]).append(gap)
    if 710<=f<=896:
        active=[s for track in ele.animation_data.nla_tracks for s in track.strips if s.frame_start<=f<s.frame_end]
        expected=None
        for strip in active:
            ref,rate=seat_refs[strip.action['source_clip']]
            t=strip.fcurves[0].evaluate(f)*rate/24
            t=t%(len(ref)-1) if strip.use_animated_time_cyclic else min(t,len(ref)-1)
            i=int(t)
            target=ref[i]*(1-(t-i))+ref[min(i+1,len(ref)-1)]*(t-i)
            weight=min(1.,(f-strip.frame_start)/strip.blend_in) if strip.blend_in else 1.
            expected=target if expected is None else expected*(1-weight)+target*weight
        actual=driver.pose.bones['bn_spine'].head-ele.pose.bones['bn_head'].head
        error_m=float(np.linalg.norm(np.array(actual)-expected)*ele.parent.scale.x)
        need(error_m<.045,('乘员相对原生鞍位漂移',f,error_m))
        seat_errors.append(error_m)
        foot=eval_xyz(ele_body)[sole]
        error=abs(float(foot[:,2].min()))
        need(error<.001,('象脚离沙',f,error))
        metrics.setdefault('sole_errors',[]).append(error)
    if 777<=f<=805:
        v=eval_xyz(ele_parts[0]) if len(ele_parts)==1 else np.concatenate([eval_xyz(ob) for ob in ele_parts])
        l=np.array(keylight.location);dst=l+(v-l)*(-l[1]/(v[:,1:2]-l[1]))
        h=np.ptp(dst[:,2]);uv=screen(dst[dst[:,2]>=0])
        need(3.0<=h<=3.65 and dst[:,2].min()<=.01 and dst[:,2].max()<=3.91 and uv[:,1].min()>0 and uv[:,1].max()<1,('战象构图',f,h,uv.min(0),uv.max(0),dst[:,2].min()))
        # Probe the shadow on the real sand, front face of the plinth and lowest
        # mosaic courses; a suspended silhouette cannot pass all three receivers.
        tree=world_tree([next(o for o in ele_parts if o.get('source')=='elephant_syrian_v1')])
        source=keylight.location
        hits=[]
        for y,z in ((-.24,.001),(-.183,.09),(-.003,.205)):
            occupied=set()
            for j,x in enumerate(np.linspace(-3,3,151)):
                direction=Vector((x,y,z))-source
                if tree.ray_cast(source,direction.normalized(),direction.length)[0] is not None:occupied.add(j)
            hits.append(occupied)
        need(any(any(abs(a-b)<=3 for b in hits[1]) and any(abs(a-c)<=5 for c in hits[2]) for a in hits[0]),('象影未接通沙地和台基',f))
        metrics.setdefault('connected_shadow_frames',[]).append(f)
        metrics['elephant_height'].append(float(h))
    if f in (1,185,495,725,758,795,840,1060,1260,1550):
        for lamp in (keylight,day):
            if lamp.data.energy<1:continue
            for x in np.linspace(-3,3,25):
                for z in np.linspace(.18,3.91,12):
                    direction=Vector((x,0,z))-lamp.location
                    need(coltree.ray_cast(lamp.location,direction.normalized(),direction.length)[0] is None,('柱子挡光',f,x,z))
                    metrics['shadow_clear_rays']+=1
    for root in [o for o in lifted if o['冲击帧']==f]:
        soldier=next(o for o in root.children_recursive if o.get('source')=='roman_skin1_shape1')
        tusks=next(o for o in ele_parts if o.get('source')=='tusk_blades')
        d=float(np.linalg.norm(eval_xyz(soldier)[::3,None,:]-eval_xyz(tusks)[None,::2,:],axis=2).min())
        need(d<.20,('起挑前与象牙距离',f,d))
        impacts.append(d)
    if f==878:
        v=eval_xyz(pike);uv=screen(v)
        dist=np.linalg.norm(v.mean(0)-np.array(cam.location));height=np.ptp(uv[:,1])
        need(height>.08 and uv.max(0)[0]<.5 and uv.max(0)[1]>.02,('断矛构图',dist,height,uv.min(0),uv.max(0)))
        foot=world_to_camera_view(sc,cam,pike.matrix_world.translation)
        need(.04<foot.x<.38 and .008<foot.y<.10 and abs(pike.location.z+.015)<.001 and v[:,2].min()<0<v[:,2].max(),('断矛入沙点须在左下画内',foot[:],v[:,2].min()))
        need(np.allclose(pike.scale,(1,1.35,1.35)) and 36<=-math.degrees(pike.rotation_euler.y)<=40,'断矛比例与插角')
        ground_key=sc.objects['断矛 · 冷金刃光']
        need(pike.visible_shadow and sc.objects['沙地'].name in ground_key.light_linking.receiver_collection.objects,'断矛接触阴影')
        metrics['pike']={'distance':float(dist),'height_fraction':float(height),'sand_contact_uv':[foot.x,foot.y]}
    if 836<=f<=858:
        rim=sc.objects['箭羽 · 侧逆金缘'].data
        need(109.99<=rim.energy<=140.01 and abs(rim.spot_size-1.22)<.001,('流矢亮缘',f))
    if f==1550:
        eye=sc.objects['眼底余光'].data
        need(abs(day.data.spread-math.radians(150))<.001 and abs(day.data.size-.015)<.00001,'罗马日光')
        need(abs(eye.spot_size-.24)<.001 and eye.spot_blend==1 and 14<=eye.energy<=16,'眼底余光')
    if 1182<=f<=1596:
        # Render-evaluated skinned soles, including asynchronous NLA transitions.
        for o in roman_skin:
            low=eval_xyz(o)[:,2].min()
            need(-.055<low<.018,('落脚',f,o.name,low))
            metrics['foot_z'].append(float(low))
        if f==1260:
            rows=[np.mean([o.location.y for o in roman if o['row']==r]) for r in range(3)]
            need(min(abs(np.diff(rows)))>.45 and np.std([o['phase'] for o in roman])>.15,'罗马阵形')
    if f==1550:
        uv=screen(eval_xyz(eagle))
        metrics['golden_x']=float((uv[:,0].min()+uv[:,0].max())/2)
        need(.59<metrics['golden_x']<.84,'黄金分割')
    if f in (758,795,840):need(sc.objects['柱廊 · 风暴冷闪'].data.energy>100,'闪电')
    for o in sandgrains:
        if f==o['sand_end']:need(o.location.z<=.004 and 15<=f-o['sand_start']<=24,('砂砾',o.name))
        if f==o['sand_end']+1:need(o.hide_render,'落沙后离场')

front_skins=[o for o in ghosts if o.get('source')=='roman_skin1_shape1' and '阵侧' in o.parent.parent and o.parent.parent['方阵排']<2]
lifted=[o for o in sc.objects if '挑起高度' in o]
need(len(lifted)==4,'前排受冲击兵员')
sc.frame_set(2);bpy.context.view_layer.update()
for f in range(1,1597):
    sc.frame_set(f)
    cam=sc.camera.evaluated_get(bpy.context.evaluated_depsgraph_get())
    revised_checks(f)
    origin=cam.matrix_world.translation
    # Four frustum corners and midpoint of the bottom edge, on real enclosing surfaces.
    corners=cam.data.view_frame(scene=sc)
    lower=sorted(corners,key=lambda v:v.y)[:2]
    for corner in [*corners,(lower[0]+lower[1])*.5]:
        direction=(cam.matrix_world.to_3x3()@corner).normalized()
        need(stage_tree.ray_cast(origin,direction,100)[0] is not None,('漏底',f))
    clearance=min(stage_tree.find_nearest(origin)[3],base_tree.find_nearest(origin)[3])
    for o,tree in local_trees.items():
        if not o.hide_render:
            nearest=tree.find_nearest(o.matrix_world.inverted()@origin)
            clearance=min(clearance,nearest[3])
    min_clear=min(min_clear,clearance)
    need(clearance>cam.data.clip_start,(f,'摄影机穿模',clearance))
    for shell in shells:
        need((not shell.hide_render)==(shell['first']<=f<=shell['last']),(f,shell.name))
        if f==shell['last']:
            need(.0019<=-shell.location.y-.006<=.0031,(f,'预裂',shell.name))
    for ob in frags:
        birth=ob['birth'];land=ob['land']
        if f in (birth-1,birth,land,land+1,1596):
            need(ob.hide_render==(f<birth),(f,ob.name,'碎屑显隐'))
        if f==birth+3:
            # Check measured second difference against g; transforms are keyed in metres.
            fc=ob.animation_data.action.layers[0].strips[0].channelbags[0].fcurves
            z=next(c for c in fc if c.data_path=='location' and c.array_index==2)
            need(abs(z.evaluate(f+1)-2*z.evaluate(f)+z.evaluate(f-1)+9.81/576)<.00002,(f,ob.name,'弹道'))
        if f in (land,1596):
            low=min((ob.matrix_world@v.co).z for v in ob.data.vertices)
            need(abs(low)<.001 and ob.location.y<-.185 and 14<=land-birth<=22,(f,ob.name,low))
            if f==land:landed+=1;max_land=max(max_land,land-birth)
    if f in (839,840,846,864,1550):
        tip=arrow.matrix_world@max(arrow.data.vertices,key=lambda v:v.co.x).co
        wall=base_tree.ray_cast(Vector((tip.x,-2,tip.z)),Vector((0,1,0)))[0]
        if f>=840:
            need(wall and (tip-wall).length<.008 and abs((tip.x+3)/6-.855)<.0005 and abs((tip.z-.18)/3.73-.725)<.0008,(f,'箭尖未命中'))
        elif f==839:need(tip.y<-.04,'箭未在墙前')
    if f==878:
        views=[world_to_camera_view(sc,cam,pike.matrix_world@v.co) for v in pike.data.vertices]
        need(any(0<p.x<.5 and 0<p.y<.25 for p in views),('断矛未入左下', min(p.x for p in views), max(p.x for p in views),min(p.y for p in views),max(p.y for p in views),pike.name,pike.dimensions[:]))
    if f==1550:
        lamp=sc.objects['罗马日光 · 铁鹰投影'].location
        tree=world_tree([eagle]);count=0
        for u in np.linspace(.16,.32,30):
            for v in np.linspace(.45,.78,28):
                dst=Vector((6*u-3,0,.18+3.73*v));d=dst-lamp
                if tree.ray_cast(lamp,d.normalized(),d.length)[0] is not None:count+=1
        need(count>50,('铁鹰未覆盖头背',count))
        report['eagle_blocked_head_back_rays']=f'{count}/840'
    if f%300==0:print('体检',f,flush=True)
need(landed==len(frags),'着地计数')
report['pike_body_gap_m']=[float(min(metrics['pike_gap'])),float(max(metrics['pike_gap']))]
report['lyric_entries']=[22,163,307,450]
report['charge']={'driver_frames':len(seat_errors),'max_seat_error_m':max(seat_errors),'tusk_contact_m':impacts,'lift_frames':[o['冲击帧'] for o in lifted]}
report['v2']=dict(clips=sorted(clips),skinned=len(skinned),hands=len(attachments),roman_rows=3,elephant_projection_m=[min(metrics['elephant_height']),max(metrics['elephant_height'])],roman_sole_m=[min(metrics['foot_z']),max(metrics['foot_z'])],column_rays=metrics['shadow_clear_rays'],pike=metrics['pike'],eagle_x=metrics['golden_x'],framing_checked=len(metrics['framing']),framing_min=np.min(metrics['framing'],axis=0).tolist(),framing_max=np.max(metrics['framing'],axis=0).tolist(),elephant_support_frames=len(metrics['sole_errors']),max_elephant_sole_error_m=max(metrics['sole_errors']),elephant_connected_frames=len(metrics['connected_shadow_frames']))
coverage=np.array(metrics['framing'])
report['specified_width_86_to_94_percent']=bool(np.all((coverage[:,0]>=.86)&(coverage[:,0]<=.94)))
report['specified_height_82_to_92_percent']=bool(np.all((coverage[:,1]>=.82)&(coverage[:,1]<=.92)))
report['framing_acceptance']='按导演确认，开篇后以原比例完整保留画框及其边缘为验收依据'
report.update(passed=True,blend_sha256=digest(BLEND),frames_checked=1596,coverage_rays=7980,
              min_camera_clearance_m=round(min_clear,4),landed_fragments=landed,max_flight_frames=max_land,
              bursts=cue_frames,review_frames=FRAMES)
write_report()
print(json.dumps(report,ensure_ascii=False))
