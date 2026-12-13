"""One still to judge a realistic HDPE look. Not part of the film build.

  blender -b --factory-startup -P video/blender/pipe_lookdev.py -- OUT.png [samples] [res%] [overlay]

Geometry is the true 3/4" HDPE cross-section (1 unit = 1 cm). The pipe is rendered as it would
look. With "overlay", the simulated benzene concentration through the wall, Cp(r) from
data/twins.json, is added as a separate floating graphic: nobody can see it on a real pipe.
"""
import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector, noise as mnoise

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import timeline as TL  # noqa: E402

DATA = json.loads((HERE.parent / "data/twins.json").read_text())
RI, WALL = DATA["geometry_cm"]
RO = RI + WALL
LENGTH = 16.0
SEG = 480  # around the pipe
rng = random.Random(5)
OVERLAY = False
POSE = None


def srgb(h):
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))


STOPS = [(v, srgb(h)) for v, h in TL.COLORMAP]


def cmap(v):
    v = min(max(v, 0.0), 1.0)
    for (a, ca), (b, cb) in zip(STOPS, STOPS[1:]):
        if v <= b:
            f = (v - a) / (b - a)
            return tuple(x + (y - x) * f for x, y in zip(ca, cb))
    return STOPS[-1][1]


def link(name, mesh, mat=None):
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(ob)
    if mat:
        mesh.materials.append(mat)
    return ob


def node(nt, kind, **inputs):
    n = nt.nodes.new(kind)
    for k, v in inputs.items():
        n.inputs[k.replace("_", " ")].default_value = v
    return n


def material(name, base, rough, **inputs):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*base, 1)
    b.inputs["Roughness"].default_value = rough
    for k, v in inputs.items():
        b.inputs[k.replace("_", " ")].default_value = v
    return m, b


def noise(nt, scale, stretch, detail=6.0):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = stretch
    nz = node(nt, "ShaderNodeTexNoise", Scale=scale, Detail=detail)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
    return nz.outputs["Fac"]


def ramp(nt, src, stops):
    r = nt.nodes.new("ShaderNodeValToRGB")
    el = r.color_ramp.elements
    while len(el) < len(stops):
        el.new(0.5)
    for e, (pos, col) in zip(el, stops):
        e.position = pos
        e.color = (*col, 1)
    nt.links.new(src, r.inputs["Fac"])
    return r.outputs["Color"]


def bumps(nt, b, layers):
    prev = None
    for src, strength, dist in layers:
        bp = node(nt, "ShaderNodeBump", Strength=strength, Distance=dist)
        nt.links.new(src, bp.inputs["Height"])
        if prev:
            nt.links.new(prev, bp.inputs["Normal"])
        prev = bp.outputs["Normal"]
    nt.links.new(prev, b.inputs["Normal"])


def hdpe(name, base):
    """Extruded black polyethylene: waxy satin, die lines along the axis, scuffs, a film of ash."""
    m, b = material(name, base, 0.34, IOR=1.54, Coat_Weight=0.08, Coat_Roughness=0.3)
    nt = m.node_tree
    die = noise(nt, 1.0, (26, 0.05, 26), 3)        # fine lines running along the pipe
    orange = noise(nt, 34, (1, 1, 1), 2)           # slight orange-peel
    scratch = noise(nt, 3.2, (0.35, 7.0, 0.35), 8)  # scuffs across it
    patch = ramp(nt, noise(nt, 0.9, (1, 0.5, 1), 12), [(0.48, (0, 0, 0)), (0.7, (1, 1, 1))])
    grit = ramp(nt, noise(nt, 16, (1, 1, 1), 5), [(0.56, (0, 0, 0)), (0.66, (0.55, 0.55, 0.55))])
    m2 = nt.nodes.new("ShaderNodeMath")
    m2.operation = "MULTIPLY"
    nt.links.new(patch, m2.inputs[0])
    nt.links.new(grit, m2.inputs[1])
    dust = m2.outputs[0]
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    nt.links.new(dust, mix.inputs[0])
    mix.inputs[6].default_value = (*base, 1)
    mix.inputs[7].default_value = (*srgb("6a645c"), 1)
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    rough = ramp(nt, noise(nt, 2.4, (1, 0.25, 1), 8), [(0.35, (0.26,) * 3), (0.7, (0.5,) * 3)])
    nt.links.new(rough, b.inputs["Roughness"])
    bumps(nt, b, [(die, 0.22, 0.012), (orange, 0.10, 0.006), (scratch, 0.16, 0.008)])
    return m


def lathe(name, profile, mat, seg=SEG):
    """Revolve [(r, y), ...] about the pipe axis (Y)."""
    verts, faces = [], []
    n = len(profile)
    for i in range(seg):
        a = math.tau * i / seg
        for r, y in profile:
            verts.append((r * math.cos(a), y, r * math.sin(a)))
    for i in range(seg):
        k, k2 = i * n, ((i + 1) % seg) * n
        for j in range(n - 1):
            faces.append([k + j, k + j + 1, k2 + j + 1, k2 + j])
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for p in me.polygons:
        p.use_smooth = True
    return link(name, me, mat)


def pipe(cp):
    black = hdpe("hdpe", (0.012, 0.012, 0.013))
    ch = 0.028  # deburred edge
    outer = [(RO, LENGTH), (RO, ch)] + [(RO - ch * (1 - math.cos(t)), ch * (1 - math.sin(t))) for t in
                                        [math.radians(d) for d in (22, 45, 68, 90)]]
    lathe("outer", outer, black)
    lathe("inner", [(RI + ch, 0.0), (RI + 0.3 * ch, 0.3 * ch), (RI, ch), (RI, LENGTH)], black)

    # cut face: what a sawn end really looks like - black, with blade chatter and a few burrs
    face_m, b = material("face", (0.016, 0.016, 0.017), 0.46, IOR=1.54)
    nt = face_m.node_tree
    bumps(nt, b, [(noise(nt, 9, (0.25, 1, 3.6), 3), 0.7, 0.022), (noise(nt, 42, (1, 1, 1), 2), 0.35, 0.007),
                  (noise(nt, 3.5, (1, 1, 1), 6), 0.3, 0.012)])
    radii = [RI + ch + (WALL - 2 * ch) * j / 24 for j in range(25)]
    lathe("cut", [(r, 0.0) for r in radii], face_m)
    if OVERLAY:
        global POSE
        POSE = overlay(cp)

    blue, sb = material("stripe", srgb("1c55b8"), 0.34, IOR=1.54)
    bumps(blue.node_tree, sb, [(noise(blue.node_tree, 1.0, (26, 0.05, 26), 3), 0.22, 0.012)])
    for deg in (64, 184, 304):
        a0 = math.radians(deg)
        verts, faces = [], []
        for i in range(13):
            a = a0 + math.radians(5.5) * i / 12
            verts += [((RO + 0.002) * math.cos(a), y, (RO + 0.002) * math.sin(a)) for y in (ch, LENGTH)]
        faces = [[2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1] for i in range(12)]
        me = bpy.data.meshes.new("stripe")
        me.from_pydata(verts, [], faces)
        link("stripe", me, blue)

    cu = bpy.data.curves.new("print", "FONT")
    cu.body = "PE4710  HDPE  3/4 IN  SIDR 11.5  POTABLE WATER"
    cu.size = 0.2
    cu.space_character = 1.15
    ink, _ = material("ink", (0.42, 0.43, 0.44), 0.55)
    # wrap the lettering on to the surface: text x runs along the axis, text y around it
    tmp = bpy.data.objects.new("tmp", cu)
    bpy.context.collection.objects.link(tmp)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp)
    a0 = math.radians(26)
    for v in me.vertices:
        along, around = v.co.x, v.co.y
        a = a0 + around / RO
        v.co = ((RO + 0.004) * math.cos(a), 1.1 + along, (RO + 0.004) * math.sin(a))
    link("print", me, ink)


def overlay(cp, lift=1.45):
    """The simulated wall concentration, drawn as an obviously synthetic graphic held clear of the pipe."""
    rows = 120
    radii = [RI + WALL * j / rows for j in range(rows + 1)]
    m = bpy.data.materials.new("sim")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    att = nt.nodes.new("ShaderNodeAttribute")
    att.attribute_name = "sim"
    em = node(nt, "ShaderNodeEmission", Strength=1.0)
    nt.links.new(att.outputs["Color"], em.inputs["Color"])
    clear = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = node(nt, "ShaderNodeMixShader", Fac=1.0)
    nt.links.new(clear.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    ring = lathe("simring", [(r, -lift) for r in radii], m)
    xs = DATA["centres_cm"]
    peak, j, cols = max(cp), 0, []
    for r in radii:
        while j < len(xs) - 2 and xs[j + 1] < r:
            j += 1
        f = min(max((r - xs[j]) / (xs[j + 1] - xs[j]), 0), 1)
        cols.append((*cmap((cp[j] + (cp[j + 1] - cp[j]) * f) / peak), 1.0))
    layer = ring.data.color_attributes.new("sim", "FLOAT_COLOR", "POINT")
    layer.data.foreach_set("color", [c for i in range(len(ring.data.vertices)) for c in cols[i % (rows + 1)]])
    line, lb = material("guide", (0, 0, 0), 1.0)
    lb.inputs["Emission Color"].default_value = (*srgb("9fe8dd"), 1)
    lb.inputs["Emission Strength"].default_value = 0.8
    lb.inputs["Specular IOR Level"].default_value = 0.0

    def stroke(name, points, width):
        cu = bpy.data.curves.new(name, "CURVE")
        cu.dimensions = "3D"
        cu.bevel_depth = width
        sp = cu.splines.new("POLY")
        sp.points.add(len(points) - 1)
        for p, co in zip(sp.points, points):
            p.co = (*co, 1)
        cu.materials.append(line)
        ob = bpy.data.objects.new(name, cu)
        bpy.context.collection.objects.link(ob)
        return ob

    edges, dashes = [], []
    for r in (RI, RO):  # hairlines round the graphic, and dashed guides back to the real wall
        edges.append(stroke("edge", [(r * math.cos(math.tau * i / 240), -lift, r * math.sin(math.tau * i / 240)) for i in range(241)], 0.006))
    for deg in (38, 218):
        a = math.radians(deg)
        x, zz = RO * math.cos(a), RO * math.sin(a)
        for k in range(9):
            y0 = -lift + lift * k / 9
            dashes.append(stroke("dash", [(x, y0, zz), (x, y0 + lift / 18, zz)], 0.005))

    def pose(amount):
        """0 = not there, 1 = fully drawn out from the sawn face."""
        now = lift * amount
        for ob in (ring, *edges):
            ob.location.y = lift - now - 0.01
        for ob in dashes:
            ob.scale.y = max(now / lift, 1e-3)
        mix.inputs["Fac"].default_value = min(amount * 2.2, 1.0)
        for ob in (ring, *edges, *dashes):
            ob.hide_render = amount <= 0.0

    return pose


def ground(z):
    m, b = material("soil", (0.05, 0.04, 0.032), 0.93)
    nt = m.node_tree
    col = ramp(nt, noise(nt, 0.45, (1, 1, 1), 12),
               [(0.3, srgb("2b2622")), (0.52, srgb("4d453c")), (0.75, srgb("8a8176"))])
    nt.links.new(col, b.inputs["Base Color"])
    bumps(nt, b, [(noise(nt, 0.9, (1, 1, 1), 10), 0.8, 0.5), (noise(nt, 7, (1, 1, 1), 4), 0.6, 0.08)])
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=640, y_segments=640, size=34.0, matrix=Matrix.Translation((0, 14, z)))
    for v in bm.verts:
        h = mnoise.fractal(v.co * 0.55, 0.8, 2.0, 5) * 0.07 + mnoise.fractal(v.co * 2.6, 0.7, 2.0, 3) * 0.022
        under = math.exp(-(v.co.x / (RO * 0.9)) ** 2)  # keep the bed flat where the pipe rests
        v.co.z += h * (1 - 0.85 * under) - 0.02
    me = bpy.data.meshes.new("ground")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    link("ground", me, m)

    def lumpy(tone, rough, detail, amp, squash=(1, 1, 1), seed=0.0):
        sm, b = material("m" + tone + str(seed), srgb(tone), rough)
        nt = sm.node_tree
        bumps(nt, b, [(noise(nt, 6, (1, 1, 1), 6), 0.9, 0.25), (noise(nt, 24, (1, 1, 1), 3), 0.6, 0.06)])
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=1.0)
        for v in bm.verts:
            n = v.co.normalized()
            d = 1 + amp * mnoise.fractal(n * 1.7 + Vector((seed, 0, 0)), 0.7, 2.0, 4) + 0.5 * amp * mnoise.noise(n * 4 + Vector((0, seed, 0)))
            v.co = Vector((n.x * squash[0], n.y * squash[1], n.z * squash[2])) * d
        me = bpy.data.meshes.new("lump")
        bm.to_mesh(me)
        bm.free()
        for i, p in enumerate(me.polygons):
            p.use_smooth = i % 7 != 0  # mostly rounded, a few broken facets
        me.materials.append(sm)
        return me

    def scatter(meshes, count, sx, sy, sizes, clear, lift):
        for _ in range(count):
            x, y = rng.gauss(0, sx), rng.gauss(4, sy)
            size = rng.choice(sizes) * rng.uniform(0.6, 1.5)
            if abs(x) < RO + clear and -0.4 < y < LENGTH:
                continue
            ob = bpy.data.objects.new("d", rng.choice(meshes))
            bpy.context.collection.objects.link(ob)
            ob.location = (x, y, z + size * lift)
            ob.scale = (size, size * rng.uniform(0.6, 1.5), size * rng.uniform(0.55, 0.9))
            ob.rotation_euler = (rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), rng.random() * math.tau)

    stones = [lumpy(t, 0.9, 4, 0.42, seed=i * 3.1) for i, t in enumerate(("4a433b", "5f574e", "2f2a26", "7d7468", "3b352f", "8b8478"))]
    char = [lumpy("0d0c0b", 0.62, 3, 0.5, (2.8, 0.45, 0.4), seed=40 + i) for i in range(4)]
    flecks = [lumpy(t, 0.95, 2, 0.5, (1, 1, 0.18), seed=60 + i) for i, t in enumerate(("b9b2a8", "8e887f", "d0cac0"))]
    scatter(stones, 1300, 7, 10, (0.07, 0.1, 0.14, 0.22, 0.34), 0.8, 0.2)
    scatter(stones, 9000, 6, 9, (0.025, 0.035, 0.05, 0.07), 0.08, 0.35)
    scatter(char, 200, 6, 9, (0.07, 0.1, 0.15), 0.8, 0.2)
    scatter(flecks, 2600, 6, 9, (0.03, 0.05, 0.08), 0.05, 0.15)


def coil():
    """A coil of the same pipe lying well behind, to give scale and depth."""
    black = hdpe("hdpe_far", (0.01, 0.01, 0.011))
    for i, r in enumerate((11.0, 10.2, 11.6)):
        cu = bpy.data.curves.new("coil", "CURVE")
        cu.dimensions = "3D"
        cu.bevel_depth = RO * 0.95
        cu.bevel_resolution = 8
        sp = cu.splines.new("NURBS")
        sp.points.add(63)
        for k, p in enumerate(sp.points):
            a = math.tau * k / 64
            p.co = (-17 + r * math.cos(a), 30 + r * math.sin(a) * 0.95, -RO + i * 1.7 + 0.15 * math.sin(3 * a + i), 1)
        sp.use_cyclic_u = True
        cu.materials.append(black)
        bpy.context.collection.objects.link(bpy.data.objects.new("coil", cu))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    out = argv[0]
    samples = int(argv[1]) if len(argv) > 1 else 160
    res = int(argv[2]) if len(argv) > 2 else 100
    global OVERLAY
    OVERLAY = len(argv) > 3 and argv[3] in ("overlay", "anim")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    k = min(range(len(DATA["times"])), key=lambda i: abs(DATA["times"][i]))  # day 0: first flush
    pipe(DATA["long"]["cp"][k])
    ground(-RO - 0.01)
    coil()

    world = bpy.data.worlds.new("sky")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = next(n for n in nt.nodes if n.type == "BACKGROUND")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(ramp(nt, sep.outputs["Z"], [(0.0, srgb("9a8a7a")), (0.12, srgb("c9b9a8")), (0.6, srgb("6f8bab"))]),
                 bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.55

    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy, sun.angle, sun.color = 4.2, math.radians(1.6), (1.0, 0.78, 0.56)
    so = bpy.data.objects.new("sun", sun)
    bpy.context.collection.objects.link(so)
    so.rotation_euler = Vector((-0.75, 0.18, -0.42)).to_track_quat("-Z", "Y").to_euler()
    fill = bpy.data.lights.new("fill", "AREA")
    fill.energy, fill.size, fill.color = 120, 7.0, (0.75, 0.83, 1.0)
    fo = bpy.data.objects.new("fill", fill)
    bpy.context.collection.objects.link(fo)
    fo.location = (-7, -7, 4)
    fo.rotation_euler = (-Vector((-7, -7, 4))).to_track_quat("-Z", "Y").to_euler()

    kick = bpy.data.lights.new("kick", "AREA")
    kick.shape, kick.size, kick.size_y = "RECTANGLE", 2.0, 16.0
    kick.energy, kick.color = 420, (0.62, 0.75, 1.0)
    ko = bpy.data.objects.new("kick", kick)
    bpy.context.collection.objects.link(ko)
    ko.location = (-5.5, 7.0, 4.2)
    ko.rotation_euler = (Vector((0, 4, 0)) - Vector((-5.5, 7.0, 4.2))).to_track_quat("-Z", "Y").to_euler()

    cam = bpy.data.cameras.new("cam")
    cam.lens, cam.sensor_width = 70, 36
    co = bpy.data.objects.new("cam", cam)
    bpy.context.collection.objects.link(co)
    scene.camera = co
    co.location = (7.6, -12.0, 4.1)
    aim = Vector((-0.7, 1.5, -0.25))
    co.rotation_euler = (aim - co.location).to_track_quat("-Z", "Y").to_euler()
    cam.dof.use_dof = True
    cam.dof.focus_distance = (Vector((0.35, 0.0, 0.5)) - co.location).length
    cam.dof.aperture_fstop = 0.26  # scene units are cm, so this reads as a real macro lens

    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == "METAL"
    cy = scene.cycles
    cy.device, cy.samples, cy.use_denoising, cy.denoising_use_gpu, cy.seed = "GPU", samples, True, True, 3
    cy.sample_clamp_indirect = 6.0
    r = scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, res
    r.image_settings.file_format = "PNG"
    r.filepath = out
    anim = len(argv) > 3 and argv[3] == "anim"
    scene.view_settings.view_transform = "AgX"
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            scene.view_settings.look = look
            break
        except TypeError:
            pass
    if not anim:
        bpy.ops.render.render(write_still=True)
        return
    animate(scene, co, cam, out, argv[4])


FRAMES, FPS = 72, 24


def smooth(v):
    v = min(max(v, 0.0), 1.0)
    return v * v * v * (v * (6 * v - 15) + 10)


def animate(scene, co, cam, out_dir, spec):
    """A crane down from the ash to the sawn end; then the simulation graphic slides out of it."""
    a, b = (map(int, spec.split(":")) if ":" in spec else (int(spec), int(spec) + 1))
    start, start_aim = Vector((3.4, -4.2, 15.5)), Vector((-0.9, 1.0, -1.0))
    end, end_aim = Vector((7.6, -12.0, 4.1)), Vector((-0.7, 1.5, -0.25))
    scene.render.use_persistent_data = True
    for f in range(a, b):
        t = f / FPS
        path = Path(out_dir) / f"f{f:04d}.png"
        if path.exists():
            continue
        k = smooth(t / 2.6)
        drift = 0.0
        pos = start.lerp(end, k) * (1 - drift)
        aim = start_aim.lerp(end_aim, k)
        co.location = pos
        co.rotation_euler = (aim - pos).to_track_quat("-Z", "Y").to_euler()
        focus = start_aim.lerp(Vector((0.35, 0.0, 0.5)), smooth((t - 0.4) / 2.0))
        cam.dof.focus_distance = (focus - pos).length
        scene.view_settings.exposure = 1.0 * (1 - smooth(t / 1.9))  # from daylight down to the studio look
        POSE(smooth((t - 1.9) / 1.0))
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        print("FRAME", f, flush=True)
    if b >= FRAMES:  # the same final view without the graphic, and where the graphic sits on screen
        POSE(0.0)
        co.location = end
        co.rotation_euler = (end_aim - end).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(Path(out_dir) / "plate.png")
        bpy.ops.render.render(write_still=True)
        ring = bpy.data.objects["simring"]
        ring.location.y = -0.01
        bpy.context.view_layer.update()
        face = {}
        for name, r in (("inner", RI), ("outer", RO)):
            pts = []
            for i in range(120):
                a = math.tau * i / 120
                p = world_to_camera_view(scene, co, ring.matrix_world @ Vector((r * math.cos(a), -1.45, r * math.sin(a))))
                pts.append([round(p.x * 1920, 2), round((1 - p.y) * 1080, 2)])
            face[name] = pts
        (Path(out_dir) / "ring.json").write_text(json.dumps(face))


main()
