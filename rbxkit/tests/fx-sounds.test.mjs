// Sounds: every name can be made by code, loops do not click, a phone can play them, wrong names in a game are found.
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { makeContext } from "../scripts/lib/core/context.mjs";
import { feelRows, ownSounds, soundSources, uses } from "../scripts/lib/fx/hear.mjs";
import { RECIPES, render } from "../scripts/lib/fx/recipes.mjs";
import { Track, measure, pitch, wav } from "../scripts/lib/fx/synth.mjs";
import effectsCommand from "../scripts/commands/effects.mjs";
import soundsCommand from "../scripts/commands/sounds.mjs";

const KIT = resolve(dirname(fileURLToPath(import.meta.url)), ".."), { sounds, groups, rights } = JSON.parse(readFileSync(join(KIT, "data", "sounds.json"), "utf8"));
const SLOW = /^(music|place|rain|wind)/; // long loops: looked at in one test only, a few of them

test("each sound of the table can be made, and the table is complete", () => {
  assert.ok(sounds.length >= 60);
  assert.equal(new Set(sounds.map((s) => s.id)).size, sounds.length);
  for (const s of sounds) {
    assert.ok(RECIPES[s.made ?? s.id], `${s.id} has no recipe`);
    assert.ok(groups.some((g) => g.id === s.group), `${s.id}: group ${s.group}`);
    assert.ok(s.volume > 0 && s.volume <= 1 && s.use.length > 8, s.id);
    for (const [id, name, maker, seconds] of s.store ?? []) { assert.ok(Number.isInteger(id) && id > 1e6 && name && maker && seconds > 0, `${s.id}: ${id}`); }
    if (s.builtin) assert.ok(rights.builtin.files.includes(s.builtin.file), `${s.id}: ${s.builtin.file} does not ship with Roblox`);
  }
  for (const s of sounds.filter((one) => one.id.startsWith("step-"))) assert.ok(s.variants >= 4, `${s.id}: steps need four variants`);
});

test("sounds are clean: right loudness, no click at the end, something for the speaker of a phone", () => {
  for (const s of sounds.filter((one) => !SLOW.test(one.id))) {
    const first = render(s.made ?? s.id, 0), m = measure(first);
    assert.ok(m.peak <= 0.9 && m.peak >= 0.1, `${s.id}: loudest point ${m.peak}`);
    assert.ok(first.loop === Boolean(s.loop), `${s.id}: loop ${first.loop}`);
    assert.ok(first.loop ? m.seam <= 1 : m.seam < 0.004, `${s.id}: clicks at its ${first.loop ? "seam" : "end"} (${m.seam})`);
    assert.ok(m.phone >= 0.09, `${s.id}: a phone plays nearly nothing of it (${m.phone})`);
    assert.ok(first.left.every(Number.isFinite), s.id);
    if (!s.loop) assert.ok(m.seconds < 4 && m.loudest < 1.9, `${s.id}: ${m.seconds} s`);
    if ((s.variants ?? 1) > 1) assert.notDeepEqual(render(s.made ?? s.id, 1).left.slice(0, 2000), first.left.slice(0, 2000), `${s.id}: its variants are the same`);
  }
});

test("a long loop closes without a jump", () => {
  for (const id of ["place-orbit", "place-island"]) { const made = render(id), m = measure(made); assert.ok(m.seam <= 1, `${id}: ${m.seam}`); assert.ok(made.right && made.loop && m.seconds >= 20); }
  const t = new Track(1, { loop: true }).noise({ bed: true, hz: 900 }).room({ size: 1, wet: 0.4 }).done(0.5);
  assert.ok(measure(t).seam <= 1);
  const cut = new Track(1, { loop: true }).tone({ hz: 440.25, bed: true }).done(0.5); // does not fit into the loop
  assert.ok(measure(cut).seam > 1, "a tone that does not fit is noticed");
});

test("the file is a WAV that Roblox takes", () => {
  const sound = render("click"), bytes = Buffer.from(wav(sound));
  assert.equal(bytes.toString("latin1", 0, 4) + bytes.toString("latin1", 8, 12), "RIFFWAVE");
  assert.equal(bytes.readUInt32LE(24), 44100); assert.equal(bytes.readUInt16LE(34), 16);
  assert.equal(bytes.length, 44 + sound.left.length * 2);
  assert.equal(Math.round(pitch("A4")), 440); assert.equal(Math.round(pitch("C4")), 262); assert.equal(Math.round(pitch("Bb3")), 233);
});

function game(t, files) {
  const root = mkdtempSync(join(tmpdir(), "rbxkit nghe "));
  t.after(() => rmSync(root, { recursive: true, force: true, maxRetries: 10 }));
  for (const [path, text] of Object.entries({ "rbxkit.json": '{ "name": "hear" }', ...files })) { mkdirSync(dirname(join(root, path)), { recursive: true }); writeFileSync(join(root, path), text); }
  return root;
}
const CLIENT = "src/ReplicatedStorage/Client/Main.client.luau";

test("wrong names in the scripts of a game are found, with the line and the near name", (t) => {
  const root = game(t, { [CLIENT]: 'local x = 1\n-- Effects.play("in-a-comment")\nEffects.play("explosoin", at)\nSounds.play("coin")\nFeel.moment("hitt", enemy)\n--[[ Sounds.play("old")\n]]\nMotion.on(model):play("wav")\nMotion.on(folder:FindFirstChild("Mai")):hold("carry", true)\nFigures.pet("cat", player)\n', "src/ReplicatedStorage/Kit/Client/Own.luau": 'Effects.play("inside-the-kit")' });
  const rows = feelRows(KIT, root), bad = rows.filter((r) => r.state === "bad");
  assert.deepEqual(bad.map((r) => [r.line, r.say]), [[3, 'There is no effect "explosoin".'], [5, 'There is no moment "hitt".'], [8, 'There is no motion "wav".']]);
  assert.match(bad[0].do, /Did you mean "explosion"/); assert.match(bad[2].do, /"wave"/);
  assert.ok(uses(root).some((u) => u.kind === "motion" && u.name === "carry"));
});

test("it says who hears a sound: own upload, store, built in, nobody", (t) => {
  const root = game(t, { [CLIENT]: 'Sounds.play("coin", at)\nEffects.play("fire-ball", hand, { to = enemy })\nFeel.moment("denied", button)\nSounds.play("hover")\nSounds.play("roar", dragon)\nSounds.play("wood")\nFootsteps.start()\n', "src/ReplicatedStorage/Shared/Config/Sounds.luau": '-- coin = 999999\nreturn {\n\tcoin = { 123456789, 223456789 },\n\troar = { ids = { 323456789 }, group = "effects", volume = 0.7, far = 200 },\n\t["fire-hit"] = 423456789,\n}\n' });
  assert.deepEqual(ownSounds(root), { coin: ["123456789", "223456789"], roar: ["323456789"], "fire-hit": ["423456789"] });
  const from = Object.fromEntries(soundSources(KIT, root).map((s) => [s.id, s.from]));
  assert.equal(from.coin, "own"); assert.equal(from.roar, "own"); assert.equal(from["fire-hit"], "own"); assert.equal(from["fire-cast"], "store"); assert.equal(from.deny, "store"); assert.equal(from.hover, "builtin"); assert.equal(from["step-snow"], "store");
  const rows = feelRows(KIT, root);
  assert.equal(rows.filter((r) => r.state === "bad").length, 0);
  assert.ok(rows.some((r) => r.name === "store-sounds" && r.state === "look"), "sounds nobody has heard yet are said, not counted as passed");
});

test("the commands answer in plain words and stop on wrong names", async (t) => {
  const root = game(t, { [CLIENT]: 'Sounds.play("tick")\nSounds.play("click")\n' }), ctx = () => makeContext({ folder: root, quiet: true }), run = async (command, args) => { const c = ctx(), code = await command.run(args, c); return { code, said: c.said.join("\n"), answer: c.answered }; };
  assert.equal((await run(effectsCommand, [])).answer.effects.length, JSON.parse(readFileSync(join(KIT, "data", "effects.json"), "utf8")).effects.length);
  await assert.rejects(run(effectsCommand, ["explosoin"]), (e) => /no effect "explosoin"/.test(e.message) && /explosion/.test(e.advice));
  await assert.rejects(run(effectsCommand, ["coin", "--color", "blue"]), /no colour/);
  const drawn = await run(effectsCommand, ["hit"]);
  assert.equal(readFileSync(drawn.answer.files[0]).subarray(1, 4).toString(), "PNG");
  assert.match(drawn.said, /Effects\.play\("hit", position\)/);
  await assert.rejects(run(soundsCommand, ["clik"]), (e) => /click/.test(e.advice));
  const files = await run(soundsCommand, ["--files"]);
  assert.deepEqual(files.answer.files.map((f) => f.name).sort(), ["click-1.wav", "click-2.wav", "click-3.wav", "tick.wav"]);
  const checked = await run(soundsCommand, ["--check"]);
  assert.equal(checked.code, 0); assert.match(checked.said, /2 sounds: 0 own, 2 from the store/);
});
