"""从已核对的双阵工程另存放映工程。尺寸、音轨和总剪辑时钟保持一致。"""
from pathlib import Path
from math import radians
import sys
import bpy
import numpy as np
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from 共用 import ROOT,RT,MEDIA,configure
from 展映场务 import fcurves,keys,remove_curves
from 展映摄影 import keyed,clock,point_from
from 缓歌复剪 import prop
from 展映共用 import local_frame

BASE=ROOT/'壁画铁影·好了歌（双阵与灯塔）.blend'
OUT=ROOT/'壁画铁影·好了歌（石壁放映版）.blend'

def track(sc,owner,path,marks):
    remove_curves(owner,{path})
    keyed(sc,owner,path,marks)

def scale_keys(owner,path,factor):
    for fc in fcurves(owner):
        if fc.data_path!=path:continue
        for pt in fc.keyframe_points:
            pt.co.y*=factor
            pt.handle_left.y*=factor
            pt.handle_right.y*=factor
        fc.update()

def stone():
    for title,filename in [('复原彩石 · 细釉','放映_完整镶嵌.jpg'),('庞贝原画 · 彩石与哑光灰浆','放映_断口与灰泥.jpg')]:
        nt=bpy.data.materials[title].node_tree
        bs=nt.nodes['Principled BSDF']
        rgb=nt.nodes.new('ShaderNodeTexImage');rgb.image=bpy.data.images.load(str(MEDIA/filename),check_existing=True);rgb.image.pack()
        uv=nt.nodes['展映 · 石粒坐标'].outputs['UV']
        tex=nt.nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(MEDIA/'放映_同尺度石面.png'),check_existing=True)
        tex.image.colorspace_settings.name='Non-Color'
        if not tex.image.packed_file:tex.image.pack()
        for n in (tex,rgb):
            n.interpolation='Cubic';nt.links.new(uv,n.inputs['Vector'])
        bump=nt.nodes.new('ShaderNodeBump');bump.name='同一石床 · 石粒棱面'
        bump.inputs['Strength'].default_value=.36;bump.inputs['Distance'].default_value=.0019
        nt.links.new(tex.outputs[0],bump.inputs['Height']);nt.links.new(bump.outputs[0],bs.inputs['Normal'])
        nt.links.new(rgb.outputs[0],bs.inputs['Base Color'])
        glaze=nt.nodes.get('釉面粗糙范围')
        glaze.inputs['To Min'].default_value=.44;glaze.inputs['To Max'].default_value=.74
        if title.startswith('复原'):
            nt.links.new(glaze.outputs[0],bs.inputs['Roughness'])
        else:
            k=nt.nodes.get('Mix (Legacy).005')
            if k:nt.links.new(glaze.outputs[0],k.inputs[1])
        for link in list(bs.inputs['Specular IOR Level'].links):nt.links.remove(link)
        bs.inputs['Specular IOR Level'].default_value=.31

def lamps(sc):
    key=prop(sc,'展映 · 古代投影主灯')
    fill=prop(sc,'展映 · 天井漫反射');graze=prop(sc,'掠墙光')
    scale_keys(fill.data,'energy',.26);scale_keys(graze.data,'energy',.27)
    bg=next(n for n in sc.world.node_tree.nodes if n.type=='BACKGROUND')
    scale_keys(sc.world.node_tree,bg.inputs['Strength'].path_from_id('default_value'),.32)
    sc.cycles.diffuse_bounces=2
    loans=[o for o in sc.objects if o.type=='LIGHT' and o.name in ('缓歌 · 廊口借光','架内 · 骑像显出前的光','架内 · 透过木架的光')]
    # Same finite source size for all copies of the optical axis, including
    # the frames where light passes through the disappearing scaffold.
    size=[(0,14.5),(2.45,18),(5.3,26),(7.6,39),(10.2,47),(17.4,47),(23,50),(36,50),
          (42.2,53),(46,55),(51.1,48),(56,48),(61,50),(68.1,50),(70.9,80)]
    radius=[(0,.095),(10,.064),(17,.060),(22,.048),(28,.040),(36,.040),(38.4,.13),
            (41.25,.069),(43.9,.064),(47,.064),(49.8,.061),(52,.048),(57.8,.05),(59.5,.034),
            (64.5,.024),(68.4,.024),(70.85,.18)]
    for o in [key,*loans]:
        for path,marks in [('spot_size',[(t,radians(v)) for t,v in size]),('shadow_soft_size',radius)]:
            track(sc,o.data,path,marks)
        o.data.spot_blend=.86
    if sc.name.startswith('序曲'):
        cam=sc.camera
        for t,pos,look,lens in [(0,(-1.72,-4.16,2.74),(-1.38,0,2.34),88),(2.45,(-1.66,-4.30,2.70),(-1.36,0,2.31),80)]:
            keyed(sc,cam,'location',[(t,pos)])
            keyed(sc,cam,'rotation_euler',[(t,point_from(pos,look))])
            keyed(sc,cam.data.dof.focus_object,'location',[(t,look)])
            keyed(sc,cam.data,'lens',[(t,lens)])
        for t,aim in [(0,(-1.62,0,2.29)),(2.45,(-1.48,0,2.26)),(5.3,(-.4,0,2.22))]:
            f=clock(sc,t);p=Vector([fcurves(key).find('location',index=i).evaluate(f) for i in range(3)])
            keyed(sc,key,'rotation_euler',[(t,point_from(p,aim))])
    else:
        for t,pos,look in [(41.18,(-.55,-7.60,1.1),(.28,0,1.58)),(42.78,(1.58,-8.75,1.02),(.40,0,1.60)),
                           (44.10,(2.02,-8.94,1.0),(.61,0,1.64)),(46.0,(2.04,-8.95,1.04),(.72,0,1.64)),
                           (47.52,(1.21,-8.36,1.08),(.40,0,1.63)),(49.16,(-.55,-7.6,1.10),(.22,0,1.62))]:
            keyed(sc,key,'location',[(t,pos)])
            keyed(sc,key,'rotation_euler',[(t,point_from(pos,look))])
    # Camera response is identical across the prelude cut.
    sc.view_settings.look='AgX - Medium High Contrast'

def blocking(s):
    bier=s.objects['展映 · 王柩进场']
    bier.delta_rotation_euler.z=radians(-16)
    canopy=s.objects['华盖 · 木架']
    canopy.scale=(.85,.76,.87)
    # The hero and the near tusk keep their shared hit mark and landing.
    hero=next(o for o in s.objects if '象牙接触正文帧' in o)
    hit=int(hero['象牙接触正文帧']);land=int(hero['触地正文帧'])
    fc=fcurves(hero).find('location',index=2)
    for pt in fc.keyframe_points:
        u=(pt.co.x-hit)/(land-hit)
        if 0<u<1:
            dz=.86*4*u*(1-u)
            pt.co.y+=dz;pt.handle_left.y+=dz;pt.handle_right.y+=dz
    fc.update()
    elephant=s.objects['叙利亚战象']
    # Leave the two spear fronts clear on their first thrust. Ease back onto
    # the original approach well before the tusk reaches the first soldier.
    keys(s,elephant,'delta_location',[(40.5,(-1.35,0,0)),(42.60,(-1.35,0,0)),(43.30,(-.92,0,0)),(44.12,(0,0,0)),(48.9,(0,0,0))])
    finial=s.objects['帝国 · 展翼金鹰铸件'];finial.rotation_euler.z=0
    # Open the two outer vanes of the existing game casting. The claw, perch
    # and socket keep their native dimensions and position on the staff.
    for v in finial.data.vertices:
        x,y,z=v.co
        f=np.clip((abs(x)-.075)/.13,0,1)*np.clip((z-.37)/.14,0,1)
        v.co.x=x*(1+.43*f)
        v.co.z=z+.058*f
    finial.data.update()
    for row in range(4):
        for file in range(6):
            unit=s.objects[f'展映 · 枪阵 {row+1}排{file+1}列']
            if unit==hero:continue
            curve=fcurves(unit).find('location',index=0)
            sign=1 if row<2 else -1
            spread=sign*(.18*(5-file)+.29*(row%2))
            for pt in curve.keyframe_points:
                pt.co.y+=spread;pt.handle_left.y+=spread;pt.handle_right.y+=spread
            curve.update()
    powder=prop(s,'松雪外层')
    for bank,factor in ((powder,1.18),(prop(s,'附着雪壳 · 压实'),1.24)):
        shape=bank.data.shape_keys.key_blocks
        dry=np.empty(len(shape[0].data)*3,'f');wet=np.empty_like(dry)
        shape[0].data.foreach_get('co',dry);shape[1].data.foreach_get('co',wet)
        dry=dry.reshape(-1,3);wet=wet.reshape(-1,3)
        wet[:,2]=dry[:,2]+(wet[:,2]-dry[:,2])*factor
        shape[1].data.foreach_set('co',wet.ravel())

    volume=next(n for n in powder.data.materials[0].node_tree.nodes if n.type=='VOLUME_ABSORPTION')
    volume.inputs['Density'].default_value=20.5
    # Individual crystals clump in the near air rather than making a repeated six-point outline.
    seed=prop(s,'风雪实例 · 冰花团')
    for v in seed.data.vertices:
        x,y,z=v.co
        v.co.x=x*(.86+.15*np.sin(z*4.2+1.2))+.17*z
        v.co.z=z*(.83+.16*np.sin(x*5+.55))
    seed.data.update()

def main():
    assert Path(bpy.data.filepath).resolve()==BASE
    configure()
    for sc in bpy.data.scenes:
        sc.render.filepath=str(RT/'frames'/'石壁放映'/'####')
    stone()
    s=bpy.data.scenes['壁画与铁影']
    for sc in (bpy.data.scenes['序曲 · 完整壁画'],s):
        bpy.context.window.scene=sc;lamps(sc)
    blocking(s)
    for sc in bpy.data.scenes:sc.frame_set(1)
    bpy.context.window.scene=bpy.data.scenes['总剪辑']
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT),compress=True)
    print('PRINT_MASTER',OUT,flush=True)

if __name__=='__main__':main()
