"""Cue the native performances to the verses, preserving the singer's clock."""
import bpy
import math
import numpy as np
from mathutils import Vector

def tree(roots):
    return list({o for h in roots for o in [h,*h.children_recursive]})

def curves_for(owner):
    ad=owner.animation_data
    if not ad or not ad.action or not ad.action_slot:return ()
    bag=ad.action.layers[0].strips[0].channelbag(ad.action_slot)
    return bag.fcurves if bag else ()

def local_keys(obj,path,marks,first,last):
    # The projector object and its light data occupy different slots in one action.
    for fc in curves_for(obj):
        if fc.data_path!=path:continue
        for k in list(fc.keyframe_points)[::-1]:
            if first<=k.co.x<=last:fc.keyframe_points.remove(k,fast=True)
        fc.update()
    for f,v in marks:
        setattr(obj,path,v);obj.keyframe_insert(data_path=path,frame=f)
    for fc in curves_for(obj):
        if fc.data_path==path:
            for k in fc.keyframe_points:
                if first<=k.co.x<=last:k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'
            fc.update()

def set_path(root,marks,first,last):
    local_keys(root,'location',[(f,(x,y,z)) for f,x,y,z in marks],first,last)

def visibility(obj,first,last):
    for field in ('hide_viewport','hide_render'):
        if obj.animation_data and obj.animation_data.action:
            fc=obj.animation_data.action.fcurves.find(field)
            if fc:fc.keyframe_points.clear()
        for frame,hide in ((1,True),(first-1,True),(first,False),(last,False),(last+1,True)):
            setattr(obj,field,hide)
            obj.keyframe_insert(data_path=field,frame=frame)
        fc=obj.animation_data.action.fcurves.find(field)
        for k in list(fc.keyframe_points)[::-1]:
            if first<=k.co.x<=last and k.co.y>.5:fc.keyframe_points.remove(k,fast=True)
        for k in fc.keyframe_points:k.interpolation='CONSTANT'
        fc.update()

def performance(objects,new,old,original_bounds):
    # All bones, held equipment, palm corrections and the travelling root use
    # one source clock per ensemble. Other verses on a returning rig survive.
    lo,hi=new[0],new[-1];a,b=original_bounds
    frames=np.unique(np.r_[np.arange(lo,hi+.01,2),new,hi]).astype(float)
    source=np.interp(frames,new,old)
    for ob in objects:
        ad=ob.animation_data
        if not ad:continue
        if ad.action:
            if ad.action.users>1:ad.action=ad.action.copy()
            for fc in curves_for(ob):
                if fc.data_path.startswith('hide_'):continue
                if not any(a<=k.co.x<=b for k in fc.keyframe_points):continue
                vals=[fc.evaluate(float(t)) for t in source]
                for k in list(fc.keyframe_points)[::-1]:
                    if min(a,lo)<=k.co.x<=max(b,hi):fc.keyframe_points.remove(k,fast=True)
                for f,v in zip(frames,vals):
                    p=fc.keyframe_points.insert(float(f),v,options={'FAST'})
                    p.interpolation='LINEAR'
                fc.update()
        for track in ad.nla_tracks:
            for st in track.strips:
                start,end=st.frame_start,st.frame_end
                if start<a-1 or start>b or end<a:continue
                t0=max(old[0],start);t1=min(old[-1],end)
                if t1<=t0:continue
                f0=float(np.interp(t0,old,new));f1=float(np.interp(t1,old,new))
                old_fadein,old_fadeout=st.blend_in,st.blend_out
                fadein=float(np.interp(min(t1,start+old_fadein),old,new))-f0
                fadeout=f1-float(np.interp(max(t0,end-old_fadeout),old,new))
                ticks=np.unique(np.r_[f0,np.arange(math.ceil(f0),f1,2),f1])
                ts=np.interp(ticks,new,old)
                if st.use_animated_time:
                    fc=st.fcurves.find('strip_time')
                    values=[fc.evaluate(float(t)) for t in ts]
                else:
                    values=[st.action_frame_start+(t-start)/st.scale for t in ts]
                    st.use_animated_time=True
                # RNA's raw setters leave source action limits and other NLA
                # tracks intact. Each track has one strip in this production.
                if f0<start:st.frame_start_raw=f0
                st.frame_end_raw=f1+(1 if t1==old[-1] else 0)
                st.frame_start_raw=f0
                st.blend_in=max(0,fadein) if old_fadein else 0
                st.blend_out=max(0,fadeout) if old_fadeout else 0
                st.strip_time=values[0];st.keyframe_insert(data_path='strip_time',frame=f0)
                fc=st.fcurves.find('strip_time');fc.keyframe_points.clear()
                for f,v in zip(ticks,values):
                    p=fc.keyframe_points.insert(float(f),float(v),options={'FAST'})
                    p.interpolation='LINEAR'
                fc.update()

def stage(shot,army,vets,edit):
    key=shot.objects['主投影 · 行营火与霜天'];foot=shot.objects['柱间侧光 · 石板']
    bier=shot.objects['王柩 · 六肩承重']
    performance(tree([bier,*vets]),[1,70,171,269,335],[1,39,93,146,173],(1,173))
    set_path(bier.parent,[(1,-.92,-1.01,0),(110,-.80,-1.01,0),(205,-.33,-1.01,0),
                          (285,.48,-1.01,0),(335,1.55,-1.01,0),(690,0,0,0)],1,690)
    heir=shot.objects['继位者'];giver=shot.objects['执冠人']
    performance(tree([heir,giver]),[140,183,216,239,252,283,324],
                [161,184,214,239,244,261,285],(140,324))
    set_path(heir.parent,[(140,0,0,0),(324,0,0,0)],140,324)
    for i in range(1,6):
        h=shot.objects['观礼 · '+str(i)]
        if i in (2,4):
            for o in tree([h]):
                if o.type=='MESH':
                    for field in ('hide_render','hide_viewport'):
                        fc=o.animation_data.action.fcurves.find(field)
                        for k in fc.keyframe_points:k.co.y=1
                        fc.update()
            continue
        first=153+(i-1)*5
        performance(tree([h]),[first,208,260,319],[first+12,199,222,257],(first,319))
        # Stand to either side of the coronation; a single native salute unfolds.
        x={1:-2.40,3:1.77,5:-2.85}[i];y=-.62-.16*(i%3)
        set_path(h,[(first,x-.12,y,0),(219,x,y,0),(272,x+.05,y,0),(319,x+.18,y,0)],first,319)
        for o in tree([h]):
            if o.type=='MESH':visibility(o,170,324)
    worker=shot.objects['立像 · 扶正工役']
    set_path(worker,[(302,2.02,-1.90,0),(354,2.17,-1.95,0),(394,2.33,-1.98,0),
                     (424,2.45,-2.02,0),(454,3.00,-1.61,0),(509,4.65,-.85,0)],302,509)
    for o in tree([worker]):
        if o.type=='MESH':visibility(o,322,509)
    rig=next(o for o in worker.children if o.type=='ARMATURE')
    final=rig.animation_data.nla_tracks[-1].strips[0];final.frame_end_raw=510
    fc=final.fcurves.find('strip_time');v=fc.evaluate(432)
    fc.keyframe_points[-1].co=(510,v+(510-432)*.49);fc.update()
    # Let the veteran take the weight on the silver shield, then linger beside
    # the monument. Stand-to-walk and the old military line retain their grips.
    lead=next(h for h in vets if any(o.get('source')=='trecc_feather_hd_01' for o in h.children_recursive))
    performance(tree([lead]),[417,465,511,544,581],[417,445,466,478,510],(417,574))
    shot.frame_set(606);bpy.context.view_layer.update()
    loc=lead.location.copy()
    set_path(lead,[(417,2.56,-.68,0),(460,1.68,-.73,0),(490,1.12,-.75,0),
                   (519,.72,-.71,0),(540,.48,-.70,0),(562,loc.x*.30+.12,-.67,0),
                   (584,loc.x*.72,-.64,0),(606,loc.x,loc.y,loc.z)],417,606)
    for h in vets:
        if h==lead:continue
        shot.frame_set(606);bpy.context.view_layer.update()
        end=h.location.copy();turn=h.rotation_euler.z
        rig=next(o for o in h.children if o.type=='ARMATURE')
        walk=next(t.strips[0] for t in rig.animation_data.nla_tracks if 'fatigued_walk' in t.strips[0].name)
        first=round(walk.frame_start)
        set_path(h,[(first,-4.05-.05*h['方阵列'],end.y,0),
                    (first+20,-3.70,end.y,0),(576,(end.x-3.62)*.5,end.y,0),
                    (606,end.x,end.y,end.z)],first,606)
        local_keys(h,'rotation_euler',[(first,(0,0,1.42)),(580,(0,0,1.43)),(606,(0,0,turn))],first,606)
        fc=walk.fcurves.find('strip_time')
        pts=fc.keyframe_points;pts[-1].co.y=pts[0].co.y+(pts[-1].co.x-pts[0].co.x)*.51;fc.update()
    # Give every rear file room to materialise beyond the lantern pool and
    # cover the last few paces at marching pace, without a dash on the downbeat.
    for h in army:
        if h not in vets:
            start=511+h['方阵排']*4+h['方阵列']*3
            arrive=618+h['方阵排']*4+h['方阵列']*2
            side=h['阵侧']
            set_path(h.parent,[(start,side*3.90,0,0),(start+22,side*3.45,0,0),(arrive,0,0,0)],start,arrive)
            rig=next(o for o in h.children if o.type=='ARMATURE')
            strip=next(t.strips[0] for t in rig.animation_data.nla_tracks if abs(t.strips[0].frame_start-start)<.01 and t.strips[0].action.get('source_clip')=='sws_walk_124_cm')
            fc=strip.fcurves.find('strip_time');p,q=fc.keyframe_points
            q.co.y=p.co.y+(q.co.x-p.co.x)*.59;fc.update()
        if h['阵侧']==-1:
            p=next(o for o in h.children_recursive if o.get('source')=='hellenic_longpike_01')
            shake=p.animation_data.action.fcurves
            for fc in shake:
                if fc.data_path!='delta_rotation_euler':continue
                idx=fc.array_index
                for k in fc.keyframe_points:
                    if 758<=k.co.x<=837:
                        t=(k.co.x-758)/79
                        k.co.y=math.radians(4.2 if idx==1 else 1.0 if idx==2 else 0)*math.sin(math.pi*t)**2*math.sin(3.1*math.pi*t+h['方阵列']*.54)
                fc.update()
    elephant=shot.objects['叙利亚战象']
    # Lengthen the anticipation and recovery. All four tusk contacts retain
    # their original source times and the rider has the same clock as the mount.
    performance(tree([elephant]),[692,746,775,788,806,839,917],
                [710,742,771,788,806,831,896],(710,896))
    for o in tree([elephant]):
        if o.type=='MESH':visibility(o,692,917)
    for h in [o for o in shot.objects if o.type=='EMPTY' and o.name.startswith('战马与伙伴骑兵')]:
        performance(tree([h]),[853,890,935,980],[887,908,937,969],(887,969))
        for o in tree([h]):
            if o.type=='MESH':visibility(o,853,980)
    wander=shot.objects['异乡 · 跪伏']
    set_path(wander.parent,[(966,-2.50,0,0),(985,-2.06,0,0),(1005,-1.39,0,0),
                            (1027,-.95,0,0),(1110,-.95,0,0)],966,1110)
    for h in [o for o in shot.objects if 'settled' in o]:
        rig=next(o for o in h.children if o.type=='ARMATURE')
        stop=next(t.strips[0] for t in rig.animation_data.nla_tracks if t.strips[0].action.get('source_clip')=='sws_walk_to_stand')
        end_walk=stop.frame_start;settle=h['settled']
        first=max(h['first']+2,end_walk-69)
        # Enter the Roman light already on the approach to the final mark.
        # Native step, foot correction, curved shield and standard share time.
        performance(tree([h]),[1112,1202,1280,1317,settle,1404,1596],
                    [first,first+(end_walk-first)*.24,first+(end_walk-first)*.69,end_walk,settle,1404,1596],
                    (h['first'],1596))
        for o in tree([h]):
            if o.type=='MESH':visibility(o,1112,1596)
    # Remove fast traversals between inherited light keys. A single moving
    # emitter describes the entire arc; tiny movement of the light can otherwise
    # throw a slow actor's shadow rapidly across the stone.
    marks=[(1,-2.98,-6.90,.84,-1.40,1.38),(85,-2.64,-6.90,.76,-1.04,1.48),
           (162,-2.20,-6.89,.66,-.52,1.56),(236,-.94,-6.85,.60,-.03,1.70),
           (293,1.65,-6.82,.70,.28,1.64),(361,5.31,-6.78,.84,.38,1.64),
           (430,8.16,-6.78,.93,.47,1.64),(501,8.16,-6.70,.87,.36,1.55),
           (551,6.43,-6.65,.64,.15,1.55),(611,2.41,-6.46,.53,-.10,1.70),
           (673,.46,-6.40,.53,-.13,1.82),(743,1.45,-6.40,.73,-.51,1.58),
           (792,1.67,-6.40,.73,-.49,1.60),(840,1.72,-6.40,.72,-.42,1.65),
           (901,1.03,-6.42,.46,-.10,1.72),(946,1.82,-6.55,.37,.02,1.63),
           (997,4.95,-6.60,.29,.27,1.52),(1040,7.17,-6.70,.20,.35,1.46),
           (1081,7.30,-6.71,.22,.35,1.43),(1155,3.98,-6.68,.66,.35,1.64),
           (1220,1.5,-6.67,.90,.10,1.78)]
    local_keys(key,'delta_location',[(1,(0,0,0)),(1596,(0,0,0))],1,1596)
    local_keys(key,'delta_rotation_euler',[(1,(0,0,0)),(1596,(0,0,0))],1,1596)
    local_keys(key,'location',[(f,(x,y,z)) for f,x,y,z,_,_ in marks],1,1596)
    local_keys(key,'rotation_euler',[(f,(Vector((tx,0,tz))-Vector((x,y,z))).to_track_quat('-Z','Y').to_euler())
                                     for f,x,y,z,tx,tz in marks],1,1596)
    # Illuminate entrances on the incoming breath. Preserve the original
    # painting in diffuse light when one set of performers gives way to another.
    def envelope(light,points):
        curve=light.data.animation_data.action.fcurves.find('energy')
        values={f:curve.evaluate(f) for f in range(points[0][0],points[-1][0]+1)}
        for (a,va),(b,vb) in zip(points,points[1:]):
            for f in range(a,b+1):
                t=(f-a)/(b-a);mult=va+(vb-va)*t*t*(3-2*t)
                light.data.energy=max(0,values[f]*mult)
                light.data.keyframe_insert(data_path='energy',frame=f)
    for light in (key,foot):
        envelope(light,[(125,1),(149,.79),(164,.26),(169,0),(175,0),(192,.34),(211,.88),(222,1)])
        envelope(light,[(282,1),(302,.75),(316,.19),(321,0),(326,0),(342,.36),(362,.91),(370,1)])
    curve=key.data.animation_data.action.fcurves.find('energy')
    for pt in curve.keyframe_points:
        if pt.co.x>=1109:pt.co.y=0
    curve.update()
    # The sung track remains untouched. Keep the gesture Foley under the
    # quieter pace, including the three wood/stone accents on the inherited edit.
    shot.frame_set(1)
