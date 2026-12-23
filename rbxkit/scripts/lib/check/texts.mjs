// Collects what a player can read: texts in the code, on signs and buttons in the place, the title of the game.
//   { text, kind, file, line, path }     kind: title, say (a sentence on the screen), name (of a thing), sign, prompt
// A value inside a text stands as "\uFFFC", so that `You need {price} coins` stays one sentence.
import { bare, dotted } from "./luau/know.mjs";
import { requiredName } from "./messages.mjs";

const PROPERTIES = new Set(["Text", "PlaceholderText", "ActionText", "ObjectText", "DisplayName"]);
const SAY = new Set(["text", "title", "subtitle", "label", "about", "description", "desc", "message", "say", "hint", "tip", "caption", "question", "yes", "no", "headline", "body", "greeting", "goal", "task", "reason", "placeholder", "button", "line", "why", "intro", "note"]);
const LISTS = new Set(["lines", "says", "texts", "tips", "hints", "messages", "dialog", "dialogue", "greetings", "goodbye", "steps"]);
const NAMES = new Set(["name", "displayname", "shownname", "item"]);
const CALLS = /(^|\.)(toast|notify|notice|announce|say|tell|hint|showText|ask|setText|prompt)$/i;

export const VALUE = "\uFFFC";

export function textOf(node) {
  node = bare(node);
  if (!node) return null;
  if (node.t === "Str") return node.value;
  if (node.t === "Interp") return node.strings.join(VALUE);
  if (node.t === "Bin" && node.op === "..") {
    const a = textOf(node.a), b = textOf(node.b);
    return a === null && b === null ? null : `${a ?? VALUE}${b ?? VALUE}`;
  }
  return null;
}

// if a then "Owned" else "Buy"  and  a or "Buy": every text it can become
function* choices(node) {
  node = bare(node);
  if (!node) return;
  if (node.t === "IfExpr") {
    for (const clause of node.clauses) yield* choices(clause.value);
    yield* choices(node.orelse);
  } else if (node.t === "Bin" && ["and", "or"].includes(node.op)) (yield* choices(node.a)), yield* choices(node.b);
  else if (textOf(node) !== null) yield node;
}

function inCode(unit, lists, out) {
  const { code } = unit;
  const add = (node, kind) => {
    for (const one of choices(node)) {
      const text = textOf(one).replace(/<\/?[a-z][^<>]{0,120}>/g, "");
      if (text.replaceAll(VALUE, "").trim()) out.push({ text, kind, file: unit.file, line: one.line, unit });
    }
  };
  for (const assign of code.all("Assign")) assign.targets.forEach((target, i) => target.t === "Member" && PROPERTIES.has(target.name) && assign.values[i] && add(assign.values[i], "say"));
  for (const table of code.all("Table")) {
    for (const item of table.items) {
      if (item.kind !== "name") continue;
      const key = item.name, small = key.toLowerCase();
      if (PROPERTIES.has(key) || (SAY.has(small) && key !== "Title".toUpperCase())) add(item.value, "say");
      // name = "Sea Boots" is shown to people, Name = "ShopGui" and name = "shop_gui" are not
      // names in a world script are names of parts
      else if (NAMES.has(small) && !unit.tool && key !== "Name" && bare(item.value)?.t === "Str" && /^[A-Z].*[a-z]/.test(item.value.value) && !/^[A-Z][a-z]+([A-Z][a-z]+)+$/.test(item.value.value)) add(item.value, "name");
      else if (LISTS.has(small) && bare(item.value)?.t === "Table") for (const line of bare(item.value).items) if (line.kind === "item") add(line.value, "say");
    }
  }
  for (const call of code.all("Call")) {
    const name = call.method ?? dotted(call.fn) ?? "";
    if (CALLS.test(name) || name === "DisplaySystemMessage") for (const arg of call.args) if (["Str", "Interp"].includes(bare(arg)?.t)) add(arg, "say");
    if (/^(send|sendAll|sendNear)$/.test(call.method ?? "") && call.obj.t === "Member" && call.obj.obj.t === "Name") {
      const list = lists.find((one) => one.name === requiredName(call.obj.obj.decl?.init, code)), line = list?.lines.get(call.obj.name);
      const from = call.method === "send" && line?.from === "server" ? 1 : call.method === "sendNear" ? 2 : 0;
      line?.args?.forEach((arg, i) => (arg.inner ?? arg.kind) === "text" && call.args[from + i] && add(call.args[from + i], "say"));
    }
  }
}

function inPlace(place, api, out) {
  for (const thing of place.things) {
    const add = (value, kind) => {
      const text = String(value ?? "").trim();
      if (text) out.push({ text: text.replace(/<[^<>]{1,80}>/g, ""), kind, file: null, line: null, path: thing.path() });
    };
    if (["TextLabel", "TextButton", "TextBox"].includes(thing.cls)) {
      add(thing.get("Text"), "sign");
      if (thing.cls === "TextBox") add(thing.get("PlaceholderText"), "sign");
    } else if (thing.cls === "ProximityPrompt") add(thing.get("ActionText"), "prompt"), add(thing.get("ObjectText"), "prompt");
    else if (thing.cls === "Humanoid" && thing.has("DisplayName")) add(thing.get("DisplayName"), "name");
  }
}

export function collectTexts({ units, lists = [], place = null, config = null, api }) {
  const out = [];
  if (config?.title) out.push({ text: String(config.title), kind: "title", file: "rbxkit.json", line: null });
  for (const unit of units) if (!unit.foreign && !unit.kit && !unit.test && unit.code) inCode(unit, lists, out);
  if (place) inPlace(place, api, out);
  // the same words made by a world script and found again in the place count once, with the file
  const known = new Set(out.filter((one) => one.file).map((one) => one.text.trim()));
  return out.filter((one) => one.file || !known.has(one.text.trim()));
}
