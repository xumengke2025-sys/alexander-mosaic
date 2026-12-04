from 送葬舞台 import *

def settle_after_charge():
    # A high sunset formerly projected the kneeling figure below the bottom
    # moulding. Keep its anatomy on the floor and move the projector instead.
    fixtures=[keylight]
    for light in fixtures:
        original=light.animation_data.action
        light.animation_data.action=original.copy()
        for f,target_z,mix in [(879,.38,0),(890,.42,.15),(915,.34,.95),
                               (930,.32,1),(951,.36,1),(978,.25,1),(1030,.18,1),
                               (1080,.19,1),(1107,.23,1),(1130,.35,0)]:
            shot.frame_set(f);bpy.context.view_layer.update()
            pos=light.location.copy();z=(target_z-pos.z)*mix
            key(light,'delta_location',f,(0,0,z))
            target=pos+light.rotation_euler.to_quaternion()@Vector((0,0,-1))*6.65
            offset=(target-(pos+Vector((0,0,z)))).to_track_quat('-Z','Y')
            turn=(light.rotation_euler.to_quaternion().inverted()@offset).to_euler()
            key(light,'delta_rotation_euler',f,turn)
    h=shot.objects['异乡 · 跪伏'];h.scale=(1.06,)*3
    paths(h,[(966,1.51,-1.14,0,-64),(1003,.86,-1.14,0,-55),
             (1023,.82,-1.14,0,-47),(1110,.82,-1.14,0,-47)])
    ground_kneel()

def ground_kneel():
    h=shot.objects['异乡 · 跪伏']
    body=next(o for o in h.children_recursive if o.get('source')=='roman_skin1_shape1')
    graph=bpy.context.evaluated_depsgraph_get()
    heights=[]
    for f in range(966,1111):
        shot.frame_set(f);bpy.context.view_layer.update()
        ev=body.evaluated_get(graph)
        coords=np.empty(len(ev.data.vertices)*3,'f');ev.data.vertices.foreach_get('co',coords)
        row=np.array(ev.matrix_world)[2]
        low=(coords.reshape(-1,3)@row[:3]+row[3]).min()
        heights.append(h.delta_location.z-float(low))
    for f,height in enumerate(heights,966):key(h,'delta_location',f,(0,0,height),True)
