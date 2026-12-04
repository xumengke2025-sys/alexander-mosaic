"""A Macedonian general trades his plumed helm for the double crown; all grips are posed."""
from math import sin,cos,pi,radians
import numpy as np
import bpy
from mathutils import Vector,Matrix,Quaternion,Euler
from 展映战阵器物 import smooth,native_poses,pose_mix,swing,hand_ik,palm,action_poses
from 展映战阵素材 import OUT
import 游戏骨架 as rigs

def robe(stage):
    # A tailored solid garment: shoulder mantle unfolds from the attendant's forearms.
    m=28;v=[];open_=[];faces=[]
    rings=[(.150,.120,.00),(.275,.175,-.09),(.320,.210,-.29),(.340,.235,-.62),(.393,.260,-.92)]
    for band,(rx,ry,h) in enumerate(rings):
        for i in range(m):
            theta=2*pi*i/m;flute=1+.08*sin(7*theta+.46*band)
            z=h+(.04*sin(theta*3) if band==4 else 0)
            open_.append((rx*cos(theta)*flute,ry*sin(theta)*flute+.048*(band/4),z))
            v.append((.19*cos(theta)+.009*band,.06*sin(theta),-.04*band+.017*cos(theta*3)))
            if band:faces.append(((band-1)*m+i,(band-1)*m+(i+1)%m,band*m+(i+1)%m,band*m+i))
    ob=stage.mesh('东方礼袍 · 展肩垂领',v,faces)
    solid=ob.modifiers.new('织物实边','SOLIDIFY');solid.thickness=.009
    ob.shape_key_add(name='抱在臂间');k=ob.shape_key_add(name='袍摆展开')
    for a,co in zip(k.data,open_):a.co=co
    for t,value in ((51.9,0),(52.55,.20),(53.31,.85),(53.75,1)):
        k.value=value;k.keyframe_insert(data_path='value',frame=stage.f(t))
    return ob

def palm_tree(stage,dec):
    root=stage.obj('棕榈 · 植株',parent=dec)
    root.location=(1.86,-.81,0);root.rotation_euler.z=radians(22);root.scale=(.92,)*3
    # Game bark is solid. The original frond cards are replaced with individual
    # ribbed, three-dimensional leaflets joined to arched rachises.
    trunk=stage.native('palm_date_a','椰枣树 · 原树干',root,stretch=(.26,.26,.236),part=0)
    with stage.source('palm_date_a') as d:
        trids=d['t'][d['part_ids']==0];vv=d['v'][np.unique(trids)];top=vv[vv[:,2]>np.percentile(vv[:,2],98.7)].mean(0)*(.26,.26,.236)
    origin=Vector(top);fronds=stage.obj('棕榈 · 风中叶冠',parent=root);fronds.location=origin
    rng=np.random.default_rng(684);verts=[];faces=[]
    for j in range(13):
        theta=2*pi*j/13+.13*sin(j*2);length=rng.uniform(.69,1.23)
        direction=Vector((cos(theta),sin(theta),0));across=Vector((-sin(theta),cos(theta),0))
        def mid(t):
            return direction*(length*t)+Vector((0,0,.28*sin(pi*t)*length-.31*t*t+.12*t))
        stem=stage.tube('棕榈叶轴 '+str(j),[mid(t) for t in np.linspace(0,1,9)],np.linspace(.012,.005,9),fronds)
        for k in range(2,20):
            t=k/21;h=.21*(sin(pi*t)**.59)+.015
            for sign in (-1,1):
                a=mid(t);b=a+across*(sign*h)+direction*.12+Vector((0,0,-.075))
                c=a.lerp(b,.50);w=direction*.018
                q=len(verts);verts.extend([tuple(a),tuple(c+w),tuple(b),tuple(c-w),tuple(c+Vector((0,0,.016)))])
                faces.extend([(q,q+1,q+4),(q+1,q+2,q+4),(q+2,q+3,q+4),(q+3,q,q+4),(q,q+3,q+2,q+1)])
    stage.mesh('棕榈 · 真实羽状叶',verts,faces,fronds)
    stage.mark(fronds,'rotation_euler',[(t,(.032*sin(t*2),.045*cos(t*2.3),.065*sin(t*2.9))) for t in np.arange(49,60,.75)])

def goblet(stage):
    holder=stage.obj('双耳金爵 · 握点')
    stage.lathe('金爵 · 深腹圈足',[(.007,-.17),(.112,-.17),(.121,-.158),(.053,-.141),(.035,-.116),
              (.030,-.071),(.065,-.064),(.109,-.037),(.145,.008),(.163,.074),(.17,.095),
              (.158,.097),(.146,.061),(.117,.005),(.084,-.032),(.016,-.048)],holder)
    for sign in (-1,1):
        points=[(sign*x,0,z) for x,z in ((.13,.025),(.231,.032),(.276,.135),(.25,.169),(.198,.155),(.164,.082))]
        stage.tube('金爵 · 高卷耳',points,[.018,.020,.018,.018,.016,.018],holder,10)
    return holder

def local_to_world(origin,yaw,point):return Vector(origin)+Matrix.Rotation(yaw,3,'Z')@Vector(point)
def world_to_local(origin,yaw,point):return Matrix.Rotation(-yaw,3,'Z')@(Vector(point)-Vector(origin))

def theatre(stage):
    start,end=49.0,60.0
    scenics=stage.obj('王庭 · 台标')
    stage.mark(scenics,'location',[(49.06,(6.95,0,0)),(49.61,(6.10,0,0)),(50.28,(0,0,0)),
                                  (58.20,(0,0,0)),(59.55,(-7.5,0,0))])
    palm_tree(stage,scenics)
    chair=stage.native('phar_egy_throne_01','异乡 · 带扶手高背王座',scenics)
    # The native backrest occupies negative Y. Leave it behind his left shoulder.
    chair.location=(-1.02,-2.10,0);chair.rotation_euler.z=radians(-109);chair.scale=(.86,.82,.89)
    bowl=stage.lathe('熏香炉 · 镂口吊盂',[(.012,0),(.065,.010),(.116,.036),(.141,.107),
              (.150,.153),(.132,.158),(.118,.095),(.075,.048),(.019,.030)],scenics)
    bowl.location=(1.28,-1.60,1.34)
    for i in range(3):
        an=i*2*pi/3;stage.tube('香炉 · 悬链',[tuple(bowl.location+Vector((.138*cos(an),.138*sin(an),.15))),
                  (1.28,-1.60,2.03),(1.28,-1.60,2.34)],.006,scenics)
    # Repurpose the original Babylonian brazier's lower foot as the counterweight on the arm.
    cenbase=stage.native('phar_bab_brazier_01_piece01_destruct01','熏香炉 · 巴比伦式灯座',scenics,stretch=(.088,.088,.12))
    cenbase.location=(1.71,-1.54,.02)
    stage.tube('香炉 · 悬梁',[(1.71,-1.54,.4),(1.71,-1.54,2.21),(1.62,-1.55,2.37),(1.28,-1.60,2.34)],.024,scenics)
    king,kr=stage.actor('卸盔者',['roman_skin1_shape1','hellenic_tunic1','hellenic_officer_cuirass_01'])
    servant,sr=stage.actor('奉冠人',['roman_skin1_shape1','hellenic_tunic1','hellenic_companion_cloak'])
    king.parent=servant.parent=scenics
    nn,pp,standing=native_poses('sws_stand');_,_,seated=native_poses('horse_rider_stand')
    _,_,walking=native_poses('sws_walk_124_cm')
    kh=nn.index('bn_head');pelvis=nn.index('bn_spine')
    crown=stage.native('phar_egy_gen_crown_pschent','异乡 · 埃及双王冠',scenics,
                    offset=(0,0,1.55),stretch=(1.27,1.05,1.20))
    helm=stage.native('trecc_phrygian_helmet_macedone_feather_04','弃下的马其顿头盔',scenics,offset=(0,0,1.55))
    # The crest is a volume of horsehair. A row of physical strands tapers behind it.
    stage.tube('盔脊 · 高冠鬃束',[(0,.16,.21),(0,.13,.42),(0,.04,.52),(0,-.09,.50),(0,-.14,.36)],
                 [.046,.055,.050,.033,.018],helm)
    shaft=stage.native('hellenic_lance_01','弃下的长矛',scenics,stretch=(.72,.94,.94));shaft.rotation_mode='QUATERNION'
    mantle=robe(stage);mantle.parent=scenics
    cup=goblet(stage);cup.parent=scenics
    kposes=[];sposes=[];times=[];k_yaw=radians(71);s_yaw=radians(-81)
    lip_bind=np.linalg.inv(rigs.bind('rome_man_game')[kh])@np.array([0,-.109,1.555,1])
    crown_contact=[];cup_contact=[]
    def position(ob,f,p,ang=None):
        ob.location=p;ob.keyframe_insert(data_path='location',frame=f)
        if ang is not None:ob.rotation_euler=ang;ob.keyframe_insert(data_path='rotation_euler',frame=f)
    for f in range(stage.f(start),stage.f(end)+1,2):
        t=10+(f-1)*stage.scene.render.fps_base/stage.scene.render.fps
        seat=float(smooth([(53.91,0),(54.94,1)],t))
        tilt=float(smooth([(54.35,0),(55.15,-7),(55.86,-20),(56.21,-21),(56.55,0),(57.13,8)],t))
        alarm=float(smooth([(55.98,0),(56.32,-4),(56.68,36),(57.25,45)],t))
        ko=Vector((float(smooth([(49.7,-.48),(53.85,-.48),(54.52,-.72),(54.96,-.87)],t)),-2.22,0))
        so=Vector((float(smooth([(49.9,1.40),(51.6,.45),(52.40,.11),(53.62,.04),(54.20,.35),(55.7,.56)],t)),-2.075,0))
        position(king,f,ko,(0,0,k_yaw));position(servant,f,so,(0,0,s_yaw))
        stand=standing[(f//2)%len(standing)].copy()
        sit=seated[(f//2)%len(seated)].copy()
        # The riding action's neutral pelvis is authored over a saddle. Register it to the seat pan.
        sit[:,:3,3]+=np.array([0.,.58,.69])-sit[pelvis,:3,3]
        sit[:,1,3]-=.58
        w=pose_mix(stand,sit,seat)
        swing(w,pp,nn.index('bn_spine1'),Quaternion((1,0,0),radians(-tilt*.48)))
        swing(w,pp,nn.index('bn_neck'),Quaternion((1,0,0),radians(-tilt*.74)))
        swing(w,pp,kh,Quaternion((0,0,1),radians(alarm)))
        sw=walking[(f-stage.f(49.3))%len(walking)].copy() if t<51.50 else standing[(f//2+11)%len(standing)].copy()
        sw[:,:2,3]-=(sw[0,:2,3]-standing[0,0,:2,3])[None,:]
        head=Vector(w[kh,:3,3]);head_world=local_to_world(ko,k_yaw,head)
        helmet_loc=head_world+Vector((0,0,.018))
        if t>50.78:
            helmet_loc=Vector(smooth([(50.78,(-.446,-2.23,1.575)),(51.10,(-.24,-2.26,1.87)),
                   (51.32,(-.10,-2.28,1.80)),(51.56,(.16,-2.36,1.99)),(51.94,(.58,-2.52,.14)),
                   (52.06,(.63,-2.52,.27)),(52.27,(.70,-2.52,.106))],t))
        roll=float(smooth([(50.9,0),(51.34,14),(51.94,144),(52.25,114)],t))
        position(helm,f,helmet_loc,(0,radians(roll),k_yaw))
        if t<52.09:cup_pos=Vector((-.76,-2.49,.68))
        else:cup_pos=Vector(smooth([(52.1,(-.76,-2.49,.68)),(54.66,(-.76,-2.49,.68)),
            (55.02,(-.35,-2.48,1.02)),(55.39,(-.39,-2.51,1.38)),(55.72,(-.72,-2.41,1.44)),
            (56.20,(-.73,-2.41,1.45)),(56.64,(-.43,-2.48,1.00)),(57.45,(-.37,-2.40,.94))],t))
        cup_angle=float(smooth([(55.02,0),(55.42,-18),(55.78,-61),(56.2,-65),(56.67,-3)],t))
        rotation=Euler((radians(8),radians(cup_angle),radians(5)))
        mouth=local_to_world(ko,k_yaw,(w[kh]@lip_bind)[:3])
        rim=rotation.to_matrix()@Vector((-.164,0,.095))
        drink=float(smooth([(55.2,0),(55.72,1),(56.20,1),(56.59,0)],t))
        cup_pos=cup_pos.lerp(mouth-rim,drink)
        position(cup,f,cup_pos,rotation)
        if drink>.999:cup_contact.append((cup_pos+rim-mouth).length)
        if t<51.32:handgoal=world_to_local(ko,k_yaw,helmet_loc+Vector((.022,-.055,.16)))
        elif t<54.4:handgoal=Vector((.36,-.16,1.02))
        else:handgoal=world_to_local(ko,k_yaw,cup_pos+rotation.to_matrix()@Vector((-.06,-.095,-.018)))
        if t<50.7:handgoal=Vector(smooth([(49.9,(.33,-.18,.98)),(50.70,handgoal)],t))
        hand_ik(w,nn,pp,'right',handgoal,(.54,.05,1.38))
        spear_pos=Vector(smooth([(50.10,(-.14,-2.06,1.02)),(51.08,(-.15,-2.06,1.04)),
             (51.38,(.075,-2.06,1.23)),(51.84,(.59,-2.05,.08)),(52.13,(.76,-2.04,.057))],t))
        spear_ang=float(smooth([(50.72,75),(51.31,59),(51.79,7),(52.12,1.45)],t))
        position(shaft,f,spear_pos);shaft.rotation_quaternion=Vector((cos(radians(spear_ang)),.17,sin(radians(spear_ang)))).to_track_quat('X','Z')
        shaft.keyframe_insert(data_path='rotation_quaternion',frame=f)
        left=world_to_local(ko,k_yaw,spear_pos) if t<51.45 else Vector((-.35,-.17,.86 if seat<.1 else .68))
        hand_ik(w,nn,pp,'left',left,(-.53,.12,1.18))
        # The same crown object follows both palms and then the recipient's head.
        if t<53.69:
            royal=Vector(smooth([(49.8,(1.16,-2.10,1.10)),(51.60,(.33,-2.15,1.18)),
               (52.34,(.18,-2.16,1.52)),(52.90,(-.27,-2.21,1.79)),(53.21,(-.48,-2.22,1.81)),
               (53.69,head_world+Vector((0,0,.03)))],t))
        else:royal=head_world+Vector((0,0,.03))
        position(crown,f,royal,(0,0,k_yaw+radians(alarm)))
        collar=Vector(smooth([(49.9,(1.21,-1.97,1.02)),(51.78,(.36,-1.97,1.08)),
               (52.39,(.02,-2.04,1.42)),(52.86,(-.36,-2.14,1.45))],t)) if t<52.9 else local_to_world(ko,k_yaw,w[nn.index('bn_neck'),:3,3])+Vector((0,0,-.08))
        position(mantle,f,collar,(0,0,k_yaw))
        # Solve both arms from a shared, planted root. The step towards the king
        # precedes the lift, so bent arms remain long enough to lower the real crown.
        goals={side:royal+Vector((sign*.095,-.045,.035)) for side,sign in [('left',-1),('right',1)]}
        unrobe=float(smooth([(52.26,0),(52.59,1)],t))
        goals['left']=(collar+Vector((.12,-.014,0))).lerp(goals['left'],unrobe)
        correction=so.copy()
        for _ in range(6):
            for side,goal in goals.items():
                upper,fore=[Vector(sw[nn.index('bn_'+side+joint),:3,3]) for joint in ('arm','forearm')]
                reach=(upper-fore).length+(fore-palm(sw,nn,side)).length-.012
                shoulder=local_to_world(correction,s_yaw,upper)
                delta=goal-shoulder
                radius=max(.015,reach**2-delta.z**2)**.5
                delta.z=0
                if delta.length>radius:correction+=delta.normalized()*(delta.length-radius)
        assist=float(smooth([(50.45,0),(51.40,1),(53.75,1),(54.44,0)],t))
        so=so.lerp(correction,assist)
        position(servant,f,so,(0,0,s_yaw))
        for side,sign in [('left',-1),('right',1)]:
            goal=goals[side]
            weight=float(smooth([(49.2,0),(51.04,.91),(52.60,1),(53.68,1),(54.27,0)],t))
            target=palm(sw,nn,side).lerp(world_to_local(so,s_yaw,goal),weight)
            hand_ik(sw,nn,pp,side,target,(sign*.49,.04,1.30))
            if 52.60<=t<=53.68:crown_contact.append((local_to_world(so,s_yaw,palm(sw,nn,side))-goal).length)
        kposes.append(w);sposes.append(sw);times.append(f)
    action_poses(kr,'帝王 · 脱盔弃矛仰饮惊转',nn,pp,kposes,times)
    action_poses(sr,'侍从 · 捧冠展袍加冕',nn,pp,sposes,times)
    for ob in scenics.children_recursive:
        if ob.type=='MESH':stage.show(ob,start,end)
    chair['资产来源']='Total War PHARAOH DYNASTIES / phar_egy_throne_01'
    crown['资产来源']='Total War PHARAOH DYNASTIES / phar_egy_gen_crown_pschent'
    crown['授冠双掌最大偏差米']=max(crown_contact);cup['饮酒杯缘最大偏差米']=max(cup_contact)
    # Place the seated head and cup against the quieter exposed plaster. Both
    # actors and all the contact props share this one stage-space adjustment.
    acting=stage.obj('王庭 · 椅前表演区',parent=scenics)
    for ob in (king,servant,chair,crown,helm,shaft,mantle,cup):ob.parent=acting
    acting.location=(-.49,-.27,0)
    print('COURT_CONTACT_METRES',max(crown_contact),max(cup_contact),flush=True)
    return bowl
