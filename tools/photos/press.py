"""把照片印到新闻纸上：分色、加网、网点扩大、套印不准。

输出的白底图在网页里用 mix-blend-mode: multiply 叠到纸上，白的地方就是没有墨。
用法：python tools/photos/press.py 照片.png assets/banquet 1560 [--pitch 网距] [--gray] …
"""
import argparse
import os

import numpy as np
from PIL import Image

# 新闻纸上四种油墨的透过率（线性 RGB）：比铜版纸上的灰、闷
INK = {
    "c": (.17, .50, .66),
    "m": (.66, .10, .27),
    "y": (.86, .70, .13),
    "k": (.034, .031, .029),
}
# 传统网角，四块版错开才不撞网
ANGLE = {"c": 15, "m": 75, "y": 0, "k": 45}


def to_linear(x):
    return np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)


def to_srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= .0031308, x * 12.92, 1.055 * x ** (1 / 2.4) - .055)


def blur(a, r):
    """高斯模糊，边界按周期处理。"""
    fy, fx = np.fft.fftfreq(a.shape[0])[:, None], np.fft.rfftfreq(a.shape[1])[None]
    return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * (np.pi * r) ** 2 * (fx * fx + fy * fy)), a.shape).astype(np.float32)


def screen(shape, pitch, degrees):
    """网屏的阈值，已经拉平成均匀分布：墨量 30% 的地方正好盖住 30% 的面积。"""
    a = np.radians(degrees)
    y, x = np.mgrid[0:shape[0], 0:shape[1]].astype(np.float32)
    u, v = (x * np.cos(a) + y * np.sin(a)) / pitch, (-x * np.sin(a) + y * np.cos(a)) / pitch
    s = (np.cos(2 * np.pi * u) + np.cos(2 * np.pi * v)) / 4 + .5
    g = np.linspace(0, 1, 512, endpoint=False)
    flat = np.sort(((np.cos(2 * np.pi * g)[:, None] + np.cos(2 * np.pi * g)[None]) / 4 + .5).ravel())
    return np.interp(s, flat, np.linspace(0, 1, flat.size)).astype(np.float32)


def separate(rgb, gray, gcr=.93):
    """RGB → CMYK，灰成分大多让给黑版，新闻纸都这么干。"""
    if gray:
        return {"k": 1 - (rgb @ np.array([.30, .59, .11], np.float32))}
    cmy = 1 - rgb
    under = cmy.min(2)
    k = gcr * np.clip((under - .06) / .88, 0, 1) ** 1.10
    rest = np.clip((cmy - k[..., None]) / np.maximum(1 - k[..., None], .05), 0, 1)
    return {"c": rest[..., 0], "m": rest[..., 1], "y": rest[..., 2], "k": k}


def press(img, width, pitch, gray=False, black=.10, white=1., gamma=.80, saturation=1.1, gcr=.93, sharpen=.9, slip=.45,
          over=3, seed=0, glow=0.):
    """返回 0 到 1 的 sRGB 数组。

    pitch 是网距（输出像素），slip 是套印偏差（占网距的比例），black 以下的暗部压成实黑，white 以上的亮部不留网点，
    gamma 小于 1 提亮中间调，gcr 越小颜色越靠彩墨、黑点越少。
    """
    rng = np.random.default_rng(seed)
    h = round(img.height * width / img.width)
    a = np.asarray(img.convert("RGB").resize((width, h), Image.LANCZOS), np.float32) / 255
    if glow:
        # 镜头眩光：亮处往外漫一点，投影幕看着才像在发光
        lin = to_linear(a)
        hot = np.clip(lin - .55, 0, None)
        a = to_srgb(lin + glow * np.stack([blur(hot[..., i], width * .018) for i in range(3)], 2)).astype(np.float32)
    grey = a.mean(2, keepdims=True)
    a = grey + (a - grey) * saturation
    a = np.clip((a - black) / (white - black), 0, 1) ** gamma
    soft = np.stack([blur(a[..., i], pitch * .42) for i in range(3)], 2)
    a = np.clip(a + sharpen * (a - soft), 0, 1)

    big = (h * over, width * over)
    out = np.ones((h, width, 3), np.float32)
    plates = separate(a, gray, gcr)
    shift = {"c": (1, -.6), "m": (-.8, .5), "y": (.4, 1), "k": (0, 0)}
    rough = blur(rng.normal(size=big).astype(np.float32), over * .8)
    rough /= rough.std()
    for name, tone in plates.items():
        # 网点扩大：中间调印出来会变深，先减掉一部分；暗部的小白点会被墨糊住，八成多就当实地
        tone = np.clip((tone - .30 * tone * (1 - tone)) / .86, 0, 1)
        fine = np.asarray(Image.fromarray(tone.astype(np.float32), "F").resize(big[::-1], Image.BICUBIC), np.float32)
        t = screen(big, pitch * over, ANGLE[name])
        dots = np.clip((fine - t + rough * .035) / (.42 / pitch / over * 3) + .5, 0, 1)
        dots = np.where(fine < .012, 0, dots)
        dx, dy = (round(s * slip * pitch * over * .5) for s in shift[name])
        dots = np.roll(dots, (dy, dx), (0, 1))
        cover = dots.reshape(h, over, width, over).mean((1, 3))
        body = 1 - .07 * np.clip(blur(rng.normal(size=(h, width)).astype(np.float32), 1.1) * 4, -1, 1)
        ink = np.array(INK[name], np.float32)
        out *= 1 - (cover * np.clip(body, 0, 1))[..., None] * (1 - ink)
    return to_srgb(out)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("src")
    p.add_argument("out", help="输出文件名的前半截，后面自动接 -宽度.avif 和 -宽度.webp")
    p.add_argument("width", type=int)
    p.add_argument("--pitch", type=float, default=4.8)
    p.add_argument("--gray", action="store_true")
    p.add_argument("--black", type=float, default=.10)
    p.add_argument("--white", type=float, default=1)
    p.add_argument("--gamma", type=float, default=.80)
    p.add_argument("--saturation", type=float, default=1.1)
    p.add_argument("--gcr", type=float, default=.93)
    p.add_argument("--glow", type=float, default=0)
    p.add_argument("--crop", type=lambda v: tuple(map(int, v.split(","))), help="左,上,右,下，先裁原图")
    p.add_argument("--avif", type=int, default=52, help="AVIF 质量")
    p.add_argument("--webp", type=int, default=68, help="WebP 质量")
    a = p.parse_args()
    img = Image.open(a.src)
    if img.mode.startswith("I"):
        img = Image.fromarray((np.asarray(img, np.float32) / 257).astype(np.uint8))
    if a.crop:
        img = img.crop(a.crop)
    big = press(img, a.width, a.pitch, a.gray, a.black, a.white, a.gamma, a.saturation, a.gcr, glow=a.glow)
    # 小图取大图的整 2 倍缩小，网点缩成一半还是网点；换别的比例会起龟纹
    h, w = (n // 2 for n in big.shape[:2])
    small = to_srgb(to_linear(big[:h * 2, :w * 2]).reshape(h, 2, w, 2, 3).mean((1, 3)))
    for x, kinds in ((big, ("avif",)), (small, ("avif", "webp"))):
        im = Image.fromarray((x * 255 + .5).astype(np.uint8))
        im = im.convert("L") if a.gray else im
        for kind in kinds:
            path = f"{a.out}-{im.width}.{kind}"
            im.save(path, quality=getattr(a, kind), **({"method": 6} if kind == "webp" else {"speed": 3}))
            print(path, im.size, f"{os.path.getsize(path) / 1024:.0f}KB")


if __name__ == "__main__":
    main()
