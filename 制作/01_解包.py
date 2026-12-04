from 共用 import *
import io, re, struct
import numpy as np
from PIL import Image
import giza_rmv_spec as rmv
DATA=ROME_II_DATA
ASSETS=LIB
index={}
def index_pack(pack):
    with pack.open('rb') as stream:
        magic, flags, _, deps, count, size, _ = struct.unpack('<4s6I',stream.read(28))
        assert magic == b'PFH4'
        stream.seek(deps,1)
        table = stream.read(size)
        offset = stream.tell()
        pos = 0
        for _ in range(count):
            length, = struct.unpack_from('<I', table, pos)
            pos += 4 + (4 if flags & 64 else 0)
            end = table.index(0,pos)
            key = table[pos:end].decode(errors='replace').lower().replace('\\','/')
            if length:
                index[key] = (pack,offset,length)
            offset += length
            pos = end + 1

def raw(path):
    pack, offset, length = index[path]
    with pack.open('rb') as stream:
        stream.seek(offset)
        return stream.read(length)

def texture(slot,path):
    path = path.lower().replace('\\','/')
    if slot == 0 and not Path(path).suffix:
        diffuse = Path(path).name+'_diffuse.dds'
        path = next((p for p in index if p.endswith('/'+diffuse)),path)
    declared=path
    if path not in index:
        matches=sorted(k for k in index if k.endswith('/'+Path(path).name))
        if matches:
            path=max(matches,key=lambda k:len(set(k.split('/')) & set(declared.split('/'))))
    if path not in index:
        return {'source':path, 'missing':True}
    target = ASSETS/(Path(path).stem+'_'+hashlib.sha1(path.encode()).hexdigest()[:8]+f'_{slot}.png')
    if not target.exists():
        image = Image.open(io.BytesIO(raw(path))).convert('RGBA')
        if slot == 1:
            a = np.asarray(image,dtype='f')
            x = (a[:,:,3 if a[:,:,0].std()<3 and a[:,:,3].std()>1 else 0]-127.5)/127.5
            y = -(a[:,:,1]-127.5)/127.5
            image = Image.fromarray(np.clip((np.dstack((x,y,np.sqrt(np.maximum(0,1-x*x-y*y))))+1)*127.5,0,255).astype('uint8'))
        elif slot in (5,12):
            image = image.convert('L')
        image.save(target,compress_level=2)
    return {'file':target.name, 'source':path, 'declared':declared, 'pack':index[path][0].name}

def convert(name,key=None):
    state = '01'
    key = key or next(p for p in index if p.endswith('/'+name+'_piece01_destruct'+state+'.rigid_model_v2'))
    vs, ns, ts, uv, uv1, mis, mats = [], [], [], [], [], [], []
    source=rmv.load(raw(key))
    indices,weights=[],[]
    for model in source.lods[0].models:
        m = model.mesh
        if not len(m.indices): continue
        padding=((0,0),(0,4-m.bone_indices.shape[1]))
        indices.append(np.pad(m.bone_indices,padding))
        weights.append(np.pad(m.bone_weights,padding))
        v = (m.positions+model.material.pivot)[:,[0,2,1]]*[1,-1,1]
        n = m.normals[:,[0,2,1]]*[1,-1,1]
        n /= np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-8)
        t = m.indices.reshape(-1,3).astype('i')
        if (np.cross(v[t[:,1]]-v[t[:,0]],v[t[:,2]]-v[t[:,0]])*n[t].mean(1)).sum()<0:
            t = t[:,[0,2,1]]
        ts.append(t+sum(map(len,vs)))
        vs.append(v); ns.append(n)
        for buf, coords in [(uv,m.uv0),(uv1,m.uv1 if m.uv1 is not None else m.uv0)]:
            buf.append(coords*[1,-1]+[0,1])
        mis.append(np.full(len(t),len(mats),'i'))
        mats.append({str(slot):texture(slot,path) for slot,path in model.material.textures})
    v = np.concatenate(vs).astype('f')
    t = np.concatenate(ts)
    np.savez_compressed(ASSETS/(name+'.npz'),skeleton=source.skeleton_name,bone_indices=np.concatenate(indices),bone_weights=np.concatenate(weights),v=v,n=np.concatenate(ns).astype('f'),t=t,
                        uv=np.concatenate(uv).astype('f'),uv1=np.concatenate(uv1).astype('f'),mi=np.concatenate(mis))
    print(name,len(t),np.round(np.ptp(v,axis=0),1),flush=True)
    return dict(skeleton=source.skeleton_name,pack=index[key][0].name,path=key,lod=0,triangles=len(t),materials=mats,bounds=[v.min(0).tolist(),v.max(0).tolist()])


def extract():
    for stem in ['data','data_rome2','tiles','tiles_rome2','terrain','terrain_rome2','models','models2','models3','models_rome2','models2_rome2','models3_rome2']:
        pack=DATA/(stem+'.pack')
        if pack.is_file():index_pack(pack)
        else:print('Not installed:',pack.name)
    animation_dir=LIB/'animations'
    animation_dir.mkdir(exist_ok=True)
    paths=[]
    for sk in ['rome_man_game','elephant','horse_r2','rome_man']:
        for ext in ['anim','bone_inv_trans_mats']:
            paths.append(f'animations/skeletons/{sk}.{ext}')
    for clip in ['pike_ready_line_1_thrust_1','pike_ready_line_1_thrust_2','pike_ready_line_1_thrust_3','pike_ready_line_1_thrust_4','pike_ready_line2_walk_1','pike_ready_line3_walk_1','sps_stand_to_pike_ready_line2','sps_stand_to_pike_ready_line3','pike_ready_line_1','elephant_charge_attack_01','elephant_rider_charge_attack_01','elephant_rider_walk','elephant_charge','elephant_rider_charge','sps_knockdown_b2_fd','sps_knockback_b_1','elephant_walk','elephant_celebration_02','sps_stand_to_pike_ready','pike_ready_line1_walk_1','horse_gallop','horse_walk','horse_rider_gallop','gen_breathe_idle','sws_sync_atk_001','sws_sync_def_001','sws_combat_ready_idle_1','sws_cr_heavy_walk_191cm','sws_raise_shield']:
        hits=[k for k in index if k.endswith('/'+clip+'.anim') and index[k][0].name=='data.pack']
        if clip=='horse_gallop':hits=[k for k in hits if '/horse_rider/cycles/horse/' in k]
        if len(hits)!=1:raise ValueError((clip,hits))
        paths+=hits
    for path in paths:
        assert index[path][0].name=='data.pack',path
        (animation_dir/Path(path).name).write_bytes(raw(path))
    (animation_dir/'来源.json').write_text(json.dumps(paths,indent=2),'utf8')
    spec=(ROOT/'Codex执行规格书.md').read_text('utf8').split('## 2.')[1].split('## 3.')[0]
    keys=re.findall(r'\x60((?:variantmeshes|rigidmodels)/[^\x60]+\.rigid_model_v2)\x60',spec)
    col=next(k for k in index if k.endswith('/greek_temple_columns_single_piece01_destruct01.rigid_model_v2') and index[k][0].name=='models2.pack')
    keys.append(col)
    if any(k not in index for k in keys):raise RuntimeError([(k,[p for p in index if p.endswith('/'+Path(k).name)]) for k in keys if k not in index])
    manifest={Path(k).stem:convert(Path(k).stem,k) for k in dict.fromkeys(keys)}
    for name in ['dk_caucassian_skin_female','dk_lead_dress_eastern_egypt_female','celtic_female_hair01_brown','roman_hair_grey_01','circlet_gold_01','circlet_silver_01','briton_torc_a_gold','briton_torc_b_silver','crate_piece01_destruct01','dk_female_eastern_head1_skin1','roman_montefortino2','roman_montefortino3','roman_arrow','roman_marchingcamp_standardeagle_piece01_destruct01']:
        k=next((p for p in index if p.endswith('/'+name+'.rigid_model_v2')),None)
        if k:manifest[name]=convert(name,k)
    (LIB/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False),'utf8')
    for name,entry in manifest.items():
        for slots in entry['materials']:
            for slot,t in slots.items():
                if t.get('missing'):print('MISSING',name,slot,t['source'])
if __name__ == '__main__':
    extract()
