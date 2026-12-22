"""建模和渲染的小工具，几张“照片”的脚本共用。只依赖 bpy 和 numpy。"""
import math

import bpy
import numpy as np


def reset(seed=0):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    np.random.seed(seed)


# ---------- 材质 ----------

def material(name, color=(.8, .8, .8), rough=.5, metal=0., transmission=0., ior=1.45, emission=None,
             strength=0., sheen=0., coat=0., sss=0., sss_radius=(1, .4, .2), sss_scale=.01, alpha=1.):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    p = mat.node_tree.nodes["Principled BSDF"].inputs
    p["Base Color"].default_value = (*color, 1)
    p["Roughness"].default_value = rough
    p["Metallic"].default_value = metal
    p["Transmission Weight"].default_value = transmission
    p["IOR"].default_value = ior
    p["Sheen Weight"].default_value = sheen
    p["Coat Weight"].default_value = coat
    p["Alpha"].default_value = alpha
    if sss:
        p["Subsurface Weight"].default_value = sss
        p["Subsurface Radius"].default_value = sss_radius
        p["Subsurface Scale"].default_value = sss_scale
    if emission is not None:
        p["Emission Color"].default_value = (*emission, 1)
        p["Emission Strength"].default_value = strength
    return mat


def nodes(mat):
    """(节点树, Principled 节点, 新建节点, 连线)，改材质时少写几行。"""
    tree = mat.node_tree
    return tree, tree.nodes["Principled BSDF"], tree.nodes.new, tree.links.new


def bump(mat, scale=40., strength=.2, distance=.01, detail=4., stretch=(1, 1, 1), rough=.6):
    """给材质加一层噪声起伏：布纹、皱褶、皮肤。"""
    tree, bsdf, new, link = nodes(mat)
    coord, mapping = new("ShaderNodeTexCoord"), new("ShaderNodeMapping")
    noise, b = new("ShaderNodeTexNoise"), new("ShaderNodeBump")
    mapping.inputs["Scale"].default_value = stretch
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = detail
    noise.inputs["Roughness"].default_value = rough
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = distance
    link(coord.outputs["Object"], mapping.inputs["Vector"])
    link(mapping.outputs["Vector"], noise.inputs["Vector"])
    link(noise.outputs["Fac"], b.inputs["Height"])
    link(b.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def glass(name, color=(1, 1, 1), rough=0., ior=1.45):
    """玻璃。阴影光线和漫反射光线直接穿过去，不然杯子里的东西照不到光，会发黑。"""
    mat = material(name, color, rough=rough, transmission=1, ior=ior)
    tree, bsdf, new, link = nodes(mat)
    path, both, clear, mix = (new("ShaderNode" + n) for n in ("LightPath", "Math", "BsdfTransparent", "MixShader"))
    both.operation = "MAXIMUM"
    clear.inputs["Color"].default_value = (*(c * .94 for c in color), 1)
    link(path.outputs["Is Shadow Ray"], both.inputs[0])
    link(path.outputs["Is Diffuse Ray"], both.inputs[1])
    link(both.outputs[0], mix.inputs[0])
    link(bsdf.outputs[0], mix.inputs[1])
    link(clear.outputs[0], mix.inputs[2])
    link(mix.outputs[0], tree.nodes["Material Output"].inputs["Surface"])
    return mat


def image_emission(name, path, strength=1.):
    """自发光贴图：投影幕、手机屏幕。"""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    tex, emi, out = (tree.nodes.new(n) for n in ("ShaderNodeTexImage", "ShaderNodeEmission", "ShaderNodeOutputMaterial"))
    tex.image = bpy.data.images.load(path)
    tex.extension = "EXTEND"
    emi.inputs["Strength"].default_value = strength
    tree.links.new(tex.outputs["Color"], emi.inputs["Color"])
    tree.links.new(emi.outputs["Emission"], out.inputs["Surface"])
    return mat


# ---------- 网格 ----------

def mesh(name, verts, faces, mat=None, smooth=True, uvs=None, subdiv=0, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(map(int, f)) for f in faces])
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    if uvs is not None:
        layer = me.uv_layers.new(name="UV")
        idx = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", idx)
        layer.data.foreach_set("uv", np.asarray(uvs, np.float32)[idx].ravel())
    me.validate()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if mat:
        me.materials.append(mat)
    ob.location, ob.rotation_euler = loc, rot
    ob.scale = (scale,) * 3 if np.isscalar(scale) else scale
    if subdiv:
        mod = ob.modifiers.new("subdiv", "SUBSURF")
        mod.levels = mod.render_levels = subdiv
    return ob


def copy(ob, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.):
    """共用网格的实例，省内存。"""
    new = ob.copy()
    bpy.context.scene.collection.objects.link(new)
    new.location, new.rotation_euler = loc, rot
    new.scale = (scale,) * 3 if np.isscalar(scale) else scale
    return new


def loft(name, rings, mat=None, caps=(True, True), **kw):
    """把一串同样点数的闭合截面连成一个壳。"""
    rings = [np.asarray(r, float) for r in rings]
    n = len(rings[0])
    faces = []
    for i in range(len(rings) - 1):
        a, b = i * n, (i + 1) * n
        faces += [(a + j, a + (j + 1) % n, b + (j + 1) % n, b + j) for j in range(n)]
    if caps[0]:
        faces.append(tuple(range(n - 1, -1, -1)))
    if caps[1]:
        faces.append(tuple(range((len(rings) - 1) * n, len(rings) * n)))
    return mesh(name, np.concatenate(rings), faces, mat, **kw)


def lathe(name, profile, mat=None, seg=64, wobble=None, **kw):
    """旋转体。profile 是 [(半径, 高度), …]，半径为 0 的端点会收成一个点附近的小圆。"""
    t = np.linspace(0, 2 * math.pi, seg, endpoint=False)
    rings = []
    for r, z in profile:
        r = max(r, 1e-4)
        rr = r * (wobble(t, z) if wobble else 1)
        rings.append(np.stack([rr * np.cos(t), rr * np.sin(t), np.full(seg, z)], 1))
    return loft(name, rings, mat, caps=(profile[0][0] < 1e-3, profile[-1][0] < 1e-3), **kw)


def superellipse(w, d, power=4., count=64, z=0., cx=0., cy=0.):
    t = np.linspace(0, 2 * math.pi, count, endpoint=False)
    c, s = np.cos(t), np.sin(t)
    k = 2 / power
    return np.stack([cx + w / 2 * np.sign(c) * np.abs(c) ** k, cy + d / 2 * np.sign(s) * np.abs(s) ** k,
                     np.full(count, z)], 1)


def box(name, size, loc=(0, 0, 0), mat=None, bevel=0., rot=(0, 0, 0)):
    x, y, z = (s / 2 for s in size)
    v = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    ob = mesh(name, v, f, mat, smooth=bool(bevel), loc=loc, rot=rot)
    if bevel:
        mod = ob.modifiers.new("bevel", "BEVEL")
        mod.width, mod.segments = bevel, 4
        mod.harden_normals = False
    return ob


def tube(name, path, radius, mat=None, seg=16, closed=False, **kw):
    """沿一条折线扫出管子：杯把、话筒杆。radius 可以是数，也可以每点一个。"""
    p = np.asarray(path, float)
    rad = np.broadcast_to(radius, len(p))
    tan = np.gradient(p, axis=0)
    tan /= np.linalg.norm(tan, axis=1, keepdims=True)
    ref = np.array([0, 0, 1.]) if abs(tan[0][2]) < .9 else np.array([1., 0, 0])
    t = np.linspace(0, 2 * math.pi, seg, endpoint=False)
    rings = []
    for q, d, r in zip(p, tan, rad):
        u = np.cross(ref, d)
        u /= np.linalg.norm(u)
        w = np.cross(d, u)
        ref = w
        rings.append(q + r * (np.cos(t)[:, None] * u + np.sin(t)[:, None] * w))
    return loft(name, rings, mat, caps=(not closed, not closed), **kw)


def strands(name, pts, r0, r1, mat):
    """头发：pts 形状 (根数, 每根点数, 3)，半径从发根 r0 收到发梢 r1。"""
    n, k = pts.shape[:2]
    data = bpy.data.hair_curves.new(name)
    data.add_curves([k] * n)
    data.attributes["position"].data.foreach_set("vector", pts.astype(np.float32).ravel())
    rad = data.attributes.get("radius") or data.attributes.new("radius", "FLOAT", "POINT")
    rad.data.foreach_set("value", np.tile(np.linspace(r0, r1, k, dtype=np.float32), n))
    data.materials.append(mat)
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ---------- 灯、相机、出图 ----------

def look_at(loc, target):
    from mathutils import Vector
    return (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def area(loc, target, size, power, color=(1, 1, 1), size_y=None, spread=math.pi):
    light = bpy.data.lights.new("area", "AREA")
    light.energy, light.color, light.size, light.spread = power, color, size, spread
    if size_y:
        light.shape, light.size_y = "RECTANGLE", size_y
    ob = bpy.data.objects.new("area", light)
    bpy.context.scene.collection.objects.link(ob)
    ob.location, ob.rotation_euler = loc, look_at(loc, target)
    return ob


def spot(loc, target, power, angle, color=(1, 1, 1), blend=.6, radius=.05):
    light = bpy.data.lights.new("spot", "SPOT")
    light.energy, light.color, light.spot_size, light.spot_blend = power, color, math.radians(angle), blend
    light.shadow_soft_size = radius
    ob = bpy.data.objects.new("spot", light)
    bpy.context.scene.collection.objects.link(ob)
    ob.location, ob.rotation_euler = loc, look_at(loc, target)
    return ob


def world(color, strength=1.):
    w = bpy.data.worlds.new("world")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"].inputs
    bg["Color"].default_value = (*color, 1)
    bg["Strength"].default_value = strength
    bpy.context.scene.world = w


def camera(loc, target, lens, fstop=None, focus=None, sensor=36., shift=(0, 0)):
    cam = bpy.data.cameras.new("camera")
    cam.lens, cam.sensor_width = lens, sensor
    cam.shift_x, cam.shift_y = shift
    cam.clip_start = .01
    if fstop:
        cam.dof.use_dof = True
        cam.dof.aperture_fstop = fstop
        cam.dof.focus_distance = focus
    ob = bpy.data.objects.new("camera", cam)
    bpy.context.scene.collection.objects.link(ob)
    ob.location, ob.rotation_euler = loc, look_at(loc, target)
    bpy.context.scene.camera = ob
    return ob


def render(path, width, height, samples, look="AgX - Medium High Contrast", exposure=0., bounces=8,
           transparent=False):
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = width, height, 100
    s.render.film_transparent = transparent
    s.cycles.device = "CPU"
    s.cycles.samples = samples
    s.cycles.use_adaptive_sampling = True
    s.cycles.adaptive_threshold = .02
    s.cycles.use_denoising = True
    s.cycles.denoiser = "OPENIMAGEDENOISE"
    s.cycles.max_bounces = bounces
    s.cycles.transmission_bounces = bounces
    s.cycles.transparent_max_bounces = 12
    s.cycles.caustics_reflective = s.cycles.caustics_refractive = False
    s.cycles.sample_clamp_indirect = 6
    s.cycles_curves.shape = "RIBBONS"
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = look
    s.view_settings.exposure = exposure
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    s.render.image_settings.color_depth = "16"
    s.render.filepath = path
    bpy.ops.render.render(write_still=True)
