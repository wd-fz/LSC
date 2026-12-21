# 单向日报

[打开网站](https://deepshawn.github.io/LSC/)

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
| `assets/` | 图标和分享封面 |
| `tools/` | 裁剪字体、生成封面的脚本 |

## 改了文字之后

字体只含页面用到的字。改了 `index.html` 或 `app.js` 里的文字，要重新裁剪，否则新字会用系统字体顶替：

```sh
python3 -m http.server 8000 &
node tools/collect-glyphs.js http://localhost:8000/ > tools/glyphs.json
python3 tools/subset-fonts.py
```

需要 Node 版 Playwright，以及 `pip install fonttools brotli`。源字体第一次运行时下载到 `tools/.font-src/`，不进仓库。

分享封面（`assets/cover.png`）由 `node tools/render-cover.js` 生成，内容在 `tools/cover.html`。

## 发布

GitHub Pages 从 `gh-pages` 分支的根目录发布，无需构建。在 `main` 提交更新后，用 `git push origin main main:gh-pages` 同步源码和发布分支。
