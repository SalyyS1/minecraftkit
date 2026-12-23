import { allCommands } from "../lib/core/commands.mjs";
import { end, failed, resultOf, start } from "../lib/mcp/call.mjs";
import { allow } from "../lib/mcp/folders.mjs";
import { makeServer, serve } from "../lib/mcp/server.mjs";
import { argumentsOf, guides, toolsFrom } from "../lib/mcp/tools.mjs";

export default {
  name: "mcp",
  summary: "offers the commands to assistants that cannot run a shell (MCP server)",
  help: `rbx mcp --folder FOLDER     answers on standard input and output, one JSON message per line, until the line is closed
      --folder FOLDER       a folder it may use, with everything inside; can stand there several times. Without one it does nothing
rbx mcp --show --folder F   prints the entry for the settings of the assistant and ends
Every command of the kit is a tool: rbx_new, rbx_make, rbx_check, rbx_look ... rbx_guide reads the guides of the kit.
An assistant with a shell does not need this: it runs the commands itself.
The scripts of a game (world/make.luau) are programs and run with the rights of the person, as they do without this server.`,
  async run(args, ctx) {
    const { folder: named = [], show, rest } = ctx.options(args, { flags: ["show"], many: ["folder"] });
    named.push(...rest);
    if (show) return entry(named, ctx);
    if (ctx.json) ctx.fail("rbx mcp talks its own protocol, so it cannot be used together with --json.", "rbx mcp --show prints the entry for the settings.");

    const folders = allow(named), tools = await toolsFrom((await allCommands()).values()), guide = guides(ctx.kit.root);
    const byName = new Map(tools.map((one) => [one.tool.name, one])), queues = new Map(), open = new Map();

    async function call(name, given, { signal }) {
      if (name === guide.tool.name) {
        const { text, wrong } = guide.read(given.name);
        return wrong ? failed(wrong) : { content: [{ type: "text", text }], isError: false };
      }
      const one = byName.get(name), { args: words, texts, wrong } = argumentsOf(one, given);
      if (wrong) return failed(wrong);
      const { folder, wrong: nowhere } = folders.place(given.project);
      if (nowhere) return failed(nowhere);
      const leak = folders.leak(texts, folder);
      if (leak) return failed(leak);
      // One after the other in each folder: rbx make and rbx check at the same moment would read half written files.
      const before = queues.get(folder) ?? Promise.resolve();
      const mine = before.then(async () => {
        if (signal.aborted) return failed("Stopped.");
        const key = `${one.command} ${folder}`, earlier = open.get(key);
        if (earlier) { end(earlier); open.delete(key); }
        const { child, done } = start(words, folder), stop = () => end(child);
        signal.addEventListener("abort", stop);
        const result = await done;
        signal.removeEventListener("abort", stop);
        if (result.open) open.set(key, child), child.on("close", () => open.get(key) === child && open.delete(key));
        return resultOf(one.command, folder, result, { may: folders.holds, kit: ctx.kit.root });
      });
      queues.set(folder, mine.catch(() => {}));
      return mine;
    }

    const server = makeServer({
      info: { name: "rbxkit", title: "RBXKit", version: ctx.kit.version },
      instructions: `RBXKit builds Roblox games together with a person who only talks. Read rbx_guide first. A new game: rbx_new. An existing one: rbx_status names the next step. After every change: rbx_make, rbx_check, rbx_look, and look at the pictures yourself. Folders this server may use: ${folders.list() || "none yet, the person has to name one"}.`,
      tools: [...tools.map(({ tool }) => tool), guide.tool].sort((a, b) => (a.name < b.name ? -1 : 1)),
      call,
    });
    process.stderr.write(`RBXKit ${ctx.kit.version}: ${tools.length + 1} tools, folders: ${folders.list() || "none"}.${folders.missing.length > 0 ? ` Not found: ${folders.missing.join(", ")}.` : ""}\n`);
    await serve(server);
    for (const child of open.values()) end(child);
    // Programs that are being stopped get a moment; nothing else is left to do.
    setTimeout(() => process.exit(0), 200).unref();
    return 0;
  },
};

// The entry for the settings of an assistant. npx finds the newest version by itself.
function entry(named, ctx) {
  const folders = named.length > 0 ? named : [ctx.folder];
  const settings = { mcpServers: { rbxkit: { command: "npx", args: ["-y", "rbxkit", "mcp", ...folders.flatMap((folder) => ["--folder", folder])] } } };
  ctx.say(JSON.stringify(settings, null, 2));
  ctx.answer({ ok: true, ...settings });
  return 0;
}
