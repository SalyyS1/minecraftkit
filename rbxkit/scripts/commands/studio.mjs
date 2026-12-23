import { existsSync, mkdirSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { basename, dirname, join, resolve } from "node:path";
import { env } from "node:process";
import { setTimeout as sleep } from "node:timers/promises";
import { readJson } from "../lib/core/files.mjs";
import { findStudio, studioRuns } from "../lib/core/studio.mjs";
import { listed, nearest, plural } from "../lib/core/words.mjs";
import { ASSISTANTS, connect, entryFor, forOthers, look, PAGES } from "../lib/cloud/assistants.mjs";
import { startLive, stopLive } from "../lib/cloud/live.mjs";
import { chooseStudio, LUAU_PACK, openTalk, startWays, unpack } from "../lib/cloud/studio-talk.mjs";
import { openRules } from "../lib/cloud/rules.mjs";
import { hasYes, WAITS, wordFor } from "../lib/cloud/yes.mjs";

const SWITCH = [
  "Studio has a door for assistants, and at first it is locked. The person unlocks it once:",
  "1. Open Roblox Studio and open any place. Baseplate is fine. Without a place the next button does not exist.",
  '2. Open the window "Assistant" (Vietnamese documentation: "Trợ lý").',
  '3. Click the three dots "..." in it, then "Manage MCP Servers" (newer: Settings > MCP Servers; Vietnamese: "Quản lý máy chủ MCP").',
  '4. Turn on "Enable Studio as MCP server" ("Kích hoạt Studio làm máy chủ MCP").',
  '5. Just below is "Quick connect" ("Kết nối nhanh"). Turn on the name of the assistant there. A green dot means: connected.',
  "What it means: programs on this computer may then look into every place this account can open in Studio, and change it. The same switch locks the door again.",
];
const NO_STUDIO = "Roblox Studio exists only for Windows and Mac. On this computer the other road works: rbx look (pictures), rbx play (test run), rbx cloud (Roblox itself, with a key).";

// Who sits here. Tests give another home folder and other variables; then nothing of the real person is looked at.
function surroundings(ctx) {
  const platform = env.RBXKIT_PLATFORM ?? process.platform, home = env.RBXKIT_USER_HOME ?? homedir(), vars = env.RBXKIT_USER_HOME ? JSON.parse(env.RBXKIT_USER_VARS || "{}") : env;
  return { platform, home, vars, root: ctx.hasProject ? ctx.project.root : null, studio: findStudio({ platform, vars, home }) };
}
const ownWay = () => Boolean(env.RBXKIT_STUDIO_MCP);
const memory = (ctx) => readJson(join(ctx.kit.root, "data", "studio-tools.json"));

// Opens the talk or stops with the one thing that is missing.
async function reach(ctx, { wait } = {}) {
  const at = surroundings(ctx);
  if (!ownWay()) {
    if (!at.studio.possible) ctx.fail("Roblox Studio does not run on this computer.", NO_STUDIO);
    if (!at.studio.installed) ctx.fail("Roblox Studio is not installed.", 'The person opens https://create.roblox.com/docs/studio/setup, presses "Download Studio", starts the file and signs in. It is free.');
    if (!at.studio.server && !at.studio.start) ctx.fail(at.studio.trouble[0]?.say ?? "This Studio has no server for assistants.", at.studio.trouble[0]?.do ?? "Start Studio once and let it update itself.");
  }
  let talk;
  try { talk = await openTalk(ctx, { ways: startWays(at.studio, at.platform) }); }
  catch (error) {
    if (error.step === "old") ctx.fail("The server in Studio speaks another language than this kit.", "One of the two is older. Update RBXKit, let Studio update itself, then try again.");
    ctx.fail(`The server of Studio did not start: ${error.message}.`, at.studio.trouble?.[0]?.do ?? "Close programs that use it, start Studio again, then: rbx studio");
  }
  const list = await talk.studios({ wait });
  return { talk, list, at };
}

// The same, and one window that is meant.
async function withStudio(ctx, options, work) {
  const { talk, list } = await reach(ctx);
  try {
    if (list.length === 0) ctx.fail("Studio does not answer.", 'Either no place is open, or the door is locked: "Enable Studio as MCP server" is off. rbx studio switch explains the one switch.');
    const wanted = options.studio, found = wanted ? { one: list.find((one) => one.id === wanted || one.name.toLowerCase().includes(wanted.toLowerCase())) ?? null } : chooseStudio(list, ctx.hasProject ? ctx.project : null);
    if (!found.one) ctx.fail(`${plural(list.length, "window")} of Studio ${list.length === 1 ? "is" : "are"} open: ${listed(list.map((one) => `"${one.name}"`))}.`, 'Ask the person which one is meant, then add for example --studio "Baseplate".');
    talk.chosen = found.one.id;
    return await work(talk, found.one, found.mine);
  } finally { talk.close(); }
}

const luau = async (talk, model, code, timeout = 60) => { const answer = await talk.call("execute_luau", { code: LUAU_PACK + code, datamodel_type: model, timeout }, { timeout: (timeout + 20) * 1000 }); return { ...answer, value: unpack(answer.text) }; };

// The live list against the memory of the kit.
function compare(ctx, live) {
  const known = new Map(memory(ctx).tools.map((tool) => [tool.name, tool])), names = new Set(live.map((tool) => tool.name));
  return { count: live.length, fresh: [...names].filter((name) => !known.has(name)), gone: [...known.keys()].filter((name) => !names.has(name)), state: memory(ctx).state };
}

async function overview(ctx) {
  const at = surroundings(ctx), { studio } = at, rows = [], answer = { ok: false, possible: studio.possible || ownWay() };
  if (!answer.possible) { ctx.say(NO_STUDIO); ctx.answer({ ...answer, missing: "no Studio for this system", next: "rbx cloud" }); return 0; }
  const row = (what, state, say, todo) => (rows.push([state, what, say]), todo && (answer.missing ??= todo));
  if (!studio.installed && !ownWay()) row("Studio", "MISSING", "not installed", "Studio is missing: the person installs it from https://create.roblox.com/docs/studio/setup and signs in.");
  else {
    row("Studio", "ok", studio.version || "here");
    const runs = ownWay() ? true : await studioRuns(ctx.run, at.platform);
    if (runs === false) row("Studio open", "MISSING", "no", "Studio is closed: the person starts it and opens a place.");
    for (const one of studio.trouble ?? []) rows.push(["look", "Studio", one.say]);
  }
  if (!answer.missing) {
    try {
      const { talk, list } = await reach(ctx), live = await talk.tools().catch(() => []);
      talk.close();
      if (list.length === 0) row("Door in Studio", "MISSING", "Studio does not answer", 'The door is locked or no place is open: rbx studio switch shows the one switch ("Enable Studio as MCP server").');
      else {
        for (const one of list) row("Open place", "ok", `${one.name}${one.mode ? `, ${one.mode === "Edit" ? "editing" : "playing"}` : ""}${one.file ? `, file ${basename(String(one.file).replaceAll("\\", "/"))}` : one.placeId ? `, on Roblox (${one.placeId})` : ""}`);
        const now = compare(ctx, live);
        rows.push([now.fresh.length + now.gone.length ? "look" : "ok", "Tools", `${now.count} live${now.fresh.length ? `; new since ${now.state}: ${listed(now.fresh)}` : ""}${now.gone.length ? `; not there now: ${listed(now.gone)}` : ""}`]);
        answer.tools = now;
      }
      answer.studios = list;
    } catch (error) { if (error.advice === undefined) throw error; row("Door in Studio", "MISSING", error.message, error.advice); }
  }
  const assistants = Object.keys(ASSISTANTS).map((id) => look(id, at)).filter((one) => one.found || one.runs);
  for (const one of assistants) rows.push([one.state === "right" ? "ok" : "look", one.title, one.state === "right" ? `knows Studio${one.by ? ` (${one.by})` : ""}` : one.state === "old" ? "has an entry for the old, archived server" : one.state === "broken" ? `${one.file} cannot be read by the kit` : "does not know Studio yet: rbx studio connect"]);
  ctx.table(rows);
  answer.ok = !answer.missing;
  answer.assistants = assistants.map(({ id, title, state, runs }) => ({ id, title, state, runs }));
  ctx.say(answer.missing ?? "Everything is there. rbx studio open shows the game of this project in Studio, rbx studio play plays it.");
  ctx.answer(answer);
  return answer.ok ? 0 : 1;
}

async function connectTo(ctx, options) {
  const at = surroundings(ctx);
  if (!at.studio.possible) ctx.fail("There is no Studio on this computer to connect with.", NO_STUDIO);
  const all = Object.keys(ASSISTANTS).map((id) => look(id, at));
  let id = options.assistant;
  if (id && !ASSISTANTS[id]) {
    const near = nearest(id, Object.keys(ASSISTANTS)), other = forOthers(at);
    if (near) ctx.fail(`The kit does not know the assistant "${id}".`, `Did you mean ${near}? Known: ${Object.keys(ASSISTANTS).join(", ")}.`);
    ctx.say(`"${id}" is not one of the assistants the kit can set up by itself. Any program that speaks MCP over standard input works. The entry in the usual form:`);
    ctx.say(JSON.stringify(other.json, null, 2)), ctx.say(`Where only a command is wanted: ${other.line}`), ctx.say("Where this goes stands in the guide of that program, under MCP servers.");
    ctx.answer({ ok: false, entry: other.json, line: other.line });
    return 1;
  }
  const found = all.filter((one) => one.found);
  id ??= all.find((one) => one.runs)?.id ?? (found.length === 1 ? found[0].id : null);
  if (!id) ctx.fail(found.length === 0 ? "The kit found no assistant on this computer that it knows." : `Several assistants are here: ${listed(found.map((one) => one.title))}.`, `Ask the person which one shall work with Studio, then: rbx studio connect --assistant ${found[0]?.id ?? "claude"}   (known: ${Object.keys(ASSISTANTS).join(", ")})`);
  const now = all.find((one) => one.id === id), one = ASSISTANTS[id], entry = entryFor(at);
  if (now.state === "right") { ctx.say(`${one.title} knows Studio already${now.by ? ` (${now.by})` : ` (${now.file})`}. A second entry would show every tool twice.`), ctx.say("Whether the door in Studio is open: rbx studio"), ctx.answer({ ok: true, state: "right", assistant: id }); return 0; }
  if (now.state === "broken" || now.state === "other") ctx.fail(now.state === "other" ? `${now.file} has an entry called Roblox_Studio that points somewhere else.` : `${now.file} is written in a way the kit does not touch (comments, or a mistake in it).`, 'The sure way: in Studio, Assistant > ... > Manage MCP Servers > Quick connect, turn on the name of the assistant. Studio writes the entry itself.');
  const plan = [
    `One entry "Roblox_Studio" is added for ${one.title}${now.file && id !== "claude" ? ` in ${now.file}` : ""}. Everything else stays as it is, the old file is kept beside it.`,
    `It starts the program that Studio brings along: ${[entry.command, ...entry.args].join(" ")}`,
    ...(entry.moves ? ["The name of the Windows user has a space or a special letter, so the entry names the program itself. After an update of Studio it has to be written again."] : []),
    openRules(ctx.kit.root).say("studio.live-data"),
  ];
  const word = wordFor("connect", id, entry);
  if (!hasYes(ctx, { given: options.yes, word, command: `rbx studio connect --assistant ${id}`, ask: `"Shall I tell ${one.title} where Studio is? Then I can see and change the places you open in Studio."`, plan })) return WAITS;
  const done = await connect(id, at, ctx.run);
  if (!done) ctx.fail(`${one.title} keeps this entry in the project folder, and this is not one.`, "Go into the project folder first.");
  const after = look(id, at);
  if (after.state !== "right" && done.how === "file") ctx.fail(`The entry was written into ${done.file}, but it cannot be read back.`, `Compare with the page of the maker: ${PAGES[id]}`);
  ctx.say(`Written: ${done.file}${done.copy ? ` (the old file: ${done.copy})` : ""}.`);
  ctx.say(one.after);
  ctx.say("Then the assistant calls list_roblox_studios. When it names the open place, everything works.");
  if (!existsSync(at.studio.server ?? "") && !at.studio.start) ctx.say("Studio itself was not found here yet. The entry works as soon as it is installed.");
  ctx.answer({ ok: true, assistant: id, file: done.file, copy: done.copy, after: one.after });
  return 0;
}

async function showTools(ctx, [name], options) {
  const known = new Map(memory(ctx).tools.map((tool) => [tool.name, tool]));
  if (name) {
    const one = known.get(name) ?? known.get(nearest(name, [...known.keys()]) ?? "");
    if (!one) ctx.fail(`The kit has no notes about a tool "${name}".`, "rbx studio tools shows the live list.");
    ctx.say(`${one.name}: ${one.does}`), ctx.table(Object.entries(one.give).map(([field, kind]) => [field, kind]));
    for (const line of [...(one.limits ?? []), ...(one.careful ?? [])]) ctx.say(`- ${line}`);
    if (one.use) ctx.say(`In RBXKit: ${one.use}`);
    ctx.say(`Notes of ${memory(ctx).state}. The live list decides.`);
    return ctx.answer({ ok: true, tool: one });
  }
  let live = null;
  if (!options.memory) { const { talk } = await reach(ctx, { wait: 0 }); try { live = await talk.tools(); } finally { talk.close(); } }
  const rows = live ?? [...known.values()], now = live ? compare(ctx, live) : null;
  ctx.table(rows.map((tool) => [tool.name, known.get(tool.name)?.effect ?? "?", known.get(tool.name)?.does ?? String(tool.description ?? "").split("\n")[0].slice(0, 120)]));
  ctx.say(live ? `${live.length} tools, asked from Studio just now.${now.fresh.length ? ` New for the kit: ${listed(now.fresh)}.` : ""}${now.gone.length ? ` In the notes but not there: ${listed(now.gone)}.` : ""}` : `${rows.length} tools from the notes of ${memory(ctx).state}. Not asked from Studio.`);
  ctx.say("Second column: reads, window, computer (a file here), plays, place, careful (can destroy), account (lands on the account), rights, outside.");
  ctx.answer({ ok: true, live: Boolean(live), tools: rows.map((tool) => tool.name), ...(now ?? {}) });
}

async function openGame(ctx, options) {
  const { project } = ctx;
  if (!existsSync(project.place)) ctx.fail("There is no place file yet.", "rbx make");
  const at = surroundings(ctx), file = resolve(project.place);
  const { talk, list } = await reach(ctx);
  try {
    const mine = chooseStudio(list, project);
    if (list.length === 0) {
      // Nothing answers: start Studio with the file, the documented way. Whether the door is open shows afterwards.
      if (ownWay() || !at.studio.program) ctx.fail("Studio does not answer.", "rbx studio switch");
      const { spawn } = await import("node:child_process");
      spawn(at.studio.program, ["--task", "EditFile", "--localPlaceFile", file], { detached: true, stdio: "ignore" }).on("error", () => {}).unref();
      ctx.say(`Studio starts with ${basename(file)}. That takes a minute the first time.`), ctx.say("Then: rbx studio   It says whether the door for the assistant is open.");
      return ctx.answer({ ok: true, started: true });
    }
    if (mine.one && mine.mine) {
      talk.chosen = mine.one.id;
      const closed = await talk.call("close_place", {}, { timeout: 90_000 });
      if (!closed.ok) ctx.fail(`The older version could not be closed: ${closed.text.slice(0, 200)}`, "Studio may be asking the person whether to save. Changes made in Studio are not in the files of the project: say no, or save them under another name.");
    } else if (list.some((one) => one.file || one.placeId || (one.state && !/not open/i.test(one.state)) || one.mode === "Edit")) {
      const other = list.map((one) => `"${one.name}"`);
      if (!options.close) ctx.fail(`Studio shows something else: ${listed(other)}.`, "A window can show only one place. Ask the person whether it may be closed, then: rbx studio open --close");
      talk.chosen = list[0].id;
      const closed = await talk.call("close_place", {}, { timeout: 90_000 });
      if (!closed.ok) ctx.fail(`It could not be closed: ${closed.text.slice(0, 200)}`, "The person closes it by hand.");
    }
    // Closing gives the window a new number.
    const fresh = await talk.studios();
    talk.chosen = fresh.find((one) => !one.file && !one.placeId)?.id ?? fresh[0]?.id ?? talk.chosen;
    const answer = await talk.call("open_place", { file_path: file }, { timeout: 180_000 });
    if (!answer.ok) ctx.fail(`Studio could not open the file: ${answer.text.slice(0, 300)}`, `The person opens it by hand: File > Open from File, ${file}`);
    ctx.say(`Studio shows ${basename(file)}.`), ctx.say("Changes in Studio do not come back into the files. The files are the truth: change them, rbx make, rbx studio open. Next: rbx studio play");
    ctx.answer({ ok: true, file });
  } finally { talk.close(); }
}

const pictureFile = (ctx, name, type) => join(ctx.hasProject ? ctx.project.path("out", "studio") : ctx.folder, `${name}.${/png/.test(type) ? "png" : /webp/.test(type) ? "webp" : "jpg"}`);
let shots = 0;
async function shoot(ctx, talk, name, model, from, to) {
  const answer = await talk.call("screen_capture", { capture_id: `RBXKit_${++shots}`, datamodel_type: model, ...(from ? { camera_position: from, look_at_position: to } : {}) }, { timeout: 60_000 });
  const picture = answer.pictures[0];
  if (!answer.ok || !picture || picture.data.length < 60) return { trouble: answer.text.slice(0, 200) || "Studio gave no picture. Is its window minimized?" };
  const file = pictureFile(ctx, name, picture.type);
  mkdirSync(dirname(file), { recursive: true }), writeFileSync(file, picture.data);
  return { file };
}

const three = (ctx, text, name) => { const list = String(text).split(/[,;\s]+/).filter(Boolean).map(Number); if (list.length !== 3 || list.some((one) => !Number.isFinite(one))) ctx.fail(`--${name} needs three numbers.`, `For example: --${name} 10,8,-20`); return list; };

async function picture(ctx, [name], options) {
  const from = options.from && three(ctx, options.from, "from"), to = options.to && three(ctx, options.to, "to");
  if (Boolean(from) !== Boolean(to)) ctx.fail("A camera needs both: where it stands and what it looks at.", "rbx studio picture gate --from 0,20,60 --to 0,8,0");
  return withStudio(ctx, options, async (talk) => {
    const state = await talk.call("get_studio_state"), model = options.player || (/Client/.test(state.text) && !from) ? "Client" : "Edit", done = [];
    if (options.views) {
      const views = (await luau(talk, "Edit", `local list = {}
for _, mark in game:GetService("CollectionService"):GetTagged("View") do
	local frame = if mark:IsA("PVInstance") then mark:GetPivot() elseif mark:IsA("Attachment") then mark.WorldCFrame else nil
	if frame then
		local ahead = frame.Position + frame.LookVector * 40
		table.insert(list, { order = mark:GetAttribute("Order") or 99, text = mark:GetAttribute("Text") or mark.Name, from = { frame.X, frame.Y, frame.Z }, to = { ahead.X, ahead.Y, ahead.Z } })
	end
end
table.sort(list, function(a, b) return a.order < b.order end)
return pack(list)`)).value;
      if (!Array.isArray(views) || views.length === 0) ctx.fail("This place has no marks with the tag View.", "Name a camera yourself: --from 0,20,60 --to 0,8,0");
      for (const [i, view] of views.slice(0, 12).entries()) done.push({ text: view.text, ...(await shoot(ctx, talk, `view-${i + 1}`, "Edit", view.from, view.to)) });
    } else done.push({ text: "", ...(await shoot(ctx, talk, name ?? "picture", model, from, to)) });
    for (const one of done) ctx.say(one.file ? `${one.file}${one.text ? `   ${one.text}` : ""}` : `No picture: ${one.trouble}`);
    if (done.some((one) => one.file)) ctx.say("Look at them. Texts on things in the world are missing in the editor view; for those play first: rbx studio play --keep, then rbx studio picture --player");
    ctx.answer({ ok: done.every((one) => one.file), pictures: done });
    return done.every((one) => one.file) ? 0 : 1;
  });
}

const LOGS = `local list, counts = {}, { error = 0, warning = 0 }
for _, entry in game:GetService("LogService"):GetLogHistory() do
	local kind = if entry.messageType == Enum.MessageType.MessageError then "error" elseif entry.messageType == Enum.MessageType.MessageWarning then "warning" else nil
	if kind then
		counts[kind] += 1
		if #list < 25 then
			table.insert(list, { kind = kind, text = string.sub(entry.message, 1, 300) })
		end
	end
end
`;

async function play(ctx, [length], options) {
  const seconds = length === undefined ? 10 : Number(length);
  if (!Number.isFinite(seconds) || seconds <= 0 || seconds > 600) ctx.fail(`"${length}" is no length in seconds.`, "rbx studio play 20");
  return withStudio(ctx, options, async (talk, one) => {
    ctx.say(`Playing "${one.name}" for ${seconds} s.`);
    const start = await talk.call("start_stop_play", { is_start: true }, { timeout: 90_000 });
    if (!start.ok) ctx.fail(`The test did not start: ${start.text.slice(0, 300)}`, "A test may be running already: rbx studio stop. Or the person presses Play once by hand.");
    const rows = [], row = (name, ok, say, todo) => rows.push({ name, state: ok ? "ok" : "bad", say, ...(todo ? { do: todo } : {}) });
    let shot = null;
    try {
      const limit = Date.now() + Number(env.RBXKIT_STUDIO_START || 45) * 1000;
      let ready = false;
      while (!ready && Date.now() < limit) { ready = /Server/.test((await talk.call("get_studio_state")).text); if (!ready) await sleep(700); }
      if (!ready) ctx.fail("The test started, but the game never came up.", "Look into the Output window of Studio.");
      const born = await luau(talk, "Server", `local Players = game:GetService("Players")
local start = os.clock()
local character
while os.clock() - start < 20 do
	local player = Players:GetPlayers()[1]
	character = player and player.Character
	if character and character:FindFirstChild("HumanoidRootPart") then break end
	task.wait(0.25)
end
return pack({ player = Players:GetPlayers()[1] ~= nil, character = character ~= nil, seconds = math.round((os.clock() - start) * 10) / 10 })`, 30);
      row("a figure stands in the world", Boolean(born.value?.character), born.value?.character ? `after ${born.value.seconds} s` : born.value ? "no figure appeared in 20 s" : born.text.slice(0, 200), born.value?.character ? "" : "Look at the start script and at the place where players start.");
      const before = await luau(talk, "Server", `local player = game:GetService("Players"):GetPlayers()[1]
local root = player and player.Character and player.Character:FindFirstChild("HumanoidRootPart")
return pack({ y = root and root.Position.Y, attributes = player and player:GetAttributes() or {} })`);
      await sleep(seconds * 1000);
      const now = await luau(talk, "Server", `${LOGS}local player = game:GetService("Players"):GetPlayers()[1]
local root = player and player.Character and player.Character:FindFirstChild("HumanoidRootPart")
return pack({ lines = list, counts = counts, y = root and root.Position.Y, attributes = player and player:GetAttributes() or {} })`);
      const client = await luau(talk, "Client", `${LOGS}return pack({ lines = list, counts = counts })`);
      if (typeof before.value?.y === "number" && typeof now.value?.y === "number") row("the figure stays on the ground", now.value.y > before.value.y - 60, now.value.y > before.value.y - 60 ? `height ${Math.round(now.value.y)}` : `it fell from ${Math.round(before.value.y)} to ${Math.round(now.value.y)}`, now.value.y > before.value.y - 60 ? "" : "Something under the start is missing or not solid.");
      for (const [side, one] of [["server", now], ["player's side", client]]) {
        if (!one.value) { rows.push({ name: `messages of the ${side}`, state: "skipped", say: one.text.slice(0, 200) || "no answer" }); continue; }
        const errors = one.value.lines.filter((line) => line.kind === "error");
        row(`no errors on the ${side}`, one.value.counts.error === 0, one.value.counts.error === 0 ? `${plural(one.value.counts.warning, "warning")}` : `${plural(one.value.counts.error, "error")}: ${errors.slice(0, 3).map((line) => line.text).join(" | ")}`);
      }
      shot = await shoot(ctx, talk, "play", "Client");
    } finally { if (!options.keep) await talk.call("start_stop_play", { is_start: false }, { timeout: 60_000 }); }
    const ok = rows.every((one) => one.state === "ok");
    ctx.table(rows.map((one) => [{ ok: "ok", bad: "BAD", skipped: "-" }[one.state], one.name, one.say]));
    if (shot?.file) ctx.say(`Picture of what the player saw: ${shot.file}`); else if (shot) ctx.say(`No picture: ${shot.trouble}`);
    ctx.say(options.keep ? "The test goes on. rbx studio stop ends it." : "The test is over, Studio shows the place again.");
    ctx.say("Not tested by this: how it feels, a real phone, a second player, buying.");
    if (ctx.hasProject) await ctx.report("studio", { ok, rows, seconds, picture: shot?.file ?? null });
    ctx.answer({ ok, rows, picture: shot?.file ?? null });
    return ok ? 0 : 1;
  });
}

const stop = (ctx, _, options) => withStudio(ctx, options, async (talk) => { const answer = await talk.call("start_stop_play", { is_start: false }, { timeout: 60_000 }); ctx.say(answer.ok ? "The test is over." : `Studio says: ${answer.text.slice(0, 300)}`); ctx.answer({ ok: answer.ok }); return answer.ok ? 0 : 1; });

const save = (ctx, words, options) => withStudio(ctx, options, async (talk, one) => {
  const notes = words.join(" ").trim(), answer = await talk.call("save_place", notes ? { notes } : {}, { timeout: 180_000 }), status = /"?status"?\s*[:=]\s*"?(\w+)/i.exec(answer.text)?.[1] ?? "";
  const says = { Saved: `Saved "${one.name}". Players do not see it before it is published.`, NotNeeded: "Nothing had changed, so nothing was saved.", NeedsUserAction: "Studio wants the person for this save. The first save of a new place is always done by hand: File > Save to Roblox.", Busy: "Studio is busy: a test runs, or something is being saved. rbx studio stop, then again." };
  ctx.say(says[status] ?? answer.text.slice(0, 400));
  const ok = answer.ok && ["Saved", "NotNeeded", ""].includes(status);
  ctx.answer({ ok, status, text: answer.text });
  return ok ? 0 : 1;
});

// Any other tool, for assistants that are not connected themselves. What leaves this computer or can destroy something needs a yes.
async function anyTool(ctx, [name, text], options) {
  if (!name) ctx.fail("Which tool?", "rbx studio tools lists them. For example: rbx studio do search_game_tree '{\"path\":\"Workspace\",\"max_depth\":2}'");
  let give = {};
  try { give = text ? JSON.parse(text) : {}; } catch { ctx.fail("The values are no valid JSON.", `For example: rbx studio do ${name} '{"path":"Workspace"}'`); }
  const one = memory(ctx).tools.find((tool) => tool.name === name), risky = !one || ["careful", "account", "outside", "rights"].includes(one.effect);
  if (name === "submit_feedback" && !options.yes) ctx.say("This tool sends a text to Roblox. The kit never uses it by itself.");
  if (one) for (const [field, kind] of Object.entries(one.give)) if (kind.endsWith("!") && !(field in give)) ctx.fail(`${name} needs "${field}" (${kind.replace(" !", "")}).`, `rbx studio tools ${name}`);
  if (risky && !hasYes(ctx, { given: options.yes, word: wordFor("tool", name, give), command: `rbx studio do ${name} '${text ?? "{}"}'`, ask: `"May I use ${name} in Studio? ${one?.does ?? "The kit does not know this tool."}"`, plan: [`${name}: ${one?.does ?? "not in the notes of the kit"}`, `With: ${JSON.stringify(give).slice(0, 600)}`, ...(one?.careful ?? []).slice(0, 3)] })) return WAITS;
  return withStudio(ctx, options, async (talk) => {
    const answer = await talk.call(name, give, { timeout: 600_000 });
    if (answer.text) ctx.say(answer.text.slice(0, 20_000));
    for (const [i, shot] of answer.pictures.entries()) { const file = pictureFile(ctx, `${name}-${i + 1}`, shot.type); mkdirSync(dirname(file), { recursive: true }), writeFileSync(file, shot.data), ctx.say(file); }
    ctx.answer({ ok: answer.ok, text: answer.text });
    return answer.ok ? 0 : 1;
  });
}

function showSwitch(ctx) { for (const line of SWITCH) ctx.say(line); ctx.say("Then: rbx studio   It says whether the door is open."); ctx.answer({ ok: true, steps: SWITCH }); }
function live(ctx, _, options) {
  if (options.stop) return stopLive(ctx);
  const at = surroundings(ctx);
  if (!at.studio.possible && !ownWay()) ctx.fail("Live work needs Studio on this computer.", NO_STUDIO);
  return startLive(ctx, { at, options });
}

const PARTS = { connect: (ctx, _, options) => connectTo(ctx, options), switch: showSwitch, tools: showTools, open: (ctx, _, options) => openGame(ctx, options), play, stop, picture, save, live, do: anyTool };

export default {
  name: "studio",
  summary: "with Studio on Windows or Mac: connect the assistant, open, play, take pictures, live work",
  help: `rbx studio                   what is there and the one thing that is missing
rbx studio switch            the one switch in Studio, in simple words, English and Vietnamese
rbx studio connect           tells the assistant where Studio is (asks first): --assistant ${Object.keys(ASSISTANTS).join("|")}
rbx studio open              opens out/NAME.rbxl in Studio (--close: another open place may be closed)
rbx studio play [SECONDS]    plays the open place: figure, errors of both sides, picture (--keep: goes on until rbx studio stop)
rbx studio picture [NAME]    a picture: --from x,y,z --to x,y,z, --views (all marks with the tag View), --player (what the player sees)
rbx studio save ["note"]     saves like Ctrl+S, never publishes
rbx studio live              code changes appear in the open Studio while you work, files to Studio only (--stop ends it)
rbx studio tools [NAME]      the live list of tools, or the notes about one (--memory: only the notes)
rbx studio do TOOL '{...}'   any tool of the server. Asks first when it can destroy, cost or send something
--studio "NAME" chooses a window when several are open. These commands work without the entry in the assistant; only the switch must be on.`,
  async run(args, ctx) {
    const options = ctx.options(args, { flags: ["keep", "views", "player", "close", "stop", "memory"], values: ["assistant", "yes", "studio", "from", "to", "port"] }), [part, ...rest] = options.rest;
    if (!part) return overview(ctx);
    if (!Object.hasOwn(PARTS, part)) ctx.fail(`rbx studio has no part "${part}".`, `Parts: ${Object.keys(PARTS).join(", ")}.`);
    return PARTS[part](ctx, rest, options);
  },
};
