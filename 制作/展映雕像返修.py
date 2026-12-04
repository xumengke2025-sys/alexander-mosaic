"""Return to the chosen bronze profile, its eight snow shelves, and a locked camera."""
from collections import defaultdict
from math import radians,sin,cos
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from 共用 import ROOT
from 展映共用 import local_frame
from 展映场务 import collection,object_in,caster,keys,visible,remove_curves,fcurves
from 展映摄影 import point_from

SOURCE=ROOT/'壁画铁影·十秒序曲与终章.blend'
PROFILE='亚历山大 · 实心透雕片'
SNOW='铸件上缘 · 堆雪剖面'
FREEZE=(20.8,21.94,40.9,41.8)
SNOW_KEYS=[(28.72,0),(29.44,.06),(30.74,.36),(31.57,.43),(32.25,.47),(33.59,.79),(34.88,.94),(36.0,1)]


def find(shot,label):
    return next(o for o in shot.objects if label in o.name)


def relief(profile):
    # Each original billet is one horizontal span of the silhouette. Split the
    # shared horizontal edges at their neighbours' endpoints before closing the
    # two sculpted faces; this preserves the eye, bridle, mane and lance holes.
    spans=defaultdict(list);levels=defaultdict(set)
    for face in profile.polygons:
        xyz=[profile.vertices[i].co for i in face.vertices]
        x0,x1=round(min(v.x for v in xyz),6),round(max(v.x for v in xyz),6)
        z0,z1=round(min(v.z for v in xyz),6),round(max(v.z for v in xyz),6)
        spans[z0,z1].append((x0,x1));levels[z0].update((x0,x1));levels[z1].update((x0,x1))
    levels={z:sorted(vals) for z,vals in levels.items()}
    pts=[];faces=[];indexes={};edge={}
    def vert(x,z):
        idx=indexes.get((x,z))
        if idx is None:
            idx=len(pts);indexes[x,z]=idx;pts.append((x,-.021,z))
        return idx
    for (lo,hi),row in spans.items():
        for l,r in row:
            ring=[vert(x,lo) for x in levels[lo] if l<=x<=r]+[vert(x,hi) for x in reversed(levels[hi]) if l<=x<=r]
            faces.append(ring)
            for a,b in zip(ring,ring[1:]+ring[:1]):
                if (b,a) in edge:del edge[b,a]
                else:edge[a,b]=True
    n=len(pts);front=len(faces)
    pts.extend([(x,.021,z) for x,y,z in pts[:]])
    faces.extend([tuple(i+n for i in reversed(face)) for face in faces[:front]])
    faces.extend([(b,a,a+n,b+n) for a,b in edge])
    geo=bpy.data.meshes.new('原版定姿 · 双面闭合铜雕');geo.from_pydata(pts,[],faces);geo.update()
    return geo


def snow_lobe(shot,coll,figure,source,layer):
    # Both the compressed core and the powder envelope use the exact artist-
    # approved shelf heights. The upper layer attenuates light over its thickness.
    dry=source.shape_keys.key_blocks[0];wet=source.shape_keys.key_blocks['实物积厚']
    original=[list(face.vertices) for face in source.polygons if face.material_index==layer]
    used=sorted(set(i for face in original for i in face));lookup={idx:i for i,idx in enumerate(used)}
    base=[tuple(dry.data[i].co) for i in used];full=[tuple(wet.data[i].co) for i in used]
    top=[[lookup[j] for j in f] for f in original];edges={}
    for face in top:
        for a,b in zip(face,face[1:]+face[:1]):
            if (b,a) in edges:del edges[b,a]
            else:edges[a,b]=True
    n=len(base)
    # Project the underside of the powdered shelf down to the supporting bronze.
    # Keep the dry basis a closed, micrometre-thick object as well.
    bottom=[(x,y,base[k][2]-.001) for k,(x,y,z) in enumerate(full)]
    # Native shelf faces run with -Z normal on top.
    faces=[tuple(reversed(f)) for f in top]+[tuple(i+n for i in f) for f in top]+[(a,b,b+n,a+n) for a,b in edges]
    geo=bpy.data.meshes.new('旧版承雪剖面 '+str(layer))
    geo.from_pydata(base+[(x,y,z-.001) for x,y,z in base],[],faces);geo.update()
    ob=object_in(coll,'展映立像 · '+('附着雪壳 · 压实部分' if layer==0 else '松雪外层'),geo,figure)
    caster(ob)
    if layer:
        mat=bpy.data.materials.new('松雪晶隙 · 有限厚度体吸收');mat.use_nodes=True;nt=mat.node_tree;nt.nodes.clear()
        out=nt.nodes.new('ShaderNodeOutputMaterial');absorb=nt.nodes.new('ShaderNodeVolumeAbsorption')
        absorb.inputs['Color'].default_value=(.18,.18,.18,1);absorb.inputs['Density'].default_value=13.5
        nt.links.new(absorb.outputs[0],out.inputs['Volume'])
        for att in ('transmission','volume_scatter','glossy','diffuse'):setattr(ob,'visible_'+att,True)
    else:mat=bpy.data.materials['展映立像 · 冰晶与孔隙']
    geo.materials.append(mat);ob.shape_key_add(name='素铜表面');grown=ob.shape_key_add(name='积雪厚度')
    grown.data.foreach_set('co',np.asarray(full+bottom,dtype='f').ravel())
    keys(shot,grown,'value',SNOW_KEYS);visible(shot,ob,28.70,40.85)
    ob['最大厚度米']=max(z-b[2] for (x,y,z),b in zip(full,base))
    return ob


def restore_figure(shot,coll,lamp):
    if Path(bpy.data.filepath).resolve()==SOURCE.resolve():
        profile,snow=bpy.data.meshes[PROFILE],bpy.data.meshes[SNOW]
    else:
        with bpy.data.libraries.load(str(SOURCE),link=False) as (src,dst):
            assert PROFILE in src.meshes and SNOW in src.meshes
            dst.meshes=[PROFILE,SNOW]
        profile,snow=dst.meshes
    figure=find(shot,'亚历山大与布西发拉斯');old=figure.data;figure.data=relief(profile)
    figure.data.materials.append(bpy.data.materials['展映立像 · 生铜与暗锈'])
    figure['原版轮廓']=PROFILE;figure['原版轮廓宽高米']=[3.536,2.33]
    figure['工艺']='上一版素铜骑像原始轮廓，双面闭合铸件'
    if not old.users:bpy.data.meshes.remove(old)
    for name in ('附着雪壳','矛脊承雪','实体上的落雪 · 接触阴影'):
        obsolete=find(shot,name);bpy.data.objects.remove(obsolete,do_unlink=True)
    for layer in (0,1):
        bank=snow_lobe(shot,coll,figure,snow,layer)
        lamp.light_linking.blocker_collection.objects.link(bank)
    # Physical clumps arrive on the previous edit's own ledges. Use the existing
    # solid crystal, and register the last frame to the growing snow surface.
    from 展映立像 import particles
    from 展映立像 import Stage
    stage=Stage.__new__(Stage);stage.shot=shot;stage.key=lamp;stage.group=coll
    rng=np.random.default_rng(8217)
    curve=bank.data.shape_keys.animation_data.action.fcurves[0]
    wet=snow.shape_keys.key_blocks['实物积厚'];dry=snow.shape_keys.key_blocks[0]
    sites=[(wet.data[i].co.copy(),dry.data[i].co.copy()) for i in range(len(wet.data))
           if wet.data[i].co.z-dry.data[i].co.z>.045 and abs(wet.data[i].co.y)<.001]
    flakes=[];foot=Vector((-.25,-1.90,.48))
    for i in range(145):
        high,low=sites[int(rng.integers(len(sites)))];arrival=local_frame(shot,float(rng.triangular(29.0,32.7,36.0)))
        end=foot+low.lerp(high,curve.evaluate(arrival));start=end+Vector((-rng.uniform(.06,.24),-.02,rng.uniform(.25,.67)))
        flakes.append((arrival-int(rng.integers(12,25)),arrival,start,end,rng.uniform(.009,.022),tuple(rng.uniform(-1.4,1.4,3))))
    particles(stage,'原版铸面 · 承雪接触',flakes,find(shot,'风雪实例 · 冰花团'),find(shot,'雪涡'),True)
    return figure


def restricted_value(owner,path,first,last,blend_in,blend_out,value):
    fc=next(c for c in fcurves(owner) if c.data_path==path)
    mod=fc.modifiers.new('LIMITS');mod.use_min_y=mod.use_max_y=True;mod.min_y=mod.max_y=value
    mod.use_restricted_range=True;mod.frame_start=first;mod.frame_end=last
    mod.blend_in=blend_in;mod.blend_out=blend_out


def lock_off(shot,coll,lamp):
    cam=shot.camera
    tr=object_in(coll,'展映 · 雕像固定三脚架');tr.location=(.04,-8.08,2.64)
    look=(.04,0,1.90);tr.rotation_euler=point_from(tr.location,look)
    focus=object_in(coll,'展映 · 雕像固定焦点');focus.location=look
    a,b,c,d=[local_frame(shot,x) for x in FREEZE]
    for obj,kind,tgt in ((cam,'COPY_TRANSFORMS',tr),(cam.data.dof.focus_object,'COPY_LOCATION',focus)):
        con=obj.constraints.new(kind);con.name='雕像 · 三脚架锁定';con.target=tgt
        keys(shot,con,'influence',list(zip(FREEZE,(0,1,1,0))))
    restricted_value(cam.data,'lens',a,d,b-a,d-c,36.3)
    restricted_value(cam.data,'dof.aperture_fstop',a,d,b-a,d-c,5.6)
    restricted_value(lamp.data,'shadow_soft_size',local_frame(shot,22),local_frame(shot,38.45),28,42,.053)
    # Hold the winter look through the accumulation, then release the ancient
    # light into its existing sundial sweep. The camera remains on the tripod.
    anchor=object_in(coll,'展映 · 冬光固定灯座');anchor.location=(-1,-7.6,1.15)
    anchor.rotation_euler=point_from(anchor.location,(0,0,1.82))
    con=lamp.constraints.new('COPY_TRANSFORMS');con.name='积雪期间固定光轴';con.target=anchor
    keys(shot,con,'influence',[(28.2,0),(29,1),(36,1),(38.2,0)])


def rod_after(shot,rod,marks):
    # Replace only the disassembly portion, retaining the saved build and lift.
    start=local_frame(shot,27.0)
    for fc in fcurves(rod):
        if fc.data_path in ('location','rotation_quaternion','scale'):
            for k in reversed(list(fc.keyframe_points)):
                if k.co.x>=start:fc.keyframe_points.remove(k)
    previous=None
    for t,a,b in marks:
        axis=b-a;rot=axis.to_track_quat('Z','Y')
        if previous:rot.make_compatible(previous)
        previous=rot.copy()
        for path,val in [('location',a),('rotation_quaternion',rot),('scale',(1,1,axis.length))]:
            setattr(rod,path,val);rod.keyframe_insert(data_path=path,frame=local_frame(shot,t))
    for fc in fcurves(rod):
        if fc.data_path not in ('location','rotation_quaternion','scale'):continue
        for k in fc.keyframe_points:
            if k.co.x>=start:k.interpolation='BEZIER';k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'


def support_crew(shot,coll,key,posts):
    import 展映宫廷 as court
    from 送葬舞台 import ik,seat_palms
    for side,rod in posts:
        start,end=24.15+(side+1)*.19,33.7
        root,rig=court.actor(shot,'扶送长木 '+str(side),['roman_skin1_shape1','hellenic_tunic1'],start,end)
        root.scale=(.87,)*3
        root.rotation_euler.z=radians(-74 if side==1 else 74)
        court.pose(shot,rig,'sws_fatigued_walk_03',start,27.55,1,.85,True)
        court.pose(shot,rig,'sws_stand',27.37,29.2,5,.60,True,4)
        court.pose(shot,rig,'sws_walk_124_cm',29.04,end+.1,2,.92,True,4)
        for ob in rig.children:
            if ob.type=='MESH':caster(ob)
        grip=[]
        for j,(hand,height) in enumerate([('left',.315),('right',.359)]):
            p=object_in(coll,'长木 · '+hand+'扶手点 '+str(side),parent=rod);p.location=(0,0,height)
            grip.append(p)
            ik(rig,hand,p,[(local_frame(shot,27.2),0),(local_frame(shot,28.0),1),(local_frame(shot,33.6),1)])
        pts=[]
        low=local_frame(shot,start);last=local_frame(shot,33.65)
        for tick in range(low,last+1,3):
            shot.frame_set(tick);graph=bpy.context.evaluated_depsgraph_get()
            mid=grip[0].evaluated_get(graph).matrix_world.translation.lerp(grip[1].evaluated_get(graph).matrix_world.translation,.5)
            t=10+(tick-1)*shot.render.fps_base/shot.render.fps
            u=min(1,max(0,(t-start)/(27.65-start)));u=u*u*(3-2*u)
            pos=Vector((mid.x+side*(.18+4.65*(1-u)),mid.y-.115,0))
            pts.append((t,pos))
        keys(shot,root,'location',pts)
        seat_palms([rig],local_frame(shot,27.50),local_frame(shot,33.60),1)


def strike(shot,coll,key):
    # Once the load is grounded, the lashings loosen; the ridge comes down
    # inside the A frames. The long poles leave nearly upright at walking speed.
    cy=-1.90;cx=-.285;posts=[]
    for i,y in enumerate((cy-.39,cy+.50)):
        apex=Vector((cx+i*.12,y,3.01-.04*i))
        for side in (-1,1):
            rod=find(shot,f'倾架 {i+1} 木柱 {side:+d}')
            foot=Vector((cx+side*(1.56-.10*i),y-.055*side,.016))
            length=(apex-foot).length
            delay=.25*i+.19*(side+1)/2
            marks=[(27.,foot,apex)]
            for sec,travel,lift,straight in [(27.48,0,0,0),(28.12,.01,0,.002),(28.62,.09,.023,.06),
                  (29.38,.41,.052,.25),(30.22,1.10,.063,.46),(31.18,2.02,.06,.62),
                  (32.23,3.07,.058,.73),(33.28,4.19,.055,.76)]:
                a=foot+Vector((side*travel,.025*straight,lift))
                tilted=(apex-foot).normalized().lerp(Vector((side*.09,0,1)).normalized(),straight).normalized()
                marks.append((sec+delay,a,a+tilted*length))
            rod_after(shot,rod,marks);visible(shot,rod,21.98,33.85)
            if i==0:posts.append((side,rod))
        brace=find(shot,f'斜撑榫 {i}')
        a=Vector((cx-.88,y,1.49));b=Vector((cx+.60,y,2.06));marks=[]
        for t,travel,down in [(27,0,0),(27.36,.01,.008),(27.95,.16,.11),(28.54,.47,.31),
                              (29.3,1.04,.47),(30.5,2.14,.54),(32.4,4.65,.54)]:
            shift=Vector(((1 if i else -1)*travel,0,-down))
            marks.append((t+.11*i,a+shift,b+shift))
        rod_after(shot,brace,marks);visible(shot,brace,22.10,32.7)
    ridge=find(shot,'展映立像 · 过梁');wheel=find(shot,'滑车木绞轮')
    p=Vector((cx,cy-.39,3.01));q=Vector((cx+.12,cy+.50,2.97));centre=Vector((cx+.035,cy-.01,2.92))
    shifts=[(27,Vector()),(27.36,Vector((0,0,-.015))),(27.78,Vector((-.07,0,-.18))),
            (28.35,Vector((-.24,0,-.66))),(28.90,Vector((-.46,0,-1.30))),
            (29.57,Vector((-.76,0,-1.88))),(30.38,Vector((-1.63,.04,-1.99))),
            (31.56,Vector((-2.92,.06,-2.03))),(33.1,Vector((-4.79,.10,-2.04)))]
    rod_after(shot,ridge,[(t,p+d,q+d) for t,d in shifts]);visible(shot,ridge,22.10,33.24)
    for fc in fcurves(wheel):
        if fc.data_path=='location':
            for k in reversed(list(fc.keyframe_points)):
                if k.co.x>=local_frame(shot,27):fc.keyframe_points.remove(k)
    keys(shot,wheel,'location',[(t,centre+d) for t,d in shifts]);visible(shot,wheel,22.1,33.24)
    for j,bottom in enumerate(((-.72,-.17,1.02),(.51,.08,1.31))):
        rod=find(shot,'绷紧的双兜索 '+str(j+1));marks=[]
        for t,shift in shifts:
            a=centre+shift+Vector((.045*(2*j-1),0,0));contact=Vector((-.25,-1.90,.48))+Vector(bottom)
            u=min(1,max(0,(t-27.05)/1.64));u=u*u*(3-2*u)
            marks.append((t,a,contact.lerp(a+Vector((.06*(2*j-1),0,-.45)),u)))
        rod_after(shot,rod,marks);visible(shot,rod,22.16,33.24)
    # The freed hauling tail coils against the wheel, then travels with the ridge.
    tail=find(shot,'滑车引绳');marks=[];far=Vector((2.83,cy-.47,.05))
    for t,shift in shifts:
        a=centre+shift;u=min(1,max(0,(t-27.1)/1.81));u=u*u*(3-2*u)
        marks.append((t,a,far.lerp(a+Vector((.095,.03,-.57)),u)))
    rod_after(shot,tail,marks);visible(shot,tail,22.12,33.24)
    support_crew(shot,coll,key,posts)


def revise(shot):
    bpy.context.window.scene=shot;shot.frame_set(1)
    key=find(shot,'古代投影主灯');coll=collection(shot,'展映 · 原版骑像与扶架退场')
    restore_figure(shot,coll,key);lock_off(shot,coll,key);strike(shot,coll,key)
    from 展映摄影 import link_scene
    link_scene(shot,key);shot['原版骑像定机复剪']=True
    shot.frame_set(1)


if __name__=='__main__':
    from 共用 import configure
    configure()
    edit=bpy.data.scenes['总剪辑'];shot=bpy.data.scenes['壁画与铁影']
    assert Path(bpy.data.filepath).name=='展映_88d46a198a8f.blend'
    revise(shot);bpy.context.window.scene=edit;edit.frame_set(1)
    bpy.context.preferences.filepaths.save_version=0
    output=ROOT/'壁画铁影·好了歌（展映版）.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    print('LOCKED_STATUE_SAVED',output,flush=True)
