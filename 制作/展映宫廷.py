"""The king's bier, palace interruption, field standard and gallery transfer."""
from math import sin,cos,pi,radians
import numpy as np
import bpy
from mathutils import Vector
from 展映共用 import local_frame
from 展映场务 import collection,mesh,tube,oval,object_in,caster,visible,keys,keyframes,retired,solids,remove_curves

def native(coll,name,parent=None):
    import 送葬舞台 as lib
    ob=object_in(coll,'展映 · '+name,lib.geometry(name),parent);ob['source']=name;caster(ob)
    return ob


def pose(scene,rig,name,start,end,phase=0,speed=1,loop=False,blend=0):
    from 展映战阵 import clip
    import 游戏骨架 as rigs
    a,b=local_frame(scene,start),local_frame(scene,end)
    duration=rigs.action(name)[2]
    return clip(rig,name,a,b,phase,phase+(b-a)*speed if loop else duration,loop,blend)


def actor(scene,name,wardrobe,start,end):
    import 送葬舞台 as lib
    return lib.actor('展映 · '+name,'rome_man_game',wardrobe,local_frame(scene,start),local_frame(scene,end),1)


def bind_hand(scene,coll,rig,part,side,marks,start,end):
    from 送葬舞台 import attach
    ob=native(coll,part);attach(ob,rig,'bn_'+side+'hand',(0,0,0))
    align=object_in(coll,ob.name+' · 掌中轴线')
    keys(scene,align,'rotation_euler',marks)
    rot=ob.constraints.new('COPY_ROTATION');rot.target=align;rot.owner_space='WORLD';rot.target_space='WORLD'
    visible(scene,ob,start,end)
    return ob


def direction(x,y,z):
    return Vector((x,y,z)).to_track_quat('X','Z').to_euler()


def flag(coll,name,width,height,waves=2):
    verts=[];faces=[];cols=32;rows=10
    for j in range(rows+1):
        for i in range(cols+1):
            u=i/cols;v=j/rows
            t=sin(2*pi*waves*u+.5*v)
            verts.append(((u-.5)*width,.065*t+.023*sin(5*pi*u-v),height*(.5-v)+v*v*.045*sin(10*pi*u)))
            if i and j:
                a=j*(cols+1)+i;faces.append((a-cols-2,a-cols-1,a,a-1))
    ob=mesh(coll,name,verts,faces)
    mod=ob.modifiers.new('织边的厚度','SOLIDIFY');mod.thickness=.009
    return ob


def funeral(scene,coll):
    bier=scene.objects['王柩 · 六肩承重']
    # Use the measured shoulder/palm solve, walking velocity and phase of the six carriers.
    group=bier.parent;advance=object_in(coll,'展映 · 王柩进场');group.parent=advance
    keys(scene,advance,'location',[(10,(-.87,0,0)),(10.8,(-.65,0,0)),(12.40,(.84,0,0))])
    for ob in solids(bier):visible(scene,ob,10,17.12)
    carriers=[h for h in group.children if h!=bier and any(o.type=='ARMATURE' for o in h.children_recursive)]
    assert len(carriers)==6,('抬棺人数',len(carriers))
    scene.frame_set(40);graph=bpy.context.evaluated_depsgraph_get()
    wardrobe={o for h in carriers for o in solids(h) if not o.evaluated_get(graph).hide_render}
    for h in carriers:
        for ob in solids(h):
            if ob in wardrobe:visible(scene,ob,10,17.12)
            else:retired(ob)
    old=scene.objects['拥立 · 仪车']
    for o in solids(old):retired(o)
    for o in list(scene.objects):
        if o.name.startswith('游行 · 玫瑰花瓣'):retired(o)
    canopy=object_in(coll,'华盖 · 木架',parent=bier)
    for i,x in enumerate((-.98,.98)):
        for j,y in enumerate((-.46,.46)):
            pole=tube(coll,'华盖 · 鎏金角柱',(x,y,.13),(x,y,1.07),.026,canopy)
            tube(coll,'华盖 · 卷角',(x,y,1.02),(x*1.10,y*1.16,1.22),.054,canopy,r2=.008)
            knot=object_in(coll,'华盖 · 垂缨',parent=canopy);knot.location=(x*1.02,y*1.09,1.02)
            for k in range(5):
                tube(coll,'华盖 · 丝穗',((k-2)*.014,0,0),((k-2)*.030,.018,-.25-.025*cos(k)),.012,knot,r2=.005,n=7)
            keys(scene,knot,'rotation_euler',[(10+k*.36,(.055*sin(k*.73+i),.125*cos(k*.85+j),0)) for k in range(22)])
    verts=[];faces=[]
    for xx,rise in [(-1.11,0),(-.92,.055),(-.43,.17),(0,.28),(.43,.17),(.92,.055),(1.11,0)]:
        for yy,zz in [(-.52,.98),(-.45,1.06),(0,1.33),(.45,1.06),(.52,.98)]:
            verts.append((xx,yy,zz+rise*(1-abs(yy))))
    for k in range(6):
        for i in range(k*5,k*5+4):faces.append((i,i+1,i+6,i+5))
    roof=mesh(coll,'王柩 · 双坡华盖',verts,faces,canopy);roof.modifiers.new('盖板','SOLIDIFY').thickness=.035
    for o in solids(canopy):visible(scene,o,10,17.12)
    watcher,rig=actor(scene,'垂矛侍从',['roman_skin1_shape1','hellenic_tunic1','hellenic_officer_cuirass_01','hellenic_boeotian'],10,17.12)
    watcher.rotation_euler.z=radians(87)
    pose(scene,rig,'sws_fatigued_walk_03',10,17.2,8,.83,True)
    keys(scene,watcher,'location',[(10,(-5.95,-1.52,0)),(13.6,(-3.45,-1.52,0)),(17.14,(-.92,-1.52,0))])
    spear=bind_hand(scene,coll,rig,'hellenic_lance_01','right',[(10,direction(.90,.01,-.25)),(17.3,direction(.90,.01,-.25))],10,17.12)
    spear.scale=(.81,.9,.9)
    drape=flag(coll,'葬幡 · 倒伏遮光',2.95,3.18)
    keys(scene,drape,'location',[(15.95,(-3.45,-6.57,3.60)),(16.65,(-2.66,-6.57,3.38)),
                                 (16.91,(-1.16,-6.57,2.60)),(17.00,(-.14,-6.57,1.86)),
                                 (17.21,(-.12,-6.57,1.85)),(17.31,(.28,-6.57,.60)),(17.62,(.76,-6.57,-2.17))])
    keys(scene,drape,'rotation_euler',[(16.1,(.10,-.44,-.12)),(16.98,(0,-.06,0)),(17.21,(.12,-.04,0)),(17.62,(.9,.25,.12))])
    visible(scene,drape,15.9,17.7)
    # With the same piece of opaque funeral cloth between lens and primary lamp,
    # its passage can cover the frame even in the presence of the diffuse skylight.
    drape.visible_camera=True
    m=bpy.data.materials.new('丧幡 · 哑黑素麻');m.diffuse_color=(.003,.002,.0015,1);m.use_nodes=True
    b=m.node_tree.nodes['Principled BSDF'];b.inputs['Base Color'].default_value=(.00006,.000045,.00004,1);b.inputs['Roughness'].default_value=1
    b.inputs['Specular IOR Level'].default_value=.001;drape.data.materials.append(m)


def court(scene,coll):
    wardrobe=['roman_skin1_shape1','hellenic_tunic1','hellenic_officer_cuirass_01']
    king,kr=actor(scene,'继业者之王',wardrobe+['roman_hair_grey_01','hellenic_companion_cloak'],17.05,22.77)
    king.location=(.30,-1.79,0);king.rotation_euler.z=radians(-80)
    pose(scene,kr,'sws_stand',17.04,18.62,0,.6,True)
    pose(scene,kr,'sws_sync_def_001',18.48,19.74,0,1,False,4)
    pose(scene,kr,'sps_knockdown_b2_fd',19.58,21.16,0,1,False,4).extrapolation='HOLD_FORWARD'
    keys(scene,king,'location',[(17.0,(.30,-1.79,0)),(19.57,(.30,-1.79,0)),(20.01,(.58,-1.80,0)),(20.9,(.83,-1.82,0))])
    for j,(name,y,base,sign) in enumerate([('持短剑继业者',-1.67,-.64,1),('右侧持矛者',-2.13,1.25,-1)]):
        h,rig=actor(scene,name,wardrobe+['hellenic_phyrgian_elite' if j else 'hellenic_boeotian'],17.05,22.77)
        h.rotation_euler.z=radians(sign*87)
        keys(scene,h,'location',[(17.0,(base-sign*(3.0 if j else 2.25),y,0)),(18.5,(base,y,0)),
                                 (19.18,(base+.13*sign,y,0)),(20.1,(base+.24*sign,y,0)),(21.65,(base+.37*sign,y,0))])
        pose(scene,rig,'sws_cr_heavy_walk_191cm',17.0,18.60,.1*j,1.08,True)
        pose(scene,rig,'sws_sync_atk_001',18.48+.19*j,19.70+.20*j,0,1,False,4)
        pose(scene,rig,'sws_combat_ready_idle_1',19.58+.20*j,22.77,0,.73,True,5)
        blade=bind_hand(scene,coll,rig,'hellenic_shortpike_01' if j else 'hellenic_dagger','right',[
            (17.1,direction(sign*.63,.01,.7)),(18.5,direction(sign*.67,.03,.6)),(19.04+.15*j,direction(sign,0,.09)),
            (19.45+.15*j,direction(sign,0,-.18)),(20.3,direction(sign*.71,-.03,-.4))],17.05,22.8)
        if j:blade.scale=(.48,1.14,1.14)
    # A single continuous solid circlet. It follows the native head until released,
    # tumbles on a ballistic arc and leaves a visible resting object on the stone.
    import 送葬舞台 as lib
    brow=lib.empty_on_head('展映 · 王冠初位',kr,(0,-.01,1.73))
    crown=object_in(coll,'展映 · 翻落的王冠')
    for i in range(18):
        a=2*pi*i/18;b=2*pi*(i+1)/18
        p=(.142*cos(a),.130*sin(a),0);q=(.142*cos(b),.130*sin(b),0)
        tube(coll,'王冠 · 金箍',p,q,.018,crown,n=8)
        tip=(.165*cos((a+b)/2),.152*sin((a+b)/2),.068+.036*(i%3==0))
        tube(coll,'王冠 · 齿叶',p,tip,.022,crown,r2=.001,n=6)
    launch=19.51;f0=local_frame(scene,launch)
    pts=[]
    for f in range(local_frame(scene,17.0),f0+1,2):
        scene.frame_set(f);pt=brow.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.translation
        pts.append((f,tuple(pt)))
    scene.frame_set(f0);p=brow.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.translation.copy()
    pts.append((f0,tuple(p)));land=None
    for k in range(1,45):
        t=k/24;z=p.z+2.50*t-4.905*t*t
        if z<=.056:
            land=k;break
        pts.append((f0+k,(p.x+1.35*t,p.y-.17*t,z)))
    land=land or 40;end=Vector((p.x+1.35*land/24,p.y-.17*land/24,.052))
    for k,dx,z in [(0,0,.052),(4,.1,.104),(9,.19,.040),(15,.26,.023),(19,.28,.026)]:
        pts.append((f0+land+k,(end.x+dx,end.y,z)))
    keyframes(crown,'location',pts)
    keyframes(crown,'rotation_euler',[(f0,(0,.1,0)),(f0+land,(1.2,4.9,.67)),(f0+land+9,(.16,6.52,.92)),(f0+land+18,(.02,6.27,1.10))])
    for o in solids(crown):visible(scene,o,17.02,22.80)
    # Each runner travels at the measured speed of the game cycle.
    for j in range(4):
        start=20.05+.31*j;end=22.84
        y=-.93-.25*j
        h,rig=actor(scene,'冲过王庭 '+str(j+1),wardrobe+['hellenic_thracian_1'],start,end)
        h.rotation_euler.z=radians(90)
        speed=2.90+.13*j
        x=-4.4+j*.05
        keys(scene,h,'location',[(start,(x,y,0)),(end,(x+(end-start)*speed,y,0))])
        pose(scene,rig,'sws_cr_heavy_walk_191cm',start,end,j*2,speed/(1.55/.8),True)
        shield=bind_hand(scene,coll,rig,'hellenic_pikemen_shield_silver','left',[(start,(0,0,.22)),(end,(0,0,.15))],start,end)
        shield.scale=(1.17,)*3
        spear=bind_hand(scene,coll,rig,'hellenic_shortpike_01','right',[(start,direction(1,0,.36)),(end,direction(1,0,.22))],start,end)
        spear.scale=(.62,1,1)
    # A shield bearer crosses close to the lantern. The shield is a real convex
    # game mesh, with a trailing cloak behind it to prolong the leading-edge wipe.
    wipe,wr=actor(scene,'环盾掠灯',wardrobe+['hellenic_phyrgian_elite','hellenic_companion_cloak'],21.79,23.25)
    wipe.rotation_euler.z=radians(85)
    keys(scene,wipe,'location',[(21.78,(-2.95,-6.56,.02)),(22.18,(-1.05,-6.56,.02)),(22.59,(.01,-6.55,.02)),(23.24,(3.58,-6.49,.02))])
    pose(scene,wr,'sws_cr_heavy_walk_191cm',21.78,23.26,3,1.98,True)
    shield=bind_hand(scene,coll,wr,'hellenic_pikemen_shield_silver','left',[(21.8,(0,-.17,.02)),(23.26,(0,.11,-.13))],21.79,23.25)
    shield.scale=(1.42,1.17,1.44)
