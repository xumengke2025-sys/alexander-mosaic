"""双枝月桂、欢庆人群、持续花雨和取自本机游戏的法罗斯灯塔与鹰旗。"""
from math import sin,cos,pi,radians
import importlib
import numpy as np
import bpy
import bmesh
from mathutils import Vector,Quaternion
from 共用 import LIB
from 展映共用 import local_frame
from 展映场务 import caster,solids,visible,retired,keys,fcurves,remove_curves,object_in
from 缓歌复剪 import track,ease,prop
from 撤架与对垒 import native

def laurels(s,stage):
    from 送葬舞台 import seat_palms
    heir=s.objects['继位者']
    crown=next(o for o in solids(heir) if o.get('source')=='trecc_laurel_hd_01_pilos_v1')
    # Keep the game's individually modelled leaves. The earlier solid radial
    # spikes were a second ornament outside the authentic leaf silhouette.
    retired(s.objects['桂冠 · 叶尖'])
    crown.data=crown.data.copy()
    bm=bmesh.new();bm.from_mesh(crown.data)
    clusters=[];unused=set(bm.verts)
    while unused:
        todo=[unused.pop()];row=[]
        while todo:
            v=todo.pop();row.append(v)
            for e in v.link_edges:
                vx=e.other_vert(v)
                if vx in unused:unused.remove(vx);todo.append(vx)
        clusters.append(row)
    for row in clusters:
        centre=sum((v.co for v in row),Vector())/len(row)
        if centre.y<-.060 and abs(centre.x)<.034:
            bmesh.ops.delete(bm,geom=row,context='VERTS')
    for v in bm.verts:v.co.z*=.68
    bm.to_mesh(crown.data);bm.free();crown.data.update()
    remove_curves(crown,{'scale'})
    crown.scale=(.79,)*3
    def tilt(angle):
        return (Quaternion((1,0,0),radians(angle))@Quaternion((0,0,1),radians(82))).to_euler()
    track(s,crown,'rotation_euler',[(10,tilt(19)),(17.25,tilt(19)),(18.64,tilt(33)),
             (19.13,tilt(33)),(19.92,tilt(0)),(26.8,tilt(0))])
    # Two narrow branches join at the nape and open at the forehead.
    for sign in (-1,1):
        route=[]
        for a in np.linspace(0,pi-.27,18):
            route.append((sign*.102*sin(a),.110*cos(a),-.012+.016*(1-cos(a))))
        stem=stage.tube('桂冠 · 编枝',route,.0036,crown,8)
        visible(s,stem,10,26.8)
    giver=next(o for o in s.objects['执冠人'].children if o.type=='ARMATURE')
    for tr in list(giver.animation_data.nla_tracks):
        if '掌面接触' in tr.strips[0].action.name:giver.animation_data.nla_tracks.remove(tr)
    for side,sign in [('left',-1),('right',1)]:
        anchor=s.objects['授冠 · '+side]
        coords=[v.co.copy() for v in crown.data.vertices if v.co.x*sign>.06]
        grip=min(coords,key=lambda p:(p-Vector((sign*.106,.007,-.002))).length)
        anchor.location=grip
    seat_palms([giver],142,253,1)
    crown['外形']='原包双枝叶片与开口额间，捧起和戴稳时实体同尺寸'
    return crown

def cheers(s,stage):
    # Open the central sight line and keep the added hands below or either side
    # of the wreath. All seven additions use independent native performances.
    people=[(-3.02,-.88,.88,True),(-2.52,-2.02,.77,False),(-1.65,-.67,.87,False),
            (1.22,-.72,.86,True),(1.96,-1.16,.83,False),(2.52,-2.08,.77,True),(3.02,-.74,.89,False)]
    roots=[]
    for j,(x,y,size,soldier) in enumerate(people):
        parts=['roman_skin1_shape1','hellenic_tunic1']
        parts+=['hellenic_officer_cuirass_01','hellenic_boeotian' if j%2 else 'hellenic_thracian_1'] if soldier else ['roman_hair_grey_01']
        h,rig=stage.actor('街旁观礼 '+str(j+1),parts)
        side=-1 if x<0 else 1
        h.scale=(size,)*3
        beat=[18.25,19.42,20.06,18.86,19.72,20.15,19.14][j]
        arrive=17.90+.10*(j%4)
        leaves=21.52+.10*(j%3)
        keys(s,h,'location',[(13.8,(x+side*(5.25+.21*(j%3)),y,0)),(15.7,(x+side*2.86,y,0)),
              (arrive-.53,(x+side*.31,y,0)),(arrive,(x,y,0)),(leaves,(x,y,0)),
              (leaves+.55,(x+side*.20,y-.04,0)),(25.65,(x+side*4.8,y-.17,0))])
        start=90 if side<0 else -90
        end=151 if side<0 else -153
        keys(s,h,'rotation_euler',[(14,(0,0,radians(start))),(arrive-.46,(0,0,radians(start))),
            (arrive+.44,(0,0,radians(end))),(leaves-.40,(0,0,radians(end))),
            (leaves+.62,(0,0,radians(270 if side<0 else -270)))])
        native(s,rig,'sws_walk_124_cm',13.65,arrive+.12,0,True,.80,j*3)
        native(s,rig,'sws_stand',arrive-.17,beat+.29,4,True,.55,j*4)
        celebrate=('sws_stand_celebrate_005','sps_celebrate_03','sws_stand_celebrate_002')[j%3]
        st=native(s,rig,celebrate,beat-.24,leaves+.38,5);st.blend_out=6
        native(s,rig,'sws_walk_124_cm',leaves+.05,26.7,7,True,.93,3*j)
        for o in solids(h):visible(s,o,13.65,26.67)
        h['身份']='披甲者' if soldier else '城中居民'
        roots.append(h)
    return roots

def petals(s,stage):
    old=sorted((o for o in s.objects if o.name.startswith('游行 · 玫瑰花瓣')),key=lambda o:o.name)
    petals=list(old)
    for j in range(24):
        # Reuse the real rose meshes and their UV-mapped cupped surfaces.
        ob=old[j%len(old)].copy();ob.animation_data_clear()
        stage.coll.objects.link(ob);ob.name='加冕 · 随风花瓣 '+str(j+1);petals.append(ob)
    rng=np.random.default_rng(3602)
    for j,ob in enumerate(petals):
        ob.animation_data_clear();ob.parent=None;ob.delta_location=(0,0,0)
        size=float(rng.uniform(.035,.068));ob.scale=(size,)*3
        start=15.05+j*.121+float(rng.uniform(-.045,.045))
        span=float(rng.uniform(2.18,3.25))
        tail=ease(.76,1,j/(len(petals)-2))
        span=(1-tail)*span+tail*(2.10+.05*(j%4))
        h=float(rng.uniform(3.85,4.65));floor=.012
        x=float(rng.uniform(-3.42,3.08));y=float(rng.uniform(-3.02,-.60))
        phase=float(rng.uniform(0,2*pi));sway=float(rng.uniform(.09,.25))
        wind=float(rng.uniform(.18,.64));drift=float(rng.uniform(-.18,.13))
        if j==len(petals)-1:
            start=21.50;span=2.42;floor=.482
            x=-.73-wind;y=-2.24-drift
            ob['落在台基']=True
        end=start+span;hold=max(26.1,end+.4)+.12*(j%6)
        marks=[];turn=[]
        for u in np.linspace(0,1,17):
            bob=sin(pi*u)
            marks.append((start+span*u,(x+wind*u+sway*bob*sin(8*u+phase),
                 y+drift*u+.06*bob*cos(7*u+phase),floor+(h-floor)*(1-u**1.1))))
            turn.append((start+span*u,(phase+3.3*u,.28+2.1*u+.36*sin(6*u+phase),2.8*u)))
        keys(s,ob,'location',marks);keys(s,ob,'rotation_euler',turn)
        keys(s,ob,'scale',[(start,(size,)*3),(hold,(size,)*3),(hold+1.3,(.0002,)*3)])
        visible(s,ob,start,hold+1.35)
        # The last petal meets the casting plinth. Its shadow lands on the same
        # edge as the plinth's shadow even though the camera looks down at it.
        ob.visible_camera=not ob.get('落在台基',False)
        ob.visible_shadow=True;ob['开始飘落秒']=start;ob['落地秒']=end
        for lamp in (stage.light,s.objects['缓歌 · 廊口借光']):
            pool=lamp.light_linking.blocker_collection
            if ob.name not in pool.objects:pool.objects.link(ob)
    return petals

def roman_mesh(stage,pack,path,label,parent,height):
    archive=importlib.import_module('01_解包')
    archive.index_pack(archive.DATA/pack)
    model=archive.rmv.load(archive.raw(path))
    vs=[];fs=[];offset=0
    for part in model.lods[0].models:
        m=part.mesh
        if not len(m.indices):continue
        v=(m.positions+part.material.pivot)[:,[0,2,1]]*[1,-1,1]
        vs.append(v);fs.append(m.indices.reshape(-1,3).astype('i')+offset);offset+=len(v)
    v=np.vstack(vs);lo,hi=v.min(0),v.max(0)
    v-=np.array([(lo[0]+hi[0])*.5,(lo[1]+hi[1])*.5,lo[2]])
    v*=height/(hi[2]-lo[2])
    ob=stage.mesh(label,v.tolist(),np.vstack(fs).tolist(),parent)
    ob['来源']=pack+'/'+path
    return ob

def egypt(s,stage):
    palace=s.objects['展映 · 王庭 · 台标']
    for ob in solids(s.objects['展映 · 棕榈 · 植株']):retired(ob)
    tower=roman_mesh(stage,'models2_rome2.pack','rigidmodels/buildings/lighthouse_pharos/lighthouse_pharos_piece01_destruct01.rigid_model_v2',
                     '亚历山大 · 法罗斯灯塔',palace,2.37)
    # The original asset includes its quays. Leave room for the foundation on
    # the pavement as well as for the three stages of the shaft on the mural.
    tower.location=(1.62,-.91,.018);tower.rotation_euler.z=radians(12)
    sphinx=roman_mesh(stage,'models2.pack','rigidmodels/buildings/egyptian_statue_sphinx/egyptian_statue_sphinx_piece01_destruct01.rigid_model_v2',
                     '埃及 · 阶前斯芬克斯',palace,.65)
    sphinx.location=(-2.39,-.97,.016);sphinx.rotation_euler.z=radians(-80)
    key=stage.light.light_linking.blocker_collection
    alt=s.objects['缓歌 · 廊口借光'].light_linking.blocker_collection
    for o in (tower,sphinx):
        key.objects.unlink(o);alt.objects.link(o);visible(s,o,48.72,60.15)
    crown=prop(s,'异乡 · 埃及双王冠')
    crown.data=crown.data.copy()
    for v in crown.data.vertices:
        # The bottom band stays in the attendant's grip and on the brow. Give
        # the tall white inner crown, red rim and frontal projection headroom.
        z=v.co.z
        u=ease(.065,.45,z)
        v.co.z+=.138*u
        v.co.x*=1+.22*u;v.co.y*=1+.17*u
    crown.data.update()
    crown['形制']='法老王朝原包上下埃及双冠，保留底缘双掌位置'
    return tower,sphinx,crown

def aquila(s,stage):
    from 送葬舞台 import seat_palms
    emblem=s.objects['帝国 · 举起军旗'];finial=s.objects['帝国 · 展翼金鹰铸件']
    # Extract complete connected castings of the legionary standard, including
    # the bird, feet, perch and ferrule. Connected faces preserve the beak.
    with np.load(LIB/'roman_standard_eagle_01_lod1.npz') as model:
        v,faces=model['v'],model['t']
    _,weld=np.unique(np.round(v,4),axis=0,return_inverse=True)
    parent=list(range(int(weld.max())+1))
    def root(i):
        while i!=parent[i]:
            parent[i]=parent[parent[i]];i=parent[i]
        return i
    for a,b,c in weld[faces]:
        parent[root(b)]=root(a);parent[root(c)]=root(a)
    labels=np.array([root(i) for i in weld[faces[:,0]]])
    groups=[faces[labels==idx] for idx in np.unique(labels)]
    tris=np.vstack([g for g in groups if v[g,0].max()>2.02 and v[g,0].min()>1.88])
    used,indices=np.unique(tris,return_inverse=True)
    a,b,c=v[used].T
    points=np.column_stack((c*1.17,-b*1.17,.199+(a-1.894)*1.17))
    ma=bpy.data.meshes.new('罗马野战鹰旗 · 原包完整顶部铸件')
    ma.from_pydata(points.tolist(),[],indices.reshape(-1,3).tolist());ma.update()
    finial.data=ma;finial.rotation_euler.z=radians(28)
    finial['来源']='Rome II / roman_standard_eagle_01_lod1 · LOD0'
    staff=s.objects['帝国 · 鹰旗杆身']
    for v in staff.data.vertices:
        if v.co.z>0:v.co.z=.271
    for o in emblem.children:
        if '尾带' in o.name:retired(o)
    carrier=next(h for h in s.objects if h.get('settled') is not None and any('旗手' in o for o in solids(h)))
    carrier.delta_location.x-=.13
    weapon=s.objects['roman_pilum_heavy.001'];p=weapon.parent
    while p and p.get('settled') is None:p=p.parent
    assert p and p!=carrier
    p.delta_location.x+=.64
    rig=next(o for o in carrier.children if o.type=='ARMATURE')
    # The low marching grip and the raised presentation share the same shaft.
    # Bring the shaft inside the bearer's reach before solving the game arm.
    emblem.delta_location+=Vector((.128,.061,0))
    grip=s.objects['鹰旗 · 掌纹落处'];grip.location=(0,0,.03)
    seat_palms([rig],local_frame(s,56.30),local_frame(s,72.58),1)
    # The solved palm, including the game hand's finger offset, now controls
    # contact with the actual staff. It has no dependency on the visible mesh.
    return finial,carrier
