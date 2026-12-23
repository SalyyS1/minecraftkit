import { basename } from "node:path";
import { placeState } from "../lib/core/place.mjs";
import { SWITCH, findStudio, studioRuns } from "../lib/core/studio.mjs";
import { freeDisk, freeMemory } from "../lib/core/system.mjs";
import { megabytes, systemTitle } from "../lib/core/tools.mjs";
import { listed } from "../lib/core/words.mjs";

const GB = 1024 ** 3;
const WORDS = { ok: "ok", bad: "MISSING", look: "look", skipped: "-" };

async function toolRows(ctx) {
  const { tools } = ctx;
  return Promise.all(Object.entries(tools.list()).filter(([name]) => tools.wanted(name) !== "no" || tools.find(name)).map(async ([name, tool]) => {
    const title = `${tool.title} ${tool.version}`, must = tools.wanted(name) === "need", row = { name, title, must, size: tools.fileFor(name)?.size ?? 0 };
    const state = await tools.test(name);
    if (state.ok) {
      const other = state.version && !tool.version.startsWith(state.version) && state.version !== tool.version;
      return { ...row, state: other ? "look" : "ok", say: other ? `here, but version ${state.version}. The kit was tried with ${tool.version}` : tool.does, path: state.path };
    }
    if (state.say === "not here") return must ? { ...row, state: "bad", say: `not here. It ${tool.does}`, do: "rbx doctor --fix" } : { ...row, state: "skipped", say: `not here and not needed. It ${tool.does} (${megabytes(row.size)}, ${tool.licence}, made by others: ask the person first)`, do: `rbx doctor --fix --with ${name}` };
    return { ...row, state: must ? "bad" : "look", say: state.say, path: state.path, broken: true, do: "rbx doctor --fix" };
  }));
}

async function studioRow(ctx) {
  const studio = findStudio();
  const row = { name: "studio", title: "Roblox Studio" };
  if (!studio.possible) return [{ ...row, state: "ok", say: "does not exist for this system. Everything up to the finished place file works without it" }];
  if (!studio.installed) return [{ ...row, state: "look", say: "not found. The kit works without it; with it the assistant sees and plays the real game", do: "The person installs it and signs in: https://create.roblox.com" }];
  const runs = await studioRuns(ctx.run);
  const rows = [{ ...row, state: "ok", say: `${studio.version || "here"}${runs === true ? ", open right now" : runs === false ? ", not open" : ""}`, path: studio.program }];
  if (studio.server) rows.push({ name: "studio-switch", title: "Studio and the assistant", state: "look", say: "whether the switch in Studio is on cannot be seen from outside. The proof: the assistant calls list_roblox_studios and the open place is named", do: SWITCH, path: studio.server });
  for (const one of studio.trouble) rows.push({ name: "studio-trouble", title: "Studio and the assistant", state: "look", ...one });
  return rows;
}

function projectRows(ctx) {
  if (!ctx.hasProject) return [];
  const { project } = ctx, state = placeState(project), row = { name: "place", title: basename(project.place) };
  const rows = [];
  if (project.config.kit && project.config.kit !== ctx.kit.version) rows.push({ name: "kit", title: "Kit of the project", state: "look", say: `the project was made with ${project.config.kit}, installed is ${ctx.kit.version}`, do: "rbx renew" });
  if (!state.exists) rows.push({ ...row, state: "look", say: "not made yet", do: "rbx make" });
  else if (state.savedInStudio) rows.push({ ...row, state: "look", say: "somebody saved into this file after rbx make, probably Studio. rbx make keeps that version aside before it writes a new one", do: "rbx make" });
  else if (!state.fits) rows.push({ ...row, state: "look", say: "older than the files of the project", do: "rbx make" });
  else rows.push({ ...row, state: "ok", say: "fits the files of the project" });
  if (state.openIsOld) rows.push({ name: "open-place", title: "Place open in Studio", state: "look", say: "Studio still shows an older version of this file", do: "Close the place in Studio without saving and open it again" });
  return rows;
}

export default {
  name: "doctor",
  summary: "what is here, what is missing; --fix loads the tools",
  help: `rbx doctor                      says in plain sentences what this computer has and what is missing
rbx doctor --fix                loads the missing tools from their official pages (about 25 MB) and compares size and checksum
rbx doctor --fix --with NAME    also a helper made by others: r-engine (plays the game without Studio), r-object and r-interface
                                (pictures without Studio). They are GPL programs: ask the person first, say what they are and how large.
A break does no harm: the same command goes on where it stopped. The tools lie in ~/.rbxkit/tools (other place: RBXKIT_HOME).
Nothing is installed into the system, nothing needs administrator rights, and nobody signs in anywhere.`,
  async run(args, ctx) {
    const { fix, with: more = [], rest } = ctx.options(args, { flags: ["fix"], many: ["with"] });
    if (rest.length > 0) ctx.fail(`rbx doctor does not know what to do with "${rest[0]}".`, "rbx doctor --help shows how it is used.");
    const { tools } = ctx;
    for (const name of more) if (!tools.list()[name]) ctx.fail(`RBXKit does not know a tool called "${name}".`, `Known: ${Object.keys(tools.list()).join(", ")}.`);
    if (more.length > 0 && !fix) ctx.fail("--with only works together with --fix.", `rbx doctor --fix --with ${more.join(",")}`);
    let rows = await toolRows(ctx);
    const loaded = [];
    if (fix) {
      if (!tools.system) ctx.fail(`There are no ready tools for this computer (${systemTitle(tools.system)}).`, "Windows, macOS and Linux on 64 bit Intel, AMD or ARM work.");
      const order = rows.filter((row) => (row.state === "bad" && row.must) || (more.includes(row.name) && (row.state !== "ok"))), room = freeDisk(tools.home), need = order.reduce((sum, row) => sum + row.size * 5, 50e6);
      for (const name of more) if (!tools.fileFor(name)) ctx.fail(`${tools.list()[name].title} has no version for this computer (${systemTitle(tools.system)}).`, "The game can still be made and checked without it.");
      if (order.length > 0 && room !== null && room < need) ctx.fail(`The disk has only ${megabytes(room)} free. The tools need about ${megabytes(need)}.`, "Make room and run the same command again.");
      for (const row of order) { const end = await tools.install(row.name, { say: ctx.say, force: Boolean(row.broken) && !process.env.RBXKIT_TOOLS }); if (end.fresh) loaded.push(row.name); }
      if (loaded.length > 0) ctx.say(`Loaded: ${listed(loaded.map((name) => tools.list()[name].title))}. Checksums are right.`), ctx.say();
      rows = await toolRows(ctx);
    }
    const [major] = process.versions.node.split(".").map(Number), memory = await freeMemory(ctx.run), disk = freeDisk(ctx.hasProject ? ctx.project.root : ctx.folder);
    const all = [
      major >= 18 ? { name: "node", title: "Node", state: "ok", say: process.versions.node } : { name: "node", title: "Node", state: "bad", say: `${process.versions.node} is too old, 18 or newer is needed`, do: "Install the LTS version from https://nodejs.org" },
      ...rows,
      { name: "memory", title: "Free memory", state: memory > 0.7 * GB ? "ok" : "look", say: `${(memory / GB).toFixed(1)} GB${memory > 0.7 * GB ? "" : ". Pictures and play tests need about one"}`, ...(memory > 0.7 * GB ? {} : { do: "Close other programs first" }) },
      ...(disk === null ? [] : [{ name: "disk", title: "Free disk", state: disk > 0.5 * GB ? "ok" : "look", say: `${(disk / GB).toFixed(1)} GB`, ...(disk > 0.5 * GB ? {} : { do: "Make room: a game with its pictures and old versions needs about half a gigabyte" }) }]),
      ...(await studioRow(ctx)),
      ...projectRows(ctx),
    ];
    const missing = all.filter((row) => row.state === "bad"), nameOf = (row) => tools.list()[row.name]?.title ?? row.title;
    ctx.say(`${ctx.kit.title} ${ctx.kit.version} on ${systemTitle(tools.system)}`);
    ctx.table(all.map((row) => [WORDS[row.state], row.title, row.say]));
    const todo = all.filter((row) => row.state === "look" && row.do);
    for (const row of todo) ctx.say(`${row.title}: ${row.do}`);
    const optional = all.filter((row) => row.state === "skipped");
    const size = missing.reduce((sum, row) => sum + (row.size ?? 0), 0);
    const next = missing.length > 0 ? (missing[0].name === "node" ? missing[0].do : "rbx doctor --fix") : ctx.hasProject ? "rbx status" : 'rbx new "My Game"';
    ctx.say(missing.length === 0 ? `Everything needed is here. Next: ${next}` : `Missing: ${listed(missing.map(nameOf))}. Next: ${next}${size > 0 ? ` (${megabytes(size)} from their official pages, checksums are compared)` : ""}`);
    ctx.answer({ ok: missing.length === 0, system: tools.system, rows: all.map(({ size: _, must: __, ...row }) => row), loaded, optional: optional.map((row) => row.name), next });
    return missing.length === 0 ? 0 : 1;
  },
};
