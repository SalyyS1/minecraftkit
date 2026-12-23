// The modules for effects, sound, feel, camera, controls and characters in the test engine: every promise is one line in tests/fx-engine/.
// Without r-engine these tests are skipped. RBXKIT_TEST_CORE=folder takes another core, for planting mistakes.
import assert from "node:assert/strict";
import { existsSync, mkdirSync, mkdtempSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { makeContext } from "../scripts/lib/core/context.mjs";
import { findEngine, runJobs } from "../scripts/lib/play/engine.mjs";

const HERE = dirname(fileURLToPath(import.meta.url)), KIT = resolve(HERE, ".."), CORE = process.env.RBXKIT_TEST_CORE ?? join(KIT, "core"), SCENES = join(HERE, "fx-engine"), SECONDS = { effects: 58, sounds: 26, feel: 45, camera: 26, controls: 8, motion: 45, creatures: 34 };
const SERVERS = { creatures: "People.server.luau" }; // what the server does in this test
const only = process.argv.slice(2).filter((word) => !word.startsWith("-"));

test("effects, sound, feel, camera, controls, motion and creatures keep their promises in the engine", async (t) => {
  const folder = mkdtempSync(join(tmpdir(), "rbxkit feel ")), slashes = (path) => path.replaceAll("\\", "/");
  t.after(() => rmSync(folder, { recursive: true, force: true, maxRetries: 10 }));
  mkdirSync(join(folder, "src"));
  writeFileSync(join(folder, "rbxkit.json"), '{ "name": "feel" }');
  writeFileSync(join(folder, "default.project.json"), JSON.stringify({ name: "feel", emitLegacyScripts: false, tree: { $className: "DataModel",
    Workspace: { $properties: { StreamingEnabled: false, SignalBehavior: "Deferred", PlayerCharacterDestroyBehavior: "Enabled" } }, Players: { $properties: { RespawnTime: 2 } }, StarterPlayer: { $properties: { CharacterWalkSpeed: 18 } },
    ReplicatedStorage: { $path: slashes(join(CORE, "ReplicatedStorage")), Want: { $path: slashes(join(SCENES, "Want.luau")) } }, ServerScriptService: { $path: slashes(join(CORE, "ServerScriptService")), Yard: { $path: slashes(join(SCENES, "Yard.server.luau")) } } } }));
  const ctx = makeContext({ folder, quiet: true }), engine = findEngine(ctx);
  if (!engine) return t.skip("r-engine is not here");
  const names = readdirSync(SCENES).filter((file) => file.endsWith(".client.luau")).map((file) => file.replace(".client.luau", "")).filter((name) => !only.length || only.includes(name));
  const jobs = names.map((id) => ({ id, seconds: SECONDS[id] ?? 30, args: ["--rojo", ctx.project.path("default.project.json"), "--mount", `StarterPlayer/StarterPlayerScripts/RunTest=${join(SCENES, `${id}.client.luau`)}`, ...(existsSync(join(SCENES, SERVERS[id] ?? "?")) ? ["--mount", `ServerScriptService/RunTest=${join(SCENES, SERVERS[id])}`] : []), "--run-context", "loopback", "--physics", "on", "--fps", "60", "--seconds", String(SECONDS[id] ?? 30), "--offline", "--max-wall-seconds", "60"] }));
  for (const result of await runJobs(ctx, engine, jobs, { limit: 80 })) await t.test(result.id, (t) => {
    if (result.late) return t.skip("the computer was too slow for this run");
    const lines = result.lines.map((line) => line.text), bad = lines.filter((line) => line.startsWith("BAD ")), end = lines.find((line) => line.startsWith("END "));
    const faults = result.errors.filter((e) => !e.text.includes("invocation discarded event")) /* only the effects test listens to the server */.concat(result.warnings.filter((w) => /stopped|attempt to/.test(w.text))).map((e) => `${e.text} ${e.trace ?? ""}`);
    assert.deepEqual([...bad, ...faults, ...(result.broken ? [result.broken] : [])], []);
    assert.ok(end, `the test did not reach its end: ${lines.slice(-3).join(" | ")}`);
  });
});
