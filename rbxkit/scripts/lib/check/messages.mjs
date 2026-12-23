// Messages between players and the server: is the list used rightly, and can a cheater do harm with one?
// The list is read out of Net.define({ ... }); raw remotes are looked at too, because old code and free models use them.
import { bare, dotted } from "./luau/know.mjs";
import { finding } from "./rules.mjs";

const REMOTES = new Set(["RemoteEvent", "RemoteFunction", "UnreliableRemoteEvent"]);
// Words of things only the server may decide
const DECIDED = /(price|cost|damage|dmg|reward|prize|coins?|cash|gold|gems?|money|robux|bucks|xp|exp|experience|score|points|kills|wins|multiplier|mult|boost|luck|health|heal|speed|walkspeed|jumppower|level|lvl|strength|power)$/i;
const AMOUNT = /^(amount|amt|count|quantity|qty|number|num|value|val|delta|n)$/i;
const GIVES = /^(add|give|grant|award|reward|set|earn|increment|increase|pay|payout|deposit|addTo|change|update)[A-Z_]?\w*$/;
const MONEY = /(coins?|cash|gold|gems?|money|bucks|xp|exp|score|points|wins|kills|level|balance|currency|purse|wallet|tokens?|stars|health|leaderstats)/i;
const HANDLERS = new Set(["OnServerEvent", "OnServerInvoke"]);

export const requiredName = (node, code) => {
  node = bare(node);
  if (node?.t !== "Call" || node.method || dotted(node.fn) !== "require" || !node.args.length) return null;
  const arg = bare(node.args[0]), text = code.string(arg);
  if (text !== null) return text.split("/").pop();
  if (arg.t === "Member") return arg.name;
  if (arg.t === "Index") return code.string(arg.key);
  if (arg.t === "Call" && /^(WaitForChild|FindFirstChild)$/.test(arg.method ?? "")) return code.string(arg.args[0]);
  return null;
};

// Every Net.define of the project:  { unit, name, folder, lines: Map(name -> { from, rate, args, line, answer, unreliable }) }
export function messageLists(units) {
  const lists = [];
  for (const unit of units) {
    if (unit.tool || !/\.define\b/.test(unit.text) || !unit.code) continue;
    for (const call of unit.code.all("Call")) {
      if (call.method || !/(^|\.)Net\.define$/.test(dotted(call.fn) ?? "") || bare(call.args[0])?.t !== "Table") continue;
      const lines = new Map();
      for (const item of bare(call.args[0]).items) {
        const spec = bare(item.value), name = item.kind === "name" ? item.name : item.kind === "key" ? unit.code.string(item.key) : null;
        if (!name || spec?.t !== "Table") continue;
        const get = (key) => spec.items.find((one) => one.kind === "name" && one.name === key)?.value ?? null;
        const args = bare(get("args"));
        lines.set(name, {
          name, line: item.line, from: unit.code.string(get("from")), rate: unit.code.number(get("rate")),
          answer: bare(get("answer"))?.value === true, unreliable: bare(get("unreliable"))?.value === true,
          args: args?.t === "Table" ? args.items.map((one) => kindOf(bare(one.value))) : args ? null : [],
        });
      }
      lists.push({ unit, name: givenBack(unit.code, call) ? unit.at?.at(-1) ?? unit.file.split("/").pop().replace(/\.luau?$/, "") : null, lines });
    }
  }
  return lists;
}

// Is the list what require gives?   return Net.define({ ... })   or   local Messages = Net.define({ ... }) ... return Messages
function givenBack(code, call) {
  const last = code.tree.body.at(-1), value = last?.t === "Return" ? bare(last.values[0]) : null;
  return value === call || (value?.t === "Name" && bare(code.settled(value)) === call);
}

// Net.whole(1, 99) -> { kind: "whole", line }
function kindOf(node) {
  const name = node?.t === "Call" && !node.method ? dotted(node.fn) ?? "" : "";
  const inner = /optional$/.test(name) ? kindOf(bare(node.args[0])) : null;
  return { kind: name.split(".").pop() || "?", inner: inner?.kind ?? null, optional: Boolean(inner), line: node?.line ?? null };
}

// How often each message is sent and heard, for the whole project
export function messageUses(units, lists) {
  const byName = new Map(lists.filter((list) => list.name).map((list) => [list.name, list]));
  const uses = [], names = [...byName.keys()];
  for (const unit of units) {
    if (unit.tool || !names.some((name) => unit.text.includes(name)) || !unit.code) continue;
    const { code } = unit, locals = new Map();
    for (const node of code.all("Local")) node.decls.forEach((decl, i) => {
      const list = byName.get(requiredName(node.values[i], code));
      if (list && list.unit !== unit) locals.set(decl, list);
    });
    if (!locals.size) continue;
    for (const [decl, list] of locals) {
      for (const read of decl.reads) {
        const up = read.up, name = up?.t === "Member" && up.obj === read ? up.name : up?.t === "Index" && up.obj === read ? code.string(up.key) : null;
        if (!name) {
          if (up?.t === "Index" || up?.t === "ForIn" || (up?.t === "Call" && up.args.includes(read))) uses.push({ unit, list, name: null, any: true, line: read.line });
          continue;
        }
        const call = up.up?.t === "Call" && up.up.method && up.up.obj === up ? up.up : null;
        uses.push({ unit, list, name, line: up.at ?? up.line, call, how: call?.method ?? null });
      }
    }
  }
  return uses;
}

const open = (args) => args.some((arg, i) => i === args.length - 1 && ["Vararg", "Call"].includes(bare(arg)?.t) && arg.t !== "Paren");

export function wiringOfMessages(units, lists, uses) {
  const out = [], backwards = new Set();
  const add = (id, use, say, todo) => out.push(finding(id, { file: use.unit.file, line: use.line, say, do: todo }));
  for (const use of uses) {
    if (use.any || use.unit.original === "same") continue;
    const line = use.list.lines.get(use.name), names = [...use.list.lines.keys()];
    if (!line) {
      const near = use.unit.code.api.near(use.name, names);
      add("message-unknown", use, `There is no message "${use.name}" in ${use.list.unit.file}${near ? `; "${near}" is meant` : ""}.`, near ? `Write ${near}.` : undefined);
      continue;
    }
    if (!use.call || !line.from) continue;
    const { side } = use.unit, { args } = use.call;
    const sends = ["send", "sendAll", "sendNear", "askAsync"].includes(use.how);
    if (side !== "shared" && ((sends && line.from !== side) || (use.how === "listen" && line.from === side))) {
      add("message-direction", use, `"${use.name}" goes from the ${line.from === "client" ? "player" : "server"}, but the ${side === "client" ? "player" : "server"} ${sends ? "sends" : "listens to"} it here.`);
      backwards.add(line);
      continue;
    }
    if (!line.args) continue;
    const least = line.args.reduce((most, arg, i) => (arg.optional || arg.kind === "any" ? most : i + 1), 0), most = line.args.length;
    if (sends && !open(args)) {
      const given = args.length - (use.how === "send" && line.from === "server" ? 1 : use.how === "sendNear" ? 2 : 0);
      if (given > most) add("message-count", use, `"${use.name}" is sent with ${given} value${given === 1 ? "" : "s"}, but the list allows ${most}: it is thrown away.`);
      else if (given < least) add("message-count", use, `"${use.name}" is sent with ${Math.max(given, 0)} value${given === 1 ? "" : "s"}, but the list wants ${least}: it is thrown away.`);
    }
    if (use.how === "listen") {
      const fn = use.unit.code.functionOf(args[0]);
      const wanted = fn ? fn.params.length - (line.from === "client" ? 1 : 0) : 0;
      if (fn && wanted > most) add("message-count", use, `The function takes ${wanted} value${wanted === 1 ? "" : "s"} of "${use.name}", but the list carries ${most}.`);
    }
  }
  // sent but not heard, heard but not sent, never used
  for (const list of lists) {
    const mine = uses.filter((use) => use.list === list);
    if (!mine.length || mine.some((use) => use.any) || list.unit.kit) continue;
    for (const line of list.lines.values()) {
      const of = mine.filter((use) => use.name === line.name);
      const heard = of.some((use) => use.how === "listen" || !use.call), sent = of.find((use) => ["send", "sendAll", "sendNear", "askAsync"].includes(use.how));
      const at = { file: list.unit.file, line: line.line };
      if (backwards.has(line)) continue; // said already
      if (sent && !heard) out.push(finding("message-deaf", { file: sent.unit.file, line: sent.line, say: `"${line.name}" is sent here, but nobody listens to it.` }));
      else if (!of.length) out.push(finding("message-idle", { ...at, say: `Nobody sends or hears "${line.name}".` }));
    }
  }
  return out;
}

// What a player can do with one handler:  function(player, a, b) ... end
function judge(unit, fn, { name, args, raw, line, answer = false }, out) {
  const { code } = unit, [sender, ...values] = fn.decls;
  const add = (id, at, say, todo) => out.push(finding(id, { file: unit.file, line: at, say, do: todo }));
  if (!sender) {
    if (!fn.vararg && changesThings(code, fn, answer)) add("sender-ignored", line, `${name} does not even take the player who sent it.`);
    return;
  }
  if (!sender.reads.length && changesThings(code, fn, answer)) add("sender-ignored", line, `${name} does not look who sent it.`);
  values.forEach((decl, i) => {
    const check = args?.[i];
    // the same value under another name:  local wanted = tonumber(amount)
    const tainted = new Set([decl]);
    for (const node of code.all("Local")) node.decls.forEach((other, k) => {
      const from = bare(node.values[k]);
      const inner = from?.t === "Call" && ["tonumber", "math.floor", "math.round", "math.abs", "tostring"].includes(dotted(from.fn) ?? "") ? bare(from.args[0]) : from;
      if (inner?.t === "Name" && tainted.has(inner.decl)) tainted.add(other);
    });
    const reads = [...tainted].flatMap((one) => one.reads).filter((read) => isInside(read, fn));
    const whole = check && ["whole", "number", "oneOf"].includes(check.inner ?? check.kind);
    for (const read of reads) {
      const up = read.up, call = up?.t === "Call" ? up : null;
      // Shop[wanted](player)     Actions[wanted]:run()     getattr by text
      if (up?.t === "Index" && up.key === read && up.up?.t === "Call" && (up.up.fn === up || up.up.obj === up) && !(whole && up.up.obj === up)) {
        add("player-picks-code", read.line, `"${decl.name}" comes from the player and chooses the function of ${dotted(up.obj) ?? "a table"}.`);
      }
      if (call && !call.method && dotted(call.fn) === "require") add("player-loads-code", read.line, `"${decl.name}" comes from the player and is given to require.`);
      if (call?.method === "GetService") add("player-picks-code", read.line, `"${decl.name}" comes from the player and names a service.`);
      if (call && /^(FindFirstChild|WaitForChild|FindFirstDescendant)$/.test(call.method ?? "") && call.args[0] === read) {
        const at = dotted(call.obj) ?? "", deep = call.method === "FindFirstDescendant" || bare(call.args[1])?.value === true;
        if (["game", "workspace", "Workspace"].includes(at) || deep || ["DataModel", "Workspace", "Players"].includes(code.classOf(call.obj))) {
          if (code.classOf(call.obj) !== "Players") add("wide-search", read.line, `"${decl.name}" comes from the player and is searched in ${at || "the game"}.`);
        }
      }
      // the player names the price, the damage, the reward
      if (DECIDED.test(decl.name) || AMOUNT.test(decl.name)) {
        const named = DECIDED.test(decl.name) && !/^(level|speed|power|number)$/i.test(decl.name);
        const compound = up?.t === "Compound" && up.value === read && ["+=", "-=", "*="].includes(up.op) && MONEY.test(code.source(up.target));
        const plus = up?.t === "Bin" && ["+", "-", "*"].includes(up.op) && MONEY.test(code.source(up.a === read ? up.b : up.a)) && ["Assign", "Local", "Call"].includes(up.up?.t) && !/price|cost/i.test(code.source(up.a === read ? up.b : up.a));
        const target = call ? call.method ?? dotted(call.fn)?.split(".").pop() ?? "" : "";
        const handed = call && call.args.includes(read) && ((target === "TakeDamage" || (target === "SetAttribute" && MONEY.test(code.string(call.args[0]) ?? ""))) || (GIVES.test(target) && (named || MONEY.test(code.source(call.method ? call.obj : call.fn)) || MONEY.test(target))));
        const written = up?.t === "Assign" && up.values.includes(read) && MONEY.test(code.source(up.targets[up.values.indexOf(read)]));
        if (compound || plus || handed || written) {
          const compared = named || !guardsWithPrice(code, fn);
          if (compared) add("player-says-price", read.line, `"${decl.name}" comes from the player and is ${target === "TakeDamage" ? "the damage" : "booked as it is"}.`);
        }
      }
      if (raw && call && /^(FireAllClients|FireClient)$/.test(call.method ?? "")) add("passed-on", read.line, `"${decl.name}" goes from one player to the others as it came.`);
      if (!raw && call && /^(sendAll|sendNear|send)$/.test(call.method ?? "") && call.args.includes(read) && ["text", "any", "list", "bytes"].includes(check?.inner ?? check?.kind)) add("passed-on", read.line, `"${decl.name}" goes from one player to the others as it came.`);
    }
    if (raw && AMOUNT.test(decl.name) && reads.length) {
      const text = code.source(fn.body), word = decl.name;
      const safe = new RegExp(`math\\.(floor|round)\\s*\\(\\s*${word}|${word}\\s*%\\s*1|typeof\\s*\\(\\s*${word}|type\\s*\\(\\s*${word}|${word}\\s*~=\\s*${word}|tonumber\\s*\\(\\s*${word}`).test(text);
      if (!safe) add("unchecked-number", line, `${name} uses "${word}" without looking whether it is a whole, real, positive number.`);
    }
  });
  // code of whole texts: a line that sends all values on
  if (raw && fn.vararg) for (const one of code.inside(fn.body)) if (one.t === "Call" && /^(FireAllClients|FireClient)$/.test(one.method ?? "") && one.args.some((arg) => bare(arg)?.t === "Vararg")) add("passed-on", one.line, `${name} sends everything on to the others as it came.`);
}

// A message makes something happen by nature. An answer may only read; then it does not matter who asks.
function changesThings(code, fn, answer) {
  return [...code.inside(fn.body)].some((one) => {
    if (one.t === "Assign" || one.t === "Compound") return (one.targets ?? [one.target]).some((target) => target.t !== "Name" || !target.decl || !isInside2(target.decl, fn));
    if (one.t !== "Call") return false;
    if (answer) return /^(Set\w+|Fire\w*|Destroy|Add\w*|Remove\w*|Clone|TakeDamage|PivotTo|LoadCharacter\w*|Kick)$/.test(one.method ?? "") || GIVES.test(one.method ?? dotted(one.fn)?.split(".").pop() ?? "");
    return !/^(print|warn|math\.\w+|tostring|typeof|type)$/.test(dotted(one.fn) ?? "");
  });
}
const isInside2 = (decl, fn) => { for (let at = decl.fn; at; at = at.fn1) if (at === fn) return true; return false; };

const isInside = (node, fn) => { for (let up = node; up; up = up.up) if (up === fn) return true; return false; };
// buy(player, item, amount): price = Items[item].price * amount, checked against the purse: that is the right way
const guardsWithPrice = (code, fn) => /price|cost/i.test(code.source(fn.body));

export function safetyOfMessages(units, lists, uses) {
  const out = [];
  for (const use of uses) {
    if (use.how !== "listen" || !use.call) continue;
    const line = use.list.lines.get(use.name);
    if (line?.from !== "client") continue;
    const fn = use.unit.code.functionOf(use.call.args[0]);
    if (fn) judge(use.unit, fn, { name: `The handler of "${use.name}"`, args: line.args, raw: false, answer: line.answer, line: use.line }, out);
  }
  for (const list of lists) {
    for (const line of list.lines.values()) {
      const any = line.from === "client" && line.args?.find((arg) => arg.kind === "any" || arg.inner === "any");
      if (any) out.push(finding("no-args", { file: list.unit.file, line: line.line, say: `"${line.name}" lets a player send anything (Net.any).` }));
      if (line.from === "client" && line.rate > 60) out.push(finding("no-rate", { file: list.unit.file, line: line.line, say: `"${line.name}" may be sent ${line.rate} times a second.` }));
    }
  }
  for (const unit of units) {
    if (unit.tool || unit.foreign || !unit.code) continue;
    if (/(^|\/)Kit\/Net\.luau$/.test(unit.file)) continue; // the one place where remotes are made
    const { code } = unit;
    for (const call of code.all("Call")) {
      const made = !call.method && dotted(call.fn) === "Instance.new" ? code.string(call.args[0]) : null;
      if (made && REMOTES.has(made)) out.push(finding("raw-remote", { file: unit.file, line: call.line, say: `A ${made} is made by hand.` }));
      const event = call.method === "Connect" || call.method === "Once" ? bare(call.obj) : null;
      if (event?.t === "Member" && event.name === "OnServerEvent") {
        out.push(finding("raw-remote", { file: unit.file, line: call.line, say: `"${dotted(event.obj)?.split(".").pop() ?? "A remote"}" is heard without Net.` }));
        const fn = code.functionOf(call.args[0]);
        if (fn) judge(unit, fn, { name: `The handler of "${dotted(event.obj)?.split(".").pop() ?? "this remote"}"`, args: null, raw: true, line: call.line }, out);
      }
      if (call.method === "InvokeClient") out.push(finding("client-invoke", { file: unit.file, line: call.line, say: "The server asks a player's device and waits." }));
    }
    for (const assign of code.all("Assign")) assign.targets.forEach((target, i) => {
      if (target.t !== "Member" || target.name !== "OnServerInvoke") return;
      out.push(finding("raw-remote", { file: unit.file, line: assign.line, say: `"${dotted(target.obj)?.split(".").pop() ?? "A remote"}" is answered without Net.` }));
      const fn = code.functionOf(assign.values[i]);
      if (fn) judge(unit, fn, { name: `The answer of "${dotted(target.obj)?.split(".").pop() ?? "this remote"}"`, args: null, raw: true, answer: true, line: assign.line }, out);
    });
    for (const fn of code.all("Fn")) if (fn.target.t === "Member" && HANDLERS.has(fn.target.name)) judge(unit, fn.fn, { name: `The answer of "${dotted(fn.target.obj)?.split(".").pop() ?? "this remote"}"`, args: null, raw: true, answer: fn.target.name === "OnServerInvoke", line: fn.line }, out);
  }
  return out;
}
