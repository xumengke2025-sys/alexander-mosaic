"""Render the approved performance and its instrumental prologue, with resumable frames."""
import bpy
import json
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from 共用 import ROOT, RT, CHECK, configure, digest
from PIL import Image, ImageDraw, ImageFont

edit=bpy.data.scenes['总剪辑']
shot=bpy.data.scenes['壁画与铁影']
intro=bpy.data.scenes['序曲 · 完整壁画']
project=Path(bpy.data.filepath)
tag=digest(project)
total=edit.frame_end
assert project.name=='壁画铁影·十秒序曲与终章.blend' and total==1836
gpu=configure()
bpy.context.window.scene=edit
assert all(s.render.resolution_percentage==100 and s.cycles.samples==128 for s in [edit,intro,shot])
folder=RT/'frames'/('序曲终章_'+tag[:12]);folder.mkdir(exist_ok=True)
assert folder.resolve().drive.upper()=='D:'
def space():
    if shutil.disk_usage(folder).free<2*1024**3:raise OSError('D 盘可用空间不足')
def valid(path,size=(1920,1080)):
    if not path.is_file():return False
    try:
        with Image.open(path) as im:
            im.load()
            return im.mode=='RGB' and im.size==size
    except (OSError,ValueError):return False

mode=os.environ['MOSAIC_MODE']
if mode=='proof':
    target=RT/'preview'/('序曲转场_'+tag[:12]);target.mkdir(exist_ok=True)
    for s in (edit,shot,intro):
        s.render.resolution_percentage=25;s.cycles.samples=6;s.cycles.adaptive_min_samples=2
    cuts=[[1,44,79,120,169,216,240,241,255],
          [378,391,412,482,532,545,562,659,720],
          [769,800,825,846,860,899,1039,1093,1103],
          [1106,1118,1134,1197,1206,1270,1348,1350,1435],
          [1530,1590,1620,1644,1760,1788,1800,1824,1836]]
    if shot.get('导演终版'):
        cuts=[[1,169,240,300,345,378,410,440,462],
              [479,501,536,570,595,628,651,682,709],
              [735,790,845,910,960,989,1004,1021,1035],
              [1056,1067,1080,1120,1144,1164,1175,1192,1210],
              [1240,1280,1360,1425,1490,1550,1619,1770,1836]]
    font=ImageFont.truetype('C:/Windows/Fonts/consola.ttf',15)
    board=Image.new('RGB',(9*280,5*176),(16,16,16));draw=ImageDraw.Draw(board)
    for row,frames in enumerate(cuts):
        for col,f in enumerate(frames):
            dest=target/f'{f:04}.jpg'
            if not valid(dest,(480,270)):
                space();edit.frame_set(f);edit.render.filepath=str(dest)
                edit.render.image_settings.file_format='JPEG';edit.render.image_settings.quality=93
                bpy.ops.render.render(write_still=True,scene=edit.name)
            assert valid(dest,(480,270))
            with Image.open(dest) as im:board.paste(im.resize((280,157),Image.Resampling.LANCZOS),(col*280,row*176))
            draw.text((col*280+5,row*176+157),f'F{f:04}',font=font,fill='white')
            if f==1:assert dest.resolve().drive.upper()=='D:'
    board.save(target/'转场连续性.jpg',quality=94)
    print('PROOF',target,flush=True)
elif mode=='stage':
    target=RT/'preview'/('逐幕取景_'+tag[:12]);target.mkdir(exist_ok=True)
    for sc in (edit,shot,intro):
        sc.render.resolution_percentage=50
        sc.cycles.samples=16;sc.cycles.adaptive_min_samples=3
    edit.render.image_settings.file_format='JPEG';edit.render.image_settings.quality=95
    for f in (1,340,456,480,540,609,677,840,1058,1184,1390,1619):
        dest=target/f'{f:04}.jpg'
        if not valid(dest,(960,540)):
            space();edit.frame_set(f);edit.render.filepath=str(dest)
            bpy.ops.render.render(write_still=True,scene=edit.name)
        assert dest.resolve().drive.upper()=='D:' and valid(dest,(960,540))
elif mode=='snow':
    import numpy as np
    target=RT/'preview'/('轮廓积雪_'+tag[:12]);target.mkdir(exist_ok=True)
    for sc in (edit,shot,intro):
        sc.render.resolution_percentage=70;sc.cycles.samples=48;sc.cycles.adaptive_min_samples=4
    edit.render.image_settings.file_format='PNG';edit.render.image_settings.color_mode='RGB'
    bank=shot.objects['骑像 · 积雪遮光厚度'];keys=bank.data.shape_keys
    for f,name in [(701,'01_初雪前'),(753,'02_轻积'),(822,'03_渐厚'),(929,'04_成霜'),(929,'05_同帧去除雕像积雪')]:
        if name.startswith('05'):
            keys.animation_data_clear();keys.key_blocks['实物积厚'].value=0.
            for ob in shot.objects:
                if ob.name.startswith('雪团 · 贴到铸件'):
                    ob.animation_data_clear();ob.hide_render=True
        space();edit.frame_set(f);dest=target/(name+'.png');edit.render.filepath=str(dest)
        if not valid(dest,(1344,756)):
            bpy.ops.render.render(write_still=True,scene=edit.name)
        assert dest.resolve().drive.upper()=='D:' and valid(dest,(1344,756))
    with Image.open(target/'04_成霜.png') as im,Image.open(target/'05_同帧去除雕像积雪.png') as ref:
        delta=(np.array(ref,dtype=float)-np.array(im,dtype=float)).mean(axis=2)
    area=delta[58:530,212:1150]
    dark=int((area>15).sum());bright=int((area< -15).sum())
    assert dark>900 and dark>4*max(bright,1),('加雪后墙上遮光应增加',dark,bright)
    with Image.open(target/'04_成霜.png') as im,Image.open(target/'05_同帧去除雕像积雪.png') as ref:
        def luminance(image):
            return np.asarray(image.resize((672,378),Image.Resampling.LANCZOS).convert('L'),dtype=float)
        small=luminance(ref)-luminance(im)
    # Screen rectangles on the locked winter composition at 672 px wide.
    bands={}
    for name,(x,y,xx,yy),minimum in [('发顶',(286,28,334,86),6),('肩甲',(247,75,296,126),6),
                                      ('马鬃',(351,39,418,107),7),('矛杆',(486,153,573,180),3)]:
        thickness=(small[y:yy,x:xx]>13).sum(axis=0)
        bands[name]=round(float(np.percentile(thickness,85)),1)
        assert bands[name]>=minimum,('缩小至672像素时看不清积厚',name,bands[name])
    report={'同机位同光同一帧':929,'仅去除实体积雪后恢复受光的墙面像素数':dark,
            '672像素宽画面新增影带厚度P85像素':bands,
            '反向亮度差超过15级的像素数':bright,'部位最高积厚厘米':{k:bank[k] for k in bank.keys() if k.endswith('厘米')}}
    (target/'同帧遮光实测.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),'utf8')
    print('SNOW_PROFILE',report,flush=True)
elif mode=='snowclip':
    from 共用 import FFDIR,MEDIA
    import subprocess
    target=RT/'preview'/('轮廓积雪_'+tag[:12])/'连续帧';target.mkdir(parents=True,exist_ok=True)
    for sc in (edit,shot,intro):
        sc.render.resolution_percentage=50;sc.cycles.samples=12;sc.cycles.adaptive_min_samples=3
        sc.cycles.adaptive_threshold=.10;sc.render.use_motion_blur=False
    edit.render.image_settings.file_format='JPEG';edit.render.image_settings.quality=93
    a,b=685,936
    def still(f):
        dest=target/f'{f:04}.jpg'
        space();edit.frame_set(f);edit.render.filepath=str(dest)
        bpy.ops.render.render(write_still=True,scene=edit.name)
        assert dest.resolve().drive.upper()=='D:' and valid(dest,(960,540))
    if not valid(target/f'{a:04}.jpg',(960,540)):still(a)
    assert (target/f'{a:04}.jpg').resolve().drive.upper()=='D:'
    edit.render.filepath=str(target/'####');edit.render.use_overwrite=False;edit.frame_start=a+1;edit.frame_end=b
    bpy.ops.render.render(animation=True,scene=edit.name)
    assert all(valid(target/f'{f:04}.jpg',(960,540)) for f in range(a,b+1))
    name=CHECK/'两鬓成霜·雪层渐厚（原唱）.mp4';tmp=target/'审片.writing.mp4'
    ff=str(FFDIR/'ffmpeg.exe')
    subprocess.run([ff,'-v','error','-y','-nostdin','-framerate','24','-start_number',str(a),'-i',str(target/'%04d.jpg'),
        '-ss',str((a-1)/24),'-i',str(MEDIA/'梦红楼_十秒器乐前奏与终章.wav'),'-map','0:v','-map','1:a',
        '-t',str((b-a+1)/24),'-c:v','libx264','-crf','16','-threads','4','-pix_fmt','yuv420p',
        '-c:a','aac','-b:a','256k','-movflags','+faststart',str(tmp)],check=True)
    subprocess.run([ff,'-v','error','-xerror','-i',str(tmp),'-f','null','-'],check=True)
    tmp.replace(name);print('SNOW_CLIP',name,flush=True)
elif mode=='shadow':
    import numpy as np
    target=RT/'preview'/('实物投影_'+tag[:12]);target.mkdir(exist_ok=True)
    for sc in (edit,shot,intro):
        sc.cycles.samples=48;sc.cycles.adaptive_min_samples=4
    edit.render.image_settings.file_format='PNG';edit.render.image_settings.color_mode='RGB'
    def still(frame,name):
        dest=target/(name+'.png')
        space();edit.frame_set(frame);edit.render.filepath=str(dest)
        bpy.ops.render.render(write_still=True,scene=edit.name)
        assert dest.resolve().drive.upper()=='D:' and valid(dest)
        return dest
    snowy=still(840,'两鬓成霜_实物投影')
    still(700,'脚手架拆毕_实物投影')
    pool=shot.objects['王像 · 檐下反射'].light_linking.blocker_collection
    removed=[o for o in pool.objects if o.name.startswith(('纪念像 · 完整体','纪念像 · 基座','骑像基座','骑像 · 积雪遮光'))]
    for ob in removed:pool.objects.unlink(ob)
    bare=still(840,'同灯位_抽走遮光片与底座')
    with Image.open(snowy) as im,Image.open(bare) as ref:
        a=np.array(im,dtype=float).mean(axis=2);b=np.array(ref,dtype=float).mean(axis=2)
    delta=b-a
    data={}
    for name,low,high in [('墙身',.12,.68),('框及踏步',.745,.851),('地面',.853,.96)]:
        yy=slice(int(1080*low),int(1080*high));xx=slice(200,1600)
        core=delta[yy,xx]>14
        data[name]={'差异像素数':int(core.sum()),'暗区亮度占原受光面比例':round(float(np.median(
            a[yy,xx][core]/np.maximum(b[yy,xx][core],1))),3)}
        assert core.sum()>550,(name,core.sum())
    (target/'抽片实测.json').write_text(json.dumps(data,indent=2,ensure_ascii=False),'utf8')
    print('SHADOW_PROOF',data,flush=True)
elif mode=='portrait':
    target=RT/'preview'/('骑像取姿_'+tag[:12]);target.mkdir(exist_ok=True)
    edit.render.image_settings.file_format='PNG';edit.render.image_settings.color_mode='RGB'
    for f in (686,904):
        dest=target/f'{f:04}.png'
        if not valid(dest):
            space();edit.frame_set(f);edit.render.filepath=str(dest)
            bpy.ops.render.render(write_still=True,scene=edit.name)
        assert dest.resolve().drive.upper()=='D:' and valid(dest)
    print('PORTRAIT',target,flush=True)
elif mode=='full':
    audit=json.loads((CHECK/'十秒序曲与终章·体检.json').read_text('utf8'))
    assert audit['验证通过'] and audit['工程SHA256']==tag
    pending=folder/'writing';pending.mkdir(exist_ok=True)
    edit.render.image_settings.file_format='PNG';edit.render.image_settings.color_mode='RGB'
    edit.render.image_settings.color_depth='8';edit.render.image_settings.compression=18
    edit.render.use_overwrite=True
    status=folder/'进度.json'
    def publish(frame,start):
        src=pending/f'{frame:04d}.png';dst=folder/src.name
        assert valid(src),(frame,src)
        src.replace(dst)
        meta={'工程SHA256':tag,'最后写入帧':frame,'总帧数':total,'最后写入时间':time.time(),
              '本次已运行秒数':round(time.monotonic()-start,2),'OptiX':gpu}
        tmp=status.with_suffix('.tmp.json');tmp.write_text(json.dumps(meta,ensure_ascii=False),'utf8');tmp.replace(status)
    start=time.monotonic()
    if not valid(folder/'0001.png'):
        space();edit.frame_set(1);edit.render.filepath=str(pending/'0001.png')
        bpy.ops.render.render(write_still=True,scene=edit.name)
        publish(1,start)
    assert (folder/'0001.png').resolve().drive.upper()=='D:' and valid(folder/'0001.png')
    print('FIRST_D_DRIVE_VERIFIED',folder,flush=True)
    # Mix on the complete edit clock before restricting render ranges.
    wav=folder/'原唱与拟音.wav'
    if not wav.is_file():
        temp=folder/'混音.writing.wav'
        bpy.ops.sound.mixdown(filepath=str(temp),container='WAV',codec='PCM',format='S24',accuracy=256)
        temp.replace(wav)
    # Give the director the continuous transition from bronze to snow first.
    order=[*range(671,863),*range(2,671),*range(863,total+1)]
    missing=[i for i in order if not valid(folder/f'{i:04d}.png')]
    def after_write(sc,*_):
        if sc==edit:
            publish(sc.frame_current,start);space()
    bpy.app.handlers.render_write.append(after_write)
    edit.render.filepath=str(pending/'####')
    try:
        from itertools import groupby
        for _,items in groupby(enumerate(missing),key=lambda pair:pair[1]-pair[0]):
            frames=[f for _,f in items]
            edit.frame_start=frames[0];edit.frame_end=frames[-1]
            bpy.ops.render.render(animation=True,scene=edit.name)
    finally:
        bpy.app.handlers.render_write.remove(after_write)
    assert all(valid(folder/f'{f:04d}.png') for f in range(1,total+1))
    print('MASTER_FRAMES_OK',folder,flush=True)
else:raise ValueError(mode)
