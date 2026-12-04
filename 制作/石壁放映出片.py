"""石壁放映版的同版样张、连拍、母帧和原唱封装入口。"""
import os,sys
from itertools import groupby
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from 共用 import ROOT,RT,digest
import 展映封装 as enc
EDITION=os.environ.get('MOSAIC_EDITION','石室斜光')
assert EDITION in ('石室斜光','石壁放映版','侧廊投影','近景墙影')
PROJECT=ROOT/f'壁画铁影·好了歌（{EDITION}）.blend'
OUTPUT=ROOT/f'亚历山大马赛克·好了歌（{EDITION}）.mp4'
def paths(tag):
    prefix='石壁放映' if EDITION=='石壁放映版' else EDITION
    return RT/'frames'/(prefix+'_'+tag[:12]),RT/'preview'/(prefix+'_'+tag[:12])
CUES=[(0,'侧脸与马眼'),(5.3,'原画长矛'),(9.96,'退至柱廊'),(10,'脚步入光'),(14,'送柩'),(16.25,'仪车跟随'),
      (18.75,'托桂冠'),(19.96,'戴稳桂冠'),(21.2,'举臂落花'),(23.0,'让路'),(25.17,'架成'),(27,'骑像'),
      (29.0,'初雪'),(31.33,'架影渐退'),(33.7,'承雪'),(36,'雪檐'),(38,'冬光'),
      (41.21,'双阵入场'),(43.1,'相刺'),(44.21,'象牙接触'),(44.75,'枪兵腾空'),(45.29,'落地'),(48.83,'骑手离鞍'),
      (50.2,'烟入王庭'),(51.8,'异冠'),(55.3,'灯塔与王座'),(59.17,'军列入光'),(62.92,'盾军逼近'),
      (65.2,'顿盾'),(67.25,'举鹰'),(69.5,'光轴抬起'),(72,'馆灯'),(73.5,'残画'),(76.458,'闭馆')]
if EDITION=='近景墙影':
    CUES=sorted([*CUES,(41.42,'两翼现身'),(42.58,'纵列压枪'),(43.17,'象从左入')])


def battle_excerpt(edit,ranges,frames):
    """Render the revised passage at master quality, then reuse it in the film."""
    import bpy
    from 展映出片 import _lock,_mix,_single,_space,_valid
    start,duration=40.5,6.75
    first=1+round(start*enc.FPS)
    last=first+round(duration*enc.FPS)-1
    a,b,shot,offset=next(part for part in ranges if part[0]<=first<=last<=part[1])
    staging=frames/'战阵写入'
    staging.mkdir(exist_ok=True)
    with _lock(frames):
        for _,_,sc,_ in ranges:
            sc.render.resolution_x,sc.render.resolution_y=enc.SIZE
            sc.render.resolution_percentage=100
            im=sc.render.image_settings
            im.file_format='PNG'
            im.color_mode='RGB'
            im.color_depth='8'
            im.compression=18
        lead=frames/'0001.png'
        if not _valid(lead,enc.SIZE):
            _single(ranges[0][2],ranges[0][3],lead,enc.SIZE)
        assert lead.resolve().drive=='D:' and _valid(lead,enc.SIZE)
        _mix(edit,frames)
        bpy.context.window.scene=shot
        shot.render.filepath=str(staging/'####')
        missing=[n for n in range(first,last+1) if not _valid(frames/f'{n:04d}.png',enc.SIZE)]
        for _,series in groupby(enumerate(missing),key=lambda item:item[1]-item[0]):
            run=[n for _,n in series]
            for i in range(0,len(run),24):
                pack=run[i:i+24]
                _space(staging,2*1024**3+len(pack)*enc.SIZE[0]*enc.SIZE[1]*3)
                shot.frame_start=offset+pack[0]-a
                shot.frame_end=offset+pack[-1]-a
                bpy.ops.render.render(animation=True,scene=shot.name)
                for n in pack:
                    path=staging/f'{offset+n-a:04d}.png'
                    if not _valid(path,enc.SIZE):
                        raise OSError(('战阵片段渲染帧损坏',n,path))
                    path.replace(frames/f'{n:04d}.png')
        enc.excerpt(frames,'两翼枪阵与战象',start,duration,edition=EDITION)

def main():
    mode=os.environ.get('MOSAIC_MODE','stills')
    tag=digest(PROJECT);frames,proof=paths(tag)
    for p in (frames,proof):
        assert p.resolve().drive=='D:';p.mkdir(parents=True,exist_ok=True)
    enc.PROJECT=PROJECT;enc.DELIVERY=OUTPUT;enc.CHECK=proof;enc.cache_paths=paths;enc.CUES=CUES
    if mode=='encode':
        enc.encode(report_title=EDITION);return
    import bpy
    from 共用 import configure
    from 展映出片 import _scenes,_museum,_single,_valid,_lock,_space,full
    from PIL import Image
    assert Path(bpy.data.filepath).resolve()==PROJECT
    gpu=configure();edit,ranges=_scenes()
    for sc in bpy.data.scenes:sc.render.filepath=str(proof/'####')
    def shot(n):
        a,b,sc,k=next(v for v in ranges if v[0]<=n<=v[1]);return sc,k+n-a
    if mode=='battle':
        battle_excerpt(edit,ranges,frames);return
    if mode=='full':
        full(edit,ranges,frames,tag,gpu,_museum(ranges[-1][2]));return
    if mode=='stills':
        with _lock(frames):
            first=[1,390,865,1044,1075,1615,480,649,753,1328,1729]
            for n in dict.fromkeys([*first,*enc.master_cues()]):
                sc,k=shot(n);sc.render.resolution_x,sc.render.resolution_y=enc.SIZE;sc.render.resolution_percentage=100
                im=sc.render.image_settings;im.file_format='PNG';im.color_mode='RGB';im.color_depth='8';im.compression=18
                f=frames/f'{n:04d}.png'
                if not _valid(f,enc.SIZE):_single(sc,k,f,enc.SIZE)
                assert f.resolve().drive=='D:' and _valid(f,enc.SIZE)
                with Image.open(f) as pic:pic.resize((720,405),Image.Resampling.LANCZOS).save(proof/f'{n:04d}.jpg',quality=94)
                print('PROOF',n,flush=True)
    elif mode=='motion':
        folder=proof/'动态';folder.mkdir(exist_ok=True)
        # Review all transitions, the procession, removal, snow loading, both
        # contacts and the eagle rise. Consecutive 12 fps proofs keep master time.
        spans=[(0,.50),(9.1,10.9),(12.8,16.8),(17.6,21.25),(23.7,27.2),(28.4,33.3),(34.6,36.4),
               (38.7,41.8),(42.,46.15),(47.85,51.2),(53.4,56.65),(57.,60.5),(62.3,67.65),(68.6,72.35),(74.6,76.45)]
        ids=sorted({1,*[n for a,b in spans for n in range(1+2*round(12*a),min(1837,2+2*round(12*b)),2)]})
        for n in ids:
            sc,k=shot(n);sc.render.resolution_x,sc.render.resolution_y=enc.SIZE;sc.render.resolution_percentage=25
            sc.cycles.samples=10;sc.cycles.adaptive_min_samples=3;sc.cycles.adaptive_threshold=.12
            im=sc.render.image_settings;im.file_format='JPEG';im.color_mode='RGB';im.quality=93
            f=folder/f'{n:04d}.jpg'
            if not _valid(f,(480,270)):_single(sc,k,f,(480,270))
            if n==1:assert _valid(f,(480,270)) and f.resolve().drive=='D:'
        print('MOTION_REVIEW',len(ids),folder,flush=True)
    else:raise ValueError(mode)
    print('DONE',mode,tag,flush=True)
if __name__=='__main__':main()
