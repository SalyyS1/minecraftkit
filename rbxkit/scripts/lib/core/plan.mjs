// The day plan (data/day-plan.json) with its stations, and the small PROGRESS.md in the project that the assistant keeps.
//   PROGRESS.md needs only one line to work:  Day: 4      Everything else in it is for people.
//   A game with cards goes by stations instead:   ## Shown   - action: Lan played nine times and said "again" (2026-12-24)
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { readJson } from "./files.mjs";

export const readPlan = (kitRoot) => readJson(join(kitRoot, "data", "day-plan.json"));

export const STATIONS = ["picture", "action", "first set", "corner", "sets", "numbers", "show"];
const STATION = new RegExp(`^\\s*[-*]\\s*(?:\\[x\\]\\s*)?(${STATIONS.join("|")})\\s*:\\s*\\S`, "i");

// -> { there, day, size, shown: Set of days, stations: Set of names, open: [text] }
export function readProgress(root) {
  const path = join(root, "PROGRESS.md");
  if (!existsSync(path)) return { there: false, day: 0, size: "normal", shown: new Set(), stations: new Set(), open: [] };
  const text = readFileSync(path, "utf8"), found = { there: true, day: 0, size: "normal", shown: new Set(), stations: new Set(), open: [] };
  let part = "";
  for (const line of text.split(/\r?\n/)) {
    const head = /^#+\s*(.+?)\s*$/.exec(line);
    if (head) { part = head[1].toLowerCase(); continue; }
    const day = /^\W*day\W+(\d+)/i.exec(line), size = /^\W*size\W+(small|normal|large)\b/i.exec(line);
    if (part.startsWith("shown") && STATION.test(line)) found.stations.add(STATION.exec(line)[1].toLowerCase());
    else if (part.startsWith("shown")) { const one = /^\s*[-*]\s*(?:\[x\]\s*)?day\s+(\d+)(?:\s*(?:to|-)\s*(\d+))?/i.exec(line); if (one) for (let d = Number(one[1]); d <= Number(one[2] ?? one[1]); d++) found.shown.add(d); }
    else if (part.startsWith("open")) { const one = /^\s*[-*]\s*(?:\[ \]\s*)?(.+)$/.exec(line); if (one && !/^\[x\]/i.test(one[1]) && !/^\(?(nothing|none|-)\)?\.?$/i.test(one[1].trim())) found.open.push(one[1].trim()); }
    else if (day) found.day = Number(day[1]);
    else if (size) found.size = size[1].toLowerCase();
  }
  return found;
}

const last = (step) => step.to ?? step.day;
// The step of the plan a day belongs to; for a small game several steps are done in one sitting.
export function stepOf(plan, day, size = "normal") {
  const index = Math.max(0, plan.days.findIndex((step) => day <= last(step))), step = plan.days[day > last(plan.days.at(-1)) ? plan.days.length - 1 : index];
  const join = (plan.sizes[size]?.join ?? []).find(([from, to]) => day >= from && day <= to);
  const together = join ? plan.days.filter((one) => one.day >= join[0] && last(one) <= join[1]) : [step];
  const next = plan.days.find((one) => one.day > last(together.at(-1)));
  return { step, together, next, from: together[0].day, to: last(together.at(-1)) };
}

// Where a game with cards stands: the first station that nobody has shown yet.
export function stationOf(plan, shown) {
  const list = plan.stations, at = list.findIndex((one) => !shown.has(one.id)), station = at < 0 ? list.at(-1) : list[at];
  return { station, next: at < 0 ? null : list[at + 1] ?? null, done: at < 0, days: plan.days.filter((day) => day.station === station.id) };
}
