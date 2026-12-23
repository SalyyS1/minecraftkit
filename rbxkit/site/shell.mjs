// The frame around every page: head, menu, foot, and the small helpers with which the pages are written.
export const ROOT = "https://salyys1.github.io/minecraftkit/roblox/", MCKIT = "https://salyys1.github.io/minecraftkit/", CODE = "https://github.com/SalyyS1/minecraftkit/tree/main/rbxkit";
export const esc = (text) => String(text ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
export const slug = (text) => String(text).toLowerCase().replace(/đ/g, "d").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60);
// `code`, **bold**, [words](address) in a sentence that stands in a list.
export const inline = (text) => esc(text).replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>").replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2">$1</a>');
export const plain = (html) => html.replace(/<(script|style|svg)\b[\s\S]*?<\/\1>/g, " ").replace(/<[^>]+>/g, " ").replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/\s+/g, " ").trim();

// A bubble that is a piece of land: somebody says something, and a lighthouse stands there. Our own drawing.
export const MARK = `<svg class="mark" viewBox="0 0 40 40" width="34" height="34" aria-hidden="true"><path fill="var(--coin)" d="M6 2h28l4 5v19l-5 5H19l-8 8v-8H7l-5-5V7z"/><path fill="var(--ink)" d="M17.6 10h4.8l1.8 15H15.8z"/><path fill="var(--paper)" d="M17.1 14.4h5.8l.5 3.6h-6.8z"/><path fill="var(--ink)" d="M16.2 9.2 20 5l3.8 4.2z"/><path fill="var(--sea)" d="M7 28l5-3.4h16L33 28l-1.6 1.6H8.6z"/></svg>`;

export const GROUPS = [
  { id: "make", title: { en: "Make a game", vi: "Làm game" }, pages: ["install", "start", "account", "days", "games"] },
  { id: "parts", title: { en: "What is inside", vi: "Bên trong bộ kit" }, pages: ["world", "screens", "effects", "code"] },
  { id: "proof", title: { en: "Before you say done", vi: "Trước khi nói là xong" }, pages: ["checks", "players", "studio"] },
  { id: "out", title: { en: "Out to the players", vi: "Đưa game đến người chơi" }, pages: ["release", "rules"] },
  { id: "more", title: { en: "Learn and ask", vi: "Học và hỏi" }, pages: ["learn", "questions", "about"] },
];

export function context({ lang, page, pages, lists, words, facts, sizes }) {
  const deep = (page.id ? page.id.split("/").length : 0) + (lang === "vi" ? 1 : 0), up = deep ? "../".repeat(deep) : "./", t = (en, vi) => (lang === "vi" ? vi : en);
  const href = (id, hash = "") => { const [base, more] = id.split("#"); if (base && !pages.some((p) => p.id === base)) throw new Error(`${page.id || "start page"} links to the page "${base}", which does not exist`); return `${up}${lang === "vi" ? "vi/" : ""}${base ? `${base}/` : ""}${more || hash ? `#${more || hash}` : ""}` || "./"; };
  const asset = (path) => { if (!sizes.has(path)) throw new Error(`${page.id || "start page"} uses the file "${path}", which does not exist`); return `${up}${path}`; };
  // A sentence out of the lists of the kit in the language of the page. Where Vietnamese is still missing, the English one says that it is English.
  const v = (group, id, english, { raw = false } = {}) => { if (lang !== "vi") return raw ? english : inline(english); const own = words[group]?.[id]?.[1]; return own ? (raw ? own : inline(own)) : raw ? english : `<span lang="en">${inline(english)}</span>`; };
  const pic = (path, alt, { cls = "", lazy = true, sizes: s = "" } = {}) => { const [w, h] = sizes.get(path) ?? []; if (!w) throw new Error(`The picture "${path}" does not exist or has no size (page ${page.id || "start"})`); const small = path.replace(/(\.\w+)$/, "-s$1"), set = sizes.has(small) ? ` srcset="${asset(small)} ${sizes.get(small)[0]}w, ${asset(path)} ${w}w" sizes="${s || "(max-width: 900px) 100vw, 900px"}"` : ""; return `<img src="${asset(path)}"${set} width="${w}" height="${h}" alt="${esc(alt)}"${lazy ? ' loading="lazy" decoding="async"' : ' fetchpriority="high"'}${cls ? ` class="${cls}"` : ""}>`; };
  const copy = (text, { say = "" } = {}) => `<div class="copy"><pre tabindex="0"><code>${esc(text).replace(/--[\w-]+/g, "<span>$&</span>")}</code></pre><button type="button" data-copy>${t("Copy", "Chép")}</button>${say ? `<p>${say}</p>` : ""}</div>`;
  const out = (address, text) => `<a href="${esc(address)}" rel="noopener">${text}</a>`;
  const h = (level, text, id = slug(plain(text))) => `<h${level} id="${id}">${text}<a class="here" href="#${id}" aria-label="${t("Link to this part", "Liên kết đến phần này")}">#</a></h${level}>`;
  return { lang, page, pages, lists, words, facts, up, t, v, href, asset, pic, copy, out, h, esc, inline, has: (path) => sizes.has(path), code: (file) => `${CODE.replace("/tree/", "/blob/")}/${file}` };
}

const name = (p, lang) => p.nav[lang];
export function frame(c, body, { scripts = "", styles = [], head = "" } = {}) {
  const { lang, page, pages, t, href, asset, up } = c, title = page.id ? `${page.title[lang]} | RBXKit` : `RBXKit: ${page.title[lang]}`, own = (l) => `${ROOT}${l === "vi" ? "vi/" : ""}${page.id ? `${page.id}/` : ""}`, other = lang === "vi" ? "en" : "vi", there = `${up}${other === "vi" ? "vi/" : ""}${page.id ? `${page.id}/` : ""}` || "./", home = !page.id;
  const find = (id) => pages.find((p) => p.id === id), link = (p) => `<a href="${href(p.id)}"${p.id === page.id || page.id.startsWith(`${p.id}/`) ? ' aria-current="page"' : ""}>${name(p, lang)}</a>`;
  const everything = GROUPS.map((g) => `<div><h2>${g.title[lang]}</h2><ul>${g.pages.map((id) => `<li>${link(find(id))}</li>`).join("")}</ul></div>`).join("");
  return `<!doctype html>
<html lang="${lang}"${home ? ' class="home"' : ""}>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>${esc(title)}</title>
<meta name="description" content="${esc(page.say[lang])}">
<link rel="canonical" href="${own(lang)}">
<link rel="alternate" hreflang="en" href="${own("en")}"><link rel="alternate" hreflang="vi" href="${own("vi")}"><link rel="alternate" hreflang="x-default" href="${own("en")}">
<meta property="og:title" content="${esc(title)}"><meta property="og:description" content="${esc(page.say[lang])}"><meta property="og:type" content="website"><meta property="og:url" content="${own(lang)}"><meta property="og:image" content="${ROOT}img/share.jpg"><meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#14233f">
<link rel="icon" href="${asset("mark.svg")}" type="image/svg+xml">
<link rel="preload" href="${asset("fonts/rowdies-700-latin.woff2")}" as="font" type="font/woff2" crossorigin>
${["site.css", ...styles].map((s) => `<link rel="stylesheet" href="${asset(s)}">`).join("\n")}
${head}</head>
<body data-page="${page.id || "home"}">
<a class="skip" href="#page">${t("To the text", "Đến phần nội dung")}</a>
<header id="top">
<a class="brand" href="${href("")}"${home ? ' aria-current="page"' : ""}>${MARK}<b>RBXKit</b></a>
<nav aria-label="${t("Main", "Chính")}">${["install", "start", "games", "world", "learn"].map((id) => link(find(id))).join("")}</nav>
<div class="tools"><button type="button" id="find" aria-haspopup="dialog">${t("Search", "Tìm")}<kbd>/</kbd></button><a class="tongue" href="${there}" hreflang="${other}" lang="${other}">${other === "vi" ? "Tiếng Việt" : "English"}</a><details class="menu"><summary>${t("All pages", "Tất cả trang")}</summary><nav class="all" aria-label="${t("All pages", "Tất cả trang")}">${everything}</nav></details></div>
</header>
${body}
<footer>
<div class="foot"><p class="brand">${MARK}<b>RBXKit</b></p><p>${t("Free. Made by SalyVn / Salyyy.", "Miễn phí. Do SalyVn / Salyyy làm.")} <a href="${CODE}">${t("Files on GitHub", "Mã nguồn trên GitHub")}</a> · <a href="${href("about")}">${t("Licence, credits, privacy", "Giấy phép, ghi công, quyền riêng tư")}</a> · <a href="${up}llms.txt">${t("For assistants", "Dành cho trợ lý AI")}</a> · <a href="${MCKIT}">${t("The kit for Minecraft", "Bộ kit cho Minecraft")}</a></p>
<p class="small">${t("Independent project, not affiliated with Roblox Corporation. Luau is a trademark of Roblox Corporation.", "Dự án độc lập, không liên kết với Roblox Corporation. Luau là nhãn hiệu của Roblox Corporation.")}</p></div>
</footer>
<dialog id="search" aria-label="${t("Search", "Tìm")}"><form method="dialog"><label for="ask">${t("Search all pages", "Tìm trong tất cả các trang")}</label><div><input id="ask" type="search" autocomplete="off" spellcheck="false"><button>${t("Close", "Đóng")}</button></div></form><p id="count" role="status"></p><ol id="found"></ol></dialog>
<script type="application/json" id="site">${JSON.stringify({ up, lang, index: `${up}search-${lang}.json`, words: { copied: t("Copied", "Đã chép"), copy: t("Copy", "Chép"), none: t("Nothing found. Try another word.", "Không thấy gì. Thử từ khác xem."), found: t("found", "kết quả"), shown: t("shown", "đang hiện") } })}</script>
<script type="module" src="${asset("site.js")}"></script>
${scripts}
</body>
</html>
`;
}

// A page of the wiki: a picture of the kit at the top, the words, and beside them where one is.
// Pictures of games made with free packs say whose pieces they show; pictures of our own island need no line.
const FOREIGN = /^img\/(keep|six|drafts)\//;
export function wiki(c, { picture, alt, intro, body, wide = false, scripts, styles }) {
  const { page, pages, lang, t, href, pic } = c, credit = FOREIGN.test(picture) ? `<a href="${href("about")}#credits">${t("Pieces by us and by Synty Studios", "Đồ của tụi mình và của Synty Studios")}</a>` : "", group = GROUPS.find((g) => g.pages.some((id) => id === page.id || page.id.startsWith(`${id}/`))), heads = [...body.matchAll(/<h2 id="([^"]+)">(.*?)<a class="here"/g)], order = GROUPS.flatMap((g) => g.pages), at = order.indexOf(page.id), beside = (id, word) => (id ? `<a href="${href(id)}"><small>${word}</small>${pages.find((p) => p.id === id).nav[lang]}</a>` : "<span></span>");
  return frame(c, `<div class="strip">${pic(picture, alt, { lazy: false, sizes: "100vw" })}${credit ? `<small>${credit}</small>` : ""}</div>
<div class="wiki${wide ? " wide" : ""}">
<aside><nav aria-label="${esc(group.title[lang])}"><h2>${group.title[lang]}</h2><ul>${group.pages.map((id) => { const p = pages.find((q) => q.id === id), now = id === page.id; return `<li><a href="${href(id)}"${now ? ' aria-current="page"' : ""}>${p.nav[lang]}</a>${now && heads.length > 1 && heads.length < 14 ? `<ul class="parts">${heads.map(([, id2, text]) => `<li><a href="#${id2}">${plain(text)}</a></li>`).join("")}</ul>` : ""}</li>`; }).join("")}</ul></nav></aside>
<main id="page" tabindex="-1"><h1>${page.title[lang]}</h1><div class="intro">${intro}</div>
${body}
${at >= 0 ? `<nav class="next" aria-label="${t("Before and after", "Trang trước và sau")}">${beside(order[at - 1], t("Before", "Trước"))}${beside(order[at + 1], t("Next", "Tiếp"))}</nav>` : ""}</main>
</div>`, { scripts, styles });
}
