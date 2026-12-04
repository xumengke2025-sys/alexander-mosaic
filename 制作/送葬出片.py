"""Encode verified review sequences with the original-song mix and create the review sheet."""
import json,os,subprocess,sys
from pathlib import Path
from 共用 import ROOT,RT,FFDIR,CHECK,FRAMES,digest
from PIL import Image,ImageDraw,ImageFont

blend=ROOT/'壁画铁影·送葬到列阵（审片工程）.blend'
frames=RT/'preview'/('送葬_'+digest(blend)[:12])
ff=FFDIR/'ffmpeg.exe';probe=FFDIR/'ffprobe.exe'
audio=frames/'全片混音.wav'
def encode(first,last,name):
    for f in range(first,last+1):
        with Image.open(frames/f'{f:04d}.jpg') as im:im.load();assert im.size==(768,432)
    duration=(last-first+1)/24
    temp=frames/(name+'.mp4')
    subprocess.run([str(ff),'-nostdin','-loglevel','error','-y','-framerate','24','-start_number',str(first),
        '-i',str(frames/'%04d.jpg'),'-ss',str((first-1)/24),'-i',str(audio),'-map','0:v:0','-map','1:a:0',
        '-t',str(duration),'-c:v','libx264','-crf','16','-preset','fast','-pix_fmt','yuv420p','-c:a','aac',
        '-b:a','256k','-movflags','+faststart',str(temp)],check=True)
    tracks=json.loads(subprocess.check_output([str(probe),'-v','error','-show_streams','-of','json',str(temp)]))['streams']
    v,a=tracks;assert int(v['nb_frames'])==last-first+1 and v['r_frame_rate']=='24/1'
    assert a['codec_type']=='audio' and abs(float(a['duration'])-duration)<.03
    subprocess.run([str(ff),'-v','error','-xerror','-i',str(temp),'-f','null','-'],check=True)
    os.replace(temp,CHECK/(name+'.mp4'))
def sheet():
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',16)
    def contact(selected,cols,dest):
        rows=(len(selected)+cols-1)//cols
        out=Image.new('RGB',(640*cols,384*rows),(24,22,20));d=ImageDraw.Draw(out)
        for i,f in enumerate(selected):
            im=Image.open(frames/'高清'/f'{f:04d}.jpg');assert im.size==(1920,1080)
            im.thumbnail((640,360),Image.Resampling.LANCZOS)
            x=i%cols*640;y=i//cols*384;out.paste(im,(x,y));d.text((x+10,y+360),f'F{f:04d}',font=font,fill=(217,208,193))
        out.save(dest,quality=94)
    contact(FRAMES,4,CHECK/'导演高清审片·送葬到列阵.jpg')
    contact([35,70,118,170,216,232,242,260,286,323,362,403,437,495,560,590,605,650],
            3,CHECK/'送葬到列阵·前段表演对照.jpg')
def compare():
    old=ROOT/'壁画铁影·亚历山大身后事（词意版）.mp4'
    new=CHECK/'送葬到列阵·全片有声审片.mp4'
    pieces=[]
    for lo,hi,topic in [(725,893,'两军与战象'),(920,1050,'骑兵与跪伏'),(1260,1596,'罗马与铁鹰')]:
        duration=(hi-lo+1)/24;start=(lo-1)/24
        label=Image.new('RGB',(1536,42),(22,21,19));d=ImageDraw.Draw(label)
        font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',21)
        d.text((16,5),'旧版',font=font,fill='#d6d1c9')
        d.text((784,5),f'本次审片　{topic}　F{lo:04d}–{hi:04d}',font=font,fill='#e7dfd0')
        bar=frames/f'对照题签{lo}.png';label.save(bar)
        tmp=frames/f'对照{lo}.mp4'
        fil='[0:v]scale=768:432,setsar=1[a];[1:v]setsar=1[b];[a][b]hstack[t];[t][2:v]vstack,format=yuv420p[v]'
        subprocess.run([str(ff),'-nostdin','-loglevel','error','-y','-ss',str(start),'-i',str(old),
                        '-ss',str(start),'-i',str(new),'-loop','1','-framerate','24','-i',str(bar),
                        '-filter_complex',fil,'-map','[v]','-map','1:a:0','-t',str(duration),
                        '-r','24','-c:v','libx264','-crf','18','-preset','fast','-c:a','aac','-b:a','192k',str(tmp)],check=True)
        pieces.append(tmp)
    playlist=frames/'后段对照清单.txt'
    playlist.write_text(''.join("file '"+p.name+"'\n" for p in pieces),'utf8')
    dest=frames/'后段对照.mp4'
    subprocess.run([str(ff),'-nostdin','-loglevel','error','-y','-f','concat','-safe','0','-i',str(playlist),
                    '-c','copy','-movflags','+faststart',str(dest)],check=True)
    subprocess.run([str(ff),'-v','error','-xerror','-i',str(dest),'-f','null','-'],check=True)
    os.replace(dest,CHECK/'送葬到列阵·后段新旧动态对照.mp4')
mode=sys.argv[-1]
if mode=='first':encode(1,750,'送葬到列阵·前段有声审片')
elif mode=='full':encode(1,1596,'送葬到列阵·全片有声审片')
elif mode=='sheet':
    sheet()
    compare()
elif mode=='details':
    regions=[(45,87,'肩与杠'),(205,251,'桂冠交接'),(390,435,'像头落座'),(570,626,'老兵归阵')]
    clips=[]
    for lo,hi,title in regions:
        region=frames/f'局部_{lo}'
        label=Image.new('RGB',(960,42),(22,21,19));d=ImageDraw.Draw(label)
        font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',19)
        d.text((16,5),f'{title}　F{lo:04d}–{hi:04d}　原机位局部　24 fps',font=font,fill='#ded8cc')
        bar=region/'题签.png';label.save(bar)
        clip=region/'片段.mp4';duration=(hi-lo+1)/24
        subprocess.run([str(ff),'-nostdin','-loglevel','error','-y','-framerate','24','-start_number',str(lo),
                        '-i',str(region/'%04d.jpg'),'-loop','1','-framerate','24','-i',str(bar),
                        '-ss',str((lo-1)/24),'-i',str(audio),
                        '-filter_complex','[0:v]scale=960:540,setsar=1[a];[a][1:v]vstack,format=yuv420p[v]',
                        '-map','[v]','-map','2:a:0','-t',str(duration),'-r','24','-c:v','libx264','-crf','16',
                        '-preset','fast','-c:a','aac','-b:a','192k',str(clip)],check=True)
        clips.append(clip)
    playlist=frames/'局部镜头清单.txt'
    playlist.write_text(''.join("file '"+p.relative_to(frames).as_posix()+"'\n" for p in clips),'utf8')
    out=frames/'四段表演.mp4'
    subprocess.run([str(ff),'-nostdin','-loglevel','error','-y','-f','concat','-safe','0','-i',str(playlist),
                    '-c','copy','-movflags','+faststart',str(out)],check=True)
    subprocess.run([str(ff),'-v','error','-xerror','-i',str(out),'-f','null','-'],check=True)
    os.replace(out,CHECK/'送葬到列阵·四段动作细看.mp4')
