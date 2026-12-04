"""Measure caster motion on the physical wall against the same song clock."""
from pathlib import Path
import json
import sys
import bpy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from 共用 import RT, ROOT, CHECK, configure, digest
final=Path(bpy.data.filepath)
previous=RT/'十秒序曲与终章_旧节奏_0fc751572041.blend'
def measure(path):
    if Path(bpy.data.filepath)!=path:bpy.ops.wm.open_mainfile(filepath=str(path))
    configure()
    sc=bpy.data.scenes['壁画与铁影'];bpy.context.window.scene=sc
    leader=next(o for o in sc.objects if o.get('source')=='trecc_feather_hd_01').parent
    heir=sc.objects['继位者 · 原生骨架']
    horse=sorted((o for o in sc.objects if o.type=='ARMATURE' and o.name.startswith('战马 · 源骨架')),key=lambda o:o.name)[1]
    roman_rigs=[next(c for c in h.children if c.type=='ARMATURE') for h in sc.objects if 'settled' in h]
    kneel=next(c for c in sc.objects['异乡 · 跪伏'].children if c.type=='ARMATURE')
    leadlabel='主投影 · 行营火与霜天';endlabel='罗马日光 · 铁鹰投影'
    rows=[('送葬',44,141,[(leader,'bn_head')],leadlabel),('授冠',189,272,[(heir,'bn_head')],leadlabel),
          ('鬓霜',455,555,[(leader,'bn_head')],leadlabel),('骑兵',899,947,[(horse,None)],leadlabel),
          ('跪伏前',975,1024,[(kneel,'bn_head')],leadlabel),
          ('罗马行进',1225,1330,[(rig,'bn_head') for rig in roman_rigs],endlabel)]
    stats={}
    for name,lo,hi,actors,light in rows:
        traces={r.name:[] for r,_ in actors};ankles=[]
        for f in range(lo,hi+1):
            sc.frame_set(f);sc.view_layers[0].update()
            dg=bpy.context.evaluated_depsgraph_get()
            origin=np.asarray(sc.objects[light].evaluated_get(dg).matrix_world.translation)
            for rig,b in actors:
                r=rig.evaluated_get(dg)
                body=next((o for o in rig.children if o.get('source') in ('roman_skin1_shape1','default_horse_a')),None)
                if body and body.evaluated_get(dg).hide_render:continue
                v=r.matrix_world.translation if b is None else r.matrix_world@r.pose.bones[b].matrix.translation
                v=np.array(v);wall=origin+(v-origin)*(-origin[1]/(v[1]-origin[1]))
                traces[rig.name].append((f,wall[[0,2]].copy()))
                if name=='送葬':
                    legs=[r.pose.bones['bn_'+s+'foot'].matrix.translation.y for s in ('left','right')]
                    ankles.append(legs[0]-legs[1])
        speed=[np.linalg.norm(b-a)*24 for tr in traces.values() for (f,a),(g,b) in zip(tr,tr[1:]) if g==f+1]
        stats[name]={'平均投影速度米每秒':round(float(np.mean(speed)),3),'P90米每秒':round(float(np.percentile(speed,90)),3)}
        if ankles:
            vals=np.array(ankles);hits=np.where(np.diff(np.sign(vals))!=0)[0]
            if len(hits)>1:stats[name]['左右脚交替间隔秒']=round(float(np.median(np.diff(hits)))/24,3)
    return stats
results={'旧版':measure(previous),'慢歌版':measure(final)}
for part in results['慢歌版']:
    a=results['旧版'][part]['平均投影速度米每秒'];b=results['慢歌版'][part]['平均投影速度米每秒']
    print(part,a,b,round(100*(1-b/a),1),flush=True)
results['工程SHA256']=digest(final)
(CHECK/'慢歌版·声画步速实测.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),'utf8')
