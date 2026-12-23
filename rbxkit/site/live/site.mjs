// Small helpers for every page: search, copy buttons, the filter above long lists, the place in the text. Everything can be read without them.
const S = JSON.parse(document.getElementById("site").textContent), W = S.words, all = (q, from = document) => [...from.querySelectorAll(q)], $ = (id) => document.getElementById(id);
const flat = (text) => text.toLowerCase().replace(/đ/g, "d").normalize("NFD").replace(/[\u0300-\u036f]/g, ""); // "lam game" finds "làm game"

for (const button of all("[data-copy]")) button.addEventListener("click", async () => {
  const text = button.closest(".copy").querySelector("code").textContent;
  try { await navigator.clipboard.writeText(text); } catch { const area = document.createElement("textarea"); area.value = text; document.body.append(area); area.select(); document.execCommand("copy"); area.remove(); }
  button.textContent = W.copied; setTimeout(() => { button.textContent = W.copy; }, 1600);
});

// ---- search
const box = $("search"), ask = $("ask"), found = $("found"), count = $("count"); let index = null;
async function open() { if (box.open) return; box.showModal(); ask.select(); index ??= await (await fetch(S.index)).json().then((list) => list.map((e) => ({ ...e, a: flat(e.t), b: flat(`${e.s} ${e.o ?? ""}`) }))); look(); }
function look() {
  const words = flat(ask.value).split(/\s+/).filter(Boolean); found.textContent = ""; if (!index || !words.length) { count.textContent = ""; return; }
  const list = index.map((e) => { let score = 0; for (const w of words) { const at = e.a.indexOf(w); if (at >= 0) score += (at === 0 || e.a[at - 1] === " " ? 12 : 6) + (e.p ? 6 : 0) + (e.a === w ? 8 : 0); else if (e.b.includes(w)) score += 2; else return null; } return [score, e]; }).filter(Boolean).sort((a, b) => b[0] - a[0]);
  count.textContent = list.length ? `${list.length} ${W.found}` : W.none;
  for (const [, e] of list.slice(0, 24)) { const li = document.createElement("li"), a = document.createElement("a"), b = document.createElement("b"), span = document.createElement("span"); a.href = S.up + (S.lang === "vi" ? "vi/" : "") + e.u; b.textContent = e.t; a.append(b); if (e.o) { const small = document.createElement("small"); small.textContent = e.o; a.append(small); } span.textContent = e.s; a.append(span); a.addEventListener("click", () => box.close()); li.append(a); found.append(li); }
}
$("find")?.addEventListener("click", open); ask.addEventListener("input", look); box.addEventListener("click", (e) => { if (e.target === box) box.close(); });
ask.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); found.querySelector("a")?.click(); } if (e.key === "ArrowDown") { e.preventDefault(); found.querySelector("a")?.focus(); } });
found.addEventListener("keydown", (e) => { const step = { ArrowDown: 1, ArrowUp: -1 }[e.key]; if (!step) return; e.preventDefault(); const links = all("a", found), to = links.indexOf(document.activeElement) + step; (links[to] ?? (to < 0 ? ask : links[links.length - 1])).focus(); });
addEventListener("keydown", (e) => { const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName); if ((e.key === "/" && !typing) || (e.key.toLowerCase() === "k" && (e.ctrlKey || e.metaKey))) { if (document.body.classList.contains("walking")) return; e.preventDefault(); open(); } });

// ---- menu
const menu = document.querySelector(".menu"); if (menu) { document.addEventListener("click", (e) => { if (menu.open && !menu.contains(e.target)) menu.open = false; }); addEventListener("keydown", (e) => { if (e.key === "Escape" && menu.open) { menu.open = false; menu.querySelector("summary").focus(); } }); }

// ---- filter above a list:  <div class="sift" data-list="ID"><input><div class="keys"><button data-kind="x">...
for (const sift of all(".sift")) {
  const list = $(sift.dataset.list), items = all("[data-kind], [data-find]", list), input = sift.querySelector("input"), buttons = all("button[data-kind]", sift), say = sift.querySelector("[role=status]"), texts = new Map(items.map((i) => [i, flat(`${i.dataset.find ?? ""} ${i.textContent}`)])); let kind = "";
  const run = () => { const words = flat(input?.value ?? "").split(/\s+/).filter(Boolean); let n = 0; for (const item of items) { const yes = (!kind || (item.dataset.kind ?? "").split(" ").includes(kind)) && words.every((w) => texts.get(item).includes(w)); item.hidden = !yes; if (yes) n++; } for (const part of all("[data-part]", list)) part.hidden = !all("[data-kind], [data-find]", part).some((i) => !i.hidden); if (say) say.textContent = `${n} ${W.shown}`; };
  input?.addEventListener("input", run); for (const b of buttons) b.addEventListener("click", () => { kind = kind === b.dataset.kind ? "" : b.dataset.kind; for (const q of buttons) q.setAttribute("aria-pressed", String(q.dataset.kind === kind)); run(); });
}
// A link into a list opens what it leads to.
const lead = () => { const to = location.hash.length > 1 && document.getElementById(decodeURIComponent(location.hash.slice(1))); if (!to) return; const fold = to.closest("details") ?? to.querySelector("details"); if (fold) fold.open = true; to.scrollIntoView(); }; addEventListener("hashchange", lead); if (location.hash) lead();

// ---- where one is in a long text
const marks = new Map(all("aside .parts a").map((a) => [a.getAttribute("href").slice(1), a])); if (marks.size) { const heads = [...marks.keys()].map((id) => $(id)).filter(Boolean), now = () => { let at = heads[0]; for (const h of heads) if (h.getBoundingClientRect().top < innerHeight * 0.35) at = h; for (const [id, a] of marks) a.classList.toggle("at", id === at.id); }; addEventListener("scroll", now, { passive: true }); now(); }

// ---- pictures that change with the words beside them; by themselves until somebody presses
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
for (const box of all("[data-turns]")) {
  const buttons = all("[data-turn-to]", box), pictures = all(".turn-pictures img", box); let at = Number(box.dataset.turnsStart ?? 0), touched = false, seen = false;
  const to = (n) => { at = n; buttons.forEach((b, i) => b.setAttribute("aria-pressed", String(i === n))); pictures.forEach((p, i) => { if (i === n && !p.src && p.dataset.src) p.src = p.dataset.src; p.hidden = i !== n; }); };
  buttons.forEach((b, i) => b.addEventListener("click", () => { touched = true; to(i); })); new IntersectionObserver(([e]) => { seen = e.isIntersecting; }, { threshold: 0.4 }).observe(box); if (!calm) setInterval(() => { if (seen && !touched && !document.hidden) to((at + 1) % buttons.length); }, 3600);
}
// ---- lines of a script with a fault
for (const box of all("[data-faults]")) for (const b of all("[data-fault]", box)) b.addEventListener("click", () => { for (const q of all("[data-fault]", box)) q.setAttribute("aria-expanded", String(q === b)); for (const p of all("[data-for]", box)) p.classList.toggle("later", p.dataset.for !== b.dataset.fault); });
// ---- days that are left
for (const span of all("[data-days]")) { const day = span.dataset.days.length === 7 ? `${span.dataset.days}-28` : span.dataset.days, n = Math.ceil((Date.parse(day) - Date.now()) / 864e5), [ahead, gone] = span.dataset.words.split("|"); span.textContent = (n >= 0 ? ahead : gone).replace("{n}", Math.abs(n)); }
// ---- what do I need
for (const box of all("[data-helper]")) {
  const want = { age: "13", who: "16" }, run = () => { for (const li of all("[data-age]", box)) li.hidden = !li.dataset.age.split(" ").includes(want.age) || !li.dataset.who.split(" ").includes(want.who); };
  for (const name of ["age", "who"]) for (const b of all(`[data-${name}-pick]`, box)) b.addEventListener("click", () => { want[name] = b.getAttribute(`data-${name}-pick`); for (const q of all(`[data-${name}-pick]`, box)) q.setAttribute("aria-pressed", String(q === b)); run(); }); run();
}
if (!document.documentElement.classList.contains("home") && !document.querySelector("script[src$='world.js'], script[src$='effects.js'], script[src$='play.js']")) document.documentElement.dataset.ready = "yes";
