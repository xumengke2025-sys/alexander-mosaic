"""Fracture the historical lacuna meshes. Bullet drives the released pieces.

The simulation runs in an isolated, lightweight scene. Its sampled transforms
are written into the shot so a still, a resumed render and the full timeline
all reproduce the same impacts without depending on a disk point cache.
"""
import hashlib
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

from 共用 import RT


def _collection(scene, name):
    coll = bpy.data.collections.new(name)
    scene.collection.children.link(coll)
    return coll


def _mesh(coll, name, coords, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(coords, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    coll.objects.link(obj)
    return obj


def _keys(owner, field, marks, *, constant=False):
    """Write sampled channels in one call, including constant visibility gates."""
    if not marks:
        return
    anim = owner.animation_data_create()
    if anim.action is None:
        anim.action = bpy.data.actions.new(owner.name + ' · 运动')
        slot = anim.action.slots.new(owner.id_type, owner.name)
        anim.action_slot = slot
        bag = anim.action.layers.new('运动').strips.new(type='KEYFRAME').channelbag(slot, ensure=True)
    else:
        bag = anim.action.layers[0].strips[0].channelbag(anim.action_slot)
    times = np.asarray([f for f,_ in marks], dtype='f')
    vals = np.asarray([v for _,v in marks], dtype='f').reshape(len(marks), -1)
    for idx, yy in enumerate(vals.T):
        fc = bag.fcurves.new(field, index=idx)
        fc.keyframe_points.add(len(times))
        fc.keyframe_points.foreach_set('co', np.stack((times, yy), axis=1).ravel())
        for k in fc.keyframe_points:
            if constant:
                k.interpolation = 'CONSTANT'
            else:
                k.interpolation = 'BEZIER'
                k.handle_left_type = k.handle_right_type = 'AUTO_CLAMPED'
        fc.update()


def _span(obj, start, end=None):
    marks = [(1, True), (start, False)]
    if end is not None:
        marks.append((end+1, True))
    for prop in ('hide_render', 'hide_viewport'):
        _keys(obj, prop, marks, constant=True)


def _stone_materials():
    """UV-based grains agree across every joint, including the frozen intro."""
    for name in ('复原彩石 · 细釉', '庞贝原画 · 彩石与哑光灰浆'):
        mat = bpy.data.materials[name]
        nt = mat.node_tree
        bs = nt.nodes.get('Principled BSDF')
        if nt.nodes.get('展映 · 石粒坐标'):
            continue
        def node(kind, name):
            n = nt.nodes.new(kind); n.name = name
            return n
        uv = node('ShaderNodeTexCoord', '展映 · 石粒坐标')
        metric = node('ShaderNodeVectorMath', '壁画米制 UV'); metric.operation = 'MULTIPLY'
        metric.inputs[1].default_value = (6,3.73,1)
        nt.links.new(uv.outputs['UV'], metric.inputs[0])
        # Introduce slight deviations in the bond so the joints follow the
        # hand-laid photograph without imposing a regular black checkerboard.
        grit = node('ShaderNodeTexNoise','彩石蚀孔'); grit.inputs['Scale'].default_value=218
        grit.inputs['Detail'].default_value=2.5
        nt.links.new(metric.outputs['Vector'],grit.inputs['Vector'])
        brick=node('ShaderNodeTexBrick','层间细缝')
        brick.inputs['Scale'].default_value=1.0; brick.inputs['Brick Width'].default_value=.0098
        brick.inputs['Row Height'].default_value=.0082; brick.inputs['Mortar Size'].default_value=.00038
        brick.inputs['Mortar Smooth'].default_value=.8
        nt.links.new(metric.outputs[0],brick.inputs['Vector'])
        complement=node('ShaderNodeMath','缝隙下凹'); complement.operation='MULTIPLY_ADD'
        complement.inputs[1].default_value=-.45
        nt.links.new(brick.outputs['Fac'],complement.inputs[0]);nt.links.new(grit.outputs['Fac'],complement.inputs[2])
        vor=node('ShaderNodeTexVoronoi','晶粒釉面');vor.inputs['Scale'].default_value=118
        nt.links.new(metric.outputs[0],vor.inputs['Vector'])
        glaze=node('ShaderNodeMapRange','釉面粗糙范围')
        glaze.inputs['To Min'].default_value=.25;glaze.inputs['To Max'].default_value=.75
        nt.links.new(vor.outputs['Distance'],glaze.inputs[0])
        if name.startswith('复原'):
            nt.links.new(glaze.outputs[0],bs.inputs['Roughness'])
        else:
            # The museum sees the surviving historical photograph throughout
            # the final hold. Relief and .92 plaster roughness remain physical.
            photograph=next(n for n in nt.nodes if n.type=='TEX_IMAGE' and
                            n.image.name=='alexander_mosaic_6000x3730.jpg')
            nt.links.new(photograph.outputs['Color'],bs.inputs['Base Color'])
        # Keep the UV-indexed .92 roughness of the exposed chalk bed.
        bump=node('ShaderNodeBump','残存石粒小棱面')
        bump.inputs['Strength'].default_value=.21
        bump.inputs['Distance'].default_value=.00065
        if bs.inputs['Normal'].is_linked:
            nt.links.new(bs.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
        nt.links.new(complement.outputs[0],bump.inputs['Height']);nt.links.new(bump.outputs[0],bs.inputs['Normal'])
    mat=bpy.data.materials['旧铺面 · 磨砂石灰岩']
    nt=mat.node_tree; bs=nt.nodes.get('Principled BSDF')
    if not nt.nodes.get('洞石 · 晶孔'):
        objco=nt.nodes.new('ShaderNodeTexCoord').outputs['Object']
        pore=nt.nodes.new('ShaderNodeTexVoronoi');pore.name='洞石 · 晶孔'
        pore.inputs['Scale'].default_value=48;nt.links.new(objco,pore.inputs['Vector'])
        cavity=nt.nodes.new('ShaderNodeMapRange');cavity.inputs['From Min'].default_value=.12
        cavity.inputs['From Max'].default_value=.42;cavity.interpolation_type='SMOOTHERSTEP'
        nt.links.new(pore.outputs['Distance'],cavity.inputs[0])
        bump=nt.nodes.new('ShaderNodeBump');bump.inputs['Distance'].default_value=.0025
        bump.inputs['Strength'].default_value=.52
        if bs.inputs['Normal'].is_linked:
            nt.links.new(bs.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
        nt.links.new(cavity.outputs[0],bump.inputs['Height']);nt.links.new(bump.outputs[0],bs.inputs['Normal'])
        rough=nt.nodes.new('ShaderNodeMapRange');rough.inputs['To Min'].default_value=.90;rough.inputs['To Max'].default_value=.67
        nt.links.new(cavity.outputs[0],rough.inputs[0]);nt.links.new(rough.outputs[0],bs.inputs['Roughness'])
        # Only nearby occlusion darkens worn edges; preserve the projected shadows.
        ao=nt.nodes.new('ShaderNodeAmbientOcclusion');ao.inputs['Distance'].default_value=.065;ao.samples=4
        tint=nt.nodes.new('ShaderNodeMixRGB');tint.blend_type='MULTIPLY';tint.inputs[0].default_value=.22
        if bs.inputs['Base Color'].is_linked:
            nt.links.new(bs.inputs['Base Color'].links[0].from_socket,tint.inputs[1])
        nt.links.new(ao.outputs['Color'],tint.inputs[2]);nt.links.new(tint.outputs[0],bs.inputs['Base Color'])
    # Retain the game's fluting and weather maps. Pits occupy the stone surface,
    # leaving the column silhouette and the convex receiving faces unchanged.
    material=bpy.data.materials.get('greek_temple_columns_single_piece01_destruct01 · 游戏材质')
    if material and material.use_nodes and not material.node_tree.nodes.get('柱身 · 风蚀'):
        nt=material.node_tree;bs=nt.nodes.get('Principled BSDF')
        if bs:
            pits=nt.nodes.new('ShaderNodeTexNoise');pits.name='柱身 · 风蚀'
            pits.inputs['Scale'].default_value=74;pits.inputs['Detail'].default_value=3.5
            nt.links.new(nt.nodes.new('ShaderNodeTexCoord').outputs['Object'],pits.inputs['Vector'])
            bump=nt.nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.23;bump.inputs['Distance'].default_value=.002
            if bs.inputs['Normal'].is_linked:
                nt.links.new(bs.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
            nt.links.new(pits.outputs['Fac'],bump.inputs['Height']);nt.links.new(bump.outputs[0],bs.inputs['Normal'])


def _domains(coords, faces, spacing, rng):
    """Skew a Voronoi bond, then keep connected regions of the source mask."""
    centres=np.array([coords[f].mean(axis=0)[[0,2]] for f in faces])
    lo=centres.min(0);hi=centres.max(0)
    xs=np.arange(lo[0]-.2*spacing,hi[0]+spacing,spacing)
    zs=np.arange(lo[1]-.2*spacing,hi[1]+spacing,spacing)
    sites=np.array([(x,z) for x in xs for z in zs])+rng.uniform(-.30,.30,(len(xs)*len(zs),2))*spacing
    x,z=centres.T
    warped=centres+np.column_stack((.016*np.sin(34*z+6*x)+.008*np.sin(108*z),.012*np.sin(47*x-7*z)))
    groups=np.empty(len(faces),int)
    for begin in range(0,len(groups),4096):
        part=warped[begin:begin+4096]
        groups[begin:begin+len(part)]=np.argmin(((part[:,None]-sites)**2).sum(-1),axis=1)
    parents=np.arange(len(faces))
    def root(i):
        while parents[i]!=i:
            parents[i]=parents[parents[i]];i=parents[i]
        return int(i)
    first={}
    for i,face in enumerate(faces):
        for v in face:
            k=(int(groups[i]),v)
            j=first.setdefault(k,i)
            if i!=j:parents[root(i)]=root(j)
    connected={}
    for i in range(len(faces)):
        connected.setdefault(root(i),[]).append(i)
    # Single-tessera islands within a cell follow their nearest substrate:
    # these are tiny photographed punctures, not separate large plates.
    major={k:v for k,v in connected.items() if len(v)>=12}
    centres_major=np.array([centres[v].mean(0) for v in major.values()])
    indices=list(major)
    for k,ids in connected.items():
        if k not in major:
            nearest=np.argmin(((centres_major-centres[ids].mean(0))**2).sum(1))
            major[indices[nearest]].extend(ids)
    return list(major.values())


def _rim(faces):
    edges={}
    for face in faces:
        for a,b in zip(face,face[1:]+face[:1]):
            key=(min(a,b),max(a,b))
            if key in edges:del edges[key]
            else:edges[key]=(a,b)
    return list(edges.values())


def _longest_edge_loop(edges, coords):
    outgoing={}
    for a,b in edges:outgoing.setdefault(a,[]).append(b)
    paths=[]
    while outgoing:
        start=next(iter(outgoing))
        path=[start]
        while path[-1] in outgoing:
            last=path[-1];path.append(outgoing[last].pop())
            if not outgoing[last]:del outgoing[last]
        if len(path)>2:paths.append(coords[path])
    return max(paths,key=lambda pts:np.linalg.norm(np.diff(pts,axis=0),axis=1).sum()) if paths else None


def _hull(points):
    """A small convex Bullet proxy keeps detailed cracked edges on the render mesh."""
    p=np.unique(points.round(5),axis=0)
    def cross(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    def half(sequence):
        result=[]
        for pt in sequence:
            while len(result)>1 and cross(result[-2],result[-1],pt)<=1e-7:result.pop()
            result.append(pt)
        return result
    return np.asarray(half(p)[:-1]+half(p[::-1])[:-1])


def _prism(ring, depth):
    count=len(ring)
    vertices=[(x,y,z) for y in (-depth/2,depth/2) for x,z in ring]
    faces=[tuple(range(count)),tuple(reversed(range(count,2*count)))]
    faces.extend((i,i+count,(i+1)%count+count,(i+1)%count) for i in range(count))
    return vertices,faces


def _dark_crack(coll, name, coords, release, material):
    if coords is None or len(coords)<7:return
    # Follow an irregular part of the actual future exposed edge. Its open
    # end grows just before release and is swallowed by the mechanical gap.
    coords=coords[:max(5,int(len(coords)*.58))]
    reduced=[coords[0]]
    for pt in coords[1:]:
        if np.linalg.norm(pt-reduced[-1])>.012:reduced.append(pt)
    if len(reduced)<3:return
    data=bpy.data.curves.new(name,'CURVE');data.dimensions='3D';data.resolution_u=1
    data.bevel_depth=.0017;data.bevel_resolution=1
    curve=data.splines.new('POLY');curve.points.add(len(reduced)-1)
    for j,(point,v) in enumerate(zip(curve.points,reduced)):
        point.co=(v[0],v[1]-.00145,v[2],1)
        point.radius=.25+.75*math.sin(math.pi*(j+.5)/len(reduced))**.52
    ob=bpy.data.objects.new(name,data);coll.objects.link(ob);data.materials.append(material)
    ob.visible_shadow=False
    _span(ob,release-14,release-1)
    _keys(data,'bevel_factor_end',[(release-14,.001),(release-8,.41),(release-1,1.0)])


def _wall_chunks(scene, stone, cracks, rng, frame):
    sources=[o for o in bpy.data.collections['02 · 六区石壳'].objects if o.get('first')==1]
    paint=bpy.data.materials['复原彩石 · 细釉']; edge=bpy.data.materials['浅米灰 · 新鲜断面']
    line=bpy.data.materials.new('龟裂 · 灰缝深处')
    line.diffuse_color=(.041,.030,.021,1);line.roughness=.95
    chunks=[]
    for source in sorted(sources,key=lambda o:o['zone']):
        zone=source['zone']; idx=zone-1
        cue=(27.0,36.1,44.0,46.0,47.5,56.0)[idx]
        # The final plate is released on the singer's turn at 56 seconds.
        spread=(21,34,18,20,17,43)[idx]
        origin=frame(cue)-(spread if zone==6 else 0)
        src=source.data; vv=np.zeros(len(src.vertices)*3,dtype='f')
        src.vertices.foreach_get('co',vv);world=vv.reshape(-1,3)+np.asarray(source.location)
        faces=[list(p.vertices) for p in src.polygons]
        domains=_domains(world,faces,(.32,.26,.32,.35,.27,.36)[idx],rng)
        zoneset=[]
        for part,rows in enumerate(domains):
            group=[faces[i] for i in rows]
            ids=np.unique([i for face in group for i in face])
            coords=world[ids]
            lookup={idx:j for j,idx in enumerate(ids)}
            local_faces=[[lookup[v] for v in face] for face in group]
            rim=_rim(local_faces)
            ring=_hull(coords[np.unique(rim)][:,[0,2]])
            if len(ring)<3:raise ValueError((zone,part,'degenerate plate'))
            thickness=.020
            centre=np.array([ring[:,0].mean(),coords[:,1].mean()+thickness/2,ring[:,1].mean()])
            positions=coords-centre
            name=f'脱落石壳 Z{zone} · {part:03d}'
            ob=_mesh(stone,name,positions.tolist(),local_faces)
            ob.location=centre
            ob.data.materials.append(paint);ob.data.materials.append(edge)
            uv=np.stack(((coords[:,0]+3)/6,(coords[:,2]-.18)/3.73),axis=1)
            loop_ids=np.empty(len(ob.data.loops),dtype=np.int32)
            ob.data.loops.foreach_get('vertex_index',loop_ids)
            ob.data.uv_layers.new(name='壁画原图 UV').data.foreach_set('uv',np.asarray(uv[loop_ids],dtype='f').ravel())
            ob.data.polygons.foreach_set('use_smooth',np.ones(len(local_faces),dtype=bool))
            shell=ob.modifiers.new('石层断面 · 2 cm','SOLIDIFY');shell.thickness=thickness
            shell.offset=-1;shell.material_offset=1;shell.material_offset_rim=1
            area=abs(np.dot(ring[:,0],np.roll(ring[:,1],1))-np.dot(ring[:,1],np.roll(ring[:,0],1)))*.5
            ring=ring-np.array([centre[0],centre[2]])
            zoneset.append(dict(obj=ob,zone=zone,centre=centre,area=area,thick=thickness,
                                ring=ring,edge=_longest_edge_loop(rim,coords)))
        # First releases travel through adjacent courses. The bottom band
        # resolves from right to left, leaving a lower-left slab for the accent.
        def order(rec):
            x,_,z=rec['centre']
            return -x+.04*math.sin(z*9) if zone==6 else -z+(.42 if zone%2 else -.35)*x+.08*math.sin(8*x+3*z)
        zoneset.sort(key=order)
        if zone==6:
            # Keep a broad lower-left lamina anchored through the king's toast.
            # Nearby chips precede it; the last dark gap should be readable.
            lower_left=[c for c in zoneset if c['centre'][0]<-.9 and c['centre'][2]<1.4]
            anchor=max(lower_left,key=lambda c:c['area'])
            zoneset.pop(next(i for i,v in enumerate(zoneset) if v is anchor))
            zoneset.append(anchor)
        for j,c in enumerate(zoneset):
            c['release']=origin+round(spread*j/max(1,len(zoneset)-1))
            c['obj']['历史缺失区']=zone;c['obj']['脱落帧']=c['release'];c['obj']['厚度米']=thickness
            _dark_crack(cracks,'裂纹 '+c['obj'].name,c.pop('edge'),c['release'],line)
        chunks.extend(zoneset)
    return chunks


def _pose_keys_for_launch(simobj, c, t):
    centre=np.asarray(c['centre']);kick=np.asarray(c['launch']);tilt=np.asarray(c['tilt'])
    dt=1/c['fps']
    simobj.rotation_mode='XYZ'
    if not c.get('secondary'):
        for f,p,r in [(t-14,centre,np.zeros(3)),(t-4,centre+kick*dt*.22,tilt*.13),
                      (t-2,centre+kick*dt*1.5,tilt*.63),(t-1,centre+kick*dt*2.5,tilt)]:
            simobj.location=p;simobj.rotation_euler=r
            simobj.keyframe_insert(data_path='location',frame=f)
            simobj.keyframe_insert(data_path='rotation_euler',frame=f)
    else:
        # Give freshly detached grains an upwards impact impulse.
        for f,advance in ((t-3,-1.75),(t-2,-.83),(t-1,0)):
            simobj.location=centre+kick*dt*advance
            simobj.rotation_euler=tilt*(advance+2.0)
            simobj.keyframe_insert(data_path='location',frame=f)
            simobj.keyframe_insert(data_path='rotation_euler',frame=f)
    for f,held in ((1,True),(t-1,True),(t,False)):
        simobj.rigid_body.kinematic=held
        simobj.keyframe_insert(data_path='rigid_body.kinematic',frame=f)


def _simplify_trajectory(values,position_error=.00055,quaternion_error=.00065):
    """Compress quiescent segments while retaining the exact contact samples."""
    keep={0,len(values)-1}
    def split(a,b):
        if b<=a+1:return
        t=np.arange(1,b-a)[:,None]/(b-a)
        pred=(1-t)*values[a,1:]+t*values[b,1:]
        pred[:,3:]/=np.maximum(np.linalg.norm(pred[:,3:],axis=1)[:,None],1e-12)
        err=values[a+1:b,1:]-pred
        score=np.maximum(np.linalg.norm(err[:,:3],axis=1)/position_error,
                         np.linalg.norm(err[:,3:],axis=1)/quaternion_error)
        i=int(np.argmax(score))
        if score[i]>1:
            k=a+i+1;keep.add(k);split(a,k);split(k,b)
    split(0,len(values)-1)
    return values[sorted(keep)]


def _step_height(x,y):
    if abs(x)<=3.28 and -.32<=y<=.04:return .17
    if abs(x)<=3.28 and -.62<=y<=.04:return .088
    return .004


def _simulate(scene, pieces, label):
    fps=scene.render.fps/scene.render.fps_base
    first=min(c['release'] for c in pieces)-17
    last=max(c['release'] for c in pieces)+125
    sim=bpy.data.scenes.new('石壳 Bullet · '+label)
    sim.render.fps=scene.render.fps;sim.render.fps_base=scene.render.fps_base
    sim.frame_end=last-first+1
    bpy.context.window.scene=sim
    def select(objects):
        bpy.ops.object.select_all(action='DESELECT')
        for o in objects:o.select_set(True)
        bpy.context.view_layer.objects.active=objects[0]
    def box(name,lo,hi):
        centre=(np.asarray(lo)+np.asarray(hi))*.5
        v=[np.array((x,y,z))-centre for x in (lo[0],hi[0]) for y in (lo[1],hi[1]) for z in (lo[2],hi[2])]
        obj=_mesh(sim.collection,name,v,[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)])
        obj.location=centre
        return obj
    # These are the two actual physical step depths in the theatre; ground
    # is the top of the travertine courses, four millimetres above the sand.
    colliders=[box('碰撞 · 地砖',(-14,-12,-.7),(14,8,.004)),
               box('碰撞 · 石灰底墙',(-6,.032,0),(6,.48,6)),
               box('碰撞 · 前阶',(-3.28,-.62,.0),(3.28,.035,.088)),
               box('碰撞 · 高阶',(-3.28,-.32,.001),(3.28,.035,.17))]
    select(colliders);bpy.ops.rigidbody.objects_add(type='PASSIVE')
    for ob in colliders:
        body=ob.rigid_body;body.collision_shape='BOX';body.friction=.85;body.restitution=.12
        body.use_margin=True;body.collision_margin=.0005
    dynamic=[]
    for i,c in enumerate(pieces):
        vv,ff=_prism(c['ring'],c['thick'])
        ob=_mesh(sim.collection,'物理 · '+str(i),vv,ff)
        ob.location=c['centre'];dynamic.append(ob)
    select(dynamic);bpy.ops.rigidbody.objects_add(type='ACTIVE')
    world=sim.rigidbody_world
    world.substeps_per_frame=12;world.solver_iterations=24
    world.point_cache.frame_start=1;world.point_cache.frame_end=sim.frame_end
    for i,(ob,c) in enumerate(zip(dynamic,pieces)):
        body=ob.rigid_body
        body.collision_shape='CONVEX_HULL';body.mass=max(.003,c['area']*c['thick']*1550)
        body.friction=.85;body.restitution=.17 if c.get('secondary') else .10
        body.use_margin=True;body.collision_margin=min(.0012,c['thick']*.08)
        body.linear_damping=.12;body.angular_damping=.20
        body.use_deactivation=True;body.deactivate_linear_velocity=.09;body.deactivate_angular_velocity=.13
        c['fps']=fps
        _pose_keys_for_launch(ob,c,c['release']-first+1)
    sim.frame_set(1)
    values=[[] for _ in pieces];landings=[None]*len(pieces)
    try:
        graph=bpy.context.evaluated_depsgraph_get()
        for t in range(1,sim.frame_end+1):
            sim.frame_set(t)
            f=t+first-1
            for i,(ob,c) in enumerate(zip(dynamic,pieces)):
                if f<c['release']-14:continue
                if f>c['release']+120:continue
                m=ob.evaluated_get(graph).matrix_world
                q=np.asarray(m.to_quaternion());p=np.asarray(m.translation)
                if values[i] and np.dot(values[i][-1][4:],q)<0:q=-q
                values[i].append(np.r_[f,p,q])
                if landings[i] is None and f>=c['release']+1:
                    mm=np.array(m)
                    verts=np.asarray([(x,y,z) for x,z in c['ring'] for y in (-c['thick']/2,c['thick']/2)])
                    points=verts@mm[:3,:3].T+mm[:3,3]
                    contacts=np.array([pt[2]-_step_height(pt[0],pt[1]) for pt in points])
                    k=int(np.argmin(contacts))
                    if contacts[k]<.013:
                        landings[i]=(f,points[k])
        for i,c in enumerate(pieces):
            result=np.asarray(values[i])
            if result[-1,3]<-.003 or result[-1,2]>.036 or result[-1,3]>.52:
                raise ValueError(('落片越过墙面或地砖',label,i,result[-1,1:4]))
            if landings[i] is None:
                # A fragment may physically settle on top of an earlier slab.
                moving=np.linalg.norm(np.diff(result[:,1:4],axis=0),axis=1)
                start_idx=int(np.searchsorted(result[:,0],c['release']+5))
                rest=next((j for j in range(start_idx,len(moving)-3)
                           if np.max(moving[j:j+4])<.003 and result[j,3]<.45),None)
                if rest is None:raise ValueError(('碎片未落地',label,i,c['centre'].tolist(),result[-1].tolist()))
                landings[i]=(int(result[rest,0]),result[rest,1:4].copy())
            c['land'],c['contact']=landings[i]
            c['track']=_simplify_trajectory(result)
    finally:
        bpy.context.window.scene=scene
        for obj in list(sim.objects):
            mesh=obj.data
            bpy.data.objects.remove(obj,do_unlink=True)
            if mesh.users==0:bpy.data.meshes.remove(mesh)
        bpy.data.scenes.remove(sim)


def _physics(scene,pieces,label):
    # Rebuild changes invalidate only the simulation, never a saved film.
    # A cache is optional; complete world-space clips live inside the .blend.
    token=hashlib.sha256(Path(__file__).read_bytes())
    token.update(str((scene.render.fps,scene.render.fps_base)).encode())
    for c in pieces:
        for k in ('ring','release','centre','area','thick','launch','tilt'):
            token.update(np.asarray(c[k],dtype='d').tobytes())
    location=RT/'cache'/'展映石壁';location.mkdir(parents=True,exist_ok=True)
    path=location/f'{label}_{token.hexdigest()[:20]}.npz'
    if path.exists():
        with np.load(path) as archive:
            for j,c in enumerate(pieces):
                c['track']=archive['姿态'+str(j)];impact=archive['接触'][j]
                c['land']=int(impact[0]);c['contact']=impact[1:].copy()
    else:
        _simulate(scene,pieces,label)
        info={'接触':np.asarray([np.r_[c['land'],c['contact']] for c in pieces])}
        info.update({'姿态'+str(j):c['track'] for j,c in enumerate(pieces)})
        tmp=path.with_suffix('.writing.npz');np.savez_compressed(tmp,**info);tmp.replace(path)
    for c in pieces:
        track=c['track'];ob=c['obj'];ob.rotation_mode='QUATERNION'
        _keys(ob,'location',[(v[0],v[1:4]) for v in track])
        _keys(ob,'rotation_quaternion',[(v[0],v[4:]) for v in track])
        ob['首次碰撞帧']=c['land'];ob['烘焙方法']='Bullet · 12 子步 / 24 迭代'
        ob['终止高度米']=float(track[-1,3]);ob['接触世界点']=list(c['contact'])


def _impact_grains(primary,coll,rng):
    chips=[]
    chalk=bpy.data.materials['浅米灰 · 新鲜断面']
    for main in primary:
        n=1+int(main['area']>.025)+int(main['area']>.07)
        for j in range(n):
            radius=rng.uniform(.007,.021)
            t=np.arange(6)*(math.tau/6)+rng.uniform(-.18,.18,6)
            ring=np.stack((np.cos(t)*radius,np.sin(t)*radius*.72),axis=1)
            thickness=radius*rng.uniform(.37,.61)
            verts,faces=_prism(ring,thickness)
            ob=_mesh(coll,'落地剥出的石粒 '+main['obj'].name,verts,faces);ob.data.materials.append(chalk)
            contact=np.asarray(main['contact']).copy()
            contact[1]-=rng.uniform(.008,.036)
            contact[2]=max(_step_height(*contact[:2])+radius*1.2,contact[2])+radius*.5
            release=main['land']+j%2
            _span(ob,release-1)
            chips.append(dict(obj=ob,zone=main['zone'],centre=contact,area=radius**2*2.6,
                              ring=ring,thick=thickness,release=release,secondary=True,
                              launch=np.array((rng.uniform(-.42,.42),-rng.uniform(.23,.60),rng.uniform(.42,.95))),
                              tilt=rng.uniform(-.33,.33,3)))
    return chips


def _dust(scene,primary,coll,rng,mult):
    # A true volume cloud, illuminated by the same stage lamps. The density
    # decays radially while its physical envelope lifts and expands.
    data=bpy.data.materials['石灰粉 · 局部体积'].copy()
    data.name='湿石灰粉 · 碎口与落点'
    nt=data.node_tree;target=next(n for n in nt.nodes if n.type=='VOLUME_SCATTER')
    strength=nt.nodes.new('ShaderNodeMath');strength.operation='MULTIPLY';strength.inputs[1].default_value=3.8
    nt.links.new(target.inputs['Density'].links[0].from_socket,strength.inputs[0])
    nt.links.new(strength.outputs[0],target.inputs['Density'])
    target.inputs['Anisotropy'].default_value=.17;target.inputs['Color'].default_value=(.77,.70,.59,1)
    import bmesh
    cloud=bpy.data.meshes.new('石灰团 · 有界体积')
    bm=bmesh.new();bmesh.ops.create_icosphere(bm,subdivisions=2,radius=1.);bm.to_mesh(cloud);bm.free()
    cloud.materials.append(data)
    for c in primary:
        for location,cue,hit in ((c['centre'],c['release'],False),(c['contact'],c['land'],True)):
            p=np.array(location);p[1]-=.025
            if hit:p[2]=max(_step_height(*p[:2])+.012,p[2]+.009)
            size=np.clip(np.sqrt(c['area'])*.65,.035,.27)
            ob=bpy.data.objects.new(('落点粉尘 ' if hit else '断口石灰 ')+c['obj'].name,cloud);coll.objects.link(ob)
            wind=rng.uniform(-.5,.25)*size
            drift=np.array([wind,-size*(.33 if hit else .60),size*(.90 if hit else -.82)])
            span=max(9,round((17 if hit else 14)*mult))
            _span(ob,cue,cue+span)
            _keys(ob,'location',[(cue,p),(cue+round(span*.46),p+drift*.52),(cue+span,p+drift)])
            _keys(ob,'scale',[(cue,(.002,.002,.002)),
                              (cue+round(span*.28),(size*.65,size*.26,size*(.29 if hit else .53))),
                              (cue+round(span*.7),(size,size*.58,size*(.50 if hit else .84))),
                              (cue+span,(.004,.004,.004))])
    return cloud


def build(shot,intro):
    """Build all six independently timed, mechanically simulated loss zones."""
    if '展映 · 石壳与残片' in bpy.data.collections:
        raise ValueError('展映石壁已经在当前场景生成')
    from 展映共用 import local_frame
    bpy.context.window.scene=shot;shot.frame_set(1);bpy.context.view_layer.update()
    stone=_collection(shot,'展映 · 石壳与残片')
    cracks=_collection(shot,'展映 · 灰裂与粉尘')
    _stone_materials()
    rng=np.random.default_rng(20261201)
    pieces=_wall_chunks(shot,stone,cracks,rng,lambda t:local_frame(shot,t))
    for ob in [*bpy.data.collections['02 · 六区石壳'].objects,*bpy.data.collections['03 · 剥落与扬尘'].objects]:
        ob.animation_data_clear();ob.hide_render=True;ob.hide_viewport=True
    for c in pieces:
        c['launch']=np.array((rng.uniform(-.12,.12),-rng.uniform(.36,.64),rng.uniform(-.09,.015)))
        c['tilt']=np.array((rng.uniform(.025,.090),rng.uniform(-.037,.037),rng.uniform(-.035,.035)))
    _physics(shot,pieces,'墙片')
    grains=_impact_grains(pieces,stone,rng)
    _physics(shot,grains,'落点次碎粒')
    _dust(shot,pieces,cracks,rng,(shot.render.fps/shot.render.fps_base)/24)
    shot.frame_set(1);bpy.context.view_layer.update()
    shot['展映·实体落片数']=len(pieces);shot['展映·碰撞次碎粒数']=len(grains)
    shot['展映·各区首末脱落帧']=[x for zone in range(1,7) for x in
        (min(c['release'] for c in pieces if c['zone']==zone),max(c['release'] for c in pieces if c['zone']==zone))]
    shot['展映·末次接触帧']=max(c['land'] for c in [*pieces,*grains])
    print('MASONRY_BAKED',len(pieces),len(grains),list(shot['展映·各区首末脱落帧']),shot['展映·末次接触帧'],flush=True)
    return stone,cracks
