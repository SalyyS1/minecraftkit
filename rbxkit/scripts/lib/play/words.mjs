// The words of the report: short lines for the assistant, and three honest lists: played, only calculated, please look yourself.
import { sentence } from "./story.mjs";

const TITLES = { start: "Start", newcomer: "Newcomer", forger: "Cheater", abilities: "Abilities", returner: "Comes back", crowd: "Many at once", characters: "Characters", pictures: "Pictures", balance: "Balance" };
export const title = (group) => TITLES[group] ?? group;
const MARK = { ok: "ok", bad: "BAD", look: "look", skipped: "skipped" };

export const rowLine = (row) => `${MARK[row.state].padEnd(8)}${row.say}${row.file ? ` [${row.file}${row.line ? `:${row.line}` : ""}]` : ""}${row.spot ? ` [near ${row.spot.map((v) => Math.round(v)).join(", ")}]` : ""}${row.object ? ` [${row.object.replace(/^Players\.\w+\./, "")}]` : ""}${row.state !== "ok" && row.do ? ` ${row.do}` : ""}`;

// Everything that is not fine in full, what is fine in one line per group.
export function overview(report) {
  const lines = [], groups = [...new Set(report.rows.map((row) => row.group))];
  const best = report.visits.find((story) => story.reward && !story.broken) ?? report.visits[0];
  if (best) lines.push(`A newcomer: ${sentence(best)}`);
  for (const group of groups) {
    const rows = report.rows.filter((row) => row.group === group), loud = rows.filter((row) => row.state !== "ok"), fine = rows.length - loud.length;
    lines.push(`${title(group)}: ${fine} fine${loud.length ? `, ${loud.length} to look at` : ""}`);
    for (const row of group === "characters" || group === "abilities" ? rows : loud) lines.push("  " + rowLine(row));
  }
  const bad = report.rows.filter((row) => row.state === "bad").length;
  lines.push(bad ? `${bad} ${bad === 1 ? "fault" : "faults"} in ${report.seconds} s. Repair, then rbx play --fast.` : `No fault found in ${report.seconds} s. That is not "no fault": no person has played yet.`);
  lines.push(`Played: ${report.lists.played.join("; ") || "nothing"}.`);
  if (report.lists.calculated.length) lines.push(`Only calculated${report.engine === "r-engine" ? "" : " (server scripts with stand-ins for Roblox)"}: ${report.lists.calculated.join("; ")}.`);
  lines.push(`Please look yourself: ${report.lists.yourself.join("; ")}.`);
  lines.push("Page: out/play/index.html");
  return lines;
}

export function threeLists(played, { engine, pictures }) {
  const groups = new Set(played.rows.filter((row) => row.state !== "skipped").map((row) => row.group)), list = { played: [], calculated: [], yourself: [] };
  const put = (group, words) => groups.has(group) && (engine ? list.played : list.calculated).push(words);
  put("start", engine ? "server and player start" : "the server starts");
  if (groups.has("newcomer")) (engine ? list.played : list.calculated).push(`${played.stories.length || "some"} newcomers walk, press and buy with real physics`);
  put("forger", "forged messages, touches and prompts");
  put("abilities", "every ability: rightly, too early, without the thing, forged, with a second player who watches");
  put("returner", "leaving, coming back, another server, a failing data store");
  put("crowd", "many players at once on one server");
  if (groups.has("characters")) list.played.push("four characters and two friends");
  if (groups.has("crowd")) list.calculated.push("script time per step (the test engine's own measure) and bytes per message (estimated)");
  const unknown = [...new Set(Object.values(played.raw).flatMap((result) => (result?.unknown ?? []).map((row) => row.member)))];
  if (unknown.length) list.calculated.push(`what depends on ${unknown.slice(0, 4).join(", ")}: the test engine does not know it`);
  if (!pictures.length) list.yourself.push("how it looks (rbx look)");
  list.yourself.push("how it feels in the hand", "sound", "a real phone with thumbs", "a controller", "a purchase with real Robux");
  return list;
}
