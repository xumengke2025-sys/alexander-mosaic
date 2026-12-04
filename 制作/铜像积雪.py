"""Snow banks attached to the sculpture. Their only visible effect is occlusion."""
import bpy
import numpy as np
from PIL import Image
from 共用 import MEDIA

def landing_flakes(scene,figure,light,supports,curve):
    """Wind-blown clumps lose height, touch a real shelf and settle into it."""
    from 终章调度 import object_at,cast,periods
    rng=np.random.default_rng(8217)
    mesh=bpy.data.meshes.new('松雪团 · 投影外形')
    outline=[(1.,0.),(.71,.40),(.27,.59),(-.15,.53),(-.49,.62),
             (-.91,.24),(-1.,-.10),(-.56,-.45),(-.12,-.58),(.50,-.42)]
    mesh.from_pydata([(x,0,z) for x,z in outline],[],[tuple(range(len(outline)))])
    for i in range(105):
        shelf=supports[i%len(supports)]
        x,z,height=shelf[rng.integers(len(shelf))]
        end=int(rng.triangular(465,563,644));flight=int(rng.integers(12,27))
        radius=rng.uniform(.012,.026)
        contact=z+height*curve.evaluate(end)
        rise=rng.uniform(.32,.88);drift=rng.uniform(.05,.25)
        flake=object_at(scene,'雪团 · 贴到铸件',mesh);flake.parent=figure;cast(flake,light)
        flake.rotation_euler.y=rng.uniform(-.55,.55)
        for f,xx,zz,sx,sz in [
                (end-flight,x-drift,contact+rise,.45,.48),
                (end-flight//2,x-drift*.34,contact+rise*.52,1,1),
                (end,x,contact+radius*.40,1,1),
                (end+4,x,contact+radius*.20,1.18,.70),
                (end+14,x,contact-radius*.30,1.28,.36)]:
            flake.location=(xx,0,zz);flake.scale=(radius*sx,radius,radius*sz)
            flake.keyframe_insert(data_path='location',frame=f)
            flake.keyframe_insert(data_path='scale',frame=f)
        periods(flake,[(end-flight,794)])

def build(scene,figure,mask,pitch,light):
    from 终章调度 import object_at,cast,periods
    with Image.open(MEDIA/'骑像_素铜.png') as im:
        left,top,right,bottom=im.getchannel('A').point(lambda v:255 if v>127 else 0).getbbox()
    with Image.open(MEDIA/'骑像_积雪.png') as im:
        snowy=np.asarray(im.getchannel('A'))>127
    h,w=mask.shape
    # Reference windows in the original 1536 x 1024 source. Side walls, the
    # horse's belly and the rider's nose do not support a shelf.
    ledges=[('发冠',486,623,35,146,.142),('肩甲',375,531,149,271,.180),
            ('披风',267,406,270,395,.084),('马鬃',680,863,74,249,.172),
            ('马首',881,1015,98,213,.065),('马背',177,377,451,498,.150),
            ('抬起的前膝',991,1118,475,565,.115),('矛杆',969,1397,385,429,.058)]
    heights=[];verts=[];full=[];faces=[];materials=[];supports=[]
    upper_edges=mask & ~np.pad(mask[:-1],((1,0),(0,0)))
    for label,x0,x1,y0,y1,peak in ledges:
        i0,i1=[round((q-left)*w/(right-left)) for q in (x0,x1)]
        j0,j1=[round((q-top)*h/(bottom-top)) for q in (y0,y1)]
        j0=max(0,j0);j1=min(h,j1)
        xs=np.arange(i0,i1+1)
        band=upper_edges[j0:j1,xs]
        rows=band.argmax(axis=0)+j0
        valid=band.any(axis=0)
        breaks=np.flatnonzero(np.diff(np.r_[False,valid,False])).reshape(-1,2)
        for begin,end in breaks:
            if end-begin<6:continue
            ii=xs[begin:end];rr=rows[begin:end]
            # Split at a gap (e.g. the space behind an ear). Snow must not bridge air.
            jumps=np.r_[0,np.flatnonzero(abs(np.diff(rr))>10)+1,len(rr)]
            for a,b in zip(jumps,jumps[1:]):
                if b-a<6:continue
                ix=ii[a:b];z=(h-rr[a:b])*pitch;n=len(ix)
                kernel=np.exp(-.5*(np.arange(-12,13)/5.)**2);kernel/=kernel.sum()
                smooth=np.convolve(np.pad(z,(12,12),mode='edge'),kernel,mode='valid')
                originals=np.rint(left+(ix+.5)*(right-left)/w).astype(int)
                dry_y=top+(h-z/pitch)*(bottom-top)/h
                excess=[]
                for px,py in zip(originals,dry_y):
                    lo=max(0,int(py)-34);hi=min(bottom,int(py)+4)
                    hits=np.flatnonzero(snowy[lo:hi,px])
                    excess.append(max(0,py-lo-hits[0])*2.33/(bottom-top) if len(hits) else 0.)
                t=np.linspace(0,1,n)
                taper=np.sin(np.pi*t)**.68
                hummocks=.89+.12*np.sin(7*t+.4)+.07*np.sin(17*t+.8)
                loft=np.clip(smooth-z+peak*hummocks+.15*np.minimum(excess,.055),.001,peak*1.15)*taper
                heights.append((label,float(max(loft))))
                columns=(ix+.5-w*.405)*pitch
                if n>=18:
                    supports.append([(x,base,depth) for x,base,depth in zip(columns,z,loft) if depth>peak*.35])
                # Packed snow blocks the lamp. The loose outside of a drift
                # transmits part of it, revealing the shelf within the cast shadow.
                for layer in (0,1):
                    offset=len(verts)
                    for k,(X,base,height) in enumerate(zip(columns,z,loft)):
                        fraction=(.35+.075*np.sin(11*t[k])) if layer==0 else 1.
                        depth=height*fraction
                        for side in (-1.,-.65,0.,.65,1.):
                            verts.append((X,0.,base-.0015))
                            full.append((X,side*depth*.46,base-.0015+depth*max(0,1-side*side)**.58))
                        if k:
                            j=offset+5*k
                            for m in range(4):
                                faces.append((j-5+m,j-4+m,j+1+m,j+m));materials.append(layer)
        if not any(name==label for name,_ in heights):raise ValueError(('无可承雪表面',label))
    mesh=bpy.data.meshes.new('铸件上缘 · 堆雪剖面');mesh.from_pydata(verts,[],faces);mesh.update()
    mesh.materials.append(bpy.data.materials.new('压实雪 · 遮光内层'))
    loose=bpy.data.materials.new('浮雪 · 漫透外层');loose.use_nodes=True
    tr=loose.node_tree.nodes.new('ShaderNodeBsdfTransparent')
    tr.inputs['Color'].default_value=(.69,.69,.69,1)
    loose.node_tree.links.new(tr.outputs[0],loose.node_tree.nodes['Material Output'].inputs['Surface'])
    mesh.materials.append(loose);mesh.polygons.foreach_set('material_index',np.asarray(materials,dtype=np.int32))
    bank=object_at(scene,'骑像 · 积雪遮光厚度',mesh);bank.parent=figure;cast(bank,light)
    bank.shape_key_add(name='素铜轮廓');snow=bank.shape_key_add(name='实物积厚')
    for p,co in zip(snow.data,full):p.co=co
    for f,v in [(1,0),(465,0),(483,.06),(515,.36),(536,.43),(553,.47),
                (586,.79),(618,.94),(647,1.),(794,1.),(957,0)]:
        snow.value=v;snow.keyframe_insert(data_path='value',frame=f)
    curve=snow.id_data.animation_data.action.fcurves.find(snow.path_from_id('value'))
    for pt in curve.keyframe_points:pt.handle_left_type=pt.handle_right_type='AUTO_CLAMPED'
    landing_flakes(scene,figure,light,[s for s in supports if s],curve)
    periods(bank,[(450,795)])
    for label,val in heights:bank[label+'最高厘米']=round(max(bank.get(label+'最高厘米',0),val*100),2)
    return bank
