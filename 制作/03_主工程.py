from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from 共用 import *
import bpy, math, random
import numpy as np
from PIL import Image, ImageFilter
from mathutils import Vector, Matrix
from math import sin, cos, pi, radians

rng = random.Random(840)
bpy.ops.wm.read_factory_settings(use_empty=True)
configure()
scene = bpy.context.scene
scene.name = '壁画与铁影'
scene.world = bpy.data.worlds.new('厅堂环境')
scene.world.use_nodes = True
scene.world.node_tree.nodes['Background'].inputs[0].default_value = (.26,.22,.18,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value = .22

def group(name):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c

stage = group('01 · 石室、沙地与底坯')
shells = group('02 · 六区石壳')
debris = group('03 · 剥落与扬尘')
army = group('04 · 画外军阵投影')
props = group('05 · 流矢、断矛、金鹰')
lights = group('06 · 摄影与布光')

def object_in(name, data, collection):
    ob = bpy.data.objects.new(name, data)
    collection.objects.link(ob)
    return ob

def mesh(name, verts, faces, collection, uv=None):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    if uv is not None:
        ids = np.empty(len(data.loops),dtype='i')
        data.loops.foreach_get('vertex_index', ids)
        layer = data.uv_layers.new(name='原画 UV')
        layer.data.foreach_set('uv', np.ascontiguousarray(np.asarray(uv,dtype='f')[ids]).ravel())
    return object_in(name,data,collection)

def mat(name,color,rough=.65,metal=0):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*color,1)
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Metallic'].default_value=metal
    return m,bs

def node(m, kind):
    return m.node_tree.nodes.new(kind)

def wire(m,a,b):
    m.node_tree.links.new(a,b)

def tex(m,path,scalar=False):
    t=node(m,'ShaderNodeTexImage')
    t.image=bpy.data.images.load(str(path),check_existing=True)
    if scalar:t.image.colorspace_settings.name='Non-Color'
    return t

def remap(m,socket,lo,hi):
    n=node(m,'ShaderNodeMapRange')
    wire(m,socket,n.inputs['Value'])
    n.inputs['To Min'].default_value=lo
    n.inputs['To Max'].default_value=hi
    return n.outputs[0]

def fresco(name,path,base=False):
    m,b=mat(name,(.5,.3,.17),.49)
    image=tex(m,path).outputs['Color']
    luminance=node(m,'ShaderNodeRGBToBW')
    wire(m,image,luminance.inputs['Color'])
    rough=remap(m,luminance.outputs[0],.78,.38)
    bump=node(m,'ShaderNodeBump')
    bump.inputs['Strength'].default_value=.22
    bump.inputs['Distance'].default_value=.00115
    wire(m,tex(m,MEDIA/'石粒.png',True).outputs[0],bump.inputs['Height'])
    normal=bump.outputs['Normal']
    color=image
    if base:
        mask=tex(m,LACUNA,True).outputs['Color']
        # Use wall metres for the ancient brick bond and warp its worn joints.
        uv=node(m,'ShaderNodeTexCoord').outputs['UV']
        metric=node(m,'ShaderNodeVectorMath');metric.operation='MULTIPLY'
        wire(m,uv,metric.inputs[0]);metric.inputs[1].default_value=(6,3.73,1)
        warp=node(m,'ShaderNodeTexNoise');wire(m,metric.outputs[0],warp.inputs[0])
        warp.inputs['Scale'].default_value=4.2
        offset=node(m,'ShaderNodeVectorMath');offset.operation='SCALE'
        wire(m,warp.outputs['Color'],offset.inputs[0]);offset.inputs['Scale'].default_value=.048
        coord=node(m,'ShaderNodeVectorMath');coord.operation='ADD'
        wire(m,metric.outputs[0],coord.inputs[0]);wire(m,offset.outputs[0],coord.inputs[1])
        brick=node(m,'ShaderNodeTexBrick');wire(m,coord.outputs[0],brick.inputs['Vector'])
        for field,value in [('Scale',1.),('Brick Width',.31),('Row Height',.064),
                            ('Mortar Size',.006),('Mortar Smooth',.86),
                            ('Color1',(.100,.054,.032,1)),('Color2',(.17,.095,.052,1)),
                            ('Mortar',(.047,.036,.027,1))]:
            brick.inputs[field].default_value=value
        grit=node(m,'ShaderNodeTexNoise');wire(m,metric.outputs[0],grit.inputs[0])
        grit.inputs['Scale'].default_value=85;grit.inputs['Detail'].default_value=4
        pigment=node(m,'ShaderNodeMixRGB');pigment.blend_type='MULTIPLY'
        pigment.inputs[0].default_value=.40
        wire(m,brick.outputs['Color'],pigment.inputs[1]);wire(m,grit.outputs[0],pigment.inputs[2])
        # Preserve the photograph of lime plaster across most lacunae. Only
        # weathered pockets expose masonry. Break the mortar relief there as well.
        pockets=node(m,'ShaderNodeTexNoise');pockets.inputs['Scale'].default_value=2.3
        pockets.inputs['Detail'].default_value=5.;pockets.inputs['Roughness'].default_value=.73
        wire(m,coord.outputs[0],pockets.inputs['Vector'])
        wear=remap(m,pockets.outputs['Fac'],.025,.79)
        wear.node.inputs['From Min'].default_value=.49;wear.node.inputs['From Max'].default_value=.67
        wear.node.interpolation_type='SMOOTHERSTEP'
        lime=node(m,'ShaderNodeMixRGB');lime.blend_type='MULTIPLY';lime.inputs[0].default_value=.66
        wire(m,image,lime.inputs[1]);lime.inputs[2].default_value=(.60,.57,.51,1)
        surface=node(m,'ShaderNodeMixRGB');wire(m,wear,surface.inputs[0])
        wire(m,lime.outputs[0],surface.inputs[1]);wire(m,pigment.outputs[0],surface.inputs[2])
        facing=node(m,'ShaderNodeVectorMath');facing.operation='DOT_PRODUCT'
        wire(m,node(m,'ShaderNodeNewGeometry').outputs['True Normal'],facing.inputs[0])
        facing.inputs[1].default_value=(0,-1,0)
        lip=remap(m,facing.outputs['Value'],.55,0.)
        lip.node.inputs['From Min'].default_value=.30;lip.node.inputs['From Max'].default_value=.97
        fracture=node(m,'ShaderNodeMixRGB');wire(m,lip,fracture.inputs[0])
        wire(m,surface.outputs[0],fracture.inputs[1]);fracture.inputs[2].default_value=(.46,.35,.22,1)
        exposed=node(m,'ShaderNodeMixRGB')
        wire(m,mask,exposed.inputs[0]);wire(m,image,exposed.inputs[1])
        wire(m,fracture.outputs[0],exposed.inputs[2]);color=exposed.outputs[0]
        roughmix=node(m,'ShaderNodeMixRGB');wire(m,mask,roughmix.inputs[0])
        wire(m,rough,roughmix.inputs[1]);roughmix.inputs[2].default_value=(.92,.92,.92,1)
        rough=roughmix.outputs[0];wire(m,remap(m,mask,.42,.12),b.inputs['Specular IOR Level'])
        joints=node(m,'ShaderNodeMath');joints.operation='MULTIPLY_ADD'
        seams=node(m,'ShaderNodeMath');seams.operation='MULTIPLY'
        wire(m,brick.outputs['Fac'],seams.inputs[0]);wire(m,wear,seams.inputs[1])
        wire(m,seams.outputs[0],joints.inputs[0]);joints.inputs[1].default_value=-.75
        wire(m,grit.outputs[0],joints.inputs[2])
        relief=node(m,'ShaderNodeBump');relief.inputs['Strength'].default_value=.45
        relief.inputs['Distance'].default_value=.015;wire(m,joints.outputs[0],relief.inputs['Height'])
        normals=node(m,'ShaderNodeMixRGB');wire(m,mask,normals.inputs[0])
        wire(m,normal,normals.inputs[1]);wire(m,relief.outputs[0],normals.inputs[2])
        normal=normals.outputs[0]
    wire(m,color,b.inputs['Base Color']);wire(m,rough,b.inputs['Roughness'])
    wire(m,normal,b.inputs['Normal'])
    return m

paint=fresco('复原彩石 · 细釉',COMPLETE)
antique=fresco('庞贝原画 · 彩石与哑光灰浆',ART,True)

def mineral(name,low,high,scale,depth):
    m,b=mat(name,low,.88)
    co=node(m,'ShaderNodeTexCoord').outputs['Object']
    noise=node(m,'ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=scale
    noise.inputs['Detail'].default_value=5
    wire(m,co,noise.inputs[0])
    ramp=node(m,'ShaderNodeValToRGB')
    for e,v,c in zip(ramp.color_ramp.elements,(.21,.79),(low,high)):
        e.position=v;e.color=(*c,1)
    wire(m,noise.outputs[0],ramp.inputs[0])
    wire(m,ramp.outputs[0],b.inputs[0])
    grain=node(m,'ShaderNodeTexNoise')
    grain.inputs['Scale'].default_value=185
    wire(m,co,grain.inputs[0])
    bump=node(m,'ShaderNodeBump')
    bump.inputs['Distance'].default_value=depth
    bump.inputs['Strength'].default_value=.35
    wire(m,grain.outputs[0],bump.inputs['Height'])
    wire(m,bump.outputs[0],b.inputs['Normal'])
    return m

edge=mineral('浅米灰 · 新鲜断面',(.28,.20,.13),(.60,.49,.34),45,.001)
stone=mineral('古石灰华 · 蜂窝与水痕',(.048,.031,.019),(.22,.162,.097),3,.012)
sand=mineral('夯沙 · 细砾',(.13,.084,.045),(.42,.30,.17),2.5,.007)
def key(ob,field,frame,value):
    setattr(ob,field,value)
    ob.keyframe_insert(data_path=field,frame=frame)

def show(ob,first=1,last=1596):
    for field in ('hide_render','hide_viewport'):
        if first>1:
            key(ob,field,first-1,True)
        key(ob,field,first,False)
        if last<1596:
            key(ob,field,last+1,True)

def bevel(ob,width):
    m=ob.modifiers.new('风蚀棱口','BEVEL')
    m.width=width;m.segments=2

def block(name,center,dims,material,bevel_width=0):
    from itertools import product
    vs=[(a*dims[0]/2,b*dims[1]/2,c*dims[2]/2) for a,b,c in product((-1,1),repeat=3)]
    faces=[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]
    ob=mesh(name,vs,faces,stage)
    ob.location=center;ob.data.materials.append(material)
    if bevel_width:bevel(ob,bevel_width)
    return ob

patina,gm=mat('磨损暗金漆 · 石雕',(.28,.134,.033),.43,.85)
noise=node(patina,'ShaderNodeTexNoise');noise.inputs['Scale'].default_value=31
colors=node(patina,'ShaderNodeValToRGB');colors.color_ramp.elements[0].color=(.032,.012,.004,1);colors.color_ramp.elements[1].color=(.15,.071,.021,1)
wire(patina,noise.outputs[0],colors.inputs[0]);wire(patina,colors.outputs[0],gm.inputs[0])
wire(patina,remap(patina,noise.outputs[0],.64,.79),gm.inputs['Roughness'])
plaster=mineral('庞贝暗朱红 · 风化灰泥',(.046,.010,.005),(.265,.072,.026),1.5,.015)
block('庞贝灰泥整墙',(0,.56,4.5),(28,.8,9),plaster)['backstop']=True
block('沙地',(0,-12.4,-.065),(32,26,.13),sand)['backstop']=True
for off,width,depth,material in [(.12,.24,.048,stone),(.023,.045,.087,patina),(.090,.041,.075,patina),(.144,.035,.057,patina),(.199,.066,.085,patina),(.231,.018,.063,stone)]:
    for side in (-1,1):
        block('金漆框 · 立边',(side*(3+off),-.022,2.045),(width,depth,3.73+2*off),material,.007)
        block('金漆框 · 横边',(0,-.022,2.045+side*(1.865+off)),(6+2*off+width,depth,width),material,.007)
relief=Path(os.environ.get('MOSAIC_RELIEF_IMAGE', ASSET/'CMA-1928.856.a.jpg'))
with Image.open(relief) as im:
    # Keep the original relief proportions by repeating panels across the lintel.
    ratio=im.width/im.height
    ht=np.asarray(im.convert('L').resize((241,109),Image.Resampling.LANCZOS),float)/255
marble=mineral('战争饰带 · 古大理石',(.105,.085,.064),(.42,.35,.24),11,.003)
def relief_panel(cx,cz,width,height):
    u,v=np.meshgrid(np.linspace(0,1,241),np.linspace(0,1,109))
    verts=np.column_stack((cx+(u.ravel()-.5)*width,-.04-.055*ht[::-1].ravel(),cz+(v.ravel()-.5)*height))
    ix=np.arange(u.size).reshape(u.shape)
    faces=np.stack((ix[:-1,:-1],ix[:-1,1:],ix[1:,1:],ix[1:,:-1]),-1).reshape(-1,4)
    ob=mesh('战争浅浮雕',verts.tolist(),faces.tolist(),stage)
    ob.data.materials.append(marble);ob.data.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
    block('浮雕残金线',(cx,-.068,cz+height/2),(width,.03,.024),patina,.004)
for j in range(4):relief_panel((j-1.5)*1.78,4.52,1.78,.8)
for side in (-1,1):
    for j in range(5):relief_panel(side*3.42,.58+j*.72,.38,.72)

block('壁画承托 · 墙芯',(0,.10,2.045),(6.04,.12,3.745),stone,.006)
for i in range(8):
    block('基座 · 石灰华',(-2.975+i*.85,-.066,.092),(.847,.36,.184),stone,.008)
# Keep broad, worn stone faces beneath the debris, with thin sand joints.
paving_rng=random.Random(132)
floorstone=mineral('旧铺面 · 磨砂石灰岩',(.062,.048,.032),(.25,.201,.141),2.6,.005)
# Split courses at independent intervals. Small chipped corners catch the rake
# intermittently, without tracing a bright border around each slab.
for row in range(6):
    y=-.47-row*.84
    x=-5.0-paving_rng.uniform(0,.9)
    while x<4.9:
        width=paving_rng.uniform(.83,1.47)
        left,right=x+.003,x+width-.003
        front,back=y-.416,y+.416
        chip=paving_rng.uniform(.018,.082);skew=paving_rng.uniform(-.004,.004)
        outline=[(left+chip,front),(right-.5*chip,front+skew),(right,front+.7*chip),
                 (right,back-.3*chip),(right-chip,back),(left+.32*chip,back+skew),
                 (left,back-chip),(left,front+.45*chip)]
        top=[(a,b,.004+paving_rng.uniform(-.0015,.0015)) for a,b in outline]
        vertices=top+[(a,b,-.037) for a,b in outline]
        sides=[(j,j+8,(j+1)%8+8,(j+1)%8) for j in range(8)]
        slab=mesh('磨损石板',vertices,[tuple(range(8)),*sides],stage)
        slab.data.materials.append(floorstone);bevel(slab,.004)
        x+=width
# Embedded paving remains are nearly flush with the sand.
for i in range(65):
    x=rng.uniform(-6.7,6.7);y=rng.uniform(-8,-.45)
    radius=rng.uniform(.08,.39)
    n=rng.randint(5,8)
    ring=[(cos(2*pi*j/n)*radius*rng.uniform(.72,1.1),sin(2*pi*j/n)*radius*.58*rng.uniform(.7,1.1)) for j in range(n)]
    ob=mesh('残铺石',[(a,b,z) for z in (-.018,.004) for a,b in ring],[tuple(range(n,2*n))]+[(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)],stage)
    ob.location=(x,y,0);ob.data.materials.append(stone);bevel(ob,.003)

def wall_xyz(uv,y):
    return [(6*u-3,y if np.isscalar(y) else y[i],.18+3.73*v) for i,(u,v) in enumerate(uv)]
N,M=750,466
xx,zz=np.meshgrid(np.arange(N+1)/N,np.arange(M+1)/M)
grid=np.stack((xx,zz),-1).reshape(-1,2)
ids=np.arange(len(grid)).reshape(M+1,N+1)
quads=np.stack([ids[:-1,:-1],ids[:-1,1:],ids[1:,1:],ids[1:,:-1]],-1).reshape(-1,4)
def field(path):
    with Image.open(path) as im:
        return np.asarray(im.convert('L').resize((N+1,M+1),Image.Resampling.BILINEAR))[::-1].ravel().astype(float)/255

lacuna=field(LACUNA)
# Bed and cap meet tangentially at the contour. The body keeps its full relief,
# while the outer five tessera courses feather into the surrounding original.
mask_image=Image.fromarray(np.uint8(lacuna.reshape(M+1,N+1)*255))
eroded=np.stack([np.asarray(mask_image.filter(ImageFilter.MinFilter(k)),float)/255 for k in (3,5,7,9,11)])
taper=np.clip((eroded-.5)*2,0,1).mean(axis=0)
def cap_depth(uv):
    x=np.clip(uv[:,0]*N,0,N-1e-6);z=np.clip(uv[:,1]*M,0,M-1e-6)
    i=x.astype(int);j=z.astype(int);a=x-i;b=z-j
    t=(1-a)*(1-b)*taper[j,i]+a*(1-b)*taper[j,i+1]+(1-a)*b*taper[j+1,i]+a*b*taper[j+1,i+1]
    return -.00012-.00588*t*t*(3-2*t)
bed_height=.027*np.clip((eroded[0].ravel()-.5)*2,0,1)
base=mesh('壁画·庞贝斑驳底坯层',wall_xyz(grid,bed_height),quads.tolist(),stage,grid)
base.data.polygons.foreach_set('use_smooth',np.ones(len(quads),dtype=bool))
base.data.materials.append(antique)

def contour(values):
    # Full cells share vertices. Clip boundary triangles at the interpolated half-gray contour.
    corners=values[quads]>.5
    complete=corners.all(axis=1)
    faces=quads[complete].tolist()
    vertices=grid.tolist()
    cuts={}
    def crossing(a,b):
        pair=tuple(sorted((a,b)))
        if pair not in cuts:
            t=(.5-values[a])/(values[b]-values[a])
            cuts[pair]=len(vertices)
            vertices.append((grid[a]+t*(grid[b]-grid[a])).tolist())
        return cuts[pair]
    for a,b,c,d in quads[corners.any(axis=1)&~complete]:
        for tri in [(a,b,c),(c,d,a)]:
            poly=[]
            for prev,cur in zip(tri[-1:]+tri[:-1],tri):
                if (values[prev]>.5)!=(values[cur]>.5):poly.append(crossing(prev,cur))
                if values[cur]>.5:poly.append(cur)
            if len(poly)>=3:faces.append(poly)
    return np.asarray(vertices),faces

def shell(name,verts,faces,zone,first,last):
    used=np.unique(np.fromiter((i for f in faces for i in f),dtype='i'))
    index=np.empty(len(verts),dtype='i');index[used]=np.arange(len(used))
    uv=verts[used]
    pivot=(6*np.mean(uv[:,0])-3,-.006,.18+3.73*np.min(uv[:,1]))
    vs=np.array(wall_xyz(uv,cap_depth(uv)))-pivot
    ob=mesh(name,vs.tolist(),[index[f].tolist() for f in faces],shells,uv)
    ob.location=pivot
    ob.data.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
    ob.data.materials.append(paint);ob.data.materials.append(edge)
    import bmesh
    bm=bmesh.new();bm.from_mesh(ob.data)
    boundary=[v.index for v in bm.verts if v.is_boundary];bm.free()
    rim=ob.vertex_groups.new(name='原遮罩断口');rim.add(boundary,1.,'REPLACE')
    mod=ob.modifiers.new('灰泥石壳 · 20 mm','SOLIDIFY')
    mod.thickness=.020;mod.offset=-1;mod.material_offset=1;mod.material_offset_rim=1
    rough=ob.modifiers.new('断口风蚀 · 4 mm','DISPLACE')
    clouds=bpy.data.textures.get('断面 · 石灰孔隙') or bpy.data.textures.new('断面 · 石灰孔隙',type='CLOUDS')
    clouds.noise_scale=.018
    rough.texture=clouds;rough.vertex_group=rim.name;rough.strength=.004
    rough.direction='Y';rough.mid_level=1.0
    bevel(ob,.00035)
    ob['zone']=zone;ob['first']=first;ob['last']=last
    show(ob,first,last)
    if last!=1049 or first==1:
        key(ob,'location',last-9,pivot)
        key(ob,'location',last,(pivot[0],pivot[1]-.002,pivot[2]))
        key(ob,'rotation_euler',last-9,(0,0,0))
        key(ob,'rotation_euler',last,(.00032,0,0))
    return ob


def splinter(zid,start,u,v,wide,kind,index):
    x,z=6*u-3,.18+3.73*v
    n=rng.randint(5,8)
    ang=sorted((i+rng.uniform(-.32,.32))*2*pi/n for i in range(n))
    ratio=rng.uniform(.28,.68) if kind=='薄片' else rng.uniform(.58,.9)
    coords=[(wide*.5*cos(a)*rng.uniform(.7,1),wide*.5*ratio*sin(a)*rng.uniform(.65,1)) for a in ang]
    span=max(math.dist(a,b) for a in coords for b in coords)
    coords=[(a*wide/span,b*wide/span) for a,b in coords]
    thick=rng.uniform(.015,.022) if kind=='薄片' and wide>.075 else rng.uniform(.002,.0055)
    vs=[(a,-thick/2+rng.uniform(-.0003,.0003),b) for a,b in coords]
    vs += [(a*.86,thick/2,b*.89) for a,b in coords]
    faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]+[(j,j+n,(j+1)%n+n,(j+1)%n) for j in range(n)]
    uv=[(u+a/6,v+b/3.73) for a,_,b in vs]
    ob=mesh(f'Z{zid} {kind} {start}.{index:02}',vs,faces,debris,uv)
    ob.data.materials.append(paint);ob.data.materials.append(edge)
    for poly in list(ob.data.polygons)[1:]:poly.material_index=1
    land=rng.randint(16,22)
    t_end=land/24
    floor=.005+thick/2
    vz=(floor-z+4.905*t_end**2)/t_end
    vx=rng.uniform(-.46,.46);vy=-rng.uniform(.41,.97)
    spin=rng.uniform(-5,5)
    for j in range(land+1):
        t=j/24
        key(ob,'location',start+j,(x+vx*t,-.012+vy*t,z+vz*t-4.905*t*t))
        # Tumble freely, then rest broadside on the sand at contact.
        rx=sin(pi*j/land)*spin*t + pi/2*j/land
        key(ob,'rotation_euler',start+j,(rx,0,spin*t))
    ob['zone']=zid;ob['birth']=start;ob['land']=start+land;ob['kind']=kind
    show(ob,start,1596)

def dust_material():
    m=bpy.data.materials.new('石灰粉 · 局部体积')
    m.use_nodes=True
    nt=m.node_tree;nt.nodes.clear()
    out=node(m,'ShaderNodeOutputMaterial')
    scatter=node(m,'ShaderNodeVolumeScatter')
    scatter.inputs['Color'].default_value=(.76,.65,.51,1)
    tc=node(m,'ShaderNodeTexCoord')
    dist=node(m,'ShaderNodeVectorMath');dist.operation='DISTANCE'
    wire(m,tc.outputs['Generated'],dist.inputs[0]);dist.inputs[1].default_value=(.5,.5,.5)
    fade=remap(m,dist.outputs['Value'],1,0)
    fade.node.inputs['From Max'].default_value=.50
    noise=node(m,'ShaderNodeTexNoise');noise.inputs['Scale'].default_value=7
    wire(m,tc.outputs['Generated'],noise.inputs[0])
    mult=node(m,'ShaderNodeMath');mult.operation='MULTIPLY'
    wire(m,noise.outputs[0],mult.inputs[0]);wire(m,fade,mult.inputs[1])
    wire(m,mult.outputs[0],scatter.inputs['Density'])
    wire(m,scatter.outputs[0],out.inputs['Volume'])
    return m

chalk=dust_material()
def burst(zone,birth,points):
    # Zone 5 ejects the painted red and gold portion surrounding the actual hit.
    if zone==5:
        close=points[((points[:,0]-.836)/.034)**2+((points[:,1]-.737)/.043)**2<1]
        if len(close):points=close
    for kind,count,interval in [('薄片',2 if zone==6 else 6,(.037,.118)),('彩石',(20 if birth==1050 else 19) if zone==6 else 58,(.008,.0193))]:
        for i in range(count):
            u,v=points[rng.randrange(len(points))]
            splinter(zone,birth,u,v,rng.uniform(*interval),kind,i)
    for i in range(3):
        u,v=points[rng.randrange(len(points))]
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2)
        ob=bpy.context.object;ob.name=f'Z{zone} 粉尘 {birth}.{i}'
        for c in list(ob.users_collection):c.objects.unlink(ob)
        debris.objects.link(ob);ob.data.materials.append(chalk)
        x,z=6*u-3,.18+3.73*v
        key(ob,'location',birth,(x,-.04,z))
        key(ob,'location',birth+17,(x+.07,-.23,max(.08,z-.54)))
        key(ob,'scale',birth,(.05,.027,.045))
        key(ob,'scale',birth+11,(.22,.10,.18))
        key(ob,'scale',birth+18,(.01,.006,.009))
        show(ob,birth,birth+18)

metadata=json.loads(DECAY_META.read_text('utf8'))
for zone,item in enumerate(metadata,1):
    frame=item['frame']
    values=field(DECAY_ZONES/(item['name']+'.png'))
    verts,faces=contour(values)
    shell(f'壁画·可剥落石壳 Z{zone}',verts,faces,zone,1,frame-1)
    points=grid[values>.91]
    if zone==6:
        # Slice on quad grid lines so adjacent remnants meet exactly before their cue.
        limits=(.40,.70)
        def fault(uv):
            u,v=uv.T
            return u+.029*np.sin(42*v)+.012*np.sin(105*v+.4)+.004*np.sin(380*v)
        centers=fault(np.asarray([verts[f].mean(axis=0) for f in faces]))
        seeds=fault(points)
        for j,(lo,hi,birth) in enumerate([(-1,limits[0],1050),(limits[0],limits[1],1134),(limits[1],2,1210)]):
            region=(centers>=lo)&(centers<hi)
            if j:shell('Z6 · 留存段 '+str(j),verts,[f for f,take in zip(faces,region) if take],6,1050,birth-1)
            burst(zone,birth,points[(seeds>=lo)&(seeds<hi)])
    else:burst(zone,frame,points)
    print('Zone built',zone,flush=True)


manifest=json.loads((LIB/'manifest.json').read_text('utf8'))
asset_cache={}
def game(name,collection,lit=False,variant=None):
    cache_key=(name,lit,variant)
    if cache_key not in asset_cache:
        with np.load(LIB/(name+'.npz')) as f:
            vs=f['v'].copy();uv=f['uv'];faces=f['t'];mi=f['mi'];normals=f['n'].copy()
        if variant=='箭尖':vs[:,0]-=vs[:,0].max()
        if variant=='矛尖':vs[:,0]-=vs[:,0].max()
        ob=mesh(name,vs.tolist(),faces.tolist(),collection,uv if lit else None)
        if lit:
            for slot in manifest[name]['materials']:
                m,b=mat(name+' · 游戏材质',(.33,.20,.08),.48,.25 if 'eagle' in name else .12)
                if '0' in slot and 'file' in slot['0']:
                    albedo=tex(m,LIB/slot['0']['file']).outputs[0]
                    if 'eagle' in name:
                        bronze=node(m,'ShaderNodeMixRGB');bronze.blend_type='MULTIPLY'
                        bronze.inputs[0].default_value=.82
                        bronze.inputs[2].default_value=(.72,.435,.16,1)
                        wire(m,albedo,bronze.inputs[1]);albedo=bronze.outputs[0]
                        b.inputs['Metallic'].default_value=.72
                    wire(m,albedo,b.inputs[0])
                if '1' in slot and 'file' in slot['1']:
                    n=node(m,'ShaderNodeNormalMap')
                    wire(m,tex(m,LIB/slot['1']['file'],True).outputs[0],n.inputs['Color'])
                    wire(m,n.outputs[0],b.inputs['Normal'])
                if '12' in slot and 'file' in slot['12']:
                    wire(m,remap(m,tex(m,LIB/slot['12']['file'],True).outputs[0],.70,.24),b.inputs['Roughness'])
                ob.data.materials.append(m)
            ob.data.polygons.foreach_set('material_index',np.asarray(mi,dtype='i'))
            ob.data.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
            ob.data.normals_split_custom_set_from_vertices(normals.tolist())
        if variant=='矛尖':
            import bmesh
            bm=bmesh.new();bm.from_mesh(ob.data)
            cut=bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=.00002,
                plane_co=(-1.52,0,0),plane_no=(1,0,0),clear_inner=True)
            edges=[e for e in cut['geom_cut'] if isinstance(e,bmesh.types.BMEdge) and e.is_valid]
            for v in set(v for e in edges for v in e.verts):
                v.co.x+=.007*sin(v.co.y*850+v.co.z*400)
            bmesh.ops.holes_fill(bm,edges=edges)
            bm.to_mesh(ob.data);bm.free()
            for vertex in ob.data.vertices:vertex.co.x+=1.52
        asset_cache[cache_key]=ob.data
    else:ob=object_in(name,asset_cache[cache_key],collection)
    ob['source']=name
    return ob

for side in (-1,1):
    column=game('greek_temple_columns_single_piece01_destruct01',stage,True)
    column.name='希腊凹槽立柱';column.scale=(.48,.48,.627);column.location=(side*3.65,-.22,.18)
    block('柱座',(side*3.65,-.22,.09),(.82,.78,.18),stone,.025)
def ghost(ob):
    for typ in ('camera','diffuse','glossy','transmission','volume_scatter'):
        setattr(ob,'visible_'+typ,False)
    ob.visible_shadow=True
    return ob

sunpos=Vector((-3.4,-6.4,5.4))
def position_on_ray(target,y,lamp=sunpos):
    factor=(y-lamp.y)/(-lamp.y)
    return lamp+(Vector((target[0],0,target[1]))-lamp)*factor

def play(label,first,last,path,y,scale=1,yaw=0,lamp=sunpos):
    root=object_in(label,None,army)
    root['first']=first;root['last']=last
    for f,x,z in path:key(root,'location',f,position_on_ray((x,z),y,lamp))
    root.scale=(scale,)*3;root.rotation_euler.z=radians(yaw)
    return root

def cast(root,name,offset=(0,0,0),angles=(0,0,0),size=1,variant=None):
    ob=ghost(game(name,army,variant=variant));ob.parent=root
    ob.location=offset;ob.rotation_euler=tuple(radians(v) for v in angles);ob.scale=(size,)*3
    show(ob,root['first'],root['last'])
    return ob

import 游戏骨架 as rigio
from mathutils import Quaternion
skin_templates={}
def rig(label,sk,root):
    ob=object_in(label,rigio.armature(sk),army);ob.parent=root
    ob['skeleton']=sk
    return ob

def skin(actor,name,first,last):
    source=manifest[name]['skeleton']
    template=(name,actor.data.name)
    if template in skin_templates:
        ob=skin_templates[template].copy();army.objects.link(ob);ob.animation_data_clear()
        ob.modifiers[0].object=actor
    else:
        ob=ghost(game(name,army))
        nn=rigio.decode(source)[1];available=actor.data.bones
        with np.load(LIB/(name+'.npz')) as f:bi,bw=f['bone_indices'],f['bone_weights']
        if not np.any(bw):raise ValueError(('缺少蒙皮',name))
        for i in np.unique(bi[bw>0]):
            bone=nn[i];p=i
            while bone not in available:
                p=rigio.decode(source)[2][p];assert p>=0;bone=nn[p]
            g=ob.vertex_groups.get(bone) or ob.vertex_groups.new(name=bone)
            rows,cols=np.where((bi==i)&(bw>0))
            for v,k in zip(rows,cols):g.add([int(v)],float(bw[v,k]),'ADD')
        mod=ob.modifiers.new('原生权重','ARMATURE');mod.object=actor
        skin_templates[template]=ob
    ob.parent=actor;show(ob,first,last)
    return ob

def humanoid(root,helmet,armor='hellenic_bronze_cuirass_a',cloak=False):
    a=rig(root.name+' · 骨架','rome_man_game',root)
    for n in ['roman_skin1_shape1','hellenic_tunic1',armor,helmet]+(['hellenic_companion_cloak'] if cloak else []):
        skin(a,n,root['first'],root['last'])
    return a

def held(a,name,side,ref,direction,pose_sample=8):
    # Use the animated wrist and its own local palm offset. Calibrate roll/direction
    # against the reference game pose, then keep that local grip for the entire shot.
    bone='bn_'+side+'hand'
    rest=a.data.bones[bone]
    sk,nn,ps,local,_=rigio.decode(ref)
    source=rigio.B@rigio.world(local[min(pose_sample,len(local)-1)],ps)@rigio.B.T
    j=nn.index(bone)
    posed=Matrix((source[j]@np.linalg.inv(rigio.bind(sk)[j])@np.array(rest.matrix_local)).tolist())
    fingers=[n for n in nn if n.startswith(bone) and n.endswith('1')]
    rest_hand=rigio.bind(sk)[j]
    palm=np.mean([rigio.bind(sk)[nn.index(n),:3,3] for n in fingers],axis=0)-rest_hand[:3,3]
    palm=rest.matrix_local.to_3x3().inverted()@Vector(palm*.80)
    ob=ghost(game(name,army));ob.parent=a;ob.parent_type='BONE';ob.parent_bone=bone
    ob.location=palm-Vector((0,rest.length,0));ob['palm_local']=list(palm)
    desired=Vector(direction).to_track_quat('X','Z') if 'shield' not in name and 'scutum' not in name else Quaternion((0,0,1),radians(-18))
    ob.rotation_euler=(posed.to_quaternion().inverted()@desired).to_euler()
    show(ob,a.parent['first'],a.parent['last']);return ob

def grounded(name,x,y,angle,size,first,last):
    h=object_in(name,None,army);h.location=(x,y,0);h.rotation_euler.z=radians(angle)
    h.scale=(size,)*3;h['first']=first;h['last']=last
    return h

walk='sws_cr_heavy_walk_191cm';raise_shield='sws_raise_shield'
ready='sps_stand_to_pike_ready';march='pike_ready_line1_walk_1'
# Side profiles share the same acting floor as the later phalanx.
def passage(name,first,last,y,height,yaw,path):
    root=grounded(name,path[0][1],y,yaw,height,first,last)
    root['幕']=first
    for f,x in path:key(root,'location',f,(x,y,0))
    return root

# The local 183.47 s recording matches the 2nd arrangement. Clip starts
# at source 115.20 s: first four sung entrances are frames 22, 163, 307, 450.
mount=passage('送别 · 垂首孤马',22,162,-1.38,.88,84,[(22,-1.55),(162,1.66)])
horse=rig('垂首战马','horse_r2',mount)
skin(horse,'default_horse_a',22,162)
rigio.animate(horse,'horse_walk',22,162)
cart=passage('送别 · 空车',22,162,-1.43,.49,-88,[(22,-3.06),(162,.15)])
cast(cart,'chariot_cinematic')

# The same unarmed man remains through the lamplit pair, the wealth and
# the frost. A breath cycle supplies minute movement without invented gestures.
for woman in (False,True):
    last=306 if woman else 605
    x=-.19 if woman else -.59
    h=passage('灯下 · 女子' if woman else '廊下 · 旧人',163,last,
              -1.40 if woman else -1.34,.97 if woman else 1.03,-77 if woman else 77,[(163,x),(last,x)])
    actor=rig(h.name+' · 呼吸','rome_man',h)
    wardrobe=(['dk_caucassian_skin_female','dk_female_eastern_head1_skin1',
               'dk_lead_dress_eastern_egypt_female','celtic_female_hair01_brown'] if woman else
              ['roman_skin1_shape1','hellenic_tunic1','hellenic_companion_cloak','roman_hair_grey_01'])
    for name in wardrobe:skin(actor,name,163,last)
    rigio.animate(actor,'gen_breathe_idle',163,last,phase=.37 if woman else .05)
balanced_pike=None
for side in (-1,1):
    for j in range(36):
        rank,file=divmod(j,6)
        x=side*(1.12+.25*rank)+.05*sin(file*2)
        y=-.40-.32*file-.021*rank
        root=grounded('马其顿持枪兵',x,y,(-side)*88+rng.uniform(-4,4),rng.uniform(.79,.9),606,862)
        root['方阵排']=rank;root['方阵列']=file;root['阵侧']=side
        a=humanoid(root,'hellenic_thracian_1')
        phase=rng.random()
        line=1 if rank<3 else (2 if rank<5 else 3)
        line_walk=march if line==1 else f'pike_ready_line{line}_walk_1'
        line_ready=ready if line==1 else f'sps_stand_to_pike_ready_line{line}'
        start=650+int(phase*13)
        rigio.animate(a,line_ready,606,start-1,loop=False)
        if rank<2:
            # Two answers across the open centre. The back files follow the front.
            strike=(657 if side<0 else 686)+rank*5+file*2
            if start<strike:rigio.animate(a,'pike_ready_line_1',start,strike-1,phase)
            strike=max(start,strike)
            thrust='pike_ready_line_1_thrust_'+str(1+(file+rank)%4)
            rigio.animate(a,thrust,strike,strike+48,loop=False)
            rigio.animate(a,'pike_ready_line_1',strike+49,757,phase)
        else:rigio.animate(a,line_walk,start,757,phase)
        # Mark the front on the projection plane; perspective from the lamp
        # converts the intended aisle to a separate mark for each depth file.
        front=side*(2.12+.24*rank+.08*sin(file*2))
        mark=.35+(front-.35)*(6.4+y)/6.4
        for f,offset in [(606,.34),(649,.12),(677,0),(708,.04),(730,.18),(746,.11),(778,0)]:
            dx=(mark+side*offset-x) if f<778 else 0.
            key(root,'delta_location',f,(dx,0,0))
        hit=792+rank*3+(file%2)
        struck=side==1 and file in (3,4,5) and rank<4
        if struck:
            rigio.animate(a,march,758,hit-1,phase)
            reaction='sps_knockdown_b2_fd' if file==4 else 'sps_knockback_b_1'
            rigio.animate(a,reaction,hit,hit+(34 if file==4 else 24),loop=False)
            if file==4:a.animation_data.nla_tracks[-1].strips[0].extrapolation='HOLD_FORWARD'
            if file!=4:rigio.animate(a,march,hit+25,862,phase,role='退避')
            root['冲击帧']=hit
        elif side==-1:
            # Reverse the native lowering motion as the elephant passes. The
            # stock wrist carries the spear back to its upright marching grip.
            rigio.animate(a,line_ready,758,862,loop=False)
            strip=a.animation_data.nla_tracks[-1].strips[0]
            fc=strip.fcurves[0]
            duration=rigio.action(line_ready)[2]
            fc.keyframe_points[0].co.y=duration
            stop=duration*(.08+.19*phase)
            fc.keyframe_points[-1].co.y=stop
            fc.keyframe_points.insert(781+file+2*rank,stop);fc.update()
        else:rigio.animate(a,march,758,862,phase)
        if side==-1:
            _,bn,ps,local,_=rigio.decode(line_ready)
            pose=rigio.B@rigio.world(local[-1],ps)@rigio.B.T
            axis=pose[bn.index('bn_lefthand'),:3,3]-pose[bn.index('bn_righthand'),:3,3]
            p=held(a,'hellenic_longpike_01','right',line_ready,axis,-1)
        else:p=held(a,'hellenic_longpike_01','right',march,(0,-.98,.16))
        if balanced_pike is None:
            balanced_pike=p.data.copy()
            balanced_pike.name='萨里沙 · 平衡握位'
            for vert in balanced_pike.vertices:vert.co.x-=1.45
        p.data=balanced_pike
        # Aim the shaft from the rear grip through the lead palm in the actual
        # game pose. A second wrist supplies direction without moving the butt.
        guide=object_in('长枪 · 前握点',None,army)
        guide.parent=a;guide.parent_type='BONE';guide.parent_bone='bn_lefthand'
        guide.location=(0,-a.data.bones['bn_lefthand'].length,0)
        aim_pike=p.constraints.new('DAMPED_TRACK')
        aim_pike.target=guide;aim_pike.track_axis='TRACK_X'
        for f,w in [(606,1.),(744,1.),(766,0.)]:key(aim_pike,'influence',f,w)
        held(a,'hellenic_pikemen_shield_silver','left',march,(0,-1,0))
        key(root,'location',606,(x+side*.18,y,0));key(root,'location',757,(x,y,0))
        if side==-1:
            recoil=rng.uniform(.12,.24)
            # Two files open an aisle in depth; the supporting ranks stay on
            # the left of the image. Solve marks on the wall from the emitter.
            key(root,'location',724,(x,y,0))
            lane=(-.39-.07*file if file<3 else -1.72-.16*(file-3))-.015*rank
            front=-1.84-.58*rank-.055*(file%3)-.09*(file//3)+.065*sin(file*2+rank)
            for f,depth,centre,shift in [(746,y,1.60,0),(769,lane,1.63,.05),
                                        (793,lane,1.67,recoil),(814,lane,1.70,.8*recoil),
                                        (843,lane,1.65,.04)]:
                wx=centre+(front-shift-centre)*(6.4+depth)/6.4
                key(root,'location',f,(wx,depth,0))
                key(root,'delta_location',f,(0,0,0))
            for f,theta in [(735,0),(785,8+file*1.8),(820,13+rank*2),(850,7)]:
                key(root,'rotation_euler',f,(0,0,radians(86+theta)))
            # Local delta keeps stock orientation and grip while pitching the spear.
            pitch=radians(rng.uniform(6,14))
            for f in range(758,837,2):
                wave=sin((f-758)*.32+phase*6.28)*min(1,(f-758)/10,(837-f)/10)
                key(p,'delta_rotation_euler',f,(0,pitch*wave,.28*pitch*wave))
        else:
            # The right front holds until impact; the wave moves from file to file.
            # Keep the far files behind the nose. Only the contact file enters
            # the elephant's contour during the first impact.
            clearance=.08 if struck and file==4 else .53+.09*rank
            key(root,'location',771,(x,y,0))
            x+=clearance if struck else clearance+.34
            key(root,'location',hit-1,(x,y,0))
            if struck:
                lift=(1.02+.13*(rank%3)) if file==4 else .16
                if file==4:root['挑起高度']=lift
                for k in range(19):
                    t=k/18
                    key(root,'location',hit+k,(x+(1.14+.12*rank if file==4 else .48)*t,
                        y+(.18 if file<5 else -.16)*t,4*lift*t*(1-t)))
            else:
                key(root,'location',hit+18,(x+.69,y+.17*(file-2),0))
            for f,angle in [(hit-1,0),(hit+6,-36 if struck else -12),(hit+19,24),(862,16)]:
                key(p,'delta_rotation_euler',f,(0,radians(angle),0))

h=grounded('叙利亚战象',0,-.94,76,.54,710,896)
for f,x in [(710,-8.0),(738,-5.15),(759,-3.35),(777,-1.61),(788,-.55),(795,-.23),(805,.12),(814,.47),(822,1.16),(840,3.08),(896,7.6)]:
    key(h,'location',f,(x-.59,-.94,0))
ele=rig('战象 · 源骨架','elephant',h)
for n in ['elephant_syrian_v1','tusks_syrian_a','elephant_syrian_body_armor_cine','elephant_syrian_head_armor_v1','elephant_syrian_crest_for_head_armour_v1','elephant_syrian_tower_a','tusk_blades']:
    skin(ele,n,710,896)
rider=humanoid(h,'hellenic_phyrgian_elite')
rider.name='驭象者 · 配对骨架'
for track,first,last,loop in [('walk',710,749,True),('charge',750,768,True),
                              ('charge_attack_01',769,820,False),('charge',821,896,True)]:
    rigio.animate(ele,'elephant_'+track,first,last,loop=loop)
    rigio.animate(rider,'elephant_rider_'+track,first,last,loop=loop)
# Sample the final armature modifier at scene FPS, including interpolation
# between CA frames. Use anatomical feet; the swinging trunk is not a support.
body=next(o for o in ele.children if o.get('source')=='elephant_syrian_v1')
rest=np.array([v.co for v in body.data.vertices])
sole=(rest[:,2]<.32)&(abs(rest[:,1])<1.65)
corrections=[]
for frame in range(710,897):
    scene.frame_set(frame)
    ev=body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    coords=np.empty(len(rest)*3,'f');ev.data.vertices.foreach_get('co',coords)
    row=np.array(ev.matrix_world)[2]
    support=(coords.reshape(-1,3)[sole]@row[:3]+row[3]).min()
    corrections.append(-float(support))
for frame,height in enumerate(corrections,710):key(h,'delta_location',frame,(0,0,height))
scene.frame_set(1)
for j in range(3):
    h=grounded('战马与伙伴骑兵',-5,-.82-.27*j,85,.74,887,969)
    for f,x in [(887,-5.8),(930,-.2),(969,5.4)]:key(h,'location',f,(max(-2.95,min(2.95,x-.94*j)),-.82-.27*j,0))
    horse=rig('战马 · 源骨架','horse_r2',h)
    for n in ['default_horse_a','hellenic_horse_armour_01']:skin(horse,n,887,969)
    rigio.animate(horse,'horse_gallop',887,969,j*.27)
    man=humanoid(h,'hellenic_boeotian')
    rigio.animate(man,'horse_rider_gallop',887,969,j*.27)
h=play('异乡 · 跪伏',966,1110,[(966,2.23,.62),(1030,1.85,.59),(1109,1.67,.45)],-.8,.81,47)
a=humanoid(h,'hellenic_bactrian_boeotian');rigio.animate(a,walk,966,1110,role='跪伏',loop=False)
# The wings occupy the quiet upper register. The projector is frontal
# enough that the two wing tips and the intervals between infantry stay open.
iron_target=Vector((-.38,0,2.18))
roman_light=Vector((-1.58,-6.7,1.04))
roman_walk='sws_walk_124_cm'
roman_stop='sws_walk_to_stand'
_,_,parents,local,rate=rigio.decode(roman_stop)
stop_world=rigio.B@rigio.world(local,parents)@rigio.B.T
stop_distance=-(stop_world[:,0,1,3]-stop_world[0,0,1,3])
walk_stride=1.208/(26/20)
roman_cast=[]
for row,marks in enumerate(((-2.55,-1.13,.32,1.86),(-1.86,-.39,1.06,2.57))):
    for j,mark in enumerate(marks):
        size=rng.uniform(.91,.99)
        end_y=(-.58 if row==0 else -1.31)+.08*sin(2*j+row)
        x=roman_light.x+(mark-roman_light.x)*(6.7+end_y)/6.7
        settle=1348+(7*j+4*row)%27
        end_walk=settle-round((len(stop_distance)-1)*24/rate)
        pace=.91+.04*((j+row)%4)
        walk_end_x=x+size*stop_distance[-1]
        entry=3.68+.14*row
        start=max(1182,end_walk-round((entry-walk_end_x)*24/(size*walk_stride*pace)))
        stride_rate=(entry-walk_end_x)*24/(size*walk_stride*(end_walk-start))
        yaw=-88+rng.uniform(-4,4)
        h=grounded('罗马步兵',entry,end_y+.14,yaw,size,start,1596)
        h['row']=row;h['phase']=(.29*j+.17*row)%1;h['settled']=settle
        a=humanoid(h,('roman_montefortino','roman_montefortino2','roman_montefortino3')[(j+row)%3],'roman_lorica_hamata1')
        key(h,'location',start,(entry,end_y+.14,0))
        key(h,'location',end_walk,(walk_end_x,end_y,0))
        for i,d in enumerate(stop_distance):
            key(h,'location',end_walk+i*24/rate,(walk_end_x-size*d,end_y,0))
        for fc in h.animation_data.action.fcurves:
            if fc.data_path=='location':
                for k in fc.keyframe_points:k.interpolation='LINEAR'
        key(h,'rotation_euler',end_walk,(0,0,radians(yaw)))
        key(h,'rotation_euler',settle,(0,0,radians((-74,-107,-88,-62)[(j+row)%4])))
        rigio.animate(a,roman_walk,start,end_walk-1,h['phase'])
        strip=a.animation_data.nla_tracks[-1].strips[0]
        fc=strip.fcurves[0];first_time=fc.keyframe_points[0].co.y
        fc.keyframe_points[-1].co.y=first_time+(end_walk-start)*stride_rate;fc.update()
        rigio.animate(a,roman_stop,end_walk,settle-1,loop=False)
        idle=('sws_combat_ready_idle_1' if (row,j)==(0,0) else
              'sws_stand_look_left_short' if (j+row)%3 else 'sws_stand')
        rigio.animate(a,idle,settle,1596,h['phase'])
        strip=a.animation_data.nla_tracks[-1].strips[0]
        fc=strip.fcurves[0];stopped=fc.evaluate(1404)
        fc.keyframe_points[-1].co.y=stopped
        fc.keyframe_points.insert(1404,stopped);fc.update()
        shield=held(a,'roman_early_scutum','left',roman_walk,(0,-1,0))
        is_bearer=row==1 and j==1
        item=('roman_standard_eagle_01_lod1' if is_bearer else
              ('roman_gladius' if (j+row)%3==0 else 'roman_pilum_heavy'))
        carried=held(a,item,'right',roman_walk,(0,0,1))
        if item=='roman_pilum_heavy':
            # Grip the lower wooden shaft on the march, above the counterweight.
            carried.data=carried.data.copy()
            for v in carried.data.vertices:v.co.x+=.14+.052*j
        if is_bearer:
            carried.data=carried.data.copy()
            for v in carried.data.vertices:v.co.x-=.78
            carried['掌内握位米']=.78
            carried['旗手']=h.name
        roman_cast.append((h,a,shield,carried,j,row))

# Use each native hand as pivot. Present the shield obliquely, carried against
# the forearm, and let the shaft settle with the weight of the last step.
for f in sorted(set(range(1182,1405,3))|{1404}):
    scene.frame_set(f);bpy.context.view_layer.update()
    for h,a,shield,carried,j,row in roman_cast:
        if f<h['first']-3:continue
        yaw=h.rotation_euler.z
        rot=Quaternion((0,0,1),yaw)
        elbow=a.pose.bones['bn_leftforearm'].matrix.translation
        hand=a.pose.bones['bn_lefthand'].matrix.translation
        lean=max(-.22,min(.25,(elbow.z-hand.z-.15)*.65))
        twist=radians((-8,19,-6,13)[(row+j)%4])
        shield_pose=rot@Quaternion((0,0,1),twist)@Quaternion((1,0,0),lean)
        wrist=a.matrix_world@a.pose.bones[shield.parent_bone].matrix
        key(shield,'rotation_euler',f,(wrist.to_quaternion().inverted()@shield_pose).to_euler())
        if carried.get('source')=='roman_gladius':continue
        weight=max(0,min(1,(h['settled']-f)/27))
        swing=weight*(.08*sin(.17*f+j)+.055)
        direction=Vector((-.08-.055*j+swing,.03*(row-j),1)).normalized()
        wrist=a.matrix_world@a.pose.bones[carried.parent_bone].matrix
        key(carried,'rotation_euler',f,(wrist.to_quaternion().inverted()@direction.to_track_quat('X','Z')).to_euler())

# Match the real sole to the stage throughout the march, deceleration and hold.
for h,a,shield,carried,j,row in roman_cast:
    body=next(o for o in a.children if o.get('source')=='roman_skin1_shape1')
    heights=[]
    for f in sorted(set(range(h['first'],1405,2))|{h['settled'],1404}):
        scene.frame_set(f)
        ev=body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        co=np.empty(len(ev.data.vertices)*3,'f');ev.data.vertices.foreach_get('co',co)
        zrow=np.array(ev.matrix_world)[2]
        heights.append((f,.004-float(np.min(co.reshape(-1,3)@zrow[:3]+zrow[3]))))
    for f,dz in heights:key(h,'delta_location',f,(0,0,dz))
impact=Vector((6*.855-3,.007,.18+3.73*.725))
arrow=ghost(game('eastern_arrow',props,False,'箭尖'))
arrow.scale=(.405/.77246,2.65,2.65)
arrow_direction=Vector((.91,.073,-.32)).normalized()
def orient(v):return Vector(v).to_track_quat('X','Z').to_euler()
show(arrow,831)
for f,dist in [(831,6.6),(838,1.76),(839,.84),(840,0),(1596,0)]:
    key(arrow,'location',f,impact-arrow_direction*dist)
for f in range(840,865):
    t=f-840
    key(arrow,'rotation_euler',f,orient(arrow_direction+Vector((0,0,.16*sin(1.65*t)*math.exp(-t/6)))))
arrow['impact_uv']=(.855,.725)
pike=ghost(game('hellenic_longpike_01',props,False,'矛尖'))
pike.scale=(1.0,1.35,1.35)
show(pike,874)
land=Vector((-2.10,-.38,-.015))
for f,offset in [(874,(.57,-.35,1.22)),(876,(.28,-.14,.59)),(878,(0,0,0))]:
    key(pike,'location',f,land+Vector(offset))
for f,a in [(874,radians(27)),(878,radians(39)),(880,radians(36.5)),(883,radians(38.5)),(888,radians(38))]:
    key(pike,'rotation_euler',f,(0,-a,radians(-155)))


def lamp(name,pos,target,kind,energy,color,size):
    data=bpy.data.lights.new(name,kind);ob=object_in(name,data,lights)
    ob.location=pos;ob.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    data.energy=energy;data.color=color
    if kind=='AREA':data.shape='DISK';data.size=size
    else:data.shadow_soft_size=size
    return ob
keylight=lamp('主投影 · 行营火与霜天',sunpos,(0,0,2),'SPOT',440,(1,.69,.36),.20)
keylight.data.spot_blend=.68
for f,radius in [(1,.20),(310,.20),(450,.135),(1180,.135)]:
    key(keylight.data,'shadow_soft_size',f,radius)
# One physical projection fan crosses the painting, moulding and sand.
for f,p,c,angle in [
 (1,470,(1,.68,.32),33),(90,630,(1,.74,.43),53),(158,610,(1,.69,.38),55),
 (192,445,(1,.27,.18),51),(251,565,(1,.35,.21),54),(307,465,(1,.42,.29),51),
 (345,575,(1,.67,.29),56),(431,570,(1,.72,.39),56),(467,550,(.52,.70,1),53),
 (604,535,(.55,.73,1),54),(723,675,(.75,.80,.96),61),(795,795,(.98,.75,.51),66),
 (862,675,(1,.70,.47),60),(930,690,(.65,.77,1),62),(1060,545,(1,.66,.36),62),
 (1182,27,(.59,.67,.78),60),(1396,11,(.56,.64,.72),60),(1550,5,(.5,.62,.71),60)]:
    key(keylight.data,'energy',f,p*(3.30 if f<=1080 else 1.0))
    key(keylight.data,'color',f,c)
    key(keylight.data,'spot_size',f,radians(angle))
# Match the original fade after the brighter middle passage.
key(keylight.data,'energy',1080,461.6365*3.30)
key(keylight.data,'energy',1104,625.)
fill=lamp('石室天光',(-.9,-3,6.6),(0,0,1.6),'AREA',340,(.81,.84,.9),5.2)
for f,p in [(1,230),(600,300),(795,445),(1110,250),(1396,140),(1550,34)]:key(fill.data,'energy',f,p*.057)
rake=lamp('左缘贴壁低金光',(-3.65,-.63,3.2),(-1.7,0,2.48),'AREA',135,(1,.75,.50),.7)
for f,p in [(1,112),(150,80),(245,85),(475,27),(750,52),(1080,30),(1190,12),(1480,3)]:key(rake.data,'energy',f,p*(.23 if 245<=f<=1080 else .081))
rome=lamp('罗马日光 · 铁鹰投影',roman_light,iron_target,'AREA',0,(.89,.915,1),.10)
for f,p in [(1,0),(1109,0),(1182,145),(1260,285),(1326,392),(1380,415),
            (1500,374),(1548,328),(1596,50)]:key(rome.data,'energy',f,p)
for f,c in [(1109,(.80,.72,.59)),(1230,(.84,.78,.65)),(1326,(.69,.73,.76)),(1404,(.53,.66,.80))]:
    key(rome.data,'color',f,c)
rome.data.spread=radians(150)
for f,x,y,z,tx,tz in [
 (1,-.15,-6.9,.19,-1.66,2.46),(90,-.12,-6.9,.15,-.4,1.98),
 (174,0,-6.9,.45,0,1.99),(317,0,-6.9,.45,0,1.99),(430,-.65,-6.8,.49,-.06,1.98),
 (490,-2.25,-5.65,.28,-.45,1.96),(554,-2.42,-5.4,.18,-.50,1.94),(606,.35,-6.4,.51,.0,2.0),
 (710,.35,sunpos.y,.63,0,2),(749,1.60,sunpos.y,.74,-.58,1.55),
 (840,1.72,sunpos.y,.72,-.42,1.65),(862,sunpos.x,sunpos.y,.37,0,2),(929,sunpos.x,sunpos.y,2.6,0,2),
 (966,sunpos.x,sunpos.y,4.0,0,2)]:
    pos=Vector((x,y,z))
    key(keylight,'location',f,pos)
    key(keylight,'rotation_euler',f,(Vector((tx,0,tz))-pos).to_track_quat('-Z','Y').to_euler())
for f,factor in [(1,1),(165,.63),(197,.17),(435,.19),(495,.71),(608,.68),(724,.42),(812,.43),(930,.49),(1060,.67),(1180,.40),(1396,.13)]:
    scene.frame_set(f)
    # World illumination supplies a cold, diffuse component, independent of the shadow key.
    bg=scene.world.node_tree.nodes['Background']
    key(bg.inputs[1],'default_value',f,.04*factor)
for f,col in [(1,(.70,.41,.19)),(200,(.065,.095,.29)),(430,(.07,.10,.29)),(495,(.42,.58,.82)),(725,(.13,.19,.29)),(930,(.19,.23,.33)),(1060,(.52,.39,.23)),(1260,(.55,.66,.82)),(1550,(.12,.17,.25))]:
    key(bg.inputs[0],'default_value',f,(*col,1))
for side in (-1,1):
    fire=lamp('火盆反光',(-2.5 if side<0 else 2.55,-1.60,.54),(side*2,0,2.7),'AREA',0,(1,.34,.095),.33)
    for f in range(140,500,6):
        t=max(0,min(1,(f-148)/51,(494-f)/53))
        key(fire.data,'energy',f,t*(4.6+1.4*sin(f*.39+side)+.7*sin(f*.97)))
    key(fire.data,'energy',499,0)
flash=lamp('柱廊 · 风暴冷闪',(2.7,-3.4,6.4),(0,0,3),'AREA',0,(.69,.81,1),2.5)
relief_receivers=bpy.data.collections.new('闪电受光 · 檐楣与柱廊')
for ob in stage.objects:
    if ob.name.startswith(('希腊凹槽立柱','战争浅浮雕','庞贝灰泥','金漆框','浮雕残金','柱座')):
        relief_receivers.objects.link(ob)
flash.light_linking.receiver_collection=relief_receivers
for c in (758,795,840):
    for j,p in [(-2,0),(-1,31),(0,115),(1,48),(2,0)]:key(flash.data,'energy',c+j,p)
rim=lamp('箭羽 · 侧逆金缘',(1.58,-.63,3.23),(1.93,-.02,2.98),'SPOT',0,(1,.73,.32),.06)
rim.data.spot_size=1.22;rim.data.spot_blend=.78
for f,h in [(1182,3.78),(1260,2.72),(1326,roman_light.z),(1380,roman_light.z),(1596,roman_light.z)]:
    vpos=(roman_light.x,roman_light.y,h)
    key(rome,'location',f,vpos)
    key(rome,'rotation_euler',f,(iron_target-Vector(vpos)).to_track_quat('-Z','Y').to_euler())

def dustgrain(name,material,first,last,loc,motion,diameter,stride=1):
    tetra=[(-.5,-.27,-.33),(.47,-.28,-.27),(.06,.54,-.24),(.04,.02,.62)]
    ob=mesh(name,[tuple(n*diameter for n in v) for v in tetra],[(0,2,1),(0,1,3),(1,2,3),(2,0,3)],debris)
    ob.data.materials.append(material)
    for j in sorted(set(range(0,last-first+1,stride))|{last-first}):key(ob,'location',first+j,motion(j))
    show(ob,first,last);return ob
for burst_at in (754,758,776,795,814,840):
    for j in range(23):
        start=burst_at+j%4;span=rng.randint(19,24)
        x=rng.uniform(-2.96,2.96);z=rng.uniform(3.74,3.93) if j%3 else rng.uniform(1.5,2.75)
        vx=rng.uniform(-.25,.25);vy=rng.uniform(.20,.39);end=span/24
        vz=(.002-z+4.905*end**2)/end
        def fall(k):
            t=k/24;return (x+vx*t,-.07-vy*t,z+vz*t-4.905*t*t)
        g=dustgrain('檐砂 · 震落',edge,start,start+span,(x,0,z),fall,rng.uniform(.0016,.0039))
        g['sand_start']=start;g['sand_end']=start+span
    # A localized veil falls with the fine grit and settles at contact.
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2)
    o=bpy.context.object;o.name='裂缝灰带';o.data.materials.append(chalk)
    x=rng.uniform(-2.4,2.4)
    for j in range(23):
        t=j/22;key(o,'location',burst_at+j,(x+.07*t,-.12-.16*t,3.69*(1-t*t)+.025))
    key(o,'scale',burst_at,(.28,.025,.045));key(o,'scale',burst_at+20,(.40,.06,.18));key(o,'scale',burst_at+22,(.35,.02,.012))
    show(o,burst_at,burst_at+22)
for ob in list(debris.objects):
    if 'land' not in ob:continue
    for c in (758,776,795,814,840):
        if ob['land']>=c or rng.random()>.18:continue
        height=rng.uniform(.004,.023)
        for j in range(5):key(ob,'delta_location',c+j,(0,0,height*4*(j/4)*(1-j/4)))
ember,eb=mat('风暴余烬',(.38,.085,.018));eb.inputs['Emission Color'].default_value=(1,.22,.033,1);eb.inputs['Emission Strength'].default_value=1.3
for first,last,n,material,wind,label in [(1,160,34,patina,.07,'暮金尘'),(465,603,70,edge,.16,'霜灰'),(630,954,85,ember,.72,'斜飞余烬'),(975,1176,90,sand,.55,'暮风尘沙')]:
    for i in range(n):
        f=rng.randint(first,last-24);span=rng.randint(18,24);x=rng.uniform(-3.8,3.8);y=rng.uniform(-.97,-.17);z=rng.uniform(.35,4.05)
        dustgrain(label,material,f,f+span,(x,y,z),lambda j:(x+wind*j/24,y-.025*j/24,z-.19*j/24),rng.uniform(.0015,.0038))

# Sub-pixel mineral motes drift through the finite beam for the entire shot.
drift_rng=random.Random(433)
for i in range(300):
    x=drift_rng.uniform(-3.55,3.35);y=drift_rng.uniform(-1.88,-.22);z=drift_rng.uniform(.22,3.96)
    phase=drift_rng.uniform(0,2*pi);velocity=drift_rng.uniform(.00010,.00042)
    def drift(j):
        return (x+velocity*j+.06*sin(j/195+phase),y+.036*sin(j/280+phase),z-.00010*j+.055*sin(j/234+phase))
    dustgrain('光束 · 慢漂微尘',edge,1,1596,(x,y,z),drift,drift_rng.uniform(.0012,.0028),72)

# Fine atmospheric scattering confined to the stage.
air=block('厅堂 · 空气微尘',(0,-1.117,2.12),(10,2.166,4.64),stone)
air.data.materials.clear()
haze=bpy.data.materials.new('尘光 · 局部散射');haze.use_nodes=True
out=haze.node_tree.nodes.get('Material Output');haze.node_tree.nodes.remove(haze.node_tree.nodes.get('Principled BSDF'))
v=node(haze,'ShaderNodeVolumeScatter');v.inputs['Anisotropy'].default_value=.68
tc=node(haze,'ShaderNodeTexCoord')
strata=node(haze,'ShaderNodeTexNoise');strata.inputs['Scale'].default_value=1.8;strata.inputs['Detail'].default_value=3.
wire(haze,tc.outputs['Object'],strata.inputs['Vector'])
density=remap(haze,strata.outputs['Fac'],.008,.016);density.node.clamp=True
density.node.inputs['From Min'].default_value=.35;density.node.inputs['From Max'].default_value=.75
wire(haze,density,v.inputs['Density'])
wire(haze,v.outputs[0],out.inputs['Volume']);air.data.materials.append(haze)
def accent(name,light,objects):
    targets=bpy.data.collections.new(name)
    for ob in objects:targets.objects.link(ob)
    light.light_linking.receiver_collection=targets

# Keep the key continuous over the painting, gilding, plinth and sand.
# Exterior plaster and columns receive the matching unoccluded light at low power.
outside=[o for o in stage.objects if o.name.startswith(('希腊凹槽立柱','柱座','庞贝灰泥','战争浅浮雕','浮雕残金'))]
interior=[o for o in scene.objects if o.type=='MESH' and o not in outside and army not in o.users_collection and props not in o.users_collection]
blockers=bpy.data.collections.new('投影遮光 · 舞台与演员')
for ob in scene.objects:
    if ob.type=='MESH':blockers.objects.link(ob)
for light in (keylight,rome):
    accent('主舞台受光 '+light.name,light,interior)
    light.light_linking.blocker_collection=blockers
architecture=bpy.data.collections.new('实体遮光 · 建筑')
for ob in stage.objects:architecture.objects.link(ob)
for light in [fill,rake,flash,*[o for o in lights.objects if o.name.startswith('火盆反光')]]:
    light.light_linking.blocker_collection=architecture
# Side light skims the paving at the procession's feet. The stage floor receives
# this broad source separately, so it cannot create a second figure on the wall.
foot=lamp('柱间侧光 · 石板',(-2.5,-3.8,3.15),(-.28,-.72,.03),'AREA',0,(1,.68,.36),1.65)
foot.data.shape='RECTANGLE';foot.data.size=3.5;foot.data.size_y=2.5;foot.data.spread=radians(135)
floor_objects=[o for o in stage.objects if o.name.startswith(('磨损石板','残铺石','沙地'))]
accent('石板与落石侧光',foot,[*floor_objects,*[o for o in debris.objects if 'land' in o]])
# The broad floor bounce can be occluded at the feet. Its receivers end at the
# riser, so this local contact shadow cannot double the wall projection.
foot.light_linking.blocker_collection=blockers
foot.data.cycles.max_bounces=0
for f,p,c in [(1,240,(1,.64,.32)),(150,255,(1,.66,.35)),(240,145,(1,.48,.26)),
              (416,170,(1,.70,.46)),(480,155,(.71,.81,1)),(605,118,(.66,.76,.91)),
              (800,205,(1,.75,.47)),(930,135,(.75,.82,1)),(1060,125,(.90,.70,.46)),
              (1210,120,(.55,.71,1)),(1380,152,(.55,.71,1)),(1548,150,(.55,.71,1)),(1596,20,(.55,.71,1))]:
    key(foot.data,'energy',f,p*.98);key(foot.data,'color',f,c)
base_energy=keylight.data.animation_data.action.fcurves.find('energy')
strength=.05*base_energy.evaluate(1)
flame=base_energy.modifiers.new('NOISE')
flame.scale=14.;flame.strength=strength;flame.use_restricted_range=True
flame.frame_start=1;flame.frame_end=310;flame.blend_in=8;flame.blend_out=16
accent('古彩石擦光',rake,[base,*shells.objects])
exterior_fill=lamp('外廊 · 微弱冷天光',(0,-4,5.6),(0,0,2),'AREA',14,(.68,.74,.85),5.8)
accent('柱廊受光',exterior_fill,outside)
exterior_fill.light_linking.blocker_collection=architecture

accent('破口断片',rim,[ob for ob in debris.objects if ob.get('zone')==5])
for f,p in [(831,0),(836,110),(840,140),(846,135),(858,110),(864,28),(1596,9)]:
    key(rim.data,'energy',f,p)

# Project only the reflected light from the game jewellery onto the textured
# tesserae. Wood and the unlit parts of the plate contribute almost no light.
for material in (paint,antique):
    nt=material.node_tree
    uv=node(material,'ShaderNodeTexCoord')
    mapping=node(material,'ShaderNodeMapping')
    mapping.inputs['Scale'].default_value=(2.03,4.44,1)
    mapping.inputs['Location'].default_value=(-.64,-.10,0)
    wire(material,uv.outputs['UV'],mapping.inputs['Vector'])
    plate=tex(material,MEDIA/'金银器反光.png')
    plate.extension='CLIP'
    wire(material,mapping.outputs['Vector'],plate.inputs['Vector'])
    base_bs=nt.nodes.get('Principled BSDF')
    # Reveal first the gold, then the silver, across successive sung words.
    sep=node(material,'ShaderNodeSeparateXYZ');wire(material,mapping.outputs['Vector'],sep.inputs[0])
    mask=node(material,'ShaderNodeMapRange');mask.clamp=True;mask.interpolation_type='SMOOTHERSTEP'
    wire(material,sep.outputs['X'],mask.inputs[0])
    mask.inputs['From Min'].default_value=.43;mask.inputs['From Max'].default_value=.56
    mask.inputs['To Min'].default_value=1
    for f,e in [(1,0),(345,0),(377,1),(478,1)]:key(mask.inputs['To Max'],'default_value',f,e)
    modulate=node(material,'ShaderNodeVectorMath');modulate.operation='SCALE'
    wire(material,plate.outputs['Color'],modulate.inputs[0]);wire(material,mask.outputs[0],modulate.inputs['Scale'])
    wire(material,modulate.outputs[0],base_bs.inputs['Emission Color'])
    strength=base_bs.inputs['Emission Strength']
    for f,e in [(1,0),(301,0),(327,.47),(352,.80),(378,.70),(403,.88),(427,.60),(452,.08),(478,0)]:
        key(strength,'default_value',f,e)

# Silver temple light follows the actual animated hair and the shadow projector.
# Bake its optical footprint on the mosaic; keep only fine streaks and let
# the stone under them remain visible. No second camera-visible actor is used.
hair=next(o for o in army.objects if o.get('source')=='roman_hair_grey_01')
uv_layer=hair.data.uv_layers.active
hair_vertices=np.array([v.co for v in hair.data.vertices])
hair_uv=np.column_stack((hair_vertices[:,1]*6,hair_vertices[:,2]*7))
footprint=mesh('霜光 · 鬓边发丝',hair_vertices.tolist(),
               [list(poly.vertices) for poly in hair.data.polygons],lights,hair_uv)
footprint.visible_shadow=False;footprint.visible_diffuse=False;footprint.visible_glossy=False
footprint.visible_transmission=False;footprint.visible_volume_scatter=False
silver=bpy.data.materials.new('斜霜 · 银丝');silver.use_nodes=True
silver.node_tree.nodes.clear()
out=node(silver,'ShaderNodeOutputMaterial');blend=node(silver,'ShaderNodeMixShader')
wire(silver,node(silver,'ShaderNodeBsdfTransparent').outputs[0],blend.inputs[1])
glow=node(silver,'ShaderNodeEmission');glow.inputs['Color'].default_value=(.65,.77,.89,1)
glow.inputs['Strength'].default_value=.79;wire(silver,glow.outputs[0],blend.inputs[2])
uvs=node(silver,'ShaderNodeTexCoord');stretch=node(silver,'ShaderNodeVectorMath');stretch.operation='MULTIPLY'
wire(silver,uvs.outputs['UV'],stretch.inputs[0]);stretch.inputs[1].default_value=(1.1,4.3,1)
noise=node(silver,'ShaderNodeTexNoise');noise.inputs['Scale'].default_value=12
wire(silver,stretch.outputs[0],noise.inputs[0])
strands=remap(silver,noise.outputs[0],0,.58)
strands.node.inputs['From Min'].default_value=.45;strands.node.inputs['From Max'].default_value=.75
fade=node(silver,'ShaderNodeMath');fade.operation='MULTIPLY';wire(silver,strands,fade.inputs[0])
for f,w in [(1,0),(449,0),(477,.19),(521,.45),(556,.52),(586,.30),(605,0)]:
    key(fade.inputs[1],'default_value',f,w)
wire(silver,fade.outputs[0],blend.inputs[0]);wire(silver,blend.outputs[0],out.inputs['Surface'])
footprint.data.materials.append(silver);show(footprint,449,605)
footprint.shape_key_add(name='原生鬓发')
for f in range(449,606,4):
    scene.frame_set(f);ev=hair.evaluated_get(bpy.context.evaluated_depsgraph_get())
    vs=np.array([ev.matrix_world@v.co for v in ev.data.vertices])
    l=np.array(keylight.location);depth=-.014+(vs[:,1]+1.34)*.001
    coords=l+(vs-l)*((depth-l[1])/(vs[:,1]-l[1]))[:,None]
    sk=footprint.shape_key_add(name='霜光 '+str(f));sk.data.foreach_set('co',coords.astype('f').ravel())
    for at,val in [(f-4,0),(f,1),(f+4,0)]:key(sk,'value',at,val)
# Absolute samples keep transitions between projected positions on the wall.
footprint.data.shape_keys.use_relative=False
for i,kb in enumerate(footprint.data.shape_keys.key_blocks):
    kb.interpolation='KEY_LINEAR'
    if i:key(footprint.data.shape_keys,'eval_time',449+(i-1)*4,kb.frame)
scene.frame_set(1)

# Grazing light carries attention from the young face to the jewellery,
# then returns along the same stone in moonlight as the companion disappears.
glance=lamp('灯烬 · 掠石',(-2.82,-1.8,3.48),(-1.85,0,2.46),'SPOT',0,(1,.70,.37),.08)
glance.data.spot_size=.66;glance.data.spot_blend=1.
accent('掠石受光',glance,[base,*shells.objects])
glance.light_linking.blocker_collection=architecture
for f,x,z,p,c in [(1,-1.85,2.46,22,(1,.67,.33)),(150,-1.65,2.23,12,(1,.55,.31)),
    (212,-.6,1.58,22,(1,.42,.19)),(307,.42,1.43,16,(1,.60,.27)),
    (361,.65,1.44,29,(1,.72,.32)),(425,.93,1.42,26,(.83,.88,1)),
    (462,-.74,2.05,18,(.58,.72,1)),(505,-1.73,2.43,29,(.66,.79,1)),
    (580,-1.83,2.48,17,(.62,.74,1)),(627,-1.83,2.48,0,(.62,.74,1))]:
    key(glance.data,'energy',f,p*.23);key(glance.data,'color',f,c)
    key(glance,'rotation_euler',f,(Vector((x,0,z))-glance.location).to_track_quat('-Z','Y').to_euler())

cam=object_in('摄影机 · 石壁长镜头',bpy.data.cameras.new('摄影机'),lights)
scene.camera=cam;cam.data.dof.use_dof=True
cam.data.clip_start=.022
# The audience and the wall share one optical axis for the full shot.
cam.data.lens=74.0;cam.data.dof.aperture_fstop=2.5
look=Vector((0,0,1.854));start=Vector((1.10,-15.98,1.99))
cam.rotation_euler=(look-start).to_track_quat('-Z','Y').to_euler()
for f,fraction in [(1,1.0),(1596,.9825)]:
    gaze=(look-start)*fraction
    key(cam,'location',f,look-gaze)
# Resolve focus from the final camera transform, including its Z-only impulse.
focus=cam.data.dof.driver_add('focus_distance').driver
for axis in 'xyz':
    var=focus.variables.new();var.name=axis;var.type='TRANSFORMS'
    target=var.targets[0];target.id=cam;target.transform_type='LOC_'+axis.upper()
    target.transform_space='WORLD_SPACE'
focus.expression='sqrt(x*x+y*y+(z-1.854)*(z-1.854))-0.035'
for fc in cam.animation_data.action.fcurves:
    for point in fc.keyframe_points:
        point.interpolation='SINE';point.easing='EASE_IN_OUT'
for cue in (758,795,840,1050):
    for j,factor in enumerate((0.,1.,-.63,.24,0.)):
        cam.delta_location.z=.004*factor
        cam.keyframe_insert(data_path='delta_location',index=2,frame=cue-1+j)
def setup(s):
    s.frame_start=1;s.frame_end=1596;s.render.fps=24
    s.render.resolution_x=1920;s.render.resolution_y=1080;s.render.resolution_percentage=100
    s.render.engine='CYCLES';s.cycles.device='GPU';s.cycles.samples=96
    s.cycles.use_denoising=True;s.cycles.denoiser='OPENIMAGEDENOISE'
    s.cycles.max_bounces=5;s.cycles.volume_bounces=1;s.cycles.volume_step_rate=1.5
    s.render.use_motion_blur=True;s.render.motion_blur_shutter=.25
    s.render.use_persistent_data=True;s.render.image_settings.color_mode='RGB'
    s.render.filepath=str(RT/'frames')+os.sep
    s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
    s.render.ffmpeg.audio_mixrate=48000
setup(scene)
for f,ev in [(1,-.68),(1550,-.68),(1574,-2.9),(1596,-15)]:
    key(scene.view_settings,'exposure',f,ev)
editor=bpy.data.scenes.new('总剪辑')
setup(editor)
# The VSE scene strip passes scene-linear pixels. Apply the animated final fade
# at the edit output too, so the two normal entry points agree.
for f,ev in [(1,-.68),(1550,-.68),(1574,-2.9),(1596,-15)]:key(editor.view_settings,'exposure',f,ev)
seq=editor.sequence_editor_create().strips
music=seq.new_sound('梦红楼 · 终章',str(MUSIC),1,1)
shot_strip=seq.new_scene('壁画与铁影 · 摄影机',scene,2,1)
for f,name in [(612,'木杆'),(750,'象鸣'),(795,'石裂'),(840,'石裂'),(876,'入沙'),(1190,'行军')]:
    strip=seq.new_sound(f'{f} · {name}',str(MEDIA/(name+'.wav')),3,f)
    if f==750:strip.frame_final_end=795
    if f==795:strip.volume=.70
for a in bpy.data.actions:
    if a.get('source_clip'):continue
    for layer in a.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    for k in curve.keyframe_points:
                        if curve.data_path.startswith('hide_'):k.interpolation='CONSTANT'
                        elif any(a.name.startswith('Z'+str(i)+' ') for i in range(1,7)) or a.name.startswith('eastern_arrow'):
                            k.interpolation='LINEAR'
                        else:
                            k.handle_left_type='AUTO_CLAMPED';k.handle_right_type='AUTO_CLAMPED'
scene.frame_set(1);editor.frame_set(1)
bpy.context.window.scene=editor
bpy.context.preferences.filepaths.save_version=0
bpy.ops.file.pack_all()
output=RT/'LookDev_阶段1底座.blend' if os.environ.get('MOSAIC_STEP')=='lookBase' else BLEND
bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
print('Built:',output,flush=True)
