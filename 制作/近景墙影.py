"""侧廊母版的近景摄影。用壁面上的取景宽度编排镜头，并给前方的地影留出完整铺面。"""
from math import pi
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from 共用 import ROOT, RT, configure
from 展映共用 import master_frame, local_frame
from 展映场务 import keyframes
from 展映摄影 import point_from

SOURCE = ROOT / '壁画铁影·好了歌（侧廊投影）.blend'
TARGET = ROOT / '壁画铁影·好了歌（近景墙影）.blend'

# Master time, centre of the view on the wall (x,z), width there, camera y,z.
# The shift lens holds the column verticals while the camera travels laterally.
STAGE = [
    (9.55, -.35, 1.60, 6.95, -7.55, 1.04),
    (10.15, -.42, 1.57, 6.90, -7.55, 1.02),
    (12.25, -1.20, 1.43, 6.38, -7.55, .93),
    (13.50, -1.27, 1.38, 6.42, -7.55, .88),
    (15.25, -.24, 1.37, 6.61, -7.55, .88),
    (16.50, .52, 1.37, 6.92, -7.55, .88),
    (17.55, .42, 1.36, 6.87, -7.55, .88),
    (18.70, .18, 1.34, 6.32, -7.55, .88),
    (20.15, .54, 1.33, 6.18, -7.55, .88),
    (21.40, .86, 1.35, 6.42, -7.55, .88),
    (23.20, .40, 1.81, 7.87, -7.62, .78),
    (39.85, .40, 1.81, 7.87, -7.62, .78),
    (41.05, 0, 1.82, 8.60, -7.62, .69),
    (45.35, 0, 1.82, 8.60, -7.62, .69),
    (46.05, .27, 1.60, 7.94, -7.62, .76),
    (47.45, -.66, 1.08, 6.67, -7.48, .82),
    (48.78, .03, 1.05, 6.42, -7.48, .82),
    (49.78, .70, 1.05, 6.51, -7.48, .82),
    (51.60, .13, 1.16, 7.08, -7.55, .84),
    (56.20, .13, 1.16, 7.08, -7.55, .84),
    (58.85, .85, 1.11, 7.06, -7.55, .82),
    (60.60, 1.05, 1.05, 6.93, -7.55, .78),
    (63.15, .39, 1.04, 7.32, -7.62, .74),
    (65.05, -.22, 1.10, 7.90, -7.72, .74),
    (67.22, -.32, 1.31, 7.98, -7.72, .74),
    (68.40, -.32, 1.31, 7.98, -7.72, .74),
    (70.30, .00, 1.42, 7.62, -7.68, .90),
    (72.50, .02, 1.88, 7.30, -7.72, 1.34),
    (76.50, .02, 1.90, 7.58, -7.95, 1.44),
]


def opening(intro):
    bpy.context.window.scene = intro
    original = intro.camera
    records = []
    for f in [1, 13, 25, 37, 49, 60, 73, 85, 97, 109, 121, 133, 145]:
        intro.frame_set(f)
        deps = bpy.context.evaluated_depsgraph_get()
        cam = original.evaluated_get(deps)
        position = cam.matrix_world.translation.copy()
        focus = cam.data.dof.focus_object.evaluated_get(deps).matrix_world.translation
        records.append(((f - 1) / 24, tuple(position), tuple(cam.matrix_world.to_euler()),
                        cam.data.lens * 1.045, cam.data.shift_x, cam.data.shift_y,
                        (focus - position).length, cam.data.dof.aperture_fstop))
    # Aim through the mosaic during the descent from close detail to floor level.
    for t, pos, target, lens, shift in [
            (7.25, (.08, -6.38, 2.24), (.27, 0, 1.94), 45.8, .021),
            (8.38, (-.04, -7.10, 1.59), (.09, 0, 1.53), 42.4, .055)]:
        records.append((t, pos, tuple(point_from(pos, target)), lens, 0, shift,
                       (Vector(pos) - Vector(target)).length, 6.0))
    return records


def setup(sc, rows):
    data = sc.camera.data.copy()
    data.animation_data_clear()
    data.name = '近景移轴镜头 · ' + sc.name
    data.dof.focus_object = None
    data.dof.use_dof = True
    cam = bpy.data.objects.new('近景摄影机 · ' + sc.name, data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    clock = master_frame if sc.name.startswith('序曲') else local_frame
    channels = [(cam, 'location'), (cam, 'rotation_euler'), (data, 'lens'),
                (data, 'shift_x'), (data, 'shift_y'), (data.dof, 'focus_distance'),
                (data.dof, 'aperture_fstop')]
    for idx, (owner, path) in enumerate(channels, start=1):
        keyframes(owner, path, [(clock(sc, row[0]), row[idx]) for row in rows])


def frame_entrances(shot):
    # The six bearers, bier and all their hand targets share one travelling root.
    # Let the lead shoulder pass the jamb as the first sung line starts.
    train = shot.objects['展映 · 王柩进场']
    cart = shot.objects['拥立 · 仪车']
    for obj, beats in [
            (train, [(10, 0), (10.55, .34), (11.65, 1.11), (12.4, 1.15),
                     (14.15, .68), (15.95, 0)]),
            (cart, [(20.9, 0), (21.85, -.38), (23.08, -1.36),
                    (23.68, -1.57), (24.8, -.94), (26.7, 0)])]:
        offset = obj.delta_location.copy()
        positions = [(local_frame(shot, t), (offset.x + dx, offset.y, offset.z))
                     for t, dx in beats]
        keyframes(obj, 'delta_location', positions)

    # Preserve the wing cycles and staggered crossing. The last two bird
    # silhouettes must pass through lit stone as the phalanxes begin to enter.
    for index, size, drop in [(8, .27, -.48), (15, .39, -.67)]:
        bird = shot.objects[f'展映 · 渡鸦 · 翻翼 {index}']
        bird.scale = (size,) * 3
        bird.delta_location.z += drop


def main():
    assert Path(bpy.data.filepath).resolve() == SOURCE
    configure()
    intro = bpy.data.scenes['序曲 · 完整壁画']
    shot = bpy.data.scenes['壁画与铁影']
    frame_entrances(shot)
    rows = opening(intro)
    for t, x, z, width, y, height in STAGE:
        # Keep part of the move optical, so a nearby bearer never sweeps the
        # foreground as the camera hands the procession over to the coronation.
        cam_x = x * .68
        rows.append((t, (cam_x, y, height), (pi/2, 0, 0),
                     -y * 36 / width, (x - cam_x) / width,
                     (z - height) / width, -y, 6.3))
    for sc in (intro, shot):
        setup(sc, rows)
    from 两侧入阵 import block
    block(shot)
    for sc in bpy.data.scenes:
        sc.render.filepath = str(RT / 'frames' / '近景墙影' / '####')
        sc.frame_set(1)
    bpy.context.window.scene = bpy.data.scenes['总剪辑']
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET), compress=True)


if __name__ == '__main__':
    main()
