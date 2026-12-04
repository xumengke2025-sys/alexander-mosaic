from pathlib import Path
import os, sys, json, hashlib, shutil
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
ASSET=ROOT/'assets'
RT=ROOT/'_render-temp'
CHECK=ROOT/'检查'
LIB=ASSET/'RomeII'
MEDIA=ASSET/'衍生素材'
TMP=RT/'tmp'
assert ROOT.drive.upper()=='D:' and all(Path(os.environ[k]).resolve()==TMP for k in ('TEMP','TMP','TMPDIR'))
for p in [CHECK,LIB,MEDIA]: p.mkdir(parents=True,exist_ok=True)
if lib_path := os.environ.get('MOSAIC_PYTHONPATH'):
    sys.path.insert(0, lib_path)
BLEND=ROOT/'壁画铁影·亚历山大身后事.blend'
ART=ASSET/'alexander_mosaic_6000x3730.jpg'
COMPLETE=ASSET/'alexander_mosaic_complete_6000x3730.jpg'
LACUNA=ASSET/'alexander_mosaic_lacuna_mask_6000x3730.png'
DECAY_ZONES=ASSET/'decay_zones'
DECAY_META=ASSET/'decay_zones.json'
MUSIC=ASSET/'梦红楼_终章配乐_48k.wav'
FRAMES=[1,35,185,246,260,495,520,650,725,765,795,839,840,846,878,930,1060,1260,1360,1550]
FFDIR=Path(os.environ.get('MOSAIC_FFMPEG_DIR') or Path(shutil.which('ffmpeg') or 'ffmpeg.exe').parent)
STEAM_APPS=Path(os.environ.get('ProgramFiles(x86)', 'C:/Program Files (x86)'))/'Steam/steamapps'
ROME_II_DATA=Path(os.environ.get('MOSAIC_ROME_II_DATA', STEAM_APPS/'common/Total War Rome II/data'))
PHARAOH_DATA=Path(os.environ.get('MOSAIC_PHARAOH_DATA', ROME_II_DATA.parent.parent/'Total War PHARAOH DYNASTIES/data'))
WORKSHOP_DIR=Path(os.environ.get('MOSAIC_WORKSHOP_DIR', STEAM_APPS/'workshop/content/214950'))
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.hexdigest()
def configure():
    import bpy
    bpy.context.preferences.filepaths.temporary_directory=str(TMP)
    pref=bpy.context.preferences.addons['cycles'].preferences
    pref.compute_device_type='OPTIX'
    pref.refresh_devices()
    device_name=os.environ.get('MOSAIC_OPTIX_DEVICE','').lower()
    for d in pref.devices:
        d.use=d.type=='OPTIX' and device_name in d.name.lower()
    assert any(d.use for d in pref.devices),[d.name for d in pref.devices]
    return [d.name for d in pref.devices if d.use]
