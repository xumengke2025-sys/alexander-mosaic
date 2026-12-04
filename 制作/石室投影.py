"""通过斜向的厅门投影、石灰岩踏面和连续的腾空动作整理各幕墙影。"""
from pathlib import Path
from math import radians,sin,pi
import sys
import numpy as np
import bpy
from mathutils import Vector,Quaternion
sys.path.insert(0,str(Path(__file__).resolve().parent))
from 共用 import ROOT,RT,configure
from 缓歌复剪 import prop
from 展映摄影 import keyed,point_from,clock
from 展映场务 import fcurves,remove_curves,visible,keyframes
from 展映共用 import local_frame
from 放映调光 import OUT as SOURCE

OUT=ROOT/'壁画铁影·好了歌（石室斜光）.blend'

def stage_light(sc):
    key=prop(sc,'展映 · 古代投影主灯')
    if sc.name.startswith('序曲'):return
    course=[(10.,(-2.24,-7.55,1.10),(.68,0,1.59)),(12.0,(-2.62,-7.55,.88),(.55,0,1.43)),
            (16.25,(-2.65,-7.50,.83),(.65,0,1.34)),(18.55,(-1.68,-7.53,.94),(.28,0,1.54)),
            (20.8,(-1.27,-7.59,.99),(.13,0,1.60)),(22.3,(-.72,-7.6,1.12),(0,0,1.82))]
    # Curve edits outside the sculpture shot keep the locked winter rig intact.
    for t,p,target in course:
        keyed(sc,key,'location',[(t,p)]);keyed(sc,key,'rotation_euler',[(t,point_from(p,target))])
    for ob in [key,*[o for o in sc.objects if o.name in ('缓歌 · 廊口借光','架内 · 骑像显出前的光','架内 · 透过木架的光')]]:
        keyed(sc,ob.data,'shadow_soft_size',[(10,.064),(13,.093),(17,.085),(19.7,.058),(22,.048),(41.25,.069),
                                             (44.1,.055),(46.0,.059),(49,.066),(65.5,.032),(68.1,.032)])
    # Remove the old near-static all-angle fill on the floor by allowing the
    # existing window fill and grazing source to see physical blockers.
    for text in ('展映 · 天井漫反射','掠墙光'):
        ob=prop(sc,text);ob.data.use_shadow=True

def floor(sc):
    # The broad, light limestone apron receives the same side light as the
    # mural and gives the feet a readable contact point before the wall turn.
    mat=bpy.data.materials['旧铺面 · 磨砂石灰岩'];nt=mat.node_tree
    ramp=next(n.color_ramp for n in nt.nodes if n.type=='VALTORGB')
    ramp.elements[0].color=(.19,.159,.118,1);ramp.elements[-1].color=(.53,.453,.344,1)
    for o in sc.objects:
        if o.name.startswith('残铺石') and o.type=='MESH':o.delta_location.z=-.009
    # The return light is intentionally broad and limited to the apron and
    # stair treads. Nearby bodies still interrupt it.
    receivers=bpy.data.collections.new('石阶与铺面 · '+sc.name)
    for o in sc.objects:
        if o.type=='MESH' and (o.name.startswith(('磨损石板','残铺石','台阶','石阶')) or mat.name in o.data.materials):
            receivers.objects.link(o)
    data=bpy.data.lights.new('门外地面反光 · '+sc.name,'AREA')
    ob=bpy.data.objects.new(data.name,data);sc.collection.objects.link(ob)
    ob.location=(-3.2,-3.6,2.85);ob.rotation_euler=point_from(ob.location,(.2,-1.12,0))
    data.shape='DISK';data.size=3.1;data.use_shadow=True;data.use_temperature=True;data.temperature=4540
    ob.light_linking.receiver_collection=receivers
    keyed(sc,data,'energy',[(0,0),(6,9),(9.7,68),(10.2,68),(16.1,87),(22,63),(29,57),
                            (36,57),(43.5,82),(55,74),(65.5,64),(70.5,24),(74.8,13),(76.25,0)])

def throw(s):
    hero=next(o for o in s.objects if '象牙接触正文帧' in o)
    hit=int(hero['象牙接触正文帧']);land=int(hero['触地正文帧'])
    rig=next(o for o in hero.children if o.type=='ARMATURE')
    shield=s.objects['展映 · 持盾 · 05'];grip=hit+2
    s.frame_set(grip);dg=bpy.context.evaluated_depsgraph_get()
    world=shield.evaluated_get(dg).matrix_world.copy()
    free=shield.copy();free.name='象牙前掉落的圆盾'
    for col in shield.users_collection:col.objects.link(free)
    free.parent=None
    free.animation_data_clear()
    for c in list(free.constraints):free.constraints.remove(c)
    free.matrix_world=world
    def seconds(f):return 10+(f-1)/24
    visible(s,shield,40.53,seconds(grip)-1/24);visible(s,free,seconds(grip),51.45)
    p=world.translation.copy();rot=world.to_quaternion();free.rotation_mode='QUATERNION'
    vertices=np.asarray([v.co for v in free.data.vertices])*np.asarray(world.to_scale())
    for j in range(33):
        h=min(j/21,1);q=Quaternion((.2,.88,.14),2.6*h)@rot
        at=p+Vector((.20*h,-.22*h,.35*4*h*(1-h)-1.65*h*h))
        at.z=max(at.z,.014-(vertices@np.array(q.to_matrix()).T)[:,2].min())
        free.location=at;free.rotation_quaternion=q
        free.keyframe_insert(data_path='location',frame=grip+j)
        free.keyframe_insert(data_path='rotation_quaternion',frame=grip+j)
    def hip(f):
        s.frame_set(f);dg=bpy.context.evaluated_depsgraph_get();r=rig.evaluated_get(dg)
        return r.matrix_world@r.pose.bones['bn_spine'].matrix.translation
    ref=[hip(f).copy() for f in range(hit,land+1)]
    strip=next(st for tr in rig.animation_data.nla_tracks for st in tr.strips if 'knockdown_b2_fd' in st.name and abs(st.frame_start-hit)<4)
    time=strip.fcurves.find('strip_time')
    # The existing native recoiling pose clears the belly and separates the
    # arms at hit+8. Let it turn through the apex before the body rolls over.
    points=[(hit+3,hit+3),(hit+8,hit+8),(hit+16,hit+10),(land,land)]
    marks=[(dest,time.evaluate(src)) for dest,src in points]
    for dest,value in marks:
        pt=time.keyframe_points.insert(dest,value);pt.interpolation='BEZIER';pt.handle_left_type=pt.handle_right_type='AUTO_CLAMPED'
    time.update()
    loc=[];angles=[]
    for j,f in enumerate(range(hit,land+1)):
        u=j/(land-hit)
        # Pivot about the pelvis, not the feet. Keep the whole arc inside the
        # bare light on the wall and restore the planted landing pose.
        ang=radians(-31)*sin(pi*u)**1.35
        hero.delta_rotation_euler.y=ang;hero.keyframe_insert(data_path='delta_rotation_euler',frame=f)
        measured=hip(f);s.view_layers[0].update()
        offset=ref[j]-measured+Vector((-.35*u*u*(3-2*u),0,.21*sin(pi*u)))
        loc.append((f,hero.location.copy()+offset))
    keyframes(hero,'location',loc)
    for fc in fcurves(hero):
        if fc.data_path=='location' and fc.array_index==0:
            for pt in fc.keyframe_points:
                if pt.co.x>land:
                    pt.co.y-=.35;pt.handle_left.y-=.35;pt.handle_right.y-=.35
            fc.update()
    for f in (hit-1,land+1):
        hero.delta_rotation_euler.y=0;hero.keyframe_insert(data_path='delta_rotation_euler',frame=f)

def main():
    assert Path(bpy.data.filepath).resolve()==SOURCE
    configure()
    s=bpy.data.scenes['壁画与铁影'];intro=bpy.data.scenes['序曲 · 完整壁画']
    for sc in bpy.data.scenes:sc.render.filepath=str(RT/'frames'/'石室斜光'/'####')
    for sc in (intro,s):
        bpy.context.window.scene=sc;floor(sc);stage_light(sc)
    bpy.context.window.scene=s;throw(s)
    for sc in bpy.data.scenes:sc.frame_set(1)
    bpy.context.window.scene=bpy.data.scenes['总剪辑'];bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT),compress=True)
    print('SHADOW_MASTER',OUT,flush=True)
if __name__=='__main__':main()
