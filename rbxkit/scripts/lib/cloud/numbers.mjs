// The numbers of a small game: what is read, how sure a small number can be, and which one step is the weakest.
//   const read = await fromRoblox(cloud, universe, { days: 14 })       -> { newcomers, players, values: { next-day: 0.09, ... }, bands, trouble }
//   const read = fromTable(text, { as })                                -> the same from a .csv file that the person saved in Creator Hub
//   const verdict = weakest(read, rules)                                -> { state: "early" | "weak" | "fine", id, say, change }
// Names of the numbers: https://create.roblox.com/docs/cloud/guides/analytics/metrics (page of 18 December 2026). Bands: data/platform-rules.json.

// id, name at Roblox, what it is, from how many newcomers on it says something (our own line: below it chance is larger than any difference).
export const VALUES = {
  "gone-60": { metric: "RFYDuration0To60", title: "gone within 60 seconds", from: 100, kind: "share", less: true, words: /0\s*[-–]\s*60\s*s|bounce.*0/i },
  "gone-180": { metric: "RFYDuration61To180", title: "gone after 61 to 180 seconds", from: 100, kind: "share", less: true, words: /61\s*[-–]\s*180/i },
  minutes: { metric: "AverageSessionLengthMinutes", title: "minutes for one visit", from: 100, kind: "minutes", words: /session\s*(time|length)/i },
  "next-day": { metric: "ForwardD1Retention", title: "back on the next day", from: 200, kind: "share", words: /day\s*1\b|\bd1\b|next day/i },
  "next-week": { metric: "ForwardD7Retention", title: "back after a week", from: 500, kind: "share", words: /day\s*7\b|\bd7\b/i },
  payers: { metric: "PayingUsersCVR", title: "bought something that day", from: 300, kind: "share", words: /payer|paying|conversion/i },
  click: { metric: "RFYPlayThroughRate", title: "started after seeing the picture on the home page", from: 100, kind: "share", words: /play.?through/i },
  crashes: { metric: "ClientCrashRate15m", title: "visits that crash", from: 50, kind: "share", less: true, words: /crash/i },
};
export const ORDER = ["crashes", "gone-60", "gone-180", "minutes", "next-day", "next-week", "payers"];

const day = (time) => new Date(time).toISOString().slice(0, 10);

async function query(cloud, universe, body) {
  const send = { right: "universe.analytics:read", game: universe, what: `the numbers of the game ${universe}`, safe: true };
  let answer = await cloud.send("POST", `/analytics-query-api/v1/universes/${universe}/metrics`, { json: body, ...send });
  if (answer.done === false && answer.path) answer = await cloud.poll(`/analytics-query-api/${answer.path}`, (one) => one.done, { ...send, limit: 90 });
  if (answer.error) throw Object.assign(new Error(answer.error.message), { cloud: true, code: answer.error.code });
  return answer.response?.values ?? [];
}
const pointsOf = (series) => (series ?? []).flatMap((one) => (one.dataPoints ?? []).filter((point) => Number.isFinite(point.value) && point.status !== "NotStatisticallySignificant").map((point) => ({ time: point.time, value: point.value, name: one.breakdowns?.[0]?.value ?? one.breakdowns?.[0] ?? "" })));

// Averages of the days, each day as heavy as the people who were there. A day without people counts nothing.
function mean(points, people) {
  let sum = 0, all = 0;
  for (const { time, value } of points) { const weight = people?.get(day(time)) ?? 1; sum += value * weight; all += weight; }
  return all > 0 ? sum / all : null;
}

export async function fromRoblox(cloud, universe, { days = 14, now = Date.now() } = {}) {
  const end = new Date(Math.floor(now / 86_400_000) * 86_400_000), start = new Date(end.getTime() - days * 86_400_000), span = { granularity: "OneDay", startTime: start.toISOString(), endTime: end.toISOString() }, read = { from: day(start), to: day(end.getTime() - 1), days, source: "Roblox", values: {}, bands: {}, trouble: [] };
  const all = pointsOf(await query(cloud, universe, { metric: "DailyActiveUsers", ...span, breakdown: ["IsNewUser"] }));
  const fresh = all.filter((one) => /^(true|new|yes|1)/i.test(String(one.name))), perDay = new Map(), newPerDay = new Map();
  for (const one of all) perDay.set(day(one.time), (perDay.get(day(one.time)) ?? 0) + one.value);
  for (const one of fresh) newPerDay.set(day(one.time), (newPerDay.get(day(one.time)) ?? 0) + one.value);
  read.newcomers = Math.round([...newPerDay.values()].reduce((sum, v) => sum + v, 0));
  read.players = Math.round([...perDay.values()].reduce((sum, v) => sum + v, 0)); // people a day, added up over the days
  read.busiest = Math.round(Math.max(0, ...perDay.values()));
  for (const [id, one] of Object.entries(VALUES)) {
    try { const value = mean(pointsOf(await query(cloud, universe, { metric: one.metric, ...span })), ["next-day", "next-week", "gone-60", "gone-180"].includes(id) ? newPerDay : perDay); if (value !== null) read.values[id] = value; }
    catch (error) { if (!error.cloud) throw error; read.trouble.push(`${one.title}: ${error.message}`); if (error.status === 401 || error.status === 403) break; }
  }
  // The band of similar games, as Creator Hub shows it. The call is experimental: when it fails, the open report stands in.
  for (const id of ["next-day", "next-week", "minutes"]) {
    try {
      const answer = await cloud.send("POST", `/analytics-benchmark/v1/universes/${universe}/benchmarks`, { json: { metric: VALUES[id].metric, startTime: span.startTime, endTime: new Date(end.getTime() - 86_400_000).toISOString(), percentiles: [10, 50, 90] }, right: "universe.analytics:read", game: universe, what: "the comparison", safe: true });
      const band = {};
      for (const series of answer.result?.values ?? []) { const points = (series.dataPoints ?? []).filter((one) => Number.isFinite(one.value)); if (points.length) band[series.breakdownValue?.[0]?.value] = points.reduce((sum, one) => sum + one.value, 0) / points.length; }
      if (band["50"] !== undefined) read.bands[id] = { low: band["10"], middle: band["50"], best: band["90"], of: "similar games, from Roblox" };
    } catch (error) { if (!error.cloud) throw error; break; }
  }
  return read;
}

// A table that was saved with the export button of a chart. Its exact form stands on no page, so nearly everything is accepted:
// comma, semicolon or tab, "10.3%" or 0.103 or 10,3, one or several columns with numbers.
export function fromTable(text, { as = null, newcomers = null } = {}) {
  const lines = text.replace(/^\uFEFF/, "").split(/\r?\n/).filter((line) => line.trim()), sign = [",", ";", "\t"].map((one) => [one, (lines[0]?.split(one).length ?? 0) + (lines[1]?.split(one).length ?? 0)]).sort((a, b) => b[1] - a[1])[0][0];
  const cells = (line) => { const out = []; let now = "", quoted = false; for (const c of line) { if (c === '"') quoted = !quoted; else if (c === sign && !quoted) out.push(now.trim()), (now = ""); else now += c; } out.push(now.trim()); return out; };
  const table = lines.map(cells), isDay = (cell) => /^\d{4}-\d\d-\d\d|^\d{1,2}[./]\d{1,2}[./]\d{2,4}|^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d/.test(cell ?? ""), first = table.findIndex((row) => row.some(isDay));
  if (first < 0) return { trouble: "There is no column with days in this file." };
  const heads = first > 0 ? table[first - 1] : [], rows = table.slice(first), at = rows[0].findIndex(isDay), number = (cell) => {
    let s = String(cell ?? "").replace(/\s/g, "");
    const share = s.endsWith("%");
    s = s.replace("%", "");
    if (/^-?[1-9]\d{0,2}(,\d{3})+(\.\d+)?$/.test(s)) s = s.replaceAll(",", ""); // 1,030 is a thousand and thirty; 0,103 and 7,4 are parts
    const v = Number(s.replace(",", "."));
    return s === "" || Number.isNaN(v) ? null : share ? v / 100 : v;
  };
  const read = { source: "a table from Creator Hub", values: {}, bands: {}, trouble: [], newcomers }, days = rows.map((row) => row[at]), title = first > 1 ? table.slice(0, first - 1).flat().join(" ") : "";
  read.from = days[0], read.to = days.at(-1), read.days = days.length;
  for (let c = 0; c < rows[0].length; c++) {
    if (c === at) continue;
    const list = rows.map((row) => number(row[c])).filter((v) => v !== null), name = `${heads[c] ?? ""} ${title}`;
    if (list.length === 0) continue;
    const id = as && Object.keys(read.values).length === 0 ? as : Object.keys(VALUES).find((one) => VALUES[one].words.test(name)) ?? null;
    if (/new\s*user|newcomer/i.test(name) && !id) { read.newcomers ??= Math.round(list.reduce((sum, v) => sum + v, 0)); continue; }
    if (/active\s*user|\bdau\b/i.test(name) && !id) { read.players = Math.round(list.reduce((sum, v) => sum + v, 0)); continue; }
    if (!id || read.values[id] !== undefined) continue;
    let value = list.reduce((sum, v) => sum + v, 0) / list.length;
    if (VALUES[id].kind === "share" && Math.max(...list) > 1) value /= 100; // 10.3 without a sign means percent
    read.values[id] = value;
  }
  if (Object.keys(read.values).length === 0 && !read.players && read.newcomers === null) read.trouble.push(`The kit does not recognize what the columns mean (${heads.filter(Boolean).join(", ") || "they have no names"}).`);
  return read;
}

// Between which two values the truth lies in 19 of 20 cases, when `share` of `count` people did something (Wilson).
export function between(share, count) {
  if (!count) return [0, 1];
  const z = 1.96, n = count, a = share + (z * z) / (2 * n), b = z * Math.sqrt((share * (1 - share)) / n + (z * z) / (4 * n * n)), c = 1 + (z * z) / n;
  return [Math.max(0, (a - b) / c), Math.min(1, (a + b) / c)];
}

export function bandOf(id, read, rules) {
  if (read.bands[id]) return read.bands[id];
  const take = (rule, k = 1) => { const v = rules.value(rule); return { low: v.low * k, middle: v.middle * k, best: (v.best ?? v.high ?? v.middle * 1.5) * k, of: "of the most played games", link: rules.link(rule) }; };
  return id === "next-day" ? take("numbers.next-day", 0.01) : id === "next-week" ? take("numbers.next-week", 0.01) : id === "minutes" ? take("numbers.session") : null;
}

// One weak step and one change. The order is the order of a visit: nobody comes back who left in the first minute.
// The lines 40 %, 50 %, 5 % and 1 % come from the reading aid of our research (reports of makers and the report of GameAnalytics), not from Roblox.
export function weakest(read, rules) {
  const v = read.values, n = read.newcomers, known = Object.keys(v), enough = (id) => n === null || n === undefined || n >= VALUES[id].from;
  if (!known.length) return { state: "early", say: read.players ? "There are players, but no numbers about their visits yet." : "Nobody has played it yet, or the numbers are not there yet. They come one to two days later." };
  if (n !== null && n !== undefined && n < 100) return { state: "early", say: `Too early: ${n} new players. Below 100 every number is mostly chance. Two or three friends who left early would turn everything around.` };
  const sure = (id, line, less) => { if (v[id] === undefined || !enough(id)) return false; const [lo, hi] = VALUES[id].kind === "share" && n ? between(v[id], n) : [v[id], v[id]]; return less ? hi < line : lo > line; }; // the whole range lies beyond the line
  const left = (v["gone-60"] ?? 0) + (v["gone-180"] ?? 0), crash = Number(String(rules.value("speed.crashes")).split("-").pop()) / 100;
  if (v.crashes > crash && enough("crashes")) return weak("crashes", `${pc(v.crashes)} of the visits crash. ${rules.say("speed.crashes")}`, "Look at memory first: Creator Hub > the game > Analytics > Performance, by device. Fewer different pictures and meshes, smaller pictures. Nothing else is worth a change before this.");
  if (sure("gone-60", 0.4) || sure("gone-60", 0.3)) return weak("gone-60", `${pc(v["gone-60"])} leave within the first minute. ${rules.say("found.leave-soon")}`, "Join on a phone with a new account and a clock. Usual causes: long loading, a window that covers the screen, nothing to do, or a picture that promised something else. Take the first window away and put the first reward into the first 30 seconds.");
  if (left > 0.5 && enough("gone-180")) return weak("gone-180", `Half of them (${pc(left)}) are gone after three minutes. They understood it and were not moved.`, "Make the main action feel better before adding anything: sound, a small jump of the number, a second goal that can be seen from the start.");
  if (v.minutes !== undefined && v.minutes < 5 && enough("minutes")) return weak("minutes", `One visit lasts ${v.minutes.toFixed(1)} minutes.`, "Look at the steps of the first ten minutes (Creator Hub > the game > Analytics > Funnels) and repair the door at which most people stop. One door, not three.");
  if (sure("next-day", 0.05, true) || (v["next-day"] !== undefined && v["next-day"] < 0.05 && enough("next-day") && between(v["next-day"], n || 1000)[1] < 0.09)) return weak("next-day", `${pc(v["next-day"])} come back the next day. Nice, but finished after one visit.`, "Give one reason for tomorrow that the player sees before leaving: something that grows meanwhile, a promise with a time, a friend who waits.");
  if (sure("next-week", 0.01, true)) return weak("next-week", `${pc(v["next-week"])} come back after a week. The start is good, then there is nothing left to do.`, "A second thing to grow that takes a week, and the first update with a date on the page.");
  if (v["next-day"] >= 0.12 && v.payers !== undefined && v.payers < 0.005 && enough("payers")) return weak("payers", `People come back (${pc(v["next-day"])} the next day) and hardly anybody buys (${pc(v.payers)}). That is healthy.`, "Two or three small, honest offers: one for looks, one for comfort. Never power, never a window that opens by itself.");
  const thin = ORDER.filter((id) => v[id] !== undefined && !enough(id));
  return { state: "fine", say: thin.length === known.filter((id) => ORDER.includes(id)).length ? `Nothing can be said yet: ${n} new players are too few for these numbers.` : "No step is clearly weak.", change: "Watch two new players without helping them, and repair what makes them stop. Then make the next small update." };
  function weak(id, say, change) { return { state: "weak", id, say, change }; }
}
export const pc = (share) => `${(share * 100).toFixed(share < 0.1 ? 1 : 0)} %`;
export const shown = (id, value) => (VALUES[id].kind === "share" ? pc(value) : `${value.toFixed(1)} minutes`);
