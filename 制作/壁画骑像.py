"""Cast a full three-dimensional equestrian portrait from the weighted LOD0 game meshes."""
from math import radians, atan2, sin, cos
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector, Quaternion
from 共用 import ASSET, LIB, ART
import 游戏骨架 as game

def portrait(head, append):
    """Model the documented Pompeii profile as a double-sided sculpted relief."""
    from PIL import Image, ImageDraw, ImageFilter
    outline=[(174,374),(166,349),(165,307),(154,297),(148,305),(149,289),(135,281),
             (128,271),(130,259),(124,262),(129,245),(127,238),(136,223),(133,222),
             (138,208),(148,197),(137,201),(150,186),(167,181),(173,164),(185,151),
             (198,141),(215,138),(229,128),(247,131),(255,124),(273,127),(282,136),
             (294,136),(289,145),(302,150),(295,153),(309,169),(302,168),(310,188),
             (302,181),(304,202),(297,195),(292,205),(292,219),(297,225),(291,229),
             (289,239),(291,249),(300,275),(297,281),(284,282),(281,290),(287,294),
             (282,298),(285,301),(282,309),(276,311),(276,323),(268,334),(256,337),
             (251,345),(255,362),(266,373),(243,383),(207,385)]
    mask=Image.new('L',(400,440));ImageDraw.Draw(mask).polygon(outline,fill=255)
    # The original tesserae determine the fall of the cheek, mouth and hair waves.
    with Image.open(ART) as im:
        face=im.crop((880,1170,1280,1610)).convert('L').filter(ImageFilter.GaussianBlur(1.6))
    xx,yy=np.meshgrid(np.arange(122,313,2),np.arange(122,389,2))
    part=np.asarray(mask)[yy,xx]>0
    distance=np.zeros_like(xx,float);inner=part.copy()
    for _ in range(42):
        distance+=inner
        inner[1:-1,1:-1]=inner[1:-1,1:-1]&inner[:-2,1:-1]&inner[2:,1:-1]&inner[1:-1,:-2]&inner[1:-1,2:]
    swelling=np.sqrt(np.clip(distance/30,0,1))
    lum=np.asarray(face)[yy,xx]/255
    def ridge(x,y,w,h):
        return np.exp(-((xx-x)/w)**2-((yy-y)/h)**2)
    depth=.072*swelling+.021*lum+.017*ridge(260,252,33,23)+.014*ridge(274,225,22,8)
    depth+=.016*ridge(290,262,9,26)-.014*ridge(271,239,14,7)+.010*ridge(274,301,12,5)
    thickness=.00130
    coords=np.stack((head.x-depth,head.y-(xx-221)*thickness,head.z+(314-yy)*thickness),axis=-1)
    back=coords.copy();back[:,:,0]=head.x+.078*swelling+.016
    ids=np.arange(xx.size).reshape(xx.shape)
    a,b,c,e=ids[:-1,:-1],ids[:-1,1:],ids[1:,1:],ids[1:,:-1]
    ok=part[:-1,:-1]&part[:-1,1:]&part[1:,1:]&part[1:,:-1]
    quads=np.stack([a[ok],b[ok],c[ok],e[ok]],axis=1)
    front=np.concatenate([quads[:,[0,2,1]],quads[:,[0,3,2]]])
    edges=np.sort(quads[:,[[0,1],[1,2],[2,3],[3,0]]].reshape(-1,2),axis=1)
    edges,counts=np.unique(edges,axis=0,return_counts=True)
    left,right=edges[counts==1].T;n=xx.size
    ff=np.vstack([front,front[:,::-1]+n,np.stack([left,right,right+n],1),np.stack([left,right+n,left+n],1)])
    append(np.vstack([coords.reshape(-1,3),back.reshape(-1,3)]),ff,1)

def pose(clip):
    sk,bones,parents,local,_=game.decode(clip)
    # Just before the full rear, the poll stays below the king's hairline.
    world=game.B@game.world(local[18],parents)@game.B.T
    return bones,parents,world

def model(figure):
    horse_names,_,horse=pose('horse_attack_03')
    names,parents,man=pose('sps_rider_attack_03')
    rest=game.bind('rome_man_game')
    def subtree(name):
        i=names.index(name);ids=[]
        for k in range(len(names)):
            j=k
            while j>=0 and j!=i:j=parents[j]
            if j==i:ids.append(k)
        return i,ids
    def turn(name,q):
        pivot,ids=subtree(name);centre=man[pivot,:3,3].copy()
        rotation=np.asarray(q.to_matrix())
        man[ids,:3,3]=(man[ids,:3,3]-centre)@rotation.T+centre
        man[ids,:3,:3]=rotation@man[ids,:3,:3]
    def forward(name):
        i=names.index(name)
        return Vector((man[i]@np.linalg.inv(rest[i]))[:3,:3]@np.array([0.,-1.,0.])).normalized()
    def joint(name):return Vector(man[names.index(name),:3,3])
    def yaw(q):return atan2(q.x,-q.y)
    # The chest displays the armour front; the gaze, in contrast, follows Darius.
    chest=forward('bn_spine1')
    turn('bn_spine1',Quaternion((0,0,1),radians(-48)-yaw(chest)))
    head_dir=Vector((-.15,-.98,.035)).normalized()
    turn('bn_neck',forward('bn_head').rotation_difference(head_dir))
    def reach(side,destination):
        upper='bn_'+side+'arm';fore='bn_'+side+'forearm';hand='bn_'+side+'hand'
        a,b,c=map(joint,(upper,fore,hand));direction=destination-a
        axis=direction.normalized();u=(b-a).length;v=(c-b).length
        d=min(u+v-.001,max(abs(u-v)+.001,direction.length));target=a+axis*d
        bend=(b-a)-axis*(b-a).dot(axis)
        if bend.length<.02:bend=Vector((1 if side=='right' else -1,.2,-.4)).cross(axis)
        along=(u*u-v*v+d*d)/(2*d)
        mid=a+axis*along+bend.normalized()*max(0,u*u-along*along)**.5
        turn(upper,(b-a).rotation_difference(mid-a))
        b,c=joint(fore),joint(hand);turn(fore,(c-b).rotation_difference(target-b))
    hips=joint('bn_hips')
    reach('right',hips+Vector((.20,.06,.16)))
    reach('left',hips+Vector((-.19,-.49,.34)))
    origin=horse[0,:3,3].copy();origin[2]=0
    verts=[];faces=[];parts=[]
    def append(points,triangles,part):
        used,new=np.unique(triangles,return_inverse=True);offset=len(verts)
        verts.extend(points[used].tolist());faces.extend((new.reshape(-1,3)+offset).tolist())
        parts.extend([part]*len(triangles))
    def skin(part,sk,world,mark):
        p=ASSET/'送葬到列阵'/(part+'.npz')
        if not p.exists():p=LIB/(part+'.npz')
        with np.load(p) as asset:
            vv=asset['v'];ff=asset['t'];bi=asset['bone_indices'];bw=asset['bone_weights'].copy()
            orig=str(asset['skeleton'])
        own_names,own_parents=game.decode(orig)[1:3];target_names=game.decode(sk)[1]
        mapping=[]
        for i,n in enumerate(own_names):
            while n not in target_names:
                i=own_parents[i]
                if i<0:raise ValueError((part,n))
                n=own_names[i]
            mapping.append(target_names.index(n))
        transform=world@np.linalg.inv(game.bind(sk))
        indices=np.array(mapping)[bi];bw/=np.maximum(1e-7,bw.sum(axis=1,keepdims=True))
        coords=np.column_stack((vv,np.ones(len(vv))));points=np.zeros_like(vv,dtype=float)
        for j in range(4):
            points+=bw[:,j,None]*np.einsum('vij,vj->vi',transform[indices[:,j],:3,:],coords)
        if part=='summ_alexander_cinematic_skin':
            crop=((abs(vv[:,0])>.15)&(vv[:,2]>1.18))|((abs(vv[:,0])<.16)&(vv[:,2]>1.47))
            ff=ff[~crop[ff].any(axis=1)]
        append(points-origin,ff,mark)
    skin('default_horse_a','horse_r2',horse,0)
    for name,mark in [('summ_alexander_cinematic_skin',1),
                      ('hellenic_tunic1',3),('linothorax_alexander_hd_01',3),('hellenic_companion_cloak',4)]:
        skin(name,'rome_man_game',man,mark)
    portrait(joint('bn_head')-Vector(origin),append)

    def tube(path,radii,part,sides=12):
        rings=[];tris=[]
        for i,center in enumerate(path):
            axis=(path[min(len(path)-1,i+1)]-path[max(0,i-1)]).normalized()
            side=axis.cross(Vector((1,0,0)))
            if side.length<.05:side=axis.cross(Vector((0,1,0)))
            side.normalize();up=axis.cross(side)
            for k in range(sides):
                angle=2*np.pi*k/sides
                rings.append(center+radii[i]*(cos(angle)*side+sin(angle)*up)-Vector(origin))
                if i:
                    idx=(i-1)*sides+k;nxt=(i-1)*sides+(k+1)%sides
                    tris.extend([(idx,nxt,nxt+sides),(idx,nxt+sides,idx+sides)])
        append(np.asarray(rings),np.asarray(tris),part)
    # Use the curled fingers of the native two-handed pike grip. Fit the
    # forearms between these wrists and the visible edges of the cuirass.
    _,bn,pp,local,_=game.decode('pike_ready_line_1')
    grasp=game.B@game.world(local[0],pp)@game.B.T
    def palm_of(side):
        ids=[i for i,n in enumerate(bn) if n.startswith('bn_'+side+'hand') and n.endswith('1')]
        wrist=grasp[bn.index('bn_'+side+'hand'),:3,3]
        return Vector(wrist*.3+grasp[ids,:3,3].mean(0)*.7)
    shaft=(palm_of('left')-palm_of('right')).normalized()
    hand_asset=np.load(LIB/'roman_skin1_shape1.npz')
    vv=hand_asset['v'];ff=hand_asset['t'];bi=hand_asset['bone_indices'];bw=hand_asset['bone_weights']
    tr=grasp@np.linalg.inv(rest);src=np.column_stack((vv,np.ones(len(vv))))
    fingers=sum(bw[:,k,None]*np.einsum('vij,vj->vi',tr[bi[:,k],:3,:],src) for k in range(4))
    holds={}
    for side in ('left','right'):
        upper=joint('bn_'+side+'arm');elbow=joint('bn_'+side+'forearm')
        grip=hips+(Vector((-.21,-.46,.27)) if side=='left' else Vector((.24,.035,.165)))
        holds[side]=grip
        direction=Vector((.015,-1,-.106)) if side=='right' else Vector((.08,-.9,-.32))
        rot=shaft.rotation_difference(direction.normalized())
        sel=(vv[:,0]*np.sign(rest[names.index('bn_'+side+'hand'),0,3])>.58)&(vv[:,2]>1.18)
        points=(fingers-np.array(palm_of(side)))@np.array(rot.to_matrix()).T+np.array(grip)-origin
        append(points,ff[sel[ff].all(axis=1)],1)
        wrist=grip+rot@(Vector(grasp[bn.index('bn_'+side+'hand'),:3,3])-palm_of(side))
        tube([upper,upper.lerp(elbow,.22),upper.lerp(elbow,.57),elbow,elbow.lerp(wrist,.24),
              elbow.lerp(wrist,.62),wrist,wrist.lerp(grip,.5)],
             [.078,.083,.060,.043,.052,.040,.028,.031],1)
    bit=Vector(horse[horse_names.index('bn_head'),:3,3])+Vector((0,-.30,-.19))
    for side in (-1,1):
        a=holds['left'];b=bit+Vector((side*.087,0,0))
        tube([a,a.lerp(b,.28)+Vector((side*.030,0,-.08)),a.lerp(b,.68)+Vector((side*.045,0,-.075)),b],
             [.011,.014,.014,.012],4,8)
    # Fit the existing lance to the right palm, its silhouette crossing the waist at
    # the shallow downward angle of the original tessera course.
    grip=np.array(holds['right'])-origin
    with np.load(LIB/'hellenic_lance_01.npz') as lance:
        aim=Vector((.015,-1,-.106)).normalized().to_track_quat('X','Z')
        v=lance['v']*np.array([.70,1.17,1.17])
        append(v@np.array(aim.to_matrix()).T+grip,lance['t'],5)
    mesh=bpy.data.meshes.new('大帝 · 扬首平矛与布西发拉斯');mesh.from_pydata(verts,[],faces);mesh.update()
    attr=mesh.attributes.new('铸面部位','INT','FACE');attr.data.foreach_set('value',np.array(parts,'i'))
    figure.data=mesh
    figure['马与骑手动作']='horse_attack_03 + sps_rider_attack_03 · source frame 18'
    figure['指挥动作']='6K 原画 · 裸首向右，左手收缰，右手腰际持矛'
    figure['胸甲与面孔']='linothorax_alexander_hd_01 / summ_alexander_cinematic_skin / summ_alexander_hair'
    return mesh
