// 暴力穷举在这里跑，免得卡住页面。页面喊停时直接把这个 worker 关掉。
"use strict";
importScripts("sha256.js");

onmessage = (event) => {
  const { target, charset } = event.data;
  const c = SHA256.cracker(target, charset);
  const t0 = performance.now();
  let last = t0;
  for (;;) {
    const result = c.step(25000);
    const now = performance.now();
    if (result || now - last > 160) {
      const s = c.state;
      postMessage({
        count: s.count,
        ms: now - t0,
        current: c.current(),
        len: s.len,
        best: s.best,
        bestStr: s.bestStr,
        bestHex: s.bestHex,
        found: s.found,
        exhausted: result === "exhausted"
      });
      last = now;
      if (result) return;
    }
  }
};
