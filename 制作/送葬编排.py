"""Stage the processions on the existing projection plane."""
from math import radians,sin,pi
from mathutils import Vector
from 送葬舞台 import *

HELM='trecc_phrygian_helmet_macedone_feather_04'
FEATHERS='trecc_feather_hd_01'
HD_ARMOUR='linothorax_alexander_hd_01'
ROYAL_BODY='summ_alexander_cinematic_skin'
WREATH='trecc_laurel_hd_01_pilos_v1'
COFFIN='phar_egy_goldmine_sarcophagus_01_piece01_destruct01'
WALK='sws_walk_124_cm'
VETS=[]
def key_visitors():
    for label in ['送别 · 垂首孤马','送别 · 空车','灯下 · 女子','廊下 · 旧人','霜光 · 鬓边发丝']:
        o=bpy.data.objects.get(label)
        if o:remove_tree(o)
    for name in ['复原彩石 · 细釉','庞贝原画 · 彩石与哑光灰浆']:
        nt=bpy.data.materials[name].node_tree;inp=nt.nodes['Principled BSDF'].inputs['Emission Color']
        for link in list(inp.links):nt.links.remove(link)
        inp.default_value=(0,0,0,1)

def procession():
    bier=obj('王柩 · 六肩承重')
    for f in range(1,174,2):
        key(bier,'location',f,(-3.35+(f-1)*.0415,-.68,1.25+.018*sin(f*2*pi/28)))
    sarc=model(COFFIN);sarc.parent=bier;sarc.rotation_euler.z=radians(90)
    sarc.scale=(.73,.92,1.02);sarc.location.z=.005;visible(sarc,[(1,173)])
    cloth=model('hellenic_companion_cloak');cloth.data=cloth.data.copy();cloth.parent=bier
    for v in cloth.data.vertices:
        x,y,z=v.co
        across=x*1.65
        v.co=((z-1.07)*1.47,across,.66-(max(0,abs(across)-.23)*1.65)+y*.12)
    visible(cloth,[(1,173)])
    for y in (-.245,.245):
        shaft=model('hellenic_lance_01');shaft.parent=bier
        shaft.scale=(1.07,1.23,1.23);shaft.location=(-1.35,y,-.02);visible(shaft,[(1,173)])
    # The simple king's helm rests on the lid, without the veteran's feather crest.
    helm=model('hellenic_boeotian');helm.data=helm.data.copy()
    for v in helm.data.vertices:v.co.z-=1.534
    helm.parent=bier;helm.location=(.39,-.015,.655);helm.rotation_euler=(radians(-7),0,radians(70))
    visible(helm,[(1,173)])
    # Select distinct front-file soldiers from the existing battle. No switch of rig at the assembly.
    roots=[o for o in army.objects if o.get('阵侧')==-1]
    picks=[(0,4),(1,2),(2,0),(0,2),(1,4),(2,3)]
    shot.frame_set(606)
    ends=[]
    for rank,file in picks:
        h=next(o for o in roots if o['方阵排']==rank and o['方阵列']==file)
        ends.append((h, h.location.copy(),h.delta_location.copy(), h.rotation_euler.z,h.scale.x))
    for i,(h,end,delta,angle,sz) in enumerate(ends):
        a=rig_of(h);first=417 if i==0 else 514+7*(i-1)
        row,col=divmod(i,3);dx=1.37-col*1.26
        y=-.68+(-.345 if row==0 else .345)
        dx-=row*.54
        size=.88+(.012 if i%2 else 0)
        for o in mesh_children(h):
            src=o.get('source','')
            if src=='hellenic_thracian_1' and i==0:visible(o,[])
            elif 'pike' in src and i==0:visible(o,[])
            elif 'pike' in src or 'shield' in src:visible(o,[(first,862)])
            else:visible(o,[(1,173),(first,862)])
        if i==0:
            for part in [HELM,FEATHERS]:skin(a,part,[(1,173),(first,862)])
        for f in [1,173,first,565]:key(h,'scale',f,(size,)*3)
        key(h,'scale',606,(sz,)*3)
        for f in [1,173,first,565]:key(h,'delta_location',f,(0,0,0))
        key(h,'delta_location',606,delta)
        reveal=.64 if i==0 else .08
        entrance=[(first,3.24,-.63,0,-83),(460,1.18,-.75,0,-83),(480,.32,-.78,0,-81),
                  (518,.13,-.66,0,-72),(538,-.08,-.67,0,-72)] if i==0 else [
                      (first,3.52+.14*(i%2),-.63-.13*(i%3),0,-83)]
        paths(h,[(1,-3.35+dx,y,0,68 if i==0 else 86),
                 (173,-3.35+172*.0415+dx,y,0,68 if i==0 else 86),
                 *entrance,(571,end.x+delta.x+.49+.11*i,end.y,0,-79),
                 (588,end.x+delta.x+reveal+.1,end.y,0,-33),
                 (606,end.x+reveal,end.y,end.z,57 if i==0 else angle*180/pi),
                 (648,end.x,end.y,end.z,angle*180/pi)])
        add_clip(a,WALK,1,173,.87,.13*(i%3)+.34*row)
        side='right' if row==0 else 'left'
        grip=point('棺杠 · 掌根 '+str(i+1),bier,(dx+.14,-.245 if row==0 else .245,-.02))
        ik(a,side,grip,[(1,1),(173,1),(174,0)])
        add_clip(a,'sws_fatigued_walk_01' if i%2==0 else 'sws_fatigued_walk_03',
                 first,581,.67,i*.13)
        add_clip(a,'sws_walk_to_stand',575,609,1,0,False,6).blend_out=7
        VETS.append(h)
        if i==0:continue
        # Raise the carried spear from its walking rest before the native ready strip takes over.
        p=next(o for o in mesh_children(h) if o.get('source')=='hellenic_longpike_01')
        aim=next((c for c in p.constraints if c.type=='DAMPED_TRACK'),None)
        if aim:
            for f,v in [(first,0),(579,0),(606,1)]:
                aim.influence=v;aim.keyframe_insert(data_path='influence',frame=f)
        saved=p.rotation_euler.copy()
        for f in range(first,605,4):
            shot.frame_set(f)
            wrist=a.matrix_world@a.pose.bones[p.parent_bone].matrix
            pitch=.11*sin(i+f*.06)
            # Keep the native shaft gripped at the animated palm.
            direction=Vector((-.26+pitch,.065*(i%3-1),1))
            up=direction.to_track_quat('X','Z')
            key(p,'rotation_euler',f,(wrist.to_quaternion().inverted()@up).to_euler())
        key(p,'rotation_euler',606,saved)
    return bier

def coronation():
    clothed=['roman_skin1_shape1','hellenic_tunic1','hellenic_bronze_cuirass_a']
    h,heir=actor('继位者','rome_man_game',clothed+['roman_hair_grey_01','hellenic_companion_cloak'],140,324,.89)
    g,bearer=actor('执冠人','rome_man_game',clothed+['hellenic_kausia'],140,324,1.02)
    for root,dx,dy in [(h,0,0),(g,-.38,.025)]:
        paths(root,[(140,-2.86+dx,-1.24+dy,0,82),(197,-1.15+dx,-1.24+dy,0,82),
                    (229,-.32+dx,-1.24+dy,0,82),(251,.23+dx,-1.24+dy,0,82),
                    (324,3.75+dx,-1.24+dy,0,82)])
    add_clip(heir,WALK,140,324,.85,.1);add_clip(bearer,WALK,140,324,.85,.46)
    top=empty_on_head('桂冠 · 发际',heir,(0,-.022,1.69))
    crown=model(WREATH);crown.data=crown.data.copy()
    # The local Greek laurel has a complete leaf band around the brow.
    for v in crown.data.vertices:
        x,y,z=v.co;v.co=(x*1.10,y*1.04,(z-1.679)*1.13)
    holder=obj('桂冠 · 行进轨迹')
    shot.frame_set(239);bpy.context.view_layer.update()
    holder.parent=top
    holder.matrix_parent_inverse=top.matrix_world.to_3x3().inverted().to_4x4()
    crown.parent=holder
    crown.rotation_euler.z=radians(82)
    for f,x,z in [(140,-.43,-.24),(185,-.41,-.22),(202,-.31,.005),(216,-.16,.19),
                  (228,-.015,.135),(239,0,0),(324,0,0)]:
        key(crown,'location',f,(x,-.01,z))
    visible(crown,[(140,324)])
    for side,offset in [('left',-.094),('right',.094)]:
        palm=point('授冠 · '+side,crown,(offset,.006,-.018))
        ik(bearer,side,palm,[(140,.88),(192,1),(238,1),(244,.9),(254,0),(324,0)])
    # Only a small number of profiles occupy the light at the same instant.
    for i,(x,y,turn) in enumerate([(-1.98,-.61,-125),(1.40,-.80,145),(-1.46,-.68,-144),
                                   (2.05,-.55,147),(-2.23,-1.27,-108)]):
        is_civil=i in (1,2)
        wear=(['dk_caucassian_skin_female','dk_female_eastern_head1_skin1',
               'dk_lead_dress_eastern_egypt_female','celtic_female_hair01_brown']
              if is_civil else clothed+['hellenic_boeotian'])
        root,a=actor('观礼 · '+str(i+1),'rome_man' if is_civil else 'rome_man_game',wear,153+i*5,319,.72+i*.015)
        entry=84 if x<0 else -84
        depart=-84 if x<0 else 84
        paths(root,[(153+i*5,x+(-1.8 if x<0 else 1.5),y,0,entry),
                    (190+i*2,x+(-.19 if x<0 else .19),y,0,entry),
                    (199+i*2,x,y,0,turn),(269+i*3,x+.07,y,0,turn+13),
                    (284+i*2,x+(-.10 if x<0 else .10),y,0,depart),
                    (319,-3.78 if x<0 else 3.78,y,0,depart)])
        stride='gen_walk' if is_civil else WALK
        salute='gen_stand_idle_5' if is_civil else ('sws_stand_celebrate_002' if i!=4 else 'sps_celebrate_03')
        add_clip(a,stride,153+i*5,202+i*2,.94,.10*i)
        add_clip(a,salute,195+i*2,287+i*2,.79,.08*i,True,7)
        add_clip(a,stride,280+i*2,319,.96,.17*i,True,7)
    return crown
