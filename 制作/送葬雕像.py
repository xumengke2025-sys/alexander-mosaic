from 送葬舞台 import *
from 送葬编排 import ROYAL_BODY,HD_ARMOUR
from math import sin,cos,pi,radians
import random
from PIL import Image



def statue():
    # Both native mount tracks are sampled at the same footfall. Only the right
    # arm comes from the game's pointing gesture; the pelvis stays in the saddle.
    sources=[ROYAL_BODY,'summ_alexander_hair','hellenic_tunic1',HD_ARMOUR,'hellenic_companion_cloak']
    hr,rider=actor('取型 · 亚历山大','rome_man_game',sources,1,1596)
    # The cinematic royal skin supplies head, hands and feet. Its sleeved
    # variant omits the upper arms and forearms, even with the cuirass fitted.
    # Fill just those two anatomical spans with matching native weighted skin.
    sleeves=skin(rider,'roman_skin1_shape1',[(1,1596)])
    rest=np.array([v.co for v in sleeves.data.vertices])
    arms=(abs(rest[:,0])>.145)&(rest[:,2]>1.18)
    hm,mount=actor('取型 · 布西发拉斯','horse_r2',['default_horse_a'],1,1596)
    hd,donor=actor('取型 · 指向','rome_man_game',[],1,1596)
    for rig,clip,phase in [(mount,'horse_walk',.28),(rider,'horse_rider_walk',.28),
                           (donor,'sws_stand_point_forward',12/30)]:
        add_clip(rig,clip,305,306,0,phase)
    shot.frame_set(305);bpy.context.view_layer.update()
    graph=bpy.context.evaluated_depsgraph_get()
    riding=rider.evaluated_get(graph);gesture=donor.evaluated_get(graph)
    arm=gesture.pose.bones['bn_rightarm']
    pointing={b.name for b in [arm,*arm.children_recursive]}
    basis={b.name:(gesture if b.name in pointing else riding).pose.bones[b.name].matrix_basis.copy()
           for b in riding.pose.bones}
    rider.animation_data_clear()
    for name,local in basis.items():rider.pose.bones[name].matrix_basis=local
    bpy.context.view_layer.update()
    verts=[];polys=[]
    for root in [hm,hr]:
        for o in mesh_children(root):
            ev=o.evaluated_get(graph)
            faces=[tuple(p.vertices) for p in ev.data.polygons]
            if o==sleeves:
                faces=[face for face in faces if arms[list(face)].all()]
            elif o.get('source')==ROYAL_BODY:
                original=np.array([v.co for v in o.data.vertices])
                palms=(abs(original[:,0])>.52)&(original[:,2]>1.18)
                faces=[face for face in faces if not palms[list(face)].all()]
            used=sorted({i for face in faces for i in face})
            offset=len(verts);index={j:offset+k for k,j in enumerate(used)}
            verts.extend(tuple(ev.matrix_world@ev.data.vertices[j].co) for j in used)
            polys.extend(tuple(index[j] for j in face) for face in faces)
    for root in (hm,hr,hd):remove_tree(root)
    full=bpy.data.meshes.new('亚历山大 · 骑乘指挥定姿');full.from_pydata(verts,[],polys);full.update()
    # The statue stands in the right wing. The oblique memorial light projects
    # it into the picture; the later frontal Roman light naturally misses it.
    y,z=-1.69,.77
    scale=.608;angle=radians(-75)
    xs=[scale*(vx*cos(angle)-vy*sin(angle)) for vx,vy,vz in verts]
    subject_centre=3.37
    x=subject_centre-(min(xs)+max(xs))*.5
    template=next(o for o in stage.objects if o.name.startswith('柱座'))
    plinth=template.copy();relics.objects.link(plinth);plinth.name='纪念像 · 基座'
    plinth.location=(subject_centre,y,z/2);plinth.dimensions=(1.28,.42,z)
    visible(plinth,[(1,1596)]);shadow(plinth)
    for label,level,width,depth in [('足线',.048,1.48,.54),('檐口',z-.048,1.52,.55)]:
        trim=template.copy();relics.objects.link(trim);trim.name='骑像基座 · '+label
        trim.location=(subject_centre,y,level);trim.dimensions=(width,depth,.096)
        visible(trim,[(1,1596)]);shadow(trim)

    figure=obj('纪念像 · 完整体',full,relics)
    figure.scale=(scale,)*3;figure.rotation_euler.z=angle
    figure['取型资产']=', '.join(['default_horse_a',*sources])
    figure['原生前臂']='roman_skin1_shape1'
    figure['马与骑手动作']='horse_walk + horse_rider_walk @ 0.28'
    figure['指挥动作']='sws_stand_point_forward @ 12/30'
    foot_z=min(v.co.z for v in full.vertices)*figure.scale.z
    for frame,dx,dz in [(305,1.42,-1.70),(326,.76,-1.27),(363,.17,-.58),
                        (399,.025,.10),(417,0,.085),(429,0,0)]:
        key(figure,'location',frame,(x+dx,y,z-foot_z+dz))
    visible(figure,[(305,1596)]);shadow(figure)

    # The lifted object owns both slings. Pull them up past the lintel before hiding them.
    for side in (-1,1):
        line=model('cloth_rope_1',relics);line.data=line.data.copy()
        line.parent=figure
        for vertex in line.data.vertices:
            xx,yy,zz=vertex.co
            t=(xx+1.734)/3.468
            vertex.co=((zz-2.20)*.06,side*(.66-.18*t)+yy*.17,1.07+7.85*t)
        visible(line,[(305,436)])
        for frame,lift in [(429,0),(431,.12),(436,4.20)]:
            key(line,'location',frame,(0,0,lift))
    work,worker=actor('立像 · 扶正工役','rome_man_game',
                      ['roman_skin1_shape1','hellenic_tunic1','hellenic_kausia'],302,446,.88)
    paths(work,[(302,-3.95,-.82,0,86),(342,-.95,-.82,0,82),
                (370,1.67,-1.46,0,79),(394,2.32,-1.97,0,79),
                (424,2.45,-2.02,0,82),(446,3.85,-.82,0,85)])
    add_clip(worker,'sws_walk_124_cm',302,374,.91,.21)
    add_clip(worker,'sws_stand',368,430,.50,0,True,6)
    add_clip(worker,'sws_walk_124_cm',424,446,.96,0,True,7)
    # Register the palm with the moving contour of the final stone in the shadow plane.
    marker=point('工役 · 接像',work,(-.19,-.35,1.68))
    ik(worker,'left',marker,[(302,0),(370,0),(386,1),(424,1),(430,0)])
    return figure

def petal_atlas():
    # Isolate a real petal from the transparent ground decal rather than rendering its cube projector.
    texture=source['rose_petal_decal01']['materials'][0]['0']['file']
    image=Image.open(ext/texture).convert('RGBA')
    mask=np.array(image.getchannel('A').resize((256,256)))>100
    groups=[]
    for y,x in zip(*np.where(mask)):
        if not mask[y,x]:continue
        group=[];stack=[(int(y),int(x))];mask[y,x]=False
        while stack:
            yy,xx=stack.pop();group.append((yy,xx))
            for dy,dx in [(0,1),(0,-1),(1,0),(-1,0)]:
                ny,nx=yy+dy,xx+dx
                if 0<=ny<256 and 0<=nx<256 and mask[ny,nx]:
                    mask[ny,nx]=False;stack.append((ny,nx))
        if len(group)>4:groups.append(group)
    pieces=[]
    for i,g in enumerate(sorted(groups,key=len,reverse=True)[:4]):
        yy,xx=np.transpose(g);l,t=max(0,min(xx)-1)*8,max(0,min(yy)-1)*8
        r,b=min(256,max(xx)+2)*8,min(256,max(yy)+2)*8
        dest=ext/f'原生玫瑰瓣_{i}.png';image.crop((l,t,r,b)).save(dest)
        mat=material('祭礼落花 '+str(i),(.30,.03,.022),.8)
        nodes=mat.node_tree.nodes;links=mat.node_tree.links
        tex=nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(dest),check_existing=True)
        bs=nodes['Principled BSDF'];links.new(tex.outputs['Alpha'],bs.inputs['Alpha'])
        links.new(tex.outputs['Color'],bs.inputs['Base Color'])
        # A cupped petal, sampled from the original decal with its alpha edge.
        m=bpy.data.meshes.new('花瓣 · 原图裁切')
        m.from_pydata([(-.5,0,-.52),(.5,0,-.52),(.5,0,.52),(-.5,0,.52),(0,-.08,0)],[],
                      [(0,1,4),(1,2,4),(2,3,4),(3,0,4)]);m.update()
        uv=m.uv_layers.new();uvs=[(0,0),(1,0),(1,1),(0,1),(.5,.5)]
        for li in m.loops:uv.data[li.index].uv=uvs[li.vertex_index]
        m.materials.append(mat);pieces.append(m)
    return pieces

def petals():
    parts=petal_atlas();rng=random.Random(307)
    for i in range(32):
        first=244+i%31;end=first+36+rng.randrange(11)
        o=obj('游行 · 玫瑰花瓣',parts[i%len(parts)],relics)
        x=rng.uniform(-2.7,2.5);y=rng.uniform(-3.55,-.48)
        size=rng.uniform(.044,.087);z=rng.uniform(3.6,4.6)
        if i==31:first,end,x,y,z=257,312,2.17,-.40,4.12
        o.scale=(size,)*3;phase=rng.random()*pi*2
        for f in range(first,end+1):
            t=(f-first)/(end-first)
            pos=(x+.31*t+.08*sin(t*7+phase)*sin(pi*t),y+.02*sin(t*6),z*(1-t**1.35)+(.278 if i==31 else .008)*t)
            key(o,'location',f,pos)
            key(o,'rotation_euler',f,(t*3.4+phase,t*2.9,t*2))
        visible(o,[(first,440 if i==31 else end+2)]);shadow(o)
