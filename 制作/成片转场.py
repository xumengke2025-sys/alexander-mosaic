"""Prepare the released LookDev scene for the continuous theatrical cut."""
from pathlib import Path
import math
import sys
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from 共用 import ROOT, RT, MEDIA, configure, digest
import 游戏骨架 as rigio

INTRO=240
TOTAL=1836
shot=bpy.data.scenes['壁画与铁影']
edit=bpy.data.scenes['总剪辑']
source=Path(bpy.data.filepath)
assert source.name=='壁画铁影·LookDev阶段1.blend'
configure()
bpy.context.window.scene=shot

def key(owner,field,f,value):
    setattr(owner,field,value)
    owner.keyframe_insert(data_path=field,frame=f)

def carrier(name,roots,marks):
    group=bpy.data.objects.new(name,None)
    shot.collection.objects.link(group)
    for root in roots:
        assert root.parent is None,root.name
        root.parent=group
    for f,x in marks:key(group,'location',f,(x,0,0))
    for fc in group.animation_data.action.fcurves:
        for p in fc.keyframe_points:p.handle_left_type=p.handle_right_type='AUTO_CLAMPED'
    return group

army=[o for o in shot.objects if '阵侧' in o and o.type=='EMPTY']
vets=[h for h in army if any(c.target and c.target.name.startswith('棺杠') for a in h.children if a.type=='ARMATURE'
                             for b in a.pose.bones for c in b.constraints if c.type=='IK')]
assert len(vets)==6
carrier('转场 · 王柩出入廊翼',[shot.objects['王柩 · 六肩承重'],*vets],
        [(1,-2.62),(13,-2.13),(60,0),(118,0),(173,2.04),(214,2.04),(290,0)])
carrier('转场 · 冠礼继行',[shot.objects['继位者'],shot.objects['执冠人']],
        [(140,-1.70),(180,0),(275,0),(324,2.85)])

def shift_visibility(ob,first,new_first):
    if not ob.animation_data or not ob.animation_data.action:return
    for fc in ob.animation_data.action.fcurves:
        if fc.data_path not in ('hide_viewport','hide_render'):continue
        for p in fc.keyframe_points:
            if abs(p.co.x-first)<.01 or abs(p.co.x-first+1)<.01:
                p.co.x+=new_first-first
        fc.update()

# Let the rear ranks feed in from beyond the light while the six returning
# carriers keep their existing entrance and continuous skeletons.
rigio.armature=lambda name:bpy.data.armatures[name]
walk,slot,duration=rigio.action('sws_walk_124_cm')
for h in army:
    if h in vets:continue
    rank,file,side=h['方阵排'],h['方阵列'],h['阵侧']
    start=511+rank*4+file*3
    arrive=618+rank*4+file*2
    carrier('转场 · 后排走入廊口',[h],[(start,side*7.4),(start+14,side*6.6),(arrive,0)])
    for obj in h.children_recursive:
        if obj.type=='MESH':shift_visibility(obj,606,start)
    rig=next(o for o in h.children if o.type=='ARMATURE')
    tr=rig.animation_data.nla_tracks.new()
    strip=tr.strips.new('廊外行进',start,walk);strip.action_slot_handle=slot.handle
    strip.extrapolation='NOTHING';strip.frame_end=615;strip.blend_out=9
    strip.use_animated_time=True;strip.use_animated_time_cyclic=True
    phase=((rank*.23+file*.31)%1)*duration
    for frame,t in [(start,phase),(615,phase+(615-start)*1.18)]:
        strip.strip_time=t;strip.keyframe_insert(data_path='strip_time',frame=frame)
    for fc in strip.fcurves:
        for p in fc.keyframe_points:p.interpolation='LINEAR'

# Record the approved light intensities before adding the two passing-shadow
# cues. The real fixture extinguishes across the whole receiving architecture.
def light_cue(light,marks):
    curve=light.data.animation_data.action.fcurves.find('energy')
    first,last=marks[0][0],marks[-1][0]
    sampled={f:curve.evaluate(f) for f in range(first,last+1)}
    for (a,m),(b,n) in zip(marks,marks[1:]):
        for frame in range(a,b+1):
            t=(frame-a)/(b-a)
            weight=m+(n-m)*t*t*(3-2*t)
            key(light.data,'energy',frame,max(0,sampled[frame]*weight))
for light in (shot.objects['主投影 · 行营火与霜天'],shot.objects['柱间侧光 · 石板']):
    light_cue(light,[(839,1),(846,.87),(855,.30),(861,0),(865,0),(877,.34),(892,.87),(903,1)])
    light_cue(light,[(1076,1),(1092,.72),(1103,.27),(1109,0),(1115,0),(1134,.42),(1150,1)])
# Hold the departing key down through the last actor's disappearance. The
# Roman key rises independently on the following phrase.
roman=shot.objects['罗马日光 · 铁鹰投影']
key(roman.data,'energy',1115,0.)
wander=shot.objects['异乡 · 跪伏']
carrier('转场 · 残枪一侧入场',[wander],[(966,-5.65),(980,-4.47),(1004,-1.42),(1027,0)])

# The incoming crowned pair leaves the previous light as the memorial is lit.
# Delay the whole first fracture (including travel, spin and visibility) until
# the ring is on the brow and its musical phrase has resolved.
for obj in shot.objects:
    if obj.get('zone')!=1:continue
    if obj.get('first')==1:
        obj['last']+=47
    if 'birth' in obj:
        obj['birth']+=47
        if 'land' in obj:obj['land']+=47
    if obj.animation_data and obj.animation_data.action:
        if obj.animation_data.action.users>1:obj.animation_data.action=obj.animation_data.action.copy()
        for fc in obj.animation_data.action.fcurves:
            for pt in fc.keyframe_points:
                if 225<=pt.co.x<300:
                    pt.co.x+=47;pt.handle_left.x+=47;pt.handle_right.x+=47
            fc.update()
# Volume plumes are named by zone but carry no user property.
for obj in shot.objects:
    if obj.get('zone') is None and obj.name.startswith('Z1 粉尘 '):
        for fc in obj.animation_data.action.fcurves:
            for pt in fc.keyframe_points:
                if 225<=pt.co.x<300:
                    pt.co.x+=47;pt.handle_left.x+=47;pt.handle_right.x+=47
            fc.update()

from 慢歌走位 import stage as stage_to_song
stage_to_song(shot,army,vets,edit)
from 终章调度 import direct
direct(shot,army,vets)
shot.frame_set(1);bpy.context.view_layer.update()
graph=bpy.context.evaluated_depsgraph_get()
# A frozen first-frame copy uses all six original tessera shells and the same
# camera lens, receiving surfaces, blockers, color transform and light linking.
intro=bpy.data.scenes.new('序曲 · 完整壁画')
def optics(sc):
    sc.render.engine='CYCLES';sc.cycles.device='GPU'
    sc.cycles.samples=128;sc.cycles.use_adaptive_sampling=True
    sc.cycles.adaptive_threshold=.05;sc.cycles.adaptive_min_samples=8
    sc.cycles.use_denoising=True;sc.cycles.denoiser='OPENIMAGEDENOISE'
    sc.cycles.max_bounces=5;sc.cycles.volume_bounces=1;sc.cycles.volume_step_rate=1.5
    sc.render.resolution_x=1920;sc.render.resolution_y=1080;sc.render.resolution_percentage=100
    sc.render.use_motion_blur=True;sc.render.motion_blur_shutter=.25
    sc.render.fps=24;sc.render.use_persistent_data=True
    sc.render.filepath=str(RT/'frames')+'/'
    sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
    sc.render.ffmpeg.audio_mixrate=48000
for sc in (intro,shot,edit):optics(sc)
intro.frame_end=240
intro.view_settings.exposure=shot.view_settings.exposure
intro.world=shot.world.copy();intro.world.animation_data_clear()
if intro.world.use_nodes:intro.world.node_tree.animation_data_clear()
casts={}
def snapshot(ob):
    ev=ob.evaluated_get(graph)
    copy=ob.copy();copy.animation_data_clear();copy.parent=None
    copy.matrix_world=ev.matrix_world.copy()
    copy.name='序 · '+ob.name
    if ob.type=='LIGHT':
        copy.data=ev.data.copy();copy.data.animation_data_clear()
    elif ob.type=='MESH' and (ob.modifiers or ob.data.shape_keys):
        copy.modifiers.clear()
        copy.data=bpy.data.meshes.new_from_object(ev,preserve_all_data_layers=True,depsgraph=graph)
    copy.hide_render=False;copy.hide_viewport=False
    intro.collection.objects.link(copy);casts[ob]=copy
    return copy

for name in ['01 · 石室、沙地与底坯','02 · 六区石壳']:
    for ob in bpy.data.collections[name].objects:
        if ob.type=='MESH' and not ob.evaluated_get(graph).hide_render:snapshot(ob)
for ob in shot.objects:
    if ob.type=='LIGHT' and ob.evaluated_get(graph).data.energy>.001:snapshot(ob)
linksets={}
for old,new in list(casts.items()):
    if old.type!='LIGHT':continue
    for attr in ('receiver_collection','blocker_collection'):
        original=getattr(old.light_linking,attr)
        if original is None:continue
        if original not in linksets:
            coll=bpy.data.collections.new('序 · '+original.name);linksets[original]=coll
            for ob in original.objects:
                if ob in casts:coll.objects.link(casts[ob])
        setattr(new.light_linking,attr,linksets[original])
camera=shot.camera.evaluated_get(graph)
end_position=camera.matrix_world.translation.copy()
end_rotation=camera.matrix_world.to_quaternion()
end_dir=end_rotation@Vector((0,0,-1))
end_target=end_position+end_dir*(-end_position.y/end_dir.y)
cam=bpy.data.objects.new('序曲 · 掠石摄影机',camera.data.copy())
cam.data.animation_data_clear();intro.collection.objects.link(cam);intro.camera=cam
cam.rotation_mode='QUATERNION'
# The painted Alexander looks right. Keep the rein, spear and Darius' reaching
# hand on that same screen axis while easing outward to the exact master view.
gaze=bpy.data.objects.new('序曲 · 视线',None);intro.collection.objects.link(gaze)
for f,u,v,width,skew in [(1,.180,.378,1.64,-.24),(44,.202,.391,1.70,-.20),
                         (79,.263,.427,1.84,-.12),(120,.362,.446,2.12,-.05),
                         (147,.486,.398,2.30,.04),(169,.565,.353,2.52,.09),
                         (190,.571,.362,3.23,.10),(216,.532,.435,5.62,.08)]:
    target=Vector((6*u-3,0,.18+3.73*(1-v)));dist=width*74/36
    position=target+Vector((dist*skew,-dist,.055*dist))
    key(gaze,'location',f,target);key(cam,'location',f,position)
for f in (240,):
    key(gaze,'location',f,end_target);key(cam,'location',f,end_position)
for ob in (gaze,cam):
    for fc in ob.animation_data.action.fcurves:
        for pt in fc.keyframe_points:pt.handle_left_type=pt.handle_right_type='AUTO_CLAMPED'
# Evaluate the two smooth paths into a stable sightline, including focal distance.
bpy.context.window.scene=intro
for f in range(1,241):
    intro.frame_set(f)
    # Read the authored paths directly. On the first frame Blender can still
    # expose the final inserted transform of an object not yet in the graph.
    def path_point(obj):
        curves=obj.animation_data.action.fcurves
        return Vector([curves.find('location',index=i).evaluate(f) for i in range(3)])
    vector=path_point(gaze)-path_point(cam)
    key(cam,'rotation_quaternion',f,vector.to_track_quat('-Z','Y'))
    key(cam.data.dof,'focus_distance',f,vector.length-.035)
# The off-axis lantern follows the subject during the macro passage and
# arrives at exactly the existing first-frame position and beam shape.
projector=casts[shot.objects['主投影 · 行营火与霜天']]
landing=projector.matrix_world.copy()
base_energy=projector.data.energy;base_cone=projector.data.spot_size
for f,u,v,angle,gain in [(1,.191,.385,30,1.03),(66,.242,.417,32,1.06),
                         (126,.413,.418,35,1.09),(169,.565,.356,37,1.13),
                         (196,.53,.408,40,1.07),(240,0,0,0,1)]:
    aim=Vector((6*u-3,0,.18+3.73*(1-v)))
    rotation=(aim-projector.location).to_track_quat('-Z','Y').to_euler() if f!=240 else landing.to_euler()
    key(projector,'rotation_euler',f,rotation)
    key(projector.data,'energy',f,base_energy*gain)
    key(projector.data,'spot_size',f,math.radians(angle) if f!=240 else base_cone)

# Put the prologue before the original scene strip. Its local scene clock,
# all source actions and the four director-approved frame references survive.
bpy.context.window.scene=edit
strips=edit.sequence_editor.strips
music=next(s for s in strips if s.type=='SOUND' and s.channel==1)
strips.remove(music)
for strip in list(strips):strip.frame_start+=INTRO
# Volume keys are in edit time, not local strip time.
if edit.animation_data and edit.animation_data.action:
    for fc in edit.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.co.x+=INTRO;k.handle_left.x+=INTRO;k.handle_right.x+=INTRO
        fc.update()
for s in strips:
    if s.type=='SOUND':
        # Preserve the relative foley mix and leave the singer in front.
        path=s.path_from_id('volume')
        curve=edit.animation_data.action.fcurves.find(path) if edit.animation_data else None
        if curve:
            for k in curve.keyframe_points:
                k.co.y*=.40;k.handle_left.y*=.40;k.handle_right.y*=.40
            curve.update()
        else:s.volume*=.08
seq_intro=strips.new_scene('十秒序曲 · 目光、马具与伸手',intro,2,1)
audio=strips.new_sound('梦红楼 · 原曲十秒前奏与终章',str(MEDIA/'梦红楼_十秒器乐前奏与终章.wav'),1,1)
edit.frame_end=TOTAL
assert audio.frame_final_end==1837 and seq_intro.frame_final_end==241
main=next(s for s in strips if s.type=='SCENE' and s.scene==shot)
assert main.frame_final_start==241 and main.frame_final_end==1837
for sc in (shot,intro,edit):sc.frame_set(1)
bpy.context.window.scene=edit
edit['审定底本SHA256']=digest(source);edit['前奏帧数']=INTRO
bpy.context.preferences.filepaths.save_version=0
bpy.ops.file.pack_all()
dest=ROOT/'壁画铁影·十秒序曲与终章.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True)
print('MASTER_SAVED',dest,flush=True)
