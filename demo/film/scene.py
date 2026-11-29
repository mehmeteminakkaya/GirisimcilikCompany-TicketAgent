"""blender --background --python film/scene.py -- <kare adı> [genişlik] [örnek]"""
import bpy, bmesh, math, sys, os
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, "tex")
OUT = os.path.join(HERE, "out")
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SHOT = args[0] if args else "hero"
WID = int(args[1]) if len(args) > 1 else 1920
SPP = int(args[2]) if len(args) > 2 else 160
TW, TH, TZ = 2.4, 1.0, 0.016

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
pref = bpy.context.preferences.addons["cycles"].preferences
for kind in ("OPTIX", "CUDA"):
    try:
        pref.compute_device_type = kind
        pref.get_devices()
        for dv in pref.devices:
            dv.use = dv.type == kind
        sc.cycles.device = "GPU"
        break
    except Exception as e:
        print("device", kind, e)
sc.cycles.samples = SPP
sc.cycles.use_adaptive_sampling = True
sc.cycles.adaptive_threshold = 0.012
sc.cycles.use_denoising = True
sc.cycles.denoiser = "OPENIMAGEDENOISE"
sc.cycles.max_bounces = 10
sc.cycles.transmission_bounces = 8
sc.render.resolution_x = WID
sc.render.resolution_y = int(WID * 9 / 16)
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Punchy"
sc.view_settings.exposure = 0.25
sc.render.image_settings.file_format = "PNG"


def img(name, data=True):
    i = bpy.data.images.load(os.path.join(TEX, name), check_existing=True)
    if data:
        i.colorspace_settings.name = "Non-Color"
    return i


# ---------------------------------------------------------------- malzeme
def ticket_material(back=0.0, inkf="ink.png"):
    m = bpy.data.materials.new("bilet")
    m.use_nodes = True
    nt = m.node_tree
    n, l = nt.nodes, nt.links
    n.clear()
    out = n.new("ShaderNodeOutputMaterial")
    uv = n.new("ShaderNodeUVMap"); uv.uv_map = "UV"

    def tex(name):
        t = n.new("ShaderNodeTexImage"); t.image = img(name); t.interpolation = "Cubic"; t.extension = "EXTEND"
        l.new(uv.outputs[0], t.inputs[0])
        return t

    rel, pap, ink, guil, holo, thick, water, blind = (tex(x if "." in x else x + ".png") for x in ("relief", "paper", inkf, "guil", "holo", "thick", "water", "blind"))
    b1 = n.new("ShaderNodeBump"); b1.inputs["Distance"].default_value = 0.013; b1.inputs["Strength"].default_value = 1.0
    l.new(rel.outputs[0], b1.inputs["Height"])
    b2 = n.new("ShaderNodeBump"); b2.inputs["Distance"].default_value = 0.0042; b2.inputs["Strength"].default_value = 0.85
    l.new(pap.outputs[0], b2.inputs["Height"]); l.new(b1.outputs[0], b2.inputs["Normal"])

    def mixc(a, b, fac, mode="MIX"):
        x = n.new("ShaderNodeMix"); x.data_type = "RGBA"; x.blend_type = mode
        l.new(fac, x.inputs[0]) if not isinstance(fac, float) else setattr(x.inputs[0], "default_value", fac)
        for s, v in ((6, a), (7, b)):
            l.new(v, x.inputs[s]) if not isinstance(v, tuple) else setattr(x.inputs[s], "default_value", v)
        return x.outputs[2]

    def mul(a, k):
        x = n.new("ShaderNodeMath"); x.operation = "MULTIPLY"; l.new(a, x.inputs[0]); x.inputs[1].default_value = k
        return x.outputs[0]

    base = mixc((0.90, 0.885, 0.86, 1), (0.30, 0.42, 0.50, 1), mul(guil.outputs[0], 0.55))
    base = mixc(base, (0.025, 0.027, 0.032, 1), ink.outputs[0])
    p = n.new("ShaderNodeBsdfPrincipled")
    l.new(base, p.inputs["Base Color"]); p.inputs["Roughness"].default_value = 0.82
    p.inputs["Sheen Weight"].default_value = 0.12
    l.new(b2.outputs[0], p.inputs["Normal"])
    tr = n.new("ShaderNodeBsdfTranslucent")
    wc = n.new("ShaderNodeValToRGB"); l.new(water.outputs[0], wc.inputs[0])
    wc.color_ramp.elements[0].position = 0.12; wc.color_ramp.elements[0].color = (0.50, 0.37, 0.26, 1)
    wc.color_ramp.elements[1].position = 0.92; wc.color_ramp.elements[1].color = (1.0, 0.97, 0.91, 1)
    tcol = mixc(wc.outputs[0], (0.002, 0.002, 0.002, 1), ink.outputs[0])
    l.new(tcol, tr.inputs[0]); l.new(b2.outputs[0], tr.inputs["Normal"])
    ms = n.new("ShaderNodeMixShader"); ms.inputs[0].default_value = back
    l.new(p.outputs[0], ms.inputs[1]); l.new(tr.outputs[0], ms.inputs[2])
    # hologram: metal üstünde ince film
    h = n.new("ShaderNodeBsdfPrincipled")
    h.inputs["Base Color"].default_value = (0.93, 0.94, 0.96, 1); h.inputs["Metallic"].default_value = 1.0; h.inputs["Roughness"].default_value = 0.16
    mr = n.new("ShaderNodeMapRange"); l.new(thick.outputs[0], mr.inputs[0]); mr.inputs[3].default_value = 260; mr.inputs[4].default_value = 980
    # kırınım: renk, bakış açısı + ışık yönü + desen fazından gelir
    geo = n.new("ShaderNodeNewGeometry")
    dt = n.new("ShaderNodeVectorMath"); dt.operation = "DOT_PRODUCT"; l.new(geo.outputs["Incoming"], dt.inputs[0]); dt.inputs[1].default_value = (0.82, 0.35, 0.45)
    ph = n.new("ShaderNodeMath"); ph.operation = "MULTIPLY_ADD"; l.new(dt.outputs["Value"], ph.inputs[0]); ph.inputs[1].default_value = 2.6
    tm = n.new("ShaderNodeMath"); tm.operation = "MULTIPLY"; l.new(thick.outputs[0], tm.inputs[0]); tm.inputs[1].default_value = 1.55; l.new(tm.outputs[0], ph.inputs[2])
    fr = n.new("ShaderNodeMath"); fr.operation = "FRACT"; l.new(ph.outputs[0], fr.inputs[0])
    hs = n.new("ShaderNodeCombineColor"); hs.mode = "HSV"; l.new(fr.outputs[0], hs.inputs[0]); hs.inputs[1].default_value = 0.78; hs.inputs[2].default_value = 1.0
    l.new(hs.outputs[0], h.inputs["Base Color"])
    h.inputs["Anisotropic"].default_value = 0.7; h.inputs["Coat Weight"].default_value = 0.6; h.inputs["Coat Roughness"].default_value = 0.05
    b3 = n.new("ShaderNodeBump"); b3.inputs["Distance"].default_value = 0.0015; l.new(thick.outputs[0], b3.inputs["Height"]); l.new(b1.outputs[0], b3.inputs["Normal"]); l.new(b3.outputs[0], h.inputs["Normal"])
    mh = n.new("ShaderNodeMixShader"); l.new(holo.outputs[0], mh.inputs[0]); l.new(ms.outputs[0], mh.inputs[1]); l.new(h.outputs[0], mh.inputs[2])
    l.new(mh.outputs[0], out.inputs[0])
    return m


def gilt():
    m = bpy.data.materials.new("yaldiz"); m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (0.95, 0.50, 0.24, 1); p.inputs["Metallic"].default_value = 1; p.inputs["Roughness"].default_value = 0.22
    return m


# ---------------------------------------------------------------- geometri: eğrilebilen ince plaka
def outline():
    pts, r, px = [], 0.03, TW * 0.78
    def arc(cx, cy, rad, a0, a1, k=14):
        for i in range(k + 1):
            a = math.radians(a0 + (a1 - a0) * i / k); pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    nr = 0.05
    arc(r, r, r, 180, 270); arc(px, 0, nr, 180, 0); arc(TW - r, r, r, 270, 360); arc(TW - r, TH - r, r, 0, 90); arc(px, TH, nr, 0, -180); arc(r, TH - r, r, 90, 180)
    return pts


def make_ticket(mat, edge, curl=0.0, twist=0.0, name="bilet"):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "2D"; cu.fill_mode = "BOTH"; cu.extrude = TZ / 2
    def spl(p):
        s = cu.splines.new("POLY"); s.points.add(len(p) - 1)
        for q, (x, y) in zip(s.points, p): q.co = (x, y, 0, 1)
        s.use_cyclic_u = True
    spl(outline())
    px, k = TW * 0.78, 27
    for i in range(k):
        y = 0.085 + (TH - 0.17) * i / (k - 1)
        spl([(px + 0.0075 * math.cos(a * math.pi / 8), y + 0.0075 * math.sin(a * math.pi / 8)) for a in range(16)])
    o = bpy.data.objects.new(name, cu); sc.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    bpy.ops.object.convert(target="MESH")
    o = bpy.context.object
    bm = bmesh.new(); bm.from_mesh(o.data)
    for i in range(1, 60):
        g = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=g, plane_co=(TW * i / 60, 0, 0), plane_no=(1, 0, 0), dist=1e-6)
    for i in range(1, 20):
        g = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=g, plane_co=(0, TH * i / 20, 0), plane_no=(0, 1, 0), dist=1e-6)
    uvl = bm.loops.layers.uv.new("UV")
    for f in bm.faces:
        side = abs(f.normal.z) < 0.5
        f.material_index = 1 if side else 0
        f.smooth = not side
        for lp in f.loops:
            lp[uvl].uv = (lp.vert.co.x / TW, lp.vert.co.y / TH)
    for v in bm.verts:
        x, y = v.co.x - TW / 2, v.co.y - TH / 2
        v.co.z += curl * (x ** 2) * 0.5 + curl * 0.35 * (x + 0.4) ** 3 * 0.25 + twist * x * y
        v.co.x, v.co.y = x, y
    bm.to_mesh(o.data); bm.free()
    o.data.materials.clear(); o.data.materials.append(mat); o.data.materials.append(edge)
    try: o.data.set_sharp_from_angle(angle=math.radians(40))
    except Exception: pass
    return o


def area(loc, target, size, power, color=(1, 1, 1), sy=None, spread=180):
    d = bpy.data.lights.new("isik", "AREA"); d.energy = power; d.size = size; d.color = color; d.spread = math.radians(spread)
    if sy: d.shape = "RECTANGLE"; d.size_y = sy
    o = bpy.data.objects.new("isik", d); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(o)
    return o


def camera(loc, target, lens, f=None, focus=None):
    c = bpy.data.cameras.new("cam"); o = bpy.data.objects.new("cam", c); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); c.lens = lens
    if f:
        c.dof.use_dof = True; c.dof.aperture_fstop = f; c.dof.focus_distance = (Vector(focus or target) - Vector(loc)).length
    sc.camera = o
    return o


def world(color, strength):
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    b = w.node_tree.nodes["Background"]; b.inputs[0].default_value = (*color, 1); b.inputs[1].default_value = strength


def backdrop(color, z=-0.6, rough=0.9):
    bm = bmesh.new()
    prof = [(-14, z), (3.0, z)] + [(3.0 + 4 * math.sin(a), z + 4 - 4 * math.cos(a)) for a in [i * math.pi / 2 / 24 for i in range(1, 25)]] + [(7.0, 18)]
    rows = [[bm.verts.new((x, y, zz)) for x in (-22, 22)] for y, zz in prof]
    for a, b in zip(rows, rows[1:]): bm.faces.new((a[0], a[1], b[1], b[0])).smooth = True
    me = bpy.data.meshes.new("fon"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("fon", me); sc.collection.objects.link(o)
    m = bpy.data.materials.new("fon"); m.use_nodes = True; p = m.node_tree.nodes["Principled BSDF"]; p.inputs["Base Color"].default_value = (*color, 1); p.inputs["Roughness"].default_value = rough
    me.materials.append(m)
    return o


def gobo(loc, target, slats=9, gap=0.16, w=3.4):
    """Panjur gölgesi: ışığın önünde çıtalar."""
    q = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y")
    for i in range(slats):
        bpy.ops.mesh.primitive_plane_add(size=1); o = bpy.context.object; o.scale = (w, gap * 0.5, 1); o.rotation_mode = "QUATERNION"; o.rotation_quaternion = q
        o.location = Vector(loc) + q @ Vector((0, (i - slats / 2) * gap, 0)); o.visible_camera = False
        m = bpy.data.materials.new("k"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0, 0, 0, 1); o.data.materials.append(m)


# ---------------------------------------------------------------- kareler
if SHOT == "macro":
    t = make_ticket(ticket_material(0.04), gilt(), 0.05, 0.02)
    world((0.75, 0.83, 0.95), 0.42)
    area((-3.2, 1.3, 0.75), (0, 0, 0), 0.5, 170, (1, 0.86, 0.68), 0.9)
    area((0.5, 3.4, 1.6), (0, 0.2, 0), 3.0, 120, (1, 0.97, 0.92), 1.4)
    area((-2.6, 2.6, 2.2), (0, 0, 0), 0.5, 60, (0.85, 0.92, 1), 2.4)
    area((2.4, 2.2, 1.4), (0.4, 0, 0), 1.2, 16, (0.72, 0.84, 1), 2.0)
    area((0.75, 1.9, 0.75), (0.63, 0, 0), 0.5, 20, (1, 1, 1), 1.6)
    camera((-0.62, -1.02, 0.46), (0.02, -0.02, 0.0), 62, 1.6, (-0.28, -0.12, 0.0))
elif SHOT == "hero":
    t = make_ticket(ticket_material(0.04), gilt(), 0.16, 0.06)
    t.location = (0.05, 0.3, 0.52); t.rotation_euler = (math.radians(62), math.radians(-9), math.radians(17))
    world((0.80, 0.87, 0.97), 0.55); backdrop((0.80, 0.80, 0.79), -0.62)
    key = (-6.2, -3.0, 5.0); area(key, (0, 0.6, 0.4), 0.14, 3900, (1, 0.82, 0.60)); gobo((-3.4, -1.4, 2.9), (0, 0.6, 0.4), 9, 0.46, 5)
    area((4.6, -1.2, 2.6), (0, 0.3, 0.5), 2.0, 70, (0.70, 0.83, 1), 3.2); area((0.4, -2.2, 4.4), (0.2, 0.3, 0.5), 5.0, 130, (1, 1, 1), 0.7); area((-3.5, -3.4, 0.8), (0, 0.3, 0.5), 0.6, 60, (1, 0.95, 0.9), 2.6)
    camera((0.25, -4.7, 0.98), (0.05, 0.3, 0.50), 62, 2.8, (0.05, 0.1, 0.5))
elif SHOT == "water":
    t = make_ticket(ticket_material(0.72), gilt(), 0.10, 0.05)
    t.location = (0, 0, 0.5); t.rotation_euler = (math.radians(84), math.radians(-4), math.radians(-11))
    world((0.72, 0.80, 0.94), 0.45); backdrop((0.78, 0.78, 0.78), -0.5)
    area((0.35, 2.3, 0.75), (0, 0, 0.5), 2.2, 1050, (1, 0.84, 0.62)); area((-3.0, -2.6, 2.2), (0, 0, 0.5), 2.0, 26, (0.72, 0.83, 1)); area((2.6, -1.6, 1.2), (0.6, 0, 0.5), 0.6, 18, (1, 1, 1), 1.8)
    area((-1.2, -3.2, 2.6), (-0.4, 0, 0.5), 3.0, 60, (1, 1, 1), 0.8)
    camera((-0.15, -4.8, 0.72), (0, 0, 0.50), 62, 3.2, (0, -0.1, 0.5))
elif SHOT == "thousand":
    mat, ed = ticket_material(0.04), gilt()
    src = make_ticket(mat, ed, 0.03, 0.0); src.hide_render = True
    N = 240
    for i in range(N):
        o = src.copy(); o.hide_render = False; sc.collection.objects.link(o)
        a = i * 0.061; r = 2.0
        o.location = (math.cos(a) * r, math.sin(a) * r, i * 0.0215); o.rotation_euler = (math.radians(3), math.radians(-7), a)
    world((0.80, 0.87, 0.97), 0.55); backdrop((0.80, 0.80, 0.79), -0.2)
    area((-6, -4, 8), (0, 0, 1), 0.25, 4200, (1, 0.82, 0.60)); area((4, 1, 8), (0, 0, 2), 4, 420, (0.85, 0.92, 1), 4)
    camera((1.2, -6.6, 11.6), (0.0, 0.0, 2.3), 50, 2.2, (0, -2.0, 5.0))

os.makedirs(OUT, exist_ok=True)
sc.render.filepath = os.path.join(OUT, f"{SHOT}.png")
bpy.ops.render.render(write_still=True)
print("YAZILDI", sc.render.filepath)
