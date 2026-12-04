"""Render the two shot scenes with their own camera and compositor, on the edit clock."""
from contextlib import contextmanager
from itertools import groupby
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import time

import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
from 共用 import CHECK, RT, configure, digest
from 展映封装 import PROJECT, SIZE, FPS, TOTAL, FFMPEG, FFPROBE, cache_paths, master_cues, make_board, save_json
from PIL import Image


def _space(path, reserve):
    resolved=path.resolve()
    if resolved.drive.upper()!='D:':raise OSError(('输出必须位于D盘',resolved))
    if shutil.disk_usage(resolved).free<reserve:raise OSError(('D盘空间不足',resolved,reserve))


def _valid(file, size):
    try:
        with Image.open(file) as pic:
            if pic.size!=size or pic.mode!='RGB':return False
            pic.load()
        return True
    except (FileNotFoundError,OSError,ValueError):return False


@contextmanager
def _lock(folder):
    import msvcrt
    file=folder/'写入锁'
    with file.open('a+b') as stream:
        if stream.tell()==0:stream.write(b'1');stream.flush()
        stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
        try:yield
        finally:
            stream.seek(0);msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)


def _scenes():
    edit=bpy.data.scenes['总剪辑'];intro=bpy.data.scenes['序曲 · 完整壁画'];shot=bpy.data.scenes['壁画与铁影']
    strips=sorted((st for st in edit.sequence_editor.strips if st.type=='SCENE'),key=lambda st:st.frame_final_start)
    if [st.scene for st in strips]!=[intro,shot]:raise ValueError('总剪辑场景段与交付次序不符')
    ranges=[(int(st.frame_final_start),int(st.frame_final_end)-1,st.scene,int(st.scene.frame_start)) for st in strips]
    if [(a,b,first) for a,b,_,first in ranges]!=[(1,240,1),(241,TOTAL,1)]:
        raise ValueError(('场景段裁切或时钟变更',ranges))
    if edit.frame_start!=1 or edit.frame_end!=TOTAL:raise ValueError('总剪辑长度改变')
    if any(sc.render.fps/sc.render.fps_base!=FPS for sc in (edit,intro,shot)):raise ValueError('三场景帧率不一致')
    for a,b,sc,first in ranges:
        if sc.frame_end-sc.frame_start+1!=b-a+1:raise ValueError(('源场景长度',sc.name))
        if sc.render.engine!='CYCLES' or sc.camera is None or not sc.use_nodes or not sc.node_tree:
            raise ValueError(('摄影机、Cycles或合成器缺失',sc.name))
        outputs=[n for n in sc.node_tree.nodes if n.bl_idname=='CompositorNodeComposite' and n.inputs['Image'].is_linked]
        if not outputs:raise ValueError(('合成输出缺失',sc.name))
        sc.render.use_compositing=True
        sc.render.use_sequencer=False
    return edit,ranges


def _museum(shot):
    key=next(o for o in shot.objects if o.name.startswith('展映 · 古代投影主灯'))
    lamps=sorted((o for o in shot.objects if o.name.startswith('展陈 · 轨道射灯') and o.type=='LIGHT'),key=lambda o:o.name)
    if len(lamps)!=3:raise ValueError('展厅轨道灯缺失')
    bpy.context.window.scene=shot;before=shot.frame_current
    readings={}
    for t in (68,70,72.5,74.5,(TOTAL-1)/FPS):
        shot.frame_set(1+round(t*FPS)-240);dg=bpy.context.evaluated_depsgraph_get()
        k=key.evaluated_get(dg);ls=[o.evaluated_get(dg).data for o in lamps]
        readings[str(round(t,3))]={'古光功率':round(k.data.energy,2),'古光高度米':round(k.matrix_world.translation.z,3),
                               '轨道灯功率':[round(x.energy,2) for x in ls],'轨道灯色温K':[round(x.temperature) for x in ls]}
    shot.frame_set(before)
    start,mid,hold,end_hold,end=readings.values()
    if not (start['古光功率']>0 and max(start['轨道灯功率'])<1 and min(mid['轨道灯功率'])>0
            and mid['古光高度米']>start['古光高度米'] and hold['古光功率']<1
            and min(hold['轨道灯功率'])>0 and min(end_hold['轨道灯功率'])>0 and max(end['轨道灯功率'])<1):
        raise ValueError(('博物馆换灯未完成',readings))
    if hold['轨道灯色温K']!=[5200]*3:raise ValueError(('馆灯色温',readings))
    return readings


def _single(scene,frame,dest,size):
    _space(dest.parent,2*1024**3)
    tmp=dest.with_name(dest.stem+'.writing'+dest.suffix)
    bpy.context.window.scene=scene;scene.frame_set(frame)
    scene.render.filepath=str(tmp)
    bpy.ops.render.render(write_still=True,scene=scene.name)
    if not _valid(tmp,size):raise RuntimeError(('渲染帧损坏',frame,tmp))
    tmp.replace(dest)


def proof(ranges,folder,tag):
    size=(960,540);cues=master_cues()
    folder.mkdir(parents=True,exist_ok=True)
    with _lock(folder):
        tiles={}
        for a,b,sc,first in ranges:
            sc.render.resolution_x,sc.render.resolution_y=SIZE
            sc.render.resolution_percentage=50;sc.cycles.samples=min(sc.cycles.samples,20)
            sc.cycles.adaptive_min_samples=3;sc.cycles.adaptive_threshold=.08
            sc.render.image_settings.file_format='JPEG';sc.render.image_settings.color_mode='RGB';sc.render.image_settings.quality=96
            for f in (n for n in cues if a<=n<=b):
                path=folder/f'{f:04d}.jpg'
                if not _valid(path,size):_single(sc,first+f-a,path,size)
                if f==1 and (path.resolve().drive!='D:' or not _valid(path,size)):raise OSError('首帧未落D盘')
                with Image.open(path) as pic:tiles[f]=pic.resize((480,270),Image.Resampling.LANCZOS)
        make_board(tiles,CHECK/'展映版·分幕抽查.jpg',480)
        save_json(folder/'抽查时码.json',{'工程SHA256':tag,'尺寸':size,'抽查帧':cues})
        print('EXHIBIT_PROOF',folder,len(tiles),flush=True)


def _mix(edit,folder):
    destination=folder/'原唱与拟音.wav'
    def valid_wav(path):
        if not path.is_file():
            return False
        try:
            stream=json.loads(subprocess.check_output(
                [FFPROBE,'-v','error','-select_streams','a:0','-show_streams','-of','json',str(path)],
                stderr=subprocess.DEVNULL))['streams'][0]
            expected=round(TOTAL/FPS*48000)
            return (stream['codec_name']=='pcm_s24le' and stream['channels']==2 and stream['sample_rate']=='48000'
                    and stream['time_base']=='1/48000' and expected<=int(stream['duration_ts'])<expected+1024)
        except (subprocess.CalledProcessError, OSError, ValueError, KeyError, IndexError):
            return False
    if valid_wav(destination):return
    _space(folder,2*1024**3)
    bpy.context.window.scene=edit;edit.frame_set(1)
    if not any(st.type=='SOUND' and st.channel==1 and st.frame_final_start==1 and st.frame_final_end==TOTAL+1
               for st in edit.sequence_editor.strips):
        raise ValueError('原唱全长音轨缺失')
    dest=folder/'原唱与拟音.writing.wav'
    bpy.ops.sound.mixdown(filepath=str(dest),container='WAV',codec='PCM',format='S24',accuracy=256)
    if not valid_wav(dest):raise ValueError(('混音不完整',dest))
    dest.replace(destination)


def preview(edit,ranges,folder,master_folder):
    """Read alternate source frames at their original times for a 12 fps sound review."""
    folder=folder/'全片原唱预览';folder.mkdir(parents=True,exist_ok=True)
    size=(768,432);rate=FPS//2
    with _lock(folder):
        for a,b,sc,first in ranges:
            sc.render.resolution_x,sc.render.resolution_y=SIZE;sc.render.resolution_percentage=40
            sc.cycles.samples=min(sc.cycles.samples,8);sc.cycles.adaptive_min_samples=2;sc.cycles.adaptive_threshold=.14
            sc.render.image_settings.file_format='JPEG';sc.render.image_settings.color_mode='RGB';sc.render.image_settings.quality=93
            missing=[]
            for f in range(a,b+1,2):
                index=1+(f-1)//2
                dest=folder/f'{index:04d}.jpg'
                if not _valid(dest,size):
                    src=master_folder/f'{f:04d}.png'
                    if _valid(src,SIZE):
                        with Image.open(src) as im:im.resize(size,Image.Resampling.LANCZOS).save(dest,quality=93)
                    elif f==1:_single(sc,first,dest,size)
                    else:missing.append(first+f-a)
                if f==1 and (dest.resolve().drive!='D:' or not _valid(dest,size)):raise OSError('D盘预览首帧未写入')
            bpy.context.window.scene=sc;pending=folder/('序曲' if a==1 else '正文');pending.mkdir(exist_ok=True)
            original=sc.frame_start,sc.frame_end,sc.frame_step
            try:
                sc.render.filepath=str(pending/'####');sc.frame_step=2
                for _,group in groupby(enumerate(missing),key=lambda item:item[1]-2*item[0]):
                    series=[f for _,f in group]
                    for n in range(0,len(series),32):
                        batch=series[n:n+32];_space(folder,2*1024**3+32*size[0]*size[1]*3)
                        sc.frame_start=batch[0];sc.frame_end=batch[-1]
                        bpy.ops.render.render(animation=True,scene=sc.name)
                        for local in batch:
                            picture=pending/f'{local:04d}.jpg'
                            if not _valid(picture,size):raise ValueError(('预览帧缺失',local))
                            picture.replace(folder/f'{1+(a+local-first-1)//2:04d}.jpg')
            finally:sc.frame_start,sc.frame_end,sc.frame_step=original
        _mix(edit,folder)
        expected=TOTAL//2
        if not all(_valid(folder/f'{i:04d}.jpg',size) for i in range(1,expected+1)):raise ValueError('预览序列不完整')
        tmp=folder/'全片动审.writing.mp4'
        subprocess.run([FFMPEG,'-v','error','-nostdin','-y','-framerate',str(rate),'-start_number','1','-i',str(folder/'%04d.jpg'),
                        '-i',str(folder/'原唱与拟音.wav'),'-map','0:v','-map','1:a','-t',str(TOTAL/FPS),
                        '-c:v','libx264','-crf','16','-pix_fmt','yuv420p','-threads','5','-c:a','aac','-b:a','256k',
                        '-movflags','+faststart',str(tmp)],check=True)
        subprocess.run([FFMPEG,'-nostdin','-v','error','-xerror','-i',str(tmp),'-f','null','-'],check=True)
        dest=CHECK/'展映版·全片原唱动审（12fps）.mp4';tmp.replace(dest)
        print('EXHIBIT_SOUND_PREVIEW',dest,flush=True)


def full(edit,ranges,folder,tag,gpu,lights):
    folder.mkdir(parents=True,exist_ok=True);_space(folder,2*1024**3)
    with _lock(folder):
        started=time.monotonic()
        for a,b,sc,first in ranges:
            sc.render.resolution_x,sc.render.resolution_y=SIZE;sc.render.resolution_percentage=100
            sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB'
            sc.render.image_settings.color_depth='8';sc.render.image_settings.compression=18
            sc.render.use_file_extension=True;sc.render.use_overwrite=True;sc.render.use_placeholder=False
        first_frame=folder/'0001.png'
        if not _valid(first_frame,SIZE):_single(ranges[0][2],ranges[0][3],first_frame,SIZE)
        if first_frame.resolve().drive!='D:' or not _valid(first_frame,SIZE):raise OSError('D盘首帧未验证')
        print('FIRST_D_DRIVE_VERIFIED',first_frame,flush=True)
        _mix(edit,folder)
        completed=sum(1 for path in folder.glob('[0-9][0-9][0-9][0-9].png') if _valid(path,SIZE))
        for a,b,sc,first in ranges:
            bpy.context.window.scene=sc
            pending=folder/('序曲写入' if a==1 else '正文写入');pending.mkdir(exist_ok=True)
            def publish(local):
                nonlocal completed
                global_frame=a+local-first
                src=pending/f'{local:04d}.png';dst=folder/f'{global_frame:04d}.png'
                if not _valid(src,SIZE):raise OSError(('未能验证待发布画面',sc.name,global_frame,src))
                src.replace(dst);completed+=1
                save_json(folder/'进度.json',{'工程SHA256':tag,'已写入帧数':completed,'总帧数':TOTAL,
                                 '最后写入帧':global_frame,'最近写入时间戳':time.time(),'当前进程用秒':round(time.monotonic()-started,1)})
            missing=[]
            for g in range(a,b+1):
                if _valid(folder/f'{g:04d}.png',SIZE):continue
                local=first+g-a
                if _valid(pending/f'{local:04d}.png',SIZE):publish(local)
                else:missing.append(local)
            original=sc.frame_start,sc.frame_end
            errors=[]
            def written(render_scene,*args):
                if render_scene.name==sc.name and not errors:
                    try:publish(render_scene.frame_current)
                    except Exception as ex:errors.append(ex)
            bpy.app.handlers.render_write.append(written)
            try:
                sc.render.filepath=str(pending/'####')
                for _,group in groupby(enumerate(missing),key=lambda pair:pair[1]-pair[0]):
                    run=[k for _,k in group]
                    for i in range(0,len(run),48):
                        pack=run[i:i+48];_space(folder,2*1024**3+len(pack)*SIZE[0]*SIZE[1]*3)
                        sc.frame_start=pack[0];sc.frame_end=pack[-1]
                        bpy.ops.render.render(animation=True,scene=sc.name)
                        if errors:raise errors[0]
                        for local in pack:
                            if not (folder/f'{a+local-first:04d}.png').is_file():publish(local)
            finally:
                bpy.app.handlers.render_write.remove(written)
                sc.frame_start,sc.frame_end=original
        if not all(_valid(folder/f'{f:04d}.png',SIZE) for f in range(1,TOTAL+1)):
            raise ValueError('正式序列不完整')
        reuse=folder/'沿用镜头.json'
        provenance=json.loads(reuse.read_text('utf8')) if reuse.is_file() else {}
        if provenance and provenance.get('修订工程SHA256')!=tag:raise ValueError('沿用镜头记录与当前母版不同')
        save_json(folder/'完成.json',{'工程SHA256':tag,'帧数':TOTAL,'尺寸':list(SIZE),'帧率':FPS,'时长秒':TOTAL/FPS,
                     'OptiX':gpu,'各段合成后直接渲染':True,'序曲帧数':240,'正文帧数':TOTAL-240,
                     '馆灯时码实测':lights,'沿用镜头':provenance})
        print('EXHIBIT_FRAMES_COMPLETE',folder,flush=True)


def main():
    if Path(bpy.data.filepath).resolve()!=PROJECT.resolve():raise ValueError(('未打开正式展映工程',bpy.data.filepath))
    gpu=configure();edit,ranges=_scenes();tag=digest(PROJECT)
    frames,preview_dir=cache_paths(tag);mode=os.environ['MOSAIC_MODE']
    lights=_museum(ranges[1][2])
    if mode=='proof':proof(ranges,preview_dir,tag)
    elif mode=='preview':preview(edit,ranges,preview_dir,frames)
    elif mode=='full':full(edit,ranges,frames,tag,gpu,lights)
    else:raise ValueError(('未知展映渲染模式',mode))


if __name__=='__main__':main()
