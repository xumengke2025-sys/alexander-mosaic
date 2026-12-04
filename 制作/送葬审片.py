"""Render a separate director's cut. All intermediates live on the project drive."""
import bpy,sys,os,shutil,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from 共用 import ROOT,RT,configure,FRAMES,digest
from PIL import Image
from mathutils import Vector
configure()
edit=bpy.data.scenes['总剪辑'];shot=bpy.data.scenes['壁画与铁影']
assert Path(bpy.data.filepath).name=='壁画铁影·送葬到列阵（审片工程）.blend'
tag=digest(Path(bpy.data.filepath))[:12]
folder=RT/'preview'/('送葬_'+tag)
folder.mkdir(exist_ok=True)
assert folder.resolve().drive.upper()=='D:' and shutil.disk_usage(folder).free>3*1024**3
mode=sys.argv[-1]
frames=sorted(set(FRAMES+[70,118,170,216,232,242,286,323,362,403,437,475,560,590,605,606,625,970,1035]))
def setup(scale,samples):
    for sc in [edit,shot]:
        sc.cycles.samples=samples;sc.render.resolution_percentage=scale
        sc.render.use_persistent_data=True;sc.render.image_settings.file_format='JPEG'
        sc.render.image_settings.quality=93
def valid(p,size):
    with Image.open(p) as im:im.load();assert im.size==size
def still(f,dest,scale):
    edit.frame_set(f);shot.frame_set(f);edit.render.filepath=str(dest)
    bpy.ops.render.render(write_still=True,scene=edit.name)
    valid(dest,(1920*scale//100,1080*scale//100))
if mode=='continuity':
    setup(40,8)
    for f in [1,92,149,322,495,605,725,1260,1550]:still(f,folder/f'{f:04d}.jpg',40)
elif mode=='proof':
    proof=folder/'试帧';proof.mkdir(exist_ok=True);setup(40,7)
    for f in [1,35,80,156,205,232,246,269,350,407,438,495,580,605,622,650,765,846,930,1035,1360,1550]:
        still(f,proof/f'{f:04d}.jpg',40)
elif mode=='director':
    hd=folder/'高清';hd.mkdir(exist_ok=True);setup(100,18)
    for f in frames:
        dest=hd/f'{f:04d}.jpg'
        if dest.is_file():
            try:valid(dest,(1920,1080));continue
            except (OSError,AssertionError):pass
        still(f,dest,100)
elif mode=='details':
    setup(100,14);bpy.context.window.scene=shot
    for lo,hi,x,y in [(45,87,.27,.07),(205,251,.20,.06),(390,435,.50,.02),(570,626,0,.00)]:
        detail=folder/f'局部_{lo}';detail.mkdir(exist_ok=True)
        shot.render.use_border=True;shot.render.use_crop_to_border=True
        shot.render.border_min_x=x;shot.render.border_max_x=x+.5
        shot.render.border_min_y=y;shot.render.border_max_y=y+.5
        shot.frame_start=lo;shot.frame_end=hi;shot.render.filepath=str(detail/'####')
        shot.frame_set(lo);shot.render.filepath=str(detail/f'{lo:04d}.jpg')
        bpy.ops.render.render(write_still=True,scene=shot.name)
        with Image.open(detail/f'{lo:04d}.jpg') as im:
            im.load();assert abs(im.width-960)<=1 and abs(im.height-540)<=1
        shot.render.filepath=str(detail/'####');shot.render.use_overwrite=False
        bpy.ops.render.render(animation=True,scene=shot.name)
else:
    setup(40,8);bpy.context.window.scene=edit
    def outfile(f):return folder/f'{f:04d}.jpg'
    if not outfile(1).exists():still(1,outfile(1),40)
    valid(outfile(1),(768,432))
    assert outfile(1).resolve().drive.upper()=='D:'
    start,end=map(int,mode.split('-'))
    edit.frame_start=start;edit.frame_end=end
    edit.render.filepath=str(folder/'####');edit.render.use_overwrite=False
    bpy.ops.render.render(animation=True,scene=edit.name)
    for f in range(start,end+1):valid(outfile(f),(768,432))
    if end>=750:
        edit.frame_start=1;edit.frame_end=1596
        bpy.ops.sound.mixdown(filepath=str(folder/'全片混音.wav'),container='WAV',codec='PCM',format='S16',accuracy=1024)
print('REVIEW_OK',folder,mode,flush=True)
