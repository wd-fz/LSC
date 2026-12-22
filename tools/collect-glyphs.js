// 用 Playwright 打开页面，按实际用到的字体把字分桶，给 subset-fonts.py 用。
// 用法：先在仓库根目录起一个静态服务器（python3 -m http.server 8000），再运行
//   node tools/collect-glyphs.js http://localhost:8000/ > tools/glyphs.json
const { chromium } = require("playwright");

(async () => {
  const url = process.argv[2] || "http://localhost:8000/";
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  await page.goto(url);
  await page.waitForTimeout(500);
  const buckets = await page.evaluate(() => {
    const out = {};
    const put = (key, text) => { out[key] = (out[key] || "") + text; };
    const keyFor = (el) => {
      const cs = getComputedStyle(el);
      const fam = cs.fontFamily.split(",")[0].replace(/["']/g, "").trim();
      const w = parseInt(cs.fontWeight, 10) >= 600 ? 900 : 400;
      return { fam, w };
    };
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walker.nextNode()) {
      const node = walker.currentNode;
      const el = node.parentElement;
      if (!el || el.closest("script, style, noscript")) continue;
      const text = node.nodeValue;
      if (!text.trim()) continue;
      const { fam, w } = keyFor(el);
      if (fam === "DX Song") put("song-" + w, text);
      else if (fam === "DX Mono") { put("mono", text); put("song-" + w, text.replace(/[\x00-\x7f]/g, "")); }
      else put(fam, text);
    }
    for (const el of document.querySelectorAll("p")) {
      if (getComputedStyle(el, "::first-letter").float === "left") put("song-900", el.textContent.trim()[0]);
    }
    for (const el of document.querySelectorAll("[placeholder]")) put("song-400", el.getAttribute("placeholder"));
    for (const el of document.querySelectorAll("noscript")) put("song-400", el.textContent);
    return out;
  });
  const uniq = {};
  for (const [k, v] of Object.entries(buckets)) uniq[k] = Array.from(new Set(Array.from(v))).sort().join("");
  process.stdout.write(JSON.stringify(uniq, null, 1));
  await browser.close();
})();
