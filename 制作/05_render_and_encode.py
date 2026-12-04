"""Director review only. Render the twenty specified stills from the saved VSE edit."""
from pathlib import Path
import sys, shutil
sys.path.insert(0,str(Path(__file__).resolve().parent))
from 共用 import *
import bpy
from PIL import Image, ImageDraw, ImageFont, ImageStat

if os.environ.get('MOSAIC_STEP')!='review':
    raise SystemExit('当前仅开放导演审片工序')
audit=json.loads((CHECK/'定稿体检.json').read_text('utf8'))
fingerprint=digest(BLEND)
assert audit['passed'] and audit['blend_sha256']==fingerprint and audit['review_frames']==FRAMES
gpu=configure()
folder=RT/'preview'/fingerprint[:12]
folder.mkdir(parents=True,exist_ok=True)
assert folder.resolve().is_relative_to(RT) and folder.drive.upper()=='D:'
edit=bpy.data.scenes['总剪辑']
scene=next(strip.scene for strip in edit.sequence_editor.strips if strip.type=='SCENE')
bpy.context.window.scene=edit
def target(f):return folder/f'{f:04}.png'
def valid(p):
    if not p.is_file():return False
    try:
        with Image.open(p) as im:
            im.load()
            return im.size==(1920,1080) and max(ImageStat.Stat(im.resize((80,45))).stddev)>3
    except OSError:return False
def render(f):
    p=target(f)
    if valid(p):return
    if shutil.disk_usage(folder).free < 2*1024**3:raise OSError('D 盘空间不足')
    edit.frame_set(f);scene.frame_set(f)
    tmp=folder/f'{f:04}.writing.png'
    edit.render.image_settings.file_format='PNG'
    edit.render.image_settings.color_mode='RGB'
    edit.render.filepath=str(tmp)
    bpy.ops.render.render(write_still=True,scene=edit.name)
    assert valid(tmp),(f,tmp)
    os.replace(tmp,p)
    print('OptiX 导演帧已验证',f,p,flush=True)

render(FRAMES[0])
assert target(1).resolve().parent==folder.resolve() and valid(target(1))
if os.environ.get('MOSAIC_MODE')!='first':
    for f in FRAMES[1:]:render(f)
    assert set(int(p.stem) for p in folder.glob('*.png'))==set(FRAMES)
    w,h,caption=640,360,28
    sheet=Image.new('RGB',(w*4,(h+caption)*5),(27,26,25))
    draw=ImageDraw.Draw(sheet)
    font=ImageFont.truetype('C:/Windows/Fonts/consola.ttf',17)
    captions={1:'OPENING',35:'RIDERLESS HORSE',185:'LAMPLIGHT',246:'Z1 / RELEASE',260:'Z1 / FALL',
              495:'SILVER TEMPLES',520:'WINTER LIGHT',650:'PIKES',725:'PHALANX',765:'ELEPHANT',
              795:'Z4 / RELEASE',839:'Z5 / BEFORE',840:'Z5 / IMPACT',846:'Z5 / FALL',
              878:'BROKEN PIKE',1060:'Z6 / FALL',930:'CAVALRY',1260:'ROMAN PILA',
              1360:'AQUILA / RISE',1550:'AQUILA / SHADOW'}
    for j,f in enumerate(FRAMES):
        x=(j%4)*w;y=(j//4)*(h+caption)
        with Image.open(target(f)) as im:sheet.paste(im.convert('RGB').resize((w,h),Image.Resampling.LANCZOS),(x,y))
        draw.text((x+10,y+h+4),f'F{f:04d}   {captions[f]}',font=font,fill=(231,220,201))
    jpg=CHECK/'导演高清审片.jpg'
    temp=RT/'tmp'/'导演高清审片.jpg'
    sheet.save(temp,quality=96,subsampling=0)
    with Image.open(temp) as check:check.load();assert check.size==(2560,1940)
    os.replace(temp,jpg)
    (CHECK/'导演审片记录.json').write_text(json.dumps(dict(state='等待导演人工审片',gpu=gpu,
        blend_sha256=fingerprint,sheet_sha256=digest(jpg),cell=[w,h],source=[1920,1080],samples=scene.cycles.samples,
        frames=[dict(frame=f,path=str(target(f).relative_to(ROOT)),sha256=digest(target(f))) for f in FRAMES]),
        ensure_ascii=False,indent=2),'utf8')
    print('导演审片图',jpg,flush=True)
