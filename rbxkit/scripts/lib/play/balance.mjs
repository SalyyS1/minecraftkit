// The numbers of a game as somebody meets them: how long until each thing can be bought, where nobody can go on, when everything is over.
// Everything in here is calculation: prices from the tables, income from what the test players really earned (rbx play) or from the coins
// of the world. No Roblox, no files: tables go in, sentences come out.
//	const goods = goodsOf(modules), plan = { money: 0, income: 1.2, steps: goods.steps }
//	walk(plan, PLAYERS[1])  ->  [{ id, price, at, waited, day }]        propose(plan, { hours: 10 })  ->  new prices
// Aims, with their source: open games that were read price by price (research, 23 December 2026): the next thing costs 2.7 to 3.5 times the
// last one (Card Factory 2.7, Miner's Haven 2.8, Throw Treats 3.4, Deliver a Parcel 2.7), the next level of an upgrade 1.15 to 1.28 times
// (Slime Factory). The first purchase belongs before the 180th second: https://create.roblox.com/docs/discovery counts who leaves by then.
export const AIMS = { first: [90, 180], early: [240, 480], late: [900, 2400], thing: [1.8, 4.5], upgrade: [1.07, 1.45], over: 3600 };
export const PLAYERS = [
  { id: "child", name: "a child, 10 minutes a day", rate: 0.6, day: 600 },
  { id: "usual", name: "a usual player, 25 minutes a day", rate: 1, day: 1500 },
  { id: "eager", name: "an eager player, 90 minutes a day", rate: 1.35, day: 5400 },
];

const PRICE = ["price", "cost", "costs"], GROWTH = ["growth", "factor", "priceGrowth", "costGrowth"], MOST = ["most", "levels", "maxLevel", "max"], ADDS = ["adds", "income", "perSecond", "earns"], TIMES = ["times", "multiplier", "incomeTimes", "boost"], CHANCE = ["chance", "weight"];
const pick = (row, names) => { for (const name of names) if (typeof row?.[name] === "number" && Number.isFinite(row[name])) return row[name]; return undefined; };
const table = (value) => value !== null && typeof value === "object";
const label = (row, key) => String(row.name ?? row.title ?? row.id ?? key);

// Every list whose members have a price: things to buy. A row with a price and a growth is an upgrade with many levels.
export function goodsOf(modules) {
  const steps = [], rolls = [], seen = new Set();
  const look = (value, path, depth) => {
    if (!table(value) || depth > 5 || seen.has(value)) return;
    seen.add(value);
    const members = Object.entries(value).filter(([, member]) => table(member)), chances = members.filter(([, member]) => pick(member, CHANCE) !== undefined && pick(member, PRICE) === undefined);
    for (const [key, row] of [["", value], ...members]) {
      const price = pick(row, PRICE), growth = pick(row, GROWTH);
      if (price === undefined || price < 0 || (key === "" && path.depth > 0)) continue;
      const currency = typeof row.currency === "string" ? row.currency : null, robux = /robux/i.test(currency ?? "") || typeof row.product === "number" || typeof row.pass === "number";
      if (robux) continue;
      const base = { id: String(row.id ?? key ?? path.name), name: label(row, key || path.name), file: path.file, group: `${path.file} ${path.name}`, currency, adds: pick(row, ADDS), times: pick(row, TIMES) };
      if (growth !== undefined && growth > 1) for (let level = 1; level <= Math.min(200, pick(row, MOST) ?? 25); level++) steps.push({ ...base, id: `${base.id} ${level}`, name: `${base.name}, level ${level}`, price: Math.round(price * growth ** (level - 1)), upgrade: base.id, growth });
      else steps.push({ ...base, price });
    }
    if (chances.length >= 2) rolls.push({ file: path.file, name: path.name, price: pick(value, PRICE), rows: chances.map(([key, row]) => ({ name: label(row, key), weight: pick(row, CHANCE) })) });
    for (const [key, member] of members) look(member, { file: path.file, name: /^(\d+|rows|list|items|chances|loot|drops|entries|rewards|pets)$/i.test(key) ? path.name : key, depth: path.depth + 1 }, depth + 1);
  };
  for (const module of modules) look(module.value, { file: module.path, name: module.name, depth: 0 }, 0);
  return { steps: steps.filter((step) => step.price > 0), free: steps.filter((step) => step.price === 0), rolls };
}

// What the coins of the world can give: every coin once, and again when Config says after how many seconds it comes back.
export function marksIncome(parts, modules) {
  const coins = (parts ?? []).filter((part) => part.tags?.includes("Coin"));
  if (coins.length === 0) return null;
  let back = null, pays = 1;
  for (const module of modules) for (const [key, value] of Object.entries(module.value ?? {})) if (typeof value === "number") {
    if (/^(return|respawn|back|again)(After|Time|Seconds)?$/i.test(key) && value > 1) back = value;
    if (/^(pays|value|worth)$/i.test(key)) pays = value;
  }
  const values = coins.map((part) => Number(part.attr?.Value) || pays), all = values.reduce((a, b) => a + b, 0), xs = coins.map((part) => part.c[0]), zs = coins.map((part) => part.c[2]);
  // a walk from coin to coin: the usual way through n points in an area is about 0.75 * root(n * area); 16 studs a second with looking around about 11
  const way = 0.75 * Math.sqrt(coins.length * Math.max(400, (Math.max(...xs) - Math.min(...xs) + 10) * (Math.max(...zs) - Math.min(...zs) + 10))), round = Math.max(way / 11, back ?? 0);
  return { count: coins.length, all, back, round: Math.round(way / 11), perSecond: back ? all / round : 0 };
}

// Lets one player buy the next thing as soon as he can. Gives a row per thing; ends early where he can never go on.
export function walk({ money = 0, income = 0, steps, away }, { rate = 1, day = Infinity } = {}, dice = null) {
  const rows = [];
  let purse = money, played = 0, today = 1, left = day, now = income;
  for (const step of steps) {
    let waited = 0;
    if (purse < step.price && now * rate <= 0) return { rows, stuck: step };
    while (purse < step.price) {
      const perSecond = now * rate * (dice ? dice() : 1), need = Math.min((step.price - purse) / perSecond, dice ? 60 : Infinity);
      const part = Math.min(need, left);
      purse += part * perSecond; played += part; waited += part; left -= part;
      if (left <= 1e-9) { today += 1; left = day; if (away) purse += Math.min(86400 - day, away.longest ?? 28800) * (away.share ?? 0) * now; }
      if (played > 5e6) return { rows, stuck: step };
    }
    purse = Math.max(0, purse - step.price);
    now = (now + (step.adds ?? 0)) * (step.times ?? 1);
    rows.push({ id: step.id, name: step.name, price: step.price, at: played, waited, day: today, income: now });
  }
  return { rows, stuck: null };
}

// Dice with a fixed seed: the income of a minute goes up and down by about a third.
export const luck = (seed) => { let at = (seed * 2654435761) >>> 0 || 1; const next = () => { at ^= at << 13; at >>>= 0; at ^= at >>> 17; at ^= at << 5; at >>>= 0; return at / 2 ** 32; }; return () => Math.exp(0.35 * Math.sqrt(-2 * Math.log(next() + 1e-9)) * Math.cos(2 * Math.PI * next())); };

export const span = (seconds) => { const s = Math.round(seconds); return s < 90 ? `${s} seconds` : s < 5400 ? `${Math.round(s / 60)} minutes` : s < 172800 ? `${Math.round(s / 360) / 10} hours` : `${Math.round(s / 8640) / 10} days`; };
const middle = (list) => { const sorted = [...list].sort((a, b) => a - b); return sorted.length ? sorted[Math.floor((sorted.length - 1) / 2)] : null; };
export const short = (value) => { for (const [size, letter] of [[1e15, "Qa"], [1e12, "T"], [1e9, "B"], [1e6, "M"], [1e4, "K"]]) if (value >= size) return `${Math.round((value / (letter === "K" ? 1e3 : size)) * 10) / 10}${letter}`; return String(Math.round(value * 100) / 100); };

// Numbers people like: 2439 becomes 2500.
export function pretty(value) {
  if (value < 20) return Math.max(1, Math.round(value));
  const step = 10 ** (Math.floor(Math.log10(value)) - 1), lead = value / step, round = lead < 20 ? 1 : lead < 50 ? 2.5 : 5;
  return Math.round(Math.round(lead / round) * round * step);
}

// New prices for a wanted length: the first thing after about 45 seconds, every wait a little longer than the one before, the last thing
// at the wanted hour. The order and what the things do to the income stay as they are.
export function propose({ money = 0, income, steps }, { hours = 5, first = 45 } = {}) {
  const n = steps.length, total = hours * 3600;
  if (n === 0 || !(income > 0)) return [];
  const sum = (r) => { let all = 0; for (let i = 0; i < n; i++) all += first * r ** i; return all; };
  let lo = 1, hi = 50;
  if (n * first < total) for (let i = 0; i < 60; i++) { const r = (lo + hi) / 2; if (sum(r) < total) lo = r; else hi = r; }
  let now = income, purse = money;
  return steps.map((step, i) => { const wait = first * lo ** i, price = pretty(wait * now + purse); purse = Math.max(0, purse + wait * now - price); now = (now + (step.adds ?? 0)) * (step.times ?? 1); return { id: step.id, name: step.name, old: step.price, price, waits: wait }; });
}

// How many steps does this length need, with something new every 2 to 3 minutes in the first half hour and every 8 minutes later?
export const needed = (hours) => Math.round(Math.min(hours * 3600, 1800) / 150 + Math.max(0, hours * 3600 - 1800) / 480);

// Turns everything into rows of the report.
export function balanceRows({ plan, goods, source, hours = 1 }) {
  const group = "balance", rows = [], { steps } = plan, row = (name, state, say, todo, more = {}) => rows.push({ group, name, state, say, ...(todo ? { do: todo } : {}), ...more });
  if (steps.length === 0) {
    row("nothing to buy", goods.rolls.length ? "ok" : "look", goods.rolls.length ? "No list with prices, only chances." : "There is nothing to buy: no table in Config or Content has a price.", "Right for a game of rounds. When the game gives money, it needs a use: things, upgrades, a way into the next place.");
  }
  const own = new Set(steps.filter((step) => step.currency).map((step) => step.currency));
  for (const currency of own) if (source.currency && currency !== source.currency) row("money without a source", "look", `Some things cost ${currency}, but the test players only earned ${source.currency}.`, `Where does ${currency} come from? Without a source these things can never be bought.`);
  if (steps.length > 0 && !(plan.income > 0) && !(plan.money >= steps[0].price)) row("nobody can go on", "bad", `Nothing gives money, so the first thing (${steps[0].name}, ${short(steps[0].price)}) can never be bought.`, "Give a way to earn that never ends: coins that come back, a job, a daily gift.");
  else if (steps.length > 0) {
    const usual = walk(plan, PLAYERS[1]), child = walk(plan, PLAYERS[0]), first = usual.rows[0], last = usual.rows.at(-1);
    if (usual.stuck) row("nobody can go on", "bad", `After ${last ? `"${last.name}"` : "the start"} nobody can go on: ${usual.stuck.name} for ${short(usual.stuck.price)} takes longer than a year of playing, or nothing earns money any more.`, "Give something that raises the income before this step, or lower the price.");
    if (first) row("first purchase", first.at <= AIMS.first[0] ? "ok" : first.at <= AIMS.first[1] ? "look" : "bad", `The first thing (${first.name}, ${short(first.price)}) after ${span(first.at)}, for a child after ${span(child.rows[0]?.at ?? Infinity)}.`, first.at > AIMS.first[0] ? "The first purchase belongs into the first minute and a half; 180 seconds is where the platform counts who has left." : "");
    const waits = usual.rows.map((one, i) => ({ ...one, before: i ? usual.rows[i - 1].name : "the start", limit: one.at < 1800 ? AIMS.early : AIMS.late })).slice(1);
    const long = waits.filter((one) => one.waited > one.limit[0]).sort((a, b) => b.waited / b.limit[1] - a.waited / a.limit[1]);
    if (long.length) row("long wait", long[0].waited > long[0].limit[1] ? "bad" : "look", `Between "${long[0].before}" and "${long[0].name}" nothing can be bought for ${span(long[0].waited)}${long.length > 1 ? `; ${long.length - 1} more waits are too long` : ""}.`, "Put something in between, or lower this price. In the first half hour something new every 2 to 3 minutes, later 3 to 10 minutes of income.");
    else if (waits.length) row("waits", "ok", `The longest wait between two things is ${span(Math.max(...waits.map((one) => one.waited)))}.`);
    const cheap = waits.filter((one) => one.waited < 3 && one.price > 0);
    if (cheap.length > 1 && cheap.length > waits.length / 4) row("too cheap", "look", `${cheap.length} things are bought without waiting (${cheap.slice(0, 3).map((one) => one.name).join(", ")}).`, "A thing one does not have to wait for is not felt.");
    if (last && !usual.stuck) {
      const days = `${last.day} day${last.day === 1 ? "" : "s"}`;
      row("everything bought", last.at < Math.min(AIMS.over, hours * 3600 * 0.7) ? (last.at < 900 ? "bad" : "look") : "ok", `After ${span(last.at)} of playing (${days}) a usual player owns everything there is to buy (${usual.rows.length} things).`, last.at < AIMS.over ? "Then there is no reason to come back. More things, levels, a new place, or a new start with a bonus." : "");
      const many = Array.from({ length: 60 }, (_, i) => walk(plan, PLAYERS[1], luck(i + 1)).rows.at(-1)?.at ?? Infinity).sort((a, b) => a - b);
      if (many[54] / many[5] > 1.6) row("luck", "look", `With bad luck the same way takes ${span(many[54])}, with good luck ${span(many[5])}.`);
    }
    // growth of prices, compared with real games
    const groups = new Map();
    for (const step of steps) { const key = step.upgrade ? `upgrade ${step.upgrade}` : step.group; if (!groups.has(key)) groups.set(key, []); groups.get(key).push(step); }
    for (const [key, list] of groups) {
      if (list.length < 3) continue;
      const sorted = list.map((step) => step.price).sort((a, b) => a - b), factor = middle(sorted.slice(1).map((price, i) => price / sorted[i])), upgrade = key.startsWith("upgrade "), [low, high] = upgrade ? AIMS.upgrade : AIMS.thing, where = upgrade ? list[0].name.replace(/, level 1$/, "") : key.replace(/^\S+ /, "");
      row("growth of prices", factor < low || factor > high ? "look" : "ok", `${where}: each ${upgrade ? "level" : "thing"} costs about ${Math.round(factor * 100) / 100} times the one before.`, factor < low ? `Real games take ${upgrade ? "1.15 to 1.28" : "2.7 to 3.5"}. With small steps everything is over soon and nothing feels big.` : factor > high ? `Real games take ${upgrade ? "1.15 to 1.28" : "2.7 to 3.5"}. Such steps need an income that grows just as fast.` : "", { file: list[0].file });
    }
  }
  for (const roll of goods.rolls) {
    const all = roll.rows.reduce((sum, one) => sum + one.weight, 0), rare = roll.rows.reduce((a, b) => (b.weight < a.weight ? b : a)), chance = rare.weight / all, tries = 1 / chance, unlucky = Math.log(0.1) / Math.log(1 - chance);
    const time = roll.price && plan.income > 0 ? `, ${span((tries * roll.price) / plan.income)} of playing` : "";
    row("rare things", unlucky > 300 && !roll.price ? "look" : "ok", `${roll.name}: ${rare.name} comes about once in ${short(tries)} tries${time}; one of ten players needs more than ${short(unlucky)}.`, unlucky > 300 ? "Protect against bad luck: raise the chance a little after each try without success, certain at a fixed number (Loot of the kit does it)." : "", { file: roll.file });
  }
  return rows;
}
