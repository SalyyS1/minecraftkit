// Draws screens with r-interface, a separate program that runs the real Luau of the screens and lays them out as Roblox does.
//   const shots = await drawAll(ctx, tool, jobs)      job: { subject, screens: ["hud", "shop"], size: "phone", folder, long, notch }
//   shot: { screen, size, view, picture, nodes, notes, fault, noFonts }
// One run of the program shows a line of screens one after the other: starting it costs more than drawing.
// Nothing is sent anywhere (--offline). The program is optional: without it numbers.mjs calculates the same screens.
import { existsSync, mkdirSync, readFileSync, rmSync } from "node:fs";
import { freemem } from "node:os";
import { join } from "node:path";
import { engineVars } from "../play/engine.mjs";
import { nodesOf } from "./nodes.mjs";

// w, h: size in points as Roblox counts them. sharp: dots to the point. mm: height of the glass, to know how large a finger is.
export const SIZES = {
  phone: { w: 667, h: 375, sharp: 2, device: "touch", input: "Touch", mm: 58.5, say: "small phone, 667 x 375" },
  wide: { w: 844, h: 390, sharp: 2, device: "touch", input: "Touch", mm: 64.6, say: "phone, 844 x 390" },
  tablet: { w: 1024, h: 768, sharp: 1.5, device: "touch", input: "Touch", mm: 147.8, say: "tablet, 1024 x 768" },
  desktop: { w: 1920, h: 1080, sharp: 1, device: "desktop", input: "KeyboardAndMouse", mm: 299, say: "monitor, 1920 x 1080" },
};
const EACH = 2, AFTER = 1.4, MOST = 10; // seconds for one screen, when its picture is taken, screens in one run

async function drawLine(ctx, tool, job) {
  const { screens, size, subject, folder } = job, view = SIZES[size];
  rmSync(folder, { recursive: true, force: true });
  mkdirSync(folder, { recursive: true });
  const args = ["sequence", "--story", subject.story, ...subject.mounts.flatMap(([at, from]) => ["--mount", `${at}=${from}`]),
    "--controls", JSON.stringify({ screens: screens.join(","), each: EACH, long: job.long ? 1.4 : 1 }), "--mode", "play", "--device", view.device, "--viewport", `${view.w}x${view.h}`, "--scale", String(view.sharp),
    "--from", String(AFTER), "--fps", String(1 / EACH), "--frames", String(screens.length), "--all-layers", "1", "--offline", "--no-video", "--scenes", "--dir", folder];
  const done = await ctx.run(tool, args, { vars: engineVars(ctx), timeout: 60_000 + 20_000 * screens.length });
  let summary = {};
  try { summary = JSON.parse(done.out.trim().split("\n").at(-1)); } catch { /* it stopped before it could say anything */ }
  const said = Object.values(summary.diagnostics?.output ?? {}), warned = said.filter((line) => line.kind === "warn").map((line) => line.message), errors = said.filter((line) => line.kind === "error").map((line) => line.message);
  const broken = (done.err || done.out).split("\n").filter(Boolean).slice(-3).join(" ").slice(0, 400);
  return screens.map((screen, i) => {
    const number = String(i).padStart(5, "0"), file = join(folder, "scenes", `${number}.json`), picture = join(folder, "frames", `${number}.png`);
    const shot = { screen, size, view, long: Boolean(job.long), drawn: true, picture: existsSync(picture) ? picture : null, nodes: [], notes: warned.filter((line) => !line.startsWith("@fault")) };
    const own = warned.find((line) => line.startsWith(`@fault ${screen}:`));
    if (own) shot.fault = own.slice(7);
    if (!existsSync(file)) return { ...shot, fault: shot.fault ?? (errors[0] || broken || "the program gave no answer") };
    const scene = JSON.parse(readFileSync(file, "utf8"));
    shot.nodes = nodesOf(scene);
    shot.noFonts = (summary.missingFonts?.length ?? summary.diagnostics?.unavailableFonts?.length ?? 0) > 0;
    if (errors.length && !shot.fault) shot.fault = errors[0];
    return shot;
  });
}

export async function drawAll(ctx, tool, jobs, tell = () => {}) {
  const lines = jobs.flatMap((job) => Array.from({ length: Math.ceil(job.screens.length / MOST) }, (_, i) => ({ ...job, screens: job.screens.slice(i * MOST, (i + 1) * MOST), folder: `${job.folder}-${i}` })));
  const shots = new Array(lines.length), hands = Math.max(1, Math.min(3, Math.floor(freemem() / 600e6))); // each run takes 200 to 400 MB
  let next = 0;
  await Promise.all(Array.from({ length: hands }, async () => {
    while (next < lines.length) {
      const at = next++;
      shots[at] = await drawLine(ctx, tool, lines[at]);
      tell(lines[at]);
    }
  }));
  return shots.flat();
}
