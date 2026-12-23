// npx rbxkit: four words belong to the installer, everything else to the kit (scripts/rbx.mjs), which works right out of the package.
//   npx rbxkit                     sets the kit up for the assistants on this computer
//   npx rbxkit update | list | uninstall
//   npx rbxkit new "My Game"       is the same as  node scripts/rbx.mjs new "My Game"
import { main as rbx } from "../../scripts/rbx.mjs";
import { computer } from "./assistants.mjs";
import { WORK, readOptions, setup } from "./setup.mjs";
import { WORDS, languageOf } from "./words.mjs";

const OURS = new Set(["--yes", "-y", "--dry-run", "--project", "--assistant", "--assistants"]);

// Is this for the installer? A bare call and its own options are, unless a word of the kit follows (--project ./game make).
function forInstaller(argv) {
  if (argv.length === 0 || WORK.includes(argv[0])) return true;
  if (!OURS.has(argv[0].split("=")[0])) return false;
  const { wrong } = readOptions(argv, WORDS.en);
  return !wrong || !argv.some((word, i) => i > 0 && /^[a-z]+$/.test(word) && !WORK.includes(word) && !["--project", "--assistant", "--assistants"].includes(argv[i - 1]));
}

export async function run(argv, { env = process.env, out = (text) => process.stdout.write(`${text}\n`), language, ...settings } = {}) {
  const say = WORDS[language ?? languageOf(env)];
  if (["help", "--help", "-h"].includes(argv[0]) && argv.length === 1) { out(say.usage); return rbx(["help"]); }
  if (!forInstaller(argv)) return rbx(argv);
  if (argv.includes("--help") || argv.includes("-h")) { out(say.usage.split("\n").slice(0, -2).join("\n")); return 0; }
  const options = readOptions(argv, say);
  if (options.wrong) { out(`${options.wrong}\n\n${say.usage.split("\n").slice(2, -2).join("\n")}`); return 2; }
  return setup(options, { pc: computer({ env, ...settings }), say, out, ...settings });
}
