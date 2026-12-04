"""Rigging the Pompeii rider and building snow on its measured three-dimensional surface."""
from math import cos, pi, radians, sin
import importlib
import random

import bpy
import numpy as np
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree

from 壁画骑像 import model as cast_rider
from 展映共用 import local_frame as f


FOOT = Vector((-.25, -1.90, .48))


def keypoints(owner, path, shot, marks):
    for seconds, value in marks:
        setattr(owner, path, value)
        owner.keyframe_insert(data_path=path, frame=f(shot, seconds))
    anim = owner.id_data.animation_data
    for curve in anim.action.fcurves:
        if curve.data_path != owner.path_from_id(path):
            continue
        for p in curve.keyframe_points:
            if path in ('hide_render', 'hide_viewport'):
                p.interpolation = 'CONSTANT'
            else:
                p.interpolation = 'BEZIER'
                p.handle_left_type = p.handle_right_type = 'AUTO_CLAMPED'


class Stage:
    def __init__(self, shot, key):
        self.shot, self.key = shot, key
        self.group = bpy.data.collections.new('展映 · 吊装、霜鬓与雪阵')
        shot.collection.children.link(self.group)
        self.snow = self.material('冰晶与孔隙', (.67, .76, .83), .88)
        bs = self.snow.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Emission Color'].default_value = (.45,.58,.70,1)
        bs.inputs['Emission Strength'].default_value = .09
        self.bronze = self.material('生铜与暗锈', (.22,.115,.048), .57, .52)
        self.wood = self.material('老榆木与麻索', (.16,.095,.047), .86)

    def material(self, name, color, rough, metal=0):
        m = bpy.data.materials.new('展映立像 · '+name)
        m.use_nodes = True
        node = m.node_tree.nodes['Principled BSDF']
        node.inputs['Base Color'].default_value = (*color,1)
        node.inputs['Roughness'].default_value = rough
        node.inputs['Metallic'].default_value = metal
        return m

    def obj(self, name, data=None, shadow=False):
        ob = bpy.data.objects.new('展映立像 · '+name, data)
        self.group.objects.link(ob)
        if shadow:
            for attr in ('camera','diffuse','glossy','transmission','volume_scatter'):
                setattr(ob,'visible_'+attr,False)
            ob.visible_shadow=True
            col=self.key.light_linking.blocker_collection
            if col and ob.name not in col.objects:col.objects.link(ob)
        elif data and self.key.light_linking.receiver_collection:
            self.key.light_linking.receiver_collection.objects.link(ob)
        return ob

    def mesh(self, name, verts, faces, material, shadow=True):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(verts, [], faces); mesh.update()
        mesh.materials.append(material)
        return self.obj(name,mesh,shadow)

    def visible(self, ob, start, end):
        for path in ('hide_render','hide_viewport'):
            keypoints(ob,path,self.shot,[(10,True),(start,False),(end,True)])

    def rod(self, name, r, material, sides=10):
        vertices=[(r*cos(2*pi*j/sides),r*sin(2*pi*j/sides),z) for z in (0.,1.) for j in range(sides)]
        faces=[tuple(reversed(range(sides))),tuple(range(sides,2*sides))]
        faces.extend((j,(j+1)%sides,(j+1)%sides+sides,j+sides) for j in range(sides))
        return self.mesh(name,vertices,faces,material)

    def endpoints(self, ob, marks):
        positions=[]; rotations=[]; scales=[]
        for t,a,b in marks:
            a,b=Vector(a),Vector(b); d=b-a
            q=d.to_track_quat('Z','Y')
            if rotations:q.make_compatible(rotations[-1][1])
            positions.append((t,a));rotations.append((t,q));scales.append((t,(1,1,d.length)))
        ob.rotation_mode='QUATERNION'
        keypoints(ob,'location',self.shot,positions)
        keypoints(ob,'rotation_quaternion',self.shot,rotations)
        keypoints(ob,'scale',self.shot,scales)


def remove_legacy(shot):
    prefixes=('纪念像 ·','骑像基座 ·','骑像 · 积雪','檐前远雪','近雪','雪团 ·','石阶缝 · 局部积雪',
              '霜灰','scaffolding_1_piece','scaffolding_2_piece','立像 · 扶正工役')
    doomed={o for o in shot.objects if o.name.startswith(prefixes)}
    for ob in list(doomed):doomed.update(ob.children_recursive)
    for ob in doomed:
        if ob.name in bpy.data.objects:bpy.data.objects.remove(ob,do_unlink=True)


def create_cast(stage):
    figure=stage.obj('亚历山大与布西发拉斯',bpy.data.meshes.new('铸模'),shadow=True)
    mesh=cast_rider(figure)
    xyz=np.array([v.co for v in mesh.vertices])
    xyz=np.c_[-xyz[:,1]*.94-.70,xyz[:,0]*.94,(xyz[:,2]-xyz[:,2].min())*.94]
    mesh.vertices.foreach_set('co',xyz.astype('f').ravel());mesh.update()
    mesh.materials.append(stage.bronze)
    # The sculpture is brought in tilted, clears the back lip of the plinth,
    # overshoots by a few cm, then seats. Every hoof remains fixed thereafter.
    move=[(22.20,(-4.95,-1.95,.045),-19),(23.08,(-3.36,-1.95,.13),-17),
          (24.15,(-1.63,-1.93,.23),-15),(24.72,(-1.24,-1.92,.32),-11),
          (24.91,(-1.20,-1.92,.32),-11),(25.45,(-.79,-1.915,.59),-7),
          (25.63,(-.77,-1.915,.59),-7),(26.32,(-.34,-1.90,.68),-2),
          (26.70,(FOOT.x,FOOT.y,.56),0),(27.00,FOOT,0)]
    keypoints(figure,'location',stage.shot,[(t,loc) for t,loc,_ in move])
    keypoints(figure,'rotation_euler',stage.shot,[(t,(0,radians(a),0)) for t,_,a in move])
    stage.visible(figure,22.15,40.88)
    figure['工艺']='全战 LOD0 原生骑乘定姿，实体侧面与马赛克右向轮廓'
    # Stacked stone courses enter from the right on a timber sledge.
    plinth=[]
    for i,(w,d,depth,h) in enumerate([(2.10,.91,.075,.0375),(1.89,.74,.327,.2385),(2.00,.82,.078,.441)]):
        verts=[(sx*w/2,sy*d/2,sz*depth/2) for sz in (-1,1) for sy in (-1,1) for sx in (-1,1)]
        faces=[(0,2,3,1),(4,5,7,6),(0,1,5,4),(3,2,6,7),(1,3,7,5),(2,0,4,6)]
        obj=stage.mesh('须弥座第%d层'%(i+1),verts,faces,stage.bronze)
        bevel=obj.modifiers.new('铸棱倒角','BEVEL');bevel.width=.024;bevel.segments=3
        keypoints(obj,'location',stage.shot,[(22.05,(4.60,FOOT.y,h)),(22.55,(3.24,FOOT.y,h)),(23.64,(FOOT.x,FOOT.y,h))])
        stage.visible(obj,22.05,40.88);plinth.append(obj)
    return figure,move


def snow_banks(stage,figure):
    """Sample only surfaces actually reachable from the sky, then close each drift."""
    mesh=figure.data
    vv=np.array([v.co for v in mesh.vertices])
    faces=[p.vertices[:] for p in mesh.polygons]
    material=np.empty(len(faces),'i');mesh.attributes['铸面部位'].data.foreach_get('value',material)
    bvh=BVHTree.FromPolygons(vv,faces,all_triangles=True)
    step=.014
    xs=np.arange(vv[:,0].min()-.02,vv[:,0].max()+.02,step)
    ys=np.arange(vv[:,1].min()-.02,vv[:,1].max()+.02,step)
    X,Y=np.meshgrid(xs,ys); z=np.full_like(X,np.nan);nz=np.zeros_like(X);parts=np.full(X.shape,-1)
    for row,col in np.ndindex(z.shape):
        point,normal,index,_=bvh.ray_cast((X[row,col],Y[row,col],4),(0,0,-1),5)
        if point and point.z>.51:
            z[row,col]=point.z;nz[row,col]=abs(normal.z);parts[row,col]=material[index]
    valid=np.isfinite(z)&(nz>.32)&(parts!=5)
    # Compress the upper coat against exposed ledges but leave the flanks,
    # rein gaps, eyes, individual legs and underside clear.
    edge=valid.copy();distance=np.zeros_like(X)
    for _ in range(8):
        distance+=edge
        prev=np.pad(edge,1,constant_values=False)
        zz=np.pad(z,1,constant_values=np.nan)
        for dy,dx in ((0,1),(2,1),(1,0),(1,2)):
            adj=(slice(dy,dy+z.shape[0]),slice(dx,dx+z.shape[1]))
            edge &= prev[adj] & (np.abs(zz[adj]-z)<.085)
    curvature=np.clip(.72+.32*nz,.65,1)
    height=np.select([(parts==1)&(z>2.14),(parts==3)|(parts==4),(parts==0)&(X>.28)&(z>1.4),
                      (parts==0)&(X<-.51)&(z>1.10)],
                     [.229,.210,.245,.198],default=.104)
    ripples=1+.10*np.sin(12*X+2*Y)+.045*np.cos(22*X+13*Y)
    height*=curvature*ripples*np.clip(distance/3,.31,1.)
    h,w=z.shape; verts=[];full=[];idx={};tri=[];landing=[]
    for i,j in zip(*np.where(valid)):
        k=len(verts);idx[i,j]=k
        base=z[i,j]-.0065;depth=height[i,j]
        # A slight windward lip builds by overhang, while the deep underside
        # remains attached to the metal.
        verts.append((X[i,j],Y[i,j],base));full.append((X[i,j]+.15*depth,Y[i,j]-.14*depth,base+depth))
        if distance[i,j]>=2 and nz[i,j]>.63:landing.append((X[i,j],Y[i,j],base,depth))
    for i,j in idx:
        for cell in [((i,j),(i,j+1),(i+1,j+1)),((i,j),(i+1,j+1),(i+1,j))]:
            if all(k in idx for k in cell) and np.ptp([z[k] for k in cell])<.079:
                tri.append(tuple(idx[k] for k in cell))
    counts={}
    for a,b,c in tri:
        for u,v in ((a,b),(b,c),(c,a)):
            key=tuple(sorted((u,v)))
            if key in counts:counts[key]=None
            else:counts[key]=(u,v)
    n=len(verts)
    sides=[(a+n,b+n,b,a) for edge in counts.values() if edge for a,b in [edge]]
    triangles=tri+[tuple(k+n for k in reversed(face)) for face in tri]+sides
    bank=stage.mesh('鬓发、披肩和马鬃的附着雪壳',verts+verts,triangles,stage.snow)
    bank.parent=figure;bank.shape_key_add(name='裸铸件')
    sk=bank.shape_key_add(name='积雪厚度')
    sk.data.foreach_set('co',np.asarray(full+verts,dtype='f').ravel())
    marks=[(27.95,0),(28.72,0),(29.48,.11),(30.47,.38),(31.10,.48),(31.55,.52),
           (32.72,.84),(33.53,.96),(34.00,1.)]
    keypoints(sk,'value',stage.shot,marks);stage.visible(bank,28.71,40.88)
    bank['最大厚度米']=round(float(height[valid].max()),4);bank['有效表面三角数']=len(tri)
    # The shaft is thinner than the snowfield's grid. Trace the real lance
    # separately and put a narrow, rounded windrow on its exposed upper side.
    lance=bvh.FromPolygons(vv,[faces[i] for i in np.flatnonzero(material==5)],all_triangles=True)
    shaftpts=[]
    for x in np.linspace(.89,1.58,76):
        hits=[]
        for y in np.arange(.235,.350,.0025):
            where,_,_,_=lance.ray_cast((x,y,3),(0,0,-1))
            if where is not None:hits.append(where)
        if hits:shaftpts.append(max(hits,key=lambda a:a.z))
    lv=[];lf=[];lm=[]
    for j,p in enumerate(shaftpts):
        amount=.060*(.38+.62*sin(pi*j/max(1,len(shaftpts)-1))**.60)
        for side,top in ((0,-.004),(-1,.01),(-.8,.60),(0,1),(.8,.60),(1,.01)):
            lv.append((p.x,p.y,p.z-.003))
            lm.append((p.x,p.y+.033*side,p.z-.004+top*amount))
        if j:
            for k in range(6):
                a=6*j+k;b=6*j+(k+1)%6;lf.append((a-6,b-6,b,a))
    if len(shaftpts)>5:
        lf.extend([tuple(range(5,-1,-1)),tuple(range(len(lv)-6,len(lv)))])
        line=stage.mesh('矛脊承雪',lv,lf,stage.snow);line.parent=figure
        line.shape_key_add(name='初雪');v=line.shape_key_add(name='积雪厚度')
        v.data.foreach_set('co',np.asarray(lm,dtype='f').ravel())
        keypoints(v,'value',stage.shot,marks);stage.visible(line,28.71,40.88)
    return landing,marks


def native_spool(stage):
    archive=importlib.import_module('01_解包')
    archive.index_pack(archive.DATA/'models2.pack')
    path=next(p for p in archive.index if p.endswith('/crane_piece01_destruct01.rigid_model_v2'))
    src=archive.rmv.load(archive.raw(path)).lods[0].models[0]
    v=(src.mesh.positions+src.material.pivot)[:,[0,2,1]]*[1,-1,1]
    tri=src.mesh.indices.reshape(-1,3)
    # Identify the joined two-metre wheel of the full dockyard crane.
    roots=np.arange(len(v))
    def root(i):
        while i!=roots[i]:roots[i]=roots[roots[i]];i=roots[i]
        return i
    same={}
    for i,p in enumerate(v):roots[root(i)]=root(same.setdefault(tuple(np.round(p,3)),i))
    for a,b,c in tri:roots[root(a)]=root(b);roots[root(c)]=root(b)
    groups={}
    for i in range(len(v)):groups.setdefault(root(i),[]).append(i)
    group=max(groups.values(),key=len);points=v[group];sizes=np.ptp(points,axis=0)
    assert 1.8<sizes[1]<2.3 and 1.8<sizes[2]<2.3 and sizes[0]<1.
    lookup=np.full(len(v),-1,dtype='i');lookup[group]=np.arange(len(group))
    ids=lookup[tri];faces=ids[np.min(ids,axis=1)>=0]
    points=(points-(points.min(0)+points.max(0))*.5)*.18
    # Circumference faces the wall in the working crane.
    points=points[:,[1,0,2]]*[1,-1,1]
    ob=stage.mesh('滑车木绞轮（罗马二原模）',points.tolist(),faces.tolist(),stage.wood)
    ob['游戏包']=f'models2.pack/{path}';return ob



def workers(stage,source,wheel,ground,haul):
    src_rig=next(ob for ob in source.children_recursive if ob.type=='ARMATURE')
    rigs=[]
    for i,offset in enumerate((0.,.48)):
        h=stage.obj('牵索工匠 '+str(i+1))
        a=stage.obj('牵索工匠骨架 '+str(i+1),src_rig.data);a.parent=h;h.scale=(.83,)*3
        for orig in src_rig.children:
            if orig.type!='MESH':continue
            ob=orig.copy();ob.animation_data_clear();ob.name='展映工匠 · '+orig.name
            stage.group.objects.link(ob);ob.parent=a
            for mod in ob.modifiers:
                if mod.type=='ARMATURE':mod.object=a
            for att in ('camera','diffuse','glossy','transmission','volume_scatter'):setattr(ob,'visible_'+att,False)
            ob.visible_shadow=True
            blockers=stage.key.light_linking.blocker_collection
            if blockers and ob.name not in blockers.objects:blockers.objects.link(ob)
            stage.visible(ob,22.10,28.70)
        def clip(name,start,end,repeat):
            act=next(ac for ac in bpy.data.actions if ac.get('source_clip')==name and len(ac.slots))
            track=a.animation_data_create().nla_tracks.new();stage.shot.view_layers[0].update()
            strip=track.strips.new(name,f(stage.shot,start),act)
            if strip.action_slot_handle!=act.slots[0].handle:strip.action_slot_handle=act.slots[0].handle
            strip.extrapolation='NOTHING'
            strip.repeat=repeat;strip.frame_end=f(stage.shot,end)
            strip.blend_in=3;strip.blend_out=4
        clip('sws_walk_124_cm',22.10,24.42,1.25)
        clip('sws_stand',24.24,27.36,1.)
        clip('sws_walk_124_cm',27.16,28.70,1.24)
        pos=[];rotation=[];hands=[[],[]]
        for t,endpt in haul:
            ratio=.58+offset*.29
            grip=wheel.lerp(endpt,ratio)
            # Root is a hand's breadth behind its point on the hauling line.
            root=Vector((grip.x+.15,grip.y+offset*.32-.09,0))
            if t<=22.30:root.x+=3.35
            elif t<23.70:root.x+=1.72
            elif t>27.40:root.x+=2.9*min(1,(t-27.4))
            pos.append((t,root))
            facing= -86 if t<27.32 else 85
            rotation.append((t,(0,0,radians(facing))))
            for j,s in enumerate((-.040,.045)):
                hands[j].append((t,wheel.lerp(endpt,ratio+s)))
        keypoints(h,'location',stage.shot,pos);keypoints(h,'rotation_euler',stage.shot,rotation)
        for j,side in enumerate(('left','right')):
            grip=stage.obj(f'绳上掌位 {i}.{side}')
            keypoints(grip,'location',stage.shot,hands[j])
            hand=a.pose.bones['bn_'+side+'hand']
            ik=hand.constraints.new('IK');ik.name='承重与授冠 · 牵索掌心';ik.target=grip
            ik.chain_count=5;ik.use_tail=False;ik.use_stretch=False
            keypoints(ik,'influence',stage.shot,[(22.15,0),(24.15,0),(24.45,1),(27.13,1),(27.39,0)])
        rigs.append(h)
    # The rig's wrist joint is offset from the gripping surface. Use the
    # same measured two-bone palm solver as the litter and coronation.
    import 游戏骨架 as game
    rig_builder=game.armature
    try:
        from 送葬舞台 import seat_palms
    finally:
        game.armature=rig_builder
    arms=[next(ob for ob in h.children if ob.type=='ARMATURE') for h in rigs]
    seat_palms(arms,f(stage.shot,24.15),f(stage.shot,27.42),1)
    return rigs


def rigging(stage,figure,move,template):
    # Two A-frames with a ridge between them. Legs rotate on their feet as
    # loads on a hinge and travel clear separately after the sculpture seats.
    cx,cy=FOOT.x-.035,FOOT.y
    topz=3.01
    railends=[]
    for i,y in enumerate((cy-.39,cy+.50)):
        apex=Vector((cx+i*.12,y,topz-.04*i));railends.append(apex)
        for side in (-1,1):
            toe=Vector((cx+side*(1.56-.10*i),y-.055*side,.016))
            length=(apex-toe).length
            marks=[]
            delay=.10*i+.08*(side+1)/2
            for t,dx,up,xx in [(22.02,3.15,.16,side),(22.75,2.27,.32,side),
                                (23.38,.53,.54,side),(23.87,0,.91,.12*side),
                                (24.12,0,0,0),(27.04+.10*i,0,0,0),
                                (27.45+.10*i,.18,.89,.36*side),(27.95+.14*i,1.45,.73,side),
                                (28.48+.05*i,4.56,.26,side)]:
                foot=toe+Vector((dx*side,0,0))
                if up==0:end=apex
                else:
                    axis=Vector((xx,0,up)).normalized(); end=foot+length*axis
                marks.append((t+delay,foot,end))
            r=stage.rod(f'倾架 {i+1} 木柱 {side:+d}',.049 if not i else .038,stage.wood,11)
            stage.endpoints(r,marks);stage.visible(r,21.98,28.82)
        for j in range(1):
            a0=Vector((cx-.88,y,1.49));b0=Vector((cx+.60,y,2.06))
            beam=stage.rod(f'斜撑榫 {i}',.029,stage.wood)
            m=[]
            for t,dx,dz in ((22.12,5.23,0),(23.45,1.72,-.83),(24.19,.0,.0),
                             (27.03,0,0),(27.35,1.37,-.28),(27.78,5.0,-.61)):
                off=Vector((dx*(1 if i else -1),0,dz));m.append((t+.08*i,a0+off,b0+off))
            stage.endpoints(beam,m);stage.visible(beam,22.10,27.92)
    ridge=stage.rod('过梁',.056,stage.wood,12)
    wheelpos=Vector((cx+.035,cy-.01,topz-.09))
    motion=[(22.12,(-4.95,0,-2.70)),(22.95,(-2.87,0,-2.18)),
            (23.65,(-.9,0,-.96)),(24.22,(0,0,0)),
            (27.10,(0,0,0)),(27.54,(-1.53,0,-.54)),(27.95,(-5.74,0,-1.54))]
    stage.endpoints(ridge,[(t,railends[0]+Vector(off),railends[1]+Vector(off)) for t,off in motion])
    stage.visible(ridge,22.10,28.0)
    wheel=native_spool(stage)
    keypoints(wheel,'location',stage.shot,[(t,wheelpos+Vector(off)) for t,off in motion])
    keypoints(wheel,'rotation_euler',stage.shot,[(22.12,(0,0,0)),(24.22,(0,.68,0)),
            (24.82,(0,2.83,0)),(25.0,(0,2.92,0)),(25.72,(0,5.20,0)),(26.70,(0,7.76,0)),(27.14,(0,8.15,0))])
    stage.visible(wheel,22.10,28.0)

    # For the suspension ropes, calculate both endpoints from the evaluated
    # rider and actual wheel at every other frame, including the release/lift.
    shot=stage.shot;dg=bpy.context.evaluated_depsgraph_get()
    ts=np.arange(f(shot,22.16),f(shot,28.)+1,3,dtype=int)
    fps=shot.render.fps/shot.render.fps_base
    time_at=lambda frame:(frame-1+round(10*fps))/fps
    for j,bottom in enumerate((Vector((-.72,-.17,1.02)),Vector((.51,.08,1.31)))):
        rod=stage.rod('绷紧的双兜索 '+str(j+1),.012,stage.wood,8);data=[]
        for tick in ts:
            shot.frame_set(int(tick));shot.view_layers[0].update()
            top=wheel.evaluated_get(dg).matrix_world.translation+Vector((.045*(2*j-1),0,0))
            lower=figure.evaluated_get(dg).matrix_world@bottom
            t=time_at(tick)
            if t>27.08:
                v=min(1,(t-27.08)/.71);v=v*v*(3-2*v)
                lower=lower.lerp(top+Vector((0,0,-.18)),v)
            data.append((t,top,lower))
        stage.endpoints(rod,data);stage.visible(rod,22.16,28.)
    # The pulling end walks with the grips on each draw. The wheel and rope
    # leave together when workers carry the spar offstage.
    ground=Vector((1.91,cy-.47,.05))
    haul=[(22.12,ground+Vector((3.60,0,0))),(23.22,ground+Vector((1.65,0,0))),
          (23.88,ground+Vector((.19,0,0))),(24.38,ground),(24.78,ground+Vector((.23,0,0))),
          (24.97,ground+Vector((.20,0,0))),(25.56,ground+Vector((.53,0,0))),
          (25.78,ground+Vector((.49,0,0))),(26.48,ground+Vector((.84,0,0))),
          (27.1,ground+Vector((.92,0,0))),(27.40,ground+Vector((1.18,0,0))),
          (27.85,ground+Vector((2.68,0,0))),(28.68,ground+Vector((4.15,0,0)))]
    rope=stage.rod('滑车引绳',.015,stage.wood)
    marks=[]
    for t,pt in haul:
        tick=f(shot,t);shot.frame_set(tick);shot.view_layers[0].update()
        top=wheel.evaluated_get(dg).matrix_world.translation.copy()
        # Detached end runs out through the right after the final load is set.
        if t>27.15:top=top.lerp(pt,min(.985,(t-27.15)/.55))
        marks.append((t,top,pt))
    stage.endpoints(rope,marks);stage.visible(rope,22.12,28.68)
    return workers(stage,template,wheelpos,ground,haul)



def crystal(stage):
    """Several branched ice plates inclined to each other make a real snow aggregate."""
    verts=[];faces=[]
    def twig(a,b,r):
        axis=(b-a).normalized()
        u=axis.cross(Vector((.14,.94,.27))).normalized()
        v=axis.cross(u);base=len(verts)
        for h,size in ((0,r),(.69,r*.9),(1,r*.24)):
            c=a.lerp(b,h)
            for j in range(5):
                aa=2*pi*j/5
                verts.append(tuple(c+u*(cos(aa)*size)+v*(sin(aa)*size*.56)))
        faces.extend((base+j,base+(j+1)%5,base+(j+1)%5+5,base+j+5) for j in range(5))
        faces.extend((base+5+j,base+5+(j+1)%5,base+10+(j+1)%5,base+10+j) for j in range(5))
        faces.append(tuple(base+10+j for j in range(5)));faces.append(tuple(base+4-j for j in range(5)))
    for layer in range(2):
        origin=Vector((.06*layer,.08*layer,.10*layer))
        for j in range(6):
            angle=j*pi/3+.46*layer
            axis=Vector((cos(angle),sin(angle)*(.40+layer*.24),sin(angle)*(1.-layer*.28)))
            transverse=Vector((-sin(angle),.47*cos(angle),.81*cos(angle)))
            tip=origin+axis*(.71+.22*cos(j*7.7+layer))
            twig(origin,tip,.12 if not layer else .09)
            at=origin.lerp(tip,.60)
            for side in (-1,1):twig(at,at+axis*.18+transverse*(side*.17),.055)
    ob=stage.mesh('风雪实例 · 冰花团',verts,faces,stage.snow,False)
    ob.location.z=-100;return ob


def particles(stage,name,seeds,source,field,casting):
    """Bake curl advection in metres on the scene clock, and instance solid ice.
    Seeds hold birth/impact frames, start/end positions and their real radius.
    """
    shot=stage.shot;fps=shot.render.fps/shot.render.fps_base
    first=np.array([s[0] for s in seeds],'f');last=np.array([s[1] for s in seeds],'f')
    start=np.array([s[2] for s in seeds],'f');end=np.array([s[3] for s in seeds],'f')
    radii=np.array([s[4] for s in seeds],'f');spin=np.array([s[5] for s in seeds],'f')
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(start.tolist(),[],[]);mesh.update()
    actor=stage.obj(name,mesh,casting)
    # A single cloud holds many particles. No visibility flag is switched while
    # an in-flight crystal is crossing the wall or while a flake is melting.
    for attr,kind,property_name,values in [('诞生帧','FLOAT','value',first),('着地帧','FLOAT','value',last),
                                            ('冰晶半径','FLOAT','value',radii),('自转轴','FLOAT_VECTOR','vector',spin)]:
        data=mesh.attributes.new(attr,kind,'POINT');data.data.foreach_set(property_name,values.ravel())
    positions=start.copy();duration=last-first
    clock=np.arange(int(np.floor(first.min()))-2,int(np.ceil(last.max()))+6,4)
    actor.shape_key_add(name='发射位置');keys=mesh.shape_keys;keys.use_relative=False
    # Sample the turbulence field in world coordinates. The envelope drives
    # the displacement to zero at a supported collision/flake landing.
    mag=field.field.strength
    frequency=1./max(.02,field.field.size)
    for k,tick in enumerate(clock):
        age=np.clip((tick-first)/duration,0,1)
        positions=start+(end-start)*age[:,None]
        active=np.flatnonzero((age>0)&(age<1))
        for i in active:
            u=float(age[i]);p=Vector(positions[i])
            b=noise.turbulence_vector(p*frequency+Vector((0,tick/fps*.38,0)),3,False)
            wind=mag*.065*sin(pi*u)
            positions[i]+=np.array((b.x*wind,b.y*wind*.74,b.z*wind*.37))
        pose=actor.shape_key_add(name=f'风场 {tick}')
        pose.interpolation='KEY_LINEAR'
        pose.data.foreach_set('co',np.ascontiguousarray(positions,'f').ravel())
    # Absolute-cache playback is constant in scene time; optical/material
    # controls and the crane retain their Bezier ease.
    for tick,value in ((clock[0],10.),(clock[-1],10.*len(clock))):
        keys.eval_time=value;keys.keyframe_insert(data_path='eval_time',frame=int(tick))
    for point in keys.animation_data.action.fcurves[0].keyframe_points:point.interpolation='LINEAR'
    g=bpy.data.node_groups.new(name,'GeometryNodeTree')
    for io in ('INPUT','OUTPUT'):g.interface.new_socket(name='Geometry',in_out=io,socket_type='NodeSocketGeometry')
    node=g.nodes.new;links=g.links.new
    inp=node('NodeGroupInput');out=node('NodeGroupOutput')
    def attribute(n,typ):
        a=node('GeometryNodeInputNamedAttribute');a.data_type=typ;a.inputs['Name'].default_value=n
        return a.outputs['Attribute']
    def calc(op,a,b):
        n=node('ShaderNodeMath');n.operation=op
        for socket,val in zip(n.inputs,(a,b)):
            if isinstance(val,(float,int)):socket.default_value=val
            else:links(val,socket)
        return n.outputs[0]
    now=node('GeometryNodeInputSceneTime').outputs['Frame']
    since=calc('SUBTRACT',now,attribute('诞生帧','FLOAT'))
    remain=calc('SUBTRACT',attribute('着地帧','FLOAT'),now)
    grown=calc('MINIMUM',1.,calc('MAXIMUM',0.,calc('MULTIPLY',since,.3)))
    tail=calc('MINIMUM',1.,calc('MAXIMUM',0.,calc('MULTIPLY',calc('ADD',remain,5.),.2)))
    size=calc('MULTIPLY',attribute('冰晶半径','FLOAT'),calc('MULTIPLY',grown,tail))
    motion=node('ShaderNodeVectorMath');motion.operation='SCALE'
    links(attribute('自转轴','FLOAT_VECTOR'),motion.inputs[0])
    links(calc('MULTIPLY',since,.028),motion.inputs['Scale'])
    info=node('GeometryNodeObjectInfo');info.inputs['Object'].default_value=source;info.transform_space='ORIGINAL'
    place=node('GeometryNodeInstanceOnPoints');links(inp.outputs['Geometry'],place.inputs['Points'])
    links(info.outputs['Geometry'],place.inputs['Instance'])
    links(calc('GREATER_THAN',size,.00004),place.inputs['Selection'])
    links(size,place.inputs['Scale']);links(motion.outputs['Vector'],place.inputs['Rotation'])
    # Realized geometry inherits the camera-ray visibility of this cloud.
    realize=node('GeometryNodeRealizeInstances');links(place.outputs['Instances'],realize.inputs[0])
    links(realize.outputs['Geometry'],out.inputs['Geometry'])
    mod=actor.modifiers.new('真三维冰花 · 风场','NODES');mod.node_group=g
    actor['风场']=field.name;actor['粒子数']=len(seeds);stage.visible(actor,26.70,40.83)
    return actor


def snowfall(stage,landing,bank_marks):
    src=crystal(stage)
    # Blender's Turbulence empty retains the strength/frequency for retiming
    # and for reproducibly rebuilding the cached world-space trajectories.
    bpy.ops.object.effector_add(type='TURBULENCE',location=(-.8,-2.1,2.1))
    field=bpy.context.object;field.name='展映立像 · 雪涡'
    if field.name not in stage.group.objects:stage.group.objects.link(field)
    for c in list(field.users_collection):
        if c!=stage.group:c.objects.unlink(field)
    field.field.strength=2.4;field.field.size=1.45
    rng=random.Random(711)
    sky=[];shot=stage.shot
    def spin():return tuple(rng.uniform(-1.7,1.7) for _ in range(3))
    for zone,n in [('远',900),('台前',360),('近',260),('风幕',340)]:
        for j in range(n):
            gust=zone=='风幕'
            if gust:
                sec=rng.triangular(27.25,28.89,27.82);endsec=sec+rng.uniform(.95,1.72)
                y=rng.uniform(-6.72,-5.42);x=rng.uniform(-3.45,.38)
                z=rng.uniform(3.3,4.3);d=rng.uniform(2.3,3.55);fall=rng.uniform(1.6,2.68)
                rad=rng.uniform(.008,.027)
            else:
                sec=rng.triangular(27.2,38.05,32.05)
                y=rng.uniform(-1.59,-.10) if zone=='远' else rng.uniform(-4.65,-2.58) if zone=='台前' else rng.uniform(-6.79,-4.9)
                x=rng.uniform(-5.8,4.3)
                z=rng.uniform(4.2,5.2)
                endsec=min(sec+rng.uniform(1.9,3.95),40.72)
                d=rng.uniform(.38,1.35);fall=z-.013
                rad=rng.uniform(.006,.021) if zone=='远' else rng.uniform(.013,.035)
            p=Vector((x,y,z));q=Vector((x+d,y+rng.uniform(-.19,.32),z-fall))
            if not gust and abs(q.x-FOOT.x)<1.32 and abs(q.y-FOOT.y)<.53:
                q.y-=.7
            sky.append((f(shot,sec),f(shot,endsec),p,q,rad,spin()))
    particles(stage,'真实回旋风雪 · 近中远三层',sky,src,field,False)
    # Falling clumps seen only by the lamp arrive at the recorded exposed
    # metal/snow support. Settled shapes are subsumed by the growing slip.
    flakes=[]
    sites=[v for v in landing if v[3]>.080]
    times=[a for a,_ in bank_marks];amounts=[b for _,b in bank_marks]
    for i in range(185):
        x,y,z,depth=rng.choice(sites)
        arrive=rng.triangular(28.99,34.12,31.65)
        level=float(np.interp(arrive,times,amounts))
        q=Vector((x,y,z+depth*level))+FOOT
        p=q+Vector((-rng.uniform(.11,.46),rng.uniform(-.06,.08),rng.uniform(.25,.9)))
        flakes.append((f(shot,arrive-rng.uniform(.45,1.06)),f(shot,arrive),p,q,rng.uniform(.012,.028),spin()))
    particles(stage,'实体上的落雪 · 接触阴影',flakes,src,field,True)


def frost_at_joints(stage):
    rng=random.Random(178)
    verts=[];wet=[];faces=[]
    # Probe the upper bevel of each of the actual paving slabs. Deposits
    # gather along their irregular edges; all ice melts into the same joints.
    stage.shot.frame_set(f(stage.shot,33))
    slabs=[o for o in stage.shot.objects if o.name.startswith('磨损石板')]
    for tile in slabs:
        mm=tile.matrix_world
        points=np.array([mm@v.co for v in tile.data.vertices])
        corners=points[np.argsort(points[:,2])[-8:]]
        centre=corners[:,:2].mean(0)
        if abs(centre[0])>3.7 or not -4.75<centre[1]<-.12:continue
        order=np.argsort(np.arctan2(corners[:,1]-centre[1],corners[:,0]-centre[0]))
        rim=corners[order]
        for a,b in zip(rim,np.roll(rim,-1,axis=0)):
            length=np.linalg.norm((b-a)[:2])
            if length<.15 or rng.random()>.55:continue
            normal=centre-(a[:2]+b[:2])*.5;normal/=max(np.linalg.norm(normal),.001)
            t0=rng.uniform(0,.41);t1=rng.uniform(.58,1)
            n=max(5,int((t1-t0)*length/.018));anchor=len(verts)
            for j,t in enumerate(np.linspace(t0,t1,n)):
                c=a+(b-a)*t;z=c[2]+.0018
                width=.024*(.24+.76*sin(pi*j/(n-1)))*rng.uniform(.46,1.37)
                for side,s in ((-.10,0),(0,1),(1,0)):
                    xy=c[:2]+normal*width*side
                    verts.append((xy[0],xy[1],z-.006))
                    wet.append((xy[0],xy[1],z+.0029*s))
                if j:
                    k=anchor+3*j;faces.extend([(k-3,k,k+1,k-2),(k-2,k+1,k+2,k-1)])
    if not faces:return
    mat=stage.material('砖缝初霜',(.44,.52,.56),.90)
    frost=stage.mesh('砖缝冰针与薄霜',verts,faces,mat,False)
    frost.shape_key_add(name='未结霜');sk=frost.shape_key_add(name='冻结')
    sk.data.foreach_set('co',np.asarray(wet,'f').ravel())
    keypoints(sk,'value',stage.shot,[(28.10,0),(31.05,.44),(34.80,1),(38.5,.71),(40.72,0)])
    stage.visible(frost,28.10,40.82)


def build(shot,key):
    bpy.context.window.scene=shot
    template=shot.objects['立像 · 扶正工役']
    stage=Stage(shot,key)
    figure,move=create_cast(stage)
    landing,marks=snow_banks(stage,figure)
    rigging(stage,figure,move,template)
    snowfall(stage,landing,marks)
    frost_at_joints(stage)
    remove_legacy(shot)
    stage.group['节目区间秒']='22.1–40.88'
    stage.group['石像工艺']='原生马、人、甲、披风、矛的实体铸像；顶面测高生成承雪层'
    shot.frame_set(1);shot.view_layers[0].update()
    return figure
