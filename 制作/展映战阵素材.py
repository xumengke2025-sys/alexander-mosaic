"""Read the native models/animation clips used only in the exhibition battle and court."""
from pathlib import Path
import json
import struct
import importlib
import numpy as np
from 共用 import ASSET, ROME_II_DATA, PHARAOH_DATA
import giza_rmv_spec as rmv

OUT=ASSET/'展映战阵王座'
ROM=ROME_II_DATA
EGY=PHARAOH_DATA
SOURCES=[
    (ROM,'models_rome2','crow_flying','rigid_model_v2'),
    (ROM,'data','fauna_bird','anim'),(ROM,'data','fauna_bird','bone_inv_trans_mats'),
    (ROM,'data','bird_cycle','anim'),(ROM,'data','bird_glide','anim'),
    (ROM,'data','arc_ready_fire_ready_left','anim'),
    (ROM,'models3_rome2','roman_bow','rigid_model_v2'),
    (ROM,'terrain','palm_date_a','rigid_model_v2'),
    (EGY,'variants','phar_egy_gen_crown_pschent','rigid_model_v2'),
    (EGY,'models','phar_bab_brazier_01_piece01_destruct01','rigid_model_v2'),
]

def extract():
    OUT.mkdir(exist_ok=True)
    manifest=OUT/'来源.json'
    if manifest.exists():
        m=json.loads(manifest.read_text('utf8'))
        expected={name+('.npz' if ext=='rigid_model_v2' else '.'+ext) for _,_,name,ext in SOURCES}
        if set(m)==expected and all((OUT/k).exists() for k in m):return
    table={};report={}
    for game,archive,name,ext in SOURCES:
        dest=(name+'.npz') if ext=='rigid_model_v2' else name+'.'+ext
        file=game/(archive+'.pack')
        if file not in table:
            with file.open('rb') as stream:
                sig,flags,_,deps,count,size,_=struct.unpack('<4s6I',stream.read(28))
                assert sig in (b'PFH4',b'PFH5')
                stream.seek(deps,1);entries=stream.read(size);offset=stream.tell();pos=0
                rows={}
                for _ in range(count):
                    length,=struct.unpack_from('<I',entries,pos);pos+=4+(4 if flags&64 else 0)
                    packed=entries[pos] if sig==b'PFH5' else False
                    if sig==b'PFH5':pos+=1
                    end=entries.index(0,pos)
                    path=entries[pos:end].decode(errors='replace').lower().replace(chr(92),'/')
                    if not packed:rows[path.split('/')[-1]]=(path,offset,length)
                    offset+=length;pos=end+1
                table[file]=rows
        row=table[file].get(name+'.'+ext)
        if row is None:
            if name=='roman_bow' and archive=='models3_rome2':
                raise ValueError(('弓模型所在包',archive,name))
            raise ValueError((archive,name,ext))
        path,offset,length=row
        with file.open('rb') as stream:
            stream.seek(offset);raw=stream.read(length)
        if ext=='rigid_model_v2':
            m=rmv.load(raw);v=[];tri=[];ids=[];weights=[];faceparts=[];parts=[]
            for part in m.lods[0].models:
                geo=part.mesh
                if not len(geo.indices):continue
                tri.append(geo.indices.reshape(-1,3).astype('i')+sum(map(len,v)))
                vv=geo.positions+part.material.pivot
                v.append(vv[:,[0,2,1]]*np.array([1,-1,1]))
                k=geo.bone_indices.shape[1];pad=((0,0),(0,4-k))
                ids.append(np.pad(geo.bone_indices,pad));weights.append(np.pad(geo.bone_weights,pad))
                faceparts.extend([len(parts)]*(len(geo.indices)//3))
                parts.append(str(getattr(part.material,'textures',[])))
            np.savez_compressed(OUT/dest,v=np.vstack(v),t=np.vstack(tri),bone_indices=np.vstack(ids),
                    bone_weights=np.vstack(weights),part_ids=np.array(faceparts),parts=parts,rig=m.skeleton_name)
        else:(OUT/dest).write_bytes(raw)
        report[dest]={'game':game.parent.name,'pack':file.name,'internal':path}
    manifest.write_text(json.dumps(report,indent=2,ensure_ascii=False),'utf8')

if __name__=='__main__':extract()
