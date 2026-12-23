// Turns the commands of the kit into tools for MCP: name, description and input schema. Nothing is kept by hand here: which options
// a command has is asked from the command itself, what they mean stands in its help text.
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";

// Only a hint for the program that asks the person before a tool runs. What is not named may change files of the game, nothing else.
const READS = new Set(["games", "styles", "parts", "status", "find", "numbers"]);
const SERIOUS = new Set(["publish", "cloud", "studio", "undo", "renew"]); // leaves the computer or replaces files
const OUTSIDE = new Set(["publish", "cloud", "studio", "doctor", "numbers", "find"]);

class Asked extends Error { constructor(spec) { super("asked"); this.spec = spec; } }

// The options of a command. Every command asks ctx.options for them before it does anything, so a ctx that answers nothing else
// stops it right there.
export async function optionsOf(command) {
  if (command.options) return command.options;
  const ctx = new Proxy({}, { get(_, name) { if (name === "options") return (_args, spec) => { throw new Asked(spec ?? {}); }; if (name === "then") return undefined; throw new Asked(null); } });
  try { await command.run([], ctx); } catch (error) { if (error instanceof Asked) return error.spec ?? {}; }
  return {};
}

// "rbx new "My Game" --say "..."     reads the wish" -> { usage: 'new "My Game" --say "..."', text: "reads the wish" }
const linesOf = (help) => help.split("\n").map((line) => /^\s*(?:rbx )?(\S.*?)(?:\s{2,}(\S.*))?$/.exec(line)).filter(Boolean).map(([, usage, text]) => ({ usage, text: text ?? "" }));

export function schemaOf({ name, help = "" }, { flags = [], values = [], many = [] }) {
  const lines = linesOf(help), properties = {};
  const about = (option) => {
    const line = lines.find(({ usage, text }) => text && new RegExp(`(^|\\s)--${option}(?![\\w-])`).test(usage)) ?? lines.find(({ usage }) => new RegExp(`--${option}(?![\\w-])`).test(usage));
    return (line ? line.text || line.usage : `Option --${option} of rbx ${name}.`).slice(0, 300);
  };
  const usages = lines.filter(({ usage }) => new RegExp(`^${name} +[^-\\s]`).test(usage)).map(({ usage, text }) => usage.slice(name.length + 1) + (text ? ` (${text})` : ""));
  if (usages.length > 0) properties.words = { type: "array", items: { type: "string", maxLength: 2000 }, maxItems: 20, description: `What stands after "rbx ${name}", word by word, without options. ${usages.join("; ")}`.slice(0, 1500) };
  for (const option of flags) properties[option] = { type: "boolean", description: about(option) };
  for (const option of values) properties[option] = { type: ["string", "number"], description: about(option) };
  for (const option of many) properties[option] = { type: "array", items: { type: "string" }, maxItems: 40, description: about(option) };
  properties.project = { type: "string", description: `Folder ${name === "new" ? "in which the new game gets its own folder" : "of the game"}. It has to lie inside of the folders the person allowed. Without it: the first of them.` };
  return { type: "object", properties, additionalProperties: false };
}

// All tools: [{ name: "rbx_make", command: "make", ... }]
export async function toolsFrom(commands) {
  const tools = [];
  for (const command of commands) {
    if (command.hidden || command.broken || command.name === "mcp") continue;
    const spec = await optionsOf(command), { name } = command;
    tools.push({
      command: name, spec,
      tool: {
        name: `rbx_${name.replace(/[^A-Za-z0-9_-]/g, "_")}`,
        title: `RBXKit: ${name}`,
        description: `${command.summary[0].toUpperCase()}${command.summary.slice(1)}.\n\n${(command.help ?? "").slice(0, 3500)}`.trim(),
        inputSchema: schemaOf(command, spec),
        annotations: { title: `rbx ${name}`, readOnlyHint: READS.has(name), destructiveHint: SERIOUS.has(name), openWorldHint: OUTSIDE.has(name) },
      },
    });
  }
  return tools.sort((a, b) => (a.tool.name < b.tool.name ? -1 : 1));
}

// { fix: true, with: ["r-engine"], words: [...] } -> ["--fix", "--with=r-engine", ...], or { wrong: sentence }
export function argumentsOf({ command, spec: { flags = [], values = [], many = [] }, tool }, given) {
  const known = Object.keys(tool.inputSchema.properties), args = [], texts = [];
  for (const [name, value] of Object.entries(given)) {
    if (!known.includes(name)) return { wrong: `${tool.name} has no input "${name}". It takes: ${known.join(", ")}.` };
    if (name === "project") { if (typeof value !== "string") return { wrong: 'The input "project" has to be a text: the path of a folder.' }; continue; }
    if (name === "words" && !flags.includes(name)) {
      const list = typeof value === "string" ? [value] : value;
      if (!Array.isArray(list) || list.some((one) => typeof one !== "string" && typeof one !== "number")) return { wrong: 'The input "words" has to be a list of texts, for example ["My Game"].' };
      const hidden = list.find((one) => /^-/.test(String(one)) && !/^-?\d/.test(String(one)));
      if (hidden !== undefined) return { wrong: `"${hidden}" is an option, not a word. Give it as an input of its own: ${known.filter((one) => one !== "words").join(", ")}.` };
      texts.push(...list.map(String));
    } else if (flags.includes(name)) {
      if (typeof value !== "boolean") return { wrong: `The input "${name}" is true or false.` };
      if (value) args.push(`--${name}`);
    } else {
      const list = [value].flat();
      if (list.some((one) => !["string", "number"].includes(typeof one)) || (values.includes(name) && list.length !== 1)) return { wrong: `The input "${name}" has to be ${many.includes(name) ? "a list of texts" : "one text"}.` };
      args.push(`--${name}=${list.join(",")}`);
      texts.push(...list.map(String));
    }
  }
  const words = typeof given.words === "string" ? [given.words] : (given.words ?? []).map(String);
  return { args: [command, ...words, ...args], texts };
}

// An assistant without a shell cannot open the guides of the kit either, so it gets them as a tool.
export function guides(root) {
  const folder = join(root, "references"), names = existsSync(folder) ? readdirSync(folder).filter((name) => /^[\w-]+\.md$/.test(name)).map((name) => name.slice(0, -3)).sort() : [];
  const read = (path) => { try { return readFileSync(path, "utf8"); } catch { return null; } };
  return {
    tool: {
      name: "rbx_guide",
      title: "RBXKit: guides",
      description: "Reads the guides of the kit. Without a name: the main guide, which says how a game is made step by step and which guide belongs to which work. Read it before the first game.",
      inputSchema: { type: "object", properties: { name: { type: "string", ...(names.length > 0 ? { enum: names } : {}), description: "One of the guides, for example the one the main guide names." } }, additionalProperties: false },
      annotations: { title: "RBXKit guides", readOnlyHint: true, destructiveHint: false, openWorldHint: false },
    },
    read(name) {
      if (name === undefined) return { text: `${read(join(root, "SKILL.md")) ?? "This version of the kit has no main guide yet."}\n\nGuides for rbx_guide: ${names.join(", ") || "none yet"}` };
      if (!names.includes(name)) return { wrong: `There is no guide "${name}". Guides: ${names.join(", ") || "none yet"}.` };
      return { text: read(join(folder, `${name}.md`)) ?? "" };
    },
  };
}
