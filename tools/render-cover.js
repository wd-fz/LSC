// 把 tools/cover.html 截成 assets/cover.png（1200×630）。
// 先在仓库根目录起一个静态服务：python3 -m http.server 8000
// 然后：node tools/render-cover.js [http://localhost:8000/]
// 仓库里那张又用 Pillow 压成了 256 色（看不出区别，体积小三分之二）：
// python3 -c "from PIL import Image as I; I.open('assets/cover.png').convert('RGB').quantize(256, method=I.Quantize.MEDIANCUT).save('assets/cover.png', optimize=True)"
const path = require("path");
const { chromium } = require("playwright");

(async () => {
  const base = process.argv[2] || "http://localhost:8000/";
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 });
  await page.goto(new URL("tools/cover.html", base).href);
  await page.evaluate(() => document.fonts.ready);
  const out = path.join(__dirname, "..", "assets", "cover.png");
  await page.locator(".cover").screenshot({ path: out });
  await browser.close();
  console.log("wrote", out);
})();
