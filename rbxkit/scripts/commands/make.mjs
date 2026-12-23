import { rowText } from "../lib/core/explain.mjs";
import { makeAll } from "../lib/core/making.mjs";
import { readReport } from "../lib/core/report.mjs";
import { ago } from "../lib/core/words.mjs";

export default {
  name: "make",
  summary: "makes world, light and place from the files; only what changed",
  help: `rbx make           keeps the state before (see rbx undo), then makes the world, the light and the place: out/NAME.rbxl
rbx make --all     makes everything again, also what did not change
A mistake is said in one sentence with file and line. The last good place stays until a new one is finished.
What somebody saved into the place from Studio is kept in out/saved-in-studio before it is replaced.
It writes gen/, out/ and Style.luau (and Assets.luau, Cards.luau) in src/ReplicatedStorage/Shared/Config, nothing else.
Own pictures, sounds and models: the files in assets/, and one entry for each in assets.json. Code uses the name: Assets.crown
  { "assets": [ { "name": "crown", "file": "assets/crown.png", "id": null, "owner": "user 42", "author": "Lan", "licence": "own", "from": "" } ] }`,
  async run(args, ctx) {
    const { all, rest } = ctx.options(args, { flags: ["all"] });
    if (rest.length > 0) ctx.fail(`rbx make does not know what to do with "${rest[0]}".`, "It always makes the whole project. rbx make --help shows how it is used.");
    const last = readReport(ctx.project.root).make;
    const result = await makeAll(ctx, { all });
    const bad = result.rows.filter((row) => row.state === "bad"), fresh = result.rows.some((row) => row.fresh);
    const next = result.ok ? "rbx check" : "repair the place named above, then rbx make";
    if (!result.ok) {
      for (const row of bad) ctx.say(rowText(row));
      ctx.say(result.placeAt ? `The place was not touched. The last good one was made ${ago(result.placeAt)}.` : "There is no place yet.");
    } else if (!fresh) ctx.say(`Nothing has changed. ${result.place} is up to date (made ${ago(result.placeAt ?? last?.at ?? Date.now())}).`);
    else ctx.table(result.rows.filter((row) => row.state === "ok").map((row) => [row.name, row.say]));
    const looks = result.rows.filter((one) => one.state === "look"), few = [...looks.filter((row) => row.name !== "world"), ...looks.filter((row) => row.name === "world").slice(0, 3)];
    for (const row of few) ctx.say(`${row.name === "world" ? "In the world: " : ""}${rowText(row)}`);
    if (looks.length > few.length) ctx.say(`... and ${looks.length - few.length} more in the world, all of them in gen/world-check.json.`);
    if (result.ok && fresh) ctx.say(`Made in ${result.seconds} s. Next: ${next}`);
    ctx.answer({ ...result, next });
    return result.ok ? 0 : 1;
  },
};
