// The rules of Roblox that a program can look for: names of others, chance for money, trade, talk between players,
// things that raise the age. Words, dates and links stand in data/limits.json; this file only searches.
import { bare, dotted } from "./luau/know.mjs";
import { finding } from "./rules.mjs";
import { VALUE } from "./texts.mjs";

const PAID_KEYS = new Set(["product", "productid", "robux", "pass", "passid", "gamepass", "gamepassid", "developerproduct", "productsid"]);
const CHANCE = /\b(spin|spins|roll|rolls|egg|eggs|crate|crates|loot ?box|loot|gacha|wheel|mystery|lucky|luck|random|surprise|chest|capsule|booster pack|card pack)\b/i;
const ROT = (text) => text.replace(/[a-z]/gi, (c) => String.fromCharCode((c <= "Z" ? 90 : 122) >= c.charCodeAt(0) + 13 ? c.charCodeAt(0) + 13 : c.charCodeAt(0) - 13));

const escape = (word) => word.replace(/[.*+?^${}()|[\]\\/]/g, "\\$&");
function matcher(words) {
  const loose = words.filter((word) => !word.startsWith("=")), strict = words.filter((word) => word.startsWith("=")).map((word) => word.slice(1));
  const make = (list, flags) => (list.length ? new RegExp(`(?<![\\p{L}\\d])(${list.sort((a, b) => b.length - a.length).map(escape).join("|")})(?![\\p{L}\\d])`, flags) : null);
  const [a, b] = [make(loose, "iu"), make(strict, "u")];
  return (text) => a?.exec(text)?.[1] ?? b?.exec(text)?.[1] ?? null;
}

const cache = new WeakMap();
function matchers(words) {
  if (!cache.has(words)) {
    const lists = {};
    for (const name of ["brands", "gamblePlay", "gambleShown", "drugs", "alcohol", "blood", "scary", "hangout", "romance", "realEvents", "charity", "likes"]) lists[name] = matcher([...words[name]]);
    lists.swear = matcher(words.swear.map(ROT));
    // parts are often called Halo, Target or Doors: only names that are nothing else count there
    lists.things = matcher(words.brands.filter((word) => !word.startsWith("=")));
    lists.outside = (text) => words.outside.find((word) => text.toLowerCase().includes(word)) ?? null;
    lists.title = (text) => words.title.find((word) => text.toLowerCase().replace(/[\s_-]/g, "").includes(word)) ?? null;
    cache.set(words, lists);
  }
  return cache.get(words);
}

// The table a value is: written here, or kept under a name in this file
function tableOf(code, node) {
  const plain = bare(node), found = plain?.t === "Name" ? bare(code.settled(plain)) : plain;
  return found?.t === "Table" ? found : null;
}
const field = (table, name) => table?.items.find((item) => item.kind === "name" && item.name === name)?.value ?? null;
const entries = (code, table) => (table?.items ?? []).map((item) => [item.kind === "name" ? item.name : item.kind === "key" ? code.string(item.key) : null, item.value, item.line]).filter(([name]) => name);

const TOPICS = [
  ["gambleShown", "gambling", "look"], ["alcohol", "alcohol", "look"], ["blood", "blood", "look"], ["scary", "scary", "look"], ["hangout", "hangout", "look"], ["romance", "romance", "look"],
  ["drugs", "drugs", "bad"], ["realEvents", "real-events", "bad"], ["charity", "charity", "bad"], ["swear", "language", "bad"],
];

export function platform({ units, texts, lists, uses, place, config, limits }) {
  const out = [], { words } = limits, find = matchers(words), told = new Map();
  const add = (rule, one, say, link, more = {}) => {
    // the same word in twenty texts is one finding with twenty places
    const key = `${rule}|${say}`, before = told.get(key);
    if (before) { (before.more ??= []).push({ file: one.file ?? null, line: one.line ?? null, path: one.path }); return; }
    const made = finding(rule, { file: one.file ?? null, line: one.line ?? null, path: one.path, say, link: link ? words.links[link]?.link : undefined, ...more });
    told.set(key, made);
    out.push(made);
  };
  const title = String(config?.title ?? ""), inTitle = title && find.title(title);
  if (inTitle) add("title", { file: "rbxkit.json" }, `The title "${title}" holds "${inTitle}".`, "title");

  for (const one of texts) {
    const text = one.text.replaceAll(VALUE, "…"), short = `"${text.replace(/\s+/g, " ").trim().slice(0, 60)}"`;
    const brand = find.brands(text);
    if (brand) add("brand", one, `"${brand}" belongs to somebody else.`, "brands");
    const play = find.gamblePlay(text);
    if (play) add("gambling", one, `${short} invites to gamble.`, "gambling");
    const outside = find.outside(text);
    if (outside) add("outside-link", one, `A text sends players to another place ("${outside}").`, "outside");
    if (find.likes(text)) add("likes", one, `${short} promises something for a like.`, "likes");
    if (/R\$\s*\d|\b\d[\d,.]*\s*(robux|r\$)/i.test(text)) add("price-text", one, `${short} holds a price in Robux.`, "price");
    for (const [list, link, state] of TOPICS) {
      if (list === "gambleShown" && play) continue;
      const word = find[list](text);
      if (word) add(state === "bad" ? "never-allowed" : "age", one, list === "swear" ? "A swear word stands in a text of the game." : `"${word}": ${words.links[link].say}`, link);
    }
  }
  if (place) {
    const seen = new Set();
    for (const thing of place.things) {
      if (seen.has(thing.name) || thing.name.length < 4) continue;
      seen.add(thing.name);
      const brand = find.things(thing.name.replace(/_/g, " "));
      if (brand) add("brand", { path: thing.path() }, `A thing is called "${thing.name}". "${brand}" belongs to somebody else.`, "brands", { state: "look" });
    }
  }

  // what the kit's own modules do counts for nothing here: they lie in every project, used or not
  const game = units.filter((unit) => !unit.tool && !unit.foreign && !unit.kit && unit.code);
  const says = (pattern) => game.find((unit) => pattern.test(unit.text));

  // Money. The kit asks Policy by itself when a product says chance = true, a set of Loot says paid = true, and for every
  // trade that does not say paid = false. What is looked for here is the sentence that was forgotten.
  const starts = (name) => game.flatMap((unit) => unit.code.all("Call").filter((call) => dotted(call.fn)?.split(".").slice(-2).join(".") === `${name}.start`).map((call) => ({ unit, call, table: tableOf(unit.code, call.args[0]) })));
  const sales = starts("Purchases"), sets = starts("Loot"), trades = starts("Trade");
  const prompts = game.flatMap((unit) => unit.code.all("Call").filter((call) => /^PromptProductPurchase(Async)?$/.test(call.method ?? "")).map((call) => ({ unit, call })));
  const handled = sales.length || says(/BindReceiptHandler|\bProcessReceipt\b/);
  if (prompts.length && !handled) add("no-receipt", { file: prompts[0].unit.file, line: prompts[0].call.line }, "A product is offered here, but nothing in the game handles the purchase.");
  const receipts = game.flatMap((unit) => [...unit.code.all("Assign").filter((node) => node.targets.some((target, i) => target.name === "ProcessReceipt" && bare(node.values[i])?.value !== null)), ...unit.code.all("Fn").filter((node) => node.target.name === "ProcessReceipt")].map((node) => ({ unit, node })));
  if (receipts.length > 1) add("two-receipts", { file: receipts[1].unit.file, line: receipts[1].node.line }, `ProcessReceipt is set in ${receipts.length} places, first in ${receipts[0].unit.file}.`);
  else if (receipts.length && sales.length) add("two-receipts", { file: receipts[0].unit.file, line: receipts[0].node.line }, `ProcessReceipt is set here, and ${sales[0].unit.file} starts Purchases of the kit: only one of them hears the receipts.`);

  const soldChance = [], goods = [];
  const apart = (text) => String(text ?? "").replace(/([a-z\d])([A-Z])/g, "$1 $2").replace(/[_.-]/g, " ");
  const chanceLink = { link: limits.limits["chance.players"].link };
  let paid = prompts.length > 0 || sales.length > 0, knownToKit = 0;
  for (const { unit, table } of sales) {
    for (const [name, spec, line] of entries(unit.code, tableOf(unit.code, field(table, "products")))) {
      goods.push(name);
      const safe = bare(field(tableOf(unit.code, spec), "chance"))?.value === true;
      if (safe) knownToKit++;
      else if (CHANCE.test(apart(name))) add("chance", { file: unit.file, line }, `The product "${name}" sounds like chance for Robux, but does not say chance = true, so the kit asks nobody whether this player may buy it.`, null, { ...chanceLink, do: "Write chance = true into the product." });
    }
  }
  for (const unit of game) for (const table of unit.code.all("Table")) {
    const keys = table.items.filter((item) => item.kind === "name");
    if (!keys.some((item) => PAID_KEYS.has(item.name.toLowerCase()) && !(bare(item.value)?.t === "Const"))) continue;
    paid = true;
    const own = table.up?.t === "Table" ? table.up.items.find((item) => item.value === table) : null;
    const label = [own?.name, ...keys.filter((item) => /^(name|title|about|description|id|kind)$/i.test(item.name)).map((item) => unit.code.string(item.value))].filter(Boolean).join(" ");
    goods.push(label);
    if (CHANCE.test(apart(label))) soldChance.push({ file: unit.file, line: table.line, label });
  }
  for (const { unit, call } of prompts) {
    const fn = unit.code.within(call, "Function"), name = fn?.up?.t === "LocalFn" ? fn.up.name : fn?.up?.t === "Fn" ? fn.up.target.name : "";
    if (CHANCE.test(apart(`${name} ${call.args.map((arg) => unit.code.source(arg)).join(" ")}`))) soldChance.push({ file: unit.file, line: call.line, label: name || "this product" });
  }
  // eggs for coins count as well when the coins are sold for Robux
  const wares = goods.map((name) => apart(name).toLowerCase()).join(" | ");
  for (const { unit, table } of sets) for (const [name, spec, line] of entries(unit.code, table)) {
    const set = tableOf(unit.code, spec);
    if (bare(field(set, "paid"))?.value === true) { knownToKit++; continue; }
    const money = entries(unit.code, tableOf(unit.code, field(set, "price"))).map(([one]) => one).find((one) => wares.includes(one.toLowerCase().replace(/s$/, "")));
    if (money) add("chance", { file: unit.file, line }, `"${name}" is chance for ${money}, and ${money} are sold for Robux: paid = true is missing, so the kit asks nobody whether this player may buy it.`, null, { ...chanceLink, do: "Write paid = true into this set." });
  }
  if (soldChance.length) {
    const { label, ...at } = soldChance[0], short = label.trim().slice(0, 40);
    if (!knownToKit && !says(/ArePaidRandomItemsRestricted|["']paidChance["']/)) add("chance", at, `"${short}" is chance for money, but nobody asks PolicyService whether this player may buy it.`, null, chanceLink);
    if (!texts.some((one) => /%/.test(one.text)) && !says(/Loot\.(show|table|odds|chances|describe)|[Oo]dds|[Pp]ercent/)) add("chance", at, `"${short}" is chance for money, but no text shows the percentages.`, null, { link: limits.limits["chance.table"].link });
  }
  const swaps = lists.flatMap((list) => (list.unit.kit ? [] : [...list.lines.values()].filter((line) => /^trade|Trade/.test(line.name)).map((line) => ({ unit: list.unit, line }))))[0];
  const tradeLink = { link: limits.limits["trade.players"].link };
  if (trades.length) {
    const { unit, table, call } = trades[0];
    if (paid && bare(field(table, "paid"))?.value === false) add("trade", { file: unit.file, line: call.line }, "Trade is started with paid = false, but the game sells things for Robux.", null, { ...tradeLink, do: "Write paid = true: then the kit asks Policy for both players." });
  } else if (swaps && paid && !says(/IsPaidItemTradingAllowed|Policy\.may\([^)]*["']trade["']/)) {
    add("trade", { file: swaps.unit.file, line: swaps.line.line }, "Players can trade, and the game sells things for Robux, but nobody asks PolicyService.", null, tradeLink);
  }

  // Talk between players. The value as it came in must not go out again: what the filter gives back has another name.
  for (const use of uses) {
    if (use.how !== "listen" || !use.call || use.unit.side === "client") continue;
    const line = use.list.lines.get(use.name), at = line?.args?.findIndex((arg) => ["text", "any"].includes(arg.inner ?? arg.kind)) ?? -1;
    if (line?.from !== "client" || at < 0) continue;
    const fn = use.unit.code.functionOf(use.call.args[0]), decl = fn?.decls[at + 1];
    if (decl) judgeText(use.unit, fn, decl, use.name, use.line);
  }
  for (const unit of game) for (const call of unit.code.all("Call")) {
    if (call.method !== "Connect" || bare(call.obj)?.name !== "OnServerEvent") continue;
    const fn = unit.code.functionOf(call.args[0]);
    for (const decl of fn?.decls.slice(1) ?? []) if (/^(text|message|msg|words?|say|chat|content|title|newname)$/i.test(decl.name) || unit.code.classOfType(decl.type) === null && decl.type?.name === "string" && /text|message|name/i.test(decl.name)) judgeText(unit, fn, decl, bare(call.obj).obj ? dotted(bare(call.obj).obj)?.split(".").pop() ?? "" : "", call.line);
  }
  function judgeText(unit, fn, decl, name, line) {
    const { code } = unit;
    if (decl.writes.some((spot) => [...code.inside(spot.value)].some((one) => one.t === "Call"))) return; // text = clean(text)
    const shown = decl.reads.find((read) => {
      const up = read.up;
      if (up?.t === "Call" && up.args.includes(read)) return /^(FireAllClients|FireClient|sendAll|sendNear|SetAttribute)$/.test(up.method ?? "") || (up.method === "send" && !code.source(up.args[0]).startsWith(fn.decls[0]?.name ?? "?"));
      return up?.t === "Assign" && up.values.includes(read) && /^(Text|DisplayName|Name|Value|Title)$/.test(up.targets[up.values.indexOf(read)]?.name ?? "");
    });
    if (!shown) return;
    if (/chat|whisper|^say|shout|radio|mail|^dm$|talk/i.test(name)) add("own-chat", { file: unit.file, line: shown.line }, `"${name}" carries what a player writes to other players, past the chat of Roblox.`, null, { link: limits.limits["chat.only-way"].link });
    else add("unfiltered-text", { file: unit.file, line: shown.line }, `"${decl.name}" of "${name}" is written by a player and shown to others without a filter.`, null, { link: limits.limits["text.seconds"].link });
  }

  // Things that raise the age, seen by the parts of the engine they use
  const parts = [[/\bTextGenerator\b/, "talk-ai", "A figure of the game talks with the help of AI."], [/\bCaptureService\b|\bPromptShareCapture\b/, "drawing", "Players can share pictures from the game."], [/DrawLineAsync|:DrawLine\(|:DrawCircle\(/, "drawing", "Players may be able to draw freely."]];
  for (const [pattern, link, say] of parts) { const unit = says(pattern); if (unit) add("age", { file: unit.file, line: unit.text.slice(0, pattern.exec(unit.text).index).split("\n").length }, `${say} ${words.links[link].say}`, link); }
  return out;
}
