"""Cut the ImageGen profile into an opaque light flag. Only the receiving stone is filmed."""
import numpy as np
import bpy
from PIL import Image, ImageFilter
from mathutils import Vector
from 共用 import MEDIA

def cut_profile(figure):
    source=MEDIA/'骑像_素铜.png'
    master=bpy.data.images.load(str(source),check_existing=True);master.use_fake_user=True;master.pack()
    with Image.open(source) as im:
        if im.mode!='RGBA':raise ValueError('骑像遮光原片缺少透明通道')
        alpha=im.getchannel('A')
        alpha=alpha.crop(alpha.point(lambda a:255 if a>127 else 0).getbbox())
        alpha.thumbnail((1120,780),Image.Resampling.LANCZOS)
        # Fine engraved marks inside the armour cannot transmit a beam of light.
        closed=alpha.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.MinFilter(15))
        profile=np.array(alpha)>120
        rows,cols=np.indices(profile.shape)
        solid=(cols>profile.shape[1]*.29)&(cols<profile.shape[1]*.47)&(rows<profile.shape[0]*.57)
        profile[solid]=np.array(closed)[solid]>120
    h,w=profile.shape
    pitch=2.33/h
    verts=[];faces=[];reveal=[]
    for row,mask in enumerate(profile):
        edges=np.flatnonzero(np.diff(np.r_[False,mask,False]))
        for a,b in edges.reshape(-1,2):
            # Centre the horse and rider on the plinth, allowing the spear to extend right.
            l,r=(a-w*.405)*pitch,(b-w*.405)*pitch
            bottom=(h-row-1)*pitch;top=bottom+pitch;k=len(verts)
            verts.extend([(l,0,bottom),(r,0,bottom),(r,0,top),(l,0,top)])
            faces.append((k,k+1,k+2,k+3))
            reveal.append(315+round((h-row-1)/(h-1)*89))
    mesh=bpy.data.meshes.new('亚历山大 · 实心透雕片');mesh.from_pydata(verts,[],faces);mesh.update()
    figure.data=mesh;figure['遮光原片']=source.name
    figure['工艺']='原画侧姿，经透明通道切成实心遮光片'
    return profile,pitch,reveal

def snow_on_profile(scene,figure,mask,pitch,light):
    from 终章调度 import object_at,cast,animate
    # Snow adds a few centimetres to the outline where a vertical flake can land.
    # Its shadow has the same illumination as the horse underneath it.
    h,w=mask.shape
    verts=[];faces=[]
    for x in range(w-1):
        if not .07*w<x<.76*w or not mask[:,x].any() or not mask[:,x+1].any():continue
        a=int(mask[:,x].argmax());b=int(mask[:,x+1].argmax())
        if abs(a-b)>3:continue
        z1=(h-a)*pitch;z2=(h-b)*pitch
        X=(x-w*.405)*pitch
        loft=.022+.012*np.sin(x*.072)+.006*np.cos(x*.33)
        i=len(verts)
        verts.extend([(X,0,z1-.004),(X+pitch,0,z2-.004),(X+pitch,0,z2+loft),(X,0,z1+loft)])
        faces.append((i,i+1,i+2,i+3))
    mesh=bpy.data.meshes.new('落在鬓发、鬃毛和枪杆上的雪');mesh.from_pydata(verts,[],faces);mesh.update()
    layer=object_at(scene,'骑像 · 积雪遮光厚度',mesh);layer.parent=figure
    cast(layer,light);layer.shape_key_add(name='积雪')
    bare=layer.shape_key_add(name='消融')
    for j in range(0,len(verts),4):
        bare.data[j+2].co.z=verts[j+1][2];bare.data[j+3].co.z=verts[j][2]
    for frame,amount in [(1,1.),(466,1.),(536,.74),(630,.26),(690,0.),(740,0.),(810,1.)]:
        bare.value=amount;bare.keyframe_insert(data_path='value',frame=frame)
    from 终章调度 import periods
    periods(layer,[(466,809)])
    return layer

def steps(scene,spot,key,foot):
    from 终章调度 import object_at,periods
    floor=next(o for o in scene.objects if o.name.startswith('磨损石板'))
    for name,depth,height in [('前踏步',.62,.088),('檐下踏步',.32,.17)]:
        profile=[(-depth,0),(-depth,height-.012),(-depth+.016,height),(.035,height),(.035,0)]
        verts=[(x,y,z) for x in (-3.28,3.28) for y,z in profile]
        faces=[(4,3,2,1,0),(5,6,7,8,9)]+[(i,(i+1)%5,5+(i+1)%5,5+i) for i in range(5)]
        mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.materials.append(floor.data.materials[0])
        ob=object_at(scene,name,mesh)
        # Put it in the stage collection too, so the introductory shot snapshots it.
        stage=bpy.data.collections['01 · 石室、沙地与底坯'];stage.objects.link(ob)
        for lamp in (spot,key,foot):
            for c in (lamp.light_linking.receiver_collection,lamp.light_linking.blocker_collection):
                if c and ob.name not in c.objects:c.objects.link(ob)
    rng=np.random.default_rng(6712)
    verts=[];faces=[];centres=[]
    for i in range(210):
        x=rng.uniform(-3.23,3.23)
        y,z=((-rng.uniform(.05,.285),.1705) if i%2 else (-rng.uniform(.34,.595),.0885))
        radius=rng.uniform(.025,.165);depth=rng.uniform(.018,.054)
        j=len(verts);verts.append((x,y,z+rng.uniform(.003,.014)));centres.append((x,y,z))
        for k in range(10):
            a=2*np.pi*k/10;r=rng.uniform(.72,1.25)
            verts.append((x+r*radius*np.cos(a),y+r*depth*np.sin(a),z))
            centres.append((x,y,z))
            faces.append((j,j+1+k,j+1+(k+1)%10))
    mesh=bpy.data.meshes.new('阶沿 · 积雪');mesh.from_pydata(verts,[],faces);mesh.update()
    mesh.polygons.foreach_set('use_smooth',np.ones(len(faces),bool))
    cap=object_at(scene,'石阶缝 · 局部积雪',mesh);cap.visible_shadow=False
    mat=bpy.data.materials.new('阶沿薄雪');mat.diffuse_color=(.72,.79,.82,1);mesh.materials.append(mat)
    for lamp in (spot,key,foot):
        col=lamp.light_linking.receiver_collection
        if col and cap.name not in col.objects:col.objects.link(cap)
    cap.shape_key_add(name='积满');start=cap.shape_key_add(name='初雪')
    for i,p in enumerate(centres):start.data[i].co=p
    for f,v in [(466,1.),(530,.80),(620,.40),(692,0.),(735,.10),(798,1.)]:
        start.value=v;start.keyframe_insert(data_path='value',frame=f)
    periods(cap,[(466,798)])
