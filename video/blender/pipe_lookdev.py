"""One still to judge a realistic HDPE look. Not part of the film build.

  blender -b --factory-startup -P video/blender/pipe_lookdev.py -- OUT.png [samples] [res%]

Geometry is the true 3/4" HDPE cross-section (1 unit = 1 cm). The colour on the cut face is the
simulated benzene concentration through the wall, Cp(r), from data/twins.json: a visualisation
laid over the material, not something visible on a real pipe.
"""
import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import timeline as TL  # noqa: E402

DATA = json.loads((HERE.parent / "data/twins.json").read_text())
RI, WALL = DATA["geometry_cm"]
RO = RI + WALL
LENGTH = 16.0
SEG = 480  # around the pipe
rng = random.Random(5)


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

    # cut face: saw chatter, coloured by the simulated concentration through the wall
    face_m, b = material("face", (0.02, 0.02, 0.022), 0.5, IOR=1.54)
    nt = face_m.node_tree
    for attr, socket in (("base", "Base Color"), ("glow", "Emission Color")):
        a = nt.nodes.new("ShaderNodeAttribute")
        a.attribute_name = attr
        nt.links.new(a.outputs["Color"], b.inputs[socket])
    b.inputs["Emission Strength"].default_value = 1.0
    bumps(nt, b, [(noise(nt, 9, (0.25, 1, 3.4), 3), 0.55, 0.02), (noise(nt, 55, (1, 1, 1), 2), 0.25, 0.006)])
    rows = 96
    radii = [RI + ch + (WALL - 2 * ch) * j / rows for j in range(rows + 1)]
    face = lathe("cut", [(r, 0.0) for r in radii], face_m)
    xs = DATA["centres_cm"]
    peak = max(cp)
    base_c, glow_c = [], []
    j = 0
    for r in radii:
        while j < len(xs) - 2 and xs[j + 1] < r:
            j += 1
        f = min(max((r - xs[j]) / (xs[j + 1] - xs[j]), 0), 1)
        v = (cp[j] + (cp[j + 1] - cp[j]) * f) / peak
        col = cmap(v)
        k = min(v / 0.2, 1.0) * 0.8
        base_c.append((*(0.02 + (c - 0.02) * k for c in col), 1.0))
        glow_c.append((*(c * k * (0.03 + 0.18 * v) for c in col), 1.0))
    for attr, rowsc in (("base", base_c), ("glow", glow_c)):
        layer = face.data.color_attributes.new(attr, "FLOAT_COLOR", "POINT")
        flat = [c for i in range(len(face.data.vertices)) for c in rowsc[i % (rows + 1)]]
        layer.data.foreach_set("color", flat)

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


def ground(z):
    m, b = material("soil", (0.05, 0.04, 0.032), 0.93)
    nt = m.node_tree
    col = ramp(nt, noise(nt, 0.45, (1, 1, 1), 12),
               [(0.3, srgb("2b2622")), (0.52, srgb("4d453c")), (0.75, srgb("8a8176"))])
    nt.links.new(col, b.inputs["Base Color"])
    bumps(nt, b, [(noise(nt, 0.9, (1, 1, 1), 10), 0.8, 0.5), (noise(nt, 7, (1, 1, 1), 4), 0.6, 0.08)])
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=2, y_segments=2, size=160.0, matrix=Matrix.Translation((0, 40, z)))
    me = bpy.data.meshes.new("ground")
    bm.to_mesh(me)
    bm.free()
    link("ground", me, m)

    stones = []
    for tone in ("4a433b", "6e665c", "2a2623", "99917f"):
        sm, _ = material("stone" + tone, srgb(tone), 0.88)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        for v in bm.verts:
            v.co *= 1 + rng.uniform(-0.38, 0.38)
        me = bpy.data.meshes.new("stone")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(sm)
        stones.append(me)
    for _ in range(5200):
        x, y = rng.gauss(0, 9), rng.gauss(5, 12)
        s = rng.choice((0.05, 0.07, 0.1, 0.1, 0.14, 0.22)) * rng.uniform(0.6, 1.4)
        if abs(x) < RO + 0.25 and -0.3 < y < LENGTH and s > 0.09:
            continue
        ob = bpy.data.objects.new("s", rng.choice(stones))
        bpy.context.collection.objects.link(ob)
        ob.location = (x, y, z + s * 0.3)
        ob.scale = (s, s * rng.uniform(0.7, 1.4), s * 0.6)
        ob.rotation_euler = (rng.random(), rng.random(), rng.random() * math.tau)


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

    cam = bpy.data.cameras.new("cam")
    cam.lens, cam.sensor_width = 70, 36
    co = bpy.data.objects.new("cam", cam)
    bpy.context.collection.objects.link(co)
    scene.camera = co
    co.location = (7.0, -11.0, 3.6)
    aim = Vector((-0.6, 2.0, 0.0))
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
    scene.view_settings.view_transform = "AgX"
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            scene.view_settings.look = look
            break
        except TypeError:
            pass
    bpy.ops.render.render(write_still=True)


main()
