// Mistakes in the code that type checkers and lints do not see: misspelt names in tween tables, degrees for radians,
// places that a file loses, scripts where they never run, old ways that still work and break one day.
import { bare, dotted } from "./luau/know.mjs";
import { finding } from "./rules.mjs";

const TWEENS = new Set(["int", "int64", "float", "double", "bool", "CFrame", "Rect", "Color3", "UDim", "UDim2", "Vector2", "Vector2int16", "Vector3"]);
const NUMBERS = new Set(["int", "int64", "float", "double"]);
const ANGLES = new Set(["CFrame.Angles", "CFrame.fromEulerAngles", "CFrame.fromEulerAnglesXYZ", "CFrame.fromEulerAnglesYXZ", "CFrame.fromOrientation"]);
const TURNS = new Set(["math.sin", "math.cos", "math.tan"]);
const DEGREE_PROPERTIES = new Set(["Orientation", "Rotation", "FieldOfView", "TargetAngle", "LowerAngle", "UpperAngle", "GeographicLatitude", "SpreadAngle", "ClockTime"]);
const FAILS = new Set(["GetAsync", "SetAsync", "UpdateAsync", "RemoveAsync", "IncrementAsync", "GetSortedAsync", "ListKeysAsync", "PublishAsync", "SubscribeAsync", "RequestAsync", "PostAsync", "TeleportAsync", "GetProductInfoAsync", "GetProductInfo", "UserOwnsGamePassAsync", "AwardBadgeAsync", "AwardBadge", "UserHasBadgeAsync", "FilterStringAsync", "GetPolicyInfoForPlayerAsync", "BanAsync", "ReserveServerAsync", "ReserveServer"]);
const FAILING_SERVICES = new Set(["DataStoreService", "MarketplaceService", "MessagingService", "HttpService", "TeleportService", "BadgeService", "TextService", "PolicyService", "MemoryStoreService"]);
const WAITS = /^(wait|Wait|WaitForChild|RequestStreamAroundAsync|InvokeServer|InvokeClient|Invoke|yield)$|Async$/;
const MOVERS = { BodyVelocity: "LinearVelocity", BodyPosition: "AlignPosition", BodyGyro: "AlignOrientation", BodyForce: "VectorForce", BodyThrust: "VectorForce", BodyAngularVelocity: "AngularVelocity", RocketPropulsion: "LineForce" };
const AVATAR_JOINTS = new Set(["RootJoint", "Neck", "Waist", "Root", "Left Shoulder", "Right Shoulder", "Left Hip", "Right Hip", "LeftShoulder", "RightShoulder", "LeftElbow", "RightElbow", "LeftWrist", "RightWrist", "LeftHip", "RightHip", "LeftKnee", "RightKnee", "LeftAnkle", "RightAnkle"]);
const VALUE_TYPES = { "UDim2.new": "UDim2", "UDim2.fromScale": "UDim2", "UDim2.fromOffset": "UDim2", "UDim.new": "UDim", "Vector3.new": "Vector3", "Vector2.new": "Vector2", "Color3.new": "Color3", "Color3.fromRGB": "Color3", "Color3.fromHex": "Color3", "Color3.fromHSV": "Color3", "CFrame.new": "CFrame", "CFrame.Angles": "CFrame", "CFrame.lookAt": "CFrame" };

const isAny = (names, set) => names.some((name) => set.has(name));
const round = (value) => String(Math.round(value * 100) / 100);

// "a Part", "an ImageLabel"
export const a = (word) => `${/^[AEIOU]/.test(word) ? "an" : "a"} ${word}`;

function valueType(code, node) {
  node = bare(node);
  if (!node) return null;
  if (code.number(node) !== null) return "number";
  if (node.t === "Str" || node.t === "Interp") return "string";
  if (node.t === "Const" && typeof node.value === "boolean") return "bool";
  if (node.t === "Call" && !node.method) return VALUE_TYPES[dotted(node.fn)] ?? null;
  return null;
}
const fits = (wanted, given) => wanted === given || (NUMBERS.has(wanted) && given === "number");

const FAMILIES = ["GuiObject", "UIComponent", "BasePart", "Light", "PostEffect", "Constraint"];

// Do we know the class because the thing is made in this file, and not only because somebody wrote a type?
function madeHere(code, node) {
  node = bare(node);
  if (node?.t === "Name") return node.decl && !node.decl.type && !node.decl.writes.length ? madeHere(code, node.decl.init) : false;
  return node?.t === "Call" && !node.method && dotted(node.fn) === "Instance.new";
}

function tweens(unit, { api }, out) {
  const { code } = unit;
  for (const call of code.all("Call")) {
    if (call.method !== "Create" || call.args.length !== 3) continue;
    if (code.classOf(call.obj) !== "TweenService" && !/tween/i.test(dotted(call.obj) ?? "")) continue;
    // values in a script's own memory are moved for nobody else, and what stands behind a screen or a sound is no movement in the world
    const moved = code.classOf(call.args[0]);
    if (unit.side === "server" && !unit.kit && !/\bplugin:/.test(unit.text) && !(moved && !["Instance", "PVInstance", "Model"].includes(moved) && !api.isA(moved, "BasePart"))) out.push(finding("server-tween", { line: call.line, say: "A tween moves something on the server." }));
    let table = bare(call.args[2]);
    if (table?.t === "Name") table = bare(code.settled(table));
    if (table?.t !== "Table") continue;
    const cls = code.classOf(call.args[0]), known = cls && cls !== "Instance" ? cls : null;
    const claimed = known && !madeHere(code, call.args[0]);
    for (const item of table.items) {
      if (item.kind !== "name") continue;
      const all = known ? api.below(known) : null;
      const found = known ? all.map((one) => api.property(one, item.name)).find(Boolean) : [...Object.keys(api.raw)].some((one) => api.own(one).get(item.name)?.kind === "P");
      if (!found) {
        // "label :: Frame" is only a claim: when a sister class has the property, the claim may be wrong and the tween right
        if (claimed && FAMILIES.some((family) => api.isA(known, family) && api.below(family).some((one) => api.property(one, item.name)))) continue;
        const near = api.near(item.name, api.propertyNames(known));
        const model = known === "Model" && ["CFrame", "Position", "Orientation"].includes(item.name);
        out.push(finding("tween-name", {
          line: item.line,
          say: model ? `A Model has no ${item.name} that a tween can move.` : `The tween names "${item.name}", which ${known ? `${a(known)} does not have` : "no thing in Roblox has"}${near ? `; "${near}" is meant` : ""}.`,
          do: model ? "Tween the CFrame of its PrimaryPart with everything welded to it, or a CFrameValue whose Changed event calls PivotTo." : near ? `Write ${near}.` : undefined,
        }));
        continue;
      }
      if (!known) continue;
      const type = found.type.startsWith("Enum.") ? "enum" : found.type;
      if (type !== "enum" && !TWEENS.has(type)) {
        out.push(finding("tween-name", { line: item.line, say: `${item.name} of ${a(known)} is ${type === "string" ? "a text" : `of the kind ${type}`} and cannot be tweened.`, do: "Set it directly, or tween another property." }));
      } else {
        const given = valueType(code, item.value);
        if (given && type !== "enum" && !fits(type, given)) out.push(finding("tween-name", { line: item.line, say: `${item.name} of ${a(known)} wants ${a(type)}, but the tween gives ${a(given)}.`, do: `Give ${a(type)}.` }));
      }
    }
  }
}

// UI.make("Frame", { ... }), make("Part", { ... }), New "Frame" { ... }: near misses among the names
function madeThings(unit, { api }, out) {
  const { code } = unit;
  for (const call of code.all("Call")) {
    let cls = null, table = null;
    if (call.args.length >= 2 && bare(call.args[1])?.t === "Table") (cls = bare(call.args[0])), (table = bare(call.args[1]));
    else if (call.args.length === 1 && bare(call.args[0])?.t === "Table" && bare(call.fn)?.t === "Call" && bare(call.fn).args.length === 1) (cls = bare(bare(call.fn).args[0])), (table = bare(call.args[0]));
    if (cls?.t !== "Str" || !api.has(cls.value) || !api.isA(cls.value, "Instance")) continue;
    const names = table.items.filter((item) => item.kind === "name");
    const good = names.filter((item) => api.member(cls.value, item.name)).length;
    if (!good || good * 2 < names.length) continue;
    for (const item of names) {
      if (api.member(cls.value, item.name)) continue;
      const near = api.near(item.name, api.propertyNames(cls.value));
      if (near && near.toLowerCase() !== "name") out.push(finding("property-name", { line: item.line, say: `${a(cls.value).replace(/^a/, "A")} has no "${item.name}"; "${near}" is meant.`, do: `Write ${near}.` }));
    }
  }
}

function angles(unit, ctx, out) {
  const { code } = unit;
  const degrees = (node) => {
    const value = code.number(node);
    if (value !== null) return Math.abs(value) >= 10 && Math.abs(value - Math.round(value)) < 1e-9 ? round(value) : null;
    const plain = bare(node);
    if (plain?.t === "Call" && (dotted(plain.fn) === "math.random" || ["NextNumber", "NextInteger", "number", "whole"].includes(plain.method))) {
      const list = plain.args.map((arg) => code.number(arg));
      if (list.length === 2 && list.every((one) => one !== null) && Math.max(...list.map(Math.abs)) >= 10) return `a number up to ${round(Math.max(...list.map(Math.abs)))}`;
    }
    if (plain?.t === "Un" && plain.op === "-") return degrees(plain.a);
    const word = plain?.t === "Name" ? plain.name : plain?.t === "Member" ? plain.name : "";
    return /(^|[a-z_])deg(rees)?$/i.test(word) ? word : null;
  };
  for (const call of code.all("Call")) {
    if (call.method) continue;
    const name = dotted(call.fn);
    if (!name) continue;
    const tail = name.split(".").slice(-2).join(".");
    const args = ANGLES.has(tail) ? call.args : TURNS.has(name) ? call.args : tail === "CFrame.fromAxisAngle" ? call.args.slice(1) : [];
    const wrong = args.map(degrees).find(Boolean);
    if (wrong) out.push(finding("degrees", { line: call.line, say: `${tail} gets ${wrong} as if it were degrees.`, do: /^-?[\d.]+$/.test(wrong) ? `Write math.rad(${wrong}).` : "Put math.rad( ) around it." }));
  }
  const usesRadians = (node) => [...code.inside(node)].some((one) => (one.t === "Call" && ["math.rad", "math.atan", "math.atan2", "math.asin", "math.acos"].includes(dotted(one.fn) ?? "")) || (one.t === "Member" && dotted(one) === "math.pi"));
  // math.deg(...), or  * 180 / math.pi : somebody has already turned it back
  const insideTurnBack = (node) => [...code.inside(node)].some((one) => (one.t === "Call" && (dotted(one.fn) === "math.deg" || one.method)) || (one.t === "Bin" && one.op === "/" && /math\.pi/.test(code.source(one.b))) || (one.t === "Num" && one.value > 57 && one.value < 58));
  const see = (name, value, line) => {
    if (!DEGREE_PROPERTIES.has(name) || !value || insideTurnBack(value) || !usesRadians(value)) return;
    const plain = bare(value);
    // CFrame.Rotation and the like: only plain numbers and Vector3 count in degrees
    if (plain.t === "Call" && !/^(Vector3\.new|NumberRange\.new|math\.\w+)$/.test(dotted(plain.fn) ?? "")) return;
    out.push(finding("radians", { line, say: `${name} counts in degrees, but gets radians here.` }));
  };
  for (const assign of code.all("Assign")) assign.targets.forEach((target, i) => target.t === "Member" && see(target.name, assign.values[i], assign.line));
  for (const table of code.all("Table")) for (const item of table.items) if (item.kind === "name") see(item.name, item.value, item.line);
}

// World scripts write files: there a Position is lost.
function savedPosition(unit, { api }, out) {
  const { code } = unit;
  if (!unit.tool || unit.test || !/@lune\/roblox/.test(unit.text)) return;
  const vector = (node) => {
    node = bare(node);
    return node?.t === "Call" && !node.method && /(^|\.)(Vector3|V3?)(\.new)?$/.test(dotted(node.fn) ?? "") && node.args.length === 3;
  };
  const see = (name, value, line, cls) => {
    if (!["Position", "Orientation"].includes(name) || !vector(value)) return;
    if (cls && cls !== "Instance" && !api.isA(cls, "BasePart") && !api.isA(cls, "Attachment")) return;
    out.push(finding("saved-position", { line, say: `${name} is written into a file here, and the engine never reads it from there.` }));
  };
  for (const assign of code.all("Assign")) assign.targets.forEach((target, i) => target.t === "Member" && see(target.name, assign.values[i], assign.line, classInTool(code, target.obj)));
}

// In a Lune script Instance is a local name: roblox.Instance.new("Part")
function classInTool(code, node) {
  const value = bare(node)?.t === "Name" ? bare(code.settled(bare(node))) : null;
  if (value?.t === "Call" && /(^|\.)(Instance|I)\.new$/.test(dotted(value.fn) ?? "")) return code.string(value.args[0]);
  return code.classOf(node);
}

function oldWays(unit, { api }, out) {
  const { code } = unit;
  for (const call of code.all("Call")) {
    if (!call.method && call.fn.t === "Name" && !call.fn.decl && ["wait", "spawn", "delay"].includes(call.fn.name)) out.push(finding("old-wait", { line: call.line, say: `${call.fn.name}() is the old way.`, do: `Write task.${call.fn.name}.` }));
    const made = !call.method && dotted(call.fn) === "Instance.new" ? code.string(call.args[0]) : null;
    if (made && MOVERS[made]) out.push(finding("old-mover", { line: call.line, say: `${made} is an old mover.`, do: `Use ${MOVERS[made]}.` }));
    if (made === "Sound" && !unit.foreign) out.push(finding("old-sound", { line: call.line, say: "A Sound is made here." }));
    if (call.method === "GetService" && code.string(call.args[0]) === "ContextActionService") out.push(finding("old-input", { line: call.line, say: "ContextActionService is used." }));
  }
  const guesses = code.all("Member").filter((member) => ["TouchEnabled", "KeyboardEnabled", "GamepadEnabled"].includes(member.name) && (code.classOf(member.obj) === "UserInputService" || /input/i.test(dotted(member.obj) ?? "")));
  if (guesses.length) out.push(finding("touch-guess", { line: guesses[0].at, say: `The device is guessed by ${[...new Set(guesses.map((member) => member.name))].join(" and ")}.` }));
}

// Properties that only Studio, plugins and Open Cloud may write
function placeOnly(unit, { api }, out) {
  if (unit.tool) return;
  const { code } = unit;
  for (const kind of ["Assign", "Compound"]) {
    for (const node of code.all(kind)) {
      for (const target of node.targets ?? [node.target]) {
        if (target.t !== "Member") continue;
        const cls = code.classOf(target.obj), found = cls && api.property(cls, target.name);
        if (!found || cls === "Instance" || found.type === "ProtectedString") continue;
        if (found.marks.includes("k") || (found.marks.includes("n") && !found.marks.includes("d"))) out.push(finding("place-only", { line: node.line, say: `${cls}.${target.name} cannot be changed by a script.` }));
      }
    }
  }
}

// The joints of avatars change on a fixed day; own rigs with Motor6D stay as they are.
function avatarJoints(unit, ctx, out) {
  const { code } = unit;
  if (!/Motor6D|\.C[01]\b|\.Part[01]\b/.test(unit.text) || /AnimationConstraint/.test(unit.text)) return; // both ways are there
  const aboutAvatar = /\b[Cc]haracter\b|UpperTorso|HumanoidRootPart|CharacterAdded/.test(unit.text);
  if (!aboutAvatar) return;
  const fromAvatar = (node, deep = 0) => {
    node = bare(node);
    if (!node || deep > 6) return false;
    if (node.t === "Name") return /char(acter)?$/i.test(node.name) || (node.decl?.init ? fromAvatar(node.decl.init, deep + 1) : false);
    if (node.t === "Member") return node.name === "Character" || (AVATAR_JOINTS.has(node.name) && /Torso|Head|Arm|Leg|Hand|Foot|char/i.test(dotted(node.obj) ?? "")) || fromAvatar(node.obj, deep + 1);
    if (node.t === "Call" && node.method) return fromAvatar(node.obj, deep + 1);
    if (node.t === "Bin") return fromAvatar(node.a, deep + 1) || fromAvatar(node.b, deep + 1);
    return false;
  };
  const seen = new Set();
  const add = (line, say) => seen.has(line) || (seen.add(line), out.push(finding("avatar-joint", { line, say })));
  for (const call of code.all("Call")) {
    if (/^(IsA|FindFirst(Child|Ancestor)(OfClass|WhichIsA))$/.test(call.method ?? "") && code.string(call.args[0]) === "Motor6D") {
      const loop = bare(call.obj)?.decl?.loop;
      if (fromAvatar(call.obj) || (loop?.values && fromAvatar(loop.values[0]))) add(call.line, "The joints of an avatar are looked up as Motor6D.");
    }
  }
  for (const member of code.all("Member")) {
    if (!["C0", "C1"].includes(member.name)) continue;
    const joint = bare(member.obj), name = joint?.t === "Member" ? joint.name : joint?.t === "Name" && joint.decl?.init ? bare(joint.decl.init) : null;
    const found = typeof name === "string" ? AVATAR_JOINTS.has(name) && fromAvatar(joint) : name && fromAvatar(name) && (AVATAR_JOINTS.has(name.name) || AVATAR_JOINTS.has(code.string(name.args?.[0])));
    if (found) add(member.at, `${member.name} of an avatar joint is used.`);
  }
}

function places(unit, { legacy = false }, out) {
  if (unit.tool || unit.cls === "ModuleScript" || !unit.at) return;
  const [service] = unit.at, where = unit.at.slice(0, -1).join("/"), line = 1;
  const client = unit.cls === "LocalScript" || unit.run === "Client", local = unit.cls === "LocalScript" || (legacy && /\.client\.luau?$/.test(unit.file));
  if (unit.thing) return; // a finished file: the place rules look at it with everything around it
  if (/^\s*if not plugin\b/m.test(unit.text)) return; // a plugin that leaves at once in a game; "plugin-code" speaks about it
  if (client && ["ServerScriptService", "ServerStorage", "Workspace"].includes(service)) out.push(finding("wrong-place", { line, say: `A client script lies in ${where}, where it never runs.`, do: "Move it to src/ReplicatedStorage/Client." }));
  else if (client && (service === "StarterPlayer" || service === "StarterGui" || service === "StarterPack") && unit.run === "Client" && !local) out.push(finding("runs-twice", { line, say: `A client script lies in ${where}.` }));
  else if (client && service === "ReplicatedStorage" && local) out.push(finding("wrong-place", { line, say: `This becomes a LocalScript in ${where}, and a LocalScript never runs there.`, do: "Write \"emitLegacyScripts\": false into default.project.json." }));
  else if (!client && unit.run !== "Plugin" && !["ServerScriptService", "Workspace"].includes(service)) out.push(finding("wrong-place", { line, say: `A server script lies in ${where}, ${service === "ServerStorage" ? "where it never runs" : "where players can read it"}.`, do: "Move it to src/ServerScriptService." }));
}

function loops(unit, ctx, out) {
  const { code } = unit;
  for (const loop of code.all("While", "Repeat")) {
    const test = bare(loop.cond);
    const endless = loop.t === "While" ? test?.t === "Const" && test.value === true : test?.t === "Const" && !test.value;
    const inside = [...code.inside(loop.body)].filter((one) => one.t !== "Function");
    if (endless) {
      const mine = inside.filter((one) => code.within(one, "Function") === code.within(loop, "Function"));
      const calls = mine.filter((one) => one.t === "Call");
      const leaves = mine.some((one) => one.t === "Return" || (one.t === "Break" && code.within(one, "While", "Repeat", "For", "ForIn") === loop));
      const quiet = calls.every((call) => {
        const name = dotted(call.fn) ?? "";
        return call.method ? !WAITS.test(call.method) && /^(SetAttribute|GetAttribute|FindFirst\w+|GetChildren|GetPlayers|IsA|Clone|Destroy|Fire\w*|PivotTo|GetPivot)$/.test(call.method) : /^(math|string|table|os|Vector3|CFrame|Color3|UDim2|Instance|print|warn|tostring|tonumber|ipairs|pairs|typeof|type)\b/.test(name);
      });
      if (!leaves && quiet) out.push(finding("freeze", { line: loop.line, say: "This loop never waits and never ends." }));
      continue;
    }
    // server: repeat task.wait() until something, with nothing that counts the time
    if (unit.side !== "server" || !test) continue;
    const calls = inside.filter((one) => one.t === "Call");
    const only = calls.length === 1 && ["wait", "task.wait"].includes(dotted(calls[0].fn) ?? "") && loop.body.body.length === 1;
    if (!only) continue;
    const words = code.source(loop.cond);
    // Roblox itself ends what runs in BindToClose after 30 seconds
    if (code.usesOf(code.within(loop, "Function") ?? {}).some(({ call }) => call.method === "BindToClose")) continue;
    // player.Parent == Players ends when the player leaves: that is an end too
    if (/clock|tick|time|attempt|tries|count|elapsed|deadline|parent|IsDescendantOf|[<>]/i.test(words) || !/[.:]/.test(words)) continue;
    out.push(finding("endless-wait", { line: loop.line, say: `This waits for "${words.replace(/\s+/g, " ").slice(0, 60)}" without an end.` }));
  }
}

function slips(unit, ctx, out) {
  const { code } = unit;
  for (const node of code.all("Bin")) {
    if (node.op !== "or") continue;
    const left = bare(node.a);
    if (left?.t !== "Bin" || left.op !== "and") continue;
    const value = bare(left.b);
    if (value?.t !== "Const" || value.value === true) continue;
    // "x and nil or y" gives y as well; "not x and nil or x" and the like are too rare to matter
    out.push(finding("always-same", { line: node.line, say: `"... and ${value.value === null ? "nil" : "false"} or ..." always gives the last value.`, do: `Write if ... then ${value.value === null ? "nil" : "false"} else ....` }));
  }
  for (const table of code.all("Table")) {
    const seen = new Map();
    for (const item of table.items) {
      const key = item.kind === "name" ? item.name : item.kind === "key" ? code.string(item.key) : null;
      if (key === null) continue;
      if (seen.has(key)) out.push(finding("double-key", { line: item.line, say: `"${key}" stands twice in this table, first in line ${seen.get(key)}.` }));
      else seen.set(key, item.line);
    }
  }
}

function players(unit, ctx, out) {
  if (unit.side !== "server" || unit.kit) return;
  const { code } = unit;
  const connects = code.all("Call").filter((call) => call.method === "Connect" && call.obj.t === "Member" && call.obj.name === "PlayerAdded");
  if (!connects.length || code.all("Call").some((call) => call.method === "GetPlayers")) return;
  // at the top of a script that has not waited yet nobody can be missed
  const first = connects[0], inFunction = code.within(first, "Function");
  const waited = code.all("Call").some((call) => call.s < first.s && !code.within(call, "Function") && (WAITS.test(call.method ?? "") || ["wait", "task.wait"].includes(dotted(call.fn) ?? "")));
  if (inFunction || waited) out.push(finding("late-players", { line: first.line, say: "Only players who join after this line are greeted." }));
}

function askingRoblox(unit, ctx, out) {
  if (unit.tool) return;
  const { code } = unit;
  const guarded = (node) => {
    for (let fn = code.within(node, "Function"); fn; fn = code.within(fn, "Function")) {
      for (const { call } of code.usesOf(fn)) if (["pcall", "xpcall"].includes(dotted(call.fn) ?? "") || /^(try|retry|attempt|safe|pcall|andThen|new|promisify)/i.test(call.method ?? dotted(call.fn)?.split(".").pop() ?? "")) return true;
      // called by name from inside a pcall in this file
      const decl = fn.up?.t === "LocalFn" ? fn.up.decl : null, path = fn.up?.t === "Fn" ? dotted(fn.up.target) : null;
      const callers = decl ? decl.reads : path ? code.all("Member").filter((one) => one !== fn.up.target && dotted(one) === path) : [];
      if (callers.length && callers.every((one) => one.up?.t === "Call" && one.up !== node && !inCircle(one, fn) && guardedOnce(one))) return true;
    }
    return false;
  };
  const inCircle = (one, fn) => { for (let up = one.up; up; up = up.up) if (up === fn) return true; return false; };
  const guardedOnce = (node) => {
    for (let fn = code.within(node, "Function"); fn; fn = code.within(fn, "Function")) if (code.usesOf(fn).some(({ call }) => ["pcall", "xpcall"].includes(dotted(call.fn) ?? ""))) return true;
    return false;
  };
  const store = (node, deep = 0) => {
    node = bare(node);
    if (!node || deep > 5) return false;
    if (FAILING_SERVICES.has(code.classOf(node))) return true;
    if (node.t === "Name") return store(node.decl?.init, deep + 1);
    return node.t === "Call" && Boolean(node.method) && /^Get(Ordered|Global)?DataStore$|^Get(SortedMap|HashMap|Queue)$/.test(node.method);
  };
  for (const call of code.all("Call")) {
    if (!FAILS.has(call.method ?? "") || !store(call.obj)) continue;
    if (!guarded(call)) out.push(finding("no-pcall", { line: call.line, say: `${call.method} is called without pcall.` }));
    const key = call.args[0];
    if (["GetAsync", "SetAsync", "UpdateAsync", "RemoveAsync"].includes(call.method) && key) {
      const byName = [...code.inside(key)].some((one) => one.t === "Member" && ["Name", "DisplayName"].includes(one.name) && (code.classOf(one.obj) === "Player" || /^(player|plr)$/i.test(dotted(one.obj) ?? "")));
      if (byName) out.push(finding("save-by-name", { line: call.line, say: "The save is stored under the name of the player." }));
    }
  }
}

export function habits(unit, ctx) {
  const out = [];
  if (unit.fault || unit.foreign) return out;
  if (!unit.tool) {
    tweens(unit, ctx, out);
    madeThings(unit, ctx, out);
    oldWays(unit, ctx, out);
    placeOnly(unit, ctx, out);
    avatarJoints(unit, ctx, out);
    places(unit, ctx, out);
    loops(unit, ctx, out);
    players(unit, ctx, out);
    askingRoblox(unit, ctx, out);
  }
  angles(unit, ctx, out);
  savedPosition(unit, ctx, out);
  slips(unit, ctx, out);
  return out.map((one) => ({ ...one, file: unit.file }));
}
