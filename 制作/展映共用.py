"""Map times on the delivered sound edit to the two scene clocks."""
def master_frame(scene, seconds):
    fps = scene.render.fps / scene.render.fps_base
    return 1 + round(seconds * fps)


def local_frame(scene, seconds):
    return master_frame(scene, seconds) - round(10 * scene.render.fps / scene.render.fps_base)
