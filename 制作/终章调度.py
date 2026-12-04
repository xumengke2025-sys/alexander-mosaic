"""Stage the final processions on a continuous lit floor, on the singer's original clock."""
from pathlib import Path
from math import sin, cos, pi, radians
import random
import numpy as np
import bpy
from mathutils import Vector, Quaternion, Matrix
from 共用 import ASSET, LIB
from 慢歌走位 import local_keys, curves_for, performance, tree
import 游戏骨架 as rigs

def animate(owner,path,marks):
    local_keys(owner,path,marks,1,1596)

def place(ob,marks):
    animate(ob,'location',[(f,(x,y,z)) for f,x,y,z in marks])

def meshes(root):
    return [o for o in [root,*root.children_recursive] if o.type=='MESH']

def periods(ob,spans):
    for path in ('hide_render','hide_viewport'):
        keys={1:True}
        for a,b in spans:keys[a]=False;keys[b+1]=True
        animate(ob,path,sorted(keys.items()))
        for fc in curves_for(ob):
            if fc.data_path==path:
                for p in fc.keyframe_points:p.interpolation='CONSTANT'

def target(light,marks):
    place(light,[(f,*pos) for f,pos,_ in marks])
    animate(light,'rotation_euler',[(f,(Vector(look)-Vector(pos)).to_track_quat('-Z','Y').to_euler())
                                   for f,pos,look in marks])

def object_at(s,name,data=None):
    ob=bpy.data.objects.new(name,data);s.collection.objects.link(ob);return ob

def empty(s,name):return object_at(s,name)

def native_mesh(s,name):
    file=ASSET/'终章舞台'/(name+'.npz')
    if not file.exists():file=LIB/(name+'.npz')
    d=np.load(file);m=bpy.data.meshes.new(name)
    m.from_pydata(d['v'].tolist(),[],d['t'].tolist());m.update()
    ob=object_at(s,name,m);ob['source']=name
    return ob

def cast(ob,key):
    for attr in ('camera','diffuse','glossy','transmission','volume_scatter'):
        setattr(ob,'visible_'+attr,False)
    ob.visible_shadow=True
    col=key.light_linking.blocker_collection
    if ob.name not in col.objects:col.objects.link(ob)

def arm(root):return next(o for o in root.children if o.type=='ARMATURE')

def add_clip(a,name,start,end,at0,at1,loop=False,blend=0):
    act,slot,duration=rigs.action(name)
    tr=a.animation_data_create().nla_tracks.new()
    st=tr.strips.new(name,start,act);st.action_slot_handle=slot.handle
    st.extrapolation='NOTHING';st.frame_end=end+1;st.use_animated_time=True
    st.use_animated_time_cyclic=loop;st.blend_in=blend
    for f,v in [(start,at0),(end,at1)]:
        st.strip_time=v;st.keyframe_insert(data_path='strip_time',frame=f)
    for k in st.fcurves.find('strip_time').keyframe_points:k.interpolation='LINEAR'
    return st

def lamp_curves(s):
    key=s.objects['主投影 · 行营火与霜天']
    # Low side light reaches both the lower moulding and the sand in one physical ray.
    marks=[(1,(-2.98,-6.90,.84),(-1.4,0,1.38)),(100,(-3.87,-6.90,1.27),(-.55,0,1.47)),
           (205,(-3.72,-6.90,1.31),(-.18,0,1.52)),(290,(-3.34,-6.85,1.22),(.28,0,1.59)),
           (385,(-1.10,-6.80,.64),(.05,0,1.80)),(700,(-1.10,-6.80,.64),(.05,0,1.80)),
           (795,(1.50,-6.60,.71),(-.42,0,1.65)),(851,(1.56,-6.58,.65),(-.4,0,1.65)),
           (946,(1.10,-6.48,.44),(.05,0,1.65)),(1044,(1.36,-6.65,.28),(.27,0,1.65)),
           (1145,(-.12,-6.76,.55),(.28,0,1.69)),(1320,(-.9,-6.8,.70),(.16,0,1.75))]
    target(key,marks)
    first=key.data.animation_data.action.layers[0].strips[0].channelbag(key.data.animation_data.action_slot).fcurves.find('energy').evaluate(1)
    animate(key.data,'energy',[(1,first),(80,1730),(165,1590),(237,1880),(319,1640),(425,1700),
                              (535,1890),(709,1770),(797,2090),(860,1910),(943,1820),
                              (1044,1650),(1110,1350),(1185,690),(1270,115),(1380,32),(1596,20)])
    energy=next(c for c in curves_for(key.data) if c.data_path=='energy')
    for mod in list(energy.modifiers):energy.modifiers.remove(mod)
    animate(key.data,'color',[(1,(1,.68,.32)),(149,(1,.68,.36)),(220,(1,.70,.41)),
                             (350,(1,.77,.49)),(445,(.85,.85,.77)),(530,(.52,.68,.85)),
                             (695,(.49,.65,.82)),(815,(1,.74,.46)),(955,(.67,.76,.84)),
                             (1060,(1,.76,.49)),(1210,(.68,.74,.80))])
    animate(key.data,'spot_size',[(1,radians(33)),(82,radians(56)),(220,radians(62)),
                                 (422,radians(66)),(740,radians(70)),(1080,radians(64))])
    animate(key.data,'shadow_soft_size',[(1,.11),(263,.095),(444,.13),(720,.11),(1596,.105)])
    foot=s.objects['柱间侧光 · 石板']
    animate(foot.data,'energy',[(1,104),(200,95),(455,89),(700,105),(840,135),(1090,110),(1390,105),(1596,35)])
    foot.data.use_shadow=True
    foot.data.size=2.05;foot.data.size_y=1.25
    # Leave the stone architecture in the beam. Every figure can cast across the frame lip.
    receivers=key.light_linking.receiver_collection
    for ob in bpy.data.collections['01 · 石室、沙地与底坯'].objects:
        if ob.type=='MESH' and ob.name not in receivers.objects:receivers.objects.link(ob)
    return key

def funeral_and_court(s,key,vets):
    # Use the original, measured hand-to-pole solve through the entire exit.
    s.frame_set(5);s.view_layers[0].update()
    dg=bpy.context.evaluated_depsgraph_get()
    funeral={o for h in vets for o in meshes(h) if not o.evaluated_get(dg).hide_render}
    bier=s.objects['王柩 · 六肩承重']
    # Move shoulder anchors, all six skeletons and the load together. Leave a
    # full pace of lit stone between the last bearer and the first courtier.
    animate(bier.parent,'delta_location',[(1,(-.36,0,0)),(82,(.03,0,0)),
            (172,(.77,0,0)),(239,(1.17,0,0)),(335,(1.17,0,0)),(600,(0,0,0))])
    for o in meshes(bier):periods(o,[(1,335)])
    # Roll the royal seat into the same pool of light, a few paces behind the bier.
    floatroot=empty(s,'拥立 · 仪车')
    place(floatroot,[(1,-7.5,-1.37,0),(92,-5.9,-1.37,0),(155,-3.75,-1.37,0),
                     (207,-1.75,-1.37,0),(242,-.80,-1.37,0),(264,-.60,-1.37,0),
                     (309,.82,-1.37,0),(367,3.55,-1.37,0),(403,5.58,-1.37,0)])
    throne=native_mesh(s,'phar_egy_throne_01');throne.parent=floatroot;cast(throne,key)
    throne.rotation_euler.z=radians(-98);throne.location=(0,0,.56);throne.scale=(.87,)*3
    cart=native_mesh(s,'chariot_cinematic');cart.parent=floatroot;cast(cart,key)
    cart.rotation_euler.z=radians(-90);cart.scale=(.51,.46,.56);cart.location=(-.18,0,0)
    for o in (cart,throne):periods(o,[(1,408)])
    heir=s.objects['继位者'];giver=s.objects['执冠人'];heir.parent=floatroot;giver.parent=floatroot
    hr=arm(heir);gr=arm(giver)
    hr.animation_data_clear();gr.animation_data_clear()
    # The native seated pelvis is 1.71 m above the mount origin. Set its seat
    # on the extracted chair and carry the head contact point in the same rig.
    heir.animation_data_clear();heir.location=(-.36,0,-.24);heir.rotation_euler.z=radians(76)
    heir.scale=(.89,)*3
    add_clip(hr,'horse_rider_stand',1,410,12,42)
    giver.animation_data_clear();giver.scale=(1.02,)*3
    giver.location=(.60,-.060,.455);giver.rotation_euler.z=radians(-81)
    add_clip(gr,'sws_stand',1,408,0,39,True)
    crown=next(o for o in s.objects if o.get('source')=='trecc_laurel_hd_01_pilos_v1')
    # Tip the wreath towards the auditorium on the lift, then seat it at the brow.
    animate(crown,'location',[(1,(.32,-.01,-.13)),(176,(.32,-.01,-.13)),
          (205,(.19,-.01,.34)),(217,(.08,-.01,.39)),(239,(0,-.01,0)),(408,(0,-.01,0))])
    def tilted(deg):
        return (Quaternion((1,0,0),radians(deg))@Quaternion((0,0,1),radians(82))).to_euler()
    animate(crown,'rotation_euler',[(1,tilted(31)),(211,tilted(59)),(222,tilted(59)),
                                   (239,tilted(0)),(408,tilted(0))])
    animate(crown,'scale',[(1,(1.63,1.60,1.56)),(217,(1.63,1.60,1.56)),
                           (239,(1.23,1.23,1.23)),(408,(1.23,1.23,1.23))])
    # Two sprays give the leaf ring a serrated outline even in the wide shot.
    verts=[];faces=[]
    for k in range(16):
        theta=2*pi*k/16
        root=Vector((.109*cos(theta),.113*sin(theta),.013))
        end=root+Vector((.048*cos(theta)-.025*sin(theta),.048*sin(theta)+.025*cos(theta),.054))
        mid=(root+end)*.5;side=Vector((-.016*sin(theta),.016*cos(theta),0))
        j=len(verts);verts.extend([root,mid+side,end,mid-side,mid+Vector((0,0,.009))])
        faces.extend([(j,j+1,j+4),(j+1,j+2,j+4),(j+2,j+3,j+4),(j+3,j,j+4)])
    m=bpy.data.meshes.new('桂叶 · 双枝花环');m.from_pydata(verts,[],faces);m.update()
    leaves=object_at(s,'桂冠 · 叶尖',m);leaves.parent=crown;cast(leaves,key)
    for root in (heir,giver):
        for o in meshes(root):periods(o,[(1,408)])
    # Reuse the production's analytic palm contact solver on the newly seated king.
    from 送葬舞台 import seat_palms
    # Find one planted position on the float from which both palms reach the
    # whole arc. Every sphere is a reachable wrist volume in stage metres.
    reach=[]
    for f in range(149,247,3):
        s.frame_set(f);s.view_layers[0].update()
        graph=bpy.context.evaluated_depsgraph_get();actor=gr.evaluated_get(graph)
        for side in ('left','right'):
            bones=actor.pose.bones
            wrist=bones['bn_'+side+'hand']
            shoulder=actor.matrix_world@bones['bn_'+side+'arm'].matrix.translation
            elbow=actor.matrix_world@bones['bn_'+side+'forearm'].matrix.translation
            fingers=[b.matrix.translation for b in bones if b.name.startswith(wrist.name) and b.name.endswith('1')]
            palm=actor.matrix_world@wrist.matrix.translation.lerp(sum(fingers,Vector())/len(fingers),.8)
            anchor=next(c.target for c in wrist.constraints if c.type=='IK')
            reach.append((np.array(anchor.evaluated_get(graph).matrix_world.translation-shoulder),
                          (elbow-shoulder).length+(palm-elbow).length-.015))
    offset=np.zeros(3)
    for _ in range(32):
        for centre,radius in reach:
            v=offset-centre;length=np.linalg.norm(v)
            if length>radius:offset=centre+v*(radius/length)
    giver.location+=Vector(offset)
    seat_palms([gr],142,253,1)
    for side in ('left','right'):
        hand=gr.pose.bones['bn_'+side+'hand']
        con=next(c for c in hand.constraints if c.type=='IK')
        con.mute=True
    # The leaders march with the throne. A separate, lower file answers the crown.
    for j in range(5):
        root=s.objects['观礼 · '+str(j+1)];rig=arm(root)
        is_civil=rig.data.name=='rome_man'
        root.parent=floatroot;root.animation_data_clear();rig.animation_data_clear()
        dx,dy,scale,yaw=[(-1.19,.44,.90,159),(1.13,-.79,.61,-148),
                         (1.96,-.65,.67,-151),(-1.91,.16,.94,170),(-2.66,.53,.93,155)][j]
        root.location=(dx,dy,0);root.rotation_euler.z=radians(yaw);root.scale=(scale,)*3
        animate(root,'rotation_euler',[(1,(0,0,radians(85))),(183,(0,0,radians(85))),
                  (212+j*2,(0,0,radians(yaw))),(268,(0,0,radians(yaw))),(302,(0,0,radians(86)))])
        stride='gen_walk' if is_civil else 'sws_walk_124_cm'
        if is_civil:salute='gen_stand_idle_5'
        else:salute='sps_celebrate_03' if j%2 else 'sws_stand_celebrate_002'
        add_clip(rig,stride,85,217,j*4,67+j*4,True)
        add_clip(rig,salute,202+j*2,289,3,49,False,12)
        add_clip(rig,stride,276,412,j*3,74+j*3,True,12)
        if is_civil:
            from 送葬舞台 import point,ik
            for side,sign in [('left',1),('right',-1)]:
                hand=point('欢呼 · '+root.name+side,root,(0,0,0))
                animate(hand,'location',[(201,(sign*.36,-.07,1.10)),(225+j,(sign*.50,-.12,1.81)),
                     (240+j,(sign*.43,-.10,1.66)),(253+j,(sign*.49,-.14,1.85)),
                     (278,(sign*.32,-.10,1.17))])
                ik(rig,side,hand,[(199,0),(215,1),(268,1),(282,0)])
        for o in meshes(root):periods(o,[(85,412)])
    return funeral


def fracture_node(g,threshold_attr):
    out=g.nodes.new('NodeGroupOutput');inp=g.nodes.new('NodeGroupInput')
    delete=g.nodes.new('GeometryNodeDeleteGeometry');delete.domain='FACE';delete.mode='ALL'
    attr=g.nodes.new('GeometryNodeInputNamedAttribute');attr.data_type='INT';attr.inputs['Name'].default_value=threshold_attr
    time=g.nodes.new('GeometryNodeInputSceneTime')
    compare=g.nodes.new('FunctionNodeCompare');compare.data_type='FLOAT';compare.operation='GREATER_EQUAL'
    g.links.new(time.outputs['Frame'],compare.inputs[0]);g.links.new(attr.outputs['Attribute'],compare.inputs[1])
    g.links.new(inp.outputs['Geometry'],delete.inputs['Geometry']);g.links.new(compare.outputs[0],delete.inputs['Selection'])
    g.links.new(delete.outputs['Geometry'],out.inputs['Geometry'])

def geo_gate(ob,values,name,build=False):
    m=ob.data;attr=m.attributes.new(name,'INT','FACE');attr.data.foreach_set('value',np.array(values,dtype='i'))
    g=bpy.data.node_groups.new(name,'GeometryNodeTree')
    for io in ('INPUT','OUTPUT'):g.interface.new_socket(name='Geometry',in_out=io,socket_type='NodeSocketGeometry')
    fracture_node(g,name)
    if build:next(n for n in g.nodes if n.bl_idname=='FunctionNodeCompare').operation='LESS_THAN'
    mod=ob.modifiers.new(name,'NODES');mod.node_group=g
    # Solidify the newly exposed fracture edges as the contiguous front retreats.
    ob.modifiers.move(len(ob.modifiers)-1,0)

def weather(s):
    shells=list(bpy.data.collections['02 · 六区石壳'].objects)
    chips=list(bpy.data.collections['03 · 剥落与扬尘'].objects)
    for shell in shells:
        if shell.get('first')!=1:periods(shell,[]);continue
        z=shell['zone'];birth=(293,480,758,795,840,1050)[z-1];span=(60,78,43,42,39,183)[z-1]
        s.frame_set(1);s.view_layers[0].update()
        mat=shell.matrix_world.copy()
        centers=np.array([mat@p.center for p in shell.data.polygons])
        # An irregular front crawls over the island: no translucent blending of photos.
        def field(x,h):
            if z==6:return x+.17*np.sin(h*6.8)+.08*np.cos(h*16)
            return (-.82*h+(.54 if z%2 else -.56)*x+.12*np.sin(h*10+x*5)+.05*np.cos(x*26-h*16))
        heights=field(centers[:,0],centers[:,2]);lo,hi=heights.min(),heights.max()
        def when(x,h):
            return birth+np.rint(np.clip((field(x,h)-lo)/(hi-lo),0,1)*span).astype('i')
        geo_gate(shell,when(centers[:,0],centers[:,2]),'剥落前沿 '+str(z))
        periods(shell,[(1,birth+span-1)])
        animate(shell,'location',[(1,mat.translation.copy()),(birth+span,mat.translation.copy())])
        animate(shell,'rotation_euler',[(1,(0,0,0)),(birth+span,(0,0,0))])
        shell['释放起帧']=birth;shell['释放末帧']=birth+span
        for o in chips:
            if o.get('zone')!=z or 'birth' not in o:continue
            f=o['birth'];cs=curves_for(o);x=cs.find('location',index=0).evaluate(f);h=cs.find('location',index=2).evaluate(f)
            start=int(when(x,h));shift=start-f
            for fc in cs:
                for k in fc.keyframe_points:
                    if f-1<=k.co.x<=o['land']+1:
                        k.co.x+=shift;k.handle_left.x+=shift;k.handle_right.x+=shift
                fc.update()
            o['birth']=start;o['land']+=shift
            periods(o,[(start,1596)])
    return shells

def masked_lamp(s,key,name,casters,position,look,power):
    lamp=object_at(s,name,key.data.copy());lamp.data.animation_data_clear()
    lamp.location=position;lamp.rotation_euler=(Vector(look)-Vector(position)).to_track_quat('-Z','Y').to_euler()
    lamp.data.spot_size=radians(60);lamp.data.spot_blend=.88;lamp.data.shadow_soft_size=.026
    lamp.data.color=(.88,.82,.67);animate(lamp.data,'energy',power)
    lamp.light_linking.receiver_collection=key.light_linking.receiver_collection
    blockers=bpy.data.collections.new(name+' · 遮光物')
    for ob in casters:blockers.objects.link(ob)
    lamp.light_linking.blocker_collection=blockers
    return lamp

def memorial(s,key):
    from 实物遮光 import cut_profile,steps
    from 铜像积雪 import build as build_snowbanks
    figure=s.objects['纪念像 · 完整体'];figure.animation_data_clear()
    for mod in list(figure.modifiers):figure.modifiers.remove(mod)
    mask,pitch,built=cut_profile(figure)
    x,y,base=-1.52,-2.15,.60
    figure.location=(x,y,base);figure.rotation_euler=(0,0,0);figure.scale=(1,1,1)
    geo_gate(figure,built,'逐层立像',True)
    periods(figure,[(305,1596)])
    for o in figure.children:periods(o,[])
    solids=[figure]
    for o in s.objects:
        if o.name.startswith(('纪念像 · 基座','骑像基座 · ')):
            o.location.x=x;o.location.y=y
            cap=o.name.startswith('骑像基座')
            o.dimensions=(2.31 if cap else 2.18,.85 if cap else .75,.075 if cap else base)
            o.location.z=(.043 if '足线' in o.name else base-.034) if cap else base/2
            solids.append(o)
    crew=s.objects['立像 · 扶正工役']
    place(crew,[(288,-4.6,-1.16,0),(346,-1.62,-1.16,0),(385,-1.54,-1.16,0),
                (424,-1.83,-1.16,0),(470,-4.70,-1.09,0)])
    for o in meshes(crew):periods(o,[(288,471)])
    # Each scaffold comes from a separate real construction bay. The side towers
    # draw apart as the last courses settle; the horse and pedestal stay registered.
    for i in range(2):
        name='scaffolding_'+str(i+1)+'_piece01_destruct01'
        ob=native_mesh(s,name);cast(ob,key);m=ob.data
        vv=np.array([p.co for p in m.vertices]);bounds=vv.min(0);dims=np.ptp(vv,axis=0)
        # Turn the narrow face towards the audience and retain the crossed bracing.
        for p in m.vertices:
            xx,yy,zz=p.co
            p.co=((yy-bounds[1]-dims[1]/2)/dims[1]*1.53,
                  (xx-bounds[0]-dims[0]/2)/dims[0]*.55,(zz-bounds[2])/dims[2]*2.72)
        side=1 if i else -1;t=i*8
        ob.location=(x+side*.99,y-.10,0)
        # Allocate one cue to each joined timber so a diagonal remains rigid
        # while the upper walkways and then the uprights are struck.
        parent=list(range(len(m.vertices)))
        def root_index(k):
            while parent[k]!=k:
                parent[k]=parent[parent[k]];k=parent[k]
            return k
        by_position={}
        for p in m.vertices:
            k=tuple(round(v,4) for v in p.co)
            previous=by_position.setdefault(k,p.index)
            parent[root_index(p.index)]=root_index(previous)
        for edge in m.edges:
            a,b=edge.vertices;parent[root_index(a)]=root_index(b)
        pieces={}
        for p in m.polygons:
            group=root_index(p.vertices[0]);pieces.setdefault(group,[]).append(p.index)
        born=np.empty(len(m.polygons),'i');gone=np.empty_like(born)
        for group,ids in pieces.items():
            z=float(np.mean([m.polygons[k].center.z for k in ids]))/2.72
            born[ids]=round(287+t+36*z+group%7)
            gone[ids]=round(406+t+38*(1-z)+group%8)
        geo_gate(ob,born,'架设梁木 '+str(i),True)
        geo_gate(ob,gone,'撤下梁木 '+str(i))
        periods(ob,[(275+t,462+t)]);solids.append(ob)
    pos=(-4.80,-7.05,1.65);look=(-.12,-.1,1.48)
    power=[(1,0),(284,0),(330,1240),(396,3050),(555,3450),(688,3320),(752,1020),
           (794,0),(963,0),(1031,560),(1080,480),(1148,0),(1596,0)]
    mem=masked_lamp(s,key,'王像 · 檐下反射',solids,pos,look,power)
    cast(figure,mem)
    target(mem,[(1,pos,look),(370,pos,look),(446,(-4.99,-7.14,1.86),look),
                (1596,(-4.99,-7.14,1.86),look)])
    mem.data.shadow_soft_size=.042;mem.data.spot_size=radians(58);mem.data.spot_blend=.72
    animate(mem.data,'color',[(300,(1,.78,.50)),(427,(1,.84,.65)),(535,(.73,.81,.95)),
                              (705,(.72,.80,.91)),(1030,(.85,.74,.56))])
    for ob in bpy.data.collections['01 · 石室、沙地与底坯'].objects:
        if ob.type=='MESH' and ob.name not in mem.light_linking.blocker_collection.objects:
            mem.light_linking.blocker_collection.objects.link(ob)
    build_snowbanks(s,figure,mask,pitch,mem)
    steps(s,mem,key,s.objects['柱间侧光 · 石板'])
    # Separate spot for the monument so its returning image can enter the kneeling
    # scene without sliding a single hoof. The stone continues to receive light.
    for o in solids:
        shared=key.light_linking.blocker_collection
        if o.name in shared.objects:shared.objects.unlink(o)
    animate(key.data,'energy',[(1,1551),(82,1810),(163,1730),(238,1880),(289,1720),
                              (336,775),(401,70),(550,72),(690,80),(748,1150),(795,2060),
                              (860,1910),(940,1800),(1030,1330),(1110,1300),(1185,695),(1270,115),(1596,20)])
    return figure,solids,mem

def snowfall(s,key,figure,mem):
    # Snow exists at two physical depths. Broader close flakes cross individual
    # joints in the floor and frame, with smaller flakes behind them at the wall.
    mat=bpy.data.materials.new('鹅毛雪 · 冷霜');mat.use_nodes=True
    bs=mat.node_tree.nodes.get('Principled BSDF');bs.inputs['Base Color'].default_value=(.68,.75,.80,1)
    bs.inputs['Roughness'].default_value=.91
    bs.inputs['Emission Color'].default_value=(.55,.65,.79,1);bs.inputs['Emission Strength'].default_value=.55
    parts=[]
    for j in range(4):
        rng=random.Random(1291+j);mesh=bpy.data.meshes.new('团雪 '+str(j));vs=[(0,-.10,0)]
        phase=rng.random()*pi;stretch=rng.uniform(.73,1.14)
        for k in range(14):
            a=2*pi*k/14;r=.62+.095*sin(3*a+phase)+rng.uniform(-.055,.055)
            vs.append((r*cos(a)*stretch,rng.uniform(-.09,.09),r*sin(a)))
        mesh.from_pydata(vs,[],[(0,k+1,(k+1)%14+1) for k in range(14)]);mesh.materials.append(mat);parts.append(mesh)
    rng=random.Random(475)
    for i in range(470):
        fore=i%4==0
        first=round(rng.triangular(438,716,552));span=rng.randint(63,114)
        ob=object_at(s,'近雪' if fore else '檐前远雪',parts[i%4]);ob.visible_shadow=False
        y=rng.uniform(-6.8,-3.15) if fore else rng.uniform(-1.41,-.18)
        x=rng.uniform(-4.65,3.85);z=rng.uniform(4.0,4.90);sz=rng.uniform(.039,.066) if fore else rng.uniform(.014,.031)
        ob.scale=(sz,)*3;q=rng.random()*pi*2
        for j in range(9):
            t=j/8;f=first+round(t*span)
            ob.location=(x+.75*t+.11*sin(t*4+q),y+.12*sin(q+t*1.9),z*(1-t)-.04*t)
            ob.keyframe_insert(data_path='location',frame=f)
            ob.rotation_euler=(.31*sin(q+t*4),q+t*1.8,.32*sin(t*6+q))
            ob.keyframe_insert(data_path='rotation_euler',frame=f)
        periods(ob,[(first,first+span)])

def directional_lock(s,prop,marks):
    for con in list(prop.constraints):
        if con.type in ('DAMPED_TRACK','COPY_ROTATION'):prop.constraints.remove(con)
    guide=empty(s,'器械轴线 · '+prop.name);guide.rotation_mode='QUATERNION'
    points=[];prev=None
    for f,rot in marks:
        q=rot.copy()
        if prev is not None:q.make_compatible(prev)
        points.append((f,q));prev=q
    animate(guide,'rotation_quaternion',points)
    con=prop.constraints.new('COPY_ROTATION');con.target=guide
    con.owner_space='WORLD';con.target_space='WORLD'
    return guide

def ranks(s,key,army,funeral):
    s.frame_set(790);s.view_layers[0].update();dg=bpy.context.evaluated_depsgraph_get()
    dressed={o for h in army for o in meshes(h) if not o.evaluated_get(dg).hide_render}
    for h in army:
        j=h['方阵列'];row=h['方阵排'];side=h['阵侧']
        a=arm(h)
        # Transfer the existing elephant reaction, including feet, root recoil and contact.
        performance(tree([h]),[802,818,834,889],[758,788,806,862],(758,862))
        for tr in list(a.animation_data.nla_tracks):
            st=tr.strips[0]
            if 410<=st.frame_start<802:a.animation_data.nla_tracks.remove(tr)
        line=1 if row<3 else 2 if row<5 else 3
        ready='sps_stand_to_pike_ready' if line==1 else 'sps_stand_to_pike_ready_line'+str(line)
        start=740+min(6,row)+j%3
        lowering=add_clip(a,ready,start,823,0,rigs.action(ready)[2],False)
        lowering.blend_out=16
        # The glow catches first spear tips on the first sung luan. Rear files
        # advance at their own spacing. Both flanks have already travelled in the wings.
        if h.parent and not h.parent.name.startswith('转场 · 王柩'):
            place(h.parent,[(1,0,0,0),(1596,0,0,0)])
        lx=side*(1.52+.29*row+.046*(j%3))
        ly=-.80-.18*j-.025*row
        channels=curves_for(h)
        dest=Vector([channels.find('location',index=i).evaluate(816) for i in range(3)])
        off=Vector([channels.find('delta_location',index=i).evaluate(816) for i in range(3)])
        settled=Vector((lx,ly,0)).lerp(dest,.42)
        local_keys(h,'location',[(730,(lx+side*2.7,ly,0)),(749,(lx+side*1.88,ly,0)),
                   (773,(lx+side*.64,ly,0)),(795,settled),(816,dest)],691,816)
        local_keys(h,'delta_location',[(691,(0,0,0)),(782,(0,0,0)),(816,off)],691,816)
        if side>0:
            last=h.location.copy()
            for fc in curves_for(h):
                if fc.data_path=='location':
                    last[fc.array_index]=fc.evaluate(889)
        # Do not drop a standing body inside the image at the end of the cue.
        # Carry the retreat into the wing before removing its meshes.
        exitgroup=empty(s,'退阵 · '+h.name);exitgroup.parent=h.parent;h.parent=exitgroup
        place(exitgroup,[(1,0,0,0),(843,0,0,0),(883,side*1.10,0,0),(934,side*6.4,0,0)])
        for o in meshes(h):
            readable_file=row in (0,2,4) and j in (0,2,4,5)
            spans=([(1,335)] if o in funeral else [])+([(750,935)] if o in dressed and readable_file else [])
            periods(o,spans)
        pike=next(o for o in meshes(h) if o.get('source')=='hellenic_longpike_01')
        pike.scale.x*=.80
        d=2*row+j%3
        def orientation(ang):
            ang=radians(ang)
            return Vector((-side*cos(ang),.038*(j-2.5),sin(ang))).to_track_quat('X','Z')
        directional_lock(s,pike,[(734,orientation(81-row)),(749+d,orientation(78-row)),
                                  (783+d,orientation(45+row)),(817+d,orientation(9+row*2)),
                                  (824+d,orientation(11+row*2)),(851+d,orientation(36+row*3)),
                                  (902,orientation(64+row))])
    elephant=s.objects['叙利亚战象']
    performance(tree([elephant]),[747,782,802,818,834,867,925],[692,746,775,788,806,839,917],(692,917))
    for o in meshes(elephant):periods(o,[(747,925)])
    # Keep true contact and anticipation in the silhouettes, dispensing with camera jitter.
    for path in ('delta_location','delta_rotation_euler'):
        animate(s.camera,path,[(1,(0,0,0)),(1596,(0,0,0))])

def cavalry(s,key):
    horses=sorted((o for o in s.objects if o.type=='EMPTY' and o.name.startswith('战马与伙伴骑兵')),key=lambda o:o.name)
    h=horses[-1];r=next(o for o in h.children if o.type=='ARMATURE' and o.data.name=='rome_man_game')
    hit=929
    s.frame_set(hit);s.view_layers[0].update()
    graph=bpy.context.evaluated_depsgraph_get();world=r.evaluated_get(graph).matrix_world.copy()
    # A separate travelling root arrests the fallen rider while the unhurt horse continues.
    rigroot=empty(s,'坠骑 · 离鞍轨迹');rigroot.matrix_world=world;r.parent=rigroot
    r.matrix_parent_inverse.identity();r.location=(0,0,0);r.rotation_euler=(0,0,0);r.scale=(1,1,1)
    marks=[]
    for f in range(850,hit+1):
        s.frame_set(f);s.view_layers[0].update()
        marks.append((f,tuple(h.evaluated_get(graph).matrix_world.translation)))
    start=Vector(marks[-1][1]);locs=marks+[(hit+12,tuple(start+Vector((.48,-.04,.02)))),
                         (hit+27,tuple(start+Vector((.79,-.12,.03)))),
                         (hit+76,tuple(start+Vector((.83,-.14,.03))))]
    animate(rigroot,'location',locs)
    duration=rigs.action('horse_rider_gallop_death_03')[2]
    death=add_clip(r,'horse_rider_gallop_death_03',hit,hit+73,0,duration,False,6)
    death.extrapolation='HOLD_FORWARD'
    # Keep the game's vertical fall, compress its in-plane travelled distance to
    # the stage. Drawn from the actual deformed pelvis, measured before applying offsets.
    hips=[];ground=[]
    body=next(o for o in meshes(r) if o.get('source')=='roman_skin1_shape1')
    for f in range(hit,hit+78):
        s.frame_set(f);s.view_layers[0].update();rr=r.evaluated_get(graph)
        hips.append(rr.matrix_world@rr.pose.bones['bn_spine'].matrix.translation)
        ev=body.evaluated_get(graph);vs=np.empty(len(ev.data.vertices)*3,'f')
        ev.data.vertices.foreach_get('co',vs);m=np.array(ev.matrix_world)
        ground.append(float(np.min(vs.reshape(-1,3)@m[2,:3]+m[2,3])))
    for j,v in enumerate(hips):
        t=min(1,j/24);smooth=t*t*(3-2*t)
        desired=hips[0].lerp(hips[0]+Vector((.92,-.17,0)),smooth)
        rigroot.delta_location=(desired.x-v.x,desired.y-v.y,max(0,.004-ground[j]) if j<28 else .004-ground[j])
        rigroot.keyframe_insert(data_path='delta_location',frame=hit+j)
    rigroot.delta_location=(0,0,0);rigroot.keyframe_insert(data_path='delta_location',frame=hit-1)
    for o in meshes(r):periods(o,[(853,1596)])
    # Follow three distinct marks on the falling rider's torso, so the points
    # stay in the moving silhouette after the horse runs out underneath him.
    for j in range(3):
        spear=native_mesh(s,'roman_pilum_heavy');cast(spear,key);verts=spear.data.vertices
        tip=max(v.co.x for v in verts)
        for v in verts:v.co.x-=tip
        f=hit+j*2
        d=Vector((1,.10*(j-1),-.16-.13*j)).normalized()
        spear.scale=(.62,)*3
        poses=[];rotations=[]
        for tick in range(f,hit+80):
            s.frame_set(tick);s.view_layers[0].update();ev=r.evaluated_get(graph)
            shoulder=ev.matrix_world@ev.pose.bones['bn_spine1'].matrix
            tip_at=shoulder@Vector((.035*(j-1),.02,.045*j))
            if tick==f:
                initial=shoulder.to_quaternion()
                poses.append((f-13,tuple(tip_at-d*5.6)))
                rotations.append((f-13,d.to_track_quat('X','Z')))
            axis=shoulder.to_quaternion()@initial.inverted()@d
            axis.z=min(axis.z,(tip_at.z-.04)/1.55)
            q=axis.normalized().to_track_quat('X','Z');q.make_compatible(rotations[-1][1])
            poses.append((tick,tuple(tip_at)));rotations.append((tick,q))
        spear.rotation_mode='QUATERNION';animate(spear,'location',poses)
        animate(spear,'rotation_quaternion',rotations);periods(spear,[(f-13,1596)])
    return r

def legion(s,key):
    lamp=s.objects['罗马日光 · 铁鹰投影']
    roman=sorted((o for o in s.objects if 'settled' in o),key=lambda o:o.name)
    mask=bpy.data.collections.new('罗马西斜光 · 旗与步兵')
    for base in bpy.data.collections['01 · 石室、沙地与底坯'].objects:
        if base.type=='MESH':
            mask.objects.link(base)
            receivers=lamp.light_linking.receiver_collection
            if base.name not in receivers.objects:receivers.objects.link(base)
    lamp.light_linking.blocker_collection=mask
    lamp.data.size=.16;lamp.data.spread=radians(150)
    pos=Vector((-.9,-6.76,.65))
    target(lamp,[(1,pos,(0,0,1.75)),(1596,pos,(0,0,1.75))])
    animate(lamp.data,'energy',[(1,0),(1090,0),(1135,95),(1182,250),(1245,395),
                              (1315,500),(1380,560),(1515,455),(1550,345),(1596,60)])
    # The front and back ranks stay on distinct depth lanes. Every wrist carries
    # its own weapon, but the pilum retains its weight and angle in world space.
    for index,h in enumerate(roman):
        row=int(h['row']);j=index%4;a=arm(h);end=h['settled']
        xwall=(-2.72,-1.18,.45,2.12)[j]+.65*row
        bearer=any('旗手' in o for o in meshes(h))
        if bearer:xwall=-.68
        y=-3.00+.86*row+.08*sin(j*1.8)
        x=pos.x+(xwall-pos.x)*(y-pos.y)/(-pos.y)
        first_y=-.12-.20*row
        initial_x=x*.64+.10*row
        s.frame_set(end+40);s.view_layers[0].update()
        size=h.scale.x
        # The upper chest carries the shields. Sample an actual settled game
        # pose in rig space, then let the pelvis and legs do the marching.
        ev=a.evaluated_get(bpy.context.evaluated_depsgraph_get())
        chest=ev.pose.bones['bn_spine1']
        stable={b.name:b.matrix.copy() for b in [chest,*chest.children_recursive]
                if not ('neck' in b.name or 'head' in b.name or 'finger' in b.name)}
        for name,mat in stable.items():
            if 'hand' in name and name[-1].isdigit():continue
            fixed=empty(s,'持械定姿 · '+name);fixed.parent=a;fixed.matrix_basis=mat
            con=a.pose.bones[name].constraints.new('COPY_TRANSFORMS')
            con.target=fixed;con.owner_space='WORLD';con.target_space='WORLD'
        animate(h,'scale',[(1,(size*.57,)*3),(1138,(size*.57,)*3),
                          (1240,(size*.75,)*3),(end,(size,)*3),(1596,(size,)*3)])
        yaw=radians((j-1.5)*5+row*4)
        animate(h,'rotation_euler',[(1,(0,0,yaw)),(1596,(0,0,yaw))])
        place(h,[(1100,initial_x,first_y,0),(1184,initial_x-.06,first_y-.16,0),
                 (1270,(initial_x+x)/2,(first_y+y)/2,0),(end,x,y,0),(1596,x,y,0)])
        for o in meshes(h):
            if o.name in key.light_linking.blocker_collection.objects:key.light_linking.blocker_collection.objects.unlink(o)
            if o.name not in mask.objects:mask.objects.link(o)
            periods(o,[(1090,1596)])
            source=o.get('source','')
            if source in ('roman_pilum_heavy','roman_standard_eagle_01_lod1','roman_gladius'):
                vec=Vector((-.16-.04*(j%3),.025*(row-j),1))
                if source=='roman_gladius':vec=Vector((.26,-.12,-1))
                rot=vec.to_track_quat('X','Z')
                directional_lock(s,o,[(1,rot),(1596,rot)])
            if source=='roman_early_scutum':
                rot=Quaternion((0,0,1),radians(166+row*8+j*3))@Quaternion((1,0,0),radians(j*2-5))
                directional_lock(s,o,[(1,rot),(1596,rot)])
    return roman

def stage_depth(s,key):
    cam=s.camera
    start=(1.03,-17.68,3.82);look=(0,0,1.69)
    # The scaffold clears as the audience comes a little closer. Hold the
    # lens and sightline before the first shelf catches snow.
    winter=(.13,-15.14,3.88);winter_look=(-.045,-.08,1.91)
    target(cam,[(1,start,look),(278,start,look),(385,(.34,-17.0,3.98),(-.04,-.08,1.69)),
                (452,winter,winter_look),(687,winter,winter_look),
                (788,(.05,-17.76,3.84),look),
                (1250,(.57,-17.69,3.82),look),(1596,(.58,-17.61,3.81),look)])
    drv=cam.data.animation_data.drivers.find('dof.focus_distance')
    if drv:drv.driver.expression='sqrt(x*x+y*y+(z-1.69)*(z-1.69))-0.035'
    # The eight nearest files clear a corridor. A second coaxial pool picks out
    # the elephant in that corridor so the tusk and trunk survive the overlap.
    elephant=s.objects['叙利亚战象']
    extra=object_at(s,'象阵 · 通道反射',key.data.copy());extra.data.animation_data_clear()
    constraint=extra.constraints.new('COPY_TRANSFORMS');constraint.target=key
    extras=bpy.data.collections.new('象阵 · 通道遮挡')
    for o in [*meshes(elephant),*bpy.data.collections['01 · 石室、沙地与底坯'].objects]:
        if o.type=='MESH' and o.name not in extras.objects:extras.objects.link(o)
    extra.light_linking.blocker_collection=extras;extra.light_linking.receiver_collection=key.light_linking.receiver_collection
    extra.data.color=(1,.76,.49);extra.data.spot_size=radians(69);extra.data.shadow_soft_size=.038
    weights=[(1,0),(778,0),(801,.19),(817,.54),(840,.61),(861,.42),(893,0),(1596,0)]
    energy=next(fc for fc in curves_for(key.data) if fc.data_path=='energy')
    xs,ys=zip(*weights);original={f:energy.evaluate(f) for f in range(778,895,2)}
    points=[(f,v*np.interp(f,xs,ys)) for f,v in original.items()]
    animate(extra.data,'energy',[(1,0),*points,(1596,0)])
    local_keys(key.data,'energy',[(f,v*(1-np.interp(f,xs,ys))) for f,v in original.items()],778,894)

def direct(s,army,vets):
    key=lamp_curves(s)
    funeral=funeral_and_court(s,key,vets)
    weather(s)
    figure,parts,mem=memorial(s,key);snowfall(s,key,figure,mem)
    ranks(s,key,army,funeral);cavalry(s,key);legion(s,key)
    stage_depth(s,key)
    pilgrim=s.objects['异乡 · 跪伏']
    place(pilgrim.parent,[(1,-5.50,0,0),(936,-5.50,0,0),(979,-3.72,0,0),
                         (1010,-2.0,0,0),(1030,-1.52,0,0),(1596,-1.52,0,0)])
    rig=arm(pilgrim)
    add_clip(rig,'sws_fatigued_walk_03',928,976,1,23,True,3).blend_out=10
    kneel=next(st for tr in rig.animation_data.nla_tracks for st in tr.strips
               if st.action.get('source_clip')=='sps_kneel_ready')
    kneel.extrapolation='HOLD_FORWARD'
    for o in meshes(pilgrim):periods(o,[(928,1596)])
    for o in s.objects:
        if o.name.startswith('游行 · 玫瑰花瓣') and o.type=='MESH':o.visible_camera=True
    s['导演终版']='送葬沿行·王座·立像风雪·乱阵·坠骑·罗马逼近'
    s.frame_set(1);s.view_layers[0].update()
