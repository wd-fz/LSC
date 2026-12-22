#!/usr/bin/env python3
"""按页面实际用字裁剪字体，输出到 fonts/。

改了页面文字之后要重跑，否则新字会用系统字体顶替：
  python3 -m http.server 8000 &
  node tools/collect-glyphs.js http://localhost:8000/ > tools/glyphs.json
  python3 tools/subset-fonts.py

需要 fonttools 和 brotli（pip install fonttools brotli）。
源字体第一次运行时自动下载到 tools/.font-src/（不进仓库）。
"""
import json
import pathlib
import re
import subprocess
import sys
import urllib.request

from fontTools.ttLib import TTFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "tools" / ".font-src"
OUT = ROOT / "fonts"

SOURCES = {
    "NotoSerifSC-Regular.otf": "https://raw.githubusercontent.com/notofonts/noto-cjk/main/Serif/SubsetOTF/SC/NotoSerifSC-Regular.otf",
    "NotoSerifSC-Black.otf": "https://raw.githubusercontent.com/notofonts/noto-cjk/main/Serif/SubsetOTF/SC/NotoSerifSC-Black.otf",
    "NotoSansSC-Black.otf": "https://raw.githubusercontent.com/notofonts/noto-cjk/main/Sans/SubsetOTF/SC/NotoSansSC-Black.otf",
    "LXGWWenKaiGB-Regular.ttf": "https://raw.githubusercontent.com/lxgw/LxgwWenkaiGB/main/fonts/TTF/LXGWWenKaiGB-Regular.ttf",
    "MaShanZheng-Regular.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/mashanzheng/MaShanZheng-Regular.ttf",
    "LongCang-Regular.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/longcang/LongCang-Regular.ttf",
    "CourierPrime-Regular.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/courierprime/CourierPrime-Regular.ttf",
    "CourierPrime-Bold.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/courierprime/CourierPrime-Bold.ttf",
}

ASCII = "".join(chr(c) for c in range(0x20, 0x7F))
EXTRA = "，。、：；！？“”‘’（）《》【】—…·×≈≠−→←↑↓▲％　"


def fetch():
    SRC.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        path = SRC / name
        if not path.exists():
            print("下载", name, file=sys.stderr)
            urllib.request.urlretrieve(url, path)


def js_chars(*marks):
    """app.js 里字符串字面量用到的字（动态生成的文字）。给了 marks 就只看含这些记号的行。"""
    text = (ROOT / "app.js").read_text(encoding="utf-8")
    if marks:
        text = "\n".join(line for line in text.splitlines() if any(m in line for m in marks))
    strings = re.findall(r'"((?:[^"\\\n]|\\.)*)"|\'((?:[^\'\\\n]|\\.)*)\'', text)
    return "".join(a or b for a, b in strings)


def rename(out, family, style="Regular"):
    """子集算改版字体。按 OFL，改版不能再用原字体的保留名（比如 LXGW），统一改成 DX 系列。
    版权（name 0）和许可证（13、14）原样保留。"""
    path = OUT / out
    font = TTFont(path)
    table = font["name"]
    full = family if style == "Regular" else family + " " + style
    ps = family.replace(" ", "") + "-" + style.replace(" ", "")
    for name_id, value in ((1, family), (2, style), (3, ps + ";subset"), (4, full), (6, ps)):
        table.removeNames(nameID=name_id)
        table.setName(value, name_id, 3, 1, 0x409)
        table.setName(value, name_id, 1, 0, 0)
    for name_id in (16, 17):
        table.removeNames(nameID=name_id)
    font.flavor = "woff2"
    font.save(path)


def subset(src, out, chars, family, style="Regular", extra_args=()):
    chars = "".join(sorted(set(c for c in chars if c >= " ")))
    unicodes = ",".join("U+%04X" % ord(c) for c in chars)
    cmd = [
        sys.executable, "-m", "fontTools.subset", str(SRC / src),
        "--unicodes=" + unicodes,
        "--flavor=woff2",
        "--output-file=" + str(OUT / out),
        "--layout-features=kern,liga,locl,fwid,hwid,pwid,halt,vhal",
        "--no-hinting",
        "--desubroutinize",
        "--name-IDs=0,1,2,3,4,5,6,13,14",
        "--name-legacy",
        *extra_args,
    ]
    subprocess.run(cmd, check=True)
    rename(out, family, style)
    print("%-16s %5d 字  %7.1f KB" % (out, len(chars), (OUT / out).stat().st_size / 1024), file=sys.stderr)


def main():
    fetch()
    glyphs = json.loads((ROOT / "tools" / "glyphs.json").read_text(encoding="utf-8"))
    dynamic = js_chars()
    g = lambda k: glyphs.get(k, "")
    OUT.mkdir(exist_ok=True)
    subset("NotoSerifSC-Regular.otf", "song-400.woff2", g("song-400") + g("song-900") + dynamic + ASCII + EXTRA, "DX Song")
    subset("NotoSerifSC-Black.otf", "song-900.woff2", g("song-900") + dynamic + ASCII + EXTRA, "DX Song Black")
    subset("NotoSansSC-Black.otf", "hei.woff2", g("DX Hei") + js_chars("out-head", '"dt"') + ASCII + EXTRA, "DX Hei")
    subset("LXGWWenKaiGB-Regular.ttf", "kai.woff2", g("DX Kai") + dynamic + ASCII + EXTRA, "DX Kai")
    subset("MaShanZheng-Regular.ttf", "brush.woff2", g("DX Brush"), "DX Brush")
    subset("LongCang-Regular.ttf", "hand.woff2", g("DX Hand") + "0123456789abcdef", "DX Hand")
    subset("CourierPrime-Regular.ttf", "mono-400.woff2", ASCII + "…×—", "DX Mono")
    subset("CourierPrime-Bold.ttf", "mono-700.woff2", ASCII + "…×—", "DX Mono", "Bold")


if __name__ == "__main__":
    main()
