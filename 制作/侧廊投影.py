"""从石室斜光母版调整送葬间距、石面反光与鹰徽的投影比例。"""
from math import radians
from pathlib import Path
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '制作'))
from 共用 import ROOT, RT, configure
from 展映摄影 import clock, keyed, point_from
from 展映场务 import fcurves
from 缓歌复剪 import prop

SOURCE = ROOT / '壁画铁影·好了歌（石室斜光）.blend'
TARGET = ROOT / '壁画铁影·好了歌（侧廊投影）.blend'


def match_paving(intro, stage):
    stones = [ob for ob in intro.objects if ob.name.startswith('序 · 残铺石')]
    if not stones:
        raise ValueError('序曲缺少铺石')
    for ob in stones:
        other = stage.objects[ob.name.removeprefix('序 · ')]
        ob.delta_location = other.delta_location
    return len(stones)


def adjust(scene):
    # Rotate the complete procession together, including all six hand targets.
    # In the oblique beam the two lines of bearers then fall between one another.
    train = scene.objects['展映 · 王柩进场']
    train.delta_rotation_euler.z = radians(-10)
    roof = scene.objects['华盖 · 木架']
    roof.scale = (.86, .67, .95)
    canopy = scene.objects['王柩 · 双坡华盖']
    for vertex in canopy.data.vertices:
        z = vertex.co.z
        if z > 1.06:
            vertex.co.z = 1.06 + (z - 1.06) * .52
    canopy.data.update()

    lamp = prop(scene, '展映 · 古代投影主灯')
    # Move the light and its aim on the same time marks. The old mount and
    # fixed optics take over again before the equestrian statue enters.
    for curve in fcurves(lamp):
        if curve.data_path in ('location', 'rotation_euler'):
            for key in reversed(list(curve.keyframe_points)):
                if clock(scene, 11.5) <= key.co.x <= clock(scene, 18.55):
                    curve.keyframe_points.remove(key)
            curve.update()
    for t, pos, aim in [
        (11.5, (-3.12, -7.65, 1.01), (.76, 0, 1.42)),
        (13.2, (-3.25, -7.65, .93), (.92, 0, 1.41)),
        (16.25, (-3.25, -7.65, .93), (.92, 0, 1.41)),
        (18.55, (-1.68, -7.53, .94), (.28, 0, 1.54)),
    ]:
        keyed(scene, lamp, 'location', [(t, pos)])
        keyed(scene, lamp, 'rotation_euler', [(t, point_from(pos, aim))])
    for light in (lamp, scene.objects['缓歌 · 廊口借光']):
        keyed(scene, light.data, 'shadow_soft_size',
              [(10.2, .064), (13, .098), (16.25, .095), (18.65, .072), (20.8, .058)])

    # A shallow, diffuse reflection from the side jamb lights the visible stone
    # and outer moulding without a bright stripe at the column's edge.
    data = bpy.data.lights.new('侧廊 · 石壁反光', 'AREA')
    bounce = bpy.data.objects.new(data.name, data)
    scene.collection.objects.link(bounce)
    bounce.location = (3.5, -2.55, 3.45)
    bounce.rotation_euler = point_from(bounce.location, (.2, -.03, 1.4))
    data.shape = 'RECTANGLE'
    data.size = 2.4
    data.size_y = 2.6
    data.use_temperature = True
    data.temperature = 4350
    # The stone-only receiver set follows the main floor and wall spill.
    receivers = bpy.data.collections.new('侧廊反光 · 石材')
    relief = prop(scene, '掠墙光').light_linking.receiver_collection
    paving = prop(scene, '门外地面反光').light_linking.receiver_collection
    for ob in set(relief.objects) | set(paving.objects):
        receivers.objects.link(ob)
    bounce.light_linking.receiver_collection = receivers
    keyed(scene, data, 'energy', [(10, 0), (11.6, 10), (14.2, 19), (17.6, 17),
                                  (20.8, 12), (23, 4), (26, 2), (29, 0),
                                  (40.8, 0), (43, 9), (49.4, 8), (55, 11),
                                  (60, 6), (67.5, 6), (70.8, 0), (76.5, 0)])

    # Scale the casting about the socket, retaining the joint with the pole.
    eagle = scene.objects['帝国 · 展翼金鹰铸件']
    socket = Vector((0, 0, .225))
    for vertex in eagle.data.vertices:
        vertex.co = socket + .8 * (vertex.co - socket)
    eagle.data.update()


def main():
    assert Path(bpy.data.filepath).resolve() == SOURCE
    configure()
    stage = bpy.data.scenes['壁画与铁影']
    bpy.context.window.scene = stage
    adjust(stage)
    match_paving(bpy.data.scenes['序曲 · 完整壁画'], stage)
    proof = RT / 'preview' / '侧廊复核'
    for scene in bpy.data.scenes:
        scene.render.filepath = str(proof / '####')
    if os.environ.get('MOSAIC_LIGHT_TEST') == '1':
        from 展映出片 import _single
        stage.render.resolution_x, stage.render.resolution_y = 1920, 1080
        stage.render.resolution_percentage = 50
        stage.cycles.samples = 36
        stage.render.image_settings.file_format = 'JPEG'
        stage.render.image_settings.color_mode = 'RGB'
        stage.render.image_settings.quality = 95
        for frame in (337, 390, 451, 1615, 1075, 1328):
            _single(stage, frame - 240, proof / f'{frame:04d}.jpg', (960, 540))
        return
    for scene in bpy.data.scenes:
        scene.render.filepath = str(RT / 'frames' / '侧廊投影' / '####')
        scene.frame_set(1)
    bpy.context.window.scene = bpy.data.scenes['总剪辑']
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET), compress=True)


if __name__ == '__main__':
    main()
