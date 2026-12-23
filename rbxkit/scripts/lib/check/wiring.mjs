// Do the pieces of the game fit together? A script waits for "BuyButton", but the button is called "Buy": no type check
// sees that, the game simply stands still. Here every name that is looked up is compared with everything that exists:
// things in the place, names given by scripts, tags, attributes. Also: functions that Roblox ends on a fixed day.
import { distance } from "./api.mjs";
import { bare, dotted } from "./luau/know.mjs";
import { finding } from "./rules.mjs";

// Things the engine makes by itself, so they stand in no file.
const ENGINE = new Set(`HumanoidRootPart Humanoid Head Torso UpperTorso LowerTorso LeftArm RightArm LeftLeg RightLeg LeftUpperArm LeftLowerArm LeftHand RightUpperArm RightLowerArm RightHand LeftUpperLeg LeftLowerLeg LeftFoot RightUpperLeg RightLowerLeg RightFoot
Animate Animator Health Neck Waist Root RootJoint LeftShoulder RightShoulder LeftElbow RightElbow LeftWrist RightWrist LeftHip RightHip LeftKnee RightKnee LeftAnkle RightAnkle RootAttachment RootRigAttachment NeckAttachment FaceFrontAttachment HatAttachment HairAttachment FaceCenterAttachment WaistCenterAttachment WaistBackAttachment WaistFrontAttachment BodyBackAttachment BodyFrontAttachment LeftGripAttachment RightGripAttachment LeftCollarAttachment RightCollarAttachment LeftShoulderAttachment RightShoulderAttachment LeftFootAttachment RightFootAttachment RightGrip LeftGrip Handle
PlayerGui PlayerScripts Backpack StarterGear PlayerModule ControlModule CameraModule ControlScript CameraScript RbxCharacterSounds BubbleChat ChatScript TouchGui TouchControlFrame JumpButton DynamicThumbstickFrame ThumbstickFrame Camera Terrain CurrentCamera TextChannels RBXGeneral RBXSystem RBXTeam TextChatCommands ChatWindowConfiguration ChatInputBarConfiguration BubbleChatConfiguration ChannelTabsConfiguration
Running Jumping Climbing Died FreeFalling GettingUp Landing Splash Swimming face Shirt Pants Status CoreGui StarterPlayerScripts StarterCharacterScripts StarterCharacter leaderstats creator TouchInterest Highlight ToolNone toolnoneanim walk run idle jump fall climb sit WalkAnim RunAnim Animation1 Animation2
BodyColors ScaleValue BodyHeightScale BodyWidthScale BodyDepthScale HeadScale BodyTypeScale BodyProportionScale OriginalSize OriginalPosition RightShoulderRigAttachment LeftShoulderRigAttachment NeckRigAttachment WaistRigAttachment Main RobloxGui ProximityPrompts ScreenGui`.split(/\s+/));
ENGINE.add("Body Colors").add("Left Arm").add("Right Arm").add("Left Leg").add("Right Leg").add("Left Shoulder").add("Right Shoulder").add("Left Hip").add("Right Hip").add("Shirt Graphic").add("Particle Emitter");

const LOOKUPS = { WaitForChild: "name", FindFirstChild: "name", FindFirstDescendant: "name", FindFirstAncestor: "name", GetTagged: "tag", GetInstanceAddedSignal: "tag", GetInstanceRemovedSignal: "tag", HasTag: "tag", GetAttribute: "attribute", GetAttributeChangedSignal: "attribute" };

// The same word with another case, or one letter wrong (two in a long word): a slip, and no other word by chance
const slip = (word, others) => {
  const low = word.toLowerCase(), most = low.length >= 8 ? 2 : low.length >= 4 ? 1 : 0;
  for (const other of others) if (other !== word && Math.abs(other.length - word.length) <= most && distance(low, other.toLowerCase()) <= most) return other;
  return null;
};

export function wiring(units, { place, api }) {
  const out = [];
  if (!place) return out;
  // every word that stands anywhere as a text or as a key, apart from the places where it is only looked up
  const said = new Map(), written = new Set(), patterns = [], lookups = [];
  const count = (word) => said.set(word, (said.get(word) ?? 0) + 1);
  for (const unit of units) {
    if (!unit.code) continue;
    const { code } = unit, asked = new Set(), named = new Map();
    for (const call of code.all("Call")) {
      const kind = LOOKUPS[call.method ?? ""];
      if (call.method === "SetAttribute") { const word = code.string(call.args[0]); if (word) written.add(word); }
      if (!kind || !call.args.length) continue;
      // CollectionService:HasTag(thing, "Tag") has the tag in second place
      const at = call.method === "HasTag" && call.args.length > 1 ? 1 : 0;
      const word = code.string(call.args[at]);
      for (const node of code.inside(call.args[at])) asked.add(node);
      // local TAG = "Coin": the word counts as only asked for when TAG is used for nothing else
      const name = bare(call.args[at]), settled = name?.t === "Name" ? bare(code.settled(name)) : null;
      if (settled) named.set(name.decl, { settled, asked: (named.get(name.decl)?.asked ?? 0) + 1 });
      if (word) lookups.push({ unit, call, kind, word });
    }
    for (const [decl, one] of named) if (one.asked >= decl.reads.length) asked.add(one.settled);
    for (const node of code.all("Str")) if (!asked.has(node)) count(node.value);
    for (const table of code.all("Table")) for (const item of table.items) if (item.kind === "name") count(item.name);
    for (const node of code.all("Interp")) patterns.push(node.strings);
    for (const node of code.all("Bin")) if (node.op === "..") patterns.push([code.string(node.a) ?? "", code.string(node.b) ?? ""]);
    for (const part of unit.at ?? []) count(part);
  }
  const names = new Set(place.things.map((thing) => thing.name)), tags = new Set(place.things.flatMap((thing) => thing.tags));
  const attributes = new Set(place.things.flatMap((thing) => Object.keys(thing.attributes)));
  // `Slot_{number}` makes Slot_1, Slot_2 ...
  const built = (word) => patterns.some((pieces) => {
    const first = pieces[0], last = pieces.at(-1);
    return first.length + last.length >= 3 && word.length > first.length + last.length && word.startsWith(first) && word.endsWith(last);
  });
  const known = { name: (word) => names.has(word) || ENGINE.has(word) || api.has(word), tag: (word) => tags.has(word), attribute: (word) => attributes.has(word) || word.startsWith("RBX") };
  const all = { name: names, tag: tags, attribute: attributes };
  const told = new Set();
  for (const { unit, call, kind, word } of lookups) {
    if (unit.kit || unit.foreign || unit.tool || unit.test) continue;
    if (known[kind](word) || said.has(word) || built(word)) continue;
    const key = `${unit.file}|${kind}|${word}`;
    if (told.has(key)) continue;
    told.add(key);
    const near = api.near(word, [...all[kind], ...[...said.keys()].filter((one) => /^[\w ]{2,40}$/.test(one))]);
    const file = { file: unit.file, line: call.at ?? call.line, do: near ? `Probably "${near}" is meant.` : undefined };
    if (kind === "name") {
      const endless = call.method === "WaitForChild" && call.args.length === 1;
      // what hangs on avatars and tools of the players stands in no file: only waiting without an end is certain harm
      const ofPlayer = /character|humanoid|player|tool|accessor|handle/i.test(dotted(call.obj) ?? unit.code.source(call.obj));
      if (!endless && ofPlayer) continue;
      // FindFirstChild may well find nothing and be right: only a slip of the pen is worth a word
      const meant = call.method.startsWith("FindFirst") ? slip(word, names) : near;
      if (call.method.startsWith("FindFirst") && !meant) continue;
      out.push(finding("name-nowhere", { ...file, do: meant ? `Probably "${meant}" is meant.` : undefined, state: endless && !ofPlayer ? "bad" : "look", say: `${endless ? "The script waits for ever for" : "The script looks for"} "${word}", but nothing in the game has this name.` }));
    } else if (kind === "attribute") {
      // GetAttribute("Speed") or 8 asks for something somebody may set: again only slips. Whoever waits for a change expects it.
      const meant = slip(word, [...attributes, ...written]);
      if (call.method === "GetAttribute" && !meant) continue;
      out.push(finding("attribute-nowhere", { ...file, do: meant ? `Probably "${meant}" is meant.` : undefined, say: `The attribute "${word}" is read, but nobody writes it.` }));
    } else out.push(finding("tag-nowhere", { ...file, say: `Nothing in the game carries the tag "${word}".` }));
  }
  return out;
}

// Marks that a player runs into or stands before. Each of them does something only because a script listens to its tag:
// the kit's modules when the game starts them, or a script of the game itself.
const MARKS = {
  Coin: ["a coin", 'Touch.on("Coin", ...) in a service'], Goal: ["a goal", 'Touch.on("Goal", ...) in a service'], Kill: ["a trap", "Touch.traps() in a service"],
  Checkpoint: ["a checkpoint", "Checkpoints.start{ ... } in a service"], Bounce: ["a bounce pad", "Movers.start() on both sides"], Mover: ["a moving platform", "Movers.start() on both sides"],
  Conveyor: ["a belt", "Movers.start() on both sides"], Shop: ["a stall", "rbx add shop, or a script that gives it a prompt"], Prompt: ["a place with a prompt", "a script that gives it a prompt"],
};
const POINTS = new Set(["Guide.mark", "Guide.to"]); // an arrow to a thing is no answer when somebody comes there

export function deafMarks(units, { place }) {
  if (!place) return [];
  const things = place.things.filter((thing) => thing.tags.some((tag) => MARKS[tag])), out = [];
  if (!things.length) return out;
  const live = units.filter((unit) => unit.code && !unit.tool && !unit.test), own = live.filter((unit) => !unit.kit), title = (unit) => unit.file.split("/").pop().replace(/\.luau?$/, "");
  const asked = (node) => { node = bare(node); return node?.t === "Call" && !node.method && dotted(node.fn) === "require" ? node : null; };
  // which modules of the kit does the game load, directly or through one another?
  const wanted = (unit) => unit.code.all("Call").filter(asked).map((call) => (unit.code.string(call.args[0]) ?? dotted(call.args[0]) ?? "").split(/[./]/).pop());
  const kit = new Map(live.filter((unit) => unit.kit).map((unit) => [title(unit), unit])), loaded = new Set(), open = own.flatMap(wanted);
  while (open.length) { const name = open.pop(), unit = kit.get(name); if (unit && !loaded.has(unit)) loaded.add(unit), open.push(...wanted(unit)); }
  // which of their functions are called? "Touch.traps", also when the game has given the module another name
  const called = new Set();
  for (const unit of [...own, ...loaded]) for (const call of unit.code.all("Call")) {
    const [first, ...rest] = (call.method ? `${dotted(call.obj) ?? ""}.${call.method}` : dotted(call.fn) ?? "").split(".");
    if (!rest.length) continue;
    const head = call.method ? bare(call.obj) : bare(bare(call.fn)?.obj), from = head?.t === "Name" ? asked(head.decl?.init) : null;
    called.add(`${from ? (unit.code.string(from.args[0]) ?? dotted(from.args[0]) ?? first).split(/[./]/).pop() : first}.${rest.join(".")}`);
  }
  const hears = (unit, tag) => {
    const { code } = unit, spots = [...code.all("Str").filter((node) => node.value === tag), ...code.all("Table").filter((table) => table.items.some((item) => item.kind === "name" && item.name === tag))];
    return spots.some((node) => {
      if (node.up?.t === "Call" && POINTS.has(dotted(node.up.fn) ?? "")) return false;
      if (!unit.kit) return true;
      const names = []; // the functions of the module around this word
      for (let up = node.up; up; up = up.up) if (up.t === "Fn") names.push((dotted(up.target) ?? "").split(".").pop());
      return names.length ? names.some((name) => called.has(`${title(unit)}.${name}`)) : [...called].some((name) => name.startsWith(`${title(unit)}.`));
    });
  };
  for (const [tag, [what, how]] of Object.entries(MARKS)) {
    const marks = things.filter((thing) => thing.tags.includes(tag));
    if (!marks.length || [...own, ...loaded].some((unit) => hears(unit, tag))) continue;
    out.push(finding("mark-deaf", { path: marks[0].path(), count: marks.length, more: marks.slice(1).map((thing) => ({ path: thing.path() })), say: `${marks.length === 1 ? `There is ${what}` : `${marks.length} things carry the tag "${tag}" (${what})`} in the world, but no script that runs listens to ${marks.length === 1 ? "it" : "them"}: the player runs into it and nothing happens.`, do: `Start what belongs to it: ${how}. Or take the mark out of the world.` }));
  }
  return out;
}

const MONTHS = "January February March April May June July August September October November December".split(" ");
const day = (text) => { const [year, month, date] = text.split("-").map(Number); return `${date} ${MONTHS[month - 1]} ${year}`; };

export function dates(units, { api, place = null, limits, now = new Date() }) {
  const out = [], today = now.toISOString().slice(0, 10);
  for (const ending of limits.endings) {
    const over = ending.over || (ending.date && ending.date <= today), rule = over ? "ended" : "ending";
    const when = ending.date ? `${over ? "Since" : "From"} ${day(ending.date)}: ${ending.what}.` : `${ending.what}.`;
    const more = { do: ending.do, link: ending.link, date: ending.date };
    const members = new Map((ending.members ?? []).map((one) => { const [cls, name] = one.split("."); return [name, cls]; })), sure = new Set(ending.sureNames ?? []);
    for (const unit of units) {
      if (unit.tool || unit.foreign || unit.original === "same" || !unit.code) continue;
      const { code } = unit, told = new Set();
      const see = (node, name, line) => {
        const cls = members.get(name);
        if (!cls || told.has(name)) return;
        const of = code.classOf(node);
        if (of && of !== "Instance" ? !api.isA(of, cls) : !sure.has(name)) return;
        told.add(name);
        out.push(finding(rule, { file: unit.file, line, say: `${ending.say.replace("{name}", `${cls}.${name}`)} ${when}`, ...more }));
      };
      if (members.size) {
        for (const node of code.all("Member")) see(node.obj, node.name, node.at);
        for (const node of code.all("Call")) if (node.method) see(node.obj, node.method, node.at);
      }
      // info = GetProductInfoAsync(id) ... info.ProductId
      if (ending.field) for (const node of code.all("Member")) {
        if (node.name !== ending.field) continue;
        const made = productInfo(code, node.obj);
        if (!made || /InfoType\.Product\b/.test(made.args.map((arg) => code.source(arg)).join(" "))) continue;
        out.push(finding(rule, { file: unit.file, line: node.at, say: `${ending.say} ${when}`, ...more }));
      }
    }
    for (const { class: cls, names, value } of ending.properties ?? []) {
      const thing = place?.service(cls), name = names.find((one) => thing?.get(one) === value);
      if (name) out.push(finding(rule, { file: "default.project.json", say: `${cls}.${names[0]} is switched off. ${ending.say} ${when}`, ...more }));
    }
  }
  return out;
}

function productInfo(code, node, deep = 0) {
  node = bare(node);
  if (!node || deep > 5) return null;
  if (node.t === "Call" && /^GetProductInfo(Async)?$/.test(node.method ?? "")) return node;
  if (node.t !== "Name" || !node.decl) return null;
  // local ok, info = pcall(function() return MarketplaceService:GetProductInfoAsync(id) end)
  const { decl } = node, call = decl.kind === "local" && decl.from?.values.length === 1 && decl.index === 1 ? bare(decl.from.values[0]) : null;
  if (call?.t === "Call" && dotted(call.fn) === "pcall") {
    const fn = bare(call.args[0]);
    if (fn?.t === "Function") for (const one of code.inside(fn.body)) if (one.t === "Return" && one.values.length) return productInfo(code, one.values[0], deep + 1);
    if (fn?.t === "Member" && /^GetProductInfo(Async)?$/.test(fn.name)) return call;
  }
  return decl.init ? productInfo(code, decl.init, deep + 1) : null;
}
