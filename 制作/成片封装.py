"""Mux the rendered stage and its mix, then decode the delivered film for QC."""
import json
import subprocess
import os
from pathlib import Path
import numpy as np
from 共用 import ROOT,RT,CHECK,FFDIR,MEDIA,digest
from PIL import Image,ImageDraw,ImageFont

blend=ROOT/'壁画铁影·十秒序曲与终章.blend'
tag=digest(blend);folder=RT/'frames'/('序曲终章_'+tag[:12])
total=1836;fps=24
assert digest(blend)==json.loads((CHECK/'十秒序曲与终章·体检.json').read_text('utf8'))['工程SHA256']
ff=str(FFDIR/'ffmpeg.exe');fp=str(FFDIR/'ffprobe.exe')
pending=folder/'十秒序曲与终章.writing.mp4'
dest=ROOT/'壁画铁影·亚历山大身后事（长影与雪）.mp4'
mix=folder/'原唱与拟音.wav'
def audio(path):
    b=subprocess.check_output([ff,'-nostdin','-v','error','-i',str(path),'-map','0:a:0','-ac','2','-ar','48000','-f','f32le','-'])
    return np.frombuffer(b,'<f4').reshape(-1,2)
ref=audio(MEDIA/'梦红楼_十秒器乐前奏与终章.wav')
mixed=audio(mix)
# Audaspace pads to the next mixing block (up to 255 samples).
# Keep the encoded track sample-accurate against the picture clock.
assert len(ref)==3672000 and len(ref)<=len(mixed)<len(ref)+256
mixed=mixed[:len(ref)]
def correlation(a,b):
    return float(np.corrcoef(a.reshape(-1)[::8],b.reshape(-1)[::8])[0,1])
assert correlation(ref,mixed)>.999,('原唱或拟音电平',correlation(ref,mixed))
assert abs(mixed).max()<1
for f in range(1,total+1):
    assert (folder/f'{f:04d}.png').is_file(),f
def encode(crf):
    subprocess.run([ff,'-hide_banner','-nostdin','-v','error','-y','-framerate','24','-start_number','1',
        '-i',str(folder/'%04d.png'),'-i',str(mix),'-map','0:v:0','-map','1:a:0','-t','76.5',
        '-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-colorspace','bt709',
        '-color_trc','bt709','-color_primaries','bt709','-c:v','libx264','-threads','8',
        '-crf',str(crf),'-preset','medium','-c:a','aac','-ar','48000','-b:a','288k',
        '-movflags','+faststart',str(pending)],check=True)
def verify_video():
    diffs=[];levels=[];steps=[]
    proc=subprocess.Popen([ff,'-nostdin','-v','error','-xerror','-i',str(pending),'-map','0:v:0','-threads','3',
        '-pix_fmt','rgb24','-f','rawvideo','-'],stdout=subprocess.PIPE)
    prev=None
    try:
        for f in range(1,total+1):
            raw=proc.stdout.read(1920*1080*3)
            assert len(raw)==1920*1080*3,('缺帧',f)
            rgb=np.frombuffer(raw,'u1').reshape(1080,1920,3)
            with Image.open(folder/f'{f:04d}.png') as im:
                delta=np.asarray(im).astype('f')-rgb
                diffs.append(float(np.sqrt(np.mean(delta**2))))
            tiny=rgb[::12,::12].astype('f')
            levels.append(float(tiny.mean()))
            steps.append(0 if prev is None else float(np.mean(abs(tiny-prev))))
            prev=tiny
        assert not proc.stdout.read(1)
    finally:
        proc.stdout.close()
        assert proc.wait()==0
    assert min(levels[:1788])>1.7 and levels[-1]<4,(min(levels[:1788]),levels[-1])
    assert steps[240]<4.5,('序曲与舞台接缝',steps[240])
    return diffs,levels,steps
for crf in (16,14,12):
    encode(crf)
    diffs,levels,steps=verify_video()
    if max(diffs)<3.5:break
assert max(diffs)<3.5,max(diffs)
tracks=json.loads(subprocess.check_output([fp,'-v','error','-show_format','-show_streams','-of','json',str(pending)]))
v=next(k for k in tracks['streams'] if k['codec_type']=='video')
a=next(k for k in tracks['streams'] if k['codec_type']=='audio')
assert (v['width'],v['height'],v['nb_frames'],v['r_frame_rate'])==(1920,1080,'1836','24/1')
assert a['sample_rate']=='48000' and a['channels']==2 and abs(float(a['duration'])-76.5)<.001
decoded=audio(pending)[:len(ref)]
quality=correlation(decoded,ref);peak=float(np.max(np.abs(decoded)))
assert quality>.999 and peak<1,(quality,peak)
# Frame numbers below refer to the delivered timeline, including its 240-frame opening.
fr=[1,55,122,170,240,241,300,398,472,533,669,720,846,965,1040,1080,1103,1170,1270,1760]
font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',17)
board=Image.new('RGB',(2560,1930),(26,24,22));draw=ImageDraw.Draw(board)
for i,f in enumerate(fr):
    x=(i%4)*640;y=(i//4)*386
    with Image.open(folder/f'{f:04d}.png') as im:board.paste(im.resize((640,360),Image.Resampling.LANCZOS),(x,y))
    draw.text((x+10,y+360),f'F{f:04d}    {(f-1)/24:.2f} s',font=font,fill=(230,223,211))
sheet=CHECK/'十秒序曲与终章·导演审片.jpg';tmp=sheet.with_suffix('.writing.jpg')
board.save(tmp,quality=95,subsampling=0);tmp.replace(sheet)
pending.replace(dest)
report=dict(工程SHA256=tag,成片SHA256=digest(dest),帧数=total,时长秒=76.5,格式='H.264 BT.709 / AAC 48k 288k',
            CRF=crf,逐帧RGB均方根误差最大值=round(max(diffs),3),序曲接正文平均像素差=round(steps[240],3),
            最大相邻帧画面变化=[(int(i+1),round(steps[i],2)) for i in np.argsort(steps)[-10:][::-1]],
            编码音轨与配乐相关度=round(quality,7),编码音轨峰值=round(peak,5),末帧亮度=round(levels[-1],3))
(CHECK/'十秒序曲与终章·成片核验.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
print('FINAL_VERIFIED',dest,report,flush=True)
