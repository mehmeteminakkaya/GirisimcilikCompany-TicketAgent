"""Düz bilet katmanları (saydam zemin): blender -b --python film/flat.py -- flat-full 2400 160"""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "scene.py"), encoding="utf8").read().split("# ---------------------------------------------------------------- kareler")[0]
exec(src.replace("os.path.abspath(__file__)", "r'%s'" % os.path.join(HERE, "scene.py")))
full = SHOT == "flat-full"
mat = ticket_material(0.03, "ink2.png")
if not full:
    for x in list(mat.node_tree.nodes):
        if x.type == "TEX_IMAGE" and any(k in x.image.name for k in ("ink2", "holo", "guil")):
            for l in list(x.outputs[0].links): mat.node_tree.links.remove(l)
        if x.type == "MIX_SHADER" and not x.inputs[0].is_linked and x.inputs[0].default_value > 0.2: x.inputs[0].default_value = 0.0
        if x.type == "MIX" and not x.inputs[0].is_linked: x.inputs[0].default_value = 0.0
        if x.type == "MATH" and x.operation == "MULTIPLY" and not x.inputs[0].is_linked: x.inputs[0].default_value = 0.0
        if x.type == "TEX_IMAGE" and "relief" in x.image.name:
            for l in list(x.outputs[0].links): mat.node_tree.links.remove(l)
t = make_ticket(mat, gilt(), 0.0, 0.0)
sc.render.film_transparent = True; sc.render.image_settings.color_mode = "RGBA"
sc.render.resolution_x, sc.render.resolution_y = WID, int(WID * 1040 / 2400)
world((0.90, 0.93, 0.98), 1.05); sc.view_settings.exposure = 0.55
area((-3.4, 2.2, 2.2), (0, 0, 0), 0.5, 420, (1, 0.90, 0.76)); area((3, -2.2, 3), (0, 0, 0), 2.5, 120, (0.75, 0.86, 1)); area((0, 2.6, 3.4), (0, 0, 0), 3, 160); area((-1.2, 0.8, 5.2), (0, 0, 0), 2.6, 240); area((1.8, -0.4, 5.0), (0.4, 0, 0), 1.6, 120)
c = camera((0, 0, 6), (0, 0, 0), 50); c.data.type = "ORTHO"; c.data.ortho_scale = TW * 1.0
sc.render.filepath = os.path.join(OUT, SHOT + ".png"); bpy.ops.render.render(write_still=True); print("KARE", SHOT)
