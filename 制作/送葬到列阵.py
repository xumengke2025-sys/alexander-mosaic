"""Make an independent director's review scene from the previously approved master."""
from pathlib import Path
import sys,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from 共用 import ROOT, MEDIA, configure
import os
from 送葬舞台 import *
from 送葬编排 import key_visitors,procession,coronation,VETS
from 送葬雕像 import statue,petals

configure();bpy.context.window.scene=shot
key_visitors()
bier=procession()
crown=coronation()
statue();petals()
# Register every historical mesh with the two real projectors, including older
# skinned meshes and rigid props from the base scene.
for collection in (army,actors,relics,bpy.data.collections['05 · 流矢、断矛、金鹰']):
    for o in collection.objects:
        if o.type=='MESH':shadow(o)
# Aim the warmer lamp across the wall at shoulder height, then into the ranks.
for f,p,look in [
        (1,(-2.98,-6.90,.84),(-1.40,0,1.38)),(65,(-2.62,-6.90,.78),(-.68,0,1.44)),
        (90,(-2.46,-6.90,.74),(-.32,0,1.48)),
        (165,(-1.94,-6.90,.58),(.07,0,1.62)),(174,(-1.90,-6.90,.56),(.08,0,1.68)),
        (300,(3.39,-6.85,.60),(.46,0,1.62)),(317,(6.32,-6.85,.82),(.64,0,1.62)),
        (430,(8.16,-6.78,.93),(.47,0,1.64)),(455,(8.19,-6.72,.92),(.42,0,1.63)),
        (490,(8.20,-6.70,.88),(.36,0,1.55)),(535,(8.12,-6.69,.79),(.27,0,1.52)),
        (554,(7.23,-6.65,.64),(.14,0,1.53)),(585,(2.24,-6.52,.42),(-.22,0,1.67)),
        (606,(-.12,-6.45,.36),(-.18,0,1.81))]:
    key(keylight,'location',f,p)
    key(keylight,'rotation_euler',f,(Vector(look)-Vector(p)).to_track_quat('-Z','Y').to_euler())
# Keep the same incident illumination on the memorial as the source swings
# into the right wing: inverse-square falloff and oblique incidence both cost light.
energy=keylight.data.animation_data.action.fcurves.find('energy')
for frame in (307,345,431,467,538,554):
    curve_value=energy.evaluate(frame)
    boost={307:1.06,345:1.24,431:1.45,467:1.48,538:1.41,554:1.28}[frame]
    key(keylight.data,'energy',frame,curve_value*boost)
for f,c in [(163,(1,.64,.38)),(213,(1,.49,.27)),(254,(1,.55,.31)),(311,(1,.66,.39)),(402,(1,.76,.49)),(477,(.65,.75,.91))]:
    key(keylight.data,'color',f,c)
# Retain all three cavalry paths through their exit and transition to the native kneel.
mounts=sorted([o for o in army.objects if o.type=='EMPTY' and o.name.startswith('战马与伙伴骑兵')],key=lambda o:o.name)
for i,h in enumerate(mounts):
    y=-.82-.27*i
    for f,x in [(887,-4.8),(930,-.06),(969,4.8)]:key(h,'location',f,(x-.78*i,y,0),True)
wander=next(o for o in army.objects if o.name=='异乡 · 跪伏')
a=rig_of(wander)
wander.animation_data_clear()
for tr in list(a.animation_data.nla_tracks):a.animation_data.nla_tracks.remove(tr)
paths(wander,[(966,2.11,-.71,0,-74),(1003,1.46,-.71,0,-68),(1023,1.43,-.71,0,-64),(1110,1.43,-.71,0,-64)])
add_clip(a,'sws_fatigued_walk_03',966,1008,.6)
add_clip(a,'sps_stand_to_kneel_ready',1000,1029,1,0,False,8)
add_clip(a,'sps_kneel_ready',1024,1110,.6,0,True,5)
edit=bpy.data.scenes['总剪辑'];seq=edit.sequence_editor.strips
for n,f,end,v in [('行军',20,127,.10),('木杆',141,157,.08),('石裂',427,436,.12),('木杆',595,608,.12),('行军',546,598,.07)]:
    s=seq.new_sound('游行 · '+n,str(MEDIA/(n+'.wav')),6,f);s.frame_final_end=min(end,s.frame_final_end)
    for at,vol in [(f,0),(f+3,v),(s.frame_final_end-3,v),(s.frame_final_end-1,0)]:key(s,'volume',at,vol)
seat_palms([rig_of(h) for h in VETS],1,173,3)
seat_palms([bpy.data.objects['执冠人 · 原生骨架']],140,253,1)
from 送葬灯位 import settle_after_charge
settle_after_charge()
# The fixed equestrian monument returns as the last Macedonian kneels.
# A real change of source position carries its shadow off the picture again.
for f,x,tz in [(975,2.32,1.60),(1008,6.06,1.56),(1030,7.28,1.46),
               (1080,7.32,1.40),(1110,6.58,1.57),(1160,1.30,1.80)]:
    shot.frame_set(f)
    pos=keylight.location.copy();pos.x=x
    key(keylight,'location',f,pos)
    effective=pos+keylight.delta_location
    turn=(Vector((.35,0,tz))-effective).to_track_quat('-Z','Y')
    key(keylight,'rotation_euler',f,(turn@keylight.delta_rotation_euler.to_quaternion().inverted()).to_euler())
shot.frame_set(1);edit.frame_set(1);bpy.context.window.scene=edit
bpy.context.preferences.filepaths.save_version=0
bpy.ops.file.pack_all()
out=ROOT/('壁画铁影·LookDev阶段1.blend' if os.environ.get('MOSAIC_STEP')=='lookBuild' else '壁画铁影·送葬到列阵（审片工程）.blend')
bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
print('PROCESSION_SAVED',out,flush=True)
