"""把两军进场和战象冲锋按墙上的可见位置排演，接回原有碰撞与落地动作。"""
from math import radians
import bpy
import numpy as np
from mathutils import Vector

from 展映共用 import local_frame
from 展映场务 import fcurves, keyframes, solids
from 缓歌复剪 import prop


def ease(a, b, t):
    u = min(1.0, max(0.0, (t - a) / (b - a)))
    return u * u * (3 - 2 * u)


def write_interval(curve, values):
    begin, end = values[0][0], values[-1][0]
    for pt in reversed(list(curve.keyframe_points)):
        if begin <= pt.co.x <= end:
            curve.keyframe_points.remove(pt, fast=True)
    for f, v in values:
        pt = curve.keyframe_points.insert(f, v, options={'FAST'})
        pt.interpolation = 'LINEAR'
    curve.update()


def open_corridor(s):
    # The two co-located spotlights share the same aim and divide the old flux.
    # Light the doorway before the soldiers cross it so they emerge at the edge.
    primary = s.objects['脚手架 · 光照过渡']
    other = s.objects['缓歌 · 廊口借光']
    a = fcurves(primary).find('["主光总功率"]')
    b = fcurves(other.data).find('energy')
    values_a, values_b = [], []
    for frame in range(local_frame(s, 37.25), local_frame(s, 42.95) + 1):
        t = 10 + (frame - 1) / 24
        total = a.evaluate(frame) + b.evaluate(frame)
        fraction = ease(38.85, 40.78, t) - ease(40.92, 41.27, t)
        values_a.append((frame, total * (1 - fraction)))
        values_b.append((frame, total * fraction))
    write_interval(a, values_a)
    write_interval(b, values_b)
    lights = [prop(s, '展映 · 古代投影主灯'), other, s.objects['架内 · 骑像显出前的光'],
              s.objects['架内 · 透过木架的光']]
    seen = set()
    for light in lights:
        curve = fcurves(light.data).find('spot_size')
        if curve.as_pointer() in seen:
            continue
        seen.add(curve.as_pointer())
        samples = []
        for f in range(local_frame(s, 39.15), local_frame(s, 45.9) + 1):
            t = 10 + (f - 1) / 24
            width = ease(39.15, 41.05, t) - ease(43.80, 45.9, t)
            samples.append((f, curve.evaluate(f) + radians(15) * width))
        write_interval(curve, samples)


def travelling_group(s, name, roots, marks):
    group = bpy.data.objects.new(name, None)
    s.collection.objects.link(group)
    for ob in roots:
        if ob.parent is not None:
            raise ValueError(ob.name + ' 已有上级调度')
        ob.parent = group
    keyframes(group, 'location', [(local_frame(s, t), (x, 0, 0)) for t, x in marks])
    return group


def world_vertices(ob, graph):
    ev = ob.evaluated_get(graph)
    verts = np.empty(len(ev.data.vertices) * 3, np.float32)
    ev.data.vertices.foreach_get('co', verts)
    basis = np.asarray(ev.matrix_world)
    return verts.reshape(-1, 3) @ basis[:3, :3].T + basis[:3, 3]


def project(s, graph, verts):
    # The combat camera is level. Intersect the real primary rays with the
    # floor and wall, whichever they meet first; both planes share one image.
    light = np.asarray(prop(s, '展映 · 古代投影主灯').evaluated_get(graph).matrix_world.translation)
    ray = verts - light
    ground = np.full(len(ray), np.inf)
    np.divide(.004 - light[2], ray[:, 2], out=ground, where=ray[:, 2] < -.00001)
    distance = np.minimum(-light[1] / ray[:, 1], ground)
    hit = light + distance[:, None] * ray
    camera = s.camera.evaluated_get(graph)
    pos = np.asarray(camera.matrix_world.translation)
    width = -pos[1] * camera.data.sensor_width / camera.data.lens
    scale = -pos[1] / (hit[:, 1] - pos[1]) / width
    u = .5 - camera.data.shift_x + (hit[:, 0] - pos[0]) * scale
    return u, distance * scale


def follow_release(s, group):
    # First volley is already in flight while the mount is accelerating.
    # Carry launch points with the bows and leave the ground strikes in place.
    motion = fcurves(group).find('location', index=0)
    for ob in (o for o in s.objects if '俯射箭' in o.name and o.name.endswith('-0')):
        curves = fcurves(ob)
        paths = [curves.find('location', index=j) for j in range(3)]
        start, end = (round(k) for k in paths[0].range())
        offset = motion.evaluate(start)
        if abs(offset) < .001:
            continue
        marks = []
        for f in range(start, end + 1):
            p = Vector(tuple(curve.evaluate(f) for curve in paths))
            p.x += offset * (end - f) / (end - start)
            marks.append((f, p))
        orientations = []
        for j, (f, pos) in enumerate(marks):
            tang = marks[min(j + 1, len(marks) - 1)][1] - marks[max(0, j - 1)][1]
            q = tang.to_track_quat('X', 'Z')
            if orientations:
                q.make_compatible(orientations[-1][1])
            orientations.append((f, q))
        keyframes(ob, 'location', marks)
        keyframes(ob, 'rotation_quaternion', orientations)


def rear_ranks(s, group, side):
    """Stage four more ranks behind the existing first two, with six files apiece."""
    from math import cos, sin
    from random import Random
    from 撤架与对垒 import native
    from 展映场务 import keys

    left = side == '左'
    toward = 1 if left else -1
    source = s.objects[f'展映 · 枪阵 {3 if left else 1}排1列']
    source_rig = next(o for o in source.children if o.type == 'ARMATURE')
    walk = 'pike_ready_line2_walk_1'
    rng = Random(714 if left else 715)

    for row in range(4):
        for file in range(6):
            name = f'{side}翼 · 第{row + 3}排第{file + 1}列'
            root = bpy.data.objects.new(name, None)
            group.users_collection[0].objects.link(root)
            root.parent = group
            root['进场侧'] = side
            root['纵列排次'] = row + 3
            root.scale = (rng.uniform(.81, .90),) * 3
            root.rotation_euler.z = radians(toward * rng.uniform(84, 91))
            delay = .075 * row + .035 * (file % 3) + rng.uniform(0, .06)
            # Keep the flanks running into the frame even after the first files
            # have arrived. A slight diagonal uncovers helmets in projection.
            distance = 2.64 + .56 * row - .19 * file + .10 * (row % 2)
            y = -.43 - .47 * file - .12 * (row % 2)
            # The elephant takes the lane between the wall-side files and
            # those nearest the camera. Give the latter room as it passes.
            step_aside = -.80 if file >= 4 else .22 if file >= 2 else 0
            positions = [(40.57, 7.2 + .50 * row, 0), (41.34 + delay, distance + 3.45, 0),
                         (42.38 + delay, distance + 1.15, 0), (43.28 + delay, distance, 0),
                         (43.76 + delay, distance - .11, .42 * step_aside),
                         (44.22 + delay, distance - .08, step_aside),
                         (45.12 + delay, distance + .34, step_aside),
                         (46.20 + delay, distance + 1.33, .75 * step_aside),
                         (48.60 + delay, 7.8 + .5 * row, 0)]
            keys(s, root, 'location', [(t, (-toward * x, y + dy, 0)) for t, x, dy in positions])

            rig = source_rig.copy()
            rig.name = name + ' · 网骨'
            root.users_collection[0].objects.link(rig)
            rig.parent = root
            rig.animation_data_clear()
            native(s, rig, 'sps_stand_to_pike_ready_line2', 40.56, 42.20 + delay)
            native(s, rig, walk, 41.99 + delay, 49.72, 5, True,
                   rng.uniform(.77, 1.03), rng.randrange(22))

            guide = bpy.data.objects.new(name + ' · 枪轴', None)
            root.users_collection[0].objects.link(guide)
            guide.rotation_mode = 'QUATERNION'
            low = (16, 28, 41, 56)[row] + rng.uniform(-4, 4)
            marks = [(40.57, 74), (41.66 + delay, 69), (42.48 + delay, low + 18),
                     (43.37 + delay, low), (43.95 + delay, low - 3),
                     (44.53 + delay, low + 5), (45.37 + delay, low + 13),
                     (46.55 + delay, 61)]
            cant = rng.uniform(-.055, .055)
            keys(s, guide, 'rotation_quaternion', [
                (t, Vector((toward * cos(radians(deg)), cant, sin(radians(deg)))).to_track_quat('X', 'Z'))
                for t, deg in marks])
            shield = bpy.data.objects.new(name + ' · 盾面', None)
            root.users_collection[0].objects.link(shield)
            shield.rotation_euler = (radians(rng.uniform(4, 16)), radians(toward * -9),
                                     radians(toward * rng.uniform(28, 55)))
            for original in source_rig.children:
                ob = original.copy()
                ob.name = name + ' · ' + original['source']
                # The template is linked into the scene and into each lamp's
                # shadow-linking collection. Reproduce all of those memberships.
                for coll in original.users_collection:
                    coll.objects.link(ob)
                ob.parent = rig
                for mod in ob.modifiers:
                    if mod.type == 'ARMATURE':
                        mod.object = rig
                for con in ob.constraints:
                    if con.type == 'COPY_ROTATION':
                        con.target = guide if ob.parent_bone == 'bn_righthand' else shield


def rank_lighting(s):
    # Treat the wide source as three shares. The nearest files obscure all
    # three, while side fill can still reach the stone behind the farther files.
    key = prop(s, '展映 · 古代投影主灯')
    controller = s.objects['脚手架 · 光照过渡']
    path = '["纵列侧光"]'
    for t, value in [(40.48, 0), (41.16, 1), (47.10, 1), (48.85, 0)]:
        controller['纵列侧光'] = float(value)
        controller.keyframe_insert(data_path=path, frame=local_frame(s, t))
    base = key.data.animation_data.drivers.find('energy').driver.expression
    tiers = {}
    for actor in (ob for ob in s.objects if ob.get('进场侧')):
        file = int(actor.name.rsplit('排', 1)[1].strip('第列')) - 1
        for ob in solids(actor):
            tiers[ob] = file // 2
    lamps = [(key, '(1-.68*fill)')]
    for tier, share in [(1, .33), (2, .35)]:
        lamp = bpy.data.objects.new(f'纵列 · 第{tier}层侧光', key.data.copy())
        s.collection.objects.link(lamp)
        lamp.constraints.new('COPY_TRANSFORMS').target = key
        lamp.light_linking.receiver_collection = key.light_linking.receiver_collection
        pool = bpy.data.collections.new(lamp.name + ' · 遮挡')
        for ob in key.light_linking.blocker_collection.objects:
            if tiers.get(ob, 2) >= tier:
                pool.objects.link(ob)
        lamp.light_linking.blocker_collection = pool
        lamps.append((lamp, f'({share}*fill)'))
    for lamp, share in lamps:
        driver = lamp.data.animation_data.drivers.find('energy').driver
        v = driver.variables.new()
        v.name = 'fill'
        v.type = 'SINGLE_PROP'
        v.targets[0].id = controller
        v.targets[0].data_path = path
        driver.expression = f'({base})*{share}'

    # A low rake separates the helmet heights as the ranks approach. Restore
    # the original mark before the tusk contacts the foreground performer.
    z = fcurves(key).find('location', index=2)
    samples = []
    for frame in range(local_frame(s, 41.26), local_frame(s, 44.11) + 1):
        t = 10 + (frame - 1) / 24
        weight = ease(41.26, 42.14, t) - ease(43.46, 44.11, t)
        samples.append((frame, z.evaluate(frame) - .53 * weight))
    write_interval(z, samples)


def block(s):
    bpy.context.window.scene = s
    open_corridor(s)
    for side, sign in [('左', 1), ('右', -1)]:
        ranks = [o for o in s.objects if o.get('进场侧') == side]
        assert len(ranks) == 12
        wing = travelling_group(s, side + '翼 · 从画框进场', ranks, [
            (40.65, .94 * sign), (41.46, .94 * sign), (42.18, .91 * sign),
            (42.82, .66 * sign), (43.48, .31 * sign), (44.09, 0)])
        rear_ranks(s, wing, side)
    rank_lighting(s)
    elephant = s.objects['叙利亚战象']
    leading = [o for o in solids(elephant) if o.get('source') in {
        'elephant_syrian_v1', 'elephant_syrian_head_armor_v1', 'tusks_syrian_a', 'tusk_blades'}]
    assert len(leading) >= 3
    route = []
    for t, target in [(41.72, -.35), (42.30, -.21), (42.70, -.12), (42.95, -.065),
                      (43.10, -.019), (43.25, .045), (43.42, .15), (43.62, .33),
                      (43.82, .505), (44.00, .645)]:
        s.frame_set(local_frame(s, t))
        dg = bpy.context.evaluated_depsgraph_get()
        u, slope = project(s, dg, np.vstack([world_vertices(o, dg) for o in leading]))
        route.append((t, float(np.min((target - u) / slope))))
    route.append((44.14, 0.0))
    group = travelling_group(s, '战象 · 从最左画边冲入', [elephant], route)
    follow_release(s, group)
