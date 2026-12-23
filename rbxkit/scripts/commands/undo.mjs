import { openHistory } from "../lib/core/history.mjs";
import { withLock } from "../lib/core/lock.mjs";
import { ago, listed, plural, shorten } from "../lib/core/words.mjs";
import { join } from "node:path";

const what = (changes, most = 3) => (changes.length === 0 ? "" : changes.length > 12 ? `${changes.length} files` : listed([...changes.slice(0, most).map(({ file, how }) => `${file}${how === "changed" ? "" : how === "new" ? " (new)" : " (deleted)"}`), ...(changes.length > most ? [`${changes.length - most} more`] : [])]));
const clock = (at) => new Date(at).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });

export default {
  name: "undo",
  summary: "brings back an earlier state of the files, deleted ones too",
  help: `rbx undo            one step back: the files as they were before the last change
rbx undo 3          three steps back
rbx undo --list     all states, with what changed in each
rbx undo --to 12    to the state with this number, also one that was taken back before
rbx undo --redo     takes the last undo back
Every rbx make keeps the state of the text files. What is there now is kept too, so nothing gets lost by going back.
Pictures, sounds and models are not kept and not touched. Afterwards the place is made again.`,
  async run(args, ctx) {
    const { list, redo, to, rest } = ctx.options(args, { flags: ["list", "redo"], values: ["to"] }), { root } = ctx.project;
    const steps = rest.length === 0 ? 1 : Number(rest[0]);
    if (rest.length > 1 || !Number.isInteger(steps) || steps < 1) ctx.fail(`"${rest.join(" ")}" is no number of steps.`, "For example: rbx undo 2. rbx undo --list shows the states.");
    const work = () => {
      const history = openHistory(root);
      if (history.states().length === 0) ctx.fail("There is no earlier state yet.", "rbx make keeps the first one.");
      const open = history.keep("undo"), line = history.line();
      if (list) return { history, line, open };
      let goal;
      if (to !== undefined) goal = history.find(Number(to)) ?? ctx.fail(`There is no state ${to}.`, "rbx undo --list shows the numbers.");
      else if (redo) goal = history.states().filter((state) => state.parent === history.now).at(-1) ?? ctx.fail("There is nothing to bring back: no step was taken back from here.", "rbx undo --list shows all states.");
      else goal = line[steps] ?? ctx.fail(line.length === 1 ? "This is the oldest state. There is nothing before it." : `There are only ${plural(line.length - 1, "earlier state")}.`, "rbx undo --list shows them.");
      return { history, line, back: history.goTo(goal.id) };
    };
    const end = await withLock(join(root, ".rbxkit", "lock-make"), work, { wait: 30_000 });
    if (end.busy) ctx.fail("rbx make is running in this project right now.", "Wait until it is done, then run rbx undo again.");
    const { history, line, back } = end.value;

    if (list) {
      const rows = line.map((state, step) => ({ step, id: state.id, at: state.at, changes: state.changes, last: step === line.length - 1 })), aside = history.states().filter((state) => !line.includes(state));
      ctx.say("Steps back, newest first. The text says what each state brought in.");
      ctx.table(rows.slice(0, 30).map((row) => [row.step === 0 ? "now" : row.step, `state ${row.id}`, `${clock(row.at)}, ${ago(row.at)}`, shorten(row.last ? "the beginning" : what(row.changes) || "no change", 110)]));
      if (rows.length > 30) ctx.say(`... and ${plural(rows.length - 30, "older state")}.`);
      if (aside.length > 0) ctx.say(`Taken back before, still there: ${listed(aside.slice(-8).map((state) => `state ${state.id} (${clock(state.at)}${state.changes.length > 0 ? `, ${what(state.changes, 1)}` : ""})`))}. rbx undo --to NUMBER brings one back.`);
      ctx.answer({ ok: true, now: history.now, states: rows, aside: aside.map(({ id, at, changes }) => ({ id, at, changes })) });
      return 0;
    }
    if (back.lost.length > 0) ctx.fail(`This state is damaged: ${listed(back.lost.slice(0, 3))} cannot be read from the history. Nothing was changed.`, "Take another state: rbx undo --list");
    const files = [...back.written.map((file) => ({ file, how: "brought back" })), ...back.removed.map((file) => ({ file, how: "taken away" }))];
    ctx.say(files.length === 0 ? "The files are the same as in that state." : `Back to state ${back.state.id} of ${clock(back.state.at)} (${ago(back.state.at)}). ${plural(files.length, "file")}:`);
    ctx.table(files.slice(0, 15).map(({ file, how }) => [how, file]));
    if (files.length > 15) ctx.say(`  ... and ${files.length - 15} more.`);
    let made = null;
    if (ctx.tools.find("lune") && ctx.tools.find("rojo")) {
      made = await ctx.command("make");
      ctx.say(made.code === 0 ? "The place was made again." : `The place could not be made again: ${made.said[0] ?? "see rbx make"}`);
    } else ctx.say("The tools are missing, so the place still shows the later state. Next: rbx doctor --fix, then rbx make");
    ctx.say("rbx undo --redo takes this step back.");
    ctx.answer({ ok: true, state: back.state.id, at: back.state.at, files, made: made ? made.answer?.ok ?? made.code === 0 : null });
    return 0;
  },
};
