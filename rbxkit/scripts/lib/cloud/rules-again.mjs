// Reads the official pages again and compares every fact of data/platform-rules.json with them ("rbx ship rules").
// Only the documentation is read by machine (create.roblox.com/docs exists for assistants, each page also as .md). Help pages, terms and
// the forum are left to the person: the first two refuse robots, and the kit takes a refusal as a refusal.
import { setTimeout as sleep } from "node:timers/promises";
import { env } from "node:process";
import { openRules } from "./rules.mjs";

const DOCS = /^https:\/\/create\.roblox\.com\/docs\//;

// The same smoothing for the page and for the sentence: links, pictures, marks and special letters do not count.
export const plainText = (text) => text
  .replace(/!\[[^\]]*\]\([^)]*\)/g, " ").replace(/\[([^\]]*)\]\([^)]*\)/g, "$1").replace(/`(?:Class|Enum|Datatype|Global)\.([^`|]+)(\|[^`]*)?`/g, "$1")
  .replace(/<[^>]+>/g, " ").replace(/\*\*|`/g, "").replace(/&nbsp;|\u00A0/g, " ").replace(/[’‘]/g, "'").replace(/[“”]/g, '"').replace(/⟩/g, ">").replace(/\s+/g, " ");

export async function readAgain(ctx, { fetch: get = fetch, pause = 250 } = {}) {
  const { file } = openRules(ctx.kit.root), pages = new Map(), rows = [];
  let byHand = 0;
  for (const [id, rule] of Object.entries(file.rules)) {
    if (!DOCS.test(rule.link) || !rule.quote) { byHand++; continue; }
    const link = rule.link.replace(/#.*$/, "");
    if (!pages.has(link)) pages.set(link, []);
    pages.get(link).push({ id, rule });
  }
  const base = env.RBXKIT_DOCS_BASE; // only for tests
  for (const [link, facts] of pages) {
    let text = null, day = null;
    try {
      const answer = await get(`${base ? link.replace("https://create.roblox.com", base) : link}.md`, { signal: AbortSignal.timeout(20_000), headers: { "user-agent": `rbxkit/${ctx.kit.version}` } });
      if (answer.ok) { const raw = await answer.text(); text = plainText(raw); day = /last_updated: (\d{4}-\d\d-\d\d)/.exec(raw)?.[1] ?? null; }
    } catch { /* counted below */ }
    for (const { id, rule } of facts) rows.push(text === null ? { id, state: "missing", say: "the page did not answer.", link } : text.includes(plainText(rule.quote).trim()) ? { id, state: "ok", say: rule.say, link, page: day } : { id, state: "changed", say: `"${rule.quote.slice(0, 160)}" is not on the page of ${day ?? "today"}.`, link, page: day });
    if (!base) await sleep(pause); // one page after the other, never a rush
  }
  const count = (state) => rows.filter((row) => row.state === state).length;
  return { rows, same: count("ok"), changed: count("changed"), missing: new Set(rows.filter((row) => row.state === "missing").map((row) => row.link)).size, byHand, pages: pages.size };
}
