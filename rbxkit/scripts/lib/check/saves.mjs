// Saves written by hand (DataStoreService without PlayerData of the kit): the two ways in which players lose everything.
//   1. Loading fails, the player goes on with 0, and this 0 is saved over his real number: rule "failed-load"
//   2. Nobody saves when the server closes: rule "no-last-save"
// Both need the whole way from loading to saving, so all scripts of the server are looked at together.
import { bare, dotted } from "./luau/know.mjs";
import { finding } from "./rules.mjs";

const LOADS = new Set(["GetAsync"]), WRITES = new Set(["SetAsync", "UpdateAsync"]);

// Is this value a data store of the game's own? Ordered ones hold rankings, which are written again by themselves.
function isStore(code, node, deep = 0) {
  node = bare(node);
  if (!node || deep > 5) return false;
  if (["DataStore", "GlobalDataStore"].includes(code.classOf(node))) return true;
  if (node.t === "Name") return isStore(code, node.decl?.init, deep + 1);
  return node.t === "Call" && ["GetDataStore", "GetGlobalDataStore"].includes(node.method);
}

const isPcall = (node) => node?.t === "Call" && !node.method && ["pcall", "xpcall"].includes(dotted(node.fn) ?? "");
const root = (node) => { for (node = bare(node); node && (node.t === "Member" || node.t === "Index"); node = bare(node.obj)); return node?.t === "Name" ? node : null; };
const mentions = (code, node, decl) => Boolean(decl) && [...code.inside(node)].some((one) => one.t === "Name" && one.decl === decl);

// What a condition says about the success of loading: "yes" (ok, ok and data), "no" (not ok), null (nothing)
function says(code, cond, ok) {
  cond = bare(cond);
  if (!cond || !mentions(code, cond, ok)) return null;
  if (cond.t === "Name") return "yes";
  if (cond.t === "Un" && cond.op === "not") return says(code, cond.a, ok) === "yes" ? "no" : null;
  if (cond.t === "Bin" && cond.op === "and") return says(code, cond.a, ok) ?? says(code, cond.b, ok);
  if (cond.t === "Bin" && cond.op === "or") return says(code, cond.a, ok) === "no" || says(code, cond.b, ok) === "no" ? "no" : null;
  if (cond.t === "Bin" && ["==", "~="].includes(cond.op)) {
    const value = [cond.a, cond.b].map(bare).find((one) => one.t === "Const")?.value;
    return typeof value === "boolean" ? ((cond.op === "==") === value ? "yes" : "no") : null;
  }
  return null;
}

const leaves = (code, body) => { const last = body.body?.at(-1); return last?.t === "Return" || last?.t === "Break" || last?.t === "Continue" || (last?.t === "Do1" && ["error"].includes(dotted(last.call?.fn) ?? "")); };

// Can this node be reached after loading has failed?
function reached(code, node, ok) {
  for (let at = node, up = node.up; up; at = up, up = up.up) {
    if (up.t === "Function") break;
    if (up.t === "If" || up.t === "IfExpr") {
      const mine = up.clauses.findIndex((one) => (one.body ?? one.value) === at);
      if (mine >= 0 && says(code, up.clauses[mine].cond, ok) === "yes") return false;
      // after "if not ok then ... elseif" and "else" of it only the success is left
      if (up.clauses.slice(0, mine < 0 ? undefined : mine).some((one) => at !== one.cond && says(code, one.cond, ok) === "no")) return false;
    }
    if (up.t === "Block") for (const before of up.body.slice(0, up.body.indexOf(at))) if (before.t === "If" && before.clauses.some((one) => says(code, one.cond, ok) === "no" && leaves(code, one.body))) return false;
    if (up.t === "Bin" && up.op === "and" && at === up.b && says(code, up.a, ok) === "yes") return false;
  }
  return true;
}

// loads: { call, ok, value }: the names that hold success and value of a load inside of pcall
function loadsOf(code) {
  const list = [];
  const add = (call, line) => {
    const up = call.up, spots = up?.t === "Local" && up.values[0] === call ? up.decls : up?.t === "Assign" && up.values[0] === call ? up.targets.map((one) => one.decl ?? null) : null;
    return spots && { call, line, ok: spots[0] ?? null, value: spots[1] ?? null };
  };
  for (const call of code.all("Call")) {
    // pcall(store.GetAsync, store, key)
    if (isPcall(call) && bare(call.args[0])?.t === "Member" && LOADS.has(bare(call.args[0]).name) && (isStore(code, call.args[1]) || isStore(code, bare(call.args[0]).obj))) { const one = add(call, call.line); if (one?.value) list.push(one); continue; }
    if (!LOADS.has(call.method) || !isStore(code, call.obj)) continue;
    const fn = code.within(call, "Function"), guard = fn && code.usesOf(fn).map((one) => one.call).find(isPcall), one = guard && add(guard, call.line);
    if (!one) continue;
    // data = store:GetAsync(key)   inside of the pcall
    const inner = code.within(call, "Assign");
    if (inner && code.within(inner, "Function") === fn && inner.targets[0]?.t === "Name" && inner.targets[0].decl) one.value = inner.targets[0].decl;
    if (one.value) list.push(one);
  }
  return list;
}

const isDefault = (node) => { node = bare(node); return Boolean(node) && (node.t === "Num" || node.t === "Table" || node.t === "Str" || (node.t === "Const" && node.value !== null) || node.t === "Name" || node.t === "Member" || (node.t === "Call" && !/Async$/.test(node.method ?? ""))); };

// Where does somebody go on with a start value although loading failed? { line, certain } or null; `marks`: names that remember success or failure
function wrongStart(code, { call, ok, value }) {
  const fn = code.within(call, "Function"), inFn = (node) => code.within(node, "Function") === fn, marks = new Set();
  let line = null;
  // value or 0, also value.coins or 0
  for (const read of value.reads) {
    let node = read;
    while (["Member", "Index", "Paren", "Cast"].includes(node.up?.t) && (node.up.obj ?? node.up.a) === node) node = node.up;
    const or = node.up;
    if (inFn(read) && read.s > call.s && or?.t === "Bin" && or.op === "or" && or.a === node && isDefault(or.b) && reached(code, read, ok)) line ??= or.line;
  }
  for (const branch of code.all("If")) {
    if (!inFn(branch) || branch.s < call.s) continue;
    const told = branch.clauses.map((one) => says(code, one.cond, ok));
    if (!told.some(Boolean)) continue;
    const good = branch.clauses.filter((_, i) => told[i] === "yes").map((one) => one.body);
    const bad = [...branch.clauses.filter((_, i) => told[i] === "no").map((one) => one.body), ...(branch.orelse && good.length && !told.includes("no") ? [branch.orelse] : [])];
    const sets = (bodies) => bodies.flatMap((body) => [...code.inside(body)].filter((one) => one.t === "Assign" && inFn(one)).flatMap((one) => one.targets.map((target, i) => ({ target, words: code.source(target), value: one.values[i], line: one.line }))));
    const right = sets(good), wrong = sets(bad), same = new Set();
    for (const one of wrong) if (isDefault(one.value) && (right.some((other) => other.words === one.words) || (one.target.t === "Name" && one.target.decl === value))) (line ??= one.line), same.add(root(one.target)?.name);
    // loaded[player] = true   failed[player] = true   player:SetAttribute("Loaded", true)
    for (const one of [...right, ...wrong]) { const name = root(one.target)?.name; if (name && !same.has(name)) marks.add(name); }
    for (const body of [...good, ...bad]) for (const one of code.inside(body)) if (one.t === "Call" && one.method === "SetAttribute") marks.add(code.string(one.args[0]) ?? "");
  }
  // "if not ok then return end" and after it the name is remembered
  for (const one of code.all("Assign")) if (inFn(one) && one.s > call.s && !reached(code, one, ok)) for (const target of one.targets) { const name = root(target)?.name; if (name) marks.add(name); }
  return { line, marks };
}

// The words in the conditions that decide whether this write happens
function guards(code, write, words = new Set(), deep = 0) {
  const take = (cond) => { for (const one of code.inside(cond)) { if (one.t === "Name") words.add(one.name); if (one.t === "Str") words.add(one.value); if (one.t === "Name" && one.decl?.init) for (const deep of code.inside(one.decl.init)) { if (deep.t === "Name") words.add(deep.name); if (deep.t === "Str") words.add(deep.value); } } };
  for (let at = write, up = write.up; up; at = up, up = up.up) {
    if (up.t === "If") up.clauses.forEach((one) => (one.cond ? take(one.cond) : one.local && one.local.values.forEach(take)));
    if (up.t === "Block") for (const before of up.body.slice(0, up.body.indexOf(at))) if (before.t === "If" && before.clauses.some((one) => leaves(code, one.body))) before.clauses.forEach((one) => one.cond && take(one.cond));
  }
  // The write often stands in a function of its own, and the question before the call of it
  const fn = code.within(write, "Function");
  if (fn && deep < 4) {
    const decl = fn.up?.t === "LocalFn" ? fn.up.decl : null, path = fn.up?.t === "Fn" ? dotted(fn.up.target) : null;
    const calls = decl ? decl.reads.map((one) => one.up) : path ? code.all("Call").filter((one) => (one.method ? `${dotted(one.obj)}.${one.method}` : dotted(one.fn)) === path) : code.usesOf(fn).map((one) => one.call);
    for (const call of calls) if (call?.t === "Call" && call !== write) guards(code, call, words, deep + 1);
  }
  return words;
}

export function saves(units) {
  const out = [], mine = units.filter((unit) => unit.code && !unit.foreign && !unit.kit && !unit.tool && !unit.test && unit.side !== "client");
  const writes = [];
  for (const unit of mine) for (const call of unit.code.all("Call")) {
    const plain = WRITES.has(call.method) && isStore(unit.code, call.obj), handed = isPcall(call) && bare(call.args[0])?.t === "Member" && WRITES.has(bare(call.args[0]).name) && isStore(unit.code, call.args[1]);
    if (!plain && !handed) continue;
    // UpdateAsync that looks at the old value first does not simply write over it
    const change = plain && call.method === "UpdateAsync" ? unit.code.functionOf(call.args[1]) : null;
    if (change?.decls?.[0]?.reads.length) continue;
    writes.push({ unit, call, words: guards(unit.code, call), player: /user ?id|player|plr/i.test(unit.code.source((handed ? call.args[2] : call.args[0]) ?? call)) });
  }
  if (!writes.length) return out;
  for (const unit of mine) for (const load of loadsOf(unit.code)) {
    const { line, marks } = wrongStart(unit.code, load), open = writes.filter(({ words }) => ![...marks].some((name) => words.has(name)));
    if (!open.length) continue;
    const at = open.find((one) => one.unit === unit) ?? open[0], where = at.unit === unit ? `line ${at.call.line}` : `${at.unit.file}:${at.call.line}`;
    if (line) out.push(finding("failed-load", { file: unit.file, line, say: `When Roblox does not answer, the player goes on with a start value here, and ${where} saves it over the real one.` }));
    else if (at.unit === unit) out.push(finding("failed-load", { file: unit.file, line: load.line, state: "look", say: `When Roblox does not answer, nobody remembers it, and ${where} saves whatever the player has then.` }));
  }
  const last = writes.find((one) => one.player);
  if (last && !units.some((unit) => unit.code && !unit.foreign && !unit.kit && unit.code.all("Call").some((call) => call.method === "BindToClose"))) out.push(finding("no-last-save", { file: last.unit.file, line: last.call.line, say: "Players are saved by hand, but nothing saves them when the server closes." }));
  return out;
}
