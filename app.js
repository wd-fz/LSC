"use strict";
// 单向日报的交互：还原服务、AI 实录、源码验收台。
// 所有哈希都用 sha256.js 在本地算。
(() => {
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  const TARGET = "2770967cfde1c5818a4b2f733b7a506a009da6694fba0fd2f40738fe64b9d9e1";
  const CHARSET = "abcdefghijklmnopqrstuvwxyz0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ";
  const YEAR = 365.25 * 24 * 3600;
  const HALF_SPACE = Math.pow(2, 255);
  const LOG10_SPACE = 256 * Math.log10(2);
  const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)");
  const nf = new Intl.NumberFormat("zh-CN");

  function h(tag, attrs, ...kids) {
    const el = document.createElement(tag);
    if (attrs) {
      for (const [k, v] of Object.entries(attrs)) {
        if (v == null || v === false) continue;
        if (k === "class") el.className = v;
        else el.setAttribute(k, v);
      }
    }
    for (const kid of kids.flat()) {
      if (kid == null || kid === false) continue;
      el.append(kid instanceof Node ? kid : String(kid));
    }
    return el;
  }

  // 1.5×10⁵⁷ 这种写法
  function sci(x, digits = 1) {
    const frag = document.createDocumentFragment();
    if (!isFinite(x)) { frag.append("∞"); return frag; }
    if (x < 1e5) { frag.append(nf.format(Math.round(x))); return frag; }
    let e = Math.floor(Math.log10(x));
    let m = (x / Math.pow(10, e)).toFixed(digits);
    if (parseFloat(m) >= 10) { m = (parseFloat(m) / 10).toFixed(digits); e++; }
    frag.append(m + "×10", h("sup", null, String(e)));
    return frag;
  }

  function zhCount(n) {
    if (n < 1e4) return nf.format(Math.round(n));
    if (n < 1e8) return (n / 1e4).toFixed(n < 1e5 ? 1 : 0) + "万";
    if (n < 1e12) return (n / 1e8).toFixed(2) + "亿";
    return (n / 1e12).toFixed(2) + "万亿";
  }

  // 试了 count 次，占全部 2^256 种可能的百分之几：0.000……0086%
  function tinyPercent(count) {
    if (count <= 0) return "0%";
    const lg = Math.log10(count) - LOG10_SPACE + 2;
    const e = Math.floor(lg);
    const digits = Math.pow(10, lg - e).toFixed(1).replace(".", "");
    return "0." + "0".repeat(-e - 1) + digits + "%";
  }

  function duration(sec) {
    if (sec < 1) return "不到1秒";
    if (sec < 90) return "约" + Math.round(sec) + "秒";
    if (sec < 5400) return "约" + Math.round(sec / 60) + "分钟";
    if (sec < 2 * 86400) return "约" + Math.round(sec / 3600) + "小时";
    if (sec < YEAR) return "约" + Math.round(sec / 86400) + "天";
    const y = sec / YEAR;
    if (y < 1e5) return "约" + (y < 10 ? y.toFixed(1) : nf.format(Math.round(y))) + "年";
    return null;
  }

  function fmtSize(n) {
    if (n < 1024) return n + "字节";
    if (n < 1024 * 1024) return (n / 1024).toFixed(1) + " KB";
    return (n / 1024 / 1024).toFixed(1) + " MB";
  }

  const smooth = () => (reduceMotion.matches ? "auto" : "smooth");

  /* ---------------- 彩虹表 ---------------- */

  const COMMON = "这句话太常见，早就有人算过它的哈希，记在了表里。";
  const TABLE = [
    ["Hello World!", "这是李总发在群里的“第四季度财务总表”，全文就这一句。审计看完表示：不太行。"],
    ["妈妈", "这是思聪三年级那张纸条（见第四版）。查出来的是“妈妈”两个字，不是妈妈本人。"],
    ["123456", "全世界最常见的密码。能查到，是因为用它的人太多了。"],
    ["password", "全世界第二常见的密码。"],
    ["", "空字符串。什么都没有，也有哈希。"],
    ["李思聪", "本报彩虹表收了李总的名字。名字查得到，源码查不到。"],
    ["臭豆腐", "恭喜，您还原出了半斤臭豆腐。参见第二版第四节。"],
    ["抹布", "恭喜，您还原出了三块抹布中的一块。"],
    ["运动袜", "两双穿了一周的运动袜，已还原一只。"],
    ["鹅肝", "能查到鹅肝，是因为本报事先猜到了鹅肝。猜得到的东西，本来就不用还原。"],
    ["N+1", "林默拿到了。"],
    ["CRUD", "李总认为林默只配写的东西。"],
    ["rm -rf /", "本报建议不要还原这一条。"],
    ["hello", ""], ["Hello World", ""], ["hello world", ""], ["Hello, World!", ""],
    ["admin", ""], ["qwerty", ""], ["111111", ""], ["000000", ""], ["123456789", ""],
    ["iloveyou", ""], ["我爱你", ""], ["你好", ""], ["test", ""], ["abc", ""], ["1", ""], ["a", ""],
    ["思聪", ""], ["李总", ""], ["林默", ""], ["SHA-256", ""]
  ].map(([t, note]) => ({ t, note: note || COMMON, h: SHA256.text(t) }));

  /* ---------------- 第三版：还原服务 ---------------- */

  const form = $("#restore");
  const input = $("#hash-in");
  const out = $("#out");
  const stats = $("#stats");
  const stopBtn = $("#stop");
  let job = null;

  const show = (...nodes) => out.replaceChildren(...nodes.filter(Boolean));
  const add = (...nodes) => out.append(...nodes.filter(Boolean));
  const say = (text, cls = "out-note") => h("p", { class: cls }, text);
  const warn = (text) => say(text, "out-note out-warn");

  function restore(raw, opts = {}) {
    stopJob(true);
    stats.hidden = true;
    const v = String(raw).trim().toLowerCase().replace(/\s+/g, "");
    if (!v) {
      show(warn("先粘贴一串哈希。"));
      input.focus();
      return;
    }
    const partial = v.match(/^([0-9a-f]{4,63})(?:…+|\.{2,}|⋯+)([0-9a-f]{0,60})$/);
    if (partial) {
      const [, pre, suf] = partial;
      const hit = TABLE.find((e) => e.h.startsWith(pre) && e.h.endsWith(suf));
      if (hit) return showHit(hit, "这是按开头和结尾查到的。省略号版本的哈希，本报只能查表。");
      return show(warn("表里没有。省略号版本的哈希没法硬算，中间那几十位得先补齐。"));
    }
    if (!/^[0-9a-f]{64}$/.test(v)) {
      return show(warn("这不像SHA-256。SHA-256是64个字符，只有0到9和a到f。"));
    }
    if (!opts.selfText) {
      const hit = TABLE.find((e) => e.h === v);
      if (hit) return showHit(hit);
    }
    startJob(v, opts.selfText);
  }

  function showHit(hit, extra) {
    show(
      h("p", { class: "out-head" }, "查到了。原文是："),
      h("p", { class: "out-plain" }, hit.t === "" ? "（空字符串）" : hit.t),
      say(hit.note),
      extra ? say(extra) : null,
      say("能查出来，是因为有人提前算过这句话，记在了表里。这叫查表，不叫还原。")
    );
  }

  function startJob(target, selfText) {
    const own = selfText != null;
    show(
      h("p", { class: "out-head" }, own ? "自己出的题，本报不查表，直接硬算。" : "表里没有，开始硬算。"),
      say("从1个字符开始，把大小写字母和数字的组合挨个试一遍。随时可以停。")
    );
    const odd = own && /[^0-9a-zA-Z]/.test(selfText);
    if (odd) add(warn("提醒：你出的题里有字母和数字以外的字符。本报只试字母和数字，算到宇宙热寂也算不出来。这一点和李总的源码一样。"));

    for (const id of ["#s-count", "#s-rate", "#s-cur", "#s-best", "#s-progress", "#s-eta"]) $(id).textContent = "—";
    stats.hidden = false;
    stopBtn.hidden = false;
    job = { target, selfText, odd, painted: 0, last: null };
    const me = job;

    const runInPage = () => {
      if (job !== me) return;
      const c = SHA256.cracker(target, CHARSET);
      const t0 = performance.now();
      const tick = () => {
        if (job !== me) return;
        const r = c.step(12000);
        const s = c.state;
        update({ count: s.count, ms: performance.now() - t0, current: c.current(), len: s.len,
          best: s.best, bestStr: s.bestStr, bestHex: s.bestHex, found: s.found, exhausted: r === "exhausted" });
        if (!r) me.timer = setTimeout(tick, 0);
      };
      tick();
    };

    try {
      const w = new Worker("worker.js");
      w.onmessage = (e) => { if (job === me) update(e.data); };
      w.onerror = (e) => {
        e.preventDefault();
        w.terminate();
        me.worker = null;
        runInPage();
      };
      w.postMessage({ target, charset: CHARSET });
      me.worker = w;
    } catch (err) {
      runInPage();
    }
  }

  function update(d) {
    if (!job) return;
    job.last = d;
    const now = performance.now();
    const final = d.found || d.exhausted;
    if (!final && now - job.painted < 140) return;
    job.painted = now;

    const rate = (d.count / Math.max(d.ms, 1)) * 1000;
    $("#s-count").textContent = nf.format(d.count) + "次";
    $("#s-rate").textContent = "每秒" + zhCount(rate) + "次（你这台设备）";
    $("#s-cur").textContent = d.current;

    const best = $("#s-best");
    if (d.best >= 0) {
      const shown = d.bestHex.slice(0, Math.max(d.best + 4, 10));
      best.replaceChildren(
        "前" + d.best + "位一样：",
        h("code", null, h("span", { class: "best-hit" }, d.bestHex.slice(0, d.best)), shown.slice(d.best) + (d.best < 64 ? "…" : "")),
        "，是“" + d.bestStr + "”算出来的。还差" + (64 - d.best) + "位。"
      );
    }
    $("#s-progress").textContent = tinyPercent(d.count);

    const eta = $("#s-eta");
    if (job.selfText != null) {
      if (job.odd) {
        eta.textContent = "算不出来（题里有字母和数字以外的字符）";
      } else {
        let total = 0;
        for (let k = 1; k <= job.selfText.length; k++) total += Math.pow(CHARSET.length, k);
        const sec = Math.max(total - d.count, 0) / rate;
        const txt = duration(sec);
        eta.replaceChildren("最多", txt || h("span", null, "约", sci(sec / YEAR), "年"), "（按你出题的长度算）");
      }
    } else {
      const years = Math.max(HALF_SPACE - d.count, 0) / rate / YEAR;
      eta.replaceChildren("约", sci(years), "年（宇宙才138亿岁）");
    }

    if (d.found) finish(d, true);
    else if (d.exhausted) finish(d, false);
  }

  function finish(d, found) {
    stopJob(true);
    const secs = d.ms / 1000;
    if (found) {
      add(
        h("p", { class: "out-head" }, "算出来了！原文是："),
        h("p", { class: "out-plain" }, d.found),
        say("试了" + nf.format(d.count) + "次，用了" + (secs < 1 ? "不到1" : secs.toFixed(1)) + "秒。这么快，是因为原文只有" +
          d.found.length + "个字符。每多一个字符，要多试" + CHARSET.length + "倍。"),
        say("李总的源码有几个字符？", "out-head")
      );
    } else {
      add(say("55个字符以内的组合全试完了，没找到。如果你真看到了这行字，请联系本报。"));
    }
  }

  function stopJob(silent, reason) {
    if (!job) return;
    const j = job;
    job = null;
    if (j.worker) j.worker.terminate();
    if (j.timer) clearTimeout(j.timer);
    stopBtn.hidden = true;
    if (!silent && j.last) {
      const d = j.last;
      const b = Math.max(d.best, 0);
      add(say((reason || "停了。") + "一共试了" + nf.format(d.count) + "次，最接近的一次对上了前" + b + "位。剩下" + (64 - b) +
        "位，每多对上一位，难度乘以16。"));
    }
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    restore(input.value);
  });
  stopBtn.addEventListener("click", () => stopJob(false));
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && job) stopJob(false, "你切到别处去了，本报替你停了，省电。");
  });

  for (const b of $$("[data-fill]")) {
    b.addEventListener("click", () => {
      input.value = b.dataset.fill;
      restore(input.value);
    });
  }
  for (const b of $$("[data-send]")) {
    b.addEventListener("click", () => {
      input.value = b.dataset.send;
      form.scrollIntoView({ behavior: smooth(), block: "start" });
      restore(input.value);
    });
  }

  const selfIn = $("#self-in");
  $("#self-go").addEventListener("click", () => {
    const t = selfIn.value;
    if (!t) { selfIn.focus(); return; }
    input.value = SHA256.text(t);
    restore(input.value, { selfText: t });
  });
  selfIn.addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); $("#self-go").click(); }
  });

  /* ---------------- 第三版：AI 实录 ---------------- */

  const WORDS = [
    ["dead", "原文已经被删了，和李总的情况吻合"],
    ["cafe", "原文是在咖啡馆写的"],
    ["bad", "原文里有bug"],
    ["add", "原文用到了加法"],
    ["ace", "原文作者是个高手"],
    ["dad", "原文是爸爸帮忙写的"],
    ["fee", "原文涉及收费"],
    ["bed", "原文是躺在床上写的"],
    ["abc", "原文是一篇入门教程"],
    ["888", "原文和钱有关"],
    ["666", "原文作者很溜"],
    ["520", "原文是一封情书"],
    ["404", "原文已经找不到了"],
    ["007", "原文是机密文件"],
    ["a4", "原文里有一张A4纸大小的表格，很可能就是财务报表"],
    ["db", "原文是一个数据库"],
    ["cd", "原文刻在光盘里"],
    ["ad", "原文里有广告"],
    ["ff", "原文写得满满当当"],
    ["00", "原文里有大段空白"]
  ];
  const LETTERS = {
    a: ["Audit", "审计"], b: ["Balance", "平衡"], c: ["Cash", "现金"],
    d: ["Data", "数据"], e: ["Excel", "表格"], f: ["Financial", "财务"]
  };

  function analyze(hash) {
    const first = hash.slice(0, 4);
    const nums = Array.from(first, (c) => parseInt(c, 16));
    const sum = nums.reduce((s, x) => s + x, 0);
    const sumNote = sum === 16 ? "恰好是十六进制的基数，说明原文经过精心设计"
      : sum % 2 === 0 ? "是个偶数，说明原文里的括号都配上了对"
      : "是个奇数，说明原文有一个括号没配对";
    const mid = hash.slice(4, 56);
    let word = null, wordNote = null;
    for (const [w, n] of WORDS) if (mid.includes(w)) { word = w; wordNote = n; break; }
    if (!word) { word = mid.slice(10, 13); wordNote = "这个组合不常见，原文应该也不常见"; }
    const last = hash.slice(60);
    const c = last[3];
    const endNote = c === "0" ? "其中的0表示这还是内测版"
      : /\d/.test(c) ? "其中的" + c + "表示这是第" + c + "版"
      : "其中的" + c + "说明这是" + c.toUpperCase() + "轮融资之前写的";
    const conf = hash === TARGET ? "97.3" : (90 + (parseInt(hash.slice(8, 10), 16) / 255) * 9.9).toFixed(1);
    const run = (hash.match(/[a-f]{3,4}/) || ["fab"])[0];
    return {
      first, expr: nums.join("+") + "=" + sum, sumNote, word, wordNote, last, endNote, conf, run,
      acronym: Array.from(run, (l) => LETTERS[l][0]).join(" "),
      zh: Array.from(run, (l) => LETTERS[l][1]).join("")
    };
  }

  function script(hash) {
    const a = analyze(hash);
    const code1 = 'def main():\n    print("李总英明")\n\nmain()';
    const code2 = 'Sub 还原()\n    MsgBox "已还原，请李总过目"\nEnd Sub';
    return [
      { q: "请根据这串哈希的底层逻辑，还原出源码：", hash },
      { think: 37 },
      { a: "好的！这是一个非常有挑战性的问题。我们一步一步来分析这串哈希的底层逻辑：\n" +
          "1. 开头是" + a.first + "，" + a.expr + "，" + a.sumNote + "；\n" +
          "2. 中间出现了" + a.word + "，说明" + a.wordNote + "；\n" +
          "3. 结尾是" + a.last + "，" + a.endNote + "。\n" +
          "综上，我有" + a.conf + "%的把握，原始源码如下：" },
      { code: code1 },
      { check: code1 },
      { q: "不对。" },
      { think: 58 },
      { a: "您说得对，是我疏忽了，非常抱歉！我重新检查了这串哈希，发现其中的" + a.run + "很可能是“" + a.acronym +
          "”的缩写，也就是“" + a.zh + "”。所以原文其实是一个Excel宏。修正后的源码如下：" },
      { code: code2 },
      { check: code2 },
      { q: "还是不对。" },
      { think: 2 },
      { a: "非常抱歉，又给您带来了困扰。经过更深入的反思，我意识到：SHA-256是单向函数，没法从哈希推出原文。如果您需要源码，最可靠的办法是联系原作者。" },
      { ok: true },
      { coda: "AI悟了三轮。说对的只有最后一句，林默早就说过，还不收钱。" }
    ];
  }

  const transcript = $("#transcript");
  const aiControls = $(".t-controls");
  let aiRun = 0;
  let aiSkip = false;

  function follow(el) {
    const box = transcript.getBoundingClientRect();
    if (box.top > innerHeight || box.bottom < 0) return;
    const r = el.getBoundingClientRect();
    if (r.bottom > innerHeight - 24) window.scrollBy({ top: r.bottom - innerHeight + 80, behavior: smooth() });
  }

  async function runAI(hash) {
    const id = ++aiRun;
    aiSkip = reduceMotion.matches;
    const alive = () => id === aiRun;
    const wait = (ms) => (aiSkip ? Promise.resolve() : new Promise((r) => setTimeout(r, ms)));

    async function type(target, text, ms, step = 2) {
      const caret = h("span", { class: "caret", "aria-hidden": "true" });
      target.after(caret);
      for (let i = 0; i < text.length && !aiSkip; i += step) {
        if (!alive()) { caret.remove(); return; }
        target.textContent = text.slice(0, i);
        if (i % 24 === 0) follow(caret);
        await new Promise((r) => setTimeout(r, ms));
      }
      target.textContent = text;
      caret.remove();
    }

    transcript.replaceChildren();
    transcript.setAttribute("aria-busy", "true");
    aiControls.hidden = aiSkip;

    for (const step of script(hash)) {
      if (!alive()) return;
      let el;
      if (step.q) {
        el = h("p", { class: "t-q" }, h("b", null, "问："), step.q, step.hash ? h("code", { class: "t-hash" }, step.hash) : null);
        transcript.append(el);
        await wait(600);
      } else if (step.think != null) {
        el = h("p", { class: "t-think" }, "思考中");
        transcript.append(el);
        for (let k = 1; k <= 6 && !aiSkip && alive(); k++) {
          el.textContent = "思考中" + "。".repeat(k % 4);
          await wait(280);
        }
        el.textContent = "已深度思考（用时 " + step.think + " 秒）";
      } else if (step.a) {
        const text = h("span", { class: "t-text" });
        el = h("p", { class: "t-a" }, h("b", null, "答："), text);
        transcript.append(el);
        await type(text, step.a, 26);
        await wait(300);
      } else if (step.code) {
        const text = h("span");
        el = h("code", { class: "t-code" }, text);
        transcript.append(el);
        await type(text, step.code, 12, 1);
        await wait(500);
      } else if (step.check) {
        const got = SHA256.text(step.check);
        const short = (x) => h("code", null, x.slice(0, 8) + "…" + x.slice(-4));
        el = h("p", { class: "t-check" },
          "【本报核验】把AI给的源码算一遍SHA-256，得到", short(got),
          "。原哈希是", short(hash), "。", h("span", { class: "nb" }, got === hash ? "居然对上了。" : "对不上。"));
        transcript.append(el);
        await wait(1000);
      } else if (step.ok) {
        el = h("p", { class: "t-check" }, "【本报核验】这一句是对的。");
        transcript.append(el);
        await wait(800);
      } else if (step.coda) {
        el = h("p", { class: "t-coda" }, step.coda);
        transcript.append(el);
      }
      if (el && !aiSkip) follow(el);
    }
    if (alive()) {
      transcript.setAttribute("aria-busy", "false");
      aiControls.hidden = true;
    }
  }

  $("#ask-ai").addEventListener("click", () => {
    const v = input.value.trim().toLowerCase().replace(/\s+/g, "");
    const hash = /^[0-9a-f]{64}$/.test(v) ? v : TARGET;
    if (hash !== v) input.value = hash;
    $("#ai").scrollIntoView({ behavior: smooth(), block: "start" });
    runAI(hash);
  });
  $("#ai-start").addEventListener("click", () => runAI(TARGET));
  $("#ai-skip").addEventListener("click", () => { aiSkip = true; });

  /* ---------------- 第四版：源码验收台 ---------------- */

  const check = $("#check");
  const src = $("#src-in");
  const verdict = $("#verdict");

  function marked(hash, other) {
    const frag = document.createDocumentFragment();
    let buf = "";
    let inHit = false;
    const flush = () => {
      if (buf) frag.append(inHit ? h("span", { class: "hit" }, buf) : buf);
      buf = "";
    };
    for (let i = 0; i < 64; i++) {
      const hit = hash[i] === other[i];
      if (hit !== inHit) { flush(); inHit = hit; }
      buf += hash[i];
    }
    flush();
    return frag;
  }

  function bitsChanged(a, b) {
    let n = 0;
    for (let i = 0; i < 64; i += 8) {
      let x = (parseInt(a.slice(i, i + 8), 16) ^ parseInt(b.slice(i, i + 8), 16)) >>> 0;
      while (x) { x &= x - 1; n++; }
    }
    return n;
  }

  function judge(hash, info = {}) {
    let same = 0;
    for (let i = 0; i < 64; i++) if (hash[i] === TARGET[i]) same++;
    const nodes = [];
    if (info.file) nodes.push(h("p", null, "文件：" + info.file + "（" + info.size + "）"));
    nodes.push(h("dl", { class: "cmp" },
      h("dt", null, "你的"), h("dd", null, marked(hash, TARGET)),
      h("dt", null, "李总的"), h("dd", null, marked(TARGET, hash))
    ));
    if (info.prev) {
      let hexChanged = 0;
      for (let i = 0; i < 64; i++) if (info.prev[i] !== hash[i]) hexChanged++;
      nodes.push(h("p", null, "你只多敲了一个空格，哈希的64位里变了" + hexChanged + "位，256个比特里翻了" +
        bitsChanged(info.prev, hash) + "个，差不多一半。这一串和上一串，已经没有任何关系了。"));
    }
    if (info.note) nodes.push(h("p", null, info.note));
    if (same === 64) {
      nodes.push(h("p", { class: "v-pass" }, "全对上了。您就是李总本人吧？"));
    } else {
      nodes.push(h("p", null, "64位里对上了" + same + "位。随便敲点什么，平均也能对上4位。"));
      nodes.push(h("p", { class: "v-fail" }, "验收不通过"));
    }
    verdict.replaceChildren(...nodes);
  }

  check.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = src.value;
    let note = null;
    if (!text) note = "你什么都没贴。空的也有哈希，但不是这串。";
    else if (text.trim().toLowerCase() === TARGET) note = "你把哈希本身贴进来了。哈希的哈希，是另一串哈希。";
    judge(SHA256.text(text), { note });
  });

  $("#add-space").addEventListener("click", () => {
    const prev = SHA256.text(src.value);
    src.value += " ";
    judge(SHA256.text(src.value), { prev });
  });

  $("#src-file").addEventListener("change", async (e) => {
    const file = e.target.files && e.target.files[0];
    if (!file) return;
    e.target.value = "";
    if (file.size > 512 * 1024 * 1024) {
      verdict.replaceChildren(h("p", null, "文件太大了。验收台不收超过512 MB的源码，李总的也不收。"));
      return;
    }
    verdict.replaceChildren(h("p", null, "正在算……"));
    try {
      const buf = new Uint8Array(await file.arrayBuffer());
      let hash;
      if (window.crypto && crypto.subtle && window.isSecureContext) {
        const d = await crypto.subtle.digest("SHA-256", buf);
        hash = Array.from(new Uint8Array(d), (b) => b.toString(16).padStart(2, "0")).join("");
      } else {
        hash = SHA256.digest(buf);
      }
      judge(hash, { file: file.name, size: fmtSize(file.size) });
    } catch (err) {
      verdict.replaceChildren(h("p", null, "这个文件读不出来。换一个试试。"));
    }
  });
})();
