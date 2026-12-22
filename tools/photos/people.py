"""会场里的观众：只做背影，穿戴整齐，看不清也认不出是谁。

身体用 Blender Studio 的 Human Base Meshes（CC0），在 numpy 里摆姿势，
再从身体表面放样出西装、衬衫、领子和头发。模型朝 -Y，最后整体转向舞台（+Y）。
"""
import math

import bpy
import numpy as np

import kit

HEAD = [2, 3, 4, 5, 7, 8, 17, 22]
HANDS = [9, 10, *range(64, 104)]
CLOTH = [1, 11, 12, 18, 19, 20, 21]

_cache = {}


def load(blend):
    """从素材包读出男女两具基础网格（只读网格，不执行里面的任何脚本）。"""
    names = {"m": "GEO-body_male_realistic", "f": "GEO-body_female_realistic"}
    with bpy.data.libraries.load(blend, link=False) as (_, dst):
        dst.objects = list(names.values())
    for key, ob in zip(names, dst.objects):
        me = ob.data
        v = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", v)
        size = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("loop_total", size)
        idx = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", idx)
        part = np.empty(len(me.polygons), np.int32)
        me.attributes[".sculpt_face_set"].data.foreach_get("value", part)
        faces = np.split(idx, np.cumsum(size)[:-1])
        _cache[key] = (v.reshape(-1, 3).astype(float), faces, part)
        bpy.data.objects.remove(ob)


def smoothstep(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def turn(v, weight, pivot, axis, degrees):
    """绕轴转。每个点按权重转一部分角度，关节处不会塌。"""
    axis = np.asarray(axis, float) / np.linalg.norm(axis)
    p = v - pivot
    a = (np.radians(degrees) * weight)[:, None]
    dot = (p @ axis)[:, None]
    return pivot + p * np.cos(a) + np.cross(axis, p) * np.sin(a) + axis * dot * (1 - np.cos(a))


def members(faces, part, ids, n):
    mask = np.zeros(n, bool)
    for f, p in zip(faces, part):
        if p in ids:
            mask[f] = True
    return mask


def sub(v, faces, part, ids):
    keep = [f for f, p in zip(faces, part) if p in ids]
    used = np.unique(np.concatenate(keep))
    back = np.full(len(v), -1)
    back[used] = np.arange(len(used))
    return v[used], [back[f] for f in keep], used


def edges_of(faces):
    e = np.concatenate([np.stack([f, np.roll(f, -1)], 1) for f in faces])
    e.sort(1)
    e, count = np.unique(e, axis=0, return_counts=True)
    return e, count


def relax(v, faces, times, factor=.5):
    """拉普拉斯平滑：抹掉肌肉，留下布料的大形。"""
    e, count = edges_of(faces)
    fixed = np.zeros(len(v), bool)
    fixed[e[count == 1].ravel()] = True
    deg = np.bincount(e.ravel(), minlength=len(v))[:, None]
    for _ in range(times):
        acc = np.zeros_like(v)
        np.add.at(acc, e[:, 0], v[e[:, 1]])
        np.add.at(acc, e[:, 1], v[e[:, 0]])
        new = v + factor * (acc / np.maximum(deg, 1) - v)
        new[fixed] = v[fixed]
        v = new
    return v


def normals(v, faces):
    n = np.zeros_like(v)
    for f in faces:
        q = v[f]
        k = np.cross(q[2 % len(f)] - q[0], q[-1] - q[1 % len(f)])
        n[f] += k
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def noise3(p, scale, seed):
    """几层正弦叠出来的低频起伏，当布料的大褶用。"""
    rng = np.random.default_rng(seed)
    out = np.zeros(len(p))
    for octave in range(3):
        for _ in range(4):
            k = rng.normal(size=3) * scale * (1.8 ** octave)
            out += np.sin(p @ k + rng.uniform(0, 6.28)) / (1.8 ** octave)
    return out / 6


def pose(kind, sex):
    """返回摆好姿势的顶点，以及头的朝向会用到的枢轴。"""
    v, faces, part = _cache[sex]
    v = v.copy()
    n = len(v)
    dz = 0 if sex == "m" else -.03
    dx = 0 if sex == "m" else -.022
    for side, arm in ((1, [21, 12, 9, *range(64, 84)]), (-1, [20, 11, 10, *range(84, 104)])):
        mask = members(faces, part, arm, n)
        sh = np.array([side * (.158 + dx), .01, 1.345 + dz])
        el = np.array([side * (.285 + dx * 2), .012, 1.085 + dz])
        along = (v - sh) @ ((el - sh) / np.linalg.norm(el - sh))
        w_sh = smoothstep(along, -.05, .07) * mask
        low = (v - el) @ np.array([side * .32, -.2, -.92])
        w_el = smoothstep(low, -.035, .04) * mask
        if kind == "phone" or (kind == "phone-r" and side < 0):
            # 双手（或一只手）把手机举到头顶上方拍屏幕，小臂往中间收
            flex, lift, spread, inward = (58, 112, 36, 13) if kind == "phone" else (66, 106, 27, 8)
            v = turn(v, w_el, el, (1, 0, 0), -flex)
            v = turn(v, w_sh, sh, (0, 1, 0), side * spread)
            v = turn(v, w_sh, sh, (1, 0, 0), -lift)
            one = np.ones(1)
            el2 = turn(turn(el[None], one, sh, (0, 1, 0), side * spread), one, sh, (1, 0, 0), -lift)[0]
            v = turn(v, w_el, el2, (0, 1, 0), -side * inward)
            # 手指往中间弯，像是捏着手机两头
            tips = [i for i in arm if i >= 64]
            thumb = tips[-4:] if side > 0 else tips[:4]
            finger = members(faces, part, [i for i in tips if i not in thumb], n)
            knuckle = v[finger].min(0) * [0, 0, 1] + v[finger].mean(0) * [1, 1, 0]
            bend = smoothstep(v[:, 2], knuckle[2], knuckle[2] + .05) * finger
            v = turn(v, bend, knuckle, (0, 1, 0), -side * 48)
        else:
            v = turn(v, w_el, el, (1, 0, 0), -78)
            v = turn(v, w_el, el, (0, 0, 1), side * -28)
            v = turn(v, w_sh, sh, (0, 1, 0), side * 9)
            v = turn(v, w_sh, sh, (1, 0, 0), -14)
    return v, faces, part


def neckline(v, faces, count=48):
    """衣服领口的边界环，从正后方开始按角度重采样。"""
    e, times = edges_of(faces)
    rim = e[times == 1]
    # 边界不止领口一处（还有袖口、下摆、零散面），按连通分量挑出身体正中位置最高的那一环
    label = np.arange(len(v))
    for _ in range(200):
        low = np.minimum(label[rim[:, 0]], label[rim[:, 1]])
        np.minimum.at(label, rim[:, 0], low)
        np.minimum.at(label, rim[:, 1], low)
    ids, size = np.unique(label[rim[:, 0]], return_counts=True)
    rings = [np.flatnonzero(label == i) for i, s in zip(ids, size) if s >= 16]
    p = v[max((r for r in rings if abs(v[r, 0].mean()) < .05), key=lambda r: v[r, 2].mean())]
    center = np.array([0, (p[:, 1].min() + p[:, 1].max()) / 2])
    ang = np.arctan2(p[:, 0], p[:, 1] - center[1])
    order = np.argsort(ang)
    ang, p = ang[order], p[order]
    a = np.linspace(-math.pi, math.pi, count, endpoint=False)
    loop = np.stack([np.interp(a, ang, p[:, i], period=2 * math.pi) for i in range(3)], 1)
    out = np.stack([np.sin(a), np.cos(a), np.zeros(count)], 1)
    return loop, out, a


def collar(line, profile):
    """沿领口放样一圈领子。profile 是 [(往外多少, 往上多少), …]，越往前领子越矮。"""
    loop, out, a = line
    fade = (.45 + .55 * (1 + np.cos(a)) / 2)[:, None]
    up = np.array([0, 0, 1.])
    return [loop + out * o + up * u * fade for o, u in profile]


def sample(v, faces, count, rng):
    tri = np.concatenate([[(f[0], f[i], f[i + 1]) for i in range(1, len(f) - 1)] for f in faces])
    a, b, c = v[tri[:, 0]], v[tri[:, 1]], v[tri[:, 2]]
    k = np.cross(b - a, c - a)
    area = np.linalg.norm(k, axis=1)
    pick = rng.choice(len(tri), count, p=area / area.sum())
    r1, r2 = np.sqrt(rng.random(count)), rng.random(count)
    p = (1 - r1)[:, None] * a[pick] + (r1 * (1 - r2))[:, None] * b[pick] + (r1 * r2)[:, None] * c[pick]
    return p, k[pick] / area[pick][:, None]


def hairline(p, sex):
    """头皮范围：发际线随前后位置变化，鬓角绕开耳朵。"""
    dz = 0 if sex == "m" else -.045
    line = np.interp(p[:, 1], [-.135, -.105, -.075, -.055, -.02, .0, .025],
                     [1.650, 1.628, 1.565, 1.588, 1.582, 1.515, 1.468])
    return p[:, 2] - dz > line


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-9)


def hair(head_v, head_f, sex, style, density, rng, back_y):
    """返回发丝 (根数, 点数, 3)。style: short / long / bob / tail / bun。"""
    dz = 0 if sex == "m" else -.045
    root, nor = sample(head_v, head_f, int(density * 2.6), rng)
    keep = hairline(root, sex)
    root, nor = root[keep], nor[keep]
    c = np.array([0, -.045, 1.585 + dz])
    r = np.array([.079, .101, .104])
    crown = np.array([.012, .03, 1.672 + dz])
    away = root - crown
    flow = unit(away - (away * nor).sum(1, keepdims=True) * nor)
    n = len(root)
    top = smoothstep(root[:, 2] - dz, 1.60, 1.665)

    if style == "short":
        k = 7
        length = np.interp(root[:, 2] - dz, [1.47, 1.52, 1.60, 1.67], [.010, .018, .030, .055])
        length *= rng.uniform(.75, 1.2, n)
        d = unit(flow * .9 + nor * (.35 + .55 * top)[:, None] + rng.normal(0, .16, (n, 3)))
        pts = [root]
        for i in range(k - 1):
            p = pts[-1] + d * (length / (k - 1))[:, None]
            f = np.linalg.norm((p - c) / r, axis=1)
            p = np.where((f < 1.02)[:, None], c + (p - c) / f[:, None] * 1.02, p)
            pts.append(p)
            d = unit(d + flow * .28 + np.array([0, 0, -.10]))
        return np.stack(pts, 1)

    if style in ("tail", "bun"):
        # 先贴着头皮梳到脑后扎起来，再垂下马尾或盘成髻
        tie = np.array([0, .066, 1.575 + dz])
        k = 9
        t = np.linspace(0, 1, k)[None, :, None]
        u0, u1 = unit((root - c) / r), unit(((tie - c) / r)[None])
        ang = np.arccos(np.clip((u0 * u1).sum(1), -1, 1))[:, None, None]
        s = np.maximum(np.sin(ang), 1e-3)
        u = np.sin((1 - t) * ang) / s * u0[:, None] + np.sin(t * ang) / s * u1[:, None]
        cap = c + u * r * (1.045 + .02 * np.sin(t * math.pi)) + rng.normal(0, .0012, (n, k, 3))
        cap[:, 0] = root
        m = n // 3
        if style == "bun":
            th = rng.uniform(0, 2 * math.pi, (m, 1)) + np.linspace(0, 2.6, k)[None]
            rad = .027 * np.sqrt(rng.random((m, 1)))
            ph = rng.uniform(0, 2 * math.pi, (m, 1))
            wide = .024 + rad * .55 * np.cos(ph)
            ball = np.stack([wide * np.cos(th), np.broadcast_to(.018 + rad * .8 * np.sin(ph), th.shape),
                             wide * np.sin(th)], 2)
            return np.concatenate([cap, tie + np.array([0, .012, 0]) + ball])
        spread = rng.normal(0, 1, (m, 2)) * [.012, .010]
        s1 = np.linspace(0, 1, k)[None]
        x = spread[:, :1] * (.5 + 1.3 * s1) + .006 * np.sin(s1 * 5 + spread[:, :1] * 90)
        y = .02 + .035 * np.sin(s1 * math.pi * .62) + spread[:, 1:] * (.5 + 1.2 * s1)
        z = .012 - .23 * s1 ** 1.25 * rng.uniform(.86, 1.04, (m, 1))
        return np.concatenate([cap, tie + np.stack([x, y, z], 2)])

    # 长发、齐肩短发：贴着头往下垂，落在后背外面
    total = .36 if style == "long" else .215
    k = 14
    part = np.sign(root[:, 0] + .018)
    side = np.stack([part, np.zeros(n), np.zeros(n)], 1)
    drop = np.array([0, .12, -1.])
    d = unit(nor * .8 + side * (top * .9)[:, None] + drop * .35 + rng.normal(0, .06, (n, 3)))
    base = root[:, 2] - dz - 1.47
    length = np.clip(total - .16 + base, .12, None) * rng.uniform(.93, 1.04, n)
    pts = [root]
    for i in range(k - 1):
        p = pts[-1] + d * (length / (k - 1))[:, None]
        f = np.linalg.norm((p - c) / (r * [1.10, 1.08, 1.06]), axis=1)
        p = np.where(((f < 1) & (p[:, 2] > c[2] - .07))[:, None], c + (p - c) / np.maximum(f, .3)[:, None], p)
        neck = np.hypot(p[:, 0] / .068, (p[:, 1] + .02) / .066)
        low = p[:, 2] < c[2] - .05
        push = low & (neck < 1)
        p[push, :2] = np.array([0, -.02]) + (p[push, :2] - [0, -.02]) / neck[push][:, None]
        limit = np.interp(p[:, 2], back_y[0], back_y[1]) + .006 + rng.random(n) * .012
        rear = (p[:, 2] < 1.44 + dz) & (p[:, 1] > -.03)
        p[:, 1] = np.where(rear, np.maximum(p[:, 1], limit), p[:, 1])
        pts.append(p)
        d = unit(d * .55 + drop * .6 + rng.normal(0, .035, (n, 3)))
    return np.stack(pts, 1)


SKIN = (.50, .30, .20)
_mats = {}


def mat(key, make):
    if key not in _mats:
        _mats[key] = make()
    return _mats[key]


def cloth(color, rough=.85):
    return mat(("cloth", color), lambda: kit.bump(kit.material("布", color, rough=rough, sheen=.25), scale=9,
                                                 strength=.55, distance=.02, detail=3, stretch=(1, 1, .45)))


def person(sex="m", kind="sit", wear="suit", color=(.02, .022, .03), shirt=(.75, .75, .73), style="short",
           hair_color=(.012, .009, .008), yaw=0, pitch=0, roll=0, density=6000, seed=0, loc=(0, 0, 0), face=0,
           size=1., subdiv=1):
    """生成一个人，返回空物体。face 是身体相对正对舞台的偏角。"""
    rng = np.random.default_rng(seed)
    v, faces, part = pose(kind, sex)
    dz = 0 if sex == "m" else -.03
    root = bpy.data.objects.new("人", None)
    bpy.context.scene.collection.objects.link(root)
    out = []

    # 衣服
    cv, cf, _ = sub(v, faces, part, CLOTH)
    torso = members(cf, [p for p in part if p in CLOTH], [1, 18, 19], len(cv))
    loose = {"suit": .017, "shirt": .010, "knit": .012, "dress": .005}[wear]
    cv = relax(cv, cf, {"suit": 26, "shirt": 10, "knit": 14, "dress": 6}[wear])
    cv = cv + normals(cv, cf) * loose
    if wear != "dress":
        # 上衣从胸口往下是直的，不跟着腰收
        z = cv[:, 2]
        for ax, keep in ((0, .97), (1, .94)):
            ref = np.abs(cv[torso & (abs(z - (1.22 + dz)) < .02), ax]).max()
            bins = np.linspace(.78, 1.22 + dz, 23)
            ext = np.array([np.abs(cv[torso & (abs(z - b) < .02), ax]).max() for b in bins])
            grow = np.maximum(1, keep * ref / ext)
            s = np.where(torso & (z < 1.22 + dz), np.interp(z, bins, grow), 1)
            cv[:, ax] *= s
    if wear == "suit":
        pad = np.exp(-((np.abs(cv[:, 0]) - .160) / .045) ** 2) * smoothstep(cv[:, 2], 1.30 + dz, 1.37 + dz)
        if kind == "sit":
            cv[:, 2] += pad * .024
            cv[:, 0] += np.sign(cv[:, 0]) * pad * .014
    cv += normals(cv, cf) * (noise3(cv * [1, 1, .6], 17, seed + 7) * .0045)[:, None]
    jacket = cloth(color)
    out.append(kit.mesh("上衣", cv, cf, jacket, subdiv=subdiv))

    hv, hf, _ = sub(v, faces, part, HEAD)
    line = neckline(cv, cf)
    white = mat(("shirt", shirt), lambda: kit.material("衬衫", shirt, rough=.8))
    fold = [(-.004, -.012), (-.007, .020), (-.002, .029), (.007, .022), (.018, -.004), (.029, -.030), (.024, -.036)]
    collars = {
        "suit": [([(-.008, -.012), (-.013, .030), (-.009, .039), (-.005, .030), (-.004, -.012)], white), (fold, jacket)],
        "shirt": [([(-.005, -.012), (-.010, .024), (-.005, .033), (.004, .026), (.014, -.006), (.011, -.012)], jacket)],
        "knit": [([(-.006, -.010), (-.008, .010), (-.002, .014), (.006, .006), (.010, -.010)], jacket)],
        "dress": [],
    }[wear]
    for profile, m in collars:
        out.append(kit.loft("领子", collar(line, profile), m, caps=(False, False), subdiv=1))

    # 头和手
    back_z = np.linspace(.9, 1.46, 29)
    mid = np.abs(cv[:, 0]) < .13
    back_y = np.array([cv[mid & (abs(cv[:, 2] - z) < .03), 1].max(initial=.02) for z in back_z])
    skin = mat("skin", lambda: kit.material("皮肤", SKIN, rough=.55, sss=.15, sss_radius=(1, .35, .2), sss_scale=.008))
    dark = mat(("scalp", hair_color), lambda: kit.material("发根", tuple(c * 1.2 for c in hair_color), rough=.7))

    def nod(p):
        w = smoothstep(p[:, 2], 1.385 + dz, 1.505 + dz)
        pivot = np.array([0, -.012, 1.43 + dz])
        p = turn(p, w, pivot, (0, 0, 1), yaw)
        p = turn(p, w, pivot, (1, 0, 0), pitch)
        return turn(p, w, pivot, (0, 1, 0), roll)

    if style != "bald":
        pts = hair(hv, hf, sex, style, density, rng, (back_z, back_y))
        flat = pts.reshape(-1, 3)
        # 长发垂到肩下的部分跟着头转得少一些，nod 的权重已经处理
        pts = nod(flat).reshape(pts.shape)
        thick = .00020 * math.sqrt(16000 / max(density, 1))
        fiber = mat(("hair", hair_color), lambda: hair_material(hair_color))
        out.append(kit.strands("头发", pts, thick, thick * .45, fiber))
    centers = np.array([hv[f].mean(0) for f in hf])
    covered = hairline(centers + [0, 0, -.022], sex) if style != "bald" else np.zeros(len(hf), bool)
    ob = kit.mesh("头", nod(hv), hf, skin, subdiv=subdiv)
    ob.data.materials.append(dark)
    ob.data.polygons.foreach_set("material_index", covered.astype(np.int32))
    out.append(ob)
    if kind != "sit":
        gv, gf, _ = sub(v, faces, part, HANDS)
        out.append(kit.mesh("手", gv, gf, skin, subdiv=1))

    for ob in out:
        ob.parent = root
    root.location = loc
    root.rotation_euler = (0, 0, math.pi + math.radians(face))
    root.scale = (size,) * 3
    return root, v


def hair_material(color):
    m = bpy.data.materials.new("头发")
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    h, out = t.nodes.new("ShaderNodeBsdfHairPrincipled"), t.nodes.new("ShaderNodeOutputMaterial")
    h.parametrization = "COLOR"
    h.inputs["Color"].default_value = (*color, 1)
    h.inputs["Roughness"].default_value = .32
    h.inputs["Radial Roughness"].default_value = .4
    t.links.new(h.outputs[0], out.inputs["Surface"])
    return m


def hand_center(v, sex, side):
    """举起来那只手的位置，好把手机放进去。side: 1 或 -1。"""
    _, faces, part = _cache[sex]
    ids = range(64, 84) if side > 0 else range(84, 104)
    m = members(faces, part, list(ids), len(v))
    return v[m].mean(0)
