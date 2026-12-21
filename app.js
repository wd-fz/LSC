"use strict";

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => Array.from(document.querySelectorAll(selector));
const setIcon = (button, name) => button.querySelector("use").setAttribute("href", "#icon-" + name);

// Navigation
const menu = $(".menu");
const nav = $("#navigation");
const links = $$("#navigation a");
const sections = links.map(link => $(link.hash));

function toggleMenu(open) {
  nav.classList.toggle("open", open);
  menu.setAttribute("aria-expanded", open);
  menu.setAttribute("aria-label", open ? "收起导航" : "展开导航");
  setIcon(menu, open ? "close" : "menu");
}

menu.addEventListener("click", () => {
  toggleMenu(!nav.classList.contains("open"));
  if (nav.classList.contains("open")) {
    links[0].focus({ preventScroll: true });
  }
});
document.addEventListener("click", event => {
  if (nav.classList.contains("open") && !menu.contains(event.target)) toggleMenu(false);
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && nav.classList.contains("open")) {
    toggleMenu(false);
    menu.focus();
  }
});

function updateNav() {
  const edge = $(".masthead").offsetHeight + Math.min(120, innerHeight * .15);
  let current = 0;
  sections.forEach((section, i) => {
    if (section.getBoundingClientRect().top <= edge) current = i;
  });
  // On a tall screen the last section may never reach the header.
  if (scrollY > 0 && scrollY + innerHeight >= document.documentElement.scrollHeight - 2) {
    current = location.hash === "#lab" && $("#lab").getBoundingClientRect().top >= 0 ? 2 : 3;
  }
  links.forEach((link, i) => {
    if (i === current) link.setAttribute("aria-current", "location");
    else link.removeAttribute("aria-current");
  });
}
window.addEventListener("scroll", updateNav, { passive: true });
window.addEventListener("hashchange", updateNav);
window.addEventListener("resize", () => {
  if (innerWidth > 760) toggleMenu(false);
  updateNav();
});
updateNav();

// Common dialog controls. The native dialog also handles Escape and focus return.
for (const dialog of $$("dialog")) {
  dialog.querySelector(".close").addEventListener("click", () => dialog.close());
  dialog.addEventListener("click", event => {
    if (event.target !== dialog) return;
    const box = dialog.getBoundingClientRect();
    if (event.clientX < box.left || event.clientX > box.right ||
        event.clientY < box.top || event.clientY > box.bottom) dialog.close();
  });
}

$(".ask-ai").addEventListener("click", () => {
  $("#memory").showModal();
  $("#memory .dialog-content").scrollTop = 0;
});

let toastTimer;
const copy = $(".copy");
copy.addEventListener("click", async () => {
  const hash = $("#hash");
  clearTimeout(toastTimer);
  try {
    await navigator.clipboard.writeText(hash.textContent);
    setIcon(copy, "check");
    $(".toast").textContent = "已复制完整哈希";
  } catch {
    // Browsers may block clipboard access in an embedded preview.
    const selection = window.getSelection();
    const range = document.createRange();
    range.selectNodeContents(hash);
    selection.removeAllRanges();
    selection.addRange(range);
    $(".toast").textContent = "已选中哈希，请手动复制";
  }
  toastTimer = setTimeout(() => {
    $(".toast").textContent = "";
    setIcon(copy, "copy");
  }, 2200);
});

// Illustrated story
const reader = $("#reader");
const chapters = $$(".prose article");
const covers = $$(".chapter");
let chapterIndex = 0;

function readChapter(index) {
  chapterIndex = index;
  chapters.forEach((chapter, i) => { chapter.hidden = i !== index; });
  const title = covers[index].querySelector(".card-title").textContent;
  const act = covers[index].querySelector(".panel").textContent;
  $("#chapter-name").textContent = act + " · " + title;
  $("#counter").textContent = (index + 1) + " / " + chapters.length;
  $("#previous").disabled = index === 0;
  $("#next span").textContent = index === chapters.length - 1 ? "读完了" : "下一幕";
  if (!reader.open) reader.showModal();
  $(".prose").scrollTop = 0;
  $("#chapter-name").focus({ preventScroll: true });
}
for (const button of $$("[data-chapter]")) {
  button.addEventListener("click", () => readChapter(Number(button.dataset.chapter)));
}
$("#previous").addEventListener("click", () => readChapter(chapterIndex - 1));
$("#next").addEventListener("click", () => {
  if (chapterIndex === chapters.length - 1) reader.close();
  else readChapter(chapterIndex + 1);
});
reader.addEventListener("keydown", event => {
  if (event.key === "ArrowLeft" && chapterIndex > 0) readChapter(chapterIndex - 1);
  if (event.key === "ArrowRight" && chapterIndex < chapters.length - 1) readChapter(chapterIndex + 1);
});

// The lab is a scripted scene. No user files, hashing or remote services are involved.
const samples = {
  archive: {
    title: "200 TB → 5 MB",
    summary: "五年的宣传片、源代码和财务报表，只剩下一份摘要清单。李总正在开香槟。",
    reply: "我能写一份全新的年报，您看审计那边能不能也换一拨人？"
  },
  excel: {
    title: "7f83b1657ff1fc53...9069",
    summary: "第四季度财务总表的摘要已发到大群。离李总规定的交表时间还有十分钟。",
    reply: "我猜今年赚了一百万。李总说猜少了，光显卡就得花这么多。"
  },
  lunch: {
    title: "¥8,000 → 256 mL",
    summary: "黑松露鹅肝、大闸蟹和佛跳墙，现已浓缩成一杯灰绿色奶昔。蟹壳也在。",
    reply: "我把破壁机反转了三分钟。好消息，还是 256 毫升。坏消息，还是糊糊。"
  }
};
const experiment = $(".experiment");
const run = $("#run");
const reset = $("#reset");
const sampleButtons = $$(".samples button");
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)");

for (const option of sampleButtons) {
  option.addEventListener("click", () => {
    experiment.dataset.sample = option.dataset.key;
    sampleButtons.forEach(button => button.setAttribute("aria-pressed", button === option));
  });
}

function setAction(label, icon) {
  $("#run span").textContent = label;
  setIcon(run, icon);
}
function showPicker() {
  experiment.dataset.phase = "idle";
  $(".experiment-result").hidden = true;
  sampleButtons.forEach(button => { button.disabled = false; });
  reset.hidden = true;
  setAction("一键压缩", "bolt");
  $(".samples [aria-pressed=true]").focus({ preventScroll: true });
}
reset.addEventListener("click", showPicker);
run.addEventListener("click", () => {
  const phase = experiment.dataset.phase;
  if (phase === "failed") return showPicker();
  const compress = phase === "idle";
  const sample = samples[experiment.dataset.sample];
  const keepFocus = document.activeElement === run;
  experiment.dataset.phase = compress ? "blend" : "reverse";
  sampleButtons.forEach(button => { button.disabled = true; });
  run.disabled = true;
  reset.disabled = true;
  setAction(compress ? "正在压缩…" : "AI 正在悟…", compress ? "bolt" : "star");
  setTimeout(() => {
    experiment.dataset.phase = compress ? "compressed" : "failed";
    $("#result-label").textContent = compress ? "压缩成功！" : "AI 的答复";
    $("#result-title").textContent = compress ? sample.title : "还原失败，原件已丢失";
    $("#result-text").textContent = compress ? sample.summary : "“" + sample.reply + "”";
    $(".experiment-result").hidden = false;
    run.disabled = false;
    reset.disabled = false;
    reset.hidden = !compress;
    if (compress) setAction("让 AI 还原", "star");
    else setAction("再做一次实验", "retry");
    if (keepFocus && document.activeElement === document.body) run.focus({ preventScroll: true });
  }, reduceMotion.matches ? 0 : 1200);
});

// Recruiting epilogue
const replies = [
  ["恭喜入职！", "李总很欣赏你的逆向思维。明早九点到茶水间报到，自备破壁机。"],
  ["明天来当技术总监！", "李总激动地握住你的手，终于有人懂第一性原理了。年薪已经压缩成哈希发给你了。"],
  ["很遗憾，你太专业了。", "李总觉得你思维定式太重。林默倒是给你发了条消息，问你要不要去他的新公司。"]
];
function resetInterview() {
  $("#question").hidden = false;
  $("#offer").hidden = true;
}
$("#interview").addEventListener("click", () => {
  resetInterview();
  $("#quiz").showModal();
  $("#quiz .dialog-content").scrollTop = 0;
});
for (const button of $$("[data-reply]")) {
  button.addEventListener("click", () => {
    const [title, text] = replies[button.dataset.reply];
    $("#question").hidden = true;
    $("#offer h3").textContent = title;
    $("#offer p").textContent = text;
    $("#offer").hidden = false;
    $("#offer h3").focus();
  });
}
$("#try-again").addEventListener("click", () => {
  resetInterview();
  $(".answers button").focus();
});
