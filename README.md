# 单向日报

[打开网站](https://wd-fz.github.io/LSC/)

一份只能正着读的报纸，四个版，讲李总用 SHA-256 把公司 200TB 数据“压缩”成 5MB、删掉源文件、再让工程师倒着算回来的事。第四版最后一栏是真事。

页面上能动手的地方：

- 第三版，在线哈希还原服务：先查表，查不到就在后台硬算，还可以“让 AI 悟”。自己出一道三四个字符的题，硬算真能算出来；头版那串，进度条一辈子停在 0.000…%。
- 第三版，AI 实录：替李总问了 AI 三轮，每轮都拿 SHA-256 核验一遍。
- 第四版，源码验收台：贴源码或选文件，算 SHA-256，和头版那串逐位对比。多敲一个空格试试。

所有哈希都在浏览器里算，不上传任何东西。AI 的回答是写好的剧本，没有接任何模型。

## 本地运行

```sh
python3 -m http.server 8000
```

然后打开 <http://localhost:8000/>。直接双击 `index.html` 也能看，但浏览器对 `file://` 有限制，字体和后台穷举可能用不了。

## 文件

| 路径 | 内容 |
| --- | --- |
| `index.html` | 正文 |
| `style.css` | 版式 |
| `app.js` | 交互：查表、硬算、AI 实录、验收台 |
| `sha256.js` | SHA-256 和穷举器，页面和 worker 共用 |
| `worker.js` | 后台穷举 |
| `fonts/` | 按页面用字裁剪的字体，许可见 [fonts/OFL.txt](fonts/OFL.txt) |
| `assets/` | 照片、纸纹、图标和分享封面 |
| `tools/` | 裁剪字体，生成照片、纸纹、透印和封面的脚本 |

## 改了文字之后

字体只含页面用到的字。改了 `index.html` 或 `app.js` 里的文字，要重新裁剪，否则新字会用系统字体顶替：

```sh
python3 -m http.server 8000 &
node tools/collect-glyphs.js http://localhost:8000/ > tools/glyphs.json
python3 tools/subset-fonts.py
```

需要 Node 版 Playwright，以及 `pip install fonttools brotli`。源字体第一次运行时下载到 `tools/.font-src/`，不进仓库。

分享封面（`assets/cover.png`）由 `node tools/render-cover.js` 生成，内容在 `tools/cover.html`。

版面改动大的话，透印也重做一遍：`node tools/render-through.js http://localhost:8000/`。桌面宽度下，01 版纸背隐约透出来的是 02 版的反字，03、04 版同理，图是从页面截的。

## 照片和纸

三张照片都是渲染的，没有拍任何人。会场里的观众只有背影，不对应真人。流程分两步：先用 Blender 渲染成照片，再按报纸的印法分色、加网、套印，输出白底的网点图，在网页里正片叠底到纸上。

```sh
pip install bpy numpy pillow

python tools/photos/banquet.py banquet.png
python tools/photos/press.py banquet.png assets/banquet 1560 --glow .25

python tools/photos/jug.py jug jug.png
python tools/photos/press.py jug.png assets/jug 1016 --gamma 1.0 --saturation 1.5 --white .86

python tools/photos/jug.py blender blender.png
python tools/photos/press.py blender.png assets/blender 480 --gray --pitch 4.6 --white .80 --gamma 1.0 --crop 146,96,396,560

python tools/photos/textures.py assets
```

`banquet.py` 还要两样素材：`tools/.font-src/` 里的 Courier Prime（跑一次 `subset-fonts.py` 就有），和 Blender Studio 的 [Human Base Meshes](https://download.blender.org/demo/asset-bundles/human-base-meshes/)（CC0），解压后把 `human_base_meshes_bundle.blend` 放进 `tools/.photo-src/`。两个目录都不进仓库。

网点图最好按原尺寸显示，放大会糊，缩放得不巧会出摩尔纹。所以大图正好是小图的两倍，桌面宽度下头版照片按 780 像素、量杯按 508 像素显示。改了头版照片的显示宽度，`index.html` 里的 `sizes` 要跟着改。

## 发布

GitHub Pages 从 `gh-pages` 分支的根目录发布，无需构建。在 `main` 提交更新后，用 `git push origin main main:gh-pages` 同步源码和发布分支。
