"""生成新闻纸、油墨针孔、桌面、洗过的纸条、杯底印。全部用噪声算出来，不需要素材。

用法：python tools/photos/textures.py 输出目录
"""
import pathlib
import sys

import numpy as np
from PIL import Image, ImageDraw


def noise(shape, scale, rng, stretch=(1, 1)):
    """周期噪声，四边能无缝拼接。scale 是斑块的大概尺寸（像素），stretch 沿 (y, x) 拉长。"""
    fy = np.fft.fftfreq(shape[0])[:, None] * scale * stretch[0]
    fx = np.fft.rfftfreq(shape[1])[None] * scale * stretch[1]
    n = np.fft.irfft2(np.fft.rfft2(rng.normal(size=shape)) * np.exp(-2 * np.pi ** 2 * (fx ** 2 + fy ** 2) * .16), shape)
    return n / n.std()


def save(path, a, quality=80, alpha=None):
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8))
    if alpha is not None:
        im.putalpha(Image.fromarray((np.clip(alpha, 0, 1) * 255 + .5).astype(np.uint8)))
    im.save(path, quality=quality, method=6)
    print(path.name, im.size, "%.1f KB" % (path.stat().st_size / 1024))


def newsprint(size=720):
    """新闻纸：只有明暗，没有底色，网页里用正片叠底盖到任意颜色的纸上。"""
    rng = np.random.default_rng(1)
    s = (size, size)
    v = .968 + .0085 * noise(s, 1.6, rng) + .0042 * noise(s, 9, rng) + .0026 * noise(s, 34, rng)
    # 纤维：四倍画布上画细弧线，绕回边缘保证能拼
    k = 2
    layer = Image.new("L", (size * k, size * k), 128)
    d = ImageDraw.Draw(layer)
    for _ in range(1500):
        x, y = rng.uniform(0, size * k, 2)
        a, bend = rng.uniform(0, 2 * np.pi), rng.normal(0, .05)
        tone = 128 + int(rng.choice([-1, -1, 1]) * rng.uniform(12, 46))
        pts = [(x, y)]
        for _ in range(int(rng.uniform(5, 15))):
            a += bend
            x, y = x + 5.5 * np.cos(a), y + 5.5 * np.sin(a)
            pts.append((x, y))
        for ox in (-size * k, 0, size * k):
            for oy in (-size * k, 0, size * k):
                d.line([(p + ox, q + oy) for p, q in pts], fill=tone, width=1 if rng.random() < .7 else 2)
    fiber = np.asarray(layer.resize(s, Image.BOX), float) / 128 - 1
    v = v + fiber * .16
    rgb = np.repeat(v[..., None], 3, 2)
    # 回收纸里没脱干净的旧墨点
    y, x = np.mgrid[0:size, 0:size]
    for _ in range(70):
        cx, cy, r = rng.uniform(0, size), rng.uniform(0, size), rng.uniform(.5, 1.15)
        dx, dy = (x - cx + size / 2) % size - size / 2, (y - cy + size / 2) % size - size / 2
        m = np.clip(r + .5 - np.hypot(dx, dy * rng.uniform(.6, 1.6)), 0, 1) * rng.uniform(.10, .34)
        rgb *= 1 - m[..., None] * np.array([.75, .85, 1.])
    return rgb


def desk(size=1024):
    """办公桌的木纹贴面，横纹，两张木皮拼起来。"""
    rng = np.random.default_rng(7)
    s = (size, size)
    y, x = np.mgrid[0:size, 0:size].astype(float)
    # 先按竖纹算，最后转 90 度
    warp = 34 * noise(s, 80, rng, (6, 1)) + 7 * noise(s, 22, rng, (9, 1))
    streak = noise(s, 1.8, rng, (60, 1))
    pore = noise(s, 1.2, rng, (20, 1))
    cloud = noise(s, 90, rng, (4, 1))
    light, dark = np.array([.430, .312, .216]), np.array([.262, .176, .116])
    leaf = size // 2
    out = np.zeros((size, size, 3))
    for i in range(2):
        sl = slice(i * leaf, (i + 1) * leaf)
        off = rng.integers(size)
        u = x[:, sl] - i * leaf
        c = leaf * (.34, .63)[i]
        ring = np.sin((np.abs(u - c) ** 1.08 + np.roll(warp, off, 0)[:, sl]) / (7.4, 6.2)[i])
        ring = .5 + .5 * np.sign(ring) * np.abs(ring) ** .7
        t = .50 + .13 * (ring - .5) + .055 * np.roll(streak, off, 0)[:, sl] + .055 * np.roll(cloud, off, 0)[:, sl] + (.02, -.02)[i]
        col = dark + (light - dark) * np.clip(t, 0, 1)[..., None]
        col *= 1 - .26 * np.clip(np.roll(pore, off, 0)[:, sl] - 1.6, 0, 1)[..., None]
        col *= 1 - .16 * np.exp(-((u - .5) / .9) ** 2)[..., None]
        out[:, sl] = col
    return (out + .005 * noise(s, 1.2, rng)[..., None]).transpose(1, 0, 2)


def crumple(h, w, creases, rng, folds=()):
    """揉过的纸：许多条折痕，每条两侧斜率不同，叠起来就是一块块小平面。返回明暗。"""
    y, x = np.mgrid[0:h, 0:w].astype(float)
    z = np.zeros((h, w))
    for _ in range(creases):
        a = rng.uniform(0, np.pi)
        px, py = rng.uniform(0, w), rng.uniform(0, h)
        d = (x - px) * np.cos(a) + (y - py) * np.sin(a)
        along = -(x - px) * np.sin(a) + (y - py) * np.cos(a)
        reach = rng.uniform(.12, .55) * w
        z += rng.normal(0, .11) * np.abs(d) * np.exp(-(along / reach) ** 2) * np.exp(-(d / (reach * .7)) ** 2)
    for axis, pos, amp in folds:
        d = (x if axis == "x" else y) - pos
        z += amp * np.sqrt(d * d + 2.2)
    gy, gx = np.gradient(z)
    return -(gx * .72 + gy * .69)


def slip(w=720, h=520):
    """思聪那张纸条：对折两次塞在铅笔盒里，后来跟裤子一起洗了。"""
    rng = np.random.default_rng(45)
    shade = crumple(h, w, 120, rng, (("x", w * .505, .10), ("y", h * .49, -.09)))
    y, x = np.mgrid[0:h, 0:w].astype(float)
    base = np.array([.945, .915, .835]) * np.ones((h, w, 3))
    # 水渍：边缘比中间深
    for cx, cy, r, k in ((.70, .66, 170, .055), (.18, .28, 120, .045), (.93, .12, 90, .05)):
        d = np.hypot(x - cx * w, (y - cy * h) * 1.15) + 17 * noise((h, w), 46, rng) + 4 * noise((h, w), 11, rng)
        edge = np.exp(-((d - r) / 5.5) ** 2) + .42 * (d < r)
        base *= 1 - (k * edge)[..., None] * np.array([.55, .85, 1.3])
    base *= (1 + .23 * np.clip(shade, -1.3, 1.1) + .010 * noise((h, w), 1.5, rng) + .012 * noise((h, w), 7, rng))[..., None]
    # 折线磨白起毛
    for d in (x - w * .505, y - h * .49):
        worn = np.exp(-(d / 1.8) ** 2) * np.clip(.5 + .5 * noise((h, w), 9, rng), 0, 1)
        base += (.10 * worn)[..., None]
    pad = 13
    inside = np.minimum(np.minimum(x - pad, w - pad - x), np.minimum(y - pad, h - pad - y))
    ragged = inside + 3.2 * noise((h, w), 26, rng) + 1.5 * noise((h, w), 5, rng) + .8 * noise((h, w), 2, rng)
    corner = np.hypot(x - w, y) - 34
    ragged = np.minimum(ragged, corner + 5 * noise((h, w), 14, rng))
    alpha = np.clip(ragged / 1.6 + .5, 0, 1)
    base += (.06 * np.clip(1 - ragged / 5, 0, 1))[..., None]
    return base, alpha


def ring(size=460):
    """那只量杯在报纸上压出来的一圈，灰绿色。"""
    rng = np.random.default_rng(256)
    y, x = np.mgrid[0:size, 0:size].astype(float)
    c = size / 2
    dx, dy = x - c, y - c
    ang = np.arctan2(dy, dx)
    d = np.hypot(dx, dy) + 1.6 * noise((size, size), 40, rng) + .7 * noise((size, size), 8, rng)
    r = size * .405
    wet = .5 + .5 * np.sin(ang * 1 + .6) * .9 + .22 * np.sin(ang * 3 + 1.9)
    wet = np.clip(wet, .05, 1)
    rim = np.exp(-((d - r) / 1.7) ** 2) * .85 + np.exp(-((d - r + 9) / 1.2) ** 2) * .45 + ((d < r) & (d > r - 9)) * .28
    rim += np.exp(-((d - r - 3) / 5) ** 2) * .12
    m = rim * wet * np.clip(1 + .30 * noise((size, size), 12, rng), .15, 1.6)
    for a, q, s in ((2.25, 1.09, 5.2), (2.42, 1.13, 2.6), (2.05, 1.14, 1.8), (4.0, 1.08, 2.2)):
        e = np.hypot(dx - q * r * np.cos(a), dy - q * r * np.sin(a)) + .5 * noise((size, size), 6, rng)
        m += np.exp(-((e - s) / .9) ** 2) * .6 + (e < s) * .30
    return np.array([.40, .43, .26]) * np.ones((size, size, 3)), np.clip(m, 0, 1) * .60


def pinholes(size=360):
    """大面积实地印不匀：透明底，零星露出纸色的小白点。盖在标题和色块上。"""
    rng = np.random.default_rng(3)
    s = (size, size)
    v = noise(s, 1.5, rng) + .55 * noise(s, 5, rng) + .35 * noise(s, 40, rng)
    a = np.clip((v - 2.95) / 1.2, 0, 1) * .75 + np.clip((noise(s, 2.2, rng) - .6) / 3, 0, 1) * .09
    return np.array([.915, .895, .84]) * np.ones((size, size, 3)), a


def main():
    out = pathlib.Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    save(out / "newsprint.webp", newsprint(), 90)
    save(out / "desk.webp", desk(), 72)
    save(out / "slip.webp", slip()[0], 80, slip()[1])
    save(out / "ring.webp", ring()[0], 70, ring()[1])
    rgb, a = pinholes()
    save(out / "pinholes.webp", rgb, 40, np.round(a * 12) / 12 * (a > .05))


if __name__ == "__main__":
    main()
