"""The legion arrests its march on the last accent, then the light climbs."""
from math import radians,sin,pi,cos
from mathutils import Vector
import numpy as np
import bpy
from 展映场务 import collection,keys,keyframes,remove_curves,mesh,object_in,visible,retired,solids,tube,caster
from 展映共用 import local_frame
from 展映宫廷 import direction
from 共用 import LIB


def raise_eagle(scene,coll,standard,rig,root):
    # Reorient the local game asset so the real spread wings face the receiving wall.
    # The effigy and ferrule are cast separately from the pole on this oversize standard.
    data=np.load(LIB/'roman_marchingcamp_standardeagle_piece01_destruct01.npz')
    vs=data['v'];faces=data['t'];chosen=faces[np.min(vs[faces,2],axis=1)>1.755]
    selected=np.unique(chosen);lookup=np.zeros(len(vs),dtype=int);lookup[selected]=np.arange(len(selected))
    verts=[(float(y)*4.94,-float(x)*1.34,(float(z)-1.76)*.92+.53) for x,y,z in vs[selected]]
    eagle=mesh(coll,'帝国 · 展翼金鹰铸件',verts,lookup[chosen].tolist())
    staff=tube(coll,'帝国 · 鹰旗杆身',(0,0,-1.12),(0,0,.62),.024)
    emblem=object_in(coll,'帝国 · 举起军旗');eagle.parent=emblem;staff.parent=emblem
    # Small ribbons continue in the same breeze after the iron rank has halted.
    for i in range(5):
        x=(i-2)*.075
        vs=[];fs=[]
        for j in range(13):
            v=j/12;z=.62-.40*v;xx=x+.055*sin(v*7+i)
            vs.extend([(xx-.015,0,z),(xx+.015,.004,z)])
            if j:fs.append((j*2-2,j*2-1,j*2+1,j*2))
        cloth=mesh(coll,'鹰旗 · 尾带',vs,fs,emblem);cloth.modifiers.new('织带厚度','SOLIDIFY').thickness=.004
        cloth.shape_key_add(name='无风');key=cloth.shape_key_add(name='掠风')
        for p in key.data:
            v=max(0,(.62-p.co.z)/.40);p.co.x+=.12*v*v;p.co.y+=.035*v
        for h in range(46):
            key.value=(.52+.43*sin(h*.61+i));key.keyframe_insert(data_path='value',frame=local_frame(scene,57.0+.32*h))
    # The procession carries the pole at hip level, then presents it. The carrier
    # is visible against the wall in the same perspective as the effigy.
    # First keys lie outside the lantern; the wings never materialize on the wall.
    bearer_skele=rig
    wrist=rig.pose.bones['bn_righthand']
    frames=[(56.9,(3.35,-3.63,.70)),(58.2,(2.41,-3.76,.76)),(60.6,(1.10,-4.20,.81)),
            (63.0,(.29,-4.62,.80)),(64.62,(.19,-4.70,.86)),(65.0,(.17,-4.70,.91)),
            (65.56,(.17,-4.70,1.18)),(66.12,(.17,-4.70,1.37)),(68.3,(.17,-4.70,1.37)),
            (71.9,(.17,-4.70,1.37))]
    keys(scene,emblem,'location',[(t,(x,y+.86,z-.20)) for t,(x,y,z) in frames])
    keys(scene,emblem,'rotation_euler',[(57.0,(.14,-.38,-.18)),(62.2,(.10,-.22,-.06)),(64.75,(.08,-.10,0)),(65.92,(0,0,0)),(71.9,(0,0,0))])
    from 送葬舞台 import ik
    # Override the previous fixed-wrist pose for the presenting arm only.
    for b in rig.pose.bones:
        if any(q in b.name for q in ('rightarm','rightforearm','righthand')):
            for constraint in list(b.constraints):b.constraints.remove(constraint)
    grip=object_in(coll,'鹰旗 · 掌纹落处',parent=emblem);grip.location=(0,0,-.13)
    ik(rig,'right',grip,[(local_frame(scene,57.6),0),(local_frame(scene,59.4),1),(local_frame(scene,72),1)])
    for o in solids(emblem):visible(scene,o,56.8,72.1)
    retired(standard)
    return emblem


def legion(scene,coll):
    from 展映宫廷 import pose
    roman=sorted((h for h in scene.objects if h.get('settled') is not None),key=lambda h:h.name)
    assert len(roman)==8
    for i,h in enumerate(roman):
        row=i//4;j=i%4
        rig=next(o for o in h.children if o.type=='ARMATURE')
        original=next((o for o in solids(h) if '旗手' in o),None)
        for m in solids(h):visible(scene,m,56.60,72.15)
        remove_curves(h,{'location','scale','rotation_euler','delta_location','delta_rotation_euler'})
        h.delta_location=(0,0,0);h.rotation_euler=(0,0,radians(-37+6*j))
        h.scale=(1.,)*3
        wall_x=(-2.93,-1.43,.15,1.72)[j]+row*.62
        y=-3.34+.83*row+.07*sin(.9*i)
        x=.32+(wall_x-.32)*(y+7.65)/7.65
        if original:x=.18;y=-4.68
        # The marching bend is in world space. The light's perspective supplies
        # the growth; the men retain adult height from entrance to salute.
        x0=4.23+.51*j+row*.37
        pts=[(56.5,(x0+1.25,-.09-.11*row,0)),(57.88,(x0,-.22-.12*row,0)),
             (59.35,(x0*.55+x*.45,-.65-.21*row,0)),(62.25,(x*.79+x0*.21,y*.63,0)),
             (64.53,(x+.12,y+.11,0)),(64.96,(x,y,0)),(71.8,(x,y,0))]
        if original:
            pts=[(56.5,(4.42,-3.40,0)),(58.2,(2.68,-3.53,0)),(60.6,(1.38,-3.97,0)),(63,(.57,-4.39,0)),
                 (64.62,(.47,-4.47,0)),(65,(.45,-4.47,0)),(71.8,(.45,-4.47,0))]
            pts=[(t,(px,py+.86,pz)) for t,(px,py,pz) in pts]
        keys(scene,h,'location',pts)
        # Keep the existing upper-body weapon locks. Only the authored lower-body
        # locomotion and its phase change. Everyone plants the final foot together.
        if rig.animation_data:
            for tr in list(rig.animation_data.nla_tracks):rig.animation_data.nla_tracks.remove(tr)
        phase=(i*5%7)-3
        stride=pose(scene,rig,'sws_cr_heavy_walk_191cm',56.35+phase/24,64.94,phase+5,.69+i%3*.03,True)
        settle=pose(scene,rig,'sws_stand',64.82,72.16,0,.29,True,3)
        for o in solids(h):
            if o.get('source')=='roman_early_scutum':
                # A short vertical strike on the downbeat; the shield axis remains
                # stable when the feet and the cloak are in motion.
                keys(scene,o,'delta_location',[(57,(0,0,0)),(64.77,(0,.03,.09)),(65.0,(0,-.025,-.13)),(65.21,(0,0,-.07)),(71.8,(0,0,-.07))])
        # Each officer's crest is a solid arch with individual short horsehair tufts.
        if i in (0,3,5):
            head=rig.data.bones['bn_head']
            mount=object_in(coll,'罗马 · 盔顶鬃座',parent=rig);mount.parent_type='BONE';mount.parent_bone=head.name
            world=head.matrix_local.inverted()@Vector((0,.015,1.70))
            mount.location=world-Vector((0,head.length,0))
            for k in range(13):
                v=(k-6)/6;a=Vector((.20*v,0,.025*(1-v*v)));b=a+Vector((.032*v,.022,.115-.03*abs(v)))
                tu=tube(coll,'罗马 · 盔缨',a,b,.028,mount,r2=.014,n=7);visible(scene,tu,56.6,72.15)
        if original:raise_eagle(scene,coll,original,rig,h)
    return roman
