"""Encode the exhibition render and compare every decoded picture with its PNG."""
import json
import math
import subprocess
from pathlib import Path

import numpy as np

from 共用 import ROOT, RT, CHECK, FFDIR, MEDIA, digest
from PIL import Image, ImageDraw, ImageFont


PROJECT = ROOT / '壁画铁影·好了歌（展映版）.blend'
DELIVERY = ROOT / '亚历山大马赛克·好了歌（展映版）.mp4'
FFMPEG = str(FFDIR / 'ffmpeg.exe')
FFPROBE = str(FFDIR / 'ffprobe.exe')
SIZE = (1920, 1080)
FPS = 24
TOTAL = 1836
SOUND = MEDIA / '梦红楼_十秒器乐前奏与终章.wav'

# Master clock. Include the opening / stage join and the physical transitions.
CUES = [
    (0, '亚历山大'), (5.10, '护卫'), (7.75, '大流士'), (9.96, '拉镜'), (10.0, '接入正片'),
    (10.7, '火炬扫亮'), (13.6, '送葬'), (16.97, '丧旗遮光'), (17.35, '帐中人'),
    (19.55, '王冠翻落'), (21.9, '兵乱'), (22.6, '盾影扫屏'), (24.4, '木架与工匠'),
    (26.1, '绳索吊立'), (27.2, '基座落稳'), (27.85, '松开兜索'), (28.6, '雪幕'),
    (29.35, '卸梁扶柱'), (30.2, '初雪'), (31.8, '扶架退出'), (33.7, '雕像积雪'),
    (36., '八处雪檐'), (37.8, '冬日光移'), (40.3, '长影与鸦群'), (41.5, '枪阵入光'),
    (44.15, '象踏枪林'), (46.2, '断矛与盾'), (48.0, '骑兵穿行'), (49.65, '硝烟转香烟'),
    (51.1, '弃盔'), (53.3, '授异冠'), (55.4, '倚座饮酒'), (56.7, '崩落惊觉'),
    (58.65, '盾墙压境'), (62.5, '罗马逼近'), (65.4, '顿盾举鹰'), (68.1, '古光定格'),
    (70.0, '古光转顶光'), (72.8, '博物馆'), (75.25, '展厅退场'), ((TOTAL-1)/FPS, '终帧'),
]


def master_cues():
    return {round(sec*FPS)+1: text for sec,text in CUES}


def cache_paths(tag):
    return (RT/'frames'/('展映_'+tag[:12]), RT/'preview'/('展映_'+tag[:12]))


def save_json(path, value):
    tmp=path.with_name(path.stem+'.writing.json')
    tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf8')
    tmp.replace(path)


def make_board(tiles, path, tile_width):
    """Tiles come either from actual proof frames or the decoded deliverable."""
    cols=4; h=round(tile_width*9/16); caption=32
    keys=master_cues(); font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',17)
    board=Image.new('RGB',(cols*tile_width,math.ceil(len(tiles)/cols)*(h+caption)),(24,22,21))
    draw=ImageDraw.Draw(board)
    for i,(frame,pic) in enumerate(sorted(tiles.items())):
        x=i%cols*tile_width; y=i//cols*(h+caption)
        resized=pic.resize((tile_width,h),Image.Resampling.LANCZOS)
        board.paste(resized,(x,y))
        draw.text((x+8,y+h+4),f'{(frame-1)/FPS:05.2f} 秒   {keys[frame]}',font=font,fill=(236,230,218))
    tmp=path.with_name(path.stem+'.writing.jpg')
    board.save(tmp,quality=94,subsampling=0); tmp.replace(path)


def _probe(path):
    return json.loads(subprocess.check_output([FFPROBE,'-v','error','-show_format','-show_streams','-of','json',str(path)]))


def _pcm(path):
    data=subprocess.check_output([FFMPEG,'-nostdin','-v','error','-xerror','-i',str(path),'-map','0:a:0',
                                  '-ac','2','-ar','48000','-f','f32le','-'])
    return np.frombuffer(data,'<f4').reshape(-1,2)


def _corr(a,b):
    x=a[::7].reshape(-1);y=b[::7].reshape(-1)
    return float(np.corrcoef(x,y)[0,1])


def _encode(frames,mix,pending,crf):
    duration=TOTAL/FPS
    subprocess.run([FFMPEG,'-nostdin','-v','error','-y','-framerate',str(FPS),'-start_number','1',
                    '-i',str(frames/'%04d.png'),'-i',str(mix),'-map','0:v:0','-map','1:a:0','-t',str(duration),
                    '-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
                    '-c:v','libx264','-preset','medium','-threads','8','-crf',str(crf),'-color_range','tv',
                    '-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709',
                    '-c:a','aac','-ar','48000','-ac','2','-b:a','288k','-movflags','+faststart',str(pending)],check=True)


def _inspect(path,frames):
    cmd=[FFMPEG,'-nostdin','-v','error','-xerror','-i',str(path),'-map','0:v:0',
         '-fps_mode','passthrough','-threads','3','-pix_fmt','rgb24','-f','rawvideo','-']
    proc=subprocess.Popen(cmd,stdout=subprocess.PIPE)
    samples=SIZE[0]*SIZE[1]*3
    errors=[];means=[];p95=[];clipped=[];changes=[];tiles={};prev=None
    cues=master_cues()
    try:
        for frame in range(1,TOTAL+1):
            data=proc.stdout.read(samples)
            if len(data)!=samples:raise ValueError(('影片少帧',frame))
            rgb=np.frombuffer(data,np.uint8).reshape(SIZE[1],SIZE[0],3)
            with Image.open(frames/f'{frame:04d}.png') as png:
                if png.size!=SIZE or png.mode!='RGB':raise ValueError(('母帧格式不符合',frame))
                diff=np.asarray(png,dtype='f')-rgb
                errors.append(float(np.sqrt(np.mean(diff**2))))
            thumb=rgb[::8,::8].astype('f'); lum=thumb@np.array([.2126,.7152,.0722],dtype='f')
            means.append(float(lum.mean()));p95.append(float(np.percentile(lum,95)))
            clipped.append(float(np.mean(lum>249)))
            changes.append(0. if prev is None else float(np.mean(abs(thumb-prev))))
            prev=thumb
            if frame in cues:tiles[frame]=Image.fromarray(rgb).resize((480,270),Image.Resampling.LANCZOS)
        if proc.stdout.read(1):raise ValueError('导出影片超过总帧数')
    except BaseException:
        proc.kill();proc.wait();raise
    finally:
        proc.stdout.close()
    if proc.wait():raise RuntimeError('FFmpeg 逐帧解码失败')
    seconds=np.arange(TOTAL)/FPS
    museum=(seconds>=71.5)&(seconds<=74.8);hold=np.array(means)[museum]
    # The closed flag and the final fade deliberately hide the entire stage.
    # A brief dark shield/crow wipe is also possible. Reject a stalled black shot.
    black=(np.array(means)<1.8)&(np.array(p95)<5)&(seconds<75.)&~((seconds>16.7)&(seconds<17.5))
    spans=np.flatnonzero(np.diff(np.r_[False,black,False])).reshape(-1,2)
    longest=max((b-a for a,b in spans),default=0)
    if longest>round(.55*FPS):raise ValueError(('出现未设计的持续黑场',spans.tolist()))
    if np.median(hold)<4 or max(means[-3:])>8:raise ValueError(('馆灯停留或收黑异常',np.median(hold),means[-3:]))
    # Detect a blown-out frame, while allowing small shafts, white snow and gilding.
    if max(clipped)>.92:raise ValueError(('大面积白场过曝',1+int(np.argmax(clipped))))
    stats={'逐帧RGB均方根误差最大值':round(max(errors),3),'RGB误差最大片帧':1+int(np.argmax(errors)),
           '全片平均RGB均方根误差':round(float(np.mean(errors)),3),
           '序曲接正文平均画面差':round(changes[240],3),
           '博物馆停留段平均亮度范围':[round(float(hold.min()),2),round(float(hold.max()),2)],
           '最大高光截断画幅比例':round(max(clipped),5),'终帧平均亮度':round(means[-1],3),
           '旗幕与片尾以外最长近黑帧数':int(longest),
           '剧烈变化位置':[{'帧':int(j+1),'秒':round(j/FPS,3),'平均像素变化':round(changes[j],2)}
                          for j in np.argsort(changes)[-8:][::-1]]}
    return stats,tiles


def compare_stills(tiles,tag):
    """Check still rendering and sequential rendering against the same master clock."""
    _,preview=cache_paths(tag)
    differences={}
    for frame,tile in tiles.items():
        path=preview/f'{frame:04d}.jpg'
        if not path.is_file():continue
        with Image.open(path) as reference:
            thumb=reference.convert('RGB').resize((160,90),Image.Resampling.LANCZOS)
        decoded=tile.resize(thumb.size,Image.Resampling.LANCZOS)
        differences[frame]=float(np.abs(np.array(decoded,dtype='f')-np.array(thumb,dtype='f')).mean())
    if not differences:return {'独立取景复核帧数':0}
    worst=max(differences,key=differences.get)
    if differences[worst]>9.:
        raise ValueError(('顺序渲染与母工程独立抽帧有明显差异',worst,differences[worst]))
    return {'独立取景复核帧数':len(differences),'缩略RGB差最大值':round(differences[worst],3),'对应总剪辑帧':worst}


def encode(report_title='展映版'):
    tag=digest(PROJECT);frames,_=cache_paths(tag);manifest=frames/'完成.json'
    info=json.loads(manifest.read_text('utf8'))
    if info['工程SHA256']!=tag or info['帧数']!=TOTAL:raise ValueError('待封装帧与展映母工程不相符')
    mix=frames/'原唱与拟音.wav';ref=_pcm(SOUND);mixed=_pcm(mix)
    count=round(TOTAL/FPS*48000)
    if len(ref)!=count or not count<=len(mixed)<count+1024:raise ValueError(('混音长度',len(ref),len(mixed)))
    mixed=mixed[:count];source_score=_corr(ref,mixed)
    if source_score<.995 or np.max(abs(mixed))>=1:raise ValueError(('原唱同步或混音峰值错误',source_score))
    pending=frames/'展映成片.writing.mp4'
    for crf in (15,12,10):
        _encode(frames,mix,pending,crf)
        result,tiles=_inspect(pending,frames)
        if result['逐帧RGB均方根误差最大值']<5.5:break
    else:raise ValueError(('编码损失过高',result))
    pv,pa=sorted(_probe(pending)['streams'],key=lambda x:x['index'])
    if (pv['codec_name'],pv['width'],pv['height'],pv['nb_frames'],pv['avg_frame_rate'],pv['color_space'])!=('h264',*SIZE,str(TOTAL),'24/1','bt709'):
        raise ValueError(('视频流元数据',pv))
    if (pa['codec_name'],pa['channels'],pa['sample_rate'])!=('aac',2,'48000') or abs(float(pa['duration'])-TOTAL/FPS)>.001:
        raise ValueError(('音频流元数据',pa))
    decoded=_pcm(pending)[:count]
    if len(decoded)!=count:raise ValueError('成片音轨过短')
    sound_score=_corr(decoded,mixed);source_alignment=_corr(decoded,ref);peak=float(abs(decoded).max())
    if sound_score<.998 or source_alignment<.995 or peak>=1:raise ValueError(('编码音轨同步或峰值错误',sound_score,source_alignment,peak))
    report={**info,'编码':'H.264 / BT.709 / AAC 48 kHz 双声道','成片SHA256':digest(pending),'逐帧完整解码':True,
            'CRF':crf,'逐样本时轴长度':count,'混音对原唱相关度':round(source_score,7),
            '编码音轨对混音相关度':round(sound_score,7),'编码音轨对原唱相关度':round(source_alignment,7),
            '编码音轨峰值':round(peak,6),'独立抽帧与顺序渲染复核':compare_stills(tiles,tag),**result}
    make_board(tiles,CHECK/(report_title+'·成片审片.jpg'),480)
    pending.replace(DELIVERY)
    save_json(CHECK/(report_title+'·成片核验.json'),report)
    print('EXHIBIT_FILM_VERIFIED',DELIVERY,report,flush=True)


def excerpt(frames,title,start,duration,edition='展映版'):
    first=round(start*FPS)+1;last=first+round(duration*FPS)-1
    if not all((frames/f'{f:04d}.png').is_file() for f in range(first,last+1)):
        raise ValueError((title,'正式选段帧不完整'))
    pending=frames/(title+'.writing.mp4');dest=CHECK/(edition+'·'+title+'（原唱）.mp4')
    subprocess.run([FFMPEG,'-v','error','-nostdin','-y','-framerate',str(FPS),'-start_number',str(first),
                    '-i',str(frames/'%04d.png'),'-ss',str(start),'-i',str(frames/'原唱与拟音.wav'),
                    '-t',str(duration),'-map','0:v:0','-map','1:a:0','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p',
                    '-c:v','libx264','-crf','15','-threads','6','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709',
                    '-c:a','aac','-ar','48000','-b:a','288k','-movflags','+faststart',str(pending)],check=True)
    subprocess.run([FFMPEG,'-nostdin','-v','error','-xerror','-i',str(pending),'-f','null','-'],check=True)
    streams=_probe(pending)['streams']
    if int(streams[0]['nb_frames'])!=last-first+1 or abs(float(streams[1]['duration'])-duration)>.001:
        raise RuntimeError('原唱选段未通过时长核对')
    if dest.is_file() and digest(pending)==digest(dest):
        pending.unlink()
    else:
        pending.replace(dest)
    print('EXHIBIT_EXCERPT',dest,flush=True)


if __name__=='__main__':
    import os
    if os.environ.get('MOSAIC_MODE')=='clip':
        frames,_=cache_paths(digest(PROJECT))
        excerpt(frames,'定机撤架与两鬓成霜',25.5,12.)
        excerpt(frames,'硝烟至异乡王座',48.5,10.)
    else:encode()
