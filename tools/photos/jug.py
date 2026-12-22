"""第二版照片：量杯里的 256 毫升午饭；第四版转让广告：那台破壁机。

用法（见 README）：python tools/photos/jug.py jug 输出.png [宽 高 采样数]
                  python tools/photos/jug.py blender 输出.png [宽 高 采样数]
"""
import math
import pathlib
import sys

import bpy
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kit  # noqa: E402

# 量杯内壁：底半径、口半径、内高（米）。刻度和液面都按体积算，256 就是 256
R0, R1, H, WALL, BASE = .0335, .0440, .105, .0028, .006
SLURRY = (.205, .222, .132)


def radius(z):
    return R0 + (R1 - R0) * z / H


def level(ml):
    """倒进 ml 毫升以后，液面离杯底多高。"""
    lo, hi = 0., H
    for _ in range(60):
        z = (lo + hi) / 2
        vol = math.pi * z / 3 * (R0 ** 2 + R0 * radius(z) + radius(z) ** 2) * 1e6
        lo, hi = (z, hi) if vol < ml else (lo, z)
    return z


def slurry_material(name="糊"):
    mat = kit.material(name, SLURRY, rough=.28, coat=.35, sss=.25, sss_radius=(1, .9, .5), sss_scale=.004)
    tree, bsdf, new, link = kit.nodes(mat)
    coord = new("ShaderNodeTexCoord")
    fine, speck = new("ShaderNodeTexNoise"), new("ShaderNodeTexVoronoi")
    ramp, dots, mix, mix2 = new("ShaderNodeValToRGB"), new("ShaderNodeValToRGB"), new("ShaderNodeMix"), new("ShaderNodeMix")
    fine.inputs["Scale"].default_value, fine.inputs["Detail"].default_value = 90, 6
    speck.inputs["Scale"].default_value = 520
    ramp.color_ramp.elements[0].color = (*(c * .86 for c in SLURRY), 1)
    ramp.color_ramp.elements[1].color = (*(c * 1.13 for c in SLURRY), 1)
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = .38, .62
    dots.color_ramp.elements[0].position, dots.color_ramp.elements[1].position = .10, .17
    dots.color_ramp.elements[0].color, dots.color_ramp.elements[1].color = (1, 1, 1, 1), (0, 0, 0, 1)
    pick = new("ShaderNodeSeparateColor")
    less = new("ShaderNodeMath")
    less.operation, less.inputs[1].default_value = "GREATER_THAN", .80
    mul = new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    for m in (mix, mix2):
        m.data_type = "RGBA"
    link(coord.outputs["Object"], fine.inputs["Vector"])
    link(coord.outputs["Object"], speck.inputs["Vector"])
    link(fine.outputs["Fac"], ramp.inputs["Fac"])
    link(speck.outputs["Distance"], dots.inputs["Fac"])
    link(speck.outputs["Color"], pick.inputs["Color"])
    link(pick.outputs["Red"], less.inputs[0])
    link(less.outputs[0], mul.inputs[0])
    link(dots.outputs["Color"], mul.inputs[1])
    link(mul.outputs[0], mix.inputs["Factor"])
    link(ramp.outputs["Color"], mix.inputs["A"])
    mix.inputs["B"].default_value = (.045, .034, .022, 1)
    link(mix.outputs["Result"], bsdf.inputs["Base Color"])
    tree.nodes.remove(mix2)
    return kit.bump(mat, scale=260, strength=.18, distance=.0006, detail=5)


def decal(path):
    """杯壁上印的刻度。横轴是 100 度圆弧，纵轴是内高。"""
    w, h = 1500, 1640
    im = Image.new("RGBA", (w, h), (178, 30, 26, 0))
    d = ImageDraw.Draw(im)
    big, small = ImageFont.load_default(172), ImageFont.load_default(132)
    red = (168, 26, 22, 255)
    y = lambda ml: h - level(ml) / H * h
    x0 = 430
    for ml in range(50, 401, 50):
        major = ml % 100 == 0
        d.rounded_rectangle([x0, y(ml) - 8, x0 + (330 if major else 190), y(ml) + 8], 6, fill=red)
        if major:
            d.text((x0 + 372, y(ml)), str(ml), font=big, fill=red, anchor="lm")
    for ml in range(25, 400, 50):
        d.rounded_rectangle([x0, y(ml) - 5, x0 + 110, y(ml) + 5], 4, fill=red)
    d.text((x0 + 372 + 318, y(400) + 14), "mL", font=small, fill=red, anchor="lm")
    im.save(path)


def decal_material(path):
    mat = kit.material("刻度漆", (.36, .012, .010), rough=.4)
    tree, bsdf, new, link = kit.nodes(mat)
    tex = new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(path)
    tex.extension = "CLIP"
    link(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    return mat


def film_material(z0, z1):
    """杯壁上挂的一层糊：越往上越薄，边缘不齐。"""
    mat = kit.material("挂壁", tuple(c * 1.05 for c in SLURRY), rough=.3, coat=.3)
    tree, bsdf, new, link = kit.nodes(mat)
    coord, sep, noise, grad, add, ramp = (new("ShaderNode" + n) for n in
                                          ("TexCoord", "SeparateXYZ", "TexNoise", "MapRange", "Math", "ValToRGB"))
    mapping = new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1, 1, .35)
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 130, 5
    grad.inputs["From Min"].default_value, grad.inputs["From Max"].default_value = z0, z1
    grad.inputs["To Min"].default_value, grad.inputs["To Max"].default_value = .62, -.42
    add.operation = "ADD"
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = .50, .72
    ramp.color_ramp.elements[1].color = (.82, .82, .82, 1)
    link(coord.outputs["Object"], sep.inputs["Vector"])
    link(coord.outputs["Object"], mapping.inputs["Vector"])
    link(mapping.outputs["Vector"], noise.inputs["Vector"])
    link(sep.outputs["Z"], grad.inputs["Value"])
    link(noise.outputs["Fac"], add.inputs[0])
    link(grad.outputs["Result"], add.inputs[1])
    link(add.outputs[0], ramp.inputs["Fac"])
    link(ramp.outputs["Color"], bsdf.inputs["Alpha"])
    return mat


def jug(slurry):
    glass = kit.glass("玻璃", (.965, .985, .978), ior=1.47)
    top = level(256)
    seg = 160
    t = np.linspace(0, 2 * math.pi, seg, endpoint=False)
    beak = np.exp(-((np.abs((t - math.pi + math.pi) % (2 * math.pi) - math.pi)) / .30) ** 2)  # 杯嘴朝左

    def ring(r, z, k=0.):
        rr = r + beak * k * .0085
        return np.stack([rr * np.cos(t), rr * np.sin(t), np.full(seg, z) + beak * k * .0022], 1)

    zs = np.linspace(0, H, 22)
    lip = lambda z: max(0, (z - H * .80) / (H * .20)) ** 1.7
    outer = [ring(radius(0) + WALL - .003, -BASE), ring(radius(0) + WALL - .0008, -BASE + .0012)]
    outer += [ring(radius(z) + WALL, z, lip(z)) for z in zs]
    rim = [ring(radius(H) + WALL * .85, H + .0011, 1), ring(radius(H) + WALL * .4, H + .0015, 1)]
    inner = [ring(radius(z), z, lip(z)) for z in zs[::-1]] + [ring(radius(0) - .003, .0002)]
    kit.loft("量杯", [ring(.001, -BASE), ring(radius(0) * .85, -BASE)] + outer + rim + inner + [ring(.001, 0)], glass)

    path = [(radius(.092) + .0012, 0, .092), (.058, 0, .0955), (.0700, 0, .0915), (.0765, 0, .080), (.0765, 0, .064),
            (.0735, 0, .048), (.0660, 0, .036), (.0540, 0, .0300), (radius(.028) + .0012, 0, .0285)]
    p = np.array(path)
    s = np.linspace(0, len(p) - 1, 60)
    smooth = np.stack([np.interp(s, range(len(p)), p[:, i]) for i in range(3)], 1)
    for _ in range(12):
        smooth[1:-1] = (smooth[:-2] + smooth[2:] + 2 * smooth[1:-1]) / 4
    kit.tube("杯把", smooth, .0047, glass, seg=20, scale=(1, 1.25, 1))

    # 糊：外壁嵌进玻璃 0.2 毫米，看起来才是贴着杯壁的
    over = .0002
    body = [ring(.001, .0004), ring(radius(0) - .0025, .0004)]
    body += [ring(radius(z) + over, z) for z in np.linspace(.0015, top, 14)]
    body += [ring(radius(top) - .0006, top - .0005), ring(radius(top) - .0022, top - .0011)]
    rng = np.random.default_rng(8)
    for q in np.linspace(.92, .02, 16):
        r = ring((radius(top) - .0022) * q, top - .0011)
        r[:, 2] += .00035 * np.sin(r[:, 0] * 260 + 1) * np.cos(r[:, 1] * 230) + .00015 * rng.normal(size=seg) * q
        body.append(r)
    kit.loft("糊", body, slurry)
    kit.lathe("挂壁", [(radius(z) - .00025, z) for z in np.linspace(top - .001, top + .021, 14)],
              film_material(top - .001, top + .021), seg=120)

    # 浮沫：贴着杯壁一圈，中间零星几处
    froth = kit.material("沫", tuple(min(1, c * 1.55 + .05) for c in SLURRY), rough=.12, coat=.6, transmission=.12)
    bubble = kit.lathe("泡", [(0, -.6), (.8, -.6), (1, 0), (.95, .32), (.8, .6), (.5, .87), (0, 1)], froth, seg=18, loc=(0, 9, 0))
    for i in range(620):
        edge = rng.random() < .78
        a = rng.uniform(0, 2 * math.pi)
        r = (radius(top) - .0012 - abs(rng.normal(0, .0028))) if edge else rng.uniform(0, .030)
        if not edge and math.sin(a * 3 + r * 200) < .55:
            continue
        kit.copy(bubble, (r * math.cos(a), r * math.sin(a), top - .0012), scale=float(np.clip(rng.lognormal(-7.45, .5), .00025, .0019)))

    path = str(pathlib.Path(bpy.app.tempdir) / "decal.png")
    decal(path)
    arc = np.radians(np.linspace(-100 - 50, -100 + 50, 40))
    v, uv, f = [], [], []
    for i, z in enumerate((0, H)):
        for j, a in enumerate(arc):
            r = radius(z) + WALL + .00012
            v.append((r * math.cos(a), r * math.sin(a), z))
            uv.append((j / 39, i))
    f = [(j, j + 1, 41 + j, 40 + j) for j in range(39)]
    kit.mesh("刻度", v, f, decal_material(path), uvs=uv)
    return top


def claw(loc, rot, size=1.):
    """大闸蟹的一截蟹钳，掌上带一撮绒毛。"""
    shell = kit.bump(kit.material("蟹壳", (.46, .085, .018), rough=.32, coat=.5, sss=.1, sss_scale=.002), 420, .35, .0008)
    tree, bsdf, new, link = kit.nodes(shell)
    coord, sep, ramp = new("ShaderNodeTexCoord"), new("ShaderNodeSeparateXYZ"), new("ShaderNodeValToRGB")
    grad = new("ShaderNodeMapRange")
    grad.inputs["From Min"].default_value, grad.inputs["From Max"].default_value = 0, .038
    e = ramp.color_ramp.elements
    e[0].color, e[1].color, e[1].position = (.40, .065, .016, 1), (.72, .52, .36, 1), 1
    mid = ramp.color_ramp.elements.new(.72)
    mid.color = (.62, .15, .035, 1)
    link(coord.outputs["Object"], sep.inputs["Vector"])
    link(sep.outputs["Z"], grad.inputs["Value"])
    link(grad.outputs["Result"], ramp.inputs["Fac"])
    link(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    root = bpy.data.objects.new("蟹钳", None)
    bpy.context.scene.collection.objects.link(root)
    parts = []

    t = np.linspace(0, 2 * math.pi, 40, endpoint=False)
    rings = []
    for k in np.linspace(0, 1, 18):
        r = math.sin(math.pi * (.10 + .84 * k)) ** .65
        z = -.016 + .036 * k
        rings.append(np.stack([.0102 * r * np.cos(t) * (1 + .12 * np.cos(t)), .0066 * r * np.sin(t), np.full(40, z)], 1))
    palm = kit.loft("掌", rings, shell, subdiv=1)
    parts.append(palm)

    def finger(base, bulge, z0, length, r0, side):
        k = np.linspace(0, 1, 24)
        x = side * (base * (1 - k) ** .8 + bulge * np.sin(math.pi * k ** .9) + .0004)
        path = np.stack([x, .0005 * np.sin(k * 3), z0 + length * k], 1)
        rad = r0 * (1 - k ** 1.8) ** .75 + .0003
        parts.append(kit.tube("指", path, rad, shell, seg=20, scale=(1, .80, 1)))
        for i in range(5, 20, 3):
            tooth = kit.lathe("齿", [(.0010, 0), (.0008, .0006), (0, .0012)], shell, seg=10,
                              loc=(x[i] - side * rad[i] * .86, 0, path[i, 2]), rot=(0, -side * math.pi / 2, 0),
                              scale=1.25 - i / 28)
            parts.append(tooth)

    finger(.0048, .0018, .012, .0245, .0050, 1)
    finger(.0060, .0052, .015, .0225, .0033, -1)

    rng = np.random.default_rng(5)
    n = 2600
    a, k = rng.uniform(0, 2 * math.pi, n), rng.beta(2, 2, n)
    r = np.sin(math.pi * (.10 + .84 * k)) ** .65
    root_p = np.stack([.0102 * r * np.cos(a) * (1 + .12 * np.cos(a)), .0066 * r * np.sin(a), -.016 + .036 * k], 1)
    out = np.stack([np.cos(a), np.sin(a) * 1.4, np.zeros(n)], 1)
    d = out + rng.normal(0, .35, (n, 3)) + [0, 0, .55]
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    ln = rng.uniform(.0016, .0040, n)[:, None]
    pts = np.stack([root_p, root_p + d * ln * .5, root_p + d * ln + [0, 0, -.0006]], 1)
    fur = kit.material("绒毛", (.075, .036, .016), rough=.6)
    parts.append(kit.strands("绒毛", pts, .00009, .00003, fur))
    for p in parts:
        p.parent = root
    root.location, root.rotation_euler, root.scale = loc, rot, (size,) * 3


def gold(top):
    """佛跳墙上飘的金箔，打成了小碎片。"""
    leaf = kit.material("金箔", (.92, .62, .16), rough=.22, metal=1)
    rng = np.random.default_rng(12)
    for x, y, s in ((-.0160, -.014, .0048), (.003, -.022, .0034), (-.026, .006, .0040), (-.004, .010, .0042), (-.010, -.002, .0026),
                    (.0215, -.0205, .0028)):
        n = 9
        a = np.sort(rng.uniform(0, 2 * math.pi, n))
        r = s * rng.uniform(.55, 1.1, n)
        v = np.stack([r * np.cos(a), r * np.sin(a) * .7, rng.uniform(-.0003, .0007, n)], 1)
        kit.mesh("金箔", np.concatenate([[(0, 0, .0004)], v]), [(0, i + 1, (i + 1) % n + 1) for i in range(n)], leaf,
                 smooth=False, loc=(x, y, top + .0002), rot=(0, 0, rng.uniform(0, 6)))


def digits(path):
    im = Image.new("RGB", (420, 160), (3, 3, 4))
    d = ImageDraw.Draw(im)
    d.text((210, 84), "3:00", font=ImageFont.load_default(128), fill=(255, 46, 28), anchor="mm")
    im = Image.blend(im, im.filter(ImageFilter.GaussianBlur(9)), .35)
    im.save(path)


def blender(loc=(0, 0, 0), rot=0., slurry=None):
    """2000 瓦的商用破壁机：方底座、旋钮、方杯、黑盖子。"""
    root = bpy.data.objects.new("破壁机", None)
    bpy.context.scene.collection.objects.link(root)
    parts = []
    black = kit.material("黑塑料", (.017, .017, .019), rough=.34, coat=.15)
    soft = kit.material("橡胶", (.02, .02, .021), rough=.62)
    steel = kit.material("不锈钢", (.60, .60, .61), rough=.24, metal=1)
    clear = kit.glass("杯体", (.95, .965, .965), rough=.02, ior=1.38)

    def add(ob):
        parts.append(ob)
        return ob

    prof = [(.196, .216, .000), (.206, .226, .005), (.208, .228, .020), (.204, .222, .070), (.190, .206, .125), (.172, .186, .160),
            (.160, .172, .174), (.150, .160, .180)]
    add(kit.loft("底座", [kit.superellipse(w, d, 5, 96, z) for w, d, z in prof], black, subdiv=1))
    add(kit.loft("钢圈", [kit.superellipse(w, w, 5, 96, z) for w, z in ((.150, .179), (.153, .182), (.153, .190), (.148, .193))], steel))
    tilt = math.radians(8)
    front = lambda z: -.114 + max(0, z - .02) * .062
    add(kit.box("面板", (.150, .003, .092), (0, front(.075) - .0004, .072), soft, bevel=.0012, rot=(-tilt * .45, 0, 0)))
    knob = [(0, 0), (.026, 0), (.027, .002), (.0255, .017), (.0235, .0195), (0, .0195)]
    add(kit.lathe("旋钮", knob, steel, seg=72, loc=(0, front(.066) - .001, .062), rot=(math.radians(90) - tilt * .45, 0, 0)))
    add(kit.box("旋钮刻线", (.0022, .0012, .013), (.0, front(.066) - .0212, .0735), black))
    for x in (-.053, .053):
        add(kit.box("拨杆座", (.020, .003, .032), (x, front(.066) - .0022, .062), black, bevel=.0012, rot=(-tilt * .45, 0, 0)))
        add(kit.box("拨杆", (.010, .012, .014), (x, front(.066) - .008, .066), steel, bevel=.002, rot=(math.radians(18), 0, 0)))
    path = str(pathlib.Path(bpy.app.tempdir) / "digits.png")
    digits(path)
    add(kit.mesh("数码管", [(-.026, 0, 0), (.026, 0, 0), (.026, .0012, .0198), (-.026, .0012, .0198)], [(0, 1, 2, 3)],
                 kit.image_emission("数码管", path, 1.6), smooth=False, uvs=[(0, 0), (1, 0), (1, 1), (0, 1)],
                 loc=(0, front(.1) - .0034, .094)))
    for x in (-.078, .078):
        for y in (-.085, .085):
            add(kit.lathe("脚", [(0, -.008), (.013, -.008), (.014, 0), (0, 0)], soft, seg=24, loc=(x, y, 0)))

    # 方杯：八棱内收的截面，从刀座往上放大
    z0 = .196
    add(kit.lathe("刀座", [(0, z0 - .004), (.050, z0 - .004), (.053, z0), (.053, z0 + .018), (.046, z0 + .024), (0, z0 + .024)], soft, seg=72))
    out = [(.098, .022), (.108, .034), (.118, .070), (.132, .130), (.146, .190), (.154, .222), (.158, .230)]
    th = .0032
    shell = [kit.superellipse(w, w, 5.5, 112, z0 + z) for w, z in out]
    shell += [kit.superellipse(w - 2 * th, w - 2 * th, 5.5, 112, z0 + z) for w, z in out[::-1]]
    add(kit.loft("杯体", shell, clear))
    grip = np.array([(.066, .178), (.092, .186), (.112, .180), (.121, .160), (.122, .130), (.117, .092), (.104, .068), (.082, .058), (.060, .060)])
    s = np.linspace(0, len(grip) - 1, 50)
    gp = np.stack([np.interp(s, range(len(grip)), grip[:, 0]), np.zeros(50), z0 + np.interp(s, range(len(grip)), grip[:, 1])], 1)
    for _ in range(10):
        gp[1:-1] = (gp[:-2] + gp[2:] + 2 * gp[1:-1]) / 4
    add(kit.tube("把手", gp, .0105, soft, seg=20, scale=(1, 1.3, 1)))
    lid = [(.166, .226), (.170, .230), (.170, .246), (.164, .252), (.120, .255), (.074, .256), (.072, .272), (.060, .278), (.001, .279)]
    add(kit.loft("盖子", [kit.superellipse(w, w, 5, 96, z0 + z) for w, z in lid], soft, caps=(True, True)))
    for i in range(4):
        a = i * math.pi / 2 + .3
        up = .010 if i % 2 else -.003
        v = [(.004, -.005, 0), (.004, .005, 0), (.030, .004, up), (.034, -.003, up * 1.3), (.028, -.005, up)]
        blade = kit.mesh("刀片", v + [(x, y, z + .0012) for x, y, z in v],
                         [(0, 1, 2, 3, 4), (9, 8, 7, 6, 5)] + [(j, (j + 1) % 5, (j + 1) % 5 + 5, j + 5) for j in range(5)],
                         steel, smooth=False, loc=(0, 0, z0 + .034), rot=(0, 0, a))
        add(blade)
    if slurry:
        rest = [kit.superellipse(np.interp(z, [q[1] for q in out], [q[0] for q in out]) - 2 * th + .0003, None or
                                 np.interp(z, [q[1] for q in out], [q[0] for q in out]) - 2 * th + .0003, 5.5, 112, z0 + z)
                for z in np.linspace(.0235, .036, 5)]
        add(kit.loft("剩的糊", rest, slurry))
        zz = np.linspace(.036, .125, 16)
        wall = [kit.superellipse(np.interp(z, [q[1] for q in out], [q[0] for q in out]) - 2 * th - .0004,
                                 np.interp(z, [q[1] for q in out], [q[0] for q in out]) - 2 * th - .0004, 5.5, 112, z0 + z) for z in zz]
        add(kit.loft("挂壁", wall, film_material(z0 + .034, z0 + .125), caps=(False, False)))
    for p in parts:
        p.parent = p.parent or root
    root.location, root.rotation_euler = loc, (0, 0, rot)
    return root


def pantry():
    """茶水间：台面、白瓷砖墙、一摞纸杯。"""
    stone = kit.material("台面", (.56, .53, .49), rough=.22, coat=.25)
    tree, bsdf, new, link = kit.nodes(stone)
    noise, ramp = new("ShaderNodeTexNoise"), new("ShaderNodeValToRGB")
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 420, 8
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = .36, .60
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (.44, .42, .39, 1), (.60, .575, .535, 1)
    coord = new("ShaderNodeTexCoord")
    link(coord.outputs["Object"], noise.inputs["Vector"])
    link(noise.outputs["Fac"], ramp.inputs["Fac"])
    link(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    kit.box("台面", (2.4, 1.1, .04), (0, .05, -BASE - .02), stone, bevel=.004)

    tile = kit.material("瓷砖", (.70, .71, .69), rough=.10, coat=.5)
    grout = kit.material("缝", (.34, .33, .31), rough=.9)
    kit.box("墙", (2.4, .02, 1.4), (0, .505, .66), grout)
    one = kit.box("砖", (.148, .010, .073), (0, 9, 0), tile, bevel=.0022)
    rng = np.random.default_rng(3)
    for i in range(15):
        for j in range(-8, 9):
            kit.copy(one, (j * .151 + (.0755 if i % 2 else 0), .491, .028 + i * .076),
                     (rng.normal(0, .006), 0, rng.normal(0, .004)))
    paper = kit.material("纸杯", (.74, .72, .68), rough=.6)
    cup = kit.lathe("纸杯", [(.026, .002), (.026, 0), (.0255, 0), (.0262, .004), (.0385, .092), (.0402, .0935), (.0398, .0952), (.0380, .094),
                             (.0255, .005), (0, .005)], paper, seg=64, loc=(.215, .33, -BASE))
    for k in range(1, 5):
        kit.copy(cup, (.215, .33, -BASE + k * .0115))


def spills(slurry):
    rng = np.random.default_rng(21)
    drop = kit.lathe("滴", [(0, 0), (1, 0), (.96, .16), (.75, .33), (.4, .43), (0, .46)], slurry, seg=28, loc=(0, 9, 0))
    for x, y, s in ((-.062, -.030, .0036), (-.071, -.024, .0018), (-.056, -.046, .0024), (.050, -.050, .0015), (-.080, -.041, .0013),
                    (-.049, -.055, .0011)):
        kit.copy(drop, (x, y, -BASE), (0, 0, rng.uniform(0, 6)), (s, s * rng.uniform(.75, 1), s))


def shoot_jug(out, width, height, samples):
    slurry = slurry_material()
    top = jug(slurry)
    claw((.0150, .0040, top + .0060), (math.radians(-6), math.radians(24), math.radians(12)), 1.10)
    gold(top)
    pantry()
    spills(slurry)
    blender((-.205, .270, -BASE + .008), math.radians(16), slurry)
    kit.world((.62, .68, .74), .30)
    kit.area((-1.15, -.35, .85), (0, 0, .05), .95, 27, (.94, .97, 1), 1.15)       # 左边的窗
    kit.area((.55, -.55, 1.25), (0, .1, 0), .30, 7, (1, .93, .82), 1.2)           # 顶上的灯管
    kit.area((.9, .25, .55), (0, 0, .06), .5, 3.2, (1, .90, .76))
    kit.camera((-.020, -.560, .245), (.0035, 0, .0505), 93.2, fstop=5.0, focus=.585)
    kit.render(out, width, height, samples, exposure=.35, bounces=14)


def shoot_blender(out, width, height, samples):
    """分类广告里的产品照：白底，微俯视。"""
    white = kit.material("白底", (.86, .86, .86), rough=.8)
    t = np.linspace(0, math.pi / 2, 14)
    curve = [(-1.6, 0)] + [(.5 + .5 * math.sin(a), .5 - .5 * math.cos(a)) for a in t] + [(1.0, 2.6)]
    v = [(x, y, z) for x in (-2, 2) for y, z in curve]
    n = len(curve)
    kit.mesh("背景", v, [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], white, loc=(0, 0, -.008))
    blender((0, 0, 0), math.radians(-24), slurry_material())
    kit.world((1, 1, 1), .55)
    kit.area((-1.0, -1.1, 1.3), (0, 0, .2), .8, 26, size_y=1.1)
    kit.area((1.2, -.5, .8), (0, 0, .2), .5, 8, size_y=1.0)
    kit.camera((0, -1.75, .60), (.012, 0, .232), 85, fstop=11, focus=1.8)
    kit.render(out, width, height, samples, exposure=.45, bounces=14)


def main():
    what, out = sys.argv[1:3]
    kit.reset(256)
    if what == "jug":
        shoot_jug(out, *(int(a) for a in (sys.argv[3:6] or (1000, 1250, 72))))
    else:
        shoot_blender(out, *(int(a) for a in (sys.argv[3:6] or (560, 640, 96))))


if __name__ == "__main__":
    main()
