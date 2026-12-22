"""头版照片：庆功宴会场。大屏幕上是那串哈希，台下坐满了人，香槟塔还没倒满。

用法（见 README）：python tools/photos/banquet.py 输出.png [宽 高 采样数]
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
import people  # noqa: E402

FONT = HERE.parent / ".font-src" / "CourierPrime-Bold.ttf"
HUMANS = HERE.parent / ".photo-src" / "human_base_meshes_bundle.blend"
HASH = ["2770967cfde1c581", "8a4b2f733b7a506a", "009da6694fba0fd2", "f40738fe64b9d9e1"]

SCREEN_Y, SCREEN_W, SCREEN_H, SCREEN_Z = 6.6, 6.7, 3.77, 1.52
EYE = (-1.15, -13.2, 1.62)


def slide(path):
    """投影的那一页：白底黑字，中间亮四周暗。"""
    w, h = 1920, 1080
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.hypot((xx - w * .5) / w, (yy - h * .46) / h * .8)
    base = np.clip(1 - .34 * d ** 1.6, 0, 1)[..., None] * np.array([246, 245, 240])
    im = Image.fromarray(base.astype(np.uint8))
    dr = ImageDraw.Draw(im)
    font = ImageFont.truetype(str(FONT), 158)
    step = font.getlength("0") * 1.05
    x0, y0, lead = (w - step * 16 + step * .05) / 2, 160, 204
    for i, row in enumerate(HASH):
        for j, ch in enumerate(row):
            dr.text((x0 + j * step, y0 + i * lead), ch, font=font, fill=(24, 23, 24))
    im = im.filter(ImageFilter.GaussianBlur(1.6))
    im.save(path)


def laser(path, width, height):
    """激光笔的红点。色调映射会把亮红洗成粉的，所以渲染完再点上去。"""
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    bpy.context.view_layer.update()
    spot3 = Vector((.925, SCREEN_Y, SCREEN_Z + SCREEN_H * .660))
    u, v, _ = world_to_camera_view(bpy.context.scene, bpy.context.scene.camera, spot3)
    a = np.asarray(Image.open(path).convert("RGB"), np.float32) / 255
    y, x = np.mgrid[0:height, 0:width]
    d = np.hypot(x - u * width, y - (1 - v) * height) / (width / 1480)
    core, halo = np.clip(9.5 - d, 0, 1), .55 * np.exp(-(d / 13) ** 2)
    k = np.maximum(core, halo)[..., None]
    a = a * (1 - k) + np.array([.93, .05, .04]) * k
    Image.fromarray((a * 255 + .5).astype(np.uint8)).save(path)


def drape(width, height, folds, depth, seed, mat, loc):
    """带褶的幕布。"""
    rng = np.random.default_rng(seed)
    nx, nz = int(width * 60), 14
    x = np.linspace(0, width, nx)
    ph = rng.uniform(0, 6.28, 4)
    wave = np.sin(x * folds * 2 * math.pi / width + .9 * np.sin(x * 2.1 + ph[0])) + .35 * np.sin(x * 23 + ph[1])
    v, f = [], []
    for i, z in enumerate(np.linspace(0, height, nz)):
        k = 1 - .25 * z / height
        y = depth * k * (wave + .25 * np.sin(x * 3.3 + z * 1.1 + ph[2]))
        v.append(np.stack([x - width / 2, y, np.full(nx, z)], 1))
    for i in range(nz - 1):
        a, b = i * nx, (i + 1) * nx
        f += [(a + j, a + j + 1, b + j + 1, b + j) for j in range(nx - 1)]
    return kit.mesh("幕布", np.concatenate(v), f, mat, loc=loc)


def tablecloth(radius, height, seed, mat):
    """圆桌布：桌面平，边上垂下来打褶。"""
    rng = np.random.default_rng(seed)
    seg = 220
    t = np.linspace(0, 2 * math.pi, seg, endpoint=False)
    wave = np.sin(t * 15 + 1.2 * np.sin(t * 2 + rng.uniform(0, 6))) + .4 * np.sin(t * 27 + rng.uniform(0, 6))
    rings = [np.stack([r * np.cos(t), r * np.sin(t), np.full(seg, height)], 1) for r in (.01, radius * .6, radius)]
    for k in np.linspace(.04, 1, 9):
        r = radius + .012 + .055 * k + wave * .034 * k ** .7
        rings.append(np.stack([r * np.cos(t), r * np.sin(t), np.full(seg, height * (1 - k) + .01)], 1))
    return kit.loft("桌布", rings, mat, caps=(True, False))


def tableware(glass, wine):
    """桌上那几样东西的原型，放到看不见的地方，再复制。"""
    cup = [(.033, 0), (.033, .002), (.006, .006), (.0035, .02), (.0035, .085), (.012, .095), (.034, .125), (.039, .155),
           (.034, .205), (.0325, .205), (.037, .155), (.032, .126), (.010, .099), (0, .098)]
    red = [(0, .099), (.010, .1), (.0315, .1265), (.0355, .145), (0, .145)]
    bottle = [(0, 0), (.037, 0), (.038, .005), (.038, .19), (.034, .215), (.016, .245), (.0145, .30), (.016, .302),
              (.016, .315), (0, .315)]
    foil = kit.material("酒标", (.62, .55, .4), rough=.6)
    green = kit.material("酒瓶", (.012, .03, .016), rough=.08, coat=1)
    far = (0, 60, 0)
    ob = [kit.lathe("酒杯", cup, glass, seg=32, loc=far), kit.lathe("酒", red, wine, seg=24, loc=far),
          kit.lathe("酒瓶", bottle, green, seg=32, loc=far),
          kit.lathe("酒标", [(.0385, .06), (.0387, .061), (.0387, .15), (.0385, .151)], foil, seg=32, loc=far),
          kit.lathe("碟子", [(0, 0), (.06, 0), (.10, .014), (.10, .016), (.06, .003), (0, .003)],
                    kit.material("瓷", (.8, .8, .78), rough=.15), seg=40, loc=far)]
    return ob


def flowers(loc, scale, seed, colors):
    rng = np.random.default_rng(seed)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1, location=(0, 60, 0))
    ball = bpy.context.object
    ball.data.polygons.foreach_set("use_smooth", np.ones(len(ball.data.polygons), bool))
    v = np.empty(len(ball.data.vertices) * 3)
    ball.data.vertices.foreach_get("co", v)
    v = v.reshape(-1, 3)
    v *= (1 + .16 * people.noise3(v, 5, seed))[:, None]
    ball.data.vertices.foreach_set("co", v.ravel())
    for i in range(120):
        a, b = rng.uniform(0, 6.28), math.acos(rng.uniform(.05, 1))
        p = np.array([math.sin(b) * math.cos(a), math.sin(b) * math.sin(a), math.cos(b) * .8]) * rng.uniform(.75, 1)
        one = ball.copy()
        one.data = ball.data.copy()
        one.data.materials.append(colors[rng.integers(len(colors))])
        bpy.context.scene.collection.objects.link(one)
        one.location = np.array(loc) + p * scale
        one.scale = (scale * rng.uniform(.10, .17),) * 3


def champagne(loc, glass, wine, layers=6, size=1.18):
    """香槟塔：一层一层的碟形杯，只有上面几层倒了酒。"""
    r, h = .047 * size, .118 * size
    coupe = [(.030, 0), (.030, .0015), (.005, .005), (.0032, .016), (.0032, .070), (.010, .078), (.036, .096), (.0465, h),
             (.0455, h), (.035, .0975), (.009, .0795), (0, .079)]
    fill = [(0, .080), (.009, .0802), (.034, .098), (.0435, .1125), (0, .1125)]
    far = (0, 60, 0)
    coupe = [(a * size, b if b == h else b * size) for a, b in coupe]
    fill = [(a * size, b * size) for a, b in fill]
    g, w = kit.lathe("香槟杯", coupe, glass, seg=36, loc=far), kit.lathe("香槟", fill, wine, seg=30, loc=far)
    for k in range(layers):
        n = layers - k
        for i in range(n):
            for j in range(n):
                p = (loc[0] + (i - (n - 1) / 2) * r * 2.0, loc[1] + (j - (n - 1) / 2) * r * 2.0, loc[2] + k * h)
                kit.copy(g, p)
                if k >= 2 or (i + j + k) % 3 == 0:
                    kit.copy(w, p)


def chair(frame, cloth):
    """宴会椅的椅背，坐垫和腿基本看不见。"""
    rings = []
    for k in np.linspace(0, 1, 16):
        z = .47 + .47 * k
        w = .40 * (1 - .10 * k) * (1 if k < .72 else math.sqrt(max(1 - ((k - .72) / .30) ** 2, .02)))
        rings.append(kit.superellipse(w, .045, 3, 40, z, cy=-.03 - .05 * k))
    back = kit.loft("椅背", rings, cloth, loc=(0, 60, 0))
    path = []
    for k in np.linspace(0, 1, 13):
        path.append((-.205 + .018 * k, -.03 - .05 * k, .02 + .74 * k))
    for a in np.linspace(math.pi, 0, 15)[1:-1]:
        path.append((.187 * math.cos(a), -.083, .775 + .185 * math.sin(a)))
    path += [(-x, y, z) for x, y, z in path[12::-1]]
    rim = kit.tube("椅框", path, .0125, frame, seg=10, loc=(0, 60, 0))
    return back, rim


def hall():
    dark = kit.material("墙", (.045, .032, .026), rough=.8)
    kit.box("地面", (30, 40, .1), (0, 0, -.05), kit.bump(kit.material("地毯", (.10, .035, .03), rough=.95), 60, .4, .01))
    kit.box("后墙", (30, .2, 9), (0, 8.4, 4.5), dark)
    for x in (-9.5, 9.5):
        kit.box("侧墙", (.2, 30, 9), (x, 0, 4.5), kit.material("侧墙", (.16, .11, .075), rough=.7))
    kit.box("吊顶", (30, 40, .2), (0, 0, 6.35), kit.material("吊顶", (.10, .085, .07), rough=.9))

    # 舞台
    kit.box("舞台", (13.5, 4.6, .6), (0, 6.2, .3), kit.material("台板", (.035, .02, .014), rough=.22), bevel=.01)
    kit.box("台口", (13.5, .03, .56), (0, 3.88, .3), kit.bump(kit.material("围裙", (.16, .012, .014), rough=.8), 30, .5, .02,
                                                              stretch=(4, 1, .1)))
    kit.box("灯带", (13.5, .02, .025), (0, 3.86, .575), kit.material("灯带", (1, .7, .35), emission=(1, .62, .28), strength=9))

    velvet = kit.material("丝绒", (.27, .012, .016), rough=.75, sheen=.8)
    drape(3.9, 5.7, 15, .075, 3, velvet, (-5.45, 7.4, .6))
    drape(3.9, 5.7, 15, .075, 4, velvet, (5.45, 7.4, .6))
    drape(14.5, .85, 60, .06, 5, velvet, (0, 6.0, 5.42))

    # 投影幕
    path = str(pathlib.Path(bpy.app.tempdir) / "slide.png")
    slide(path)
    w, h, z = SCREEN_W / 2, SCREEN_H, SCREEN_Z
    kit.mesh("投影幕", [(-w, 0, z), (w, 0, z), (w, 0, z + h), (-w, 0, z + h)], [(0, 1, 2, 3)],
             kit.image_emission("投影", path, 1.55), smooth=False, uvs=[(0, 0), (1, 0), (1, 1), (0, 1)], loc=(0, SCREEN_Y, 0))
    black = kit.material("边框", (.01, .01, .01), rough=.6)
    for x in (-w - .05, w + .05):
        kit.box("边框", (.1, .06, h + .2), (x, SCREEN_Y, z + h / 2), black)
    for q in (z - .05, z + h + .05):
        kit.box("边框", (2 * w + .2, .06, .1), (0, SCREEN_Y, q), black)

    # 讲台、话筒、音箱、舞台灯
    wood = kit.material("讲台", (.16, .06, .025), rough=.35, coat=.4)
    kit.box("讲台", (.62, .45, 1.08), (-4.35, 5.0, 1.14), wood, bevel=.02)
    kit.box("讲台面", (.74, .56, .05), (-4.35, 4.98, 1.71), wood, bevel=.012, rot=(math.radians(-10), 0, 0))
    kit.tube("话筒杆", [(-4.3, 5.0, 1.72), (-4.3, 4.98, 1.9), (-4.3, 4.92, 2.03), (-4.3, 4.85, 2.08)], .007, black, seg=8)
    kit.lathe("话筒", [(0, 0), (.016, .008), (.018, .03), (.012, .06), (0, .065)], black, seg=16, loc=(-4.3, 4.85, 2.06),
              rot=(math.radians(60), 0, 0))
    for x in (-6.25, 6.25):
        kit.box("音箱", (.62, .6, 1.15), (x, 4.7, 1.2), black, bevel=.02)
        for q, r in ((1.02, .22), (1.52, .12)):
            kit.lathe("喇叭", [(0, 0), (r, .03), (r * 1.1, .03), (r * 1.1, 0)], kit.material("纸盆", (.035, .035, .038), rough=.5),
                      seg=40, loc=(x, 4.4, q), rot=(math.radians(90), 0, 0))
    steel = kit.material("桁架", (.35, .35, .36), rough=.35, metal=1)
    for q, y in ((5.32, 4.05), (5.32, 4.35), (5.58, 4.2)):
        kit.tube("桁架", [(-8, y, q), (0, y, q), (8, y, q)], .022, steel, seg=8)
    glow = kit.material("灯珠", (1, .8, .5), emission=(1, .74, .42), strength=26)
    for i, x in enumerate(np.linspace(-5.4, 5.4, 8)):
        can = kit.lathe("射灯", [(0, 0), (.085, .0), (.095, .02), (.095, .26), (.09, .26), (.085, .05), (0, .05)], black, seg=28,
                        loc=(x, 4.1, 5.24), rot=(math.radians(152), 0, math.radians(8 * (-1) ** i)))
        lens = kit.lathe("灯珠", [(0, .07), (.074, .07), (.074, .075), (0, .075)], glow, seg=24)
        lens.parent = can


def crowd(glass, wine):
    """三排圆桌，加上镜头跟前的一排人。位置和穿着写死，保证每次渲染都一样。"""
    rng = np.random.default_rng(256)
    white = kit.bump(kit.material("台布", (.72, .70, .66), rough=.9, sheen=.3), 200, .15, .002)
    frame = kit.material("椅框", (.55, .36, .12), rough=.3, metal=1)
    seat = kit.bump(kit.material("椅面", (.20, .015, .02), rough=.8, sheen=.6), 120, .2, .003)
    back, rim = chair(frame, seat)
    ware = tableware(glass, wine)
    petals = [kit.material("花", c, rough=.7) for c in ((.75, .7, .62), (.55, .05, .06), (.7, .28, .26), (.05, .10, .03))]
    cloth = tablecloth(.9, .75, 1, white)
    cloth.location = (0, 60, 0)

    suits = [(.018, .021, .032), (.03, .03, .033), (.012, .012, .014), (.05, .05, .056), (.022, .03, .055)]
    shirts = [(.62, .64, .68), (.38, .48, .62), (.70, .69, .66)]
    knits = [(.30, .25, .18), (.10, .13, .10), (.34, .09, .07), (.16, .16, .18)]
    dresses = [(.30, .02, .03), (.03, .03, .035), (.42, .36, .30), (.05, .07, .14)]
    seed = [100]

    def seated(x, y, turn=0, **kw):
        seed[0] += 1
        s = seed[0]
        sex = kw.pop("sex", "m" if rng.random() < .58 else "f")
        opt = dict(sex=sex, seed=s, yaw=float(rng.normal(0, 11)), pitch=float(rng.normal(2, 3)),
                   roll=float(rng.normal(0, 3)), size=float(rng.uniform(.95, 1.04)))
        if sex == "m":
            opt["wear"] = rng.choice(["suit", "suit", "shirt", "shirt", "knit"])
            opt["style"] = rng.choice(["short"] * 9 + ["bald"])
        else:
            opt["wear"] = rng.choice(["dress", "suit", "knit"])
            opt["style"] = rng.choice(["long", "long", "tail", "bun", "bob"])
        opt["color"] = {"suit": suits, "shirt": shirts, "knit": knits, "dress": dresses}[opt["wear"]][
            int(rng.integers({"suit": 5, "shirt": 3, "knit": 4, "dress": 4}[opt["wear"]]))]
        if rng.random() < .1:
            opt["hair_color"] = (.16, .15, .14)
        opt.update(kw)
        root, v = people.person(loc=(x, y, -.34), face=turn, **opt)
        kit.copy(back, (x, y - .16, 0), (0, 0, math.radians(turn)))
        kit.copy(rim, (x, y - .16, 0), (0, 0, math.radians(turn)))
        return root, v, opt

    def table(cx, cy, who, density, subdiv=1):
        kit.copy(cloth, (cx, cy, 0), (0, 0, rng.uniform(0, 6)))
        flowers((cx, cy, .80), .15, int(rng.integers(999)), petals)
        for a in rng.uniform(0, 6.28, 3):
            p = (cx + .33 * math.cos(a), cy + .33 * math.sin(a), .752)
            for o in ware[2:4]:
                kit.copy(o, p)
        for a in np.arange(0, 6.28, 6.28 / 9) + rng.uniform(0, .5):
            p = (cx + .56 * math.cos(a), cy + .56 * math.sin(a), .752)
            kit.copy(ware[0], p)
            kit.copy(ware[1], p)
            kit.copy(ware[4], (cx + .72 * math.cos(a + .22), cy + .72 * math.sin(a + .22), .752))
        for deg in who:
            # deg 是座位绕桌子的角度，270 正对镜头这一侧
            a = math.radians(deg)
            x, y = cx + 1.16 * math.cos(a), cy + 1.16 * math.sin(a)
            face = np.clip(((deg - 270) + 180) % 360 - 180, -75, 75) * .55
            seated(x, y, float(face), density=density, subdiv=subdiv)

    for cx in (-4.7, -1.55, 1.6, 4.75):
        table(cx, 1.6, (205, 238, 270, 302, 335), 1500, 0)
    for cx in (-3.35, 0.05, 3.5):
        table(cx, -2.1, (200, 236, 270, 304, 340), 2500)
    table(-1.95, -5.5, (200, 234, 268, 302, 338), 5000)

    # 镜头跟前：坐着的几位，两位举着手机拍大屏幕
    near = [
        (-2.05, -8.45, 6, dict(sex="m", wear="suit", color=suits[0], style="short", yaw=-14)),
        (-1.36, -8.75, 0, dict(sex="f", wear="dress", color=dresses[0], style="long", yaw=12)),
        (-.02, -8.75, -4, dict(sex="m", wear="shirt", color=shirts[2], style="short", yaw=8)),
        (.72, -8.6, -8, dict(sex="f", wear="knit", color=knits[0], style="tail", yaw=20)),
    ]
    black_hair = (.012, .009, .008)
    for x, y, turn, kw in near:
        seated(x, y, turn, density=14000, hair_color=black_hair, **kw)
    screen = str(pathlib.Path(bpy.app.tempdir) / "slide.png")
    lit = kit.image_emission("手机画面", screen, .9)
    shell = kit.material("手机壳", (.02, .02, .022), rough=.3)
    for x, y, turn, kw in ((-.62, -8.1, 0, dict(sex="m", wear="suit", color=suits[3], style="short", yaw=0, kind="phone")),
                           (-3.0, -7.0, 5, dict(sex="f", wear="suit", color=(.30, .27, .24), style="bob", yaw=3, kind="phone-r"))):
        root, v, opt = seated(x, y, turn, density=9000, hair_color=black_hair, **kw)
        hands = [people.hand_center(v, opt["sex"], s) for s in ((1, -1) if opt["kind"] == "phone" else (-1,))]
        c = np.mean(hands, 0)
        wide = opt["kind"] == "phone"
        w, h = (.158, .076) if wide else (.076, .158)
        c = c + (np.array([0, -.012, .012]) if wide else np.array([.022, -.018, .030]))
        body = kit.box("手机", (w, .008, h), c, shell, bevel=.006)
        body.parent = root
        s = kit.mesh("手机画面", [(-w * .47, 0, -h * .45), (w * .47, 0, -h * .45), (w * .47, 0, h * .45), (-w * .47, 0, h * .45)],
                     [(0, 1, 2, 3)], lit, smooth=False, uvs=[(1, 0), (0, 0), (0, 1), (1, 1)], loc=c + [0, .0046, 0])
        s.parent = root


def main():
    out = sys.argv[1]
    width, height, samples = (int(a) for a in (sys.argv[2:5] or (1480, 987, 64)))
    kit.reset(256)
    people.load(str(HUMANS))
    glass = kit.material("玻璃", (1, 1, 1), rough=.02, transmission=1, ior=1.45)
    red = kit.material("红酒", (.20, .008, .012), rough=.05, transmission=.6, ior=1.33)
    # 不算焦散，酒会偏暗，补一点自发光顶上
    gold = kit.material("香槟", (1, .66, .22), rough=.03, transmission=.7, ior=1.33, emission=(1, .55, .16), strength=.55)
    hall()
    crowd(glass, red)

    # 右边单独一桌放香槟塔，一盏射灯打在上面
    x, y = 1.72, -4.3
    kit.copy(bpy.data.objects["桌布"], (x, y, 0), scale=(.62, .62, 1.12))
    champagne((x, y, .841), glass, gold)

    # 主光来自投影幕，顶上几排暖色筒灯，再加一层很弱的漫射，免得台下印出来一片黑
    kit.world((.10, .078, .062), .6)
    kit.area((0, SCREEN_Y - .1, SCREEN_Z + SCREEN_H / 2), (0, -4, 1.0), SCREEN_W, 210, (.93, .96, 1), SCREEN_H)
    kit.area((0, -4, 6.1), (0, -4, 0), 12, 420, (1, .80, .60), 14)
    for x in (-6, -2, 2, 6):
        for y in (-9, -5, -1, 2.6):
            kit.spot((x, y, 6.1), (x, y, 0), 260, 80, (1, .72, .46), radius=.08)
    kit.spot((1.2, -7.6, 5.9), (1.72, -4.3, 1.15), 420, 15, (1, .84, .62))
    kit.spot((3.2, -2.2, 5.6), (1.72, -4.3, 1.15), 300, 16, (1, .80, .55))
    kit.area((2.5, -3.0, 1.9), (1.72, -4.3, 1.1), .9, 26, (1, .86, .66))
    kit.area((1.0, -5.6, 1.7), (1.72, -4.3, 1.1), .6, 9, (1, .92, .8))
    for x in (-5.2, 5.2):
        kit.spot((x, 3.2, 6.0), (x * 1.02, 7.2, 3.2), 620, 46, (1, .66, .42))
    kit.spot((-3.4, 2.0, 6.0), (-4.35, 5.0, 1.6), 260, 24, (1, .84, .62))

    kit.camera(EYE, (0.10, SCREEN_Y, 2.13), 60, fstop=2.6, focus=16.5)
    kit.render(out, width, height, samples, exposure=.55)
    laser(out, width, height)


if __name__ == "__main__":
    main()
