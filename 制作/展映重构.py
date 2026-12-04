"""Build the exhibition cut from the verified, packed 76.5 s production master."""
import bpy
import sys
from math import radians,sin,cos,pi
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from 共用 import ROOT,RT,configure,digest
from 展映共用 import local_frame,master_frame
from 展映场务 import collection,object_in,mesh,keys,tube,visible,retired,remove_curves
import 展映摄影 as dp
from 展映宫廷 import funeral,court
from 展映军团 import legion


def torch(scene,coll):
    holder=object_in(coll,'火炬 · 过廊弧线')
    handle=tube(coll,'火炬 · 实木柄',(0,0,-.70),(0,0,-.06),.026,holder,r2=.046)
    basket=tube(coll,'火炬 · 铜箍',(0,0,-.10),(0,0,.06),.053,holder,r2=.073)
    keys(scene,holder,'location',[(10,(-2.28,-7.56,1.09)),(10.43,(-1.85,-7.57,1.25)),(11.05,(-.77,-7.57,1.04)),(11.45,(-.77,-7.57,.97))])
    for o in (handle,basket):visible(scene,o,10,11.55)
    # Glowing pitch illuminates one moving source. The tongue is outside the camera
    # crossing, so its surface cannot add a second projected character shadow.
    m=bpy.data.materials.new('火炬 · 沥青火舌');m.use_nodes=True;bs=m.node_tree.nodes['Principled BSDF']
    bs.inputs['Emission Color'].default_value=(1,.34,.026,1);bs.inputs['Emission Strength'].default_value=2.2
    for j in range(3):
        x=(j-1)*.038
        fl=tube(coll,'火炬 · 火舌',(x,0,.055),(x+.019,.004,.21+j*.015),.023,holder,r2=.002,n=9)
        fl.data.materials.append(m);fl.visible_camera=True;fl.visible_shadow=False
        keys(scene,fl,'rotation_euler',[(10+n*.09,(.10*sin(n+j),.18*cos(1.2*n+j),0)) for n in range(18)])
        visible(scene,fl,10.0,11.56)


def solid_helmet_plumes(shot):
    # The original helmet ornament was one alpha-textured feather card. Keep
    # its bone weights and visibility timing on a new solid horsehair crest.
    for ob in [o for o in shot.objects if o.get('source')=='trecc_feather_hd_01']:
        vs=[];faces=[]
        for strand in range(13):
            u=(strand-6)/6
            base=len(vs)
            for j in range(8):
                t=j/7;rad=(.010+.007*sin(pi*t))*(1-.98*t**3)
                x=u*(.025+.063*t);y=.012+.045*t*t
                z=1.65+t*(.295-.082*u*u)
                for k in range(7):
                    a=2*pi*k/7;vs.append((x+rad*cos(a),y+rad*sin(a),z))
                    if j:faces.append((base+(j-1)*7+k,base+(j-1)*7+(k+1)%7,base+j*7+(k+1)%7,base+j*7+k))
            faces.extend([tuple(base+k for k in range(6,-1,-1)),tuple(base+49+k for k in range(7))])
        geo=bpy.data.meshes.new('马其顿头盔 · 实体束羽');geo.from_pydata(vs,[],faces);geo.update()
        ob.data=geo
        grp=ob.vertex_groups.get('bn_head') or ob.vertex_groups.new(name='bn_head')
        grp.add(list(range(len(vs))),1,'REPLACE')
        ob['羽冠建模']='保留羽冠位置，实体鬃束固定在头骨'


def scene_optics(scene):
    scene.render.engine='CYCLES';scene.cycles.device='GPU';scene.cycles.samples=128
    scene.cycles.use_adaptive_sampling=True;scene.cycles.adaptive_threshold=.045;scene.cycles.adaptive_min_samples=8
    # Up to eleven overlapping smoke volumes plus the hall lie on the optical
    # path. Cycles stops a shadow ray at the boundary when its budget runs out.
    scene.cycles.transparent_max_bounces=48;scene.cycles.volume_bounces=2
    scene.cycles.use_denoising=True;scene.cycles.denoiser='OPENIMAGEDENOISE'
    if hasattr(scene.cycles,'denoising_use_gpu'):scene.cycles.denoising_use_gpu=True
    scene.render.use_persistent_data=True;scene.render.use_compositing=True
    scene.render.resolution_x=1920;scene.render.resolution_y=1080;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB'
    scene.render.filepath=str(RT/'frames'/'展映工作帧')+'/'
    scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Punchy'
    remove_curves(scene,{'view_settings.exposure'})
    scene.view_settings.exposure=-.27


def sound_and_marks(edit):
    anchors={'612 · 木杆':26.82,'750 · 象鸣':43.1,'795 · 石裂':44,'840 · 石裂':46,
             '876 · 入沙':48.26,'1190 · 行军':57.75}
    for st in edit.sequence_editor.strips:
        if st.name in anchors:st.frame_start+=master_frame(edit,anchors[st.name])-st.frame_final_start
    edit.timeline_markers.clear()
    for label,t in [('微距巡礼',0),('火炬唤醒',10),('华盖送葬',11),('丧幡落下',17),('王冠落地',19.51),
                    ('巨盾过灯',22.2),('斜架立像',23),('底座落定',27),('风雪成霜',28.7),
                    ('日晷转光',34),('鸦群掠火',40.3),('战象破阵',43),('混战铁骑',47),
                    ('烟化熏香',50),('异冠与酒爵',52),('最后一块壁石',56),('罗马盾墙',58),
                    ('顿盾举鹰',65),('古光转顶光',68.1),('博物馆后拉',71),('闭馆',75.15)]:
        edit.timeline_markers.new(label,frame=master_frame(edit,t))


def build(output=None):
    path=Path(bpy.data.filepath)
    assert path.name=='壁画铁影·十秒序曲与终章.blend'
    configure()
    edit=bpy.data.scenes['总剪辑'];shot=bpy.data.scenes['壁画与铁影'];intro=bpy.data.scenes['序曲 · 完整壁画']
    assert len(edit.sequence_editor.strips) and edit.frame_end==1836 and shot.frame_end==1596
    for sc in (edit,intro,shot):scene_optics(sc)
    bpy.context.window.scene=shot;shot.frame_set(1)
    print('BUILD_STAGE masonry',flush=True)
    import 展映石壁,展映立像,展映战阵王座
    展映石壁.build(shot,intro)
    bpy.context.window.scene=intro;first=dp.setup(intro);dp.link_scene(intro,first)
    bpy.context.window.scene=shot;shot.frame_set(1)
    key=dp.setup(shot)
    print('BUILD_STAGE monument',flush=True)
    展映立像.build(shot,key)
    print('BUILD_STAGE battle',flush=True)
    展映战阵王座.build(shot,key)
    print('BUILD_STAGE court and legion',flush=True)
    bpy.context.window.scene=shot;shot.frame_set(1)
    coll=collection(shot,'展映 · 王庭与帝国')
    torch(shot,coll);funeral(shot,coll);court(shot,coll);legion(shot,coll)
    for o in bpy.data.collections['05 · 流矢、断矛、金鹰'].objects:retired(o)
    for ob in shot.objects:
        if ob.name.startswith(('暮风尘沙','斜飞余烬','霜光 · 鬓边发丝')):retired(ob)
    solid_helmet_plumes(shot)
    dp.link_scene(shot,key)
    from 展映雕像返修 import revise
    revise(shot)
    sound_and_marks(edit)
    edit['展映版底本']=digest(path);edit['展映版分幕数']=8
    for sc in (shot,intro,edit):sc.frame_set(1)
    bpy.context.window.scene=edit;bpy.context.preferences.filepaths.save_version=0
    bpy.ops.file.pack_all()
    if output is None:output=ROOT/'壁画铁影·好了歌（展映版）.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    print('EXHIBIT_SAVED',output,flush=True)

if __name__=='__main__':build()
