// 透印：新闻纸薄，背面那一版会隐约透过来。01、02 是一张纸的两面，03、04 是另一张。
// 把对版截图镜像、虚化、压淡，存成 assets/through-1..4.webp，只在桌面宽度用。
// 版面大改之后重跑：先起静态服务器，再运行
//   node tools/render-through.js http://localhost:8000/
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const BACK = { 1: 2, 2: 1, 3: 4, 4: 3 };
const WIDTH = 600;      // 只要一半分辨率，隔着纸看本来就是糊的
const STRENGTH = 0.056; // 墨最实的地方也只透过来这么多

(async () => {
  const url = process.argv[2] || "http://localhost:8000/";
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  await page.goto(url);
  await page.addStyleTag({ content: "html,.page{background:#fff !important;box-shadow:none !important}.page::before,.page::after,.feature::after{display:none !important}" });
  await page.evaluate(async () => {
    for (const i of document.images) i.loading = "eager";
    await document.fonts.ready;
    await Promise.all([...document.images].map((i) => i.decode().catch(() => {})));
  });
  const shots = {};
  for (const n of [1, 2, 3, 4]) shots[n] = (await page.locator("#p" + n).screenshot()).toString("base64");
  const lab = await browser.newPage();
  for (const n of [1, 2, 3, 4]) {
    const data = await lab.evaluate(async ({ src, w, k }) => {
      const img = new Image();
      img.src = "data:image/png;base64," + src;
      await img.decode();
      const c = document.createElement("canvas");
      c.width = w;
      c.height = Math.round((img.height * w) / img.width);
      const g = c.getContext("2d");
      g.filter = "grayscale(1) blur(.6px)";
      g.translate(w, 0);
      g.scale(-1, 1);
      g.drawImage(img, 0, 0, c.width, c.height);
      const d = g.getImageData(0, 0, c.width, c.height);
      for (let i = 0; i < d.data.length; i += 4) {
        const ink = (255 - d.data[i]) * k;
        d.data[i] = d.data[i + 1] = d.data[i + 2] = 255 - ink;
      }
      g.putImageData(d, 0, 0);
      return c.toDataURL("image/webp", 0.93).split(",")[1];
    }, { src: shots[BACK[n]], w: WIDTH, k: STRENGTH });
    const out = path.join(__dirname, "..", "assets", `through-${n}.webp`);
    fs.writeFileSync(out, Buffer.from(data, "base64"));
    console.log(path.basename(out), (fs.statSync(out).size / 1024).toFixed(1) + " KB");
  }
  await browser.close();
})();
