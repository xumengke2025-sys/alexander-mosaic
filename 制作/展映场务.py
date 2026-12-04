"""Physical stage props and common animation controls for the exhibition cut."""
from math import pi,cos,sin
import bpy
from mathutils import Vector
from 展映共用 import local_frame


def collection(scene,name):
    coll=bpy.data.collections.new(name)
    scene.collection.children.link(coll)
    return coll


def object_in(coll,name,data=None,parent=None):
    ob=bpy.data.objects.new(name,data);coll.objects.link(ob);ob.parent=parent
    return ob


def mesh(coll,name,verts,faces,parent=None,shadow=True):
    data=bpy.data.meshes.new(name);data.from_pydata(verts,[],faces);data.update()
    ob=object_in(coll,name,data,parent)
    if shadow:caster(ob)
    return ob


def caster(ob):
    for ray in ('camera','diffuse','glossy','transmission','volume_scatter'):
        setattr(ob,'visible_'+ray,False)
    ob.visible_shadow=True
    return ob


def fcurves(owner):
    a=owner.id_data.animation_data
    if not a or not a.action:return ()
    strip=a.action.layers[0].strips[0]
    return strip.channelbag(a.action_slot).fcurves


def remove_curves(owner,paths):
    anim=owner.animation_data
    if not anim or not anim.action:return
    if anim.action.users>1:anim.action=anim.action.copy()
    curves=fcurves(owner)
    for fc in list(curves):
        if fc.data_path in paths:curves.remove(fc)


def keyframes(owner,path,marks):
    for f,value in marks:
        setattr(owner,path,value);owner.keyframe_insert(data_path=path,frame=f)
    owner_id=owner.id_data
    full_path=path if owner==owner_id else owner.path_from_id(path)
    for fc in fcurves(owner):
        if fc.data_path!=full_path:continue
        for pt in fc.keyframe_points:
            pt.interpolation='BEZIER';pt.handle_left_type=pt.handle_right_type='AUTO_CLAMPED'


def keys(scene,owner,path,marks):
    keyframes(owner,path,[(local_frame(scene,t),v) for t,v in marks])


def visible(scene,ob,a,b):
    start,end=local_frame(scene,a),local_frame(scene,b)
    for field in ('hide_viewport','hide_render'):
        remove_curves(ob,{field})
        for f,value in sorted({1:True,max(1,start):False,end+1:True}.items()):
            setattr(ob,field,value);ob.keyframe_insert(data_path=field,frame=f)
        for p in fcurves(ob).find(field).keyframe_points:p.interpolation='CONSTANT'


def retired(ob):
    remove_curves(ob,{'hide_render','hide_viewport'});ob.hide_render=True;ob.hide_viewport=True


def solids(ob):
    return [a for a in [ob,*ob.children_recursive] if a.type in ('MESH','CURVE','VOLUME')]


def tube(coll,name,a,b,r,parent=None,r2=None,n=12):
    a,b=Vector(a),Vector(b);axis=(b-a).normalized()
    u=axis.orthogonal().normalized();v=axis.cross(u).normalized()
    verts=[tuple(pt+rad*(cos(2*pi*i/n)*u+sin(2*pi*i/n)*v)) for pt,rad in [(a,r),(b,r if r2 is None else r2)] for i in range(n)]
    faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    faces.extend((i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n))
    return mesh(coll,name,verts,faces,parent)


def oval(coll,name,rx,ry,h,parent=None,n=32):
    verts=[(rx*cos(2*pi*i/n),ry*sin(2*pi*i/n),z) for z in (-h/2,h/2) for i in range(n)]
    faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    return mesh(coll,name,verts,faces,parent)
