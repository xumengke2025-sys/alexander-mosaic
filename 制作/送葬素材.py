"""Read only the local pack entries used by this cut."""
from importlib import import_module
from pathlib import Path
import json
import struct
import sys
from 共用 import ASSET, LIB, PHARAOH_DATA, WORKSHOP_DIR

extractor = import_module('01_解包')
# The look-development pass needs only two small v5 clips in addition to
# the already unpacked wardrobe. Keep their exact archive paths with them.
def portrait_clips():
    extractor.index_pack(extractor.DATA/'data.pack')
    sources={}
    for clip in ('horse_rider_walk','sws_stand_point_forward'):
        path,= [p for p in extractor.index if p.endswith('/'+clip+'.anim')]
        (LIB/'animations'/(clip+'.anim')).write_bytes(extractor.raw(path))
        sources[clip]=dict(pack='data.pack',path=path)
    (LIB/'animations'/'骑像动作来源.json').write_text(json.dumps(sources,ensure_ascii=False,indent=2),'utf8')

if sys.argv[-1]=='骑像动作':
    portrait_clips()
    sys.exit(0)

out = ASSET / '送葬到列阵'
out.mkdir(exist_ok=True)
extractor.ASSETS = out
for pack in ('models', 'models2', 'models3_rome2', 'models_rome2', 'data'):
    extractor.index_pack(extractor.DATA / (pack + '.pack'))
for pattern in ('*part9.pack', '*part10.pack', 'legendary_empires_hd_greek.pack',
                'legendary_empires_hd_greek_02.pack'):
    extractor.index_pack(next(WORKSHOP_DIR.rglob(pattern)))

# Pharaoh's PFH5 index adds a compression flag per entry.
pack = PHARAOH_DATA / 'models.pack'
with pack.open('rb') as stream:
    magic, flags, _, deps, count, size, _ = struct.unpack('<4s6I', stream.read(28))
    assert magic == b'PFH5'
    stream.seek(deps, 1)
    table = stream.read(size)
    offset = stream.tell()
    pos = 0
    for _ in range(count):
        length, = struct.unpack_from('<I', table, pos)
        pos += 4 + (4 if flags & 64 else 0)
        compressed = table[pos]
        pos += 1
        end = table.index(0, pos)
        path = table[pos:end].decode(errors='replace').lower().replace(chr(92), '/')
        if 'sarcophag' in path and not compressed:
            extractor.index[path] = (pack, offset, length)
        pos = end + 1
        offset += length

report = {}
for name in ('trecc_phrygian_helmet_macedone_feather_04','trecc_feather_hd_01',
             'arena_alexander_wreath','summ_alexander_cinematic_skin',
             'summ_alexander_hair','linothorax_alexander_hd_01',
             'phar_egy_goldmine_sarcophagus_01_piece01_destruct01','rose_petal_decal01',
             'rose_petal_decal02','trecc_laurel_hd_01_pilos_v1','cloth_rope_1'):
    path = next(p for p in extractor.index if p.endswith('/'+name+'.rigid_model_v2'))
    report[name] = extractor.convert(name,path)
(out/'来源.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
clips = ('gen_walk','gen_walk_to_stand_l','gen_stand_idle_5','sws_stand',
         'sws_stand_celebrate_002','sps_celebrate_03','sps_stand_to_kneel_ready',
         'sps_kneel_ready','sws_stand_look_left_short','sws_walk_124_cm',
         'sws_fatigued_walk_01','sws_fatigued_walk_03','sws_walk_to_stand',
         'sws_stand_celebrate_005')
for clip in clips:
    path = next(p for p in extractor.index if p.endswith('/'+clip+'.anim'))
    (LIB/'animations'/(clip+'.anim')).write_bytes(extractor.raw(path))
