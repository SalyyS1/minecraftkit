// One clear yes. A command that changes something outside of this computer first shows what it will do and a short word.
// The word belongs to exactly this file, this game and this wish: when one of them changes, the word changes and the old yes is void.
// The assistant shows the plan to the person and runs the command again with the word only after a clear yes in the same talk.
import { createHash } from "node:crypto";

const LETTERS = "ACDEFGHJKLMNPQRTUVWXY34679"; // no letters that look alike

export function wordFor(...parts) {
  const sum = createHash("sha256").update(parts.map((part) => (Buffer.isBuffer(part) ? createHash("sha256").update(part).digest("hex") : typeof part === "string" ? part : JSON.stringify(part))).join("\n")).digest();
  return Array.from({ length: 5 }, (_, i) => LETTERS[sum[i] % LETTERS.length]).join("");
}

export const WAITS = 2; // exit code: nothing was done yet, a yes is missing

// Gives true when the yes is there. Otherwise says how to go on; the command then returns WAITS.
export function hasYes(ctx, { given, word, command, ask, plan = [], extra = {} }) {
  if (typeof given === "string" && given.trim().toUpperCase() === word) return true;
  if (typeof given === "string" && given.trim() !== "") ctx.say(`The word "${given}" does not belong to this plan. Something changed since it was shown, so the yes has to be asked again.`), ctx.say();
  for (const line of plan) ctx.say(line);
  if (plan.length > 0) ctx.say();
  ctx.say(`Nothing was done yet. Ask the person: ${ask}`);
  ctx.say(`Only after a clear yes in this talk: ${command} --yes ${word}`);
  ctx.answer({ ok: false, waits: "yes", ask, plan, word, command: `${command} --yes ${word}`, ...extra });
  return false;
}
