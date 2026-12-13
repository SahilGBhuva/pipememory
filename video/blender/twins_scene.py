"""Photoreal twin-pipe plates (Cycles). Headless and deterministic; every frame is built from twins.json.

  blender -b --factory-startup -P video/blender/twins_scene.py -- --out DIR --frames 0:540
  ... -- --out DIR --frames 0,120,300 --samples 24 --res 50          (look development)

Pipe dimensions are the true 3/4" HDPE proportions (1 unit = 1 cm). Wall colour is the simulated
benzene concentration Cp(r, t), same scale for both pipes. Molecules are illustrative: how many are
shown follows the simulated water concentration, their positions are not physics.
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
LENGTH = 9.0
SPACING = 1.72  # half-distance between pipe centres
CUT = (math.radians(18), math.radians(112))  # removed wedge (angle from +X, towards +Z)
CUT_DEPTH = 3.1
TIMES = DATA["times"]
CENTRES = DATA["centres_cm"]
CP_MAX = max(max(max(f) for f in DATA[n]["cp"]) for n in ("short", "long"))
CW_MAX = max(DATA["short"]["C_ugL"], DATA["long"]["C_ugL"])


def srgb(h):
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))


STOPS = [(v, srgb(h)) for v, h in TL.COLORMAP]
POLY = srgb("4a505c")


def cmap(v):
    v = min(max(v, 0.0), 1.0)
    for (a, ca), (b, cb) in zip(STOPS, STOPS[1:]):
        if v <= b:
            f = (v - a) / (b - a)
            return tuple(x + (y - x) * f for x, y in zip(ca, cb))
    return STOPS[-1][1]


# ---------------------------------------------------------------- mesh helpers
def mesh_obj(name, verts, faces, uvs=None, mat=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    if uvs:
        layer = me.uv_layers.new()
        for poly, fuv in zip(me.polygons, uvs):
            for li, uv in zip(poly.loop_indices, fuv):
                layer.data[li].uv = uv
    for p in me.polygons:
        p.use_smooth = smooth
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    if mat:
        me.materials.append(mat)
    return ob


def pt(cx, r, a, y):
    return (cx + r * math.cos(a), y, r * math.sin(a))


def arc_surface(name, cx, r, a0, a1, y0, y1, mat, nu=160, flip=False, u=None):
    """Cylindrical patch; y is the pipe axis (front face at y=0, camera at -y)."""
    verts, faces = [], []
    for i in range(nu + 1):
        a = a0 + (a1 - a0) * i / nu
        verts.append(pt(cx, r, a, y0))
        verts.append(pt(cx, r, a, y1))
    for i in range(nu):
        q = [2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1]
        faces.append(q[::-1] if flip else q)
    uvs = [[(u, 0.5)] * 4 for _ in faces] if u is not None else None
    return mesh_obj(name, verts, faces, uvs, mat)


NR = 64  # radial samples across the wall on every cut face
RADII = [RI + WALL * j / NR for j in range(NR + 1)]


def radial_face(name, cx, a0, a1, y, mat, nu=160):
    """Flat annular sector at axial position y; vertex rows run radially through the wall."""
    verts, faces = [], []
    for i in range(nu + 1):
        a = a0 + (a1 - a0) * i / nu
        verts += [pt(cx, r, a, y) for r in RADII]
    for i in range(nu):
        for j in range(NR):
            k = i * (NR + 1) + j
            faces.append([k, k + 1, k + NR + 2, k + NR + 1])
    return mesh_obj(name, verts, faces, mat=mat, smooth=False)


def cut_plane(name, cx, a, y0, y1, mat):
    verts = [pt(cx, r, a, y) for y in (y0, y1) for r in RADII]
    faces = [[j, j + 1, j + NR + 2, j + NR + 1] for j in range(NR)]
    return mesh_obj(name, verts, faces, mat=mat, smooth=False)


class WallPaint:
    """Per-vertex concentration colour on every cut face of one pipe (row j = radius j)."""

    def __init__(self, objs):
        self.meshes = []
        for ob in objs:
            me = ob.data
            for n in ("base", "glow"):
                me.color_attributes.new(n, "FLOAT_COLOR", "POINT")
            self.meshes.append(me)

    def set(self, cp):
        xs = CENTRES
        base, emit = [], []
        j = 0
        for r in RADII:
            while j < len(xs) - 2 and xs[j + 1] < r:
                j += 1
            f = min(max((r - xs[j]) / (xs[j + 1] - xs[j]), 0), 1)
            v = TL.wall_value(cp[j] + (cp[j + 1] - cp[j]) * f, CP_MAX)
            col = cmap(v)
            k = min(v / 0.14, 1.0)
            base.append([*(p + (c - p) * k * 0.65 for p, c in zip(POLY, col)), 1.0])
            e = k * (0.2 + 1.1 * v * v + 0.25 * v)
            emit.append([col[0] * e, col[1] * e, col[2] * e, 1.0])
        for me in self.meshes:
            n = len(me.vertices)
            for name, rows in (("base", base), ("glow", emit)):
                flat = [c for i in range(n) for c in rows[i % (NR + 1)]]
                me.color_attributes[name].data.foreach_set("color", flat)
            me.update_tag()


# ---------------------------------------------------------------- materials
def bsdf_of(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def principled(name, base, rough, **kw):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = bsdf_of(m)
    b.inputs["Base Color"].default_value = (*base, 1)
    b.inputs["Roughness"].default_value = rough
    for k, v in kw.items():
        b.inputs[k.replace("_", " ")].default_value = v
    return m


def add_bump(m, scale, stretch, strength, distance):
    nt = m.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = stretch
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 6
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = strength
    bp.inputs["Distance"].default_value = distance
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], bsdf_of(m).inputs["Normal"])


def wall_material(name):
    """Cut polymer: satin solid whose colour and glow come from the painted concentration."""
    m = principled(name, (0.02, 0.02, 0.025), 0.36, Coat_Weight=0.25, Coat_Roughness=0.2)
    nt = m.node_tree
    b = bsdf_of(m)
    for attr, socket in (("base", "Base Color"), ("glow", "Emission Color")):
        a = nt.nodes.new("ShaderNodeAttribute")
        a.attribute_name = attr
        nt.links.new(a.outputs["Color"], b.inputs[socket])
    b.inputs["Emission Strength"].default_value = 1.0
    add_bump(m, 38, (1, 1, 1), 0.2, 0.01)
    return m


# ---------------------------------------------------------------- scene
def build_pipe(cx, tag):
    outer = principled(tag + "outer", (0.008, 0.009, 0.012), 0.27, Coat_Weight=0.35, Coat_Roughness=0.12)
    add_bump(outer, 9, (3.5, 0.06, 3.5), 0.18, 0.02)
    stripe = principled(tag + "stripe", srgb("1d5fd0"), 0.3, Coat_Weight=0.3)
    inner = principled(tag + "inner", (0.006, 0.008, 0.012), 0.46, Specular_IOR_Level=0.22)
    face_m = wall_material(tag + "wall")
    a0, a1 = CUT
    tau = math.tau
    # the front section has the wedge removed, the rest is a full tube
    for name, s0, s1, y0, y1 in (("f", a1, a0 + tau, 0, CUT_DEPTH), ("b", 0, tau, CUT_DEPTH, LENGTH)):
        arc_surface(f"{tag}o{name}", cx, RO, s0, s1, y0, y1, outer)
        arc_surface(f"{tag}i{name}", cx, RI, s0, s1, y0, y1, inner, flip=True)
        ang = math.radians(150)
        arc_surface(f"{tag}s{name}", cx, RO + 0.004, ang, ang + 0.09, y0, y1, stripe, nu=8)
    paint = WallPaint([radial_face(tag + "end", cx, a1, a0 + tau, -0.001, face_m),
                       radial_face(tag + "deep", cx, a0, a1, CUT_DEPTH, face_m),
                       cut_plane(tag + "c0", cx, a0, 0, CUT_DEPTH, face_m),
                       cut_plane(tag + "c1", cx, a1, 0, CUT_DEPTH, face_m)])
    # thin polished edges catch the light and give the cut a machined, physical feel
    edge = principled(tag + "edge", (0.09, 0.1, 0.12), 0.12, Metallic=0.6)
    for k, r in enumerate((RI, RO)):
        rim = bpy.data.curves.new(f"{tag}rim{k}", "CURVE")
        rim.dimensions = "3D"
        rim.bevel_depth = 0.011
        sp = rim.splines.new("POLY")
        sp.points.add(160)
        for i, p in enumerate(sp.points):
            p.co = (*pt(cx, r, a1 + (a0 + tau - a1) * i / 160, -0.003), 1)
        rim.materials.append(edge)
        bpy.context.collection.objects.link(bpy.data.objects.new(rim.name, rim))
    cu = bpy.data.curves.new(tag + "txt", "FONT")
    cu.body = "PE4710  HDPE   3/4 in   SIDR 11.5"
    cu.size = 0.22
    cu.space_character = 1.2
    cu.materials.append(principled(tag + "ink", (0.55, 0.58, 0.63), 0.45))
    tx = bpy.data.objects.new(tag + "txt", cu)
    bpy.context.collection.objects.link(tx)
    ang = math.radians(178)
    n = Vector((math.cos(ang), 0, math.sin(ang)))
    along = Vector((0, -1, 0))
    up = n.cross(along)
    if up.z < 0:
        up, along = -up, -along
    mw = Matrix((along, up, n)).transposed().to_4x4()
    mw.translation = Vector((cx, 0.3, 0)) + n * (RO + 0.01)
    cu.align_x = "LEFT"
    if along.y < 0:
        mw.translation = Vector((cx, 3.6, 0)) + n * (RO + 0.01)
    tx.matrix_world = mw
    return paint


def molecule_mesh(mat):
    """Benzene: six carbons, six hydrogens."""
    bm = bmesh.new()

    def ball(p, r):
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r, matrix=Matrix.Translation(p))

    def bond(a, b, r=0.009):
        a, b = Vector(a), Vector(b)
        d = b - a
        rot = Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4()
        bmesh.ops.create_cone(bm, cap_ends=False, segments=8, radius1=r, radius2=r, depth=d.length,
                              matrix=Matrix.Translation((a + b) / 2) @ rot)

    c = [(0.062 * math.cos(i * math.pi / 3), 0.062 * math.sin(i * math.pi / 3), 0) for i in range(6)]
    h = [(0.112 * math.cos(i * math.pi / 3), 0.112 * math.sin(i * math.pi / 3), 0) for i in range(6)]
    for i in range(6):
        ball(c[i], 0.023)
        ball(h[i], 0.012)
        bond(c[i], c[(i + 1) % 6])
        bond(c[i], h[i], 0.006)
    me = bpy.data.meshes.new("benzene")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(mat)
    return me


class Swarm:
    def __init__(self, cx, me, seed, tag, n=85):
        rng = random.Random(seed)
        self.items = []
        for i in range(n):
            r = math.sqrt(rng.random()) * (RI - 0.14)
            a = rng.random() * math.tau
            y = 0.15 + rng.random() ** 1.1 * (CUT_DEPTH + 0.9)
            ob = bpy.data.objects.new(f"{tag}{i}", me)
            bpy.context.collection.objects.link(ob)
            self.items.append((ob, Vector((cx + r * math.cos(a), y, r * math.sin(a))),
                               [rng.random() * math.tau for _ in range(6)], 0.45 + 0.35 * rng.random()))

    def update(self, frac, clock, sweep):
        n = frac * len(self.items)
        for i, (ob, p0, ph, size) in enumerate(self.items):
            s = min(max(n - i, 0.0), 1.0) * size
            ob.hide_render = ob.hide_viewport = s <= 0.02
            d = Vector((math.sin(clock * 0.55 + ph[0]), math.sin(clock * 0.4 + ph[1]),
                        math.sin(clock * 0.5 + ph[2]))) * 0.07
            ob.location = p0 + d + Vector((0, -sweep * (2.0 + 2.5 * size), 0))
            ob.scale = (s, s, s)
            ob.rotation_euler = (ph[3] + clock * 0.35, ph[4] + clock * 0.25, ph[5])


def area(name, loc, target, energy, size, color, size_y=None):
    li = bpy.data.lights.new(name, "AREA")
    li.energy = energy
    li.color = color
    li.size = size
    if size_y:
        li.shape = "RECTANGLE"
        li.size_y = size_y
    ob = bpy.data.objects.new(name, li)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    pipes, swarms = {}, {}
    mol = principled("mol", srgb("ff9a70"), 0.16, Emission_Color=(*srgb("ff5236"), 1), Emission_Strength=0.75,
                     Coat_Weight=1.0, Metallic=0.35)
    me = molecule_mesh(mol)
    for name, cx, seed in (("short", -SPACING, 11), ("long", SPACING, 29)):
        pipes[name] = build_pipe(cx, name)
        swarms[name] = Swarm(cx, me, seed, name)
    floor = principled("floor", (0.006, 0.0075, 0.011), 0.17)
    add_bump(floor, 2.2, (1, 1, 1), 0.06, 0.05)
    z = -RO - 0.02
    mesh_obj("floor", [(-60, -60, z), (60, -60, z), (60, 90, z), (-60, 90, z)], [[0, 1, 2, 3]], mat=floor)
    world = bpy.data.worlds.new("w")
    scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (*srgb("050a14"), 1)
    bg.inputs["Strength"].default_value = 1.0
    area("key", (-7, -7, 6), (0, 1.0, 0), 1100, 3.5, (1.0, 0.93, 0.86))
    area("rimL", (-7.5, 6, 3.0), (-1.7, 2.5, 0), 1500, 0.5, (0.22, 0.78, 0.9), 9)
    area("rimR", (7.5, 5, 3.0), (1.7, 2.5, 0), 1300, 0.5, (1.0, 0.55, 0.2), 9)
    area("top", (0, 2.5, 5.5), (0, 3, 0), 420, 8.0, (0.72, 0.82, 1.0), 0.7)
    area("front", (2.5, -10, 0.8), (0, 0, 0), 260, 2.0, (0.72, 0.83, 1.0), 6)
    area("back", (0, 16, 1.0), (0, 6, -0.5), 320, 14.0, (0.1, 0.25, 0.45), 1.2)
    cam = bpy.data.cameras.new("cam")
    cam.sensor_width = 36
    co = bpy.data.objects.new("cam", cam)
    bpy.context.collection.objects.link(co)
    scene.camera = co
    return scene, co, pipes, swarms


def interp_row(rows, t):
    if t <= TIMES[0]:
        return rows[0]
    if t >= TIMES[-1]:
        return rows[-1]
    lo, hi = 0, len(TIMES) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if TIMES[mid] <= t else (lo, mid)
    f = (t - TIMES[lo]) / (TIMES[hi] - TIMES[lo])
    return [x + (y - x) * f for x, y in zip(rows[lo], rows[hi])]


def apply(frame, co, pipes, swarms):
    sec = frame / TL.FPS
    day = TL.sim_day(sec)
    sweep = TL.flush_sweep(sec)
    # the printed marking belongs to the opening macro; it dissolves into the pipe before the wide view
    fade = TL.ease((sec - 1.4) / 1.2)
    for m in bpy.data.materials:
        if m.name.endswith("ink"):
            bsdf_of(m).inputs["Base Color"].default_value = (*(a + (b - a) * fade for a, b in
                                                              zip((0.55, 0.58, 0.63), (0.008, 0.009, 0.012))), 1)
            bsdf_of(m).inputs["Roughness"].default_value = 0.45 - 0.18 * fade
            bsdf_of(m).inputs["Specular IOR Level"].default_value = 0.5 * (1 - fade)
    for ob in bpy.data.objects:
        if ob.name.endswith("txt"):
            ob.hide_render = fade >= 1.0
    for name, paint in pipes.items():
        h = DATA[name]
        cp = interp_row(h["cp"], day)
        if day < -h["T_days"]:
            cp = [0.0] * len(cp)
        paint.set(cp)
        cw = TL.water_level(h, day, TIMES)
        swarms[name].update(min(math.sqrt(max(cw, 0) / CW_MAX), 1.0) * (1 - sweep), sec, sweep)
    c = TL.camera(sec, SPACING)
    co.location = c["pos"]
    co.rotation_euler = (Vector(c["target"]) - Vector(c["pos"])).to_track_quat("-Z", "Y").to_euler()
    co.data.lens = c["lens"]
    co.data.dof.use_dof = True
    co.data.dof.focus_distance = (Vector(c["focus"]) - Vector(c["pos"])).length
    co.data.dof.aperture_fstop = c["fstop"]


def configure(scene, samples, res):
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == "METAL"
    cy = scene.cycles
    cy.device = "GPU"
    cy.samples = samples
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.035
    cy.use_denoising = True
    cy.denoising_use_gpu = True  # OpenImageDenoise on Metal; the CPU path dominated frame time
    cy.max_bounces = 4
    cy.transparent_max_bounces = 4
    cy.caustics_reflective = cy.caustics_refractive = False
    cy.adaptive_min_samples = 6
    cy.sample_clamp_indirect = 6.0
    cy.seed = 7
    r = scene.render
    r.resolution_x, r.resolution_y = 1920, 1080
    r.resolution_percentage = res
    r.use_persistent_data = True
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    scene.view_settings.view_transform = "AgX"
    for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            scene.view_settings.look = look
            break
        except TypeError:
            pass


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    opt = dict(zip(argv[::2], argv[1::2]))
    out = Path(opt["--out"])
    out.mkdir(parents=True, exist_ok=True)
    spec = opt.get("--frames", "0")
    if ":" in spec:
        a, b = map(int, spec.split(":"))
        frames = range(a, b)
    else:
        frames = [int(x) for x in spec.split(",")]
    scene, co, pipes, swarms = build()
    configure(scene, int(opt.get("--samples", 40)), int(opt.get("--res", 100)))
    for f in frames:
        path = out / f"f{f:05d}.png"
        if opt.get("--skip", "0") == "1" and path.exists():
            continue
        apply(f, co, pipes, swarms)
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        print("FRAME", f, flush=True)


main()
