"""Rome II v5 local transforms, inverse binds and Blender action conversion."""
from 共用 import LIB
from functools import lru_cache
import struct, math
import numpy as np
import bpy
from mathutils import Matrix, Quaternion, Vector
D=LIB/'animations'
B=np.array(((1,0,0,0),(0,0,-1,0),(0,1,0,0),(0,0,0,1)))
def rotation(q):
    q=q/np.maximum(np.linalg.norm(q,axis=-1,keepdims=True),1e-12)
    x,y,z,w=np.moveaxis(q,-1,0)
    return np.stack((1-2*(y*y+z*z),2*(x*y-w*z),2*(x*z+w*y),2*(x*y+w*z),1-2*(x*x+z*z),2*(y*z-w*x),2*(x*z-w*y),2*(y*z+w*x),1-2*(x*x+y*y)),-1).reshape(*q.shape[:-1],3,3)
@lru_cache(None)
def decode(name):
    d=(D/(name+'.anim')).read_bytes()
    version,_,rate=struct.unpack_from('<IIf',d)
    assert version==5
    def string(at):
        n=struct.unpack_from('<H',d,at)[0]
        return d[at+2:at+2+n].decode().lower(),at+2+n
    sk,at=string(12)
    _,n=struct.unpack_from('<fI',d,at);at+=8
    names=[];parents=[]
    for i in range(n):
        bone,at=string(at);names.append(bone)
        parents.append(struct.unpack_from('<i',d,at)[0]);at+=4
    maps=np.frombuffer(d,'<i4',n*2,at).reshape(2,n);at+=8*n
    nt,nq,nf=struct.unpack_from('<3I',d,at);at+=12
    stride=nt*12+nq*8
    assert len(d)==at+nf*stride
    loc=np.ndarray((nf,nt,3),'<f4',d,at,(stride,12,4))
    rot=rotation(np.ndarray((nf,nq,4),'<i2',d,at+nt*12,(stride,8,2)).astype(float))
    if sk!=name:
        base=decode(sk)
        assert names==base[1] and parents==base[2]
        local=np.repeat(base[3][:1],nf,axis=0)
    else:local=np.tile(np.eye(4),(nf,n,1,1))
    for i,(p,q) in enumerate(maps.T):
        if p>=0:local[:,i,:3,3]=loc[:,p]
        if q>=0:local[:,i,:3,:3]=rot[:,q]
    return sk,names,parents,local,rate
def world(local,parents):
    w=local.copy()
    for i,p in enumerate(parents):
        if p>=0:w[...,i,:,:]=w[...,p,:,:]@local[...,i,:,:]
    return w
@lru_cache(None)
def bind(sk):
    d=(D/(sk+'.bone_inv_trans_mats')).read_bytes()
    n=struct.unpack_from('<I',d,4)[0]
    inv=np.tile(np.eye(4),(n,1,1))
    inv[:,:3,:]=np.frombuffer(d,'<f4',offset=8).reshape(n,4,3).transpose(0,2,1)
    _,names,p,loc,_=decode(sk)
    err=np.max(abs(world(loc[0],p)@inv-np.eye(4)))
    print('inverse bind error',sk,err,flush=True)
    assert err<.00021,(sk,err)
    return B@np.linalg.inv(inv)@B.T
@lru_cache(None)
def armature(sk):
    _,nn,parents,_,_=decode(sk)
    arm=bpy.data.armatures.new(sk)
    temp=bpy.data.objects.new(sk,arm);bpy.context.scene.collection.objects.link(temp)
    bpy.context.view_layer.objects.active=temp;temp.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for i,(n,m) in enumerate(zip(nn,bind(sk))):
        b=arm.edit_bones.new(n);b.length=.07;b.matrix=Matrix(m.tolist())
        if parents[i]>=0:b.parent=arm.edit_bones[nn[parents[i]]]
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.data.objects.remove(temp,do_unlink=True)
    return arm

def curves(bag,stem,values,xs,default):
    for j,v in enumerate(values.T):
        if np.max(abs(v-default[j]))<.000015:continue
        fc=bag.fcurves.new(stem,index=j)
        fc.keyframe_points.add(len(xs));fc.keyframe_points.foreach_set('co',np.c_[xs,v].astype('f').ravel())
        for pt in fc.keyframe_points:pt.interpolation='LINEAR'
        fc.update()

def act_pose(w,names,parents,role,t):
    # Swing complete descendant chains about joint centres in Blender model space.
    def swing(j,rot):
        m=np.array(rot.to_matrix());p=w[j,:3,3].copy()
        for k in range(j,len(w)):
            a=k
            while a>=0 and a!=j:a=parents[a]
            if a==j:
                w[k,:3,3]=p+m@(w[k,:3,3]-p);w[k,:3,:3]=m@w[k,:3,:3]
    def rotate(n,axis,deg):swing(names.index('bn_'+n),Quaternion(axis,math.radians(deg)))
    if role=='盾高' or role=='盾低':
        rotate('leftarm',(1,0,0),-27 if role=='盾高' else 22)
        rotate('leftforearm',(1,0,0),-15 if role=='盾高' else 16)
    elif role=='退避':rotate('spine1',(1,0,0),-12)
    elif role=='跪伏':
        for side in ('left','right'):
            rotate(side+'upleg',(1,0,0),-31);rotate(side+'leg',(1,0,0),65)
        rotate('spine1',(1,0,0),21)
    return w

@lru_cache(None)
def action(clip,role=''):
    sk,nn,parents,local,rate=decode(clip)
    w=B@world(local,parents)@B.T
    if role=='跪伏':
        w=np.repeat(w[8:9],65,axis=0);rate=12
    # Paired CA rider tracks are authored in mount space, including saddle height.
    # Apply exactly the same travelling-root removal and floor correction to both.
    mount_track=clip.startswith('elephant_rider_')
    reference=w
    if mount_track:
        _,_,mp,ml,mrate=decode(clip.replace('elephant_rider_','elephant_',1))
        reference=B@world(ml,mp)@B.T
        assert len(reference)==len(w) and mrate==rate
    w[:,:,:2,3]-=(reference[:,0,:2,3]-reference[0,0,:2,3])[:,None,:]
    if clip.startswith(('sws_sync_','sws_combat_ready')):
        # Synchronized clips include a staging offset relative to the opponent.
        # Place the first pelvis on the actor mark while retaining the performance.
        centre=w[0,nn.index('bn_spine'),:2,3].copy()
        w[:,:,:2,3]-=centre
    if role:
        for k,pose in enumerate(w):act_pose(pose,nn,parents,role,k/(len(w)-1))
    contact_mesh='elephant_syrian_v1' if sk=='elephant' or mount_track else 'roman_skin1_shape1'
    if mount_track or sk=='elephant' or (sk=='rome_man_game' and clip.startswith('sws_') and role!='跪伏'):
        with np.load(LIB/(contact_mesh+'.npz')) as skin:
            v=skin['v'];bi=skin['bone_indices'];weights=skin['bone_weights']
        # Compute the support point from actual weighted sole vertices for each pose.
        feet=v[:,2]<.32
        if sk=='elephant' or mount_track:feet &= abs(v[:,1])<1.65
        v=np.column_stack((v[feet],np.ones(feet.sum())))
        skinning=reference@np.linalg.inv(bind('elephant' if mount_track else sk))
        low=np.zeros((len(w),len(v)))
        for k in range(4):
            low+=np.einsum('fvi,vi->fv',skinning[:,bi[feet,k],2,:],v)*weights[feet,k]
        w[:,:,2,3]-=low.min(axis=1)[:,None]
    arm=armature(sk)
    rest=np.array([arm.bones[n].matrix_local for n in nn])
    w=w@(np.linalg.inv(bind(sk))@rest)
    a=bpy.data.actions.new(clip+(' · '+role if role else ''));a['source_clip']=clip
    slot=a.slots.new('OBJECT',sk)
    bag=a.layers.new('游戏局部变换').strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
    xs=np.arange(len(w))*24/rate
    for i,n in enumerate(nn):
        p=parents[i]
        pose=np.linalg.inv(rest[i])@w[:,i] if p<0 else np.linalg.inv(np.linalg.inv(rest[p])@rest[i])@np.linalg.inv(w[:,p])@w[:,i]
        q=np.array([Matrix(m.tolist()).to_quaternion() for m in pose])
        for j in range(1,len(q)):
            if q[j]@q[j-1]<0:q[j]*=-1
        prefix=f'pose.bones["{n}"].'
        curves(bag,prefix+'rotation_quaternion',q,xs,(1,0,0,0))
        curves(bag,prefix+'location',pose[:,:3,3],xs,(0,0,0))
    return a,slot,float(xs[-1])

def animate(rig,clip,start,end,phase=0,role='',loop=True):
    assert rig.data.name==decode(clip)[0]
    a,slot,duration=action(clip,role)
    tracks=rig.animation_data_create().nla_tracks
    previous=tracks[-1].strips[0] if len(tracks) else None
    blend=0
    if previous and abs(previous.frame_end-start)<.01:
        # Keep the incoming pose under the previous motion for a few frames.
        blend=min(8,(end-start)//4)
        previous.frame_end=start+blend
        previous.fcurves[0].extrapolation='LINEAR' if previous.use_animated_time_cyclic else 'CONSTANT'
    tr=rig.animation_data_create().nla_tracks.new();tr.name=a.name
    bpy.context.view_layer.update()
    st=tr.strips.new(a.name,start,a)
    if st.action_slot_handle!=slot.handle:st.action_slot_handle=slot.handle
    st.extrapolation='NOTHING';st.frame_end=end+1
    st.blend_in=blend
    st.use_animated_time=True
    # Unwrapped strip time with cyclic evaluation preserves fractional phase.
    st.use_animated_time_cyclic=loop
    speed=.56
    if 'gallop' in clip:speed=.68
    if clip.startswith('elephant'):speed=.76
    if clip=='pike_ready_line1_walk_1':speed=.42
    if 'combat_ready_idle' in clip:speed=.60
    if loop and previous and previous.action.get('source_clip')==clip:
        phase=(previous.fcurves[0].evaluate(start)%duration)/duration
    travel=(end+1-start)*speed if loop else duration
    for f,t in [(start,phase*duration),(end+1,travel+phase*duration)]:
        st.strip_time=t;st.keyframe_insert(data_path='strip_time',frame=f)
    for fc in st.fcurves:
        for k in fc.keyframe_points:k.interpolation='LINEAR'
