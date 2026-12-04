"""Phase 1 gate. Render only the four approved stills from the saved edit."""
from pathlib import Path
import json
import os
import shutil
import sys
import time

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from 共用 import CHECK, ROOT, RT, configure, digest
from PIL import Image, ImageDraw, ImageFont

FRAMES = (60, 480, 800, 1520)
TITLES = ('葬列经过完整壁画', '冷光中的老兵与王像', '战象破阵与石壳剥落', '铁鹰与残壁')
shot = bpy.data.scenes['壁画与铁影']
edit = bpy.data.scenes['总剪辑']
project = Path(bpy.data.filepath).resolve()
assert project == ROOT / '壁画铁影·LookDev阶段1.blend'
gpu = configure()
tag = digest(project)
folder = RT / 'preview' / ('LookDev_' + tag[:12])
folder.mkdir(exist_ok=True)
assert folder.resolve().drive.upper() == 'D:' and shutil.disk_usage(folder).free > 2 * 1024**3
ledger = folder / '试拍记录.json'


def world_vertices(o, graph):
    ev=o.evaluated_get(graph)
    coords=np.empty(3*len(ev.data.vertices),'f')
    ev.data.vertices.foreach_get('co',coords)
    transform=np.array(ev.matrix_world)
    return coords.reshape(-1,3)@transform[:3,:3].T+transform[:3,3]


def wall_bounds(vertices, lamp):
    loc=np.array(lamp.matrix_world.translation)
    projected=loc+(vertices-loc)*(-loc[1]/(vertices[:,1:2]-loc[1]))
    return projected.min(axis=0),projected.max(axis=0)


def projected_contacts(actor, lamp, graph):
    # Trace from the physical emitter to three differently oriented receivers.
    coords=world_vertices(actor,graph)
    ev=actor.evaluated_get(graph)
    tree=BVHTree.FromPolygons(coords.tolist(),[tuple(p.vertices) for p in ev.data.polygons])
    origin=lamp.matrix_world.translation
    result={}
    for label,y,z in [('石板',-.47,.005),('台基',-.246,.09),('壁画',-.012,.29)]:
        xs=[]
        for x in np.linspace(-2.98,2.98,301):
            ray=Vector((x,y,z))-origin
            if tree.ray_cast(origin,ray.normalized(),ray.length)[0] is not None:
                xs.append(round(float(x),3))
        assert xs,(actor.name,label)
        result[label]=[min(xs),max(xs)]
    return result


def preflight():
    bpy.context.window.scene = shot
    assert edit.frame_end == shot.frame_end == 1596 and edit.render.fps == shot.render.fps == 24
    strips = edit.sequence_editor.strips
    assert next(s for s in strips if s.type == 'SCENE').scene == shot
    music = next(s for s in strips if s.channel == 1)
    assert music.frame_final_end == 1597 and '梦红楼' in music.sound.filepath
    for scene in (edit, shot):
        assert scene.render.engine == 'CYCLES' and scene.cycles.device == 'GPU'
        assert (scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage) == (1920,1080,100)
        assert scene.cycles.samples == 96 and scene.cycles.use_denoising and scene.cycles.denoiser == 'OPENIMAGEDENOISE'
        assert scene.cycles.volume_bounces == 1 and abs(scene.cycles.volume_step_rate-1.5)<1e-5
    cam = shot.camera
    assert cam.data.lens == 74 and cam.data.dof.use_dof and cam.data.dof.aperture_fstop == 2.5
    key = shot.objects['主投影 · 行营火与霜天']
    rome = shot.objects['罗马日光 · 铁鹰投影']
    assert '眼底余光' not in shot.objects and '原画单眼' not in bpy.data.collections
    air = shot.objects['厅堂 · 空气微尘']
    assert abs(rome.data.size-.10)<1e-5
    assert not any('换幕底光' in o.name or '像侧 ·' in o.name or '前列照明' in o.name for o in shot.objects)
    for light in (key, rome):
        assert air.name in light.light_linking.receiver_collection.objects
    assert not shot.world.node_tree.nodes['World Output'].inputs['Volume'].is_linked
    scatter = next(n for n in air.active_material.node_tree.nodes if n.type=='VOLUME_SCATTER')
    assert scatter.inputs['Density'].is_linked and abs(scatter.inputs['Anisotropy'].default_value-.68)<1e-5
    historical = {o for prefix in ('04 ·','05 ·','07 ·','08 ·')
                  for c in shot.collection.children if c.name.startswith(prefix) for o in c.objects if o.type=='MESH'}
    assert '纪念像 · 完整体' in {o.name for o in historical}
    for o in historical:
        assert o.visible_shadow and not any(getattr(o,'visible_'+ray) for ray in
            ('camera','diffuse','glossy','transmission','volume_scatter')), o.name
        assert all(o.name in light.light_linking.blocker_collection.objects for light in (key,rome)), o.name
    motes = [o for o in shot.objects if o.name.startswith('光束 · 慢漂微尘')]
    assert len(motes)==300
    shells=list(bpy.data.collections['02 · 六区石壳'].objects)
    for shell in shells:
        solid,rough = shell.modifiers[:2]
        assert solid.type=='SOLIDIFY' and abs(solid.thickness-.020)<1e-6
        assert rough.type=='DISPLACE' and rough.vertex_group and abs(rough.strength-.004)<1e-6
    assert any(n.type=='TEX_BRICK' for n in shot.objects['壁画·庞贝斑驳底坯层'].active_material.node_tree.nodes)
    curve = key.data.animation_data.action.fcurves.find('energy')
    noise = next(m for m in curve.modifiers if m.type=='NOISE')
    assert noise.use_restricted_range and (noise.frame_start,noise.frame_end,noise.scale)==(1,310,14)
    frames = []
    poses = {}
    footprints = {}
    bier_marks = []
    impacts = []
    lifted=[o for o in shot.objects if '挑起高度' in o]
    ivory=next(o for o in shot.objects if o.get('source')=='tusk_blades')
    emblem=next(o for o in historical if o.get('source')=='roman_standard_eagle_01_lod1')
    marker=next(o for o in historical if o.get('source')=='trecc_feather_hd_01')
    assert len(lifted)==4
    army=bpy.data.collections['04 · 画外军阵投影']
    sides=[o for o in army.objects if '阵侧' in o and o.type=='EMPTY']
    romans=sorted([o for o in army.objects if 'settled' in o],key=lambda o:o.name)
    assert len(romans)==8 and sorted(o['row'] for o in romans)==[0]*4+[1]*4
    assert emblem.parent_type=='BONE' and emblem.parent_bone=='bn_righthand'
    assert emblem.parent.parent.name==emblem['旗手']
    foot=shot.objects['柱间侧光 · 石板']
    assert foot.light_linking.blocker_collection==key.light_linking.blocker_collection
    assert shot.objects['壁画·庞贝斑驳底坯层'].name not in foot.light_linking.receiver_collection.objects
    pre_hold={}
    elephant_marks={}
    def roman_parts(root):
        rig=next(o for o in root.children if o.type=='ARMATURE')
        skin=next(o for o in rig.children if o.get('source')=='roman_skin1_shape1')
        return rig,skin
    def head_position(root,graph,lamp):
        rig=next(o for o in root.children if o.type=='ARMATURE').evaluated_get(graph)
        p=rig.matrix_world@rig.pose.bones['bn_head'].matrix.translation
        return wall_bounds(np.array([p]),lamp)[0]

    for f in (1,48,60,72,310,429,436,437,450,480,725,758,777,792,795,798,800,801,814,840,1050,1180,1404,1520,1548,1596):
        shot.frame_set(f)
        bpy.context.view_layer.update()
        cam=shot.camera.evaluated_get(bpy.context.evaluated_depsgraph_get())
        bounds=[world_to_camera_view(shot,cam,Vector((x,0,z))) for x in (-3,3) for z in (.18,3.91)]
        assert all(0<p.x<1 and 0<p.y<1 for p in bounds), (f,'壁画裁切',[tuple(p) for p in bounds],list(cam.matrix_world.translation),list(cam.rotation_euler))
        floor=world_to_camera_view(shot,cam,Vector((0,-.18,.005))).y
        assert .06<=floor<=.08, (f,floor)
        gaze=(cam.matrix_world.translation-Vector((0,0,1.854))).length
        assert abs(cam.data.dof.focus_distance-(gaze-.035))<.0001, (f,cam.data.dof.focus_distance,gaze,list(cam.location),list(cam.delta_location))
        if f<=310 or 450<=f<=1180:
            assert abs(key.data.shadow_soft_size-(.20 if f<=310 else .135))<1e-5
        graph=bpy.context.evaluated_depsgraph_get()
        if f in (60,1520):
            assert sum(not o.evaluated_get(graph).hide_render for o in shells)==(6 if f==60 else 0)
        for root in lifted:
            if root['冲击帧']==f:
                skin=next(o for o in root.children_recursive if o.get('source')=='roman_skin1_shape1')
                bone=world_vertices(ivory,graph)[::2]
                person=world_vertices(skin,graph)[::3]
                diff=bone[:,None,:]-person[None,:,:]
                idx=np.unravel_index(np.sum(diff*diff,axis=2).argmin(),diff.shape[:2])
                gap=diff[idx]
                impacts.append((f,round(float(np.linalg.norm(gap)),3),gap.round(3).tolist()))
        if f in (48,72):
            coffin=next(o for o in historical if 'sarcophagus' in o.get('source',''))
            lo,hi=wall_bounds(world_vertices(coffin,graph),key.evaluated_get(graph))
            bier_marks.append(float((lo[0]+hi[0])*.5))
        if f in (60,480,800):
            caster=(next(o for o in marker.parent.children if o.get('source')=='roman_skin1_shape1')
                    if f!=800 else next(o for o in historical if o.get('source')=='elephant_syrian_v1'))
            footprints[str(f)]=projected_contacts(caster,key.evaluated_get(graph),graph)
        if f==480:
            veteran=next(o for o in marker.parent.children if o.get('source')=='roman_skin1_shape1')
            young=shot.objects['纪念像 · 完整体']
            person=world_vertices(veteran,graph);stone=world_vertices(young,graph)
            lamp=key.evaluated_get(graph)
            alo,ahi=wall_bounds(person[person[:,2]>.75],lamp)
            blo,bhi=wall_bounds(stone[stone[:,2]>.75],lamp)
            poses['老兵与王像上身投影净距米']=round(float(blo[0]-ahi[0]),3)
            assert not veteran.evaluated_get(graph).hide_render and not young.evaluated_get(graph).hide_render
            solid_sources=young['取型资产']
            assert all(n in solid_sources for n in ('summ_alexander_cinematic_skin','summ_alexander_hair','linothorax_alexander_hd_01','default_horse_a'))
            assert 'horse_rider_walk' in young['马与骑手动作'] and 'sws_stand_point_forward' in young['指挥动作']
            assert all(o.evaluated_get(graph).hide_render for o in marker.parent.children if 'pike' in o.get('source',''))
            assert .18 < alo[2] and bhi[2]<3.91
            poses['骑像上身投影横向范围米']=[round(float(blo[0]),3),round(float(bhi[0]),3)]
            assert blo[0]>-.08 and bhi[0]<2.98 and young['原生前臂']=='roman_skin1_shape1',poses
        if f in (725,800):
            lamp=key.evaluated_get(graph)
            counts=[sum(1 for h in sides if h['阵侧']==side and
                        lower < head_position(h,graph,lamp)[0] < upper and
                        .20 < head_position(h,graph,lamp)[2] < 3.91)
                    for side,lower,upper in [(-1,-2.98,-1.30),(1,1.0,2.98)]]
            poses[f'F{f}左右翼画内头部数']=counts
            assert min(counts)>=3,(f,counts)
        if f in (777,800,814):
            animal=next(o for o in historical if o.get('source')=='elephant_syrian_v1')
            lo,hi=wall_bounds(world_vertices(animal,graph),key.evaluated_get(graph))
            elephant_marks[f]=float((lo[0]+hi[0])*.5)
        if f in (1404,1520):
            support=[];positions=[[],[]];widths=[[],[]]
            lamp=rome.evaluated_get(graph)
            for h in romans:
                rig,skin=roman_parts(h)
                vertices=world_vertices(skin,graph)
                support.append(float(vertices[:,2].min()))
                head=head_position(h,graph,lamp)
                positions[h['row']].append(float(head[0]))
                depth=rig.matrix_world.translation.y
                widths[h['row']].append(lamp.data.size*(-depth)/(depth-lamp.location.y))
                if f==1404:pre_hold[h.name]=vertices.copy()
                else:assert np.abs(vertices-pre_hold[h.name]).max()<.002,h.name
            assert max(abs(z-.004) for z in support)<.012,support
            if f==1520:
                assert max(widths[0])<min(widths[1])
                poses['罗马前后排估算半影宽度毫米']=[round(float(np.mean(w))*1000,1) for w in widths]
                poses['罗马八人最低鞋底距地毫米']=[round((z-.004)*1000,1) for z in support]
                span=sorted(x for group in positions for x in group)
                assert min(np.diff(span))>.18 and span[0]>-2.97 and span[-1]<2.97,span
                footprints[str(f)]=projected_contacts(roman_parts(romans[1])[1],lamp,graph)
                statue=world_vertices(shot.objects['纪念像 · 完整体'],graph)
                assert wall_bounds(statue,lamp)[0][0]>3.1
        if f==1520:
            bird=world_vertices(emblem,graph)
            low,high=wall_bounds(bird[bird[:,2]>bird[:,2].max()-.44],rome.evaluated_get(graph))
            poses['鹰冠投影宽米']=round(float(high[0]-low[0]),3)
            poses['鹰冠投影顶高米']=round(float(high[2]),3)
            assert low[0]>-3 and high[0]<3 and high[2]<3.91 and .30<high[0]-low[0]<.78,(low,high)
        if f in FRAMES:
            frames.append(dict(frame=f,floor_percent=round(100*floor,2),focus_m=round(cam.data.dof.focus_distance,4)))
    assert elephant_marks[777]<elephant_marks[800]<elephant_marks[814],elephant_marks
    poses['战象投影中心X米']={str(f):round(x,3) for f,x in elephant_marks.items()}
    print('IMPACTS',impacts,'COMPOSITION',poses,flush=True)
    poses['王柩影F48至F72横移米']=round(bier_marks[1]-bier_marks[0],3)
    assert poses['王柩影F48至F72横移米']>.7
    assert poses['老兵与王像上身投影净距米']>.18,poses
    assert len(impacts)==4 and max(d for _,d,_ in impacts)<.20,impacts
    bpy.context.window.scene=edit
    return dict(composition=poses,shadow_receivers=footprints,contact_m={str(f):d for f,d,_ in impacts},project_sha256=tag,gpu=gpu,samples=96,denoiser='OpenImageDenoise',shadow_meshes=len(historical),
                dust_grains=len(motes),framing=frames)


def valid(path):
    with Image.open(path) as im:
        im.load()
        assert im.size==(1920,1080) and sum(high-low for low,high in im.convert('RGB').getextrema())>160, path


def contact_sheet():
    board=Image.new('RGB',(3840,2272),(18,18,18))
    draw=ImageDraw.Draw(board)
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',27)
    for index,(frame,title) in enumerate(zip(FRAMES,TITLES)):
        x=1920*(index%2);y=1136*(index//2)
        with Image.open(folder/f'F{frame:04}.png') as im:
            board.paste(im.convert('RGB'),(x,y))
        draw.text((x+24,y+1089),f'F{frame:04}    {title}',font=font,fill=(220,214,203))
    dest=CHECK/'LookDev_4帧定调审片.jpg'
    pending=dest.with_suffix('.tmp.jpg')
    board.save(pending,quality=95,subsampling=0)
    with Image.open(pending) as im:
        im.load();assert im.size==board.size
    pending.replace(dest)
    return dest


report = preflight()
print('LOOKDEV_PREFLIGHT',json.dumps(report,ensure_ascii=False),flush=True)
mode=os.environ.get('MOSAIC_MODE')
assert mode in ('check','four')
if mode=='four':
    saved=json.loads(ledger.read_text('utf8')) if ledger.exists() else {}
    times=saved.get('seconds',{}) if saved.get('project_sha256')==tag else {}
    for frame in FRAMES:
        dest=folder/f'F{frame:04}.png'
        if str(frame) in times and dest.is_file():
            valid(dest)
            continue
        assert shutil.disk_usage(folder).free>2*1024**3
        edit.frame_set(frame);shot.frame_set(frame)
        edit.render.image_settings.file_format='PNG';edit.render.image_settings.color_mode='RGB'
        edit.render.filepath=str(dest)
        start=time.perf_counter()
        bpy.ops.render.render(write_still=True,scene=edit.name)
        times[str(frame)]=round(time.perf_counter()-start,2)
        valid(dest)
        assert dest.resolve().drive.upper()=='D:'
        report['seconds']=times
        ledger.write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
        print('LOOKDEV_STILL',frame,times[str(frame)],dest,flush=True)
    assert set(times)=={str(f) for f in FRAMES}
    report['seconds']=times
    ledger.write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
    print('LOOKDEV_GATE',contact_sheet(),flush=True)
