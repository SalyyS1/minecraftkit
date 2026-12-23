// The dated facts of data/platform-rules.json, for commands and checks. Nothing about Roblox is written into code or texts from memory.
//   const rules = openRules(ctx.kit.root)
//   rules.value("page.genre-days")   -> 30
//   rules.say("page.genre-days")     -> "The genre can be changed once in 30 days."
//   rules.cite("page.genre-days")    -> the sentence with page, date and how sure it is
import { join } from "node:path";
import { readJson } from "../core/files.mjs";

const open = new Map();
const DOUBT = { compare: "compare in a browser before you rely on it", reported: "only reported by users, not official", tried: "tried by us on that day", data: "numbers of an independent party" };

export function openRules(root) {
  if (open.has(root)) return open.get(root);
  const file = readJson(join(root, "data", "platform-rules.json"));
  const get = (id) => {
    const rule = file.rules[id];
    if (!rule) throw new Error(`data/platform-rules.json has no fact "${id}"`);
    return rule;
  };
  const rules = {
    file, get,
    value: (id) => get(id).value,
    say: (id) => get(id).say,
    link: (id) => get(id).link,
    cite: (id) => { const rule = get(id); return `${rule.say} (${rule.link}, page of ${rule.page ?? rule.read}, read ${rule.read}${DOUBT[rule.sure] ? "; " + DOUBT[rule.sure] : ""})`; },
    // Dates that break games: those still ahead, and those that have passed.
    dates(now = new Date()) {
      const list = Object.entries(file.rules).filter(([, rule]) => rule.until).map(([id, rule]) => ({ id, day: rule.until, say: rule.say, link: rule.link, passed: new Date(rule.until) <= now }));
      return list.sort((a, b) => (a.day < b.day ? -1 : 1));
    },
  };
  open.set(root, rules);
  return rules;
}
