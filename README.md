# 思聪终极无损压缩算法

[打开网站](https://deepshawn.github.io/LSC/)

一部关于哈希、备份和一杯奶昔的虚构职场喜剧。点击首页纸条旁的「交给 AI」，可以看到故事的番外篇。

- 在「事故实录」中点击任一幕开始阅读。键盘左右方向键也能翻页，Esc 关闭。
- 在「压缩实验室」里试试公司存档、财务报表和李总的午饭。
- 页面底部有一道模拟面试题。

破壁机的演示和 AI 的回复都是预设剧情。网站完全静态，不需要上传文件、填写个人资料或连接模型服务。

## 本地运行

在仓库根目录运行 `python3 -m http.server 3000`，访问 <http://localhost:3000/>。

## 发布

GitHub Pages 从 `gh-pages` 分支的根目录发布，无需构建。在 `main` 提交更新后，用 `git push origin main main:gh-pages` 同步源码和发布分支。

`index.html` 包含正文，`style.css` 控制排版，`app.js` 负责交互，插画保存在 `assets/`。

标题字体使用 [Noto Sans SC](https://github.com/google/fonts/tree/main/ofl/notosanssc) 的子集，遵循 [SIL Open Font License 1.1](fonts/OFL.txt)。
