"""Render a sound-synchronous 24 fps performance check before the master pass."""
import bpy
import os
import subprocess
import sys
from pathlib import Path
import shutil
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from 共用 import RT,ROOT,CHECK,FFDIR,configure,digest
from PIL import Image
edit=bpy.data.scenes['总剪辑'];bpy.context.window.scene=edit
configure()
tag=digest(Path(bpy.data.filepath))
work=RT/'preview'/('慢歌_'+tag[:12]);work.mkdir(exist_ok=True)
master=RT/'frames'/('序曲终章_'+tag[:12]);master.mkdir(exist_ok=True)
prior=RT/'frames'/'序曲终章_0fc751572041'
assert edit.frame_end==1836 and work.resolve().drive.upper()=='D:'
def check(p,size):
    try:
        with Image.open(p) as im:im.load();return im.size==size
    except (OSError,ValueError):return False
size=(1920,1080)
# The prologue precedes every change. Compare first, middle and final actual
# camera renders before reusing the existing high-resolution sequence.
reuse=all(check(prior/f'{f:04}.png',size) for f in range(1,241))
if reuse:
    for f in (1,120,240):
        p=master/f'{f:04}.png'
        if not check(p,size):
            edit.frame_set(f);edit.render.filepath=str(p);edit.render.image_settings.file_format='PNG'
            edit.render.image_settings.color_mode='RGB'
            bpy.ops.render.render(write_still=True,scene=edit.name)
        assert check(p,size) and p.resolve().drive.upper()=='D:'
        with Image.open(p) as a,Image.open(prior/p.name) as b:
            rmse=float(np.mean((np.asarray(a,dtype='f')-np.asarray(b,dtype='f'))**2)**.5)
            print('INTRO_MATCH',f,rmse,flush=True)
            reuse=reuse and rmse<.65
if reuse:
    for f in range(1,241):
        src=prior/f'{f:04}.png';dst=master/src.name
        if not dst.exists():os.link(src,dst)
        png=work/f'{f:04}.jpg'
        if not check(png,(640,360)):
            with Image.open(dst) as im:im.resize((640,360),Image.Resampling.LANCZOS).save(png,quality=91)
# Full-rate frames are needed to judge a footfall or a pause in a hand gesture.
for sc in (edit,bpy.data.scenes['壁画与铁影'],bpy.data.scenes['序曲 · 完整壁画']):
    sc.render.resolution_x=640;sc.render.resolution_y=360;sc.render.resolution_percentage=100
    sc.cycles.samples=6;sc.cycles.adaptive_min_samples=2;sc.cycles.adaptive_threshold=.14
    sc.render.image_settings.file_format='JPEG';sc.render.image_settings.quality=91
wav=master/'原唱与拟音.wav'
if not wav.is_file():
    temp=master/'慢歌混音.writing.wav'
    bpy.ops.sound.mixdown(filepath=str(temp),container='WAV',codec='PCM',format='S24',accuracy=256)
    temp.replace(wav)
if not check(work/'0001.jpg',(640,360)):
    edit.frame_set(1);edit.render.filepath=str(work/'0001.jpg')
    bpy.ops.render.render(write_still=True,scene=edit.name)
assert check(work/'0001.jpg',(640,360)) and work.resolve().drive.upper()=='D:'
from itertools import groupby
missing=[f for f in range(2,1837) if not check(work/f'{f:04}.jpg',(640,360))]
def space(sc,*_):
    if shutil.disk_usage(work).free<2*1024**3:raise OSError('D盘空间不足')
bpy.app.handlers.render_pre.append(space)
edit.render.filepath=str(work/'####')
for _,it in groupby(enumerate(missing),key=lambda k:k[1]-k[0]):
    batch=[f for _,f in it];edit.frame_start=batch[0];edit.frame_end=batch[-1]
    bpy.ops.render.render(animation=True,scene=edit.name)
assert all(check(work/f'{f:04}.jpg',(640,360)) for f in range(1,1837))
ff=str(FFDIR/'ffmpeg.exe');temp=work/'慢歌全片.writing.mp4'
subprocess.run([ff,'-nostdin','-v','error','-y','-framerate','24','-start_number','1','-i',str(work/'%04d.jpg'),
    '-i',str(wav),'-map','0:v:0','-map','1:a:0','-t','76.5','-c:v','libx264','-threads','4',
    '-crf','16','-pix_fmt','yuv420p','-c:a','aac','-b:a','288k','-movflags','+faststart',str(temp)],check=True)
subprocess.run([ff,'-v','error','-xerror','-i',str(temp),'-f','null','-'],check=True)
dest=CHECK/'慢歌版·全片原声动作审片.mp4'
temp.replace(dest);print('TEMPO_SCREENING',dest,flush=True)
