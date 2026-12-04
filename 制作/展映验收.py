"""Measure the packed exhibition master and render a controlled snow comparison."""
import sys
from pathlib import Path
from math import degrees

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view

sys.path.insert(0,str(Path(__file__).resolve().parent))
from 共用 import CHECK,RT,configure,digest
from PIL import Image,ImageDraw,ImageFont
from 展映出片 import _scenes,_museum,_single
from 展映封装 import PROJECT,save_json,cache_paths,SOUND
from 展映场务 import fcurves
from 展映共用 import local_frame


def check(test,message):
    if not test:raise ValueError(message)


def frame(scene,t):
    bpy.context.window.scene=scene
    scene.frame_set(local_frame(scene,t))
    return bpy.context.evaluated_depsgraph_get()


def prop(scene,name):
    return next(o for o in scene.objects if name in o.name)


def optic_checks(scene):
    cam=scene.camera
    check(scene.view_settings.view_transform=='AgX' and scene.view_settings.look=='AgX - Punchy',scene.name)
    check(scene.render.use_motion_blur and abs(scene.render.motion_blur_shutter-.5)<.001,scene.name)
    check(cam.data.dof.use_dof and cam.data.dof.focus_object,cam.name)
    ct=scene.node_tree
    kinds={n.bl_idname for n in ct.nodes}
    check({'CompositorNodeGlare','CompositorNodeLensdist','CompositorNodeEllipseMask','CompositorNodeBlur',
           'CompositorNodeTexture','CompositorNodeComposite'}<=kinds,'电影合成节点缺失')
    check(any(n.type=='MIX_RGB' and n.blend_type=='SOFT_LIGHT' for n in ct.nodes),'胶片颗粒混合')
    check(ct.animation_data and len(ct.animation_data.drivers)>=1,'颗粒时钟')
    mist=prop(scene,'光束中的厅堂').data.materials[0]
    vol=next(n for n in mist.node_tree.nodes if n.type=='PRINCIPLED_VOLUME')
    check(abs(vol.inputs['Density'].default_value-.008)<1e-5 and abs(vol.inputs['Anisotropy'].default_value-.72)<1e-5,'大厅体积')
    check(sum('展厅慢漂微尘' in o.name for o in scene.objects)>=100,'独立空间微尘')
    curves=fcurves(cam)
    check(all(p.interpolation=='BEZIER' for c in curves for p in c.keyframe_points),'相机缓动')
    return len(curves)


def check_projection(scene):
    key=prop(scene,'古代投影主灯')
    blockers=key.light_linking.blocker_collection
    counts={};checked=set();materials=set();directions={};shifts=[];modes={}
    for t in (10.8,13.6,17.1,19.3,21.85,23.8,26.8,30.75,33.95,39.7,42.3,44.4,46.8,48.3,51.1,53.35,55.8,57.28,59.5,62.5,64.75,67.3,72.5):
        dg=frame(scene,t)
        active=[];on=[]
        for ob in scene.objects:
            if ob.type not in ('LIGHT','MESH','CURVE'):continue
            o=ob.evaluated_get(dg)
            if o.hide_render:continue
            if o.type=='LIGHT':
                if o.data.energy>1:on.append((ob.name,o.data.use_shadow))
                continue
            if o.visible_camera or not o.visible_shadow:continue
            active.append(ob)
            check(ob.name in blockers.objects,('主灯物理遮挡集合',t,ob.name))
            if ob.name in checked:continue
            checked.add(ob.name)
            for m in o.data.materials:
                if not m or not m.use_nodes:continue
                materials.add(m.name)
                for n in m.node_tree.nodes:
                    check(n.type not in ('BSDF_TRANSPARENT','BSDF_GLASS','BSDF_TRANSLUCENT'),('表演实体材质',ob.name,m.name))
                    if n.type=='BSDF_PRINCIPLED':
                        alpha=n.inputs['Alpha']
                        check(not alpha.is_linked and alpha.default_value>.999,('实体透明度',ob.name,m.name))
        projectors=[n for n,shadows in on if shadows]
        check((projectors==[key.name]) if t<68 else (len(projectors)==3 and all('轨道射灯' in n for n in projectors)),(t,on))
        counts[str(t)]=len(active)
        if 59<=t<=67.3:
            javelins=[o for o in active if o.get('source')=='roman_pilum_heavy' and o.parent]
            for o in javelins:
                direction=(o.evaluated_get(dg).matrix_world.to_3x3()@Vector((1,0,0))).normalized()
                if o.name in directions:shifts.append(degrees(direction.angle(directions[o.name],0)))
                else:directions[o.name]=direction
        modes[str(t)]=projectors
    check(directions and max(shifts,default=0)<.25,('罗马标枪角漂移',shifts))
    return {'按秒取样的有效投影实体':counts,'核对过的不透明投影对象数':len(checked),'有材质的遮光物材质':sorted(materials),
            '罗马行军标枪数':len(directions),'罗马标枪最大角漂移度':round(max(shifts),5)}


def evaluated_surface(objects,graph):
    vertices=[];polygons=[]
    for ob in objects:
        obj=ob.evaluated_get(graph)
        if obj.hide_render:continue
        geo=obj.to_mesh()
        try:
            start=len(vertices);vertices.extend([obj.matrix_world@v.co for v in geo.vertices])
            polygons.extend([tuple(start+j for j in poly.vertices) for poly in geo.polygons])
        finally:obj.to_mesh_clear()
    return BVHTree.FromPolygons(vertices,polygons)


def contact_and_floor(scene):
    elephant=[o for o in scene.objects['叙利亚战象'].children_recursive if o.get('source') in
              ('elephant_syrian_v1','tusks_syrian_a','tusk_blades','elephant_syrian_head_armor_v1')]
    frags=[o for o in scene.objects if o.get('实物断面')]
    intersections={}
    for frag in frags:
        at=int(frag['碰撞正文帧']);scene.frame_set(at);graph=bpy.context.evaluated_depsgraph_get()
        body=evaluated_surface(elephant,graph);broken=evaluated_surface([frag],graph)
        pairs=len(broken.overlap(body))
        check(pairs>0,('断口发生时实体没有接触',frag.name,at))
        intersections[frag.name]={'总剪辑帧':at+240,'相交面片对':pairs}
    bier=[o for o in scene.objects['王柩 · 六肩承重'].parent.children_recursive if o.get('source')=='roman_skin1_shape1']
    legions=[o for h in scene.objects if h.get('settled') is not None for o in h.children_recursive if o.get('source')=='roman_skin1_shape1']
    connected={}
    for sec,objects in [(13.8,bier),(44.15,elephant),(64.9,legions)]:
        graph=frame(scene,sec);actor=evaluated_surface(objects,graph)
        lamp=prop(scene,'古代投影主灯').evaluated_get(graph).matrix_world.translation
        occupied=[]
        for y,z in ((-.25,.001),(-.183,.09),(-.003,.205)):
            hits=set()
            for col,x in enumerate(np.linspace(-3,3,241)):
                ray=Vector((x,y,z))-lamp
                if actor.ray_cast(lamp,ray.normalized(),ray.length)[0] is not None:hits.add(col)
            occupied.append(hits)
        connected[str(sec)]=len(set.intersection(*occupied))
    check(min(connected.values())>3,('地砖、台沿和壁脚折影中断',connected))
    return {'断裂瞬间的实际碰撞':intersections,'同时遮住地面台沿壁脚的垂直采样列':connected}


def behaviour(scene):
    last=local_frame(scene,56.)
    stones=[o for o in scene.objects if '历史缺失区' in o and '脱落帧' in o]
    shards=[o for o in scene.objects if o.name.startswith('落地剥出的石粒')]
    check(len(stones)==scene['展映·实体落片数'] and len(stones)>150,'石壳数量')
    check(len(shards)==scene['展映·碰撞次碎粒数'] and len(shards)>len(stones),'落地细粒')
    check({s['历史缺失区'] for s in stones}==set(range(1,7)) and max(s['脱落帧'] for s in stones)==last,'六区脱落时码')
    check(all(any(m.type=='SOLIDIFY' and abs(m.thickness-.02)<1e-5 for m in o.modifiers) for o in stones),'石片实际厚度')
    check(all('Bullet' in o['烘焙方法'] for o in stones+shards),'力学烘焙')
    def pile(t):
        graph=frame(scene,t)
        return np.array([np.array(o.evaluated_get(graph).matrix_world) for o in stones+shards])
    late=pile(72);end=pile(75);drift=float(np.max(abs(late-end)))
    check(drift<.0001,'博物馆地面仍有滑移')
    figure=prop(scene,'亚历山大与布西发拉斯')
    cap=prop(scene,'附着雪壳')
    check(cap.parent==figure and not cap.visible_camera and cap.visible_shadow and figure.get('原版轮廓')=='亚历山大 · 实心透雕片','雪壳或原版立像')
    extent=np.ptp(np.array([p.co for p in figure.data.vertices]),axis=0)
    check(abs(extent[0]-3.536)<.003 and abs(extent[2]-2.33)<.001 and extent[1]>.04,'原版轮廓尺寸或实体厚度')
    transforms=[];growth=[]
    for t in (28.8,30.74,33.59,36.0,38.8):
        dg=frame(scene,t);transforms.append(np.array(figure.evaluated_get(dg).matrix_world))
        growth.append(float(cap.data.shape_keys.evaluated_get(dg).key_blocks['积雪厚度'].value))
    check(max(np.max(abs(x-transforms[0])) for x in transforms)<1e-6,'底座坐稳后雕像仍在移动')
    check(growth[0]<.02 and growth[1]>.28 and growth[2]>.74 and growth[3]>.99,'积雪增长')
    spike=[o for o in scene.objects if '萨里沙 ·' in o.name];broken=[o for o in scene.objects if '实物断面' in o]
    check(len(spike)==24 and len(broken)==8,'枪阵与断面')
    check(prop(scene,'elephant_syrian_tower_a').get('开窗移去面数',0)>0,'原生象楼开口')
    check(sum(o.get('来源动作')=='fauna_bird / bird_cycle' for o in scene.objects)==20,'原生羽翼')
    riders=[o for o in scene.objects if o.type=='EMPTY' and o.name.startswith('战马与伙伴骑兵')]
    check(len(riders)==3 and '坠骑 · 离鞍轨迹' in scene.objects,'三骑与坠骑')
    royal=prop(scene,'异乡 · 埃及双王冠')
    cup=prop(scene,'双耳金爵 · 握点')
    check(royal['授冠双掌最大偏差米']<.012 and cup['饮酒杯缘最大偏差米']<.005,'第七幕接触')
    dg=frame(scene,67.4)
    key=prop(scene,'古代投影主灯').evaluated_get(dg).matrix_world.translation
    eagle=prop(scene,'展翼金鹰铸件').evaluated_get(dg)
    proj=[]
    for vert in eagle.data.vertices:
        pt=eagle.matrix_world@vert.co;wall=key+(pt-key)*(-key.y/(pt.y-key.y))
        uv=world_to_camera_view(scene,scene.camera.evaluated_get(dg),wall);proj.append((uv.x,uv.y))
    box=np.array(proj)
    check(np.min(box)>.003 and np.max(box)<.996 and np.ptp(box[:,0])>.38,('展翼投影超出画幅',box.min(0),box.max(0)))
    fixed=[]; max_angle=0; previous=None;max_step=0
    posts=[o for o in scene.objects if '倾架' in o.name and '木柱' in o.name]
    check(len(posts)==4,'立柱数量')
    for tick in range(local_frame(scene,22),local_frame(scene,40.85)+1):
        scene.frame_set(tick);dg=bpy.context.evaluated_depsgraph_get();cam=scene.camera.evaluated_get(dg)
        focus=cam.data.dof.focus_object.evaluated_get(dg).matrix_world.translation
        fixed.append(np.r_[np.array(cam.matrix_world).ravel(),cam.data.lens,cam.data.dof.aperture_fstop,list(focus)])
        if local_frame(scene,27)<=tick<=local_frame(scene,33.6):
            poses=[o.evaluated_get(dg).matrix_world.copy() for o in posts]
            if previous:
                for a,b in zip(previous,poses):
                    max_angle=max(max_angle,degrees(a.to_quaternion().rotation_difference(b.to_quaternion()).angle))
                    max_step=max(max_step,(a.translation-b.translation).length)
            previous=poses
    camera_diff=float(np.max(np.ptp(np.asarray(fixed),axis=0)))
    check(camera_diff<.00001,('雕像期间相机、焦距或对焦仍在动',camera_diff))
    check(max_angle<2.5 and max_step<.09,('撤架速度突变',max_angle,max_step))
    return {'实体石壳':len(stones),'落地次级碎石':len(shards),'最后脱落的总剪辑帧':last+240,'闭馆前石堆最大变换差':drift,
            '雕像轮廓来源':figure['原版轮廓'],'全段定机逐帧最大差':camera_diff,'拆架立柱每帧最大旋转度':max_angle,'拆架立柱每帧最大移动米':max_step,
            '雕像顶点':len(figure.data.vertices),'雪壳最大厚度米':prop(scene,'松雪外层')['最大厚度米'],'雪壳形态键实测':growth,
            '实体长矛':len(spike),'飞出断片':len(broken),'骑兵数':len(riders),
            '双掌与冠沿最大偏差米':royal['授冠双掌最大偏差米'],'持续饮酒时杯沿与唇最大偏差米':cup['饮酒杯缘最大偏差米'],
            '举鹰停留时的投影画幅区间':[box.min(0).round(4).tolist(),box.max(0).round(4).tolist()]}


def snow_comparison(scene,tag):
    _,folder=cache_paths(tag);folder.mkdir(exist_ok=True,parents=True)
    banks=[prop(scene,name) for name in ('附着雪壳','松雪外层')]
    scene.render.resolution_percentage=50;scene.cycles.samples=80;scene.cycles.adaptive_min_samples=12
    scene.cycles.use_animated_seed=False;scene.render.use_motion_blur=False
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB'
    images=[]
    for value,label in ((False,'裸铸件'),(True,'积雪后')):
        for o in banks:o.visible_shadow=value
        path=folder/('同帧同灯_'+label+'.png')
        _single(scene,local_frame(scene,36),path,(960,540))
        with Image.open(path) as im:images.append(im.copy())
    # Same Cycles seed, camera, light and falling crystals. The only difference
    # is whether the sculpted snow participates in shadow rays.
    delta=np.array(images[0],dtype=float).mean(2)-np.array(images[1],dtype=float).mean(2)
    roi=delta[15:430,200:783];dark=int((roi>10).sum());light=int((roi< -10).sum())
    check(dark>1000 and dark>4*light,('积雪轮廓未扩展',dark,light))
    board=Image.new('RGB',(1440,444),(28,26,24));dr=ImageDraw.Draw(board)
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',21)
    for i,label in enumerate(('裸铸件','积雪后')):
        board.paste(images[i].crop((145,0,865,403)),(720*i,0));dr.text((720*i+15,410),label,font=font,fill=(238,235,225))
    board.save(CHECK/'展映版·同帧同灯积雪投影.png')
    return {'复核总剪辑时码秒':36.,'取样区域像素数':roi.size,'增暗超过10级的像素':dark,'变亮超过10级的像素':light}


def run():
    gpu=configure();tag=digest(PROJECT);edit,ranges=_scenes();intro=ranges[0][2];shot=ranges[1][2]
    check(Path(bpy.data.filepath).resolve()==PROJECT.resolve(),'验收对象不是展映母工程')
    orig=next(st for st in edit.sequence_editor.strips if st.type=='SOUND' and st.channel==1)
    check(orig.sound.name==SOUND.name and orig.frame_final_start==1 and orig.frame_final_end==1837,'原唱剪辑')
    check(all(st.sound.packed_file for st in edit.sequence_editor.strips if st.type=='SOUND'),'拟音或原唱没有打包')
    check(all(bpy.data.images[name].packed_file for name in ['alexander_mosaic_complete_6000x3730.jpg','alexander_mosaic_6000x3730.jpg']),'壁画原图没有打包')
    report={'工程SHA256':tag,'OptiX':gpu,'总帧数':1836,'场景拼接总帧':[240,241],'原唱':orig.sound.name,'镜头动画通道':[optic_checks(intro),optic_checks(shot)],
            '馆灯交接':_museum(shot),'物理投影':check_projection(shot),'剧情与实体':behaviour(shot),
            '战象接触与墙脚折影':contact_and_floor(shot),'同帧雪影对照':snow_comparison(shot,tag)}
    save_json(CHECK/'展映版·工程验收.json',report)
    print('EXHIBIT_AUDIT_OK',tag,report['同帧雪影对照'],flush=True)


if __name__=='__main__':run()
