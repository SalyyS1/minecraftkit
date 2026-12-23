// Finds and loads the commands: every file in scripts/commands is one, its file name is its name.
import { existsSync, readdirSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const folder = resolve(dirname(fileURLToPath(import.meta.url)), "../../commands");

export const commandNames = () => readdirSync(folder).filter((name) => /^[\w-]+\.mjs$/.test(name)).map((name) => name.slice(0, -4)).sort();

export async function loadCommand(name) {
  const file = join(folder, `${name}.mjs`);
  if (!/^[\w-]+$/.test(name) || !existsSync(file)) return null;
  return (await import(pathToFileURL(file).href)).default;
}

// All of them. One file with a mistake in it does not take the others away.
export async function allCommands() {
  const list = new Map();
  for (const name of commandNames()) {
    try {
      const command = await loadCommand(name);
      if (command?.name) list.set(command.name, command);
    } catch (error) { list.set(name, { name, summary: `(cannot be loaded: ${error.message.split("\n")[0]})`, broken: error }); }
  }
  return list;
}
