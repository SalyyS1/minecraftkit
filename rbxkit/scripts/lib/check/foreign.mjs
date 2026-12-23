// Secrets that lie open, and code that hides what it does: the tricks of back doors in free models.
// A key is never printed, only what kind it is and where it stands.
import { bare, dotted } from "./luau/know.mjs";
import { finding } from "./rules.mjs";

const KEYS = [
  [/_\|WARNING:-DO-NOT-SHARE-THIS|\.ROBLOSECURITY/, "login-cookie", "the login of a Roblox account"],
  [/(discord(app)?\.com|discord\.\w+)\/api\/webhooks\/|hooks\.slack\.com\/|webhook\.site\/|webhook\.lewisakura/i, "webhook", "the address of a webhook"],
  [/\bsk-[A-Za-z0-9_-]{20,}/, "secret", "a key of an AI service"], [/\bAIza[0-9A-Za-z_-]{30,}/, "secret", "a key of Google"], [/\b(ghp|gho|ghs)_[A-Za-z0-9]{30,}|\bgithub_pat_\w{20,}/, "secret", "a key of GitHub"],
  [/\bxox[abprs]-[\w-]{10,}/, "secret", "a key of Slack"], [/\bAKIA[0-9A-Z]{16}\b/, "secret", "a key of Amazon"], [/\bsk_live_\w{10,}/, "secret", "a key of a payment service"],
  [/-----BEGIN [A-Z ]*PRIVATE KEY-----/, "secret", "a private key"], [/\bey[JK][A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{8,}/, "secret", "a login token"],
  [/\b[MNO][A-Za-z\d_-]{23,25}\.[\w-]{6}\.[\w-]{27,}/, "secret", "the token of a Discord bot"], [/\bZXlKaGJHY2lP[A-Za-z0-9+/=]{40,}/, "secret", "a key of Roblox Open Cloud"],
];
const KEY_NAME = /(api[_-]?key|secret([_-]?key)?|access[_-]?token|auth[_-]?token|bot[_-]?token|token|password|passwd|private[_-]?key)$/i;
const NO_KEY = /^(your|my|insert|put|enter|change|example|test|dummy|x+$|\*+$|<)|here$|_key$|placeholder|\s/i;
const INVISIBLE = /[\u00ad\u200b\u2060-\u2064\u3164\uffa0]/, TURNING = /[\u202a-\u202e\u2066-\u2069]/;
const OWN_HOSTS = /(^|\.)(roblox\.com|rbxcdn\.com)$/i;
const ADMIN = /^(adonis(_loader)?|hd ?admin( .*)?|kohl'?s? admin.*|basic admin essentials.*|person299.*admin.*|khols admin.*)$/i;

const spread = (text) => { const seen = new Set(text); return seen.size; };

export function secretsIn(text, file, lineAt = null) {
  const out = [];
  const lineOf = (index) => lineAt ?? text.slice(0, index).split("\n").length;
  for (const [pattern, rule, what] of KEYS) {
    const found = new RegExp(pattern.source, pattern.flags.replace("g", "") + "g");
    for (let m = found.exec(text); m; m = found.exec(text)) out.push(finding(rule, { file, line: lineOf(m.index), say: `${what[0].toUpperCase()}${what.slice(1)} stands in this file.` }));
  }
  return out;
}

function namedKeys(unit, out) {
  const { code } = unit;
  const see = (name, value, line) => {
    const node = bare(value), text = node?.t === "Str" ? node.value : null;
    if (!text || !KEY_NAME.test(name) || text.length < 16 || text.length > 4000 || NO_KEY.test(text) || spread(text) < 8 || !/\d/.test(text) || /^(rbxasset|https?:)/.test(text)) return;
    out.push(finding("secret", { file: unit.file, line, say: `"${name}" holds a key or password of ${text.length} letters.` }));
  };
  for (const node of code.all("Local")) node.names.forEach((name, i) => see(name.name, node.values[i], node.line));
  for (const node of code.all("Assign")) node.targets.forEach((target, i) => target.t !== "Call" && see(target.name ?? code.string(target.key) ?? "", node.values[i], node.line));
  for (const table of code.all("Table")) for (const item of table.items) if (item.kind !== "item") see(item.kind === "name" ? item.name : code.string(item.key) ?? "", item.value, item.line);
}

function hidden(unit, out) {
  const { text } = unit, lines = text.split("\n");
  const add = (rule, line, say, todo) => out.push(finding(rule, { file: unit.file, line, say, do: todo }));
  let empty = 0;
  for (let i = 0; i < lines.length; i++) {
    const row = lines[i];
    if (!row.trim()) { empty++; continue; }
    if (empty >= 60 && !/^\s*--/.test(row)) add("far-code", i + 1, `This line stands behind ${empty} empty lines.`);
    empty = 0;
    const gap = /\S[ \t]{150,}(\S.*)$/.exec(row);
    if (gap && !/^--/.test(gap[1])) add("far-code", i + 1, "Code stands far to the right in this line, outside of every screen.");
    if (TURNING.test(row)) add("odd-letters", i + 1, "This line holds signs that turn the direction of the text around.");
    else if (INVISIBLE.test(row)) add("odd-letters", i + 1, "This line holds letters that cannot be seen.");
  }
  if (!unit.code) return;
  const { code } = unit;
  const escapes = code.all("Str").find((node) => ((text.slice(node.s, node.e).match(/\\(\d{2,3}|x[0-9a-fA-F]{2})/g) ?? []).length >= 25 && !/^\s*[\x00-\x08\x0e-\x1f]/.test(node.value) && /[a-z]{4}/i.test(node.value)));
  if (escapes) add("hidden-code", escapes.line, "A text is written in number codes, so that nobody can read it.");
  for (const call of code.all("Call")) {
    const name = dotted(call.fn) ?? "";
    if (/^string\.char$/.test(name) && call.args.length >= 8 && call.args.every((arg) => code.number(arg) !== null)) {
      const word = String.fromCharCode(...call.args.map((arg) => code.number(arg)));
      if (/^[\x20-\x7e]+$/.test(word)) add("hidden-code", call.line, `string.char builds the word "${word.slice(0, 40)}" out of numbers.`);
    }
    const turned = call.method === "reverse" || name === "string.reverse" ? code.string(call.method ? call.obj : call.args[0]) : null;
    if (turned && /require|loadstring|getfenv|HttpService|InsertService|webhook/i.test([...turned].reverse().join(""))) add("hidden-code", call.line, `The word "${[...turned].reverse().join("").slice(0, 40)}" is written backwards.`);
  }
  const strange = new Set(code.all("Local").flatMap((node) => node.names.map((one) => one.name)).filter((one) => /^_0x[0-9a-f]{3,}$|^[Il1]{6,}$|^[lI|1O0]{8,}$/.test(one)));
  if (strange.size >= 3) add("hidden-code", 1, `The names in this script are made unreadable on purpose, for example "${[...strange][0]}".`);
  const longest = lines.findIndex((row) => row.length > 4000 && (row.match(/[;(){}=]/g) ?? []).length > 200);
  if (longest >= 0 && !strange.size && /loadstring|getfenv|setfenv|string\.char|bit32\.bxor/.test(lines[longest])) add("hidden-code", longest + 1, `This line has ${lines[longest].length} signs and unpacks itself.`);
}

function calls(unit, out) {
  const { code } = unit;
  const add = (rule, line, say, more = {}) => out.push(finding(rule, { file: unit.file, line, say, ...more }));
  for (const call of code.all("Call")) {
    const name = call.method ?? dotted(call.fn) ?? "";
    if (!call.method && name === "require") {
      const number = code.number(call.args[0]);
      if (number !== null) add("load-by-number", call.line, `require(${number}) loads code of somebody else.`);
      else if (bare(call.args[0])?.t === "Call" && ["tonumber"].includes(dotted(bare(call.args[0]).fn) ?? "")) add("load-by-number", call.line, "require gets a number that is put together here.");
    }
    if (!call.method && call.fn.t === "Name" && !call.fn.decl) {
      if (name === "loadstring") add("code-from-text", call.line, "loadstring runs a text as code.");
      if (name === "getfenv" || name === "setfenv") add("code-from-text", call.line, `${name} opens the inside of other scripts.`);
    }
    if (["LoadAsset", "LoadAssetAsync", "LoadAssetVersion"].includes(call.method ?? "") && ["InsertService", "AssetService"].includes(code.classOf(call.obj) ?? "InsertService")) {
      add("load-by-number", call.line, `${call.method} fetches a model while the game runs.`, { state: "look", do: "Put the model into the place, after you have read its scripts." });
    }
    if (["GetAsync", "PostAsync", "RequestAsync", "CreateWebStreamClient"].includes(call.method ?? "") && code.classOf(call.obj) === "HttpService") {
      let address = bare(call.args[0]);
      if (address?.t === "Table") address = address.items.find((item) => /^url$/i.test(item.name ?? ""))?.value;
      const first = bare(address), text = code.string(address) ?? (first?.t === "Interp" ? first.strings[0] : first?.t === "Bin" ? code.string(first.a) : null);
      const host = /^https?:\/\/([^/:?#]+)/i.exec(text ?? "")?.[1];
      if (/api\/webhooks/i.test(text ?? "")) continue; // said already, and louder
      if (!host) add("foreign-address", call.line, "The game talks to an address that is put together while it runs.");
      else if (!OWN_HOSTS.test(host)) add("foreign-address", call.line, `The game talks to ${host}.`);
    }
    if (call.method === "getAuthCookie" || name.endsWith(".getAuthCookie")) add("login-cookie", call.line, "This reads the login of Studio from the computer.");
  }
  const plugin = code.globals.find((node) => node.name === "plugin" && ["Member", "Call"].includes(node.up?.t));
  if (plugin && unit.run !== "Plugin" && !unit.tool) add("plugin-code", plugin.line, "This script talks to Studio as a plugin.");
}

export function foreign(units, { place = null, map = null, files = [] } = {}) {
  const out = [];
  for (const unit of units) {
    out.push(...secretsIn(unit.text, unit.file));
    if (unit.foreign && !unit.thing) continue; // a library that was copied on purpose; its text is compared elsewhere
    hidden(unit, out);
    if (!unit.code) continue;
    namedKeys(unit, out);
    calls(unit, out);
  }
  for (const { file, text } of files) out.push(...secretsIn(text, file));
  // a key found by its shape and by its name is one finding
  const seen = new Set();
  const once = out.filter((one) => { const key = `${one.check}|${one.file}|${one.line}`; if (one.check !== "secrets") return true; if (seen.has(key)) return false; seen.add(key); return true; });
  if (place && map?.className === "DataModel") {
    // scripts in the finished place that come from none of the files: they arrived inside a model
    const known = new Set();
    const walk = (node, at) => { const here = node.className === "DataModel" ? "" : at ? `${at}.${node.name}` : node.name; if ((node.filePaths ?? []).some((file) => /\.luau?$/.test(file))) known.add(here); for (const kid of node.children ?? []) walk(kid, here); };
    walk(map, "");
    for (const thing of place.things) {
      if (!["Script", "LocalScript", "ModuleScript"].includes(thing.cls) || known.has(thing.path())) continue;
      once.push(finding("script-in-model", { file: null, path: thing.path(), say: `${thing.path()} is a ${thing.cls} that stands in none of your files.` }));
    }
  }
  if (place) for (const thing of place.things) if (ADMIN.test(thing.name) && !thing.cls.startsWith("Text")) once.push(finding("extra-admin", { path: thing.path(), say: `${thing.path()} is an admin module of somebody else.` }));
  return once;
}
