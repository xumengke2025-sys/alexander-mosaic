"""Extract the throne, wooden scaffold and mounted performances from local game packs."""
import importlib
import json
import struct
from 共用 import ASSET, LIB, PHARAOH_DATA

extract=importlib.import_module('01_解包')
out=ASSET/'终章舞台'
out.mkdir(exist_ok=True)
extract.ASSETS=out
for stem in ('data','models','models2','models3','models2_rome2','models_rome2','models3_rome2'):
    pack=extract.DATA/(stem+'.pack')
    if pack.exists():extract.index_pack(pack)
pharaoh=PHARAOH_DATA/'models.pack'
with pharaoh.open('rb') as stream:
    sig,flags,_,deps,count,size,_=struct.unpack('<4s6I',stream.read(28))
    assert sig==b'PFH5'
    stream.seek(deps,1);table=stream.read(size);pos=0;offset=stream.tell()
    for _ in range(count):
        length=struct.unpack_from('<I',table,pos)[0]
        pos+=4+(4 if flags&64 else 0)
        compressed=table[pos];pos+=1
        end=table.index(0,pos)
        path=table[pos:end].decode(errors='replace').lower().replace(chr(92),'/')
        if 'phar_egy_throne_01' in path and not compressed:extract.index[path]=(pharaoh,offset,length)
        offset+=length;pos=end+1
manifest={}
for name in ('phar_egy_throne_01','scaffolding_1_piece01_destruct01','scaffolding_2_piece01_destruct01'):
    path=next(p for p in extract.index if p.endswith('/'+name+'.rigid_model_v2'))
    manifest[name]=extract.convert(name,path)
for name in ('horse_rider_stand','horse_rider_gallop_death_01','horse_rider_gallop_death_03',
             'horse_attack_03','sps_rider_attack_03'):
    path=next(p for p in extract.index if p.endswith('/'+name+'.anim'))
    (LIB/'animations'/(name+'.anim')).write_bytes(extract.raw(path))
    manifest[name]={'path':path,'pack':extract.index[path][0].name}
(out/'来源.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
