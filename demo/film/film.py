"""Film kareleri: blender -b --factory-startup --python film/film.py -- <bölüm> <genişlik> <örnek> [ilk] [son] [adım]"""
import os, sys, math, time
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "scene.py"), encoding="utf8").read().split("# ---------------------------------------------------------------- kareler")[0]
exec(compile(src, os.path.join(HERE, "scene.py"), "exec"), dict(globals(), __file__=os.path.join(HERE, "scene.py")), globals()) if False else exec(src.replace("os.path.abspath(__file__)", "r'%s'" % os.path.join(HERE, "scene.py")))
from mathutils import Euler, Quaternion, Matrix

FIRST = int(args[3]) if len(args) > 3 else 0
LAST = int(args[4]) if len(args) > 4 else 10 ** 6
STEP = int(args[5]) if len(args) > 5 else 1
sc.render.use_persistent_data = True
sc.cycles.use_adaptive_sampling = True
sc.cycles.adaptive_threshold = 0.02
try:
    sc.cycles.denoising_use_gpu = True
except Exception:
    pass
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGB"


def ss(a, b, t):
    t = max(0.0, min(1.0, (t - a) / (b - a)))
    return t * t * (3 - 2 * t)


def ease(t):
    return t * t * t * (t * (6 * t - 15) + 10)


def lerp(a, b, t):
    return a + (b - a) * t


def vl(a, b, t):
    return Vector(a).lerp(Vector(b), t)


def aim(o, loc, target, roll=0.0):
    o.location = loc
    q = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y")
    o.rotation_euler = (q @ Quaternion((0, 0, 1), roll)).to_euler()


def aim_light(o, loc, target):
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def slats(n, gap, w, fill=0.5):
    e = bpy.data.objects.new("panjur", None); sc.collection.objects.link(e)
    m = bpy.data.materials.new("k"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0, 0, 0, 1)
    for i in range(n):
        bpy.ops.mesh.primitive_plane_add(size=1); o = bpy.context.object; o.scale = (w, gap * fill, 1); o.location = (0, (i - n / 2) * gap, 0); o.parent = e; o.visible_camera = False; o.data.materials.append(m)
    return e


def go(n, setup):
    d = os.path.join(OUT, SHOT); os.makedirs(d, exist_ok=True)
    for f in range(FIRST, min(n, LAST + 1), STEP):
        p = os.path.join(d, f"{f:03d}.png")
        if os.path.exists(p) and "--force" not in sys.argv:
            continue
        setup(f / (n - 1)); sc.render.filepath = p; t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print("KARE", SHOT, f, round(time.time() - t0, 1), flush=True)


HERO_LOC, HERO_ROT = (0.05, 0.3, 0.52), (math.radians(62), math.radians(-9), math.radians(17))

if SHOT in ("open", "water"):
    mat = ticket_material(0.04)
    mixn = [x for x in mat.node_tree.nodes if x.type == "MIX_SHADER" and not x.inputs[0].is_linked][0]
    t = make_ticket(mat, gilt(), 0.16, 0.06)
    world((0.80, 0.87, 0.97), 0.42); bg = sc.world.node_tree.nodes["Background"]
    bd = backdrop((0.80, 0.795, 0.785), -0.62)
    T0 = Vector((0, 0.6, 0.4))
    key = area((-6.2, -3.0, 5.0), T0, 0.14, 4300, (1, 0.80, 0.56))
    sl = slats(11, 0.46, 6)
    cool = area((4.6, -1.2, 2.6), (0, 0.3, 0.5), 2.0, 60, (0.66, 0.81, 1), 3.2)
    top = area((0.4, -2.2, 4.4), (0.2, 0.3, 0.5), 5.0, 110, (1, 1, 1), 0.7)
    side = area((-3.5, -3.4, 0.8), (0, 0.3, 0.5), 0.6, 60, (1, 0.95, 0.9), 2.6)
    back = area((0.35, 2.4, 0.9), (0, 0, 0.5), 2.4, 0, (1, 0.87, 0.70))
    cam = camera((0, -4, 1), (0, 0, 0), 62, 2.8)

    def light(k, warm=0.0):
        kp = vl((-6.6, -2.6, 4.7), (-5.4, -3.8, 5.4), k); aim_light(key, kp, T0)
        q = (T0 - kp).to_track_quat("-Z", "Y"); sl.rotation_mode = "QUATERNION"; sl.rotation_quaternion = q @ Quaternion((0, 0, 1), 0.10 - 0.16 * k)
        sl.location = kp + (T0 - kp) * 0.45 + q @ Vector((0, 0.36 * k, 0))

    if SHOT == "open":
        def setup(u):
            k = ease(u)
            t.location = HERO_LOC; t.rotation_euler = (HERO_ROT[0] + 0.03 * (1 - k), HERO_ROT[1], HERO_ROT[2] - 0.05 * (1 - k))
            bpy.context.view_layer.update(); M = t.matrix_world
            fp = M @ Vector((lerp(-0.86, -0.02, ss(0, 0.55, u)), lerp(-0.05, -0.02, u), 0.02))
            near = M @ Vector((lerp(-1.10, -0.55, ss(0, 0.6, u)), -0.78, 0.30))
            mid = M @ Vector((-0.1, -1.25, 1.35))
            far = Vector((0.25, -4.7, 0.98)); tf = Vector((0.05, 0.3, 0.50))
            a = near.lerp(mid, ss(0.15, 0.75, u)); loc = a.lerp(far, ss(0.42, 1.0, u)); tgt = fp.lerp(tf, ss(0.35, 0.95, u))
            aim(cam, loc, tgt, lerp(-0.16, 0, k)); cam.data.lens = lerp(64, 62, k); cam.data.dof.aperture_fstop = lerp(2.4, 3.4, ss(0.3, 1, u))
            cam.data.dof.focus_distance = (fp - loc).length
            light(k)
        go(120, setup)
    else:
        def setup(u):
            k = ease(u)
            t.location = vl(HERO_LOC, (0, 0.0, 0.5), k)
            q0, q1 = Euler(HERO_ROT).to_quaternion(), Euler((math.radians(87), math.radians(-2), math.radians(-9))).to_quaternion()
            t.rotation_mode = "QUATERNION"; t.rotation_quaternion = q0.slerp(q1, k)
            mixn.inputs[0].default_value = lerp(0.04, 0.58, ss(0.25, 0.85, u))
            bg.inputs[1].default_value = lerp(0.42, 0.30, k); key.data.energy = lerp(4300, 420, ss(0.1, 0.8, u)); cool.data.energy = lerp(60, 34, k); top.data.energy = lerp(110, 150, k); side.data.energy = lerp(60, 22, k)
            back.data.energy = 1700 * ss(0.3, 1.0, u); aim_light(back, (lerp(-1.6, 0.35, k), 2.4, 0.9), (0, 0, 0.5))
            loc = vl((0.25, -4.7, 0.98), (-0.1, -4.75, 0.66), k); tgt = vl((0.05, 0.3, 0.50), (0, 0, 0.5), k)
            aim(cam, loc, tgt); cam.data.dof.aperture_fstop = 3.2; cam.data.dof.focus_distance = (Vector(t.location) - loc).length - 0.05
            light(1 + 0.25 * k)
        go(72, setup)

elif SHOT == "spiral":
    mat, ed = ticket_material(0.03, "ink2.png"), gilt()
    src_o = make_ticket(mat, ed, 0.03, 0.0); src_o.hide_render = True
    N = 300; objs = []
    for i in range(N):
        o = src_o.copy(); o.hide_render = False; sc.collection.objects.link(o); objs.append(o)
    world((0.80, 0.87, 0.97), 0.30); backdrop((0.80, 0.795, 0.785), -0.2)
    key = area((-6, -4, 8), (0, 0, 1), 0.22, 5600, (1, 0.80, 0.56)); sl = slats(9, 0.9, 12, 0.34)
    area((4, 1, 8), (0, 0, 2), 4, 190, (0.72, 0.85, 1), 4)
    cam = camera((1.2, -6.6, 11.6), (0, 0, 2.3), 50, 2.4)

    def setup(u):
        grown = 46 + (N - 30) * ss(0.0, 0.93, u)
        spin = -0.9 * u
        for i, o in enumerate(objs):
            s = ss(0, 1, min(1, max(0, grown - i) / 7.0)); a = i * 0.061 + spin - (1 - s) * 0.9; r = 2.0 + (1 - s) * 1.6
            o.hide_render = s <= 0.001; o.location = (math.cos(a) * r, math.sin(a) * r, i * 0.0215 + (1 - s) * 1.1); o.rotation_euler = (math.radians(3) + (1 - s) * 0.5, math.radians(-7) - (1 - s) * 0.7, a)
        h = max(0.6, grown * 0.0215)
        aim(cam, (lerp(2.2, 1.0, u), lerp(-7.6, -5.4, ss(0, 1, u)), h + lerp(3.6, 5.6, u)), (0, 0, h - lerp(0.6, 2.2, u))); cam.data.lens = lerp(46, 40, u)
        cam.data.dof.focus_distance = (Vector((0, -2.6, h)) - cam.location).length
        kp = Vector((-6, -4, h + 5.5)); aim_light(key, kp, (0, 0, h - 1)); q = (Vector((0, 0, h - 1)) - kp).to_track_quat("-Z", "Y"); sl.rotation_mode = "QUATERNION"; sl.rotation_quaternion = q; sl.location = kp + (Vector((0, 0, h - 1)) - kp) * 0.4
    go(96, setup)

if SHOT == "phone":
    import json
    from bpy_extras.object_utils import world_to_camera_view
    PW, PH, PD, PR = 0.745, 1.55, 0.072, 0.118

    def rr(w, h, r, k=14):
        out = []
        for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
            for i in range(k + 1):
                a = math.radians(a0 + 90 * i / k); out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        return out

    def slab(w, h, r, d, bev, mat, z=0.0):
        cu = bpy.data.curves.new("s", "CURVE"); cu.dimensions = "2D"; cu.fill_mode = "BOTH"; cu.extrude = d / 2 - bev; cu.bevel_depth = bev; cu.bevel_resolution = 5; cu.offset = -bev
        p = rr(w, h, r); s = cu.splines.new("POLY"); s.points.add(len(p) - 1)
        for q, (x, y) in zip(s.points, p): q.co = (x, y, 0, 1)
        s.use_cyclic_u = True
        o = bpy.data.objects.new("s", cu); sc.collection.objects.link(o); bpy.context.view_layer.objects.active = o; o.select_set(True); bpy.ops.object.convert(target="MESH"); o = bpy.context.object; o.select_set(False)
        for f in o.data.polygons: f.use_smooth = True
        try: o.data.set_sharp_from_angle(angle=math.radians(35))
        except Exception: pass
        o.data.materials.clear(); o.data.materials.append(mat); o.location.z = z
        return o

    def m(name, color, metal, rough, **kw):
        x = bpy.data.materials.new(name); x.use_nodes = True; p = x.node_tree.nodes["Principled BSDF"]; p.inputs["Base Color"].default_value = (*color, 1); p.inputs["Metallic"].default_value = metal; p.inputs["Roughness"].default_value = rough
        for k, v in kw.items(): p.inputs[k.replace("_", " ")].default_value = v
        return x

    ti = m("titan", (0.60, 0.575, 0.54), 1, 0.27); glass = m("cam", (0.004, 0.004, 0.005), 0, 0.04, Coat_Weight=1.0, Coat_Roughness=0.0); scr = m("ekran", (0.0, 0.0, 0.0), 0, 0.5, Specular_IOR_Level=0.0)
    root = bpy.data.objects.new("telefon", None); sc.collection.objects.link(root)
    parts = [slab(PW, PH, PR, PD, 0.013, ti), slab(PW - 0.016, PH - 0.016, PR - 0.008, 0.012, 0.004, glass, PD / 2 - 0.002), slab(PW - 0.05, PH - 0.05, PR - 0.025, 0.002, 0.0004, scr, PD / 2 + 0.0052)]
    for sx, y, h in ((1, 0.28, 0.22), (-1, 0.40, 0.075), (-1, 0.24, 0.13), (-1, 0.07, 0.13)):
        b = slab(0.012, h, 0.005, 0.022, 0.003, ti); b.location = (sx * (PW / 2 + 0.002), y, 0); parts.append(b)
    for b in parts: b.parent = root
    world((0.80, 0.87, 0.97), 0.50); backdrop((0.80, 0.795, 0.785), -0.98)
    T0 = Vector((0, 1.0, 0.1)); key = area((-6, -3, 5), T0, 0.14, 4600, (1, 0.80, 0.56)); sl = slats(11, 0.5, 6)
    area((4.6, -1.2, 2.6), (0, 0.3, 0.3), 2.0, 70, (0.66, 0.81, 1), 3.2); area((-3.4, -2.6, 0.6), (0, 0, 0), 0.5, 50, (1, 0.96, 0.9), 3.0); area((2.2, -0.4, 0.2), (0, 0, 0), 0.25, 40, (1, 1, 1), 2.6)
    cam = camera((0, -6, 0), (0, 0, 0), 85, 3.2)

    def setup(u):
        k = ease(u); e = 1 - k
        root.rotation_euler = (math.radians(90) - 0.62 * e, 0.28 * e, -1.05 * e); root.location = (0.42 * e, 0.5 * e, -0.02 - 0.35 * e)
        aim(cam, vl((0.9, -4.6, 0.75), (0, -7.95, 0), k), vl((0.1, 0, -0.06), (0, 0, 0), k), 0.05 * e); cam.data.lens = lerp(78, 85, k); cam.data.dof.focus_distance = (cam.location - root.location).length - 0.04
        kp = vl((-6.4, -2.6, 4.9), (-5.6, -3.4, 5.3), k); aim_light(key, kp, T0); q = (T0 - kp).to_track_quat("-Z", "Y"); sl.rotation_mode = "QUATERNION"; sl.rotation_quaternion = q @ Quaternion((0, 0, 1), 0.10 - 0.12 * k); sl.location = kp + (T0 - kp) * 0.45 + q @ Vector((0, 0.3 * k, 0))

    setup(1.0); bpy.context.view_layer.update()
    w, h = PW - 0.05, PH - 0.05; xs, ys = [], []
    for x, y in ((-w / 2, -h / 2), (w / 2, h / 2)):
        c = world_to_camera_view(sc, cam, root.matrix_world @ Vector((x, y, PD / 2 + 0.006))); xs.append(c.x); ys.append(1 - c.y)
    json.dump({"x0": min(xs), "x1": max(xs), "y0": min(ys), "y1": max(ys), "r": (PR - 0.025) / w}, open(os.path.join(OUT, "screen.json"), "w"))
    go(60, setup)

if SHOT == "duo":
    import json
    from bpy_extras.object_utils import world_to_camera_view

    def rr(w, h, r, k=14):
        out = []
        for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
            for i in range(k + 1):
                a = math.radians(a0 + 90 * i / k); out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        return out

    def slab(w, h, r, d, bev, mat):
        cu = bpy.data.curves.new("s", "CURVE"); cu.dimensions = "2D"; cu.fill_mode = "BOTH"; cu.extrude = max(0.0001, d / 2 - bev); cu.bevel_depth = bev; cu.bevel_resolution = 5; cu.offset = -bev
        p = rr(w, h, r); s = cu.splines.new("POLY"); s.points.add(len(p) - 1)
        for q, (x, y) in zip(s.points, p): q.co = (x, y, 0, 1)
        s.use_cyclic_u = True
        o = bpy.data.objects.new("s", cu); sc.collection.objects.link(o); bpy.ops.object.select_all(action="DESELECT"); bpy.context.view_layer.objects.active = o; o.select_set(True); bpy.ops.object.convert(target="MESH"); o = bpy.context.object
        for f in o.data.polygons: f.use_smooth = True
        try: o.data.set_sharp_from_angle(angle=math.radians(35))
        except Exception: pass
        o.data.materials.clear(); o.data.materials.append(mat)
        return o

    def mk(name, color, metal, rough, **kw):
        x = bpy.data.materials.new(name); x.use_nodes = True; p = x.node_tree.nodes["Principled BSDF"]; p.inputs["Base Color"].default_value = (*color, 1); p.inputs["Metallic"].default_value = metal; p.inputs["Roughness"].default_value = rough
        for k, v in kw.items(): p.inputs[k.replace("_", " ")].default_value = v
        return x

    ti = mk("titan", (0.62, 0.60, 0.565), 1, 0.27); alu = mk("alu", (0.70, 0.69, 0.67), 1, 0.36); glass = mk("cam", (0.004, 0.004, 0.005), 0, 0.04, Coat_Weight=1.0, Coat_Roughness=0.0)
    scr = mk("ekran", (0, 0, 0), 0, 0.5, Specular_IOR_Level=0.0); keyb = mk("tus", (0.012, 0.012, 0.013), 0, 0.55)

    def device(parts, name):
        e = bpy.data.objects.new(name, None); sc.collection.objects.link(e)
        for o, loc in parts: o.parent = e; o.location = loc
        return e

    # dizüstü: kapak düz karşıya bakar, gövde öne uzanır
    LW, LH = 3.02, 1.98
    lid = device([(slab(LW, LH, 0.10, 0.05, 0.012, alu), (0, 0, 0)), (slab(LW - 0.02, LH - 0.02, 0.09, 0.008, 0.003, glass), (0, 0, 0.026)), (slab(LW - 0.12, LH - 0.13, 0.045, 0.002, 0.0004, scr), (0, 0.0, 0.0312))], "kapak")
    lid.rotation_euler = (math.radians(90), 0, 0); lid.location = (-0.30, 0.0, 0.40)
    base = device([(slab(LW, 2.05, 0.10, 0.062, 0.014, alu), (0, 0, 0)), (slab(2.55, 0.92, 0.03, 0.002, 0.0004, keyb), (0, 0.36, 0.0312)), (slab(1.05, 0.66, 0.04, 0.0012, 0.0003, alu), (0, -0.58, 0.0316))], "govde")
    for row in range(5):
        for c in range(14):
            k = slab(0.155, 0.145, 0.02, 0.014, 0.003, keyb); k.parent = base; k.location = (-1.17 + c * 0.18, 0.72 - row * 0.175, 0.036)
    base.location = (-0.30, -1.05, -0.625)
    # telefon
    PW, PH, PD, PR = 0.70, 1.456, 0.068, 0.111
    ph = device([(slab(PW, PH, PR, PD, 0.013, ti), (0, 0, 0)), (slab(PW - 0.016, PH - 0.016, PR - 0.008, 0.012, 0.004, glass), (0, 0, PD / 2 - 0.002)), (slab(PW - 0.05, PH - 0.05, PR - 0.025, 0.002, 0.0004, scr), (0, 0, PD / 2 + 0.0052))], "telefon")
    ph.rotation_euler = (math.radians(90), 0, 0); ph.location = (1.40, -2.35, 0.14)
    world((0.80, 0.87, 0.97), 0.50); backdrop((0.80, 0.795, 0.785), -0.66)
    T0 = Vector((0, 1.0, 0.2)); key = area((-6.2, -3.4, 5.2), T0, 0.14, 4600, (1, 0.80, 0.56)); sl = slats(11, 0.5, 6)
    area((5.0, -1.4, 2.8), (0, 0, 0.3), 2.0, 80, (0.66, 0.81, 1), 3.2); area((-4.0, -3.0, 0.8), (0, 0, 0), 0.5, 50, (1, 0.96, 0.9), 3.0); area((3.4, -2.2, 0.4), (1.4, -1.2, 0.2), 0.25, 30, (1, 1, 1), 2.6)
    cam = camera((0.14, -10.0, 0.40), (0.14, 0, 0.17), 78, 5.6)

    def setup(u):
        k = ease(u); e = 1 - k
        aim(cam, vl((2.4, -5.6, 0.5), (0.14, -10.0, 0.40), k), vl((1.36, -2.3, 0.14), (0.14, 0, 0.17), k), 0.06 * e); cam.data.lens = lerp(92, 78, k); cam.data.dof.aperture_fstop = lerp(2.4, 6.5, k)
        cam.data.dof.focus_distance = (cam.location - Vector((1.4, -2.35, 0.14))).length + 1.0 * k
        kp = vl((-6.6, -3.0, 4.8), (-6.2, -3.4, 5.2), k); aim_light(key, kp, T0); q = (T0 - kp).to_track_quat("-Z", "Y"); sl.rotation_mode = "QUATERNION"; sl.rotation_quaternion = q @ Quaternion((0, 0, 1), 0.10 - 0.06 * k); sl.location = kp + (T0 - kp) * 0.45 + q @ Vector((0, 0.24 * k, 0))

    setup(1.0); bpy.context.view_layer.update()

    def corners(e, w, h, z):
        out = []
        for x, y in ((-w / 2, h / 2), (w / 2, h / 2), (w / 2, -h / 2), (-w / 2, -h / 2)):
            c = world_to_camera_view(sc, cam, e.matrix_world @ Vector((x, y, z))); out.append([c.x, 1 - c.y])
        return out
    json.dump({"laptop": corners(lid, LW - 0.12, LH - 0.13, 0.033), "phone": corners(ph, PW - 0.05, PH - 0.05, PD / 2 + 0.006)}, open(os.path.join(OUT, "duo.json"), "w"))
    go(64, setup)

if SHOT == "sea":
    mat = ticket_material(0.03); ed = gilt()
    COLS, ROWS, SX, SY = 38, 74, 2.56, 1.15
    src_o = make_ticket(mat, ed, 0.0, 0.0); hero_o = make_ticket(mat, ed, 0.16, 0.06)
    src_o.hide_render = True
    PC, PR = COLS // 2, 30
    cells = []
    for r in range(ROWS):
        for c in range(COLS):
            x = (c - PC) * SX + (0.5 * SX if r % 2 else 0); y = (r - PR) * SY
            if abs(x) > 14 + max(0, y + 30) * 0.62: continue
            if r == PR and c == PC: continue
            o = src_o.copy(); o.hide_render = False; sc.collection.objects.link(o); cells.append((o, x, y, math.sin(r * 12.9898 + c * 78.233) * 43758.5453 % 1))
    print("BILET", len(cells))
    X0 = 0.5 * SX if PR % 2 else 0.0
    OFF = Vector(HERO_LOC) - Vector((X0, 0, 0))
    SEA = -2.6
    world((0.80, 0.87, 0.97), 0.42)
    bm = bmesh.new(); vs = [bm.verts.new(p) for p in ((-60, -60, SEA - 1.7), (60, -60, SEA - 1.7), (60, 50, SEA - 1.7), (-60, 50, SEA - 1.7))]; bm.faces.new(vs); me = bpy.data.meshes.new("z"); bm.to_mesh(me); bm.free(); fl = bpy.data.objects.new("z", me); sc.collection.objects.link(fl)
    fm = bpy.data.materials.new("z"); fm.use_nodes = True; fp_ = fm.node_tree.nodes["Principled BSDF"]; fp_.inputs["Base Color"].default_value = (0.30, 0.28, 0.27, 1); fp_.inputs["Roughness"].default_value = 0.95; me.materials.append(fm)
    sd = bpy.data.lights.new("gunes", "SUN"); sd.energy = 12.5; sd.angle = math.radians(1.2); sd.color = (1, 0.80, 0.56); sc.view_settings.exposure = 0.15; so = bpy.data.objects.new("gunes", sd); sc.collection.objects.link(so)
    so.rotation_euler = (Vector((0, 0.6, 0.4)) - Vector((-7.2, -2.2, 3.1))).to_track_quat("-Z", "Y").to_euler()
    fillL = area((4.6, -1.2, 2.6), (0, 0.3, 0.5), 2.0, 60, (0.66, 0.81, 1), 3.2); topL = area((0.4, -2.2, 4.4), (0.2, 0.3, 0.5), 5.0, 110, (1, 1, 1), 0.7)
    w_ = sc.world.node_tree; tc = w_.nodes.new("ShaderNodeTexCoord"); sp = w_.nodes.new("ShaderNodeSeparateXYZ"); rp = w_.nodes.new("ShaderNodeValToRGB"); w_.links.new(tc.outputs["Generated"], sp.inputs[0]); w_.links.new(sp.outputs["Z"], rp.inputs[0]); w_.links.new(rp.outputs[0], w_.nodes["Background"].inputs[0])
    rp.color_ramp.elements[0].position = 0.5; rp.color_ramp.elements[0].color = (1.0, 0.90, 0.78, 1); rp.color_ramp.elements[1].position = 0.78; rp.color_ramp.elements[1].color = (0.40, 0.63, 0.95, 1); mp = w_.nodes.new("ShaderNodeMapRange"); mp.inputs[1].default_value = -1; mp.inputs[2].default_value = 1; w_.links.new(tc.outputs["Generated"], sp.inputs[0]); w_.links.new(sp.outputs["Z"], mp.inputs[0]); w_.links.new(mp.outputs[0], rp.inputs[0]); w_.nodes["Background"].inputs[1].default_value = 1.0
    lp = w_.nodes.new("ShaderNodeLightPath"); mr_ = w_.nodes.new("ShaderNodeMapRange"); mr_.inputs[3].default_value = 0.42; mr_.inputs[4].default_value = 1.75; w_.links.new(lp.outputs["Is Camera Ray"], mr_.inputs[0]); w_.links.new(mr_.outputs[0], w_.nodes["Background"].inputs[1])
    cam = camera((0, -20, 8), (0, 0, 0), 40, 4.0)
    hero_o.rotation_mode = "QUATERNION"
    QH = Euler((HERO_ROT[0] + 0.03, HERO_ROT[1], HERO_ROT[2] - 0.05)).to_quaternion()

    def wave(x, y, t):
        return 0.42 * math.sin(x * 0.30 + t * 5.2) * math.cos(y * 0.24 - t * 3.4) + 0.24 * math.sin(y * 0.42 + x * 0.16 + t * 6.5)

    def setup(u):
        t = u * 1.25
        part = ss(0.34, 0.66, u)
        for o, x, y, rnd in cells:
            z = wave(x, y, t); d = math.hypot(x - X0, y * 1.5); ring = math.exp(-((d - 7.0 * ss(0.36, 0.95, u) * 2.6) ** 2) / 5.0) * part * 0.9
            e = 0.05; sxp = (wave(x + e, y, t) - wave(x - e, y, t)) / (2 * e); syp = (wave(x, y + e, t) - wave(x, y - e, t)) / (2 * e)
            o.location = (x + OFF.x - X0 + X0, y + OFF.y, SEA + z + rnd * 0.05 + ring); o.rotation_euler = (math.atan(syp) + (rnd - 0.5) * 0.05 + ring * 0.35, -math.atan(sxp) + (rnd - 0.5) * 0.05, (rnd - 0.5) * 0.04)
        k = ss(0.36, 0.80, u); e = 0.05
        z0 = SEA + wave(X0, 0, t)
        hero_o.location = Vector((X0 + OFF.x, OFF.y, lerp(z0, HERO_LOC[2], k) + 0.35 * math.sin(math.pi * k)))
        q0 = Euler((0, 0, 0)).to_quaternion(); qs = Quaternion((0.2, 0.3, 1.0), math.radians(-38) * math.sin(math.pi * k)) @ Quaternion((1, 0, 0), math.radians(24) * math.sin(math.pi * k))
        hero_o.rotation_quaternion = qs @ q0.slerp(QH, k)
        # kamera: yüksekten süzül, denize in, bilete yaklaş, kabartmaya gir
        M = Matrix.Translation(HERO_LOC) @ QH.to_matrix().to_4x4()
        near = M @ Vector((-1.10, -0.78, 0.30)); fp = M @ Vector((-0.86, -0.05, 0.02))
        p0, p1, p2 = Vector((-7.5, -30, 7.6)), Vector((1.6, -9.5, -0.2)), Vector((0.25, -4.7, 0.98))
        loc = p0.lerp(p1, ss(0.0, 0.52, u)).lerp(p2, ss(0.34, 0.80, u)).lerp(near, ss(0.80, 1.0, u))
        t0, t1 = Vector((2.5, 6, -3.2)), Vector((0.05, 0.3, -1.6)); hl = Vector(hero_o.location)
        tgt = t0.lerp(t1, ss(0.0, 0.45, u)).lerp(hl, ss(0.38, 0.72, u)).lerp(fp, ss(0.82, 1.0, u))
        aim(cam, loc, tgt, lerp(0.10, 0, ss(0, 0.5, u)) - 0.16 * ss(0.8, 1, u)); cam.data.lens = lerp(34, 63, ss(0.1, 0.85, u)); cam.data.dof.aperture_fstop = lerp(7.0, 2.4, ss(0.3, 0.9, u))
        cam.data.dof.focus_distance = lerp((Vector((0, 0, SEA)) - loc).length, (tgt - loc).length, ss(0.3, 0.6, u))
        sl_k = 1
    go(150, setup)
