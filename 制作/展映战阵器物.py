"""Native meshes, opaque props and pose-bone animation for the battle and the court."""
from pathlib import Path
from math import sin,cos,pi,radians
import bpy,numpy as np
from mathutils import Vector,Quaternion,Matrix
from 共用 import ASSET,LIB
from 展映战阵素材 import OUT
import 游戏骨架 as rigs
from 慢歌走位 import curves_for

def stamp(scene,sec):
    return 1+round((sec-10)*scene.render.fps/scene.render.fps_base)

def curve(ob,path,keys):
    for f,value in keys:
        setattr(ob,path,value)
        ob.keyframe_insert(data_path=path,frame=f)
    for fc in curves_for(ob):
        if fc.data_path==path:
            for pt in fc.keyframe_points:
                pt.interpolation='BEZIER';pt.handle_left_type=pt.handle_right_type='AUTO_CLAMPED'
            fc.update()

def visible(ob,lo,hi):
    for p in ('hide_render','hide_viewport'):
        for f,hide in ((1,True),(lo-1,True),(lo,False),(hi,False),(hi+1,True)):
            setattr(ob,p,hide);ob.keyframe_insert(data_path=p,frame=f)
        fc=curves_for(ob).find(p)
        for pt in fc.keyframe_points:pt.interpolation='CONSTANT'

def smooth(keys,time):
    for (a,x),(b,y) in zip(keys,keys[1:]):
        if time<=b:
            t=min(1,max(0,(time-a)/(b-a)));t=t*t*(3-2*t)
            return np.asarray(x)*(1-t)+np.asarray(y)*t
    return np.asarray(keys[-1][1])

class Stage:
    def __init__(self,scene,light):
        self.scene=scene;self.light=light
        self.coll=bpy.data.collections.new('展映 · 战象与王座');scene.collection.children.link(self.coll)
        self.cache={};self.skin_templates={}
    def f(self,sec):return stamp(self.scene,sec)
    def cast(self,ob):
        for p in ('camera','diffuse','glossy','transmission','volume_scatter'):setattr(ob,'visible_'+p,False)
        ob.visible_shadow=True
        blockers=self.light.light_linking.blocker_collection
        if blockers and ob.name not in blockers.objects:blockers.objects.link(ob)
        return ob
    def obj(self,name,data=None,parent=None):
        ob=bpy.data.objects.new('展映 · '+name,data);self.coll.objects.link(ob);ob.parent=parent
        if ob.type=='MESH':self.cast(ob)
        return ob
    def mesh(self,name,verts,faces,parent=None):
        mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update()
        return self.obj(name,mesh,parent)
    def source(self,name):
        for directory in (OUT,ASSET/'终章舞台',ASSET/'送葬到列阵',LIB):
            p=directory/(name+'.npz')
            if p.is_file():return np.load(p)
        raise FileNotFoundError(name)
    def native(self,name,label,parent=None,offset=None,stretch=None,part=None):
        token=(name,tuple(offset or ()),tuple(stretch or ()),part)
        if token not in self.cache:
            with self.source(name) as d:
                vv=np.array(d['v']);ff=d['t']
                if part is not None:ff=ff[d['part_ids']==part]
                if offset is not None:vv-=offset
                if stretch is not None:vv*=stretch
                m=bpy.data.meshes.new(name+' · 实体');m.from_pydata(vv.tolist(),[],ff.tolist());m.update()
            self.cache[token]=m
        ob=self.obj(label,self.cache[token],parent);ob['source']=name;return ob
    def actor(self,label,parts):
        root=self.obj(label);rig=self.obj(label+' · 原生网骨',bpy.data.armatures['rome_man_game'],root)
        for part in parts:
            if part not in self.skin_templates:
                template=next((o for o in self.scene.objects if o.get('source')==part and
                    any(m.type=='ARMATURE' and m.object and m.object.data.name=='rome_man_game' for m in o.modifiers)),None)
                if template is None:
                    template=self.native(part,label+' · '+part,rig)
                    with self.source(part) as data:
                        ids=data['bone_indices'];weights=data['bone_weights']
                        nn,parents=rigs.decode(str(data['skeleton']))[1:3]
                        for index in np.unique(ids[weights>0]):
                            j=int(index)
                            while nn[j] not in rig.data.bones:j=parents[j]
                            group=template.vertex_groups.get(nn[j]) or template.vertex_groups.new(name=nn[j])
                            rows,cols=np.where((ids==index)&(weights>0))
                            for row,col in zip(rows,cols):group.add([int(row)],float(weights[row,col]),'ADD')
                    mod=template.modifiers.new('原生权重','ARMATURE');mod.object=rig
                    self.skin_templates[part]=template
                    continue
                self.skin_templates[part]=template
            src=self.skin_templates[part];ob=src.copy();ob.animation_data_clear();self.coll.objects.link(ob)
            ob.name='展映 · '+label+' · '+part;ob.parent=rig
            ob.matrix_parent_inverse.identity();ob.hide_render=ob.hide_viewport=False
            for m in ob.modifiers:
                if m.type=='ARMATURE':m.object=rig
            self.cast(ob)
        return root,rig
    def show(self,ob,start,end):
        visible(ob,self.f(start),self.f(end))
    def mark(self,ob,path,seq):
        curve(ob,path,[(self.f(t),v) for t,v in seq])
    def tube(self,label,path,width,parent=None,sides=8):
        pts=[Vector(v) for v in path];verts=[];faces=[]
        for i,p in enumerate(pts):
            axis=(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
            n=axis.cross(Vector((0,1,0)))
            if n.length<.001:n=axis.cross(Vector((0,0,1)))
            n.normalize();b=axis.cross(n);r=float(width[i] if hasattr(width,'__len__') else width)
            for j in range(sides):
                u=2*pi*j/sides;verts.append(tuple(p+r*(cos(u)*n+sin(u)*b)))
                if i:faces.append(((i-1)*sides+j,(i-1)*sides+(j+1)%sides,i*sides+(j+1)%sides,i*sides+j))
        faces.extend([tuple(reversed(range(sides))),tuple(range((len(pts)-1)*sides,len(pts)*sides))])
        return self.mesh(label,verts,faces,parent)
    def lathe(self,name,profile,parent=None):
        n=40;v=[(r*cos(i*2*pi/n),r*sin(i*2*pi/n),z) for r,z in profile for i in range(n)]
        faces=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(len(profile)-1) for i in range(n)]
        return self.mesh(name,v,faces,parent)

def native_poses(clip):
    sk,nn,parents,local,hz=rigs.decode(clip)
    return nn,parents,rigs.B@rigs.world(local,parents)@rigs.B.T

def pose_mix(w1,w2,amount):
    if amount<=0:return w1.copy()
    if amount>=1:return w2.copy()
    result=w1.copy()
    for j in range(len(result)):
        a=Matrix(w1[j,:3,:3].tolist()).to_quaternion();b=Matrix(w2[j,:3,:3].tolist()).to_quaternion()
        result[j,:3,:3]=np.array(a.slerp(b,amount).to_matrix())
    result[:,:3,3]=w1[:,:3,3]*(1-amount)+w2[:,:3,3]*amount
    return result

def swing(pose,parents,j,q):
    mat=np.asarray(q.to_matrix());centre=pose[j,:3,3].copy()
    for k in range(j,len(pose)):
        a=k
        while a>=0 and a!=j:a=parents[a]
        if a==j:
            pose[k,:3,3]=mat@(pose[k,:3,3]-centre)+centre
            pose[k,:3,:3]=mat@pose[k,:3,:3]

def palm(pose,names,side):
    origin=pose[names.index('bn_'+side+'hand'),:3,3]
    tips=[i for i,n in enumerate(names) if n.startswith('bn_'+side+'hand') and n.endswith('1')]
    return Vector(.22*origin+.78*pose[tips,:3,3].mean(0))

def hand_ik(pose,names,parents,side,target,pole):
    upper=names.index('bn_'+side+'arm');fore=names.index('bn_'+side+'forearm')
    a=Vector(pose[upper,:3,3]);e=Vector(pose[fore,:3,3]);g=palm(pose,names,side)
    axis=(Vector(target)-a);u=(e-a).length;v=(g-e).length
    d=min(u+v-.0001,max(abs(u-v)+.0001,axis.length));axis.normalize()
    p=Vector(pole)-a;p-=axis*p.dot(axis)
    if p.length<.001:p=axis.cross(Vector((1,0,0)))
    x=(u*u-v*v+d*d)/(2*d);desired=a+axis*x+p.normalized()*max(0,u*u-x*x)**.5
    swing(pose,parents,upper,(e-a).rotation_difference(desired-a))
    e=Vector(pose[fore,:3,3]);g=palm(pose,names,side)
    dest=a+axis*d
    swing(pose,parents,fore,(g-e).rotation_difference(dest-e))

def action_poses(rig,name,nn,parents,poses,times):
    """Convert prescribed native-joint worlds to the imported Blender rest bases."""
    worlds=np.asarray(poses);native=rigs.bind('rome_man_game')
    rests=np.asarray([rig.data.bones[n].matrix_local for n in nn])
    worlds=worlds@(np.linalg.inv(native)@rests)
    act=bpy.data.actions.new(name);slot=act.slots.new('OBJECT',rig.name)
    curves=act.layers.new('原骨骼 · 接触表演').strips.new(type='KEYFRAME').channelbag(slot,ensure=True).fcurves
    xs=np.asarray(times)
    for j,n in enumerate(nn):
        p=parents[j]
        local=np.linalg.inv(rests[j])@worlds[:,j] if p<0 else np.linalg.inv(np.linalg.inv(rests[p])@rests[j])@np.linalg.inv(worlds[:,p])@worlds[:,j]
        quats=[]
        for m in local:
            q=Matrix(m.tolist()).to_quaternion()
            if quats and q.dot(quats[-1])<0:q.negate()
            quats.append(q)
        for field,values,default in [('rotation_quaternion',np.array(quats),(1,0,0,0)),('location',local[:,:3,3],(0,0,0))]:
            for i,v in enumerate(values.T):
                if max(abs(v-default[i]))<.00002:continue
                fc=curves.new('pose.bones["'+n+'"].'+field,index=i);fc.keyframe_points.add(len(xs))
                fc.keyframe_points.foreach_set('co',np.stack((xs,v),axis=1).astype('f').ravel())
                for pt in fc.keyframe_points:
                    pt.interpolation='BEZIER';pt.handle_left_type=pt.handle_right_type='AUTO_CLAMPED'
                fc.update()
    ad=rig.animation_data_create();ad.action=act
    if ad.action_slot_handle!=slot.handle:ad.action_slot_handle=slot.handle
